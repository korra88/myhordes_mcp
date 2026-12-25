---
topic: Opti-town meta strategy
description: How coordinated "Opti" towns work — pillars, execution, mechanics behind season-winning runs
---

## What is Opti town

Coordinated run by 3–4 experienced directors. Every citizen gets precise daily instructions, executes without deviation. Goal: maximize final score/ranking — zero unplanned deaths, optimized soul purification.

Single unaccounted death fails ranking — dead citizens drain AP pool, lose ranking points.

---

## Pillars

### 1. Tamer-heavy roster
Pets send items directly from desert to town — best item-per-AP ratio. Tamer Center produces Guard Dogs, Mangy Dachshunds (defense items or food). Opti roster = Tamer majority.

### 2. AoN nuke (All or Nothing)
AoN = one-shot last-stand — wipes entire bank when built. Prep:
1. **Revolution** + **Altar**: shun most of town twice, remove shun. From day 3 on, each shun gives a victim with Reclusive 3 or 4 three items (level 2: two; others: none) — 35+ such citizens shunned twice = 200+ items.
2. Stockpile (Vials of Poison, Toxin, etc.) accumulates in bank as AoN fuel.

**Before AoN night — Dump vault:**
- Move defense objects (DOs) into Dump to survive bank wipe.
- Stored items give defense as building bonus (values: "Dump as strategic vault") — keeps defense active while vaulted.
- Bank has 15-min cooldown / 5-item withdrawal limit — impossible to rescue hundreds of DOs. Dump bypasses this.
- Stash food, drugs, essentials outside walls, or in Dump until AoN is built.
- ⚠ **The night's attack destroys everything still in the Dump** (`DumpInsertionCommonListener::onProcessPostAttackEffect`): the vault only works within one day.

**AoN night:** Build All or Nothing — +2 defense per item in bank, every item counts. Bank wiped → massive one-night defense spike.

**After AoN, the same day, before the attack:** recover DOs from Dump (20 per action, 2 AP each) → return to bank where Defensive Focus multiplies at full value (3 DP each at max). Net positive, AP-intensive. Typically last or second-to-last defensible night.

Never interpret large poison/toxin stockpile as "deploy poison" — it's AoN fuel. Never suggest building AoN early — one-shot, time to final stand.

### 3. Ghoul sacrifice + Dump endgame
Late game: citizen intentionally fed to Ghoul. Ghoul kill → Meaty Bone → craft Bone → craft Engine → build Faucets. Faucets = free water weapon refills. Dump upgraded = water weapons give 6 defense each.

Scheduled event, not failure. Survivalist dying mid-game in Opti town = intentional.

### 4. Reclusive R4
- **Pro Camper R2**: 8 protected camping nights, -10% → -130% cumulative penalty by night 8.
- **Pro Camper R4**: survival cap 99% (vs 90% default).
- Night 9 = -480% penalty — unsurvivable cliff.
- Exodus timing dictated by camping math. Mass death waves in endgame (8 dead one night, 24 the next) = camping cliff hitting everyone simultaneously, not failures.

### 5. Mass exodus endgame
When town indefensible, citizens exit together:
- No one dies inside walls — dying in town wastes contribution.
- Desert soul points: `days × (days + 1) / 2` (triangular, community formula, not checked in code). Day 40 = 820 SP, Day 45 = 1035 SP — every extra day worth more. Score only: no tool computes it (by choice, 2026-10-16).
- Final days = soul purification: surviving citizens collect dead souls, purify for bonus town points.

---

## Defense multipliers

Never confuse — opposite functions:

- **Defensive Focus** (Foundations, no blueprint): multiplies DP value of defensive objects in bank. Base 1.5×, upgrades via vote: 2.0× → 2.5× → 3.0×. Item multiplier.
- **Defensive Adjustment** (Workshop, uncommon BP): multiplies total town defense by %. Base +10%, upgrades: +11% → +12% → +13%. Applies to everything incl. temp defense + watchmen.

Both upgrade via nightly vote, 3 levels. Rush both to max — Defensive Focus especially; tripling every bank defense item = massive.

---

## Coordination tools

- **Discord** — real-time directors ↔ citizens.
- **Gest'Hordes** — positions, bank, Jumps (coordinated entries), Expeditions (per-zone instructions).
- **Fata Morgana** — town map: defense, buildings, scout data, zone CP (MCP source, via its `/towndata` JSON). No auth, less powerful than Gest'Hordes.

---

## Dump as strategic vault

- Defense per stored item, as building bonus (`DumpUpgradesCheckListener`); level 2 is the maximum:

  | Dump level | Weapons | Food | Animals (Guard Dog, Dachshund too) | Other defensive objects | Wood, metal |
  |---|---|---|---|---|---|
  | 0 | 1 | 1 | 1 | 1 | 1 |
  | 1 | 6 | 4 | 1 | 1 | 1 |
  | 2 | 6 | 4 | 7 | 3 | 1 |

  +1 on every value with the Dump Upgrade.
- No withdrawal cooldown (unlike bank 15-min / 5-item): each action moves up to 20 of one item, in or out. The first action of the day is free, then 2 AP each (1 with the Organized Dump). Shunned citizens cannot use it.
- Before AoN: DOs moved here to survive bank wipe.
- After AoN, before the attack: DOs recovered to bank at full Defensive Focus value.
- **Emptied by every attack:** what is left in the Dump is destroyed, and its defense counts for that night only. Never advise keeping items there overnight.
- Only way to protect hundreds of items from AoN wipe in time.

---

## Zombie Zoo

Advanced tactic: confines all map zombies to designated area, keeps rest of desert clean. Requires dedicated zookeepers + careful coordination — misplay triggers catastrophic global respawn.

### Map zombies ≠ midnight attack

Two independent systems:
- **Midnight attack**: predetermined horde, grows nightly. Killing map zombies does NOT reduce it.
- **Map zombies (World Beyond)**: spawn/spread by own rules. Zoo manages these. Scout data shows these.

Town with 25,000 attack estimate + 50 visible map zombies = normal.

### Spawn rules (nightly, after attack)

Checked in the game code (`MapMaker::zombieSpawnGovernorMH`, `spreadCycleMH`). Zombies never walk: a
zone grows, or a neighbour spawns new ones. Neighbours = 8 zones around (diagonals from day 2).

- Zone with zombies → +1 (90%), +0 (5%), +2 (5%).
- Empty zone next to a zone holding more zombies → spawns 1–2 (or none).
- Empty zone, no infected neighbors → stays empty.

Order each night: respawn check (on the total left after the day's kills) → one spread cycle →
Zombie Despair. Despair = ⌊(zombies killed in the zone that day − 1) ÷ 2⌋ more die: 2 kills → 0,
3 → 1, 5 → 2, 7 → 3. A zone with despair does not grow itself that night, but **the spread reads
the counts before despair**: zombies left alive still seed the neighbours, then die. So a zone is
clean only when every zombie is killed: one left = its empty neighbours can get 1–2 each.

### Global Respawn trap

Checked in the game code (`MapMaker::aboveMinNumberOfZombies`, rules.yml): each night, after the attack and before zombies spread, if the **whole map** holds fewer than **25 × day** zombies (15 × day in small towns) → global respawn. The day is the **new** one: the night ending day 8 checks 25 × 9 = 225. The respawn regrows the map from its **day-1 layout** until the threshold is reached, then adds the zombies already there on top: clean corridors fill up again.

| Night ending day | Threshold |
|-----|-----------|
| 9 | 250 |
| 24 | 625 |
| 34 | 875 |

`get_scout_map` prints tonight's threshold against the zombies Fata counts (Fata never sees the whole map: never-visited zones and older counts are listed as such).

Zookeepers or citizens accidentally kill too many → threshold breach → all clean corridors ruined.

### How zoo works

1. Designate corner area — map edge = natural wall on two sides.
2. Never kill inside zoo — infected zones self-sustain, grow, act as reservoir.
3. Empty zones with empty neighbors don't spawn — clean zones stay clean.
4. Zookeepers patrol boundary daily — kill only leakers before they infect clean zones.
5. Kill every leaker in a zone: Zombie Despair comes after the spread (see Spawn rules), so a zombie left alive infects the clean neighbours before it dies.
6. Keep total above respawn threshold — zoo sustains naturally. Danger = over-killing at boundary.

Not casual tactic. Opti-tier coordination required.

### Scout patterns indicating zoo

- Large unscouted quadrant with static "dangerous" estimates day-to-day — zoo interior, untouched.
- Inner zones (~6 km) almost always clean.
- 1–3 zombies at consistent boundary line (e.g. always x=-7) — zookeepers intercepting leakers.
- 0 zombies across 150+ scouted zones = zoo contained, no leakers.

---

## Heuristics

- Zero deaths before planned Ghoul sacrifice = run on track.
- Massive Tamer majority + animal-filled bank = Opti setup.
- Large poison/toxin stockpile = AoN fuel, not poison deployment.
- Citizens all exiting simultaneously = planned endgame.
- "All or Nothing" + large item bank = hundreds of defense in one build.
- One quadrant permanently unscouted + clean inner zones = zombie zoo active.
- 2–3 citizens running same map line daily = zookeepers on patrol.
- Zero map zombies in 150+ scouted zones ≠ "no zombies on map" — penned in zoo.
