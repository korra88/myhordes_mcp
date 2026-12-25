"""Plain-assert checks of the control point readings (no pytest):  .venv/bin/python tests/cp_checks.py

fata/risk.py:zone_cp / trapped_citizens and fata/cp.py, on the rules of CitizenHandler::getCP:
at most 9 CP per citizen, and 1 more per citizen on the zone when the Guide is there.
"""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from myhordes_mcp.fata import cp   # noqa: E402
from myhordes_mcp.fata.game import max_cp   # noqa: E402
from myhordes_mcp.fata.risk import trapped_citizens, zone_cp   # noqa: E402

n = 0


def check(cond, msg):
    global n
    assert cond, msg
    n += 1


def citizen(cid, name, coords, guide=False):
    return {"id": cid, "name": name, "job": "Resident", "coords": coords, "inside_town": False,
            "is_guide": guide, "last_update_time": 100}


def zone(coords, value, zombies=0, time=200):
    return {"coords": coords, "cp": value, "zombies": zombies, "updated_day": 5, "updated_on": time}


# Guardian, Prepared (Master), Car Door: 2 + 4 + 2 + 1. The Guide adds 1 per citizen, the Guide included.
check(max_cp(1) == 9 and max_cp(3) == 27, max_cp(1))
check(max_cp(1, guide=True) == 10 and max_cp(4, guide=True) == 40, max_cp(4, guide=True))

ann, bob, gil = citizen(1, "Ann", "[3|0]"), citizen(2, "Bob", "[3|0]"), citizen(3, "Gil", "[3|0]", guide=True)
check(zone_cp(zone("[3|0]", 9), [ann]) == 9, "9 CP alone is a real reading")
check(zone_cp(zone("[3|0]", 10), [ann]) is None, "10 CP alone: somebody left")
check(zone_cp(zone("[3|0]", 10), [gil]) == 10, "the Guide alone can have 10")
check(zone_cp(zone("[3|0]", 20), [ann, gil]) == 20, "20 = 2 x 9 + the Guide's 2")
check(zone_cp(zone("[3|0]", 21), [ann, gil]) is None, "21 with 2 citizens: somebody left")

# 9 CP hold 9 zombies: no warning; 10 zombies: trapped, with the exact CP.
town = {"citizens": [ann], "zones": [zone("[3|0]", 9, zombies=9)], "gate": "open"}
check(trapped_citizens(town) == [], trapped_citizens(town))
town["zones"][0]["zombies"] = 10
hits = trapped_citizens(town)
check(len(hits) == 1 and hits[0]["cp_min"] == 9 and hits[0]["cp_exact"], hits)

with tempfile.TemporaryDirectory() as tmp:
    cp.archive.town_dir = lambda town_id: Path(tmp)

    def fetch(citizens, zones):
        cp.update_cp_log(1, {"source": "towndata", "citizens": citizens, "zones": zones})
        return cp.load_cp_log(1)

    def last(log, cid):
        return (cp.citizen_cp(log, cid) or {}).get("last", {}).get("cp")

    # The Guide alone: 2 + 1. Then with Ann and Bob, 2 CP each: 2 + 3 for the Guide, 9 on the zone.
    fetch([dict(gil, coords="[1|0]")], [zone("[1|0]", 3)])
    fetch([dict(bob, coords="[2|0]")], [zone("[2|0]", 2, time=210)])
    log = fetch([ann, bob, gil], [zone("[3|0]", 9, time=220)])
    check(last(log, 1) == 2, f"Ann has 2 CP, the Guide's bonus is not hers: {last(log, 1)}")
    check(last(log, 3) == 3, last(log, 3))

    # The Guide derived from the others: kept as if alone (2 + 1), not with the bonus of that day.
    hal, ivy = citizen(4, "Hal", "[6|0]", guide=True), citizen(5, "Ivy", "[6|0]")
    fetch([dict(ivy, coords="[5|0]")], [zone("[5|0]", 2, time=230)])
    log = fetch([hal, ivy], [zone("[6|0]", 6, time=240)])
    check(last(log, 4) == 3, f"Guide derived: {last(log, 4)}")

    # A group without the Guide is unchanged.
    jo, kim = citizen(6, "Jo", "[8|0]"), citizen(7, "Kim", "[8|0]")
    fetch([dict(jo, coords="[7|0]")], [zone("[7|0]", 4, time=250)])
    log = fetch([jo, kim], [zone("[8|0]", 9, time=260)])
    check(last(log, 7) == 5, f"Kim: {last(log, 7)}")

    # A terrorised Guide gives nothing, to the zone or to a party.
    lea, max_ = citizen(8, "Lea", "[9|1]", guide=True), citizen(9, "Max", "[9|1]")
    fetch([dict(lea, coords="[9|0]")], [zone("[9|0]", 0, time=270)])
    log = fetch([lea, max_], [zone("[9|1]", 5, time=280)])
    check(last(log, 9) == 5, f"Max: {last(log, 9)}")
    check(cp.party_cp(log, [lea, max_], ["Lea", "Max"])[0] == 5, "terrorised Guide in a party")

    ned, oda = citizen(10, "Ned", "[4|1]", guide=True), citizen(11, "Oda", "[4|1]")
    fetch([dict(oda, coords="[4|0]")], [zone("[4|0]", 2, time=290)])
    check(last(fetch([ned, oda], [zone("[4|1]", 2, time=300)]), 10) == 0, "terrorised Guide, derived")

    # Party: Guide 3 alone, Ann 2, Bob 2, and 2 companions = 9, what the zone had. Alone: 3.
    people = [ann, bob, gil]
    total, lines = cp.party_cp(log, people, ["Ann", "Bob", "Gil"])
    check(total == 9, (total, lines))
    check(any("Gil is the Guide: +2 CP" in x for x in lines), lines)
    check(cp.party_cp(log, people, ["Gil"])[0] == 3, "the Guide alone")
    check(cp.party_cp(log, people, ["Ann", "Bob"])[0] == 4, "no Guide in the party")

print(f"control point checks ok ({n} assertions)")
