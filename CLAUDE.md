# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Galaxy Stats generates static HTML reports for "Once Upon a Galaxy" tournament statistics. The project consists of:
- **Python ETL**: Parses event HTML from galaxy.fun into interactive HTML reports
- **Static HTML**: No build step; reports link shared CSS/JS from `docs/assets/` (see Report Structure)
- **GitHub Pages**: Serves the `staging` branch's `docs/` folder. Pushing to master alone doesn't deploy. Publish with `/publish-it`, which fast-forwards staging

**Deployed site:** https://www.galaxy-stats.com

## Development Commands

**⚠️ CRITICAL:** Always run Makefile commands from the **repository root**, never from the `etl/` directory. The `etl/` folder has its own Makefile that will redirect you if you forget.

### Report Generation (via Makefile)

```bash
# Full workflow with archetype overrides: parse → analyze → finalize → render → copy → sitemap (6 steps)
make report HTML_FILE=context/2026-03.html EVENT_ID=2026-03

# Full workflow without overrides (auto-generated clusters)
make report-auto HTML_FILE=context/2026-03.html EVENT_ID=2026-03

# Individual steps (run these if debugging)
make etl-parse HTML_FILE=context/2026-03.html EVENT_ID=2026-03
make etl-analyze EVENT_ID=2026-03
make etl-finalize-with-overrides EVENT_ID=2026-03  # or: make etl-finalize (no overrides)
make etl-render EVENT_ID=2026-03
make copy-report EVENT_ID=2026-03
make generate-sitemap
```

**Important:** Use `HTML_FILE=context/2026-03.html` (relative to etl/ directory), NOT `etl/context/2026-03.html`

### Captain Pages (via Makefile)

```bash
# Regenerate all captain pages + sitemap (standalone; not part of make report; scrapes card ids + captain rules from guide.galaxy.fun first)
make captains

# Render captain pages only (no sitemap)
make etl-render-captains
```

Captain pages aggregate winning decks across **all** events from `etl/dist/events/*/analysis.json` into `docs/captains/index.html` plus one `docs/captains/<slug>/index.html` per captain. Run `make captains` after any report change so the new month appears.

### Python Tooling (via Makefile)

```bash
# Install Python dependencies (includes numpy, scipy for analysis)
make install

# Run linter and formatter
make lint

# Format code
make format

# Remove virtual environment
make clean

# Show all available commands
make help
```

**Dependencies:** The pipeline uses:
- `beautifulsoup4` - HTML parsing (Stage 1)
- `numpy` - Matrix operations (Stage 2)
- `scipy` - Hierarchical clustering (Stage 2)

### Adding Python Dependencies

```bash
# From the etl/ directory
uv add <package>           # Runtime dependency
uv add <package> --dev     # Development dependency
```

## SEO

Reports include automated SEO features:
- **`robots.txt`**: Allows all crawlers + references sitemap
- **`sitemap.xml`**: Auto-generated via `make generate-sitemap`
- **Meta tags**: Unique titles, descriptions, canonical links in each report

The sitemap is automatically updated during `make report` and `make report-auto`.

## Analytics

Umami tracks the site (website ID `9d92bc0f-3019-480b-b295-2e79921d2792`, shown as "Galaxy Stats" in the Umami MCP tools). The tracking script only records visits on www.galaxy-stats.com, so local and curl checks don't add to the numbers. Each `etl/scripts/render_*.py` template embeds the ID in its Umami script tag.

## Architecture

### Directory Structure

```
galaxy-stats/
├── etl/                    # Python ETL pipeline
│   ├── scripts/
│   │   ├── parse_event.py         # Step 1: Parse HTML → JSON (players, decks)
│   │   ├── analyze_event.py       # Step 2: Analyze JSON (clustering, lift, best12)
│   │   ├── finalize_analysis.py   # Step 3: Apply archetype overrides
│   │   └── render_report.py       # Step 4: Render HTML from analysis
│   ├── config/
│   │   └── archetypes.json        # Archetype override mappings
│   ├── context/                   # Source HTML files from galaxy.fun
│   └── dist/                      # Intermediate analysis + final report
│       └── events/
│           └── 2026-03/                   # Event-specific subdirectory
│               ├── event.json             # Parsed event data
│               ├── auto-analysis.json     # Auto-generated analysis
│               ├── analysis.json          # Final analysis (with overrides)
│               └── report.html            # Final HTML report
├── docs/                   # Static HTML reports (served by GitHub Pages)
│   ├── index.html         # Landing page: reports table + quick links
│   ├── about.html         # Methodology/technical details
│   ├── assets/            # Shared CSS/JS for reports + captain pages
│   ├── captains/          # Per-captain stats across all events
│   │   ├── index.html     # All-captains index with month filter
│   │   └── <slug>/index.html
│   └── reports/
│       └── 2026-03/
│           └── index.html
└── Makefile               # Build automation
```

### Data Pipeline

Event HTML files are processed through a **6-stage ETL pipeline**:

**Stage 1: Parse** (`parse_event.py`)
- **Input:** Event HTML from galaxy.fun (stored in `etl/context/`)
- **Output:** `etl/dist/events/<event-id>/event.json` (raw event data)
- **What it does:** Extracts players, captains, decks, and card references

**Stage 2: Analyze** (`analyze_event.py`)
- **Input:** `etl/dist/events/<event-id>/event.json`
- **Output:** `etl/dist/events/<event-id>/auto-analysis.json` (with clusters, lift, best12)
- **What it does:**
  - Hierarchical clustering (scipy) to group cards by co-occurrence
  - Lift calculations for captain-card associations
  - Best 12 analysis per captain
  - Auto-generates cluster labels from most frequent card

**Stage 3: Finalize** (`finalize_analysis.py`)
- **Input:** `etl/dist/events/<event-id>/auto-analysis.json`
- **Output:** `etl/dist/events/<event-id>/analysis.json` (with archetype overrides applied)
- **What it does:** Reassigns player archetypes based on `etl/config/archetypes.json` overrides
- **Two modes:** `etl-finalize` (no overrides) or `etl-finalize-with-overrides` (uses config)

**Stage 4: Render** (`render_report.py`)
- **Input:** `etl/dist/events/<event-id>/analysis.json`
- **Output:** `etl/dist/events/<event-id>/report.html`
- **What it does:** Generates the HTML with the analysis inlined as JSON; CSS/JS are linked from `docs/assets/` (see Report Structure)

**Stages 5-6: Deploy**
- **Copy:** Moves report to `docs/reports/<event-id>/index.html`
- **Sitemap:** Regenerates `docs/sitemap.xml`

### Report Structure

Each report is a single HTML file with no build step. Only the data and a short init script are inlined; styling and behavior are shared files:
- **Inlined JSON**: `DATA` (the analysis) plus `CARDS`/`CARD_CIDS` lookups for guide links and copy-decklist ids
- **Shared CSS**: `docs/assets/galaxy-report.css` (see Styling and Design)
- **Shared JS**: `docs/assets/galaxy-report.js` (tab navigation, animated charts, toggle views) and `copy-deck.js` (copy-decklist buttons)
- **Analytics**: third-party umami script

**Report Sections:**
- **Top Cards**: Bar chart showing card popularity across all winning decks
- **Card Archetypes**: Cards grouped by archetype (see `etl/config/archetypes.json`)
- **Captain Analysis**: Signature cards (lift) and best 12 picks per captain

### ETL Scripts Details

See `.claude/reference/etl-scripts.md` for detailed script usage, flags, and adjusting archetype assignments.

## Adding New Reports

1. **Download event HTML** from galaxy.fun → save to `etl/context/2026-04.html`
2. **Generate report** (runs all 6 steps):
   - With archetype overrides: `make report HTML_FILE=context/2026-04.html EVENT_ID=2026-04`
   - Without overrides (auto-generated): `make report-auto HTML_FILE=context/2026-04.html EVENT_ID=2026-04`
3. **Verify locally**: Open `docs/reports/2026-04/index.html` in browser
4. **Review archetype assignments** (optional):
   - Check auto-generated clusters in `etl/dist/events/2026-04/auto-analysis.json`
   - Update `etl/config/archetypes.json` to add overrides
   - Re-run: `make etl-finalize-with-overrides EVENT_ID=2026-04` → `make etl-render EVENT_ID=2026-04` → `make copy-report EVENT_ID=2026-04`
5. **Regenerate captain pages and the leaderboard**: `make captains` then `make leaderboard`. `make report` refreshes neither, so the new month won't appear there without this. Month rows on captain pages link to the new report only once it's published in `docs/reports/`. If `make captains` warns that captains' rules changed after a balance patch, run `make etl-scrape-captain-rules REFRESH=1` and `make etl-render-captains`.
6. **Commit and publish**: commit on master, then run `/publish-it` to push master and fast-forward `staging`. GitHub Pages deploys staging in about a minute. Confirm with the `verify` skill (`verify.sh doctor live` and `verify.sh check live`).

The landing page `docs/index.html` is maintained by hand: add a row for the new event and move its LATEST badge to it (step 6 of the `process-month` skill).

## Styling and Design

Reports use a consistent dark theme:
- **Background**: `#0d0f14` (deep blue-black)
- **Accent**: `#c8a96e` (gold for treasures/highlights)
- **Typography**: Playfair Display (headers), IBM Plex Mono (data), IBM Plex Sans (body)
- **Color coding**: Each archetype has its own color (`color` on each cluster in `analysis.json`)

Report styling lives in `docs/assets/`, not in `render_report.py`'s HTML template: `galaxy-report.css` is shared by reports, the leaderboard and captain pages, and `captains.css` is layered on for captain pages. A change there affects every published page at once.

Pages link these files as `?v=<ASSET_VERSION>`, which is baked in at render time. After changing a shared CSS/JS file, bump `ASSET_VERSION` in the `etl/scripts/render_*.py` files that define it, then re-render the pages that should pick up the change.

## Skills

Project-specific skills are in `.claude/skills/`:
- `process-month` runs the monthly workflow. It fetches the event page, builds the report, lists new uncategorized cards, fetches captain art, refreshes the captain pages and leaderboard, makes the preview image and adds the `docs/index.html` row.
- `reddit-post` drafts the monthly Reddit post from `make post-stats` and appends it to `context/reddit.md`.
- `verify` serves `docs/` locally and drives pages in a browser, or proves a staging push is live.

## Troubleshooting

See `.claude/reference/troubleshooting.md` for common issues and fixes.

## Agent skills

### Issue tracker

Issues and specs live as GitHub issues (using `gh` CLI). See `.claude/reference/issue-tracker.md`.

### Triage labels

Uses the five canonical triage roles: needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix. See `.claude/reference/triage-labels.md`.

### Domain docs

See `.claude/reference/domain.md`.


## Important Reminders:

- When running Makefile commands, ensure you are in the root directory of the repository (not inside `etl/`) to avoid path issues.
- When updating python files, remember to run `make lint` and `make format` to maintain code quality and consistency.
- ALWAYS use the `AskUserQuestion` tool when asking questions to the user.
- Do not commit unless asked to by the user.