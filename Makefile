# Makefile — MyHordes MCP
#
# Usage:
#   make advisor      Start Claude Code as the town advisor (needs persona.md)
#   make kb           Build the knowledge base (fetch → process)
#   make fetch        Fetch the wiki (requires browser cookies in .env)
#   make process      Process raw wiki into structured data
#   make clean-kb     Remove processed output (keeps raw wiki)
#   make clean-all    Remove everything (raw wiki + processed)
#   make discord-listen  Answer Discord mentions (../discord_mcp listener)
#   make bot-eval-freeze  Freeze one bot-eval fixture: ID=7365-d22 ARGS="--town 7365 --day 22" (tests/bot_eval/freeze.py)
#   make bot-eval-expect[-check]  Materialise / check the scenarios' expected facts (tests/bot_eval/freeze.py --expect)
#   make bot-eval-server ID=7365-d22  Offline MCP server on a fixture, by hand (tests/bot_eval/server.py)
#   make bot-eval-mcp-config ID=7365-d22 [ARGS="--clock 14:30"]  Print the --mcp-config JSON for claude -p
#   make bot-eval [SUITE=core] [ONLY=I1,C4] [MODEL=claude-haiku-5-5] [TIER=public|trusted] [LABEL=x] [REPEAT=n] [BACKEND=agy]  Run scenarios through the listener's code (calls claude, or agy with BACKEND=agy MODEL=gemini-...: costs/quota; a person runs it)
#   make bot-eval-grade RUN=towns/_eval/runs/<run>.json  Deterministic grader D1-D13 on a run file (no model call; tests/bot_eval/grade.py)
#   make bot-eval-judge RUN=towns/_eval/runs/<run>.json [ONLY=I1,C4] [FORCE=1] [DRY=1]  LLM judge J1-J6 + score into <run>.graded.json (calls claude-opus-5-5: costs; a person runs it)
#   make bot-eval-calibrate [ARGS="--sheet FILE"]  Compare the maintainer's hand-graded sheet with the judge (towns/_eval/calibration/; no model call)
#   make bot-eval-compare A=<run|graded> B=<run|graded> [ONLY=E1,K1] [TARGET=E1,E2]  Per-scenario old -> new + the 6.3 acceptance verdict (no model call; tests/bot_eval/compare.py)
#   make bot-eval-compare-checks  Unit tests of the compare script (tests/bot_eval/compare_checks.py)
#   make bot-eval-agy-checks  Unit tests of the agy (Antigravity CLI) stream adapter (tests/bot_eval/agy_checks.py)
#   make profile-checks  Checks of scripts/profile.py (player profiles) and scripts/night.py on a frozen fixture (tests/profile_checks.py)
#   make golden       Check every tool's output against the recorded goldens (tests/golden.py)

-include .env
export

PYTHON ?= python3
comma := ,

WIKI_DIR      := wiki/wiki
PROC_DIR      := wiki/processed
ENTITIES_JSON := $(PROC_DIR)/entities.json
INDEX_JSON    := $(PROC_DIR)/index.json

# Knowledge files appended to the advisor's system prompt.
KNOWLEDGE_FILES := $(wildcard ./knowledge/tactics/*.md)
PERSONAL_FILES  := $(wildcard ./personal/*.md)

# Sentinel: any Data_ file means the wiki has been fetched
WIKI_SENTINEL := $(WIKI_DIR)/Data_Apple.txt

# ─── Main targets ─────────────────────────────────────────────

.PHONY: kb fetch process clean-kb clean-all help advisor persona town discord-listen discord-listen-once \
	discord-service-install discord-service-disable discord-service-uninstall \
	towns-commit towns-commit-install towns-commit-disable towns-commit-uninstall \
	golden golden-update golden-freeze golden-anyseed bot-memory-migrate bot-eval-freeze \
	bot-eval-expect bot-eval-expect-check bot-eval-server bot-eval-mcp-config bot-eval bot-eval-grade bot-eval-grade-checks bot-eval-judge bot-eval-calibrate bot-eval-compare bot-eval-compare-checks bot-eval-agy-checks profile-checks \
	checks camping-checks usage-stats-checks bot-tools-checks refresh-checks workshop-checks cp-checks

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-26s\033[0m %s\n", $$1, $$2}'

persona.md:
	@echo "ERROR: persona.md not found. Create it from the example:"
	@echo "  cp persona.example.md persona.md"
	@exit 1

persona: persona.md ## Check that persona.md exists

advisor: persona.md ## Start Claude Code as the town advisor (persona + tactics + personal notes)
	claude \
		$(foreach f,$(KNOWLEDGE_FILES),--append-system-prompt-file $(f)) \
		$(foreach f,$(PERSONAL_FILES),--append-system-prompt-file $(f)) \
		--append-system-prompt-file persona.md \
		"Persona and knowledge loaded. Introduce yourself briefly and await orders."

town: ## Show or set the default town: make town TOWN=<Fata town ID>; FOR=<discord id> for one user's own (no restart needed)
	@$(PYTHON) scripts/set_town.py $(if $(FOR),--user $(FOR)) $(TOWN)

kb: process ## Build the full knowledge base (fetch if needed, then process)

# ─── Fetch ────────────────────────────────────────────────────

fetch: $(WIKI_SENTINEL) ## Fetch the wiki from en.mhwiki.org

$(WIKI_SENTINEL):
	$(PYTHON) kb_build/fetch_wiki.py

# ─── Process ──────────────────────────────────────────────────

process: $(INDEX_JSON) ## Process raw wiki into structured data + cleaned pages

$(INDEX_JSON): $(WIKI_SENTINEL) kb_build/process_wiki.py
	$(PYTHON) kb_build/process_wiki.py

# ─── Clean ────────────────────────────────────────────────────

clean-kb: ## Remove processed output (keeps raw wiki)
	rm -rf $(PROC_DIR)

clean-all: clean-kb ## Remove everything (raw wiki + processed)
	rm -rf $(WIKI_DIR)


# ─── Discord ──────────────────────────────────────────────────

DISCORD_MCP ?= ../discord_mcp

discord-listener.toml discord-listener.mcp.json:
	@echo "ERROR: $@ not found. Create it from the example and fill it in:"
	@echo "  cp $(subst .toml,.example.toml,$(subst .mcp.json,.mcp.example.json,$@)) $@"
	@exit 1

discord-listen: persona.md discord-listener.toml discord-listener.mcp.json ## Answer Discord mentions with Claude Code (../discord_mcp listener, discord-listener.toml). Ctrl-C to stop
	$(DISCORD_MCP)/.venv/bin/python $(DISCORD_MCP)/listen.py --config discord-listener.toml

discord-listen-once: persona.md discord-listener.toml discord-listener.mcp.json ## One poll cycle of the Discord listener, then exit
	$(DISCORD_MCP)/.venv/bin/python $(DISCORD_MCP)/listen.py --config discord-listener.toml --once

# ─── Discord listener as a systemd user service ───────────────

SERVICE  := discord-listener
UNIT_DIR := $(HOME)/.config/systemd/user

# Render templates/systemd/$(1) with this checkout's paths into the user unit dir.
define render-unit
	@mkdir -p $(UNIT_DIR)
	sed -e 's|@MCP_DIR@|$(CURDIR)|g' -e 's|@DISCORD_MCP@|$(abspath $(DISCORD_MCP))|g' \
		templates/systemd/$(1) > $(UNIT_DIR)/$(1)
endef

define check-linger
	@loginctl show-user $(USER) -p Linger 2>/dev/null | grep -q yes || \
		echo "NOTE: linger is off, so user units stop at logout and do not start at boot. Fix: sudo loginctl enable-linger $(USER)"
endef

discord-service-install: persona.md discord-listener.toml discord-listener.mcp.json ## Install and start the listener as a systemd user service (restarts on failure)
	$(call render-unit,$(SERVICE).service)
	systemctl --user daemon-reload
	systemctl --user enable --now $(SERVICE)
	$(check-linger)

discord-service-disable: ## Stop the listener service and keep it from starting at boot (unit file kept)
	systemctl --user disable --now $(SERVICE)

discord-service-uninstall: ## Stop the listener service and remove its unit file
	-systemctl --user disable --now $(SERVICE)
	rm -f $(UNIT_DIR)/$(SERVICE).service
	systemctl --user daemon-reload

# ─── Listener's Claude login: daily check, DM to [dm].maintainer if gone ──

.PHONY: auth-check auth-check-install auth-check-disable auth-check-uninstall
auth-check: discord-listener.toml ## DM the maintainer if the listener's Claude login is gone (claude auth status + last turn); run by the timer
	$(DISCORD_MCP)/.venv/bin/python $(DISCORD_MCP)/auth_check.py --config discord-listener.toml

auth-check-install: discord-listener.toml ## Install the systemd user timer that runs auth-check every day at 08:00
	$(call render-unit,auth-check.service)
	$(call render-unit,auth-check.timer)
	systemctl --user daemon-reload
	systemctl --user enable --now auth-check.timer
	$(check-linger)

auth-check-disable: ## Stop the auth-check timer (unit files kept)
	systemctl --user disable --now auth-check.timer

auth-check-uninstall: ## Stop the auth-check timer and remove its unit files
	-systemctl --user disable --now auth-check.timer
	rm -f $(UNIT_DIR)/auth-check.service $(UNIT_DIR)/auth-check.timer
	systemctl --user daemon-reload

# ─── Town logs: nightly commit of towns/ (separate git repo) ──

towns-commit: ## Commit and push towns/ (pull --rebase first: other machines push too)
	@cd towns && git add -A && \
	if git diff --cached --quiet; then echo "towns: nothing to commit"; \
	else git commit -q -m "logs: snapshot $$(date '+%F %H:%M')" && echo "towns: committed $$(git log -1 --format='%h %s')"; fi && \
	{ git pull --rebase -q || { git rebase --abort; echo "towns: rebase conflict, resolve by hand"; exit 1; }; } && \
	git push -q && echo "towns: pushed, HEAD $$(git log -1 --format=%h)"

towns-commit-install: ## Install the systemd user timer that runs towns-commit every night at 04:00
	$(call render-unit,towns-commit.service)
	$(call render-unit,towns-commit.timer)
	systemctl --user daemon-reload
	systemctl --user enable --now towns-commit.timer
	$(check-linger)

towns-commit-disable: ## Stop the nightly towns-commit timer (unit files kept)
	systemctl --user disable --now towns-commit.timer

towns-commit-uninstall: ## Stop the nightly towns-commit timer and remove its unit files
	-systemctl --user disable --now towns-commit.timer
	rm -f $(UNIT_DIR)/towns-commit.service $(UNIT_DIR)/towns-commit.timer
	systemctl --user daemon-reload

# ─── Version and listener config ───

version: ## Print this checkout's version (git tag, commits since, hash; CHANGELOG.md)
	@$(PYTHON) -c "import sys; sys.path.insert(0, 'src'); from myhordes_mcp.version import version_line; print(version_line())"

check-toml: ## Compare discord-listener.toml allowed_tools with the server's tools, both tiers (TOML=<file>)
	@.venv/bin/python -W ignore scripts/check_toml.py $(or $(TOML),discord-listener.toml)

# ─── Golden-output tests (offline; fixtures and outputs stay local in tests/golden/) ───

golden: ## Check every tool's output against the recorded goldens (exit 1 on a difference)
	@.venv/bin/python tests/golden.py

checks: golden workshop-checks cp-checks bot-tools-checks camping-checks usage-stats-checks refresh-checks profile-checks bot-eval-grade-checks bot-eval-compare-checks ## Every offline check (no request, no model call): run before a commit

workshop-checks: ## Checks of the workshop conversions behind 'ready with workshop' (get_build_options), offline
	@.venv/bin/python tests/workshop_checks.py

cp-checks: ## Checks of the control point readings (get_citizen_cp, party=, trapped warnings), offline
	@.venv/bin/python tests/cp_checks.py

camping-checks: ## Checks of the camping odds and plans (plan_camping) on fixtures, offline
	@.venv/bin/python tests/camping_checks.py

usage-stats-checks: ## Checks of the usage stats writer and /stats report on a temp db, offline
	@.venv/bin/python tests/usage_stats_checks.py

bot-tools-checks: ## Checks of log_feedback / remember / forget and the memory migration, temp dirs only
	@.venv/bin/python tests/bot_tools.py

refresh-checks: ## Checks of the town-refresh skip rule (ended or stale town: no request), offline
	@.venv/bin/python tests/refresh_checks.py

profile-checks: ## Checks of scripts/profile.py (player profiles) and scripts/night.py on a frozen fixture, offline
	@.venv/bin/python tests/profile_checks.py

golden-update: ## Record the current tool outputs as the goldens (review the change first)
	@.venv/bin/python tests/golden.py --update

golden-freeze: ## Copy the fixture towns from towns/ and fetch the Gest'Hordes stats once
	@.venv/bin/python tests/golden.py --freeze

bot-eval-freeze: ## Freeze a bot-eval fixture into towns/_eval/ (ID=<fixture-id> ARGS="--town T --day N [--with-day M] [--source DIR]")
	@.venv/bin/python tests/bot_eval/freeze.py $(ID) $(ARGS)

bot-eval-expect: ## Run the scenarios' facts_from offline and write towns/_eval/fixtures/<id>/expected.json (review the diff)
	@.venv/bin/python tests/bot_eval/freeze.py --expect

bot-eval-expect-check: ## Diff the scenarios' expected facts against the stored ones (exit 1 on a difference)
	@.venv/bin/python tests/bot_eval/freeze.py --expect --check

bot-eval-server: ## Offline MCP server over stdio on a fixture (ID=<fixture-id>; env BOT_EVAL_CLOCK, LISTENER_USER_ID, ...)
	@BOT_EVAL_FIXTURE=$(ID) .venv/bin/python tests/bot_eval/server.py

bot-eval-mcp-config: ## Print the --mcp-config JSON for claude -p (ID=<fixture-id> ARGS="--clock HH:MM --user ID --context dm")
	@.venv/bin/python tests/bot_eval/mcp_config.py $(ID) $(ARGS)

# Runs with the listener's interpreter (needs the mcp package); never from cron or CI.
DISCORD_PYTHON ?= ../discord_mcp/.venv/bin/python
bot-eval: ## Run bot-eval scenarios with claude -p (SUITE=core|extended|all ONLY=I1,C4 MODEL=<full id> TIER=public|trusted LABEL=x REPEAT=n EXTRA_TOOLS=a,b DRY=1 BACKEND=agy)
	@$(DISCORD_PYTHON) tests/bot_eval/run.py --suite "$(or $(SUITE),core)" --label "$(or $(LABEL),run)" \
		$(if $(ONLY),--only $(ONLY)) $(if $(MODEL),--model $(MODEL)) $(if $(TIER),--tier $(TIER)) \
		$(if $(REPEAT),--repeat $(REPEAT)) $(foreach t,$(subst $(comma), ,$(EXTRA_TOOLS)),--allow-extra $(t)) $(if $(DRY),--dry-run) \
		$(if $(BACKEND),--backend $(BACKEND))

bot-eval-grade: ## Grade a run file with the deterministic checks D1-D13, no model call (RUN=towns/_eval/runs/<run>.json) -> <run>.graded.json
	@test -n "$(RUN)" || { echo "usage: make bot-eval-grade RUN=towns/_eval/runs/<run>.json"; exit 2; }
	@.venv/bin/python tests/bot_eval/grade.py "$(RUN)" $(if $(OUT),--out $(OUT))

bot-eval-grade-checks: ## Unit tests of the grader + the old bench runs through it (tests/bot_eval/grade_checks.py)
	@.venv/bin/python tests/bot_eval/grade_checks.py

bot-eval-judge: ## LLM judge on a run file: J1-J6 + 4.3 score merged into <run>.graded.json (RUN=towns/_eval/runs/<run>.json ONLY=I1,C4 FORCE=1 DRY=1); calls opus, never scheduled
	@test -n "$(RUN)" || { echo "usage: make bot-eval-judge RUN=towns/_eval/runs/<run>.json"; exit 2; }
	@.venv/bin/python tests/bot_eval/judge.py "$(RUN)" $(if $(ONLY),--only $(ONLY)) $(if $(FORCE),--force) $(if $(DRY),--dry-run)

bot-eval-calibrate: ## Compare the hand-graded towns/_eval/calibration/sheet.md with the stored judge verdicts (no model call; ARGS="--sheet FILE")
	@.venv/bin/python tests/bot_eval/calibrate.py $(ARGS)

bot-eval-compare: ## Compare two graded runs per scenario, regressions first, with the 6.3 acceptance verdict (A=<run|graded> B=<run|graded> ONLY=E1,K1 TARGET=E1,E2); no model call
	@test -n "$(A)" -a -n "$(B)" || { echo "usage: make bot-eval-compare A=towns/_eval/runs/<a>.json B=towns/_eval/runs/<b>.json [ONLY=E1,K1] [TARGET=E1,E2]"; exit 2; }
	@.venv/bin/python tests/bot_eval/compare.py "$(A)" "$(B)" $(if $(ONLY),--only $(ONLY)) $(if $(TARGET),--target $(TARGET))

bot-eval-compare-checks: ## Unit tests of the compare script on synthetic graded runs (tests/bot_eval/compare_checks.py)
	@.venv/bin/python tests/bot_eval/compare_checks.py

bot-eval-agy-checks: ## Unit tests of the agy (Antigravity CLI) stream adapter on synthetic events (tests/bot_eval/agy_checks.py)
	@.venv/bin/python tests/bot_eval/agy_checks.py

golden-anyseed: ## Golden check with a random string-hash seed (finds set order leaking into outputs)
	@.venv/bin/python tests/golden.py --any-seed

bot-memory-migrate: ## One-off: move towns/_bot/memory.md to per-user towns/_bot/memory/<id>.md (idempotent; run on the Pi)
	@PYTHONPATH=src .venv/bin/python -m myhordes_mcp.bot.migrate $(BOT_DIR)

# ─── Town refresh: the active town's files at 00:25 and 01:30 (docs/camping-plan.md, F) ──

.PHONY: town-refresh town-refresh-install town-refresh-disable town-refresh-uninstall
town-refresh: ## One live Fata fetch of the active town (town log, camping log); run by the timer
	@PYTHONPATH=src .venv/bin/python -m myhordes_mcp.fata.refresh

town-refresh-install: ## Install the systemd user timer that runs town-refresh at 00:25 and 01:30 Paris time
	$(call render-unit,town-refresh.service)
	$(call render-unit,town-refresh.timer)
	systemctl --user daemon-reload
	systemctl --user enable --now town-refresh.timer
	$(check-linger)

town-refresh-disable: ## Stop the town-refresh timer (unit files kept)
	systemctl --user disable --now town-refresh.timer

town-refresh-uninstall: ## Stop the town-refresh timer and remove its unit files
	-systemctl --user disable --now town-refresh.timer
	rm -f $(UNIT_DIR)/town-refresh.service $(UNIT_DIR)/town-refresh.timer
	systemctl --user daemon-reload

.PHONY: camp-log-backfill
camp-log-backfill: ## Fetch missing past-day archives (one request each) and rebuild the camping log: TOWN=<id> [FROM=<day>]
	@PYTHONPATH=src .venv/bin/python -m myhordes_mcp.fata.camplog backfill --town $(TOWN) $(if $(FROM),--from $(FROM))
