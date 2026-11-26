"""
night.py — /night: tonight at a glance for one Discord user's default town, no model call.

One `fetch_town_data` of the town (the only HTTP path to Fata, with its cache and usage
stats): a person typed the command, so the request is allowed by the game rules. The text
reuses the server's own formatters and stays under 800 characters. Run with the project
venv (it imports the server code), by the listener's slash command:

    .venv/bin/python scripts/night.py --user 1234567890
"""

import asyncio
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

DISCORD_ID = re.compile(r"^\d{1,25}$", re.ASCII)
MAX_CHARS = 800
MAX_NAMES = 10


def updated_text(meta: dict) -> str:
    """'2026-11-21 00:08 (10 min ago)' from the server's 'Data updated:' line, with the
    model-facing staleness warning shortened for a player."""
    from myhordes_mcp.utils.clock import data_updated
    first = data_updated(meta).split("\n")[0]
    head, sep, warn = first.partition(" — ")
    head = head.removeprefix("Data updated: ")
    if sep:
        head += " — " + ("stale, check the game" if "STALE" in warn else "may be stale")
    return head


def night_lines(data: dict) -> list[str]:
    from myhordes_mcp.fata.risk import gate_line
    from myhordes_mcp.fata.town import gap_text
    from myhordes_mcp.utils.fmt import town_name

    meta, defense, water = data["meta"], data["defense"], data["water"]
    total, est = defense.get("total"), data["estimations"].get("today", {})
    gap = gap_text(total, est) if isinstance(total, int) else None
    if gap is None:
        gap = f"Defense {total if total is not None else '?'}: no attack estimate for tonight yet."
    out = [c for c in data["citizens"] if not c["inside_town"]]
    names = ", ".join(f"{c['name']} {c['coords']}" for c in out[:MAX_NAMES])
    if len(out) > MAX_NAMES:
        names += f", +{len(out) - MAX_NAMES} more"
    return [
        f"{town_name(meta)} — day {meta.get('day', '?')}, {updated_text(meta)}",
        gap,
        f"{gate_line(data)} · Well {water.get('well', '?')} · Bank water {water.get('bank', '?')}",
        f"Outside: {len(out)}" + (f" ({names})" if out else ""),
    ]


async def night_text(town_id: int) -> str:
    from myhordes_mcp.fata.client import fetch_town_data
    data = await fetch_town_data(town_id)
    if data.get("error"):
        return f"Error: {data['error']}"
    text = "\n".join(night_lines(data))
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS - 1] + "…"


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "--user" or not DISCORD_ID.match(argv[1].strip()):
        print(__doc__.strip().split("\n\n")[-1])
        return 2
    os.environ["LISTENER_USER_ID"] = argv[1].strip()   # the server's town resolution reads it
    from myhordes_mcp.utils.config import resolve_town_id
    tid = resolve_town_id()
    if isinstance(tid, str):
        print("No default town is set. Set yours with /set-my-town.")
        return 1
    print(asyncio.run(night_text(tid)))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
