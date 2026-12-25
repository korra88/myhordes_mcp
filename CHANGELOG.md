# Changelog

What changed in this MCP server, version by version, for anyone who runs it with their own
client. The **Upgrade notes** of each version list what a client has to change: tools added,
removed or renamed, arguments changed. Read them before pulling a new version.

## Versioning

Versions are git tags, `vMAJOR.MINOR.PATCH` ([SemVer](https://semver.org)). While the major
is 0, the tool interface still moves:

- **MINOR** (0.2.0): a tool removed or renamed, an argument removed, renamed or with a new
  meaning. A client's tool list or prompts may need a change: see the Upgrade notes.
- **PATCH** (0.1.1): fixes, better output, a new optional argument, a new tool. Nothing to
  change in a client (a new tool only needs adding to the client's list to be used).

The server reports its version to every MCP client in `serverInfo` (`initialize`):
`0.1.0` on a tag, `0.1.0+3.gabc1234` three commits after it, `+dirty`/`.dirty` with local
edits (`src/myhordes_mcp/version.py`). `make version` prints it; the Discord bot shows it at
the end of `/help`.

Tool outputs are text for a model, not a stable format: their wording can change in any
version. Do not parse them.

## Unreleased

### Added

The MCP tool interface is unchanged (the `remember` description only says that name,
skills and free slots have their own commands). New for the Discord bot, all run by the
listener without a model:

- `scripts/profile.py` and the slash commands `/set-name`, `/set-build`, `/set-slots`,
  `/profile`, `/profile-clear`: a player's in-game name, SUPER skill levels and free
  rucksack slots, stored in `towns/_bot/profiles/<discord id>.json`. The job is read from
  Fata data at render time. `/set-build` and `/set-slots` are also appended (by in-game
  name, no Discord id) to `towns/<town>/declared-builds.json`. The listener pastes the
  profile line into the prompt of every turn, threads and DMs (`[profiles]` in the
  listener config, `../discord_mcp`); `prompts/discord.md` tells the model how to use it.
- `scripts/night.py` and `/night`: tonight at a glance (defense against the attack
  estimate, gate, water, who is outside) from one Fata request, no model call.
- `make profile-checks`: offline checks of both scripts.

### Changed

- `plan_camping`: a "Getting there" line after the plan: the stay's water is cargo (one
  ration every two days per camper), so the one-way trip is planned with
  `plan_expedition_supplies(round_trip=False, slots = free slots minus that cargo)`.
- `plan_expedition_supplies`: the `slots` description says free means minus the cargo that
  is not a supply of the trip (camping water and food, camp items, items to deliver), with an
  example. Measured on the bot eval: models passed the whole rucksack (7) for a camper
  carrying 2 rations. Nothing to change in a client.
- `get_town_overview` defense: "Guardians" is now "Guardian job" with a note that every
  figure is defense points (the defense the Guardians in town give, not a head count);
  watchmen (the night watch, a separate mechanic) are shown only when Fata reports them.
  Before, a day without the field printed "Watchmen: 0", which the bot quoted as "no
  watchmen".
- `make town-refresh` (the daily timer) makes no request for a town that has ended: nobody
  alive, or Fata's data already more than 48 hours old at the last fetch
  (`TOWN_REFRESH_STALE_HOURS`). A user query that brings newer data starts it again. The
  archive's `_meta.json` now records `fetched_at`. `make refresh-checks`.
- `search_knowledge` finds a map ruin by name ("Strange Barn", "Citizen's Tent", or its
  German, French or Spanish name): new notes section `ruins`, one entry per ruin (km,
  camping bonus and places, dig chance, finds), generated from the game source and Fata's
  catalogues by `scripts/build_ruin_notes.py`. The wiki has pages for 8 ruins only. Outside
  `category="ruins"` these entries match by name only; with it, an item name lists the
  ruins that give it. Nothing to change in a client.
- `get_build_options` counts workshop conversions (planks <-> beams, logs -> planks, scrap ->
  iron <-> supports, sheet metal parts): a building the bank covers once converted shows
  "✓ ready with workshop" with the conversions and their AP (3 each, -1 with a saw, -1 with the
  Factory), no longer "⚠ short: Patchwork Beam 0/5". A new Situation line gives the wood and
  metal stock. Rules checked in the game source (`fata/game.py`, `make workshop-checks`). Nothing
  to change in a client.
- Defense breakdown (`get_town_overview` defense section and overview): the dead citizens of the
  Small Cemetary / Coffin Catapult, the purified souls and the Defensive Adjustment get their own
  lines, and items show the points after the multiplier (`268 (107 × 2.5 multiplier)`). Before,
  they all fell into "Other (unaccounted)": 328 of 734 in town 8460 on day 8. Checked on two
  towns where the parts now add up to Fata's total.
- `get_build_options`: the Small Cemetary (+3 per dead citizen) and the Coffin Catapult (+10 per
  dead) show their defense from today's dead, not the catalogue's 0, and rank with the defense
  builds. The Situation gives the value of the next Small Cemetary upgrade vote (dead × 4, then
  × 7) and of one purified soul at the current Soul Purifying Source level (5 / 10 / 20).
- Knowledge notes: red souls raise the attack (+4% each, +2% with the Soul Purifying Source
  level 2+, up to x1.2; Fata's estimate already includes it), the Sacrificial Blaze (2 upgrade
  votes that night; the Nth build costs N souls and N torches), the Small Cemetary (3/7/14 def
  per dead by level, +10 with the Coffin Catapult).
- Knowledge notes follow two game rule changes found in the game source (March 2026): a
  body left at home rises during the attack every night, the first one included; with the
  Small Trebuchet built, watchmen can no longer be Terrorised by the watch.
- `make checks` runs every offline check (goldens, camping, usage stats, bot tools, refresh,
  profiles, bot-eval grader and compare). `tests/bot_tools.py` had failed since 2026-11-11 with
  no target to run it: its memory-migration check counted the lines of the real
  `towns/_bot/memory.md`, migrated that day; it now uses a fixed fixture only.
- Notes: a "Chaos mode and devastated town" section (when each starts, effects, Last Man
  Standing, what players do), checked in the game code.
- Notes corrected against the game code (5.1.6): waving the Flag no longer draws zombies since
  Season 19 (the notes said a town could run below the attack estimate with it); All or Nothing
  gives +2 defense per item in the bank, whatever the item; the items a shunned citizen gets
  depend on the Reclusive skill; Garbage Dump values by level and AP cost, and the attack destroys
  what is still in it (the notes used it as a vault without saying so); the Shaman comes with the
  Soul Purifying Source, not the Sanctuary; Quality Log is heavy; Organized Dump costs 5 Patchwork
  Beams and 10 Metal Supports; Abattoir was misspelled, so a search missed it; `I` and `UP` flags
  of nine buildings.

## 0.1.0 — 2026-11-21

First tagged version. 22 tools. Earlier commits had no version: the notes below are for a
client set up on a commit before this tag.

### Security

- `search_knowledge`: the `section` argument (now `category`) was joined to the
  `knowledge/` path unchecked, so a crafted value (`../towns/_bot`, an absolute path) made it
  read any `.md` file the server process can read, outside `knowledge/`. Anyone who can talk
  to a bot using this tool could ask for it. Fixed: only the names of the folders directly
  under `knowledge/` and the wiki's categories are accepted. **Update if your bot exposes
  `search_knowledge`.**

### Upgrade notes

Tools removed, and what replaces them:

| Removed | Use instead |
|---|---|
| `get_camping_odds(x, y, citizen, skill, nights, tomb, vest, …)` | `plan_camping(x, y, campers="Name:R4:n2:tomb:vest", …)` |
| `plan_group_camping(x, y, group, …)` | `plan_camping(x, y, campers="A, B:R2:n1", …)` (same syntax as `group`) |
| `search_wiki(query, category, limit)` | `search_knowledge(query, source="wiki", category, limit)` |
| `list_wiki_categories()` | `search_knowledge(query="")` |
| `get_attack_distribution()` | `get_attack_forecast(distribution=True)` |
| `get_citizen_positions(day, town_id)` | `get_town_overview(detail="citizens", day, town_id)` |
| `get_defense_status(day, town_id)` | `get_town_overview(detail="defense", day, town_id)` |

Arguments changed:

- `search_knowledge`: `section` is now `category`; new `source` (`""` = curated notes then
  wiki, `"notes"`, `"wiki"`) and `limit`. One call searches both sources.
- `plan_camping` (new): one camper or a group, one night or several (`until_day`); `ap=-1`
  (default) plans as many AP as needed, `ap=0` none; `nearby=True` lists defensive items on
  nearby zones; `record=False` for a what-if.
- `get_town_overview`: `detail` takes `compact` (default), `citizens`, `defense`, `full`.

If your client keeps a list of allowed tools, remove the seven above and add `plan_camping`.

### Changed output

- `find_expedition_path` and `plan_expedition_supplies`: citizens standing on a start zone
  outside town are listed first, with TRAPPED and the zone's CP reading; the path says when
  the walked AP exceed the start AP and supplies are needed.
- `plan_expedition_supplies`: one line per waypoint (moves, km, ruin, zombies, items).
- `get_town_overview` and its `defense` view: the defense's distance from both ends of
  tonight's attack estimate.
- `get_attack_forecast`: what other towns faced on the same day (median, middle half).
- `get_scout_map`: "Where the zombies are": the likely zoo and the ten highest exact counts
  with their day; today's counted list sorted by count.
- `plan_kill_route`: the route's zones estimated at 0 are listed, not left out.
- `plan_camping`: a group's night as numbered steps (upgrades and items before the hiding
  order); several nights give each camper's odds of surviving them all.
- `get_zone_details(item=…)` also matches item tags: `defense`, `defense part`, `heavy`.

## Releasing

1. Move the "Unreleased" entries under a new version heading, with the date; write the
   Upgrade notes when a tool or an argument changed (MINOR).
2. Set `RELEASE` in `src/myhordes_mcp/version.py` to the new version (used without git).
3. Commit, then `git tag -a vX.Y.Z -m "vX.Y.Z"` on that commit, push with `--follow-tags`.
4. Where the Discord bot runs: pull, `make check-toml`, fix `allowed_tools` if it reports
   missing or retired tools, restart the listener.
