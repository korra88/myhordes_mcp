"""Unit checks of agy_backend.record_of on a synthetic agy stream (shapes measured with agy 1.5.18).
No model call. Run: .venv/bin/python tests/bot_eval/agy_checks.py (make bot-eval-agy-checks)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agy_backend as A  # noqa: E402

CONV = "c-main"


def step(i, state, stype, **kw):
    return {"event": "step_update", "step_update": {"conversation_id": kw.pop("conv", CONV), "step_index": i,
                                                    "state": state, "step_type": stype, **kw}}


EVENTS = [
    {"event": "init", "conversation_id": CONV, "init": {"model": "m", "tools": []}},
    step(0, "DONE", "user_input"),
    step(1, "DONE", "agent_response", usage={"input_tokens": 100, "output_tokens": 5, "cache_read_tokens": 0}),
    # lazy MCP call
    step(2, "ACTIVE", "tool", tool_name="call_mcp_tool",
         tool_info={"name": "call_mcp_tool", "parameters": {"ServerName": "myhordes", "ToolName": "get_buildings",
                                                            "Arguments": {"detail": "summary"}}}),
    step(2, "DONE", "tool", tool_name="call_mcp_tool",
         tool_info={"name": "call_mcp_tool", "parameters": {"ServerName": "myhordes", "ToolName": "get_buildings",
                                                            "Arguments": {"detail": "summary"}}, "output": "B out"}),
    # eager MCP tool (native function)
    step(3, "DONE", "tool", tool_name="mcp_myhordes_get_bank_inventory",
         tool_info={"name": "mcp_myhordes_get_bank_inventory", "parameters": {"detail": "summary"}, "output": "bank"}),
    # denied shell
    step(4, "ERROR", "tool", tool_name="run_command",
         tool_info={"name": "run_command", "parameters": {"CommandLine": "ls"},
                    "error": {"type": "TOOL_ERROR", "message": "permission check failed"}}),
    # schema read = ToolSearch
    step(5, "DONE", "tool", tool_name="view_file",
         tool_info={"name": "view_file", "parameters": {"AbsolutePath": "/h/.gemini/antigravity-cli/mcp/myhordes/x.json"},
                    "output": "{}"}),
    # a subagent's step: ignored
    step(0, "DONE", "tool", conv="c-sub", tool_name="mcp_myhordes_get_scout_map",
         tool_info={"name": "mcp_myhordes_get_scout_map", "parameters": {}, "output": "map"}),
    step(6, "DONE", "agent_response", text_delta="hi",
         usage={"input_tokens": 50, "output_tokens": 7, "cache_read_tokens": 400}),
    {"event": "result", "result": {"conversation_id": CONV, "status": "SUCCESS", "response": "Answer.\n",
                                   "duration_seconds": 2.5, "num_turns": 1,
                                   "usage": {"input_tokens": 150, "output_tokens": 12, "thinking_tokens": 3,
                                             "cache_read_tokens": 400},
                                   "denied_actions": [{"action": "command", "display_name": "Bash"}]}},
]


def main() -> int:
    r = A.record_of(EVENTS, "m")
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append(f"{name}: got {got!r}, want {want!r}")

    check("conversation", r["conversation_id"], CONV)
    check("ok", (r["ok"], r["kind"], r["answer"]), (True, "ok", "Answer."))
    check("tools", [c["tool"] for c in r["trace"]], ["get_buildings", "get_bank_inventory", "Bash", "ToolSearch"])
    check("args", r["trace"][0]["args"], {"detail": "summary"})
    check("out", (r["trace"][0]["out"], r["trace"][0]["out_chars"]), ("B out", 5))
    check("error", (r["trace"][2]["is_error"], r["trace"][2]["out"]), (True, "permission check failed"))
    check("native kept", r["trace"][2]["native"], "run_command")
    check("denials", len(r["permission_denials"]), 1)
    check("usage", (r["usage"]["input_tokens"], r["usage"]["output_tokens"], r["usage"]["cache_read"],
                    r["usage"]["context"]), (150, 12, 400, 450))
    check("model_usage", r["model_usage"]["m"]["outputTokens"], 15)

    empty = A.record_of([{"event": "result", "result": {"status": "SUCCESS", "response": ""}}], "m")
    check("empty answer", (empty["ok"], empty["kind"]), (False, "empty"))
    check("no result", A.record_of([], "m")["kind"], "no-result")

    perms = A.permissions(type("C", (), {"allowed_tools": ("mcp__myhordes__get_buildings", "Read"),
                                         "read_allow": ("knowledge",), "cwd": "/r"})())
    check("allow", perms["permissions"]["allow"], ["mcp(myhordes/get_buildings)", "read_file(/r/knowledge)"])
    check("deny", perms["permissions"]["deny"], ["command(*)", "write_file(*)"])
    check("argv -p last", A.argv("m", {}, "cid", "hello")[-2:], ["-p", "hello"])

    for f in fails:
        print("FAIL", f)
    print(f"agy_checks: {'FAIL' if fails else 'ok'} ({len(fails)} failure(s))")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
