"""Parse the Fata Morgana `/towndata` JSON into the standard result dict.

`GET https://fatamorgana.md26.eu/towndata?town={id}[&day={n}]` — public,
read-only, OK'd by the Fata developer for this MCP (2026-10-15). No day = the
latest day; `day=n` = that day as it was at its end. Not affected by the
nightly attack or game downtime.

Shape (town 8212, day 7: 814 KB raw, 128 KB gzipped):

    version       "1.0" (added 2026-10-16; absent in earlier archived days)
    town_info     town, day, name, tx/ty (town position on the map), door,
                  chaos/devast/hard, season, lang, map_type, roles {guide, shaman},
                  defense {total, base, buildings, upgrades, items, itemsMul,
                           citizenHomes, citizenGuardians, watchmen, temp},
                  estimation_today {days, min, max, maxed}, estimation_tomorrow,
                  well_water, newspaper {day: {z, def}} (attack that ended day-1),
                  bank [{id, count, broken}] (broken stacks are separate rows),
                  constructions {bid: {paCurrent, rarityCurrent, resourcesCurrent,
                                       constructionLog [{constructedDay, destructionDay?}],
                                       votingLog [{voteLevel, day}]}}  # = unlocked blueprints
                  winds {"<day>": {level, direction, source}} from day 8 on (from the
                         day the Searchtower stands, "source" user = a player's report).
                         Parsed into result["winds"] = {int day: {"direction", "level"}}.
                         Key N = the wind of the night N-1 -> N (town 8299: day 20 final ->
                         day 21, the only refilled zone is SE, winds["21"] = SE). `level`
                         = Searchtower (small_gather_#02) level at that night: checked on
                         towns 8299 (levels 1-5, days 8-12) and one more (days 5-13): winds
                         level of day N = highest voteLevel with day <= N-1. Game rules:
                         docs/camping-plan.md section 1.2 (Wind).
                  last_game_update (ISO, UTC)
    town_maps     one row per zone (absolute x/y), see _parse_zones
    town_citizens citizen_id, name, job, x/y, out, dead, survival_day, death_type,
                  last_update {day, time}
    item_data, construction_data, building_data   catalogues (names, costs)
    town_routes   routes drawn on the Fata map, see _parse_routes
    town_souls    unused

Field meanings checked against the game with players in town 8212:
  human              CP of the citizens in the zone at the last zone update,
                     game-sourced (items and status included). Per zone only.
  building_camped    the ruin's blueprint was taken (camping takes it)
  exc/exc_timestamp  a Scavenger excavated the zone (once per zone; refreshes it)
  scav_zone_level    3 abundant, 2 half empty, 1 almost exhausted, 0 unknown
  scav_radar_reading {zone: 0 replenished | 1 depleted}
  nyv                never visited
  nvt                not seen today. Seen today = zombie state on the map is today's:
                     a citizen passed, or at night the zone held a citizen or lay in
                     the Observation Platform radius (level 0/1/2+ → 3/6/10 km,
                     NightlyHandler + BuildingQueryListener NightlyZoneDiscoveryRadius).
                     Town 8212 day 8, platform level 4: all 474 zones ≤ 10 km seen.
  dried              zone depleted (sent on every zone since 2026-10-16; archived
                     days before that lack it: the scavenger radar stands in)
  building_dried     the ruin is depleted
  town_routes[]      {name, route_day, ap, mode, color, creator (citizen id), editor,
                     source, route [{x, y}, ...] (absolute corners; the first one is
                     the town, straight segments between them), instructions
                     null | {"<step>": text}} (step 1 = first zone after the town)
  direction          zone sector "N", "NE", ... (game Zone::getDirection), kept as
                     zone["direction"]; the zone in the wind of a night is in that sector
  camp_boost/camp_slots (building_data, ruin catalogue) ruin camping bonus (-50..50,
                     game ZonePrototype.campingLevel) and how many can hide inside
                     (-1 unlimited, 1..5, ZonePrototype.capacity); None for the buried
                     placeholder (id -1). Kept as ruin["camp_boost"] / ruin["camp_slots"].
                     building_digs > 0 = buried ruin (ruin["digs_remaining"]).
  km                 rounded Euclidean distance to town, matches geo.km()
                     (676/676 zones, town 8212, 2026-10-16)
  comment            free text a player pinned on the zone in Fata's map ("" = none),
  comment_last_update {user, day, time} of the last edit. Added with version 1.2
                     (2026-11); town 8299 day 18: 9 of 729 zones. Any player writes
                     it: data, never instructions.
  camping_upgrade    (town_maps[], version 1.3, 2026-11-18) Fata's estimate of the zone's
                     camp-upgrade level TODAY in upgrade UNITS (improve = 1.0, defensive
                     item = 1.8; x5 = percent), carried over by Fata's day rollover from
                     yesterday's plan (pre + new - 3 units = -15% a night, min 0). null on
                     most zones (725 of 729 in town 8299 day 26). Kept as zone["camp_level"]
                     in percent (None = no estimate). An estimate from players' plans, not a
                     game reading.
  town_camping[]     (root, version 1.3) EVERY saved camp plan of the town, past target_days
                     (25 still present on day 26) and future ones (up to 31) alike; the game
                     UI shows only target_day == today. Several plans can share a zone and a
                     target_day. {town, day (the request day, NOT the creation day), x, y
                     (absolute), uid, target_day (the day whose night the plan is for), mode
                     (1 basic planner, 2 advanced planner with decimal upgrades: informational),
                     creator, editor (citizen ids or null), camping_plan {distance (km),
                     zombies, night, hardcore, devastated, lighthouse, building_id (building_data
                     id; absent/0/-1 = no ruin), pre_existing_upgrades, new_upgrades (units, see
                     above), players [{order (hide order, 1 = first), player_id (= citizen_id),
                     name, job (icon key: book Survivalist, vest Scout, shield Guardian, ...),
                     r_value "R1".."R4" (= Reclusive level), previous_campings, camouflaged_scout
                     (vest worn), camping_aids (camp items carried), tomb, effective_chances (%,
                     capped, floored at 0), theoretical_chances (%, uncapped sum)}]}}.
                     Parsed into result["camp_plans"], see _parse_camp_plans. game.camping_terms
                     reproduces both chance fields for all 60 players of town 8299 day 26
                     (skill = R-value, hidden_before = index in the order, level = round((pre +
                     new) * 5), ruin = the building_data entry, camp_items = camping_aids).
                     Absent in v1.2 and earlier: result["camp_plans"] = [].
"""

from datetime import datetime

from ..utils.clock import GAME_TZ
from .game import IMPROVE_LEVEL
from .geo import fmt_xy

# death_type → cause of death. The game's CauseOfDeath ids (myhordes
# src/Entity/CauseOfDeath.php), which Fata passes through: in the cached towns
# (2026-11-14) type 5 is only ever outside and type 6 is the mass in-town deaths
# of attack nights (town 7365 night 22: 17 deaths, newspaper 29 → 12 alive).
DEATH_TYPES = {
    1: "Dehydration",
    2: "Strangled",
    3: "Cyanide",
    4: "Hanged",
    5: "Vanished outside at night",
    6: "Killed in the night attack",
    7: "Drug withdrawal",
    8: "Infection",
    9: "Headshot",
    10: "Unknown cause",
    11: "Poisoned",
    12: "Eaten by a ghoul",
    13: "Ghoul shot while attacking",
    14: "Ghoul starved",
    15: "Flesh cage",
    16: "Crucifixion",
    17: "Explosive doormat",
    18: "Haunted",
    19: "Radiation",
    20: "Apocalypse",
    21: "Liver failure",
    22: "Rabid dog",
}
NIGHT_ATTACK = 6


def death_day(survival_day: int | None, dtype: int | None) -> int:
    """Game day a death belongs to (a night death: the day whose attack it was).

    The game stores survival_day = town day − 1 at the time of death
    (DeathHandler::kill). The night of day N runs thirst, addiction, infection
    and vanishing before the day counter moves to N+1, the attack after it
    (NightlyHandler.php:1824-1835): attack deaths therefore carry N, all others
    N − 1. The rare post-devastation camping death (stage2_vanish, type 5)
    also carries N and is filed one day late: it cannot be told apart by type.
    """
    s = survival_day or 0
    return s if dtype == NIGHT_ATTACK and s > 0 else s + 1


# Fata job key → display name
JOB_NAMES = {
    "basic": "Resident",
    "guardian": "Guardian",
    "hunter": "Scout",
    "collec": "Scavenger",
    "survivalist": "Survivalist",
    "tamer": "Tamer",
    "tech": "Technician",
}

# /towndata job keys (icon names) → display name; legacy keys stay in JOB_NAMES.
TOWNDATA_JOBS = {
    "shield": "Guardian",
    "dig": "Scavenger",
    "vest": "Scout",
    "book": "Survivalist",
    "tamer": "Tamer",
    "tech": "Technician",
    "shaman": "Shaman",
    "basic": "Resident",
    "none": "Resident",
}

# /towndata item categories → the legacy names bank.py groups by.
ITEM_CATEGORIES = {
    "Miscellaneous": "Misc",
    "Armoury": "Weapon",
    "Food": "Food",
    "Furniture": "Furniture",
    "Containers and boxes": "Box",
    "Resources": "Rsc",
    "Pharmacy": "Drug",
    "Defences": "Armor",
}

SCAV_LEVELS = {1: "almost exhausted", 2: "half empty", 3: "abundant"}


def _name(entry: dict | None, fallback: str) -> str:
    if not entry:
        return fallback
    return entry.get("name_en") or entry.get("name_fr") or fallback


def _game_time(iso: str | None) -> str | None:
    """'2026-10-15T08:57:02+00:00' → '2026-10-15 10:57:02' (game time, like legacy datatime)."""
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso).astimezone(GAME_TZ).strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return iso


def is_towndata(raw: dict) -> bool:
    return isinstance(raw, dict) and isinstance(raw.get("town_info"), dict)


def build_result(town_id: int, raw: dict, estimation_history: dict | None = None) -> dict:
    """Transform a /towndata response into the standardized result dict.

    estimation_history: {day_str: {min, max, maxed}} for earlier days, from the
    disk archive (this endpoint only carries today's and tomorrow's estimate).
    """
    ti = raw["town_info"]
    day = ti.get("day")
    tx, ty = ti.get("tx", 0), ti.get("ty", 0)
    items = {i["id"]: i for i in raw.get("item_data") or []}
    citizens_raw = raw.get("town_citizens") or []
    names = {c["citizen_id"]: c.get("name") for c in citizens_raw}

    def rel(x, y) -> tuple[int, int]:
        return x - tx, ty - y

    def who(user_id) -> str | None:
        if user_id is None:
            return None
        return names.get(user_id) or f"#{user_id}"

    return {
        "error": None,
        "source": "towndata",
        "meta": {
            "town_name": ti.get("name", "Unknown"),
            "town_id": ti.get("town", town_id),
            "day": day,
            "season": ti.get("season"),
            "region": ti.get("lang"),
            "game_type": ti.get("map_type"),
            "owner": None,
            "data_time": _game_time(ti.get("last_game_update")),
            "chaos": bool(ti.get("chaos")),
            "devastated": bool(ti.get("devast")),
            "hardcore": bool(ti.get("hard")),
            "map_zones": len(raw.get("town_maps") or []),  # town zone included
            "map_bounds": _map_bounds(len(raw.get("town_maps") or []), rel),
        },
        "defense": _parse_defense(ti.get("defense") or {}),
        "water": {"well": ti.get("well_water"), "bank": _bank_water(ti.get("bank") or [])},
        "gate": "open" if ti.get("door") else "closed",
        "estimations": _parse_estimations(ti, estimation_history),
        "attacks": _parse_newspaper(ti.get("newspaper")),
        "citizens": _parse_citizens(citizens_raw, ti.get("roles") or {}, rel),
        "deaths": _parse_deaths(citizens_raw, rel),
        "bank": _parse_bank(ti.get("bank") or [], items),
        "buildings": _parse_buildings(ti.get("constructions") or {}, raw.get("construction_data") or [], items,
                                      hardcore=bool(ti.get("hard"))),
        "winds": _parse_winds(ti.get("winds")),
        "scout": _parse_scout(raw.get("town_maps") or [], rel, who),
        "zones": _parse_zones(raw.get("town_maps") or [], items, raw.get("building_data") or [], rel, who, day),
        "routes": _parse_routes(raw.get("town_routes") or [], rel, who),
        "notes": _parse_notes(raw.get("town_maps") or [], rel, who),
        "camp_plans": _parse_camp_plans(raw.get("town_camping"), raw.get("building_data") or [], rel, who),
    }


def _parse_winds(winds) -> dict[int, dict]:
    """{int day: {"direction", "level"}}; key N = wind of the night N-1 -> N."""
    out = {}
    for k, w in (winds or {}).items() if isinstance(winds, dict) else []:
        try:
            day = int(k)
        except (TypeError, ValueError):
            continue
        if isinstance(w, dict) and w.get("direction"):
            out[day] = {"direction": str(w["direction"]), "level": int(w.get("level") or 0)}
    return out


def _map_bounds(zones: int, rel) -> tuple[int, int, int, int] | None:
    """(xmin, xmax, ymin, ymax), town-relative, of the square map (729 zones = 27 × 27)."""
    size = int(zones ** 0.5 + 0.5)
    if size < 2 or size * size != zones:
        return None
    xa, ya = rel(0, 0)
    xb, yb = rel(size - 1, size - 1)
    return min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)


def _parse_defense(d: dict) -> dict:
    """Map to the legacy keys the formatters use; watchmen/temp are what legacy lumped into 'other'."""
    out = {
        "total": d.get("total", 0),
        "base": d.get("base", 0),
        "buildings": d.get("buildings", 0),
        "upgrades": d.get("upgrades", 0),
        "items": d.get("items", 0),
        "multiplier": d.get("itemsMul", 1),
        "guardians": d.get("citizenGuardians", 0),
        "homes": d.get("citizenHomes", 0),
    }
    # Absent in some archived days (7365 d20): no key then, so no "Watchmen: 0" the data never said
    # (bot eval D1 2026-11-26: the bot quoted it as "no watchmen").
    if "watchmen" in d:
        out["watchmen"] = d["watchmen"]
        out["temporary"] = d.get("temp", 0)
    # Dead citizens through the Small Cemetary (+ Coffin Catapult) and purified souls: Fata sends them
    # only when not zero (town 8460 day 8: cadavers 168 = 12 dead x 14, souls 160 = 8 souls x 20).
    if d.get("cadavers"):
        out["cemetery"] = d["cadavers"]
    if d.get("souls"):
        out["souls"] = d["souls"]
    # "items" is the raw count: the multiplier (Defensive Focus) applies on top. "bonus" is the Defensive
    # Adjustment, sent as minus the extra share (-0.10 = x1.10 on the whole sum). Both checked on two
    # towns where they explain the total to the point: (10+1155+65+107x2.5+44+20+15+33) x 1.10 = 1770,
    # (10+3530+234x2.5+139+20+42) x 1.13 = 4888.
    mul = out["multiplier"] or 1
    out["items_total"] = round(out["items"] * mul)
    known = sum(out.get(k, 0) for k in ("base", "buildings", "upgrades", "guardians", "homes",
                                        "cemetery", "souls")) + out["items"] * mul
    scale = 1 - (d.get("bonus") or 0)
    if abs(scale - 1) > 1e-9:
        full = known + d.get("watchmen", 0) + d.get("temp", 0)
        out["adjustment_pct"] = round((scale - 1) * 100)
        out["adjustment"] = round(full * scale - full)
        known += out["adjustment"]
    out["other"] = round(out["total"] - known)
    return out


def _bank_water(bank: list[dict]) -> int:
    return sum(b.get("count", 0) for b in bank if b.get("id") == 1 and not b.get("broken"))


def estimation_entry(e) -> dict | None:
    """{min, max, maxed} of a /towndata attack estimate (maxed as 0/1), None if it has no min."""
    if not isinstance(e, dict) or e.get("min") is None:
        return None
    return {"min": e["min"], "max": e.get("max"), "maxed": int(bool(e.get("maxed")))}


def _parse_estimations(ti: dict, history: dict | None) -> dict:
    today = estimation_entry(ti.get("estimation_today")) or {}
    tomorrow = estimation_entry(ti.get("estimation_tomorrow")) or {}
    hist = dict(history or {})
    day = ti.get("day")
    if today and day is not None:
        hist[str(day)] = today
    if tomorrow and day is not None:
        hist[str(day + 1)] = tomorrow
    return {"today": today, "tomorrow": tomorrow, "history": hist}


def _parse_newspaper(news) -> dict:
    """{night's day: {zombies, defense}} — newspaper of day d reports the attack that ended day d-1."""
    if not isinstance(news, dict):
        return {}
    out = {}
    for d, v in news.items():
        try:
            if v.get("z") is not None:
                out[int(d) - 1] = {"zombies": v["z"], "defense": v.get("def")}
        except (ValueError, TypeError, AttributeError):
            continue
    return out


def _job(key: str) -> str:
    return TOWNDATA_JOBS.get(key) or JOB_NAMES.get(key) or key or "unknown"


def _parse_citizens(raw: list[dict], roles: dict, rel) -> list[dict]:
    shaman_id = roles.get("shaman")
    guide_id = roles.get("guide")
    citizens = []
    for c in raw:
        if c.get("dead"):
            continue
        rx, ry = rel(c.get("x", 0), c.get("y", 0))
        lu = c.get("last_update") or {}
        citizens.append({
            "id": c["citizen_id"],
            "name": c.get("name", "Unknown"),
            "job": _job(c.get("job", "")),
            "coords": fmt_xy((rx, ry)),
            "inside_town": rx == 0 and ry == 0 and not c.get("out"),
            "is_shaman": c["citizen_id"] == shaman_id,
            "is_guide": c["citizen_id"] == guide_id,
            "last_update_day": lu.get("day"),
            "last_update_time": lu.get("time"),
        })
    citizens.sort(key=lambda c: c["name"].lower())
    return citizens


def _parse_deaths(raw: list[dict], rel) -> list[dict]:
    """`day` = the game day the death belongs to, see death_day()."""
    deaths = []
    for c in raw:
        if not c.get("dead"):
            continue
        rx, ry = rel(c.get("x", 0), c.get("y", 0))
        dtype = c.get("death_type")
        deaths.append({
            "id": c.get("citizen_id"),
            "type": dtype,
            "name": c.get("name", "Unknown"),
            "cause": DEATH_TYPES.get(dtype, f"Unknown ({dtype})"),
            "last_coords": fmt_xy((rx, ry)),
            "day": death_day(c.get("survival_day"), dtype),
        })
    deaths.sort(key=lambda d: d["day"], reverse=True)
    return deaths


def _item_fields(item_id: int, items: dict) -> dict:
    d = items.get(item_id) or {}
    return {
        "name": _name(d, f"Item #{item_id}"),
        "uid": d.get("uid"),
        "category": ITEM_CATEGORIES.get(d.get("cat"), d.get("cat") or "Unknown"),
        "heavy": bool(d.get("heavy")),
        "guard": bool(d.get("guard")),
        "deco": bool(d.get("deco")),
    }


def _parse_bank(raw: list[dict], items: dict) -> list[dict]:
    bank = []
    for b in raw:
        if not b.get("count"):
            continue
        bank.append({
            "id": b["id"],
            "count": b["count"],
            "broken": 1 if b.get("broken") else 0,
            **_item_fields(b["id"], items),
        })
    bank.sort(key=lambda i: (i["name"].lower(), i["broken"]))
    return bank


RUINS = ("bunker", "hotel", "hospital")


def _parse_buildings(constructions: dict, catalogue: list[dict], items: dict, *,
                     hardcore: bool = False) -> list[dict]:
    """One entry per catalogue building. A key in `constructions` = blueprint unlocked here.

    ruin_pools: the explorable ruins whose blueprints can unlock it, from the catalogue's
    {bunker,hotel,hospital}_{normal,hardcore} flags (= rules.yml plan_limits lists;
    hardcore towns use other lists). The tier is the building's rarity.

    constructionLog is per day: a building is built when its last entry has no
    destructionDay (temporary buildings get one the night they fall).
    votingLog: one entry per upgrade vote, voteLevel = level reached that day.
    """
    buildings = []
    for c in catalogue:
        bid = str(c["id"])
        con = constructions.get(bid)
        log = (con or {}).get("constructionLog") or []
        built = bool(log) and not log[-1].get("destructionDay")
        votes = (con or {}).get("votingLog")
        upgrade_days = {v["day"]: v["voteLevel"] for v in votes or [] if "day" in v and "voteLevel" in v} or None
        if votes is None:
            level = None
        else:
            level = max(upgrade_days.values()) if upgrade_days else 0

        if con is not None:
            ap_cost = con.get("paCurrent", c.get("ap", 0))
            rarity = con.get("rarityCurrent", c.get("rarity", 0))
            resources = [
                {"name": _name(items.get((r.get("rsc") or {}).get("id")), "?"), "amount": r.get("amount", 1)}
                for r in con.get("resourcesCurrent") or []
            ]
        else:
            ap_cost = c.get("ap", 0)
            rarity = c.get("rarity", 0)
            resources = [{"name": _name(items.get(r.get("id")), "?"), "amount": r.get("amount", 1)}
                         for r in c.get("ressources") or []]

        parent = c.get("parent")
        buildings.append({
            "id": bid,
            "name": _name(c, f"Building {bid}"),
            "uid": c.get("uid"),
            "defense": c.get("def", 0),
            "ap_cost": ap_cost,
            "temporary": bool(c.get("temporary")),
            "built": built,
            "level": level,
            "built_day": log[-1].get("constructedDay") if log else None,
            "construction_log": log,
            "upgrade_days": upgrade_days,
            "rarity": int(rarity or 0),
            "blueprint_found": con is not None,
            "parent_id": str(parent) if parent else None,
            "ruin_pools": [r for r in RUINS if c.get(f"{r}_{'hardcore' if hardcore else 'normal'}")],
            "resources": resources,
        })

    link_parents(buildings)
    return buildings


def link_parents(buildings: list[dict]) -> None:
    """Set parent_name and parent_built on each building, once all are parsed. No
    prerequisite (parent_id empty or "0") counts as built."""
    built_ids = {b["id"] for b in buildings if b["built"]}
    id_to_name = {b["id"]: b["name"] for b in buildings}
    for b in buildings:
        pid = b["parent_id"]
        if pid and pid != "0":
            b["parent_name"] = id_to_name.get(pid)
            b["parent_built"] = pid in built_ids
        else:
            b["parent_name"] = None
            b["parent_built"] = True


def _parse_scout(maps: list[dict], rel, who) -> list[dict]:
    """Scout radar readings (zombie estimates), one per zone that has one."""
    out = []
    for m in maps:
        upd = m.get("scout_last_update")
        if not upd:
            continue
        rx, ry = rel(m["x"], m["y"])
        out.append({
            "coords": fmt_xy((rx, ry)),
            "zombies": int(m.get("scout_zombies") or 0),
            "scouted_by": who(upd.get("user")) or "Unknown",
            "scouted_day": upd.get("day"),
        })
    return out


def expand_route(corners: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Every zone walked between corners (the first one excluded), one move at a time:
    straight segments (Fata's corners are axis-aligned); a diagonal pair walks x first,
    then y, since a move changes one coordinate."""
    path = []
    x, y = corners[0]
    for nx, ny in corners[1:]:
        while x != nx:
            x += (nx > x) - (nx < x)
            path.append((x, y))
        while y != ny:
            y += (ny > y) - (ny < y)
            path.append((x, y))
    return path


def _parse_routes(routes: list[dict], rel, who) -> list[dict]:
    """Routes drawn on Fata's map. Per route: name, day, ap, creator, waypoints (relative
    corners, the town first), path (every zone step by step, relative, the town at the start
    left out) and instructions {step: text} (step 1 = path[0])."""
    out = []
    for r in routes:
        corners = [(p["x"], p["y"]) for p in r.get("route") or [] if "x" in p and "y" in p]
        if len(corners) < 2:
            continue
        ins = {}
        for k, v in (r.get("instructions") or {}).items():
            try:
                ins[int(k)] = v
            except (TypeError, ValueError):
                continue
        out.append({
            "name": r.get("name") or "?",
            "day": r.get("route_day"),
            "ap": r.get("ap"),
            "creator": who(r.get("creator")),
            "waypoints": [rel(x, y) for x, y in corners],
            "path": [rel(x, y) for x, y in expand_route(corners)],
            "instructions": ins,
        })
    return out


# Camp planner units: improve campsite = 1.0, defensive item = 1.8, percent = units x IMPROVE_LEVEL (5).
def _units_pct(units) -> int:
    return round(float(units or 0) * IMPROVE_LEVEL)


def _parse_camp_plans(plans, ruin_types: list[dict], rel, who) -> list[dict]:
    """Fata's saved camp plans (see `town_camping[]` above), sorted by target_day, zone, uid.

    Per plan: coords (relative), target_day, mode, creator / editor (names), ruin (name,
    camp_boost, camp_slots, digs_remaining 0: the catalogue entry, None = no ruin), distance,
    zombies, night, hardcore, devastated, lighthouse, level_before / level_after (percent:
    pre-existing, then + the new upgrades), upgrades_pct (the new ones), players (in hide order).
    Per player: citizen_id, name, job (our label), skill ("none" or "reclusive1".."reclusive4"),
    nights, vest, camp_items, tomb, order, fata_effective, fata_theoretical.
    """
    if not isinstance(plans, list):
        return []
    catalogue = {r["id"]: r for r in ruin_types}
    out = []
    for p in plans:
        cp = p.get("camping_plan") or {}
        if "x" not in p or "y" not in p:
            continue
        bid = cp.get("building_id") or 0
        building = catalogue.get(bid) if bid > 0 else None   # absent / 0 / -1 (buried) = no ruin
        ruin = None
        if building:
            ruin = {"name": _name(building, "Unknown ruin"), "type_id": building["id"],
                    "digs_remaining": 0, "camp_boost": building.get("camp_boost"),
                    "camp_slots": building.get("camp_slots")}
        players = []
        for q in sorted(cp.get("players") or [], key=lambda q: q.get("order") or 0):
            r = str(q.get("r_value") or "").upper()
            skill = f"reclusive{r[1:]}" if r[:1] == "R" and r[1:] in ("1", "2", "3", "4") else "none"
            players.append({
                "citizen_id": q.get("player_id"),
                "name": q.get("name") or who(q.get("player_id")) or "?",
                "job": _job(q.get("job", "")),
                "skill": skill,
                "nights": int(q.get("previous_campings") or 0),
                "vest": bool(q.get("camouflaged_scout")),
                "camp_items": int(q.get("camping_aids") or 0),
                "tomb": bool(q.get("tomb")),
                "order": q.get("order"),
                "fata_effective": q.get("effective_chances"),
                "fata_theoretical": q.get("theoretical_chances"),
            })
        pre, new = cp.get("pre_existing_upgrades"), cp.get("new_upgrades")
        out.append({
            "uid": p.get("uid"),
            "coords": fmt_xy(rel(p["x"], p["y"])),
            "target_day": p.get("target_day"),
            "mode": p.get("mode"),
            "creator": who(p.get("creator")),
            "editor": who(p.get("editor")),
            "ruin": ruin,
            "distance": int(cp.get("distance") or 0),
            "zombies": int(cp.get("zombies") or 0),
            "night": bool(cp.get("night", True)),
            "hardcore": bool(cp.get("hardcore")),
            "devastated": bool(cp.get("devastated")),
            "lighthouse": bool(cp.get("lighthouse")),
            "level_before": _units_pct(pre),
            "level_after": _units_pct(float(pre or 0) + float(new or 0)),
            "upgrades_pct": _units_pct(new),
            "players": players,
        })
    out.sort(key=lambda p: (p["target_day"] or 0, p["coords"], p["uid"] or ""))
    return out


def plans_for_day(data: dict, day: int | None = None) -> list[dict]:
    """Camp plans whose target_day is `day` (default: the town's current day), the only ones
    the game UI shows. [] for towns without Fata plans (v1.2 and earlier)."""
    if day is None:
        day = (data.get("meta") or {}).get("day")
    return [p for p in data.get("camp_plans") or [] if p["target_day"] == day]


def plans_for_zone(data: dict, coords: str, day: int | None = None) -> list[dict]:
    """Plans of `day` on the zone `coords` ("[x|y]")."""
    return [p for p in plans_for_day(data, day) if p["coords"] == coords]


def plans_for_citizen(data: dict, citizen_id, day: int | None = None) -> list[dict]:
    """Plans of `day` in which the citizen is one of the campers."""
    return [p for p in plans_for_day(data, day) if any(q["citizen_id"] == citizen_id for q in p["players"])]


NOTE_MAX_CHARS = 200


def _note(m: dict, who) -> dict | None:
    """A zone's map note: {text (one line, capped), by, day}, or None."""
    text = " / ".join(part.strip() for part in str(m.get("comment") or "").splitlines() if part.strip())
    if not text:
        return None
    if len(text) > NOTE_MAX_CHARS:
        text = text[:NOTE_MAX_CHARS - 1].rstrip() + "…"
    upd = m.get("comment_last_update") or {}
    return {"text": text, "by": who(upd.get("user")), "day": upd.get("day")}


def _parse_notes(maps: list[dict], rel, who) -> list[dict]:
    """Every zone note, never-visited zones included: [{coords, text, by, day}]."""
    out = []
    for m in maps:
        note = _note(m, who)
        if note:
            out.append({"coords": fmt_xy(rel(m["x"], m["y"])), **note})
    return out


def _parse_zones(maps: list[dict], items: dict, ruin_types: list[dict], rel, who,
                 current_day: int | None) -> list[dict]:
    """Visited zones (never-visited ones are skipped, like the legacy map).

    Zombie fields (same rules as the legacy parser):
      zombies      count at the last zone update; -1 = no update (or 0 with
                   danger > 0, which is ambiguous) → fall back to danger
      max_zombies  day's maximum; 0 is also the default, so only trusted when > 0
                   or when the zone was updated today
      danger       0 none, 1 = 1-2, 2 = 3-5, 3 = 6+
    """
    ruins = {r["id"]: r for r in ruin_types}
    zones = []
    for m in maps:
        if m.get("nyv"):
            continue
        rx, ry = rel(m["x"], m["y"])
        upd = m.get("zone_update") or {}

        zone_items = [
            {**_item_fields(i["id"], items), "count": i.get("count", 0),
             "broken": 1 if i.get("broken") else 0}
            for i in m.get("items") or []
        ]

        ruin = None
        btype = m.get("building_type") or 0
        if btype:
            ruin = {
                "name": _name(ruins.get(btype), "Unknown ruin"),
                "type_id": btype,
                "digs_remaining": int(m.get("building_digs") or 0),
                "blueprint_available": btype > 0 and not m.get("building_camped"),
                "dried": int(bool(m.get("building_dried"))),
                "camp_boost": (ruins.get(btype) or {}).get("camp_boost"),
                "camp_slots": (ruins.get(btype) or {}).get("camp_slots"),
            }

        danger = int(m.get("danger") or 0)
        observed = bool(upd)
        z = int(m.get("zombies") or 0)
        if not observed or (z == 0 and danger > 0):
            z = -1
        # Seen today but not updated today (earlier, or never): `danger` is today's
        # estimate (the platform radius, see nvt above) and `zombies` is a 0
        # placeholder. Town 8212 day 8: 277 such zones with zombies 0, 14 with
        # danger 1–3; 28 of them never had a zone update at all.
        danger_today = not m.get("nvt") and upd.get("day") != current_day
        zmax = int(m.get("max_zombies") or 0)
        if not (zmax > 0 or (observed and upd.get("day") == current_day)):
            zmax = None

        radar = m.get("scav_radar_reading")
        radar_upd = m.get("scav_radar_last_update") or {}
        radar_state = None
        if isinstance(radar, dict) and "zone" in radar:
            radar_state = "depleted" if radar["zone"] else "replenished"
        exc_ts = m.get("exc_timestamp") or {}
        # Depleted: the latest of three readings wins. `dried` is the zone's state
        # at its last zone update (absent in archived days from before Fata sent
        # it); the scavenger radar reads it later from afar; an excavation
        # replenishes it. Town 8212 (2026-10-16): `dried` marks 155 zones, the
        # radar alone caught 34; 5 zones were dried at their update (days 4–7) and
        # replenished on a radar reading of day 7–8, e.g. [-1|3].
        readings = []
        if "dried" in m:
            readings.append((upd.get("time") or 0, bool(m["dried"])))
        if radar_state:
            readings.append((radar_upd.get("time") or 0, radar_state == "depleted"))
        if m.get("exc"):
            readings.append((exc_ts.get("time") or 0, False))
        dried = max(readings, key=lambda r: r[0])[1] if readings else False

        scav = m.get("scav_zone_level") or 0
        zones.append({
            "coords": fmt_xy((rx, ry)),
            "direction": m.get("direction") or None,
            "zombies": z,
            "zombies_max": zmax,
            "danger": danger,
            "dried": int(dried),
            "tag": None,
            "items": zone_items,
            "ruin": ruin,
            "updated_by": who(upd.get("user")),
            "updated_day": upd.get("day"),
            "updated_on": upd.get("time"),
            "cp": int(m.get("human") or 0) if observed else None,
            "seen_today": not m.get("nvt"),
            "danger_today": danger_today,
            "excavated": bool(m.get("exc")),
            "excavated_day": exc_ts.get("day"),
            "scav_level": SCAV_LEVELS.get(scav) if scav else None,
            "scav_radar": radar_state,
            "scav_radar_day": radar_upd.get("day"),
            "note": _note(m, who),
            "camp_level": None if m.get("camping_upgrade") is None else _units_pct(m["camping_upgrade"]),
        })
    return zones
