"""
build_ruin_notes.py — write knowledge/ruins/ruins.md: one section per map ruin, so
search_knowledge finds a ruin by the name the map shows ("Strange Barn", "Citizen's Tent").
The wiki has pages for 8 ruins only (bot-eval plan gap G12).

Two sources, both read-only, no request:
  - the game source (myhordes-docker/myhordes, gitignored): RuinDataService.php run through
    `php` for the numbers only the game has (empty-dig chance, Hot Air Balloon only,
    explorable) and the drop weights;
  - the newest Fata archive under towns/ (building_data, item_data): ruin names in four
    languages and English item names, as the tools print them. Matched on the German name.
Km, camping bonus and places are in both: a difference is printed and the game wins.

Run again when the game changes (new season):

    .venv/bin/python scripts/build_ruin_notes.py [--game myhordes-docker/myhordes]
"""

import argparse
import gzip
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "knowledge" / "ruins" / "ruins.md"

# Drops tied to an event or a town option (DropMod values outside defaultMods() in
# src/Enum/DropMod.php) are left out: they are not in an ordinary town.
DEFAULT_MODS = {0, 1, 2, 3, 4, 5, 201}

PHP = r"""
$g = $argv[1];
require "$g/src/Enum/DropMod.php";
require "$g/src/Enum/ArrayMergeDirective.php";
require "$g/packages/myhordes-plugins/src/Interfaces/FixtureProcessorInterface.php";
require "$g/packages/myhordes-fixtures/src/templates/Service/RuinDataService.php";
$data = [];
(new MyHordes\Fixtures\Service\RuinDataService())->process($data);
echo json_encode($data, JSON_UNESCAPED_UNICODE);
"""


def game_ruins(game: Path) -> dict:
    out = subprocess.run(["php", "-r", PHP, "--", str(game)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def fata_catalogues() -> tuple[list[dict], dict[str, str], Path]:
    """building_data and {item uuid: English name} from the newest Fata archive."""
    files = sorted((ROOT / "towns").glob("*/cache/day-*.towndata*.json.gz"), key=lambda p: p.stat().st_mtime)
    for path in reversed(files):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            raw = json.load(f)
        if raw.get("building_data") and raw.get("item_data"):
            items = {i["uuid"]: i.get("name_en") or i["uuid"] for i in raw["item_data"] if i.get("uuid")}
            return raw["building_data"], items, path
    sys.exit("No Fata archive with building_data under towns/.")


def drops(entry: dict) -> list[tuple[str, int]]:
    """Default drops as (item uuid, weight); event and option drops removed."""
    result = []
    for uuid, w in (entry.get("drops") or {}).items():
        if isinstance(w, list):          # [weight, DropMod]
            if w[1] not in DEFAULT_MODS:
                continue
            w = w[0]
        elif isinstance(w, dict):        # {"mod": ...} variants (Christmas)
            continue
        result.append((uuid, int(w)))
    return result


def share(w: int, total: int) -> str:
    p = 100 * w / total
    return "<1%" if p < 1 else f"{p:.0f}%"


def section(e: dict, names: dict, items: dict) -> list[str]:
    lines = []
    others = ", ".join(f"{names[k]} ({k})" for k in ("de", "fr", "es") if names.get(k))
    where = f"{e['min_dist']}–{e['max_dist']} km from town" if e["max_dist"] < 100 else f"{e['min_dist']}+ km from town"
    kind = "Explorable ruin (search inside it room by room, see its wiki page)" if e.get("explorable") else "Ruin"
    lines.append(f"{kind}, {where}." + (" Found only from the Hot Air Balloon." if e.get("air_only") else ""))
    lines.append(f"Other names: {others}." if others else "")
    if not e.get("explorable"):
        cap = e.get("capacity", 0)
        room = "no limit" if cap < 0 else f"{cap} place{'s' if cap != 1 else ''}"
        lines.append(f"- Camping: {e['camping']:+d}% while there is room inside ({room}); once full, "
                     f"−25% like no ruin.")
        empty = e.get("empty", 0.25)
        lines.append(f"- Digging: {100 - round(empty * 100)}% of digs find an item before modifiers "
                     f"({round(empty * 100)}% empty; Scavenger +20%, eye wound or drunk −20%, night malus).")
    found = drops(e)
    total = sum(w for _, w in found)
    if total:
        found.sort(key=lambda d: (-d[1], items.get(d[0], d[0])))
        listed = ", ".join(f"{items.get(u, u)} {share(w, total)}" for u, w in found)
        lines.append(f"- Finds (share of the items found): {listed}.")
    return [f"## {names['en']}", ""] + [l for l in lines if l]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--game", default=str(ROOT / "myhordes-docker" / "myhordes"), help="game source folder")
    args = ap.parse_args()
    game = Path(args.game)
    ruins = game_ruins(game)
    catalogue, items, fata_file = fata_catalogues()
    by_de = {b.get("name_de"): b for b in catalogue}
    commit = subprocess.run(["git", "-C", str(game), "log", "-1", "--format=%h %cs"],
                            capture_output=True, text=True).stdout.strip() or "unknown"

    sections, missing = [], []
    for key, e in ruins.items():
        b = by_de.get(e["label"])
        if b is None:
            missing.append(e["label"])
            names = {"en": e["label"]}
        else:
            names = {k: b.get(f"name_{k}") for k in ("en", "de", "fr", "es")}
            for game_key, fata_key in (("min_dist", "min_km"), ("max_dist", "max_km"),
                                       ("camping", "camp_boost"), ("capacity", "camp_slots")):
                if b.get(fata_key) is not None and b[fata_key] != e.get(game_key):
                    print(f"note: {names['en']}: {game_key} game {e.get(game_key)} vs Fata {b[fata_key]}")
            fata_drops = {u: (w[0] if isinstance(w, list) else w) for u, w in (b.get("drops") or {}).items()
                          if not isinstance(w, dict)}
            game_drops = dict(drops(e))
            if game_drops != {u: w for u, w in fata_drops.items() if u in game_drops} or set(fata_drops) - set(game_drops):
                print(f"note: {names['en']}: drops differ from Fata's (old game source? pull it first)")
        sections.append((names["en"].lower(), section(e, names, items)))
    if missing:
        print("not in Fata's catalogue (German name kept): " + ", ".join(missing))

    head = [
        "# Ruins",
        "",
        "## About these ruin notes",
        "",
        "One section per map ruin (\"building\" on a zone), by the English name the map shows.",
        f"Generated by `scripts/build_ruin_notes.py` from the game source ({commit}) and Fata's",
        "ruin and item catalogues; do not edit by hand. Rules used: camping bonus and places are",
        "the ruin's camp bonus (`plan_camping` applies it with every other term; tactics/game-mechanics.md",
        "› Camping odds), digging chance = 1 − empty chance + job dig bonus (Scavenger +20%), −20%",
        "with an eye wound or drunk, minus the night malus (CitizenChanceQueryListener). Finds = each item's weight in the ruin's drop",
        "table: the share of what a successful dig gives, event and town-option drops left out.",
        "A ruin's digs run out (the map shows the digs left); a depleted ruin gives nothing.",
    ]
    body = []
    for _, lines in sorted(sections):
        body += [""] + lines
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(head + body) + "\n", encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(sections)} ruins (names and items from {fata_file.relative_to(ROOT)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
