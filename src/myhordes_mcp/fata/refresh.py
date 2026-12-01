"""One refresh of the active town's files: `make town-refresh`, run by town-refresh.timer.

The only scheduled Fata request of this project (docs/camping-plan.md, Phase F; approved by
the Fata developer, requests carry our user agent). Two fixed runs a day, 00:25 and 01:30
Europe/Paris, for the active town only (towns/_current_town, else FATAMORGANA_TOWN_ID):

  00:25  the attack blocks updates, so the live fetch is the end state of day N
         (camping log input, town log check);
  01:30  if Fata already has day N+1, the town log closes day N and opens N+1 and the
         camping log judges the night; else nothing changes and the next user query does it.

One live fetch through the normal client (archive, CP log, town log, camping log). No
retry, no message to anyone, no game action. Never touches the MyHordes API.

No fetch at all for a town that has ended, judged from the last stored fetch (no request):
no citizen alive, or Fata's data was already more than TOWN_REFRESH_STALE_HOURS (default 48)
old when we fetched it (nobody updates Fata any more: the town is over, or nobody is left to
update it). The gap is measured at our fetch, not now, so a few days without fetches (Pi off)
never stop a live town. A user query that brings newer data restarts the refresh by itself.
"""

import asyncio
import os
import sys
from datetime import datetime

from ..utils.config import env_int, resolve_town_id
from . import archive
from .client import fetch_town_data

STALE_HOURS = env_int("TOWN_REFRESH_STALE_HOURS", 48)


def ended_reason(town_id: int, stale_hours: int = STALE_HOURS) -> str | None:
    """Why the timer should not fetch this town (one line), None to fetch."""
    latest = archive.latest_towndata(town_id)
    if latest is None:
        return None
    raw, stored_at = latest
    ti = raw.get("town_info") or {}
    day = ti.get("day")
    if ti.get("citizen_alive") == 0:
        return f"day {day}: no citizen alive, the town has ended"
    try:
        updated = datetime.fromisoformat(ti["last_game_update"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return None
    gap_h = (stored_at - updated) / 3600
    if gap_h <= stale_hours:
        return None
    return (f"day {day}: Fata data unchanged since {ti['last_game_update']} ({gap_h:.1f} h old at "
            f"the last fetch, limit {stale_hours} h), town presumed ended; a user query that "
            f"brings newer data restarts the refresh")


async def _run() -> int:
    town = resolve_town_id(0)
    if isinstance(town, str):
        print(f"town-refresh: {town}")
        return 1
    reason = ended_reason(town)
    if reason:
        print(f"town-refresh: town {town}: skipped, no request ({reason})")
        return 0
    data = await fetch_town_data(town)
    if data.get("error"):
        # Fata down or rate-limited: log and stop, the next user query catches up.
        print(f"town-refresh: town {town}: {data['error']}")
        return 0
    meta = data["meta"]
    note = meta.get("log_note") or "town log unchanged"
    print(f"town-refresh: town {town} day {meta.get('day')}, data {meta.get('data_time')}; {note}")
    return 0


def main() -> int:
    os.environ["USAGE_STATS_ORIGIN"] = "timer"   # utils/usage_stats.py: label the request
    return asyncio.run(_run())


if __name__ == "__main__":
    sys.exit(main())
