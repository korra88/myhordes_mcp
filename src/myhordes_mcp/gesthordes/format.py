"""Gest'Hordes formatters: attack forecast/distribution and season-point extraction."""

from ..utils.fmt import estimate


def has_error(data: dict) -> bool:
    """Gest'Hordes results carry an `error` key only when the fetch failed."""
    return "error" in data


def atk_series(gh: dict | None) -> dict:
    """The `atk` block of the stats (per-day lists), {} for no data or an error."""
    if not gh or has_error(gh):
        return {}
    return gh.get("data", {}).get("stats", {}).get("atk", {})


def at_day(atk: dict, key: str, day: int, offset: int = 0) -> int | None:
    """Value of series `key` for `day`; offset -1 for the 0-based ones (morts_reels puts
    day N at index N-1). None outside the list."""
    series = atk.get(key, [])
    i = day + offset
    return series[i] if 0 <= i < len(series) else None


def _ville(data: dict) -> tuple[dict, dict]:
    """(stats, ville) blocks of a stats result."""
    stats = data.get("data", {}).get("stats", {})
    return stats, data.get("data", {}).get("general", {}).get("ville", {})


def _cell(v) -> str:
    return str(v) if v is not None else "—"


def extract_season_points(data: dict) -> int | None:
    """Extract the current season point total from Gest'Hordes stats."""
    try:
        return data["data"]["general"]["ville"]["nombre_point_saison"]
    except (KeyError, TypeError):
        return None


def _percentile(sorted_vals, pct):
    if not sorted_vals:
        return None
    idx = (len(sorted_vals) - 1) * pct / 100
    lo, hi = int(idx), min(int(idx) + 1, len(sorted_vals) - 1)
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo))


def tonight_distribution_line(data: dict) -> str | None:
    """'- Other towns on day 7: median 516, middle half 461-592, 377-882 (838 attacks)', or None."""
    stats, _ = _ville(data)
    day = stats.get("current_ville_jour", 0)
    samples = stats.get("atk", {}).get("atk", [])
    s = sorted(v for v in (samples[day] if 0 <= day < len(samples) else []) if v is not None)
    if not s:
        return None
    return (f"- Other towns on day {day} (Gest'Hordes samples): median {_percentile(s, 50)}, middle half "
            f"{_percentile(s, 25)}-{_percentile(s, 75)}, all {s[0]}-{s[-1]} ({len(s)} attacks)")


def format_attack_forecast(data: dict, distribution: bool = False) -> str:
    """Format the attack forecast from Gest'Hordes stats. Defense is left out: the
    tools take it from Fata only (get_town_overview, get_night_report)."""
    if has_error(data):
        return f"Error: {data['error']}"

    stats, ville = _ville(data)

    current_day = stats.get("current_ville_jour", 0)
    max_day = stats.get("max_jour", 35)
    town_name = ville.get("nom", "Unknown town")
    season = ville.get("saison", "?")

    atk_min = stats.get("atk", {}).get("atk_min_theo", [])
    atk_max = stats.get("atk", {}).get("atk_max_theo", [])
    atk_actual = stats.get("atk", {}).get("attaque_jour", [])
    est_min = stats.get("atk", {}).get("min_estim", [])
    est_max = stats.get("atk", {}).get("max_estim", [])
    deaths = stats.get("atk", {}).get("morts_reels", [])

    def _val(lst, idx):
        """Safe list access — returns None if out of bounds or None element."""
        if idx < len(lst) and lst[idx] is not None:
            return lst[idx]
        return None

    lines = [
        f"## Attack Forecast — {town_name} (Season {season}, Day {current_day})",
        "",
        f"Data source: Gest'Hordes  |  Map ID: {ville.get('map_id', '?')}  |  Max day: {max_day}",
        "",
    ]

    # --- Tonight and next few days ---
    lines.append("### Theoretical Attack Range (Gest'Hordes model)")
    lines.append("")
    lines.append(f"{'Day':<5} {'Min':>7} {'Max':>7}  {'Actual':>8}  {'GH Est Min':>10}  {'GH Est Max':>10}  Deaths")
    lines.append("-" * 62)

    # Show history + lookahead (up to day+5 or max_day)
    show_from = max(1, current_day - 3)
    show_to = min(max_day, current_day + 5)

    for d in range(show_from, show_to + 1):
        t_min = _val(atk_min, d)
        t_max = _val(atk_max, d)
        actual = _val(atk_actual, d)
        gh_min = _val(est_min, d)
        gh_max = _val(est_max, d)
        died = _val(deaths, d - 1)  # morts_reels is 0-based (day 1 at index 0)

        marker = " ◄ tonight" if d == current_day else ""

        lines.append(
            f"D{d:<4} "
            f"{_cell(t_min):>7} "
            f"{_cell(t_max):>7}  "
            f"{_cell(actual):>8}  "
            f"{_cell(gh_min):>10}  "
            f"{_cell(gh_max):>10}  "
            f"{_cell(died)}"
            f"{marker}"
        )

    lines.append("")

    # --- Tonight's key numbers highlighted ---
    t_min_now = _val(atk_min, current_day)
    t_max_now = _val(atk_max, current_day)
    gh_min_now = _val(est_min, current_day)
    gh_max_now = _val(est_max, current_day)

    lines.append("### Tonight's numbers")
    if t_min_now is not None and t_max_now is not None:
        lines.append(f"- Theoretical range: **{estimate(t_min_now, t_max_now)}**")
    else:
        lines.append("- Theoretical range: not available")

    if gh_min_now is not None and gh_max_now is not None:
        lines.append(f"- Gest'Hordes estimate: {estimate(gh_min_now, gh_max_now)}")
    else:
        lines.append("- Gest'Hordes estimate: not yet available (players haven't reported)")

    dist = tonight_distribution_line(data)
    if dist:
        lines.append(dist)
    lines.append("")

    lines.append("_Source: Gest'Hordes community stats. Theoretical ranges use the standard MyHordes attack formula. Actual counts are crowd-reported. Defense: get_town_overview with detail='defense' (Fata)._")
    if distribution:
        table = format_attack_distribution(data).split("\n")
        lines += ["", "### Attack distribution, other towns by day"] + table[1:]

    return "\n".join(lines)


def format_attack_distribution(data: dict) -> str:
    """Format per-day attack distribution statistics from historical town data.

    Uses atk.atk — a list-of-lists of real attack values sampled across all towns
    per day — to compute median, 25th/75th percentiles, min, max, and sample count.
    """
    if has_error(data):
        return f"Error: {data['error']}"

    stats, ville = _ville(data)

    current_day = stats.get("current_ville_jour", 0)
    town_name = ville.get("nom", "Unknown town")
    season = ville.get("saison", "?")

    atk_samples = stats.get("atk", {}).get("atk", [])
    atk_min_theo = stats.get("atk", {}).get("atk_min_theo", [])
    atk_max_theo = stats.get("atk", {}).get("atk_max_theo", [])

    lines = [
        f"## Attack Distribution — {town_name} (Season {season}, Day {current_day})",
        "",
        "Historical attack values sampled across all towns at each day level.",
        "Percentiles show where most towns actually land within the theoretical range.",
        "",
        f"{'Day':<5} {'n':>5}  {'Min':>6}  {'p25':>6}  {'Median':>7}  {'p75':>6}  {'Max':>6}  {'Theo Min':>9}  {'Theo Max':>9}",
        "-" * 72,
    ]

    # Show all days with data, up to current_day + 3 lookahead (theo only)
    max_day = max(len(atk_samples) - 1, len(atk_min_theo) - 1)
    show_to = min(max_day, current_day + 3)
    show_from = max(1, current_day - 5)

    for d in range(show_from, show_to + 1):
        t_min = atk_min_theo[d] if d < len(atk_min_theo) else None
        t_max = atk_max_theo[d] if d < len(atk_max_theo) else None

        samples = atk_samples[d] if d < len(atk_samples) else []
        samples = [v for v in samples if v is not None]

        if samples:
            s = sorted(samples)
            n = len(s)
            p25 = _percentile(s, 25)
            med = _percentile(s, 50)
            p75 = _percentile(s, 75)
            marker = " ◄" if d == current_day else ""
            lines.append(
                f"D{d:<4} {n:>5}  "
                f"{s[0]:>6}  {p25:>6}  {med:>7}  {p75:>6}  {s[-1]:>6}  "
                f"{_cell(t_min):>9}  "
                f"{_cell(t_max):>9}"
                f"{marker}"
            )
        elif t_min is not None:
            # Future days — theo range only, no samples yet
            lines.append(
                f"D{d:<4} {'—':>5}  {'—':>6}  {'—':>6}  {'—':>7}  {'—':>6}  {'—':>6}  "
                f"{t_min:>9}  {t_max:>9}"
            )

    lines += [
        "",
        "### How to read this",
        "- **n**: number of real-game attack values at this day level (larger = more reliable)",
        "- **p25/p75**: 25th and 75th percentile — the middle 50% of towns fall in this band",
        "- **Median**: half of all towns faced more than this, half faced less",
        "- **Theo Min/Max**: the game formula's theoretical floor and ceiling",
        "",
        "_Source: Gest'Hordes aggregated town data. Sample size grows as the season progresses._",
    ]

    return "\n".join(lines)
