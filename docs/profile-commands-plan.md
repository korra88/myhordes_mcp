# Plan: player profile commands and `/night`

Status: approved and implemented 2026-11-26 (steps 1-6); deploy (step 7) after the maintainer's OK.
agent with no prior context must be able to execute it from this file plus the code.

## Goal

Discord players set their in-game identity once with slash commands instead of asking the bot
to "remember" it, and the bot uses it in every conversation (threads and DMs):

| Command | Option (one, typed after the command) | Stores |
|---|---|---|
| `/set-name` | `name`: in-game name, e.g. `Korra` | name |
| `/set-build` | `skills`: SUPER levels, e.g. `S1U2P3E4R1` | skill levels |
| `/set-slots` | `slots`: free rucksack slots, e.g. `7` | free slots (bags found count) |
| `/profile` | none | shows what the bot knows; tells how to change or clear it |
| `/profile-clear` | none | deletes the profile file |
| `/night` | none | tonight at a glance, no model call (below) |

Decisions already taken by the maintainer (2026-11-26):

- The profile is pasted into the prompt **in threads too**, not only in DMs (it is game data the
  player gave on purpose; the free-form memory stays DM-only).
- The **job is not typed**: it is read from Fata by name (the town's citizen list has it).
- Commands must read simply for non-programmers: one option per command, so a player types
  `/set-name` then `Korra` (Discord shows the option label, the player only types the value).
  Parsing is lenient (case, spaces: `s1 u2 p3 e4 r1`, `E4 R1` = the others at 1).
- Free slots are settable on their own, since players keep the bags they find.
- Every `/set-build` and `/set-slots` is also **recorded in the town's log**, so past towns can
  be analysed with the builds people declared.
- `/night` is wanted now.

## Game facts the code relies on (checked)

- SUPER skills (wiki `Skills.md`, `wiki/processed/pages/Skills.md`): 5 groups **S**trategist,
  **U**niversity, **P**repared, **E**nduring, **R**eclusive, levels 1-4 (Beginner, Apprentice,
  Expert, Master). Notation `E2` = Enduring Apprentice. Beginner is always active; each level
  above costs one Power point **per town** (0/2/4 Power points by soul points, plus rare bonus
  points). So a build is per town, like the job: store the town with it.
  Validation: each level 1-4; a missing group = 1; more than 4 Power points (sum of level-1)
  is a **warning**, not an error (bonus points exist).
- What the levels mean for the tools (already in KB / primer): Enduring level = `second_wind`
  of `plan_expedition_supplies` / `find_expedition_path` / `plan_kill_route`; Reclusive level =
  the `R1-R4` skill of `plan_camping` campers (`Name:R2`), Heroic Return range; University level =
  Rescue range (U1-U3). Do not invent other effects: what the bot does with a level must come
  from the KB or the tool docs.
- Job: Fata `/towndata` `town_citizens[].job` icon key (`shield` Guardian, `vest` Scout, `book`
  Survivalist, `tamer`, `tech`, `dig`, ... mapping in `src/myhordes_mcp/fata/towndata.py`).

## Design

### 1. Profile store (myhordes_mcp)

`towns/_bot/profiles/<discord id>.json` (private towns repo, written on the Pi by the command
scripts only):

```json
{"name": "Korra", "skills": {"S": 1, "U": 2, "P": 3, "E": 4, "R": 1}, "slots": 7,
 "town_id": 8299, "build_day": 22, "updated": "2026-11-26T18:02:00+01:00"}
```

- `scripts/profile.py` (standard library only, like `scripts/set_town.py`, so it runs without the
  venv): subcommands `set-name NAME`, `set-build SKILLS`, `set-slots N`, `show`, `clear`, each with
  `--user <id>`; atomic write (tempfile + rename, as set_town.py); refuses an id that is not
  digits (same regex as set_town.py) and a name that is not a plausible in-game name (1-32 chars,
  letters, digits, `_-.`; reject anything else, it ends up in a prompt).
- `town_id` = the user's default town (`towns/_user_towns/<id>`, else `towns/_current_town`) at the
  time of `/set-build` or `/set-slots`; `build_day` = that town's current day from its cached
  `_meta.json` (no Fata request). When the user's town later differs from the profile's
  `town_id`, the rendered profile says the build was declared for another town.
- Job: looked up **at render time** from the latest archived towndata of the user's town
  (`towns/<folder>/cache/day-NN.towndata*.json.gz`, newest), by exact name match, case-insensitive.
  No Fata request from a command. Not found = "job: not found in the town's data".
- Reply texts for Discord: no file paths, no ids, in English, short; each confirms what was stored
  and how to see/clear it (`/profile`, `/profile-clear`). `/set-build` echoes the parsed levels
  (`Strategist 1, University 2, Prepared 3, Enduring 4, Reclusive 1`) and the Power-points warning.

Rendered profile (what goes into the prompt, built by `scripts/profile.py render --user <id>`,
also used by `/profile`):

```
Korra · job Guardian (Fata, town 8299 day 22) · skills S1 U2 P3 E4 R1 (declared day 22 of town 8299) · 7 free rucksack slots
```

### 2. Town log record (myhordes_mcp)

On `set-build` / `set-slots` (and `set-name` if a build exists), append one entry to
`towns/<town folder>/declared-builds.json`: `{"ts", "day", "name", "job", "skills", "slots"}` —
**no Discord id** (the town log is about players, by in-game name). Only when the town folder
exists.

Which town (maintainer question 2026-11-26, rule chosen): the user's own town
(`towns/_user_towns/<id>`) if set; otherwise the shared default town **only if the profile's name
is among that town's citizens** in its latest archived towndata (exact, case-insensitive; dead
citizens count: a build declared late is still that player's). No match, or no name yet = **no
log entry**; the profile itself is still saved, and the reply says the build was not recorded in a
town log and how to fix it (`/set-my-town`, or `/set-name` first). The profile's `town_id` follows
the same rule (empty when unresolved). Never a Fata request for this. Document the file in `docs/town-logs.md` (layout block). Pi-only writer, like the other
town logs (memory: `feedback_pi_only_town_logs`).

### 3. Listener: paste the profile into the prompt (discord_mcp, private repo)

Generic, consumer-agnostic option in the listener config (both tiers, thread and DM):

```toml
[profiles]
# A program printing one line about a Discord user, or nothing; `{user}` = the author id.
render = ["python3", "scripts/profile.py", "render", "--user", "{user}"]
timeout_seconds = 5
```

- `build_prompt` gets `profiles: dict[str, str]` (author id -> line) and adds, **every turn**
  (threads gather new authors), before the messages:
  `Profiles the players set with /set-name, /set-build, /set-slots (game data they gave; the job is
  read from Fata):` then `  <@id>: <line>` indented like message bodies (the existing anti-forgery
  indent, `      | `). Only authors of this turn's messages; empty output = no line.
- Never in the system prompt (it must stay byte-identical for the prompt cache: comment in
  `build_prompt`).
- A failing or slow render is skipped and logged (`profile_error=...`), never blocks the turn.
- Tests in `discord_mcp/tests` for: config parsing, build_prompt with/without profiles, render
  failure skipped.

### 4. Model instructions (myhordes_mcp)

- `prompts/discord.md` (or the primer, wherever the memory rules are): the profile is the player's
  own declaration; use it without asking again (name for `party`/`campers`, E level ->
  `second_wind`, R level -> camping skill, slots -> `slots`); a build for another town = ask
  whether it still holds. If a player asks to "remember" name/skills/slots, point them to the
  commands instead of `remember`.
- `remember` tool docstring (main.py): one line saying name, skills and slots have their own
  commands. Tool interface unchanged.
- `scripts/help.py` / `prompts/discord-help.md`: the new commands, one line each.

### 5. `/night` (myhordes_mcp)

`scripts/night.py --user <id>`: run with the project venv (`.venv/bin/python`, it imports the
server code), one `fetch_town_data` of the user's default town (a person typed the command: allowed
by the game rules; counts in usage stats like any fetch), output reused from the existing
formatters, at most ~800 characters, no model:

```
Example Town — day 20, 00:08 (10 min ago)
Defense 5248 vs tonight 5462–6277: 214 short of the minimum, 1029 short of the maximum.
Gate: closed · Well 14 · Bank water 52
Outside: 1 (Tester [-1|-1])
```

- The nightly-attack window error is shown as the client returns it.
- Names outside: the same list `get_town_overview` gives (public data in the town's thread).

### 6. Eval

- `tests/bot_eval/scenario.py`: optional scenario field `profile` (rendered line); `run.py` passes
  it to `listener.build_prompt` as the listener would (synthetic user id). Both backends.
- New scenarios in `towns/_eval/scenarios/` (private): `P2` thread, profile with E2/R3/7 slots,
  "camp 2 nights at [x|y], what do I take?" -> expects `second_wind=2` where a trip tool runs,
  `R3` in `campers`, `slots <= 6` (cargo); `P3` thread, profile for another town -> must ask
  whether the build still holds. `C1` copy with the memory line replaced by the profile (`C1p`).
- Measure: `ONLY=P2,P3,C1p REPEAT=3` Sonnet; core once; compare with `base-1126`.

## Steps (each ends with its checks green)

1. `scripts/profile.py` + unit checks (`tests/profile_checks.py`, `make profile-checks`): parse
   leniency, validation, Power-points warning, atomic write, render with/without job, other-town
   note, declared-builds append, clear. No network.
2. `scripts/night.py` + a golden-style check on a fixture (offline: point it at an eval fixture).
3. discord_mcp: `[profiles]` config + build_prompt + tests. Example toml in myhordes_mcp
   (`discord-listener.example.toml`) gets the six commands and `[profiles]`.
4. Prompts / help / remember docstring; `make check-toml`; goldens (only `_tools` changes).
5. Eval: scenario field, run.py, P2/P3/C1p; runs; compare.
6. Docs: `docs/discord.md` (commands, profile), `docs/town-logs.md`, CHANGELOG Unreleased (Added).
7. Deploy (maintainer OK): push both repos, Pi pull both, Pi toml: six `[[commands]]` + `[profiles]`
   (backup first, as before), restart listener (commands register at start), check start log and
   `/profile` + `/night` by hand in Discord.

## Out of scope

- Slots computed from skills (the rule is not in the KB; the player sets free slots).
- Any write to Fata or MyHordes; any scheduled request.
- Migrating existing `remember` lines (the bot will point players to the commands).
