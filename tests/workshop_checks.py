"""Plain-assert checks of the workshop conversions (no pytest):  .venv/bin/python tests/workshop_checks.py

fata/game.py:workshop_cover / workshop_ap / workshop_stock, the rules behind "ready with workshop"
in get_build_options (RecipeDataService ws003-ws010, ActionHandler::execute_recipe).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from myhordes_mcp.fata.game import workshop_ap, workshop_cover, workshop_stock   # noqa: E402

TP, PB, RL, QL = "Twisted Plank", "Patchwork Beam", "Rotting Log", "Quality Log"
SM, WI, MS = "Scrap Metal", "Wrought Iron", "Metal Support"
n = 0


def check(cond, msg):
    global n
    assert cond, msg
    n += 1


# In the bank already: nothing to convert.
conv, short = workshop_cover({PB: 2}, {PB: 3})
check(conv == [] and short == [], (conv, short))

# Spare planks first (1 conversion each), then rotting logs via planks (2 each).
conv, short = workshop_cover({PB: 5, TP: 3}, {TP: 4, RL: 10})
check(short == [], short)
check(conv == [(TP, PB, 5), (RL, TP, 4)], conv)
check(sum(k for _, _, k in conv) == 9, conv)

# Planks short: spare beams turn back into planks, then raw logs.
conv, short = workshop_cover({TP: 8}, {PB: 3, TP: 2, QL: 1, RL: 1})
check(conv == [(PB, TP, 3), (QL, TP, 1), (RL, TP, 1)], conv)
check(short == [(TP, 2, 8, 5)], short)          # 1 still missing; 5 came from the workshop

# Metal: scrap -> iron -> support; resources outside the chains stay short as in the bank.
conv, short = workshop_cover({MS: 2, WI: 5, "Duct Tape": 1}, {WI: 5, SM: 1})
check(conv == [(SM, WI, 1), (WI, MS, 1)], conv)
check(short == [(MS, 0, 2, 1), ("Duct Tape", 0, 1, 0)], short)

# A build needing the raw item itself keeps it out of the conversions.
conv, short = workshop_cover({TP: 2, RL: 1}, {RL: 2})
check(conv == [(RL, TP, 1)] and short == [(TP, 0, 2, 1)], (conv, short))

# Sheet metal: one way only.
conv, short = workshop_cover({"Sheet Metal": 2}, {"Sheet Metal (parts)": 5})
check(conv == [("Sheet Metal (parts)", "Sheet Metal", 2)] and short == [], (conv, short))

# AP per conversion: 3, -1 saw, -1 Factory.
check(workshop_ap(False) == (2, 3), workshop_ap(False))
check(workshop_ap(True) == (1, 2), workshop_ap(True))

stock = {ch.label: (units, counts) for ch, units, counts in workshop_stock({TP: 4, RL: 10, WI: 1})}
check(stock["wood"] == (14, {RL: 10, TP: 4}), stock["wood"])
check(stock["metal"] == (1, {WI: 1}), stock["metal"])
check(stock["sheet metal"] == (0, {}), stock["sheet metal"])

print(f"workshop checks ok ({n} assertions)")

# Defense from the dead and the souls (TownHandler, BuildingActionListener 11001).
from myhordes_mcp.fata.game import cemetery_per_dead, soul_defense_per_soul   # noqa: E402

check([cemetery_per_dead(lvl) for lvl in (0, 1, 2, 3, 5)] == [3, 7, 14, 14, 14], "cemetery per dead")
check(12 * cemetery_per_dead(2) == 168, "town 8460 day 8: cadavers 168 = 12 dead at level 2")
check(11 * (cemetery_per_dead(1) - cemetery_per_dead(0)) == 44, "town 8460 day 6: the vote is worth 44")
check([soul_defense_per_soul(lvl) for lvl in (0, 1, 2, 3, 4)] == [5, 10, 10, 20, 20], "soul defense")
check(8 * soul_defense_per_soul(3) == 160, "town 8460 day 8: souls 160 = 8 souls at level 3")
print(f"defense-from-the-dead checks ok ({n} assertions in all)")
