# Strategy Quirks & Community Meta

Non-obvious strategies and quirks from experience. Not on wiki.

## Blueprints

### Read explorable ruin blueprints before normal construction blueprints
**`get_blueprint_order` computes the order, the odds and which blueprints would be wasted — use it, do not work it out by hand.**

Why (game code): a blueprint unlocks a **random** locked building whose parent is unlocked.
- **Normal** `Construction Blueprint (rarity)`: any building of that rarity.
- **Ruin** `Bunker/Hotel/Hospital Blueprint (rarity)`: only that ruin's short list for the tier (6 uncommon, 10 rare, 5 very rare).

A normal blueprint can take a building from a ruin's list; when the list has nothing reachable left, a ruin blueprint is **consumed for nothing**. A ruin building can also wait on a locked parent (e.g. Small Trebuchet needs Catapult): then the ruin blueprint waits, and a normal blueprint of the parent's rarity is the way to unlock it.

## General

### The Flag no longer draws zombies (since Season 19)
Up to Season 18, each citizen waving the Flag drew 2.5% of the zombies exceeding town defense, so a town could run below the attack estimate on personal defense. **This effect is switched off in the game code since version 5.0** (`CitizenChanceQueryListener::getParameterInfo`: "[S19] Disable flag attraction"): waving the Flag draws no zombie. Defense below the attack estimate is a real shortfall: never tell a town that the Flag covers it.

### All or Nothing — item-to-defense converter
"All or Nothing" building wipes the bank when it is finished and gives **+2 defense for every item that was in it, whatever the item**, for that night (`BuildingConstructionListener`), on top of its own 50. In Opti towns, primary source of "Other" defense. Large stockpile of Vials of Poison/Toxin/Plastic Bag & Semtex = All or Nothing fuel, not manual deployment. Never advise "use these poisons for defense" if town runs All or Nothing.

### Mass shunning to generate items
Revolution + Altar together: town shuns most citizens twice, then removes shun. From day 3 on, a shun gives the victim items **only with the Reclusive skill** (`CitizenHandler::updateBanishment`): 2 Vials of Poison at level 2, plus 1 Toxin at levels 3 and 4, nothing at level 1 or without the skill. 35 citizens with Reclusive 3+ × 2 shuns × 3 items = 210 items — all deposited into bank as All or Nothing fuel. Planned mechanic in coordinated towns, not punishment.

### The Ghoul sacrifice
Survivalist exhausting camping days can't survive outside overnight without death risk. In Opti towns, player **deliberately fed to Ghoul** to produce Meaty Bone → Bone → Engine → Faucets chain. Faucets allow free water weapon refills. Dump (upgraded) makes water weapons give 6 defense each — temporary defense arsenal from item stockpile. Planned Survivalist death mid-game in organized town = scheduled Ghoul sacrifice.

### Two defense multipliers are different things
- **Defensive Focus** (Foundations, no blueprint): raises the value of each defensive object in the bank — 1.5 DP, then 2.0 / 2.5 / 3.0 DP per object with upgrades.
- **Defensive Adjustment** (Building Registry, uncommon blueprint): multiplies total town defense — +10%, then +11% / +12% / +13% (S19 values), temporary defense and watchmen included.
Both upgraded by nightly vote. NOT same multiplier. Always check `get_town_overview(detail='defense')` to see each independently before advising on defense planning.

### Tamer class dominance in item-heavy towns
Tamer pets can **send found items directly back to town** from desert, bypassing carry limits. Towns running All or Nothing or heavy animal-defense use deliberate Tamer-majority roster. Tamer Center building generates animals for defense or food. 20+ Tamers in roster = town built around this pipeline.

### Opti town death discipline
Coordinated Opti town: **single unplanned death fails ranking**. Citizens kept alive until mathematically useful, then exit via mass expedition — not dying inside walls. Surviving citizens at end hunt and purify souls of dead for bonus season points. Unexpected death mid-run = flag immediately — ranking consequence, not just survival.