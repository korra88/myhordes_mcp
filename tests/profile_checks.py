"""Plain-assert checks of scripts/profile.py and scripts/night.py (no pytest):
    .venv/bin/python tests/profile_checks.py

Everything runs on a temporary towns/ with invented players; the real towns/ is not touched
and there is no network (night.py runs on a frozen eval fixture when one is present).
"""

import gzip
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
import set_town as st   # noqa: E402


def night_check() -> None:
    """scripts/night.py on eval fixture 8299-d22, in this (fresh) process: tests/offline.py
    serves Fata from the frozen files and exits if the real towns/ is touched."""
    import asyncio
    from datetime import timedelta
    sys.path.insert(0, str(ROOT / "tests"))
    from offline import offline
    fixture = ROOT / "towns" / "_eval" / "fixtures" / "8299-d22"
    towns = [(d.name, json.loads((d / "cache" / "_meta.json").read_text())["town_id"])
             for d in sorted((fixture / "towns").iterdir()) if (d / "cache" / "_meta.json").exists()]
    with offline(fixture, towns, 8299, prefix="night-check-", clock_after=timedelta(minutes=10)) as run:
        import night   # scripts/night.py: imports the server code, so only after the patches
        out = asyncio.run(night.night_text(8299))
        lines = out.split("\n")
        assert len(out) <= 800 and len(lines) == 4, out
        assert lines[0].startswith("Autor") and " — day 22, " in lines[0] and "(10 min ago)" in lines[0], lines[0]
        assert lines[1].startswith("Defense ") and " vs tonight: " in lines[1], lines[1]
        assert lines[2].startswith("Gate: ") and " · Well " in lines[2] and " · Bank water " in lines[2], lines[2]
        assert lines[3].startswith("Outside: "), lines[3]
        # Error from the client is shown as it is; nothing was fetched from the network.
        from myhordes_mcp.fata import client
        async def broken(*a, **k):
            return {"error": "Fata Morgana returned HTTP 503"}
        client.fetch_town_data = broken
        assert asyncio.run(night.night_text(8299)) == "Error: Fata Morgana returned HTTP 503"
        print(out)


if "--night" in sys.argv:
    night_check()
    sys.exit(0)

# `profile` is also a standard library module name: load the script under another one.
spec = importlib.util.spec_from_file_location("profile_cmd", ROOT / "scripts" / "profile.py")
pf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pf)

TMP = Path(tempfile.mkdtemp(prefix="profile-checks-"))
st.TOWNS_DIR = TMP
st.USER_TOWNS_DIR = TMP / "_user_towns"
st.CURRENT_TOWN_FILE = TMP / "_current_town"
pf.now = lambda: datetime(2026, 11, 26, 18, 2, tzinfo=pf.TZ)

U = "100000000000000001"
V = "100000000000000002"


def town(folder: str, tid: int, name: str, day: int, citizens: list[tuple[str, str, bool]]) -> None:
    cache = TMP / folder / "cache"
    cache.mkdir(parents=True)
    (cache / "_meta.json").write_text(json.dumps({"town_id": tid, "town_name": name, "season": 19, "current_day": day}))
    raw = {"town_info": {"day": day},
           "town_citizens": [{"name": n, "job": j, "dead": d, "out": False, "x": 0, "y": 0} for n, j, d in citizens]}
    (cache / f"day-{day:02d}.towndata.live.json.gz").write_bytes(gzip.compress(json.dumps(raw).encode()))
    # An older day with another job: the newest day must win.
    old = {"town_info": {"day": day - 1}, "town_citizens": [{"name": n, "job": "basic"} for n, _, _ in citizens]}
    (cache / f"day-{day - 1:02d}.towndata.json.gz").write_bytes(gzip.compress(json.dumps(old).encode()))


town("s19-alpha", 1111, "Alpha Town", 22, [("Korra", "shield", False), ("Tester", "dig", True)])
town("s19-beta", 2222, "Beta Town", 5, [("Other", "vest", False)])
(TMP / "_current_town").write_text("1111\n")


def run(*args) -> str:
    """The script's main() with captured stdout; returns what the player would read."""
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = pf.main(list(args))
    return f"{rc}|{buf.getvalue().rstrip()}"


def profile(user=U) -> dict:
    return json.loads((TMP / "_bot" / "profiles" / f"{user}.json").read_text())


def builds(folder="s19-alpha") -> list:
    return json.loads((TMP / folder / "declared-builds.json").read_text())


# --- parsing: leniency and validation ----------------------------------------
P = pf.parse_skills
assert P("S1U2P3E4R1") == {"S": 1, "U": 2, "P": 3, "E": 4, "R": 1}
assert P("s1 u2 p3 e4 r1") == P("S1, U2, P3, E4, R1") == P("S1U2P3E4R1")
assert P("E4 R1") == {"S": 1, "U": 1, "P": 1, "E": 4, "R": 1}          # the others at 1
assert P("r3") == {"S": 1, "U": 1, "P": 1, "E": 1, "R": 3}
for bad in ("", "  ", "E5", "E0", "X2", "E2 E3", "hello", "E", "E2 junk", "E2\nR3 x"):
    try:
        P(bad)
        raise AssertionError(f"accepted {bad!r}")
    except pf.Refused:
        pass
assert pf.power_points(P("S1U2P3E4R1")) == 6 and pf.power_points(P("E4")) == 3
assert pf.skills_code(P("E4 R1")) == "S1 U1 P1 E4 R1"
assert pf.parse_name(" Korra ") == "Korra" and pf.parse_name("Ana-Maria_2.x") == "Ana-Maria_2.x"
assert pf.parse_name("Élodie") == "Élodie"
for bad in ("", "a b", "x" * 33, "a\nb", "<@123>", "a|b", "a:b", "a`b"):
    try:
        pf.parse_name(bad)
        raise AssertionError(f"accepted {bad!r}")
    except pf.Refused:
        pass
assert pf.parse_slots("7") == 7 and pf.parse_slots(" 0 ") == 0
for bad in ("", "-1", "x", "21", "7.5", "²"):
    try:
        pf.parse_slots(bad)
        raise AssertionError(f"accepted {bad!r}")
    except pf.Refused:
        pass

# --- user id: digits only; unknown command --------------------------------
assert run("show", "--user", "../x").startswith("2|Not a Discord user id")
assert run("show", "--user", "12a").startswith("2|")
assert run("bogus", "--user", U).startswith("2|Usage")
assert run("set-name", "--user", U).startswith("1|")                     # empty value refused
assert run("show", "--user", U, "extra").startswith("2|Usage")           # show takes no value

# --- empty profile ------------------------------------------------------------
assert run("render", "--user", U) == "0|"                                # nothing: no line
assert "know nothing" in run("show", "--user", U)
assert run("clear", "--user", U) == "0|You have no profile saved."

# --- set-name alone: no log, no town tie ---------------------------------------
out = run("set-name", "--user", U, "Korra")
assert out.startswith("0|Your in-game name is now Korra.") and "/profile-clear" in out, out
assert profile()["name"] == "Korra" and "skills" not in profile()
assert not (TMP / "s19-alpha" / "declared-builds.json").exists()
# The job comes from the newest archived day (shield = Guardian), by name, any case.
assert run("render", "--user", U) == "0|Korra · job Guardian (Fata, town 1111 day 22)"
# Name only in the shared town; no skills yet. Another case still matches.
run("set-name", "--user", U, "KORRA")
assert run("render", "--user", U).startswith("0|KORRA · job Guardian"), run("render", "--user", U)
run("set-name", "--user", U, "Korra")

# --- set-build: parsed echo, Power-point warning, log -----------------------
out = run("set-build", "--user", U, "s1 u2 p3 e4 r1")
assert out.startswith("0|Build saved: Strategist 1, University 2, Prepared 3, Enduring 4, Reclusive 1."), out
assert "That is 6 Power points" in out and "Recorded in the log of Alpha Town." in out, out
assert "1111" not in out and str(TMP) not in out and U not in out         # no ids, no paths
assert profile()["skills"] == {"S": 1, "U": 2, "P": 3, "E": 4, "R": 1}
assert (profile()["town_id"], profile()["build_day"], profile()["updated"]) == (1111, 22, "2026-11-26T18:02:00+01:00")
assert builds() == [{"ts": "2026-11-26T18:02:00+01:00", "day": 22, "name": "Korra", "job": "Guardian",
                     "skills": {"S": 1, "U": 2, "P": 3, "E": 4, "R": 1}, "slots": None}], builds()
assert U not in (TMP / "s19-alpha" / "declared-builds.json").read_text()  # in-game name only
out = run("set-build", "--user", U, "E2")
assert "Power points" not in out and "Enduring 2" in out, out            # 1 point: no warning
# The same declaration again is not logged twice.
n = len(builds())
run("set-build", "--user", U, "E2")
assert len(builds()) == n

# --- set-slots, render with everything -----------------------------------------
out = run("set-slots", "--user", U, "7")
assert out.startswith("0|Free rucksack slots saved: 7. Recorded in the log of Alpha Town."), out
assert builds()[-1]["slots"] == 7 and builds()[-1]["skills"]["E"] == 2
assert run("render", "--user", U) == ("0|Korra · job Guardian (Fata, town 1111 day 22) · "
                                      "skills S1 U1 P1 E2 R1 (declared day 22 of town 1111) · 7 free rucksack slots")
assert "Change it with" in run("show", "--user", U)

# --- other town: the profile says so ---------------------------------------
(TMP / "_user_towns").mkdir()
(TMP / "_user_towns" / U).write_text("2222")
out = run("render", "--user", U)
assert "job not found in the town's data" in out and "NOT for this town (2222):" in out and "town 1111; do not use them until the player confirms" in out, out
(TMP / "_user_towns" / U).unlink()

# --- town rule: shared default only if the name is a citizen --------------------
out = run("set-name", "--user", V, "Stranger")
out = run("set-build", "--user", V, "U3")
assert "not recorded in a town log" in out and "/set-my-town" in out, out
assert profile(V)["town_id"] is None and profile(V)["build_day"] is None   # unresolved: empty
assert len(builds()) == 3, builds()                                         # nothing added
run("set-name", "--user", V, "Tester")                                      # a dead citizen counts
assert profile(V)["town_id"] == 1111 and builds()[-1]["name"] == "Tester" and builds()[-1]["job"] == "Scavenger"
assert run("render", "--user", V).startswith("0|Tester · job Scavenger (Fata, town 1111 day 22) · skills S1 U3 P1 E1 R1")
# No name at all: build saved, no log, the reply says how to fix it.
run("clear", "--user", V)
out = run("set-build", "--user", V, "E3")
assert "/set-name" in out and not any(b["skills"]["E"] == 3 and b["name"] != "Korra" for b in builds()), out
assert run("render", "--user", V).startswith("0|name not set · ")
# The user's own town is used without the name check (the folder must exist to log).
(TMP / "_user_towns" / V).write_text("2222")
run("set-name", "--user", V, "Newcomer")
out = run("set-slots", "--user", V, "5")
assert "Recorded in the log of Beta Town." in out and builds("s19-beta")[-1]["name"] == "Newcomer", out
# A user town with no archive folder: saved, tied to the id, not logged.
(TMP / "_user_towns" / V).write_text("9999")
out = run("set-slots", "--user", V, "5")
assert profile(V)["town_id"] == 9999 and profile(V)["build_day"] is None and "not recorded" in out, out

# --- clear --------------------------------------------------------------------
assert run("clear", "--user", U) == "0|Your profile is deleted."
assert run("render", "--user", U) == "0|"
assert builds()                                                             # the town log stays

# --- atomic write leaves no temp files ----------------------------------------
assert not [f for f in (TMP / "_bot" / "profiles").iterdir() if f.name.startswith("._")]

# --- the job map equals the server's ------------------------------------------
from myhordes_mcp.fata.towndata import JOB_NAMES, TOWNDATA_JOBS   # noqa: E402
assert pf.JOBS == {**JOB_NAMES, **TOWNDATA_JOBS}, "scripts/profile.py JOBS differs from towndata.py"

# --- as a subprocess, the way the listener runs it ------------------------------
proc = subprocess.run([sys.executable, str(ROOT / "scripts" / "profile.py"), "show", "--user", "../x"],
                      capture_output=True, text=True)
assert proc.returncode == 2 and "Not a Discord user id" in proc.stdout, proc

# --- night.py on a frozen eval fixture: a fresh process, offline, no network ------
fixture = ROOT / "towns" / "_eval" / "fixtures" / "8299-d22"
if fixture.is_dir():
    proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--night"], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    print(proc.stdout.rstrip())
else:
    print("(no eval fixture 8299-d22: night.py check skipped)")

print("profile checks OK")
