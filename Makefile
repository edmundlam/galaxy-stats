.PHONY: help install report report-auto parse-event analyze-event render-report copy-report generate-sitemap lint format clean etl-finalize etl-finalize-with-overrides captains etl-render-captains etl-render-leaderboard leaderboard etl-scrape-captain-rules etl-scrape-cards post-stats

# === Configuration ===
ETL_DIST = etl/dist/events
DOCS_DIR = docs

# === Help ===
help:		## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# === ETL Commands ===
etl-install:		## Install Python dependencies
	cd etl && uv sync

etl-add:		## Add Python package: make etl-add PKG=requests
	cd etl && uv add $(PKG)

etl-lint:		## Lint Python code
	cd etl && uv run ruff check .
	cd etl && uv run ruff format --check .

etl-format:		## Format Python code
	cd etl && uv run ruff format .

etl-clean:		## Remove Python venv and locks
	cd etl && rm -rf .venv uv.lock

etl-parse:		## Parse event: make etl-parse HTML_FILE=etl/context/2026-02.html EVENT_ID=2026-02
	cd etl && uv run scripts/parse_event.py $(HTML_FILE) $(EVENT_ID)

etl-analyze:		## Analyze event: make etl-analyze EVENT_ID=2026-02
	cd etl && uv run scripts/analyze_event.py $(EVENT_ID)

etl-render:		## Render report: make etl-render EVENT_ID=2026-02
	cd etl && uv run scripts/render_report.py $(EVENT_ID)

etl-finalize:		## Finalize analysis (auto → final, no overrides): make etl-finalize EVENT_ID=2026-02
	cd etl && uv run scripts/finalize_analysis.py $(EVENT_ID)

etl-finalize-with-overrides:		## Finalize with archetype overrides: make etl-finalize-with-overrides EVENT_ID=2026-02
	cd etl && uv run scripts/finalize_analysis.py $(EVENT_ID) --override-config etl/config/archetypes.json

# === Report Commands ===
copy-report:		## Copy generated report to docs: make copy-report EVENT_ID=2026-02
	@mkdir -p $(DOCS_DIR)/reports/$(EVENT_ID)
	@cp $(ETL_DIST)/$(EVENT_ID)/report.html $(DOCS_DIR)/reports/$(EVENT_ID)/index.html
	@echo "Report copied to $(DOCS_DIR)/reports/$(EVENT_ID)/index.html"

generate-sitemap:		## Generate sitemap.xml for SEO
	cd etl && uv run scripts/generate_sitemap.py

report: etl-parse etl-analyze etl-finalize-with-overrides etl-render copy-report generate-sitemap		## Full workflow with archetype overrides: parse → analyze → finalize → render → copy → sitemap (HTML_FILE and EVENT_ID required)

report-auto: etl-parse etl-analyze etl-finalize etl-render copy-report generate-sitemap		## Full workflow without overrides: parse → analyze → finalize → render → copy → sitemap (HTML_FILE and EVENT_ID required)

# === Captain Pages ===
etl-render-captains:		## Render captain pages from all events
	cd etl && uv run scripts/render_captains.py

captains: etl-scrape-cards etl-scrape-captain-rules etl-render-captains generate-sitemap		## Generate all captain pages + sitemap (scrapes card ids + captain rules first; not part of report)

etl-render-leaderboard:		## Render cross-event leaderboard page from all events
	cd etl && uv run scripts/render_leaderboard.py

leaderboard: etl-render-leaderboard generate-sitemap		## Generate leaderboard page + sitemap (standalone)

post-stats:		## Print the stats brief for a Reddit post (EVENT_ID=2026-12 PREV_ID=2026-11)
	cd etl && uv run scripts/post_stats.py $(EVENT_ID) $(if $(PREV_ID),--prev $(PREV_ID))

etl-scrape-captain-rules:		## Scrape captain rules text from guide.galaxy.fun into etl/dist/captain_rules.json (REFRESH=1 overwrites changed rules after a balance patch)
	cd etl && uv run scripts/scrape_captain_rules.py $(if $(REFRESH),--refresh)

etl-scrape-cards:		## Scrape card names + cids from guide.galaxy.fun into etl/dist/cards.json (runs as part of make captains)
	cd etl && uv run scripts/scrape_cards.py

# === Convenience Commands (aliases) ===
install: etl-install		## Install dependencies (alias)
parse-event: etl-parse		## Parse event (alias)
analyze-event: etl-analyze	## Analyze event (alias)
render-report: etl-render	## Render report (alias)
lint: etl-lint			## Lint code (alias)
format: etl-format		## Format code (alias)
clean: etl-clean		## Clean artifacts (alias)

# === Default target ===
.DEFAULT_GOAL := help
