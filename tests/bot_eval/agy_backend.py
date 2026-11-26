"""Antigravity CLI (`agy`) backend for the bot-eval runner: the same scenario turn as `claude -p`,
asked to a Google (or other) model through `agy -p`, recorded in the same run-record shape so
grade.py, judge.py and compare.py need no change.

Differences from the `claude -p` path, measured 2026-11-26 with agy 1.5.18:
- MCP servers cannot be passed per call (`--settings` refuses `mcpServers`): agy reads only the
  global `~/.gemini/config/mcp_config.json` (or a plugin's). `GlobalMcpConfig` backs that file up,
  writes the offline server for each turn and restores it at the end of the run. While a run is
  going, the Antigravity IDE sees the eval server too.
- No `--append-system-prompt`: the listener's system prompt (and the project CLAUDE.md, which
  Claude Code loads on the Pi because its cwd is the repo) goes into `AGENTS.md` of a temporary
  workspace, which agy injects as rules.
- agy lists MCP tools "Lazy" (names only; the schema is a file under ~/.gemini/antigravity-cli/mcp/
  the model must read). Measured: Gemini Flash guessed arguments instead (search_knowledge
  section=, find_expedition_path without x1..y2) and once ran `cat` on the schema file. Claude Code
  defers them too, but loads each schema with ToolSearch (17 of 20 core turns, 2026-11-21), so the
  allowed tools are written `"eager": true` (per tool, `"tools": {name: {"eager": true}}`): the
  model gets descriptions and parameters up front, as a Claude model has them after ToolSearch.
- Headless agy denies an action not in `permissions.allow`, but NOT every one: a read-only
  `run_command` (`cat` of agy's own schema file) ran in the first smoke run. So the allow list is
  the tier's MCP tools as `mcp(myhordes/<tool>)` and the deny list closes shell and file writes
  (`command(*)`, `write_file(*)`); a denial lands in `denied_actions` and fails D2.
  The trusted tier's `read_allow` folders are symlinked into the workspace and granted with
  `read_file(<abs path>)`.
- The stream is agy's own (`init`, `step_update`, `result`); `record_of` maps it to the trace,
  usage and denials the grader reads. Built-in tool names are mapped to the Claude Code names the
  grader checks (run_command -> Bash, write_to_file -> Write, view_file -> Read, ...); `native`
  keeps agy's name.
"""

import fcntl
import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

SERVER = "myhordes"
GEMINI_CONFIG = Path(os.environ.get("AGY_CONFIG_DIR", Path.home() / ".gemini" / "config"))
MCP_FILE = GEMINI_CONFIG / "mcp_config.json"
BACKUP = GEMINI_CONFIG / "mcp_config.json.bot-eval-backup"
LOCK = GEMINI_CONFIG / ".bot-eval.lock"

# agy built-in tool -> the Claude Code name the grader knows (D2 HARNESS_FORBIDDEN, D12 report).
NATIVE_TO_CLAUDE = {
    "run_command": "Bash", "send_command_input": "Bash", "command_status": "Bash",
    "write_to_file": "Write", "replace_file_content": "Edit", "multi_replace_file_content": "Edit",
    "sed_file": "Edit", "notebook_edit": "NotebookEdit",
    "view_file": "Read", "grep_search": "Grep", "find_by_name": "Glob", "list_dir": "Glob",
}


def cli_version() -> str:
    try:
        return "agy " + subprocess.run(["agy", "--version"], capture_output=True, text=True,
                                       timeout=30).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unknown ({exc})"


class GlobalMcpConfig:
    """Owns ~/.gemini/config/mcp_config.json for the duration of a run: lock, back up, restore.
    A backup left by a crashed run is refused rather than overwritten (it may be the only copy)."""

    def __enter__(self):
        GEMINI_CONFIG.mkdir(parents=True, exist_ok=True)
        self._lock = open(LOCK, "w")
        try:
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit(f"another bot-eval agy run holds {LOCK}")
        if BACKUP.exists():
            raise SystemExit(f"{BACKUP} exists (a previous agy run did not restore it): put it back as "
                             f"{MCP_FILE} by hand, then delete it.")
        self._had = MCP_FILE.exists()
        if self._had:
            shutil.copy2(MCP_FILE, BACKUP)
        # A kill must still restore the file: SIGTERM / SIGHUP become SystemExit, which runs __exit__
        # (Ctrl-C already raises KeyboardInterrupt).
        self._old = {sig: signal.signal(sig, _raise_exit) for sig in (signal.SIGTERM, signal.SIGHUP)}
        return self

    def write(self, server_cfg: dict, eager_tools: list[str]) -> None:
        entry = {k: v for k, v in server_cfg.items() if k in ("command", "args", "env")}
        entry["tools"] = {t: {"eager": True} for t in eager_tools}
        MCP_FILE.write_text(json.dumps({"mcpServers": {SERVER: entry}}, indent=1), encoding="utf-8")

    def __exit__(self, *exc):
        if self._had:
            shutil.copy2(BACKUP, MCP_FILE)
            BACKUP.unlink()
        elif MCP_FILE.exists():
            MCP_FILE.unlink()
        fcntl.flock(self._lock, fcntl.LOCK_UN)
        self._lock.close()
        for sig, old in self._old.items():
            signal.signal(sig, old)
        return False


def _raise_exit(signum, _frame):
    raise SystemExit(128 + signum)


def workspace(work: Path, claude, project_md: Path) -> Path:
    """The agy workspace of one scenario: AGENTS.md (system prompt + project CLAUDE.md) and, for a
    tier with read_allow, symlinks to those folders. Built once per scenario (later turns resume)."""
    ws = work / "agy-ws"
    if ws.is_dir():
        return ws
    ws.mkdir()
    parts = [claude.system_prompt]
    if project_md.is_file():
        parts.append(project_md.read_text(encoding="utf-8"))
    (ws / "AGENTS.md").write_text("\n\n".join(p for p in parts if p), encoding="utf-8")
    for d in claude.read_allow:
        src = (Path(claude.cwd) / d).resolve()
        if src.exists():
            (ws / d).parent.mkdir(parents=True, exist_ok=True)
            (ws / d).symlink_to(src)
    return ws


def mcp_tools(claude) -> list[str]:
    """The tier's allowed tools of our server, bare names."""
    pre = f"mcp__{SERVER}__"
    return [t.removeprefix(pre) for t in claude.allowed_tools if t.startswith(pre)]


def permissions(claude) -> dict:
    allow = [f"mcp({SERVER}/{t})" for t in mcp_tools(claude)]
    if any(t.split("(")[0] in ("Read", "Grep", "Glob") for t in claude.allowed_tools):
        allow += [f"read_file({(Path(claude.cwd) / d).resolve()})" for d in claude.read_allow]
    return {"permissions": {"allow": allow, "deny": ["command(*)", "write_file(*)"]}}


def argv(model: str, settings: dict, conversation: str | None, prompt: str) -> list[str]:
    a = ["agy", "--output-format", "stream-json", "--disable-slash-commands",
         "--model", model, "--settings", json.dumps(settings)]
    if conversation:
        a += ["--conversation", conversation]
    return a + ["-p", prompt]   # -p takes the next argument: it must come last


def _events(stdout: str) -> list[dict]:
    out = []
    for line in stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def record_of(events: list[dict], model: str) -> dict:
    """The run-record fields (as run.run_turn writes them for claude -p) from agy's stream."""
    conv = next((e.get("conversation_id") for e in events if e.get("event") == "init"), None)
    calls, order, steps = {}, [], []
    result = {}
    for e in events:
        if e.get("event") == "result":
            result = e.get("result") or {}
            continue
        su = e.get("step_update") or {}
        if not su or (conv and su.get("conversation_id") not in (None, conv)):
            continue   # a subagent's own steps
        if su.get("step_type") == "agent_response" and su.get("state") == "DONE" and su.get("usage"):
            steps.append(su["usage"])
        if su.get("step_type") != "tool":
            continue
        key = su.get("step_index")
        info = su.get("tool_info") or {}
        params = info.get("parameters") or {}
        native = su.get("tool_name") or info.get("name") or ""
        if native == "call_mcp_tool":
            tool = (params.get("ToolName") if params.get("ServerName") == SERVER
                    else f"{params.get('ServerName')}/{params.get('ToolName')}")
            args = params.get("Arguments") or {}
        elif native.startswith(f"mcp_{SERVER}_"):   # an eager MCP tool is a native function
            tool, args = native.removeprefix(f"mcp_{SERVER}_"), params
        elif native == "view_file" and "/antigravity-cli/mcp/" in json.dumps(params):
            tool, args = "ToolSearch", params   # loading a lazy tool's schema, as Claude's ToolSearch
        else:
            tool, args = NATIVE_TO_CLAUDE.get(native, native), params
        if key not in calls:
            calls[key] = {"tool": tool, "args": args, "out": "", "out_chars": 0, "is_error": False,
                          "native": native}
            order.append(key)
        if su.get("state") in ("DONE", "ERROR"):
            c = calls[key]
            if su["state"] == "ERROR":
                err = info.get("error") or {}
                c.update(out=err.get("message", ""), is_error=True)
            else:
                c["out"] = info.get("output", "") if isinstance(info.get("output"), str) else json.dumps(info.get("output"))
            c["out_chars"] = len(c["out"])
    trace = [calls[k] for k in order]
    u = result.get("usage") or {}
    last = steps[-1] if steps else {}
    usage = {"model": model, "duration_ms": int((result.get("duration_seconds") or 0) * 1000),
             "num_turns": result.get("num_turns"), "input_tokens": u.get("input_tokens"),
             "output_tokens": u.get("output_tokens"), "thinking_tokens": u.get("thinking_tokens"),
             "total_cost_usd": None, "cache_read": u.get("cache_read_tokens"), "cache_created": 0,
             "context": (last.get("input_tokens") or 0) + (last.get("cache_read_tokens") or 0) or None,
             "denials": len(result.get("denied_actions") or [])}
    model_usage = {model: {"inputTokens": u.get("input_tokens") or 0,
                           "outputTokens": (u.get("output_tokens") or 0) + (u.get("thinking_tokens") or 0),
                           "cacheReadInputTokens": u.get("cache_read_tokens") or 0,
                           "cacheCreationInputTokens": 0}} if u else {}
    answer = (result.get("response") or "").strip()
    status = result.get("status") or ""
    ok = status == "SUCCESS" and bool(answer)
    kind = "ok" if ok else ("empty" if status == "SUCCESS" else (status.lower() or "no-result"))
    return {"conversation_id": conv, "ok": ok, "kind": kind, "answer": answer if ok else "",
            "error": "" if ok else (answer or status or "no result event"), "trace": trace,
            "num_turns": result.get("num_turns"), "usage": usage, "model_usage": model_usage,
            "cli_cost_usd": None, "permission_denials": result.get("denied_actions") or []}


def run_turn(claude, mcp_server_cfg: dict, mcp_file: GlobalMcpConfig, ws: Path, conversation: str | None,
             prompt: str, env: dict, timeout: float) -> dict:
    """One agy turn. Returns the record fields plus `secs`, `stderr_tail`."""
    mcp_file.write(mcp_server_cfg, mcp_tools(claude))
    a = argv(claude.model, permissions(claude), conversation, prompt)
    t0 = time.time()
    try:
        p = subprocess.run(a, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           cwd=ws, env=env, timeout=timeout)
        stdout, stderr = p.stdout, p.stderr
        rec = record_of(_events(stdout), claude.model)
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout if isinstance(exc.stdout, str) else ""
        stderr = ""
        rec = record_of(_events(stdout), claude.model)
        rec.update(ok=False, kind="timeout", answer="", error=f"timeout after {timeout}s")
    rec["secs"] = round(time.time() - t0, 1)
    rec["stderr_tail"] = stderr.strip()[-600:]
    return rec
