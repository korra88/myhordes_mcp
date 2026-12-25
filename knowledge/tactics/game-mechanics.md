# Core Game Mechanics

## Action Points (AP)
Checked in the game code (v5.0.6; `CitizenHandler::getMaxAP`, `NightlyHandler`, drink/eat actions).
- **Max AP 6, 5 when Wounded.** The attack refills AP to max every night.
- **AP items raise AP to a level, they never add:** 5 AP + food → 6, not 11. Use them at 0 AP. Full table (water by thirst state, 6/7 AP food, drugs, alcohol, coffee) in `expedition-planning.md`; `plan_expedition_supplies` applies it.
- One meal a day; water gives AP once a day (Refreshed) and only below max AP.
- **Exhausted** (0 AP): no melee weapons, Scouts/Scavengers lose their adjacent-zone info, cannot enter the World Beyond. Ends with any AP gain.
- **Wounded** at midnight → **Infected** (unless healed with a bandage first); infection can kill at night.

## Observation Platform — map visibility
Every night the zones within the platform's radius get today's zombie state on the map, without anyone visiting: **level 0 → 3 km, level 1 → 6 km, level 2+ → 10 km** (game code `NightlyZoneDiscoveryRadius`). Zones holding a citizen at night count too. Fata's `nvt=false` ("seen today") includes these zones, so it does not mean someone walked there today.

## Ruins on the map — how many there are

- A standard or remote town has **20 ruins + 1 explorable ruin**; a small town 7 (no explorable one); Pandemonium 25 + 2 (game source `config/app/rules.yml`).
- **Half of the non-explorable ruins start buried** (each one 50/50): 1 to 19 shovel actions uncover it (map: buried building until then).
- A ruin shows on the map once its zone is discovered: a citizen went there, or the zone lay in the Observation Platform's night radius (3 / 6 / 10 km at level 0 / 1 / 2+). Count the ruins on the map against 21 to know how many are still out there: they are in the undiscovered zones (town 8460, day 8: 18 of 21 known, everything within 10 km discovered by the platform, the 3 missing ones in the 11-21 km band nobody reached).

## Return to town — Observation Platform teleport
- At **level 3 or 4** the Observation Platform adds a "return to town" option in zones near town: teleport straight inside, **saving up to 3 AP**. Level 3 = zones up to 1 km, level 4 = up to 2 km, where km = round(√(x²+y²)): [1|1] and [2|1] count, [2|2] (3 km) does not. (Season 19: 4 levels, each range unlocked one level earlier than before.)
- Works even **without Control or when Terrorised**, so it is an exit for a citizen trapped near town.
- **Gate closed → no teleport.** With the Labyrinth built it also skips the gate's AP cost; from the gate zone itself, entering still costs 1 AP (unless Ventilation System).
- AP-spent estimate for a returning citizen (used by inspect-town): `max(0, Manhattan(last_pos, [0|0]) − discount)`, discount **2 AP at level 3, 3 AP at level 4**. Not built → no discount.

## Free Actions (0 AP)
Eating, drinking, drugs, collecting water, searching zones, using weapons in desert, combining items, cooking, stealing, picking up/dropping items, taking from bank, estimating attacks.

## Other AP Sources
(From the wiki, not checked in code.) Dice (chance 1 AP), Cards (chance 1 AP), Makeshift Guitar (1 AP to all in town, 2 if Drunk/Drugged), Siesta Time (chance 2 AP), EMS System (up to 5 AP but causes Wound), Bloody Hot Coffee (+4 AP up to max, +1 EP; checked).

## Water and thirst
- **Water:** not thirsty → AP to max, once a day (a second ration while not thirsty is refused). **Thirsty → clears Thirsty** (and AP to max if not drunk yet today). **Dehydrated → back to Thirsty only, no AP**: a second ration clears it. Every ration resets the thirst counter.
- **Thirst counter** (moves in the desert, 11 / 22 / 33 → Thirsty / Dehydrated / death; only water resets it, and midnight): see `expedition-planning.md`.
- **At midnight** (`NightlyHandler`): not Refreshed (no water today) → thirst goes up one level (OK → Thirsty → Dehydrated). Refreshed → no change, so Thirsty + Refreshed stays Thirsty. **Dehydrated at midnight → death.**
- Expedition goal: be **Refreshed** before midnight (drink at least once that day).

## Alcohol
AP to max, gives "Drunk"; next day "Hungover"; no alcohol while Drunk or Hungover. Drunk or Hungover: −1 CP, only with the Prepared (Master) skill. (Scavenging penalty and garbled messages: from the wiki, not checked in code.)

## Drugs
AP to max (Twinoid: max + 2), gives "Drugged" for the day. **A second drug while Drugged → "Hooked!"** (addict): permanent; a Hooked citizen not Drugged at midnight dies. Once drugged, −1 CP for good, only with the Prepared skill.

## Midnight Attack
Every night at 23:59 CET, zombie horde attacks. Town total defense must exceed zombie attack estimation or citizens slaughtered. Town Gates MUST be closed before attack, usually after 23:00, or if every citizen is in town.

**Unfilled towns:** Town that has not had 40 citizens join by midnight of day 1 — attack skipped entirely. The dead count: a town on day 2+ has started for good, whatever the number alive. Tools print it ("40 citizens (34 alive, 6 dead) — town started"). No AP refresh, no status reset, no status progression (thirst, infection, etc.). Day extends 24 hours. Repeats until town fills.

**Corpses left at home rise during the attack — every night, day 1 included** (since 2026-03; before, the night of day 1 → day 2 was skipped). Each dead citizen whose body is still in their house wakes once: about 2 in 3 it kills a random citizen who is in town (citizens outside are safe), else it takes up to 20 rations from the well. With an empty well it always kills. Remove bodies the day they die: throw out (2 AP), water (1 water ration), Cremato-Cue (building, 4 human flesh to the bank) or burn (2 AP + Torch).

**Tortured (red) souls raise the attack.** Each Tortured Soul anywhere in the town's reach (bank, houses, citizens' bags, World Beyond) adds **+4%** zombies to the night's attack, **+2%** once the Soul Purifying Source is level 2 or more. Capped at ×1.2 (Pandemonium: no cap). So 5 red souls = the full +20%. Purify them (Soul Purifying Source / Shaman) or burn one in the Sacrificial Blaze. The watchtower estimate (what Fata and the tools show) already includes this factor: never add it again on top.

### Attack Scaling Curve (theoretical min/max)
Game uses fixed formula to compute theoretical zombie attack range per day. Gest'Hordes publishes as `atk_min_theo` and `atk_max_theo`. Use `get_attack_forecast` for full curve. Key observations:

| Phase | Days | Approx range | Character |
|---|---|---|---|
| Early | 1–3 | 22 – 100 | Near-zero threat, defence trivially exceeds attack |
| Growth | 4–10 | 100 – 1 300 | Rapid exponential climb — every day the floor rises sharply |
| Mid | 11–20 | 1 300 – 8 600 | Linear-ish growth, 500–700 per day; this is where most towns die |
| Late | 21–30 | 8 600 – 24 000 | Very large increments; only fortified/Opti towns survive |
| End | 31–35 | 24 000 – 32 000 | Theoretical maximum; virtually no standard town survives |

Ranges from standard 40-citizen town formula. Actual attack each night = random value within window — why Gest'Hordes shows floor and ceiling. When defence between `atk_min_theo` and `atk_max_theo`, outcome probabilistic, not guaranteed.

## Chaos mode and devastated town (end game)
Overview prints `CHAOS MODE` / devastated. Rules checked in the game code (`NightlyHandler`,
`TownHandler::devastateTown`); effects from the wiki page "Chaos".
- **Chaos:** set at the night's end, from day 4 on, when 10 or fewer citizens are alive and at
  least one of them is in town. Never lifted. Every banished citizen is banished no more.
  Effects: 10 bank items before the lock (5 normally); theft and pillaging the dead without
  limit; up to 3 rations from the well with the Pump; homes upgraded without limit; citizens
  outside show as "outside", no coordinates; complaints count for nothing.
- **Devastated:** set when an attack leaves nobody alive in town (citizens camping outside may
  still be alive). The town is in Chaos too, the gate stays open, every home falls back to
  level 0, the zombies take 20–40 rations from the well each night, camping odds −50%.
- **Last Man Standing:** given when the town becomes devastated, to one citizen drawn at random
  among those who died in town that night (attack or radiation), not to a camper outside.
- **What players do (experience):** with so few citizens, defending the town is no longer
  practical. Two plans: barricade in your home and try to outlast the others for Last Man
  Standing, or leave town and camp (`plan_camping`; once the town is devastated, −50%). Either
  way, take what you need from the bank first (10 items before the lock).

## Control Points (CP) and Trapped

**Formula:** Each zombie = 1 CP, each citizen = 2 CP. Humans control zone if combined CP ≥ zombie CP. If zombies have more CP, all humans in zone are **Trapped**.

**Trapped effects:** Cannot move, cannot scavenge. Can explore ruins in zone (lose oxygen instead of wound). Fleeing while Trapped causes **Wound**. 30-minute grace period when control lost (e.g. teammate leaves) before trap locks.

**CP boosters (stackable, max 9 CP/person, the Guide's bonus aside; checked in the game code, `CitizenHandler::getCP`):**
| Source | Bonus | Condition |
|---|---|---|
| Base citizen | 2 CP | Always |
| Prepared (Beginner) | +1 CP | Must be Clean |
| Prepared (Apprentice) | +1 CP | Always |
| Prepared (Expert) | +1 CP | Not Thirsty/Dehydrated |
| Prepared (Master) | +1 CP | Not Drunk/Hungover |
| Car Door (carried) | +1 CP | Always |
| Riot Shield (Guardian) | +2 CP | Always |
| Guide to the World Beyond | +1 CP per citizen on the zone, the Guide included | Always |

**Terrorised citizens exert 0 CP** — all boosters wasted.

**Losing CP bonus** (a citizen's CP is not fixed — it drops with status):
| Cause | Loss | Duration |
|---|---|---|
| Took drugs | −1 CP only with Prepared (any level): it cancels the +1 for being Clean | Permanent |
| Drunk / Hungover | −1 CP only with Prepared (Master): it cancels that skill's +1 | Temporary |
| Thirsty / Dehydrated | −1 CP only with Prepared (Expert): it cancels that skill's +1. No loss without the skill | Temporary |
| Guardian takes off the shield | −2 CP | Temporary |

So a citizen's CP seen in one zone is not their maximum. Track both **max CP** (best seen)
and **last CP seen**; the gap means a temporary malus (or a permanent one if it never comes back).

**Practical advisory:**
- Solo citizen no boosts (2 CP) blocked by **3+ zombies** (3 CP).
- Full Prepared stack (6 CP): blocked by **7+ zombies**.
- Guardian with Riot Shield + full Prepared (8 CP): can solo up to **8 zombies**, 9 with a Car Door.
- When advising expeditions, always check estimated zombie count vs party CP. Zone estimated count exceeds party combined CP → entering alone = Trapped. Coordinate or avoid.
- Guide to the World Beyond: +1 CP per citizen in same zone, the Guide included (alone +1, in a group of 4 +4); stacks with all other bonuses. `party=` adds it when the Guide is in the party.

## Coordinates display in markdown tables

Coordinates use `|` as separator (e.g. `[4|5]`), which breaks markdown table formatting. Always write coordinates as `[x/y]` inside table cells (e.g. `[4/5]`). Outside tables, either form acceptable.

## Watchmen
Citizens join "Watch" to add personal defense points to town total. Heavily risks their lives (injury, terror, death). Bank resources sacred — calculate carefully before equipping Watchmen.
- **Small Trebuchet built → watchmen can no longer be Terrorised by the watch** (since 2026-03). They can still be wounded or die.

## Hero Professions & Town Roles
6 hero classes: Guardian, Scavenger, Scout, Survivalist, Tamer, Technician. Each has unique abilities, starting equipment, dedicated building. Residents are non-heroes with fewer skills, no Heroic Actions.
Shaman removed as class (Season 10), now elected Town Role alongside Guide to the World Beyond and Catapult Operator — unlocked by building Sanctuary, Observation Platform, Catapult respectively.
Use `search_knowledge` for class/role-specific details — never guess abilities.

## Blueprints
Many buildings require blueprint before construction. Four rarities: Common (C), Uncommon (U), Rare (R), Very Rare (VR). Each blueprint unlocks one random locked building of its rarity tier.

### Sources
| Source | Rarity | How |
|---|---|---|
| Desert ground loot | Any | Random scavenging finds |
| **Camping on ruins ≤9 km** | Uncommon | Survive night on non-explorable ruin (one BP per ruin, ever) |
| **Camping on ruins ≥10 km** | Rare | Same mechanic, further = better rarity |
| Architect's Study (building) | Common | Appears in bank daily after attack |
| Builder's Merchant lvl 0–2 | Uncommon | Appears in bank daily after attack |
| Builder's Merchant lvl 2+ | Rare | Appears in bank daily after attack |
| Builder's Merchant lvl 4 | Very Rare | 10% chance per day |
| Explorable Ruins (rooms) | Special | Bunker/Hospital/Hotel-specific blueprints from searching opened rooms |
| Hero skill Architect (P3) | Common | Starts in personal chest at town creation |

### Camping rules
- Only works on **non-explorable ruins** (not Abandoned Hotel/Hospital/Bunker, not Buried buildings, not plain desert zones).
- One blueprint per ruin per town — second camping yields nothing.
- Survivalists only class reaching 100% survival chance; all others cap at 90% (99% with Reclusive R4). Always send Survivalists for blueprint runs.
- Buried buildings do NOT drop blueprints while buried, but if uncovered after hiding, blueprint obtained.
- **Water for a stay of several days: one ration every two days.** Checked in the game code
  (`NightlyHandler`, `CitizenHandler::increaseThirstLevel`): at midnight, only a citizen who
  did not drink that day goes up one thirst level (none → Thirsty → Dehydrated → death).
  Drinking while Thirsty clears it. So drink, skip, drink…: the citizen is Thirsty every
  other day but never Dehydrated. Budget N/2 rations rounded up for N days; a skipped drink
  also means no water AP that day (Thirsty costs −1 CP only with the Prepared skill). Two
  dry days in a row → Dehydrated (needs two rations), three → death. To carry more water
  per slot: Water Cooler Bottle, 3 rations in one slot but **heavy** (one per citizen, two
  for a Guardian with the shield lowered).

### Camping odds and camp upgrades
Checked in the game code (`CitizenHandler::getCampingValues`, details and line numbers in
`docs/camping-plan.md` §1.2). Use `plan_camping`, which applies all of this.
- **Night outside:** at midnight a citizen outside is either hidden and rolls the odds
  (survived: +1 to their camping counter) or dies (Vanished). The odds are **frozen when
  the citizen hides**: upgrades, zombies, other campers and the clock count as they are then.
- **Odds** = sum of these, capped at 90% (Survivalist 100%, Reclusive 4 99%):
  - nights already camped: 0 → +80%, 1 → +60%, 2 → +35%, 3 → +15%, 4 → 0, then −50%, −100%,
    −200%… With Pro camper, Reclusive 1 (first 6 nights) or Reclusive 2–4 (first 8 nights):
    +80, +70, +60, +40, +30, +20, 0, −50, then −100%… Pandemonium: +50, +30, +20, +10, 0 and −30% town malus;
  - zone camp bonus (the upgrades), 1:1;
  - ruin: its own bonus (−50%…+50%) while there is room inside (1–5 places, or unlimited);
    buried ruin +15%; no ruin or ruin full −25%;
  - zombies on the zone −7% each (−3% with the Scout's vest worn);
  - citizens hidden there before you: 2 → −10%, 3 → −30%, 4 → −50%, 5+ → −70%;
  - Lighthouse built +25%; Groundsheet / Festering Flesh in the rucksack +5% each;
    dug grave (tomb) +8%; hiding between 19:00 and 06:59 +10%;
  - distance: 0 km −100%, 1 −75%, 2 −50%, 3 −25%, 4 −10%, 5–11 0, 12 +5%, 13 +7%,
    14 +10%, 15 +15%, 16+ +20%; devastated town −50%.
- **Camp upgrades** raise the zone's camp bonus: improve the campsite +5% (1 AP), install
  a defensive item +9% (1 AP + the item: Old Door, Sheet Metal, Trestle, Mattress, Solid
  Wooden Board, Sheet of Plywood, Järpen Table). Allowed only while the bonus is below
  50%, so the last action can cross it: from 0, 8 improves then 2 installs = 40 → 49 → 58%.
  The bonus drops 15% each night (58 → 43; then 1 improve + 1 install = 57%) and belongs to
  the zone: every camper there shares it.
- **Group camping:** the zone's camp bonus is shared, the crowd malus and the ruin's room depend
  on the hiding order (one `plan_camping` call for the whole group, not one per camper). A grave
  costs 1 AP and helps only its digger (+8%). Groundsheet / Festering Flesh count only while
  in the camper's rucksack (+5% each, not consumed) and can be handed to whoever needs them.
  A Tamer's dog digs the Tamer's grave for free (once); fed a Tasty-looking Steak it also
  improves the camp +5%.
- Fata's camp planner (the players' saved plans, read by `plan_camping`) stores upgrades as
  units: improve campsite 1, install an item (Old Door, Mattress…) 1.8; × 5 = the percent camp bonus (8.6 units = 43%).

### Reading priority — critical
Read explorable-ruin blueprints before normal ones of the same rarity; a ruin blueprint with nothing reachable is consumed for nothing. Order, odds and what to hold: `get_blueprint_order` (rules in `strategy-quirks.md`).