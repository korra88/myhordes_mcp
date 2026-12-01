"""Plain-assert checks of the town-refresh skip rule (no pytest):  .venv/bin/python tests/refresh_checks.py

fata/refresh.py:ended_reason on synthetic towns in a temp towns/ folder (the real towns/ is
only read, for town 8299, which ended on day 33). No request: the skip rule reads the archive.
"""

import gzip
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from myhordes_mcp.fata import archive, refresh   # noqa: E402

REAL_TOWNS = archive.TOWNS_DIR
TMP = Path(tempfile.mkdtemp(prefix="refresh-checks-"))
archive.TOWNS_DIR = TMP

UPDATE = "2026-11-25T00:47:12+00:00"
UPDATED = datetime.fromisoformat(UPDATE).timestamp()


def town(town_id: int, *, alive: int | None = 5, update: str | None = UPDATE,
         fetched_hours_after: float = 1.0, final: bool = False) -> None:
    """Store a current-day /towndata as the live fetch of `fetched_hours_after` the update."""
    ti = {"town": town_id, "day": 10, "name": f"Town {town_id}", "season": 19}
    if alive is not None:
        ti["citizen_alive"] = alive
    if update is not None:
        ti["last_game_update"] = update
    archive.save_towndata(town_id, 10, {"town_info": ti}, live=not final, current=True)
    path = archive._towndata_file(archive.cache_path(archive.town_dir(town_id)), 10, not final)
    t = UPDATED + fetched_hours_after * 3600
    os.utime(path, (t, t))
    meta_file = archive.cache_path(archive.town_dir(town_id)) / "_meta.json"
    meta = json.loads(meta_file.read_text())
    assert "fetched_at" in meta, "a current fetch records fetched_at"
    meta["fetched_at"] = int(t)
    meta_file.write_text(json.dumps(meta))


def check(name: str, got, want_skip: bool, contains: str = "") -> None:
    ok = (got is not None) == want_skip and contains in (got or "")
    print(f"{'OK ' if ok else 'FAIL'} {name}: {got}")
    assert ok, name


check("no archive: fetch", refresh.ended_reason(1), False)

town(2, fetched_hours_after=1)
check("fresh data: fetch", refresh.ended_reason(2), False)

town(3, fetched_hours_after=47.9)
check("47.9 h at fetch: fetch", refresh.ended_reason(3), False)

town(4, fetched_hours_after=48.5)
check("48.5 h at fetch: skip", refresh.ended_reason(4), True, "presumed ended")
check("limit is a parameter", refresh.ended_reason(4, stale_hours=72), False)

town(5, alive=0, fetched_hours_after=1)
check("nobody alive: skip at once", refresh.ended_reason(5), True, "no citizen alive")

town(6, alive=None, update=None)
check("old data without the fields: fetch", refresh.ended_reason(6), False)

town(7, update="not a date")
check("unreadable date: fetch", refresh.ended_reason(7), False)

town(8, fetched_hours_after=100, final=True)
check("final file of the current day is read too", refresh.ended_reason(8), True, "100.0 h")

# Meta without fetched_at (archives from before it existed): the file's mtime.
meta_file = archive.cache_path(archive.town_dir(4)) / "_meta.json"
meta = json.loads(meta_file.read_text())
del meta["fetched_at"]
meta_file.write_text(json.dumps(meta))
check("no fetched_at: file mtime", refresh.ended_reason(4), True, "48.5 h")

# Newer data from a user query: the gap at the fetch is small again → refresh restarts.
town(9, fetched_hours_after=100)
assert refresh.ended_reason(9)
archive.save_towndata(9, 10, {"town_info": {"town": 9, "day": 10, "name": "Town 9", "citizen_alive": 5,
                       "last_game_update": datetime.now(timezone.utc).isoformat()}}, live=True, current=True)
check("newer data restarts the refresh", refresh.ended_reason(9), False)

# Real town 8299 (ended day 33: one citizen alive outside, no Fata update since 2026-11-25).
archive.TOWNS_DIR = REAL_TOWNS
if archive.town_dir(8299) is not None:
    raw, stored = archive.latest_towndata(8299)
    gap = (stored - datetime.fromisoformat(raw["town_info"]["last_game_update"]).timestamp()) / 3600
    print(f"     8299: day {raw['town_info']['day']}, alive {raw['town_info'].get('citizen_alive')}, "
          f"{gap:.0f} h old at the stored fetch → {refresh.ended_reason(8299)}")

print("refresh checks: all OK")
