# Buildings — Basic (Day 1–5)

Must-build foundations. Both s19 towns built these in days 1-5.

**Flags:** `T`=temporary · `I`=impervious · `BP-C/U/R/VR`=blueprint · `UP`=upgradable
**Eff:** Def per scarce resource. `A:n`=def÷AP. `W:n`=def÷WR. `H:n`=def÷HNB. Higher=better.
**Resource abbrevs:** `MS`=Metal Support · `PB`=Patchwork Beam · `TP`=Twisted Plank · `WI`=Wrought Iron · `HNB`=Handful of nuts and bolts · `WR`=Water Ration · `SM`=Sheet Metal · `CP`=Copper Pipe · `UCB`=Unshaped Concrete Blocks · `BDG`=Bag of Damp Grass · `WiR`=Wire Reel · `LD`=Laser Diode · `EOC`=Empty Oil Can · `DT`=Duct Tape · `EC`=Electronic component · `PP`=Pharmaceutical Products · `CD`=Compact detonator

## Priority order (both observed towns agree)

Day 1: Workshop, Pump, Watchtower, Soul Purifying Source (free vote → max level by day 3)
Day 2: Defensive Wall, Portal Lock, Butcher (or Factory)
Day 3: Observation Platform (begin free vote chain), Armour Plating, Vegetable Plot, Architect's Study
Day 4: Foundations (unlocks large tree), Eden Project, Plywood, Factory
Day 5: Armour Plating v2, Great Pit (unlock tree), Slip 'n' Slide

## Table

| Building | AP | Def | Resources | Flags | Eff |
|---|---|---|---|---|---|
| **— Core unlocks —** | | | | | |
| Workshop | 25 | — | TP ×10, WI ×8 | `UP` | — |
| Pump | 25 | — | WI ×8, CP ×1 | `I` `UP` | — |
| Watchtower | 15 | 10 | TP ×3, PB ×1, WI ×1 | — | A:0.7 |
| Soul Purifying Source | 30 | 20 | WI ×1, DT ×1, BDG ×2, EOC ×1 | `UP` | A:0.7 |
| Foundations | 30 | — | TP ×8, WI ×8, UCB ×2 | — | — |
| **— Walls (early) —** | | | | | |
| Defensive Wall | 25 | 30 | TP ×8, WI ×4 | — | A:1.2 |
|   Armour Plating | 30 | 30 | TP ×10 | — | A:1.0 |
|   Armour Plating v2 | 30 | 30 | WI ×10 | — | A:1.0 |
|   Reinforced Gates | 35 | 25 | TP ×3 | — | A:0.7 |
|   Plywood | 30 | 15 | TP ×2, WI ×2 | — | A:0.5 |
| Portal Lock | 15 | 5 | WI ×2 | `UP` | A:0.3 |
| **— Defense unlocks —** | | | | | |
| Great Pit | 70 | 10 | — | `UP` | A:0.1 |
|   Old-school traps | 25 | 35 | MS ×1, SM ×2 | — | A:1.4 |
|   Spiked pit | 35 | 45 | WI ×2, PB ×8 | — | A:1.3 |
| Slip 'n' Slide | 35 | 60 | WI ×10, WR ×10, CP ×1, SM ×2, PP ×2 | — | A:1.7 W:6 |
| **— Utility —** | | | | | |
| Butcher | 40 | — | TP ×9, WI ×4 | — | — |
| Factory | 40 | — | PB ×5, MS ×5, Järpen Table ×1 | — | — |
| Architect's Study | 50 | — | PB ×5, Vodka Marinostov ×1, Anabolic Steroids ×1, BDG ×2 | — | — |
| Vegetable Plot | 60 | — | WR ×10, PP ×1, PB ×10 | `UP` | — |
|   Grapeboom | 40 | — | WR ×10, TP ×5, Semtex ×5, EOC ×1 | `BP-U` | — |
| Observation platform | 30 | — | TP ×5, Telescope ×1, MS ×1 | `UP` | — |
| Eden Project | 50 | — | TP ×10, Semtex ×2, CD ×1, MS ×5 | `I` `BP-U` | — |
| Drilling Rig | 55 | — | PB ×7, MS ×2 | `I` | — |
|   Divining Rocket | 80 | — | Semtex ×1, CP ×1, CD ×1, HNB ×1, PB ×5, MS ×5 | `I` `BP-U` | — |

## Notes

- Soul Purifying Source free votes: town gets 3 free upgrade votes in days 1-3. Max level ASAP.
- **Purified souls are permanent defense**: each soul purified adds +5 def, **+10** once the Soul Purifying Source is level 1+, **+20** at level 3+ (game source: BuildingActionListener). Fata's defense breakdown shows the total as "Purified souls". The bonus is fixed when the soul is purified (the level at that moment counts): a soul purified at level 0 gives 5 for the rest of the game, at level 3 gives 20. A red soul kept in town raises the attack (+4% each) meanwhile. Town 8460 day 8: 8 souls × 20 = 160 def.
- Observation Platform free votes start day 3-4 and continue to Lv.4 (3 AP return discount for returning citizens).
- Great Pit costs 70 AP but unlocks Old-school traps + Spiked pit immediately — worth it day 4-5.
- Slip 'n' Slide: best early def-per-AP with no blueprint. Build day 5 if resources allow.
- Foundations: 30 AP, no def, but gates the entire Foundations tree (Underground city, Labyrinth, Reactor etc). Always day 4-6.
