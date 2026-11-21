"""Compare the listener's allowed_tools with the tools this MCP server exposes.

    python3 scripts/check_toml.py [discord-listener.toml]

For each tier: server tools missing from allowed_tools (new tools the bot cannot call) and
allowed mcp__myhordes__ entries the server no longer has (retired tools). Exit 1 when a
tier lacks a server tool or names a retired one. Run it after every pull that changes
the tools (CHANGELOG.md, "Upgrade notes").
"""

import asyncio
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import main  # noqa: E402

PREFIX = "mcp__myhordes__"
# Server tools the Discord bot is not given on purpose: the terminal skills use them.
TERMINAL_ONLY = {"map_bank_to_dump_sheet"}   # /update-garbage-dump-list


def tiers(conf: dict) -> dict[str, list[str]]:
    out = {"[claude]": conf.get("claude", {}).get("allowed_tools", [])}
    pub = conf.get("public", {}).get("claude")
    if pub is not None:
        out["[public.claude]"] = pub.get("allowed_tools", [])
    return out


def main_cli(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else ROOT / "discord-listener.toml"
    conf = tomllib.loads(path.read_text(encoding="utf-8"))
    server = {t.name for t in asyncio.run(main.mcp.list_tools())}
    bad = False
    for tier, allowed in tiers(conf).items():
        names = {a[len(PREFIX):] for a in allowed if a.startswith(PREFIX)}
        missing, retired = sorted(server - names - TERMINAL_ONLY), sorted(names - server)
        bad |= bool(missing or retired)
        print(f"{tier}: {len(names & server)}/{len(server - TERMINAL_ONLY)} server tools allowed"
              + (f"; missing: {', '.join(missing)}" if missing else "")
              + (f"; retired: {', '.join(retired)}" if retired else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main_cli(sys.argv))
