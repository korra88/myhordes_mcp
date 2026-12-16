# Future Improvements

Ideas that aren't actionable yet but worth revisiting.

## Gest'Hordes historical snapshots via authenticated session cookie

**Problem:** Gest'Hordes has a `/rest/v2/snapshot/{mapId}/{jour}/{type}` API that serves past-day town data (citizen positions, bank, map zones). The `/carte/{mapId}` page uses it for its snapshot viewer. It requires a valid `gh_session_id` session cookie — the public `rest/v1/stats` endpoint we already use is the only unauthenticated one.

**Idea:** Add a `get_historical_snapshot(day, type)` MCP tool backed by this API. The cookie would live in `.env` as `GESTHORDES_SESSION`. When missing or expired, the tool returns a clear message explaining how to extract it from browser DevTools.

**Known snapshot types** (from JS bundle, unconfirmed): `citoyen`, `banque`, `carte`. Needs probing with a real session to verify the response shapes.

**Complication:** The `cf_clearance` Cloudflare token is IP-bound and short-lived (hours). The `gh_session_id` is longer-lived. Need to handle expiry gracefully — either prompt for refresh or detect the HTML-instead-of-JSON response and return a helpful error.

**Fallback:** Fata Morgana already serves historical days via `/towndata?town={id}&day={day}` (all existing tools accept a `day` param). GH snapshots are only needed for days Fata doesn't have cached, or for data Fata doesn't expose (e.g. exact bank state at EOD).

**Status:** Idea only. Blocked on confirming snapshot type names and response shapes with a real session.

## Defense gap → watchmen (build plan) + Grenade Launcher / Defensive Adjustment in the KB

**Problem:** the build tools say what to build with the day's AP, but not what to do when the AP
budget cannot reach the attack estimate. Players then write it by hand ("build X and Y, we are
200 defense short of the estimate, we need watchmen tonight"). Seen in town 8460 (day 14: 1971
defense at 01:30 against an estimate of 2169-2785; the night before, one watchman covered 15
zombies).

**Idea:**
1. In the build plan, after the queue that fits the AP budget: defense reached vs the attack
   estimate, and the gap left for the watch.
2. Later: how many watchmen and which items they should carry to cover the gap (watch defense
   per citizen and per item, Battlements cap 10 / 20 / 40, watch death chance 8% + fatigue; facts
   verified in the game source, parked in the 8460 case study).
3. KB (probable additions, user 2026-12-16):
   - **Grenade Launcher** votes: 40 / 70 / 115 / 190 / 280 / 380 defense at level 0-5; from level 1
     each night costs as many Exploding Grapefruits as the level (max 5), and with fewer in the bank
     the whole vote bonus is lost that night (`TownHandler.php:323-336`,
     `BuildingEffectListener.php:141-160`). Grapeboom 3-7 a day, 5-8 with the Fertilizer.
   - **Defensive Adjustment**: +10% built, 11 / 12 / 13% by vote, applied to the whole defense
     including the watch (`BuildingQueryListener.php:177-183`, `NightlyHandler.php:737-738`).

**Source:** case study `towns/s19-quivering-tundra/case-study-builds.md` findings 25-27 (private
towns repo).

**Status:** idea, awaiting the user's go. Keep the KB additions small (bot overload concern).
