"""
profile.py — A Discord player's profile: in-game name, SUPER skill levels, free rucksack
slots. One file per Discord user, towns/_bot/profiles/<discord id>.json, written only by
this script (run on the Pi by the listener's slash commands). The listener pastes
`render` into the prompt of every turn the player writes in (discord-listener.toml,
[profiles]); `show` is what /profile tells the player.

Standard library only, so it runs without the project's venv. Replies are written for the
Discord user: no file paths, no Discord ids. No network: the job is read at render time from
the newest archived /towndata of the player's town (towns/<folder>/cache/day-NN.towndata*.json.gz).
set-build and set-slots also append to towns/<folder>/declared-builds.json (in-game name, no
Discord id), see docs/town-logs.md.

Usage:
    python3 scripts/profile.py set-name   --user 1234567890 Korra
    python3 scripts/profile.py set-build  --user 1234567890 "S1 U2 P3 E4 R1"
    python3 scripts/profile.py set-slots  --user 1234567890 7
    python3 scripts/profile.py show       --user 1234567890   # for the player (/profile)
    python3 scripts/profile.py render     --user 1234567890   # one line for the prompt, or nothing
    python3 scripts/profile.py clear      --user 1234567890   # delete the profile
"""

import gzip
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import set_town as st  # noqa: E402  town files, DISCORD_ID, find_town (same towns/ paths)

# In-game names end up in a prompt: letters, digits, `_ - .` only (no spaces, no markup).
NAME = re.compile(r"[\w.-]{1,32}")
MAX_SLOTS = 20
GROUPS = {"S": "Strategist", "U": "University", "P": "Prepared", "E": "Enduring", "R": "Reclusive"}
# Beginner is always active; each level above costs one Power point per town: 0, 2 or 4 by
# soul points, plus rare bonus points (wiki Skills.md). More than this is a warning only.
POWER_POINTS_BASE_MAX = 4

# /towndata job key -> display name: a copy of TOWNDATA_JOBS + JOB_NAMES in
# src/myhordes_mcp/fata/towndata.py (this script cannot import the package); the check
# tests/profile_checks.py fails when they differ.
JOBS = {
    "shield": "Guardian", "dig": "Scavenger", "vest": "Scout", "book": "Survivalist",
    "tamer": "Tamer", "tech": "Technician", "shaman": "Shaman", "basic": "Resident",
    "none": "Resident", "guardian": "Guardian", "hunter": "Scout", "collec": "Scavenger",
    "survivalist": "Survivalist",
}
ARCHIVE = re.compile(r"^day-(\d+)\.towndata(\.live)?\.json\.gz$")
TZ = ZoneInfo("Europe/Paris")


class Refused(Exception):
    """A value the player must fix: the message goes to Discord as it is."""


def now() -> datetime:
    return datetime.now(TZ)


# --- file helpers -----------------------------------------------------------

def write_json_atomic(path: Path, data) -> None:
    """Atomic like set_town.py: the listener may render while a command writes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f"._{path.name}.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, path)


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def profile_path(user: str) -> Path:
    return st.TOWNS_DIR / "_bot" / "profiles" / f"{user}.json"


def load_profile(user: str) -> dict:
    data = read_json(profile_path(user), {})
    return data if isinstance(data, dict) else {}


# --- parsing and validation -------------------------------------------------

def parse_name(text: str) -> str:
    name = text.strip()
    if not NAME.fullmatch(name):
        raise Refused(f"{text.strip()[:40]!r} is not an in-game name: use 1-32 letters, digits, "
                      "or the signs _ - . (no spaces).")
    return name


def parse_skills(text: str) -> dict[str, int]:
    """'S1U2P3E4R1', 's1 u2 p3 e4 r1', 'E4 R1' -> {S,U,P,E,R: level 1-4}. A group not
    written is level 1 (Beginner is always active)."""
    rest = text.strip().upper()
    skills: dict[str, int] = {}
    pos = 0
    token = re.compile(r"[\s,;/+-]*([A-Z])\s*(\d+)")
    while pos < len(rest):
        m = token.match(rest, pos)
        if not m:
            if rest[pos:].strip(" ,;/+-"):
                raise Refused(f"I could not read {text.strip()[:40]!r}. Write the five SUPER groups "
                              "with a level 1-4 each, like S1 U2 P3 E4 R1; groups you leave out count as 1.")
            break
        group, level = m.group(1), int(m.group(2))
        if group not in GROUPS:
            raise Refused(f"{group} is not a SUPER group: use S (Strategist), U (University), "
                          "P (Prepared), E (Enduring), R (Reclusive).")
        if group in skills:
            raise Refused(f"{group} is written twice.")
        if not 1 <= level <= 4:
            raise Refused(f"{group}{level}: a level is 1 to 4.")
        skills[group] = level
        pos = m.end()
    if not skills:
        raise Refused("No skills given. Write them like S1 U2 P3 E4 R1; groups you leave out count as 1.")
    return {g: skills.get(g, 1) for g in GROUPS}


def parse_slots(text: str) -> int:
    t = text.strip()
    if not (t.isascii() and t.isdigit()) or int(t) > MAX_SLOTS:
        raise Refused(f"{t[:20]!r} is not a number of free rucksack slots (0 to {MAX_SLOTS}).")
    return int(t)


def power_points(skills: dict[str, int]) -> int:
    return sum(level - 1 for level in skills.values())


def skills_code(skills: dict[str, int]) -> str:
    return " ".join(f"{g}{skills[g]}" for g in GROUPS)


def skills_words(skills: dict[str, int]) -> str:
    return ", ".join(f"{GROUPS[g]} {skills[g]}" for g in GROUPS)


# --- towns and jobs ----------------------------------------------------------

def read_town_id(path: Path) -> int | None:
    try:
        text = path.read_text().strip()
    except OSError:
        return None
    return int(text) if st.TOWN_ID.match(text) else None


def latest_towndata(folder: str) -> dict | None:
    """Newest archived /towndata of a towns/ folder (highest day; the final file beats .live
    when both exist for a day, by modification time), or None."""
    best = None
    for f in (st.TOWNS_DIR / folder / "cache").glob("day-*.towndata*.json.gz"):
        m = ARCHIVE.match(f.name)
        if m:
            try:
                key = (int(m.group(1)), f.stat().st_mtime)
            except OSError:
                continue
            if best is None or key > best[0]:
                best = (key, f)
    if best is None:
        return None
    try:
        data = json.loads(gzip.decompress(best[1].read_bytes()))
    except (OSError, ValueError, EOFError):
        return None
    return data if isinstance(data, dict) else None


def find_citizen(raw: dict | None, name: str) -> dict | None:
    """The citizen called `name` (exact, case-insensitive; the dead count) in towndata."""
    if not raw or not name:
        return None
    for c in raw.get("town_citizens") or []:
        if isinstance(c, dict) and str(c.get("name", "")).lower() == name.lower():
            return c
    return None


def town_id_of(user: str, name: str) -> int | None:
    mine = read_town_id(st.USER_TOWNS_DIR / user)
    if mine is not None:
        return mine
    shared = read_town_id(st.CURRENT_TOWN_FILE)
    if shared is None or not name:
        return None
    found = st.find_town(shared)
    return shared if found and find_citizen(latest_towndata(found[0]), name) else None


def job_of(raw: dict | None, name: str) -> str | None:
    c = find_citizen(raw, name)
    if not c:
        return None
    key = c.get("job") or ""
    return JOBS.get(key) or key or "unknown"


# --- town log ----------------------------------------------------------------

def log_declared(folder: str, entry: dict) -> None:
    """Append to towns/<folder>/declared-builds.json (not when the last entry of that name
    says the same: a repeated command must not fill the log)."""
    path = st.TOWNS_DIR / folder / "declared-builds.json"
    log = read_json(path, [])
    if not isinstance(log, list):
        log = []
    same = ("name", "skills", "slots")
    for last in reversed(log):
        if isinstance(last, dict) and last.get("name") == entry["name"]:
            if all(last.get(k) == entry.get(k) for k in same):
                return
            break
    log.append(entry)
    write_json_atomic(path, log)


# --- commands ----------------------------------------------------------------

def stamp(profile: dict, user: str) -> tuple[str, str | None]:
    """Tie the profile to the town it is declared for and return (town text for the reply,
    folder to log in or None). Updates town_id / build_day / updated in place."""
    name = profile.get("name", "")
    tid = town_id_of(user, name)
    found = st.find_town(tid) if tid else None
    profile["town_id"] = tid
    profile["build_day"] = found[1].get("current_day") if found else None
    profile["updated"] = now().isoformat(timespec="seconds")
    return (found[1].get("town_name") or str(tid)) if found else "", found[0] if found else None


def record(profile: dict, folder: str | None) -> bool:
    """Log the declaration in the town's declared-builds.json; True if written."""
    if not folder or not profile.get("name"):
        return False
    raw = latest_towndata(folder)
    log_declared(folder, {
        "ts": profile["updated"], "day": profile.get("build_day"), "name": profile["name"],
        "job": job_of(raw, profile["name"]), "skills": profile.get("skills"), "slots": profile.get("slots"),
    })
    return True


def not_logged_note(profile: dict) -> str:
    if not profile.get("name"):
        return ("It is not recorded in a town log yet: tell me your in-game name with /set-name "
                "(and set your town with /set-my-town).")
    return ("It is not recorded in a town log: I do not find you in the default town. "
            "Set your own town with /set-my-town and send this again.")


TAIL = " See it with /profile, delete it with /profile-clear."


def cmd_set_name(user: str, value: str) -> str:
    name = parse_name(value)
    profile = load_profile(user)
    profile["name"] = name
    logged = False
    if profile.get("skills") or profile.get("slots") is not None:
        _, folder = stamp(profile, user)
        logged = record(profile, folder)
    else:
        profile["updated"] = now().isoformat(timespec="seconds")
    write_json_atomic(profile_path(user), profile)
    text = f"Your in-game name is now {name}."
    if logged:
        text += " Your declared build is recorded in the town log under this name."
    return text + TAIL


def declared(profile: dict, town_text: str, logged: bool) -> str:
    if logged:
        return f" Recorded in the log of {town_text}."
    return " " + not_logged_note(profile)


def cmd_set_build(user: str, value: str) -> str:
    skills = parse_skills(value)
    profile = load_profile(user)
    profile["skills"] = skills
    town_text, folder = stamp(profile, user)
    logged = record(profile, folder)
    write_json_atomic(profile_path(user), profile)
    text = f"Build saved: {skills_words(skills)}."
    pp = power_points(skills)
    if pp > POWER_POINTS_BASE_MAX:
        text += (f" That is {pp} Power points; the usual maximum is {POWER_POINTS_BASE_MAX} "
                 "(bonus points exist), so check it.")
    return text + declared(profile, town_text, logged) + TAIL


def cmd_set_slots(user: str, value: str) -> str:
    slots = parse_slots(value)
    profile = load_profile(user)
    profile["slots"] = slots
    town_text, folder = stamp(profile, user)
    logged = record(profile, folder)
    write_json_atomic(profile_path(user), profile)
    return (f"Free rucksack slots saved: {slots}." + declared(profile, town_text, logged) + TAIL)


def render(user: str) -> str:
    """One line for the prompt, '' for a player with no profile."""
    p = load_profile(user)
    if not p:
        return ""
    name = p.get("name") or ""
    parts = [name or "name not set"]
    here = town_id_of(user, name)
    found = st.find_town(here) if here else None
    if name:
        raw = latest_towndata(found[0]) if found else None
        job = job_of(raw, name)
        if job:
            day = (raw or {}).get("town_info", {}).get("day") or found[1].get("current_day")
            parts.append(f"job {job} (Fata, town {here} day {day})")
        else:
            parts.append("job not found in the town's data")
    build = []
    if p.get("skills"):
        s = {g: p["skills"].get(g, 1) for g in GROUPS}
        build.append(f"skills {skills_code(s)}")
    if p.get("slots") is not None:
        build.append(f"{p['slots']} free rucksack slots")
    other = bool(build) and here and p.get("town_id") and p["town_id"] != here
    if other:
        # Skills and slots are per town (Power points, bags found). Shown as values the model may
        # use, they were used: bot eval P3 2026-11-26, 3/3 planned with the other town's E3 and
        # 6 slots despite a trailing "ask whether it still holds". So they go inside the warning.
        day = f" day {p['build_day']} of" if p.get("build_day") else ""
        parts.append(f"NOT for this town ({here}): {' and '.join(build)} were declared for{day} town {p['town_id']}; "
                     "do not use them until the player confirms they still hold (or runs /set-build, /set-slots)")
    else:
        if p.get("skills"):
            where = f"town {p['town_id']}" if p.get("town_id") else "no town"
            day = f" day {p['build_day']} of" if p.get("build_day") else ""
            build[0] += f" (declared{day} {where})"
        parts += build
    return " · ".join(parts)


def cmd_show(user: str) -> str:
    line = render(user)
    if not line:
        return ("I know nothing about you yet. Set what you want with /set-name (in-game name), "
                "/set-build (skills, like S1 U2 P3 E4 R1) and /set-slots (free rucksack slots).")
    return (f"{line}\nChange it with /set-name, /set-build, /set-slots. Delete everything with /profile-clear.")


def cmd_clear(user: str) -> str:
    path = profile_path(user)
    if not path.exists():
        return "You have no profile saved."
    path.unlink()
    return "Your profile is deleted."


COMMANDS = {"set-name": cmd_set_name, "set-build": cmd_set_build, "set-slots": cmd_set_slots}
NO_VALUE = {"show": cmd_show, "render": render, "clear": cmd_clear}


def main(argv: list[str]) -> int:
    usage = __doc__.strip().split("\n\n")[-1]
    if len(argv) < 3 or argv[0] not in COMMANDS | NO_VALUE or argv[1] != "--user":
        print(usage)
        return 2
    cmd, user, value = argv[0], argv[2].strip(), " ".join(argv[3:])
    if not st.DISCORD_ID.match(user):
        print(f"Not a Discord user id: {user[:30]!r} (expected digits only).")
        return 2
    try:
        if cmd in NO_VALUE:
            if value.strip():
                print(usage)
                return 2
            out = NO_VALUE[cmd](user)
        else:
            out = COMMANDS[cmd](user, value)
    except Refused as e:
        print(e)
        return 1
    if out:
        print(out)
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
