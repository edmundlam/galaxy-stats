# Galaxy Stats

Meta analysis reports for "Once Upon a Galaxy" tournaments

**Live site:** https://www.galaxy-stats.com

## What is Galaxy Stats?

Galaxy Stats processes public tournament results from galaxy.fun into meta analysis reports for Once Upon a Galaxy (OUAG). It analyzes the winning decklists of gauntlet finishers to uncover:

- **Card popularity** across the meta
- **Curated card archetypes**, informed by clustering which cards appear together in winning decks and kept stable across events so monthly reports stay comparable
- **Captain synergies**: *lift* compares how often a card appears with a captain against how often it appears overall (2.0× means twice as often), revealing each captain's signature cards
- **Best 12 picks**: the 12 most common cards across a captain's winning decks

Names and decklists are shown exactly as galaxy.fun publishes them.

| Page | What it shows |
|---|---|
| **Monthly reports** (`/reports/<event-id>/`) | Top Cards, Card Archetypes, and per-captain Best 12, Decklists and Signature Cards views |
| **Captain pages** (`/captains/`) | A tier-list index, plus one page per captain with its best cards, Best 12 and decklists across all events, filterable by month |
| **Leaderboard** (`/leaderboard/`) | Player win totals, streaks and records across all events |
| **About** (`/about.html`) | The methodology above in more detail |

The site is static HTML served by GitHub Pages with no build step; a Python ETL pipeline generates the pages (see [Architecture](#architecture)).

## Quick Start

```bash
# Install Python dependencies
make install

# Download event HTML from galaxy.fun and save to etl/context/
# Then generate full report (all 6 steps: parse → analyze → finalize → render → copy → sitemap)
make report HTML_FILE=context/2026-03.html EVENT_ID=2026-03
```

## Architecture

Galaxy Stats generates static HTML reports through a **6-stage ETL pipeline**:

```mermaid
flowchart LR
    A[galaxy.fun Event HTML] --> B[Stage 1: Parse<br/>extract players, decks]
    B --> C[Stage 2: Analyze<br/>clustering, lift, best12]
    C --> D[Stage 3: Finalize<br/>apply archetype overrides]
    D --> E[Stage 4: Render<br/>generate HTML report]
    E --> F[Stage 5: Copy<br/>to docs/ folder]
    F --> G[Stage 6: Sitemap<br/>regenerate docs/sitemap.xml]
    G --> H[GitHub Pages]
```

### Directory Structure

```
galaxy-stats/
├── etl/                    # Python ETL pipeline
│   ├── scripts/
│   │   ├── parse_event.py        # Step 1: Parse HTML → JSON
│   │   ├── analyze_event.py      # Step 2: Analyze JSON (clustering, lift, best12)
│   │   ├── finalize_analysis.py  # Step 3: Apply archetype overrides
│   │   └── render_report.py      # Step 4: Render HTML from analysis
│   ├── config/                # Archetype overrides (archetypes.json)
│   ├── context/               # Source HTML files from galaxy.fun
│   └── dist/                  # Intermediate analysis + final report
├── docs/                   # Static site: reports, captain pages, leaderboard (served by GitHub Pages)
└── Makefile               # Build automation
```

## Workflow

### Full Workflow (All 6 Steps)

```bash
make report HTML_FILE=context/2026-03.html EVENT_ID=2026-03
```

This runs:
1. **Parse** → Extracts players, captains, decks from event HTML
2. **Analyze** → Calculates clusters, lift, and best12 per captain
3. **Finalize** → Applies archetype overrides from config (optional: use `make report-auto` to skip)
4. **Render** → Generates the HTML report (CSS/JS are linked from `docs/assets/`)
5. **Copy** → Moves report to `docs/reports/<event-id>/`
6. **Sitemap** → Regenerates `docs/sitemap.xml`

**Two workflow options:**
- `make report` — Uses archetype overrides (recommended for production)
- `make report-auto` — Skips overrides, uses auto-generated cluster labels

The landing page `docs/index.html` is maintained by hand: add a row for the new event and move its LATEST badge to it.

### Individual Steps (for debugging)

```bash
make etl-parse    HTML_FILE=context/2026-03.html EVENT_ID=2026-03
make etl-analyze  EVENT_ID=2026-03
make etl-finalize-with-overrides EVENT_ID=2026-03  # or: make etl-finalize (no overrides)
make etl-render   EVENT_ID=2026-03
make copy-report  EVENT_ID=2026-03
make generate-sitemap
```

## Development

### Python Tooling

```bash
make install     # Install Python dependencies (numpy, scipy, beautifulsoup4)
make lint        # Run linter and formatter
make format      # Format code
make clean       # Remove virtual environment
make help        # Show all available commands
```

### Adding Dependencies

```bash
# From the etl/ directory
uv add <package>           # Runtime dependency
uv add <package> --dev     # Development dependency
```

### Working Directly in etl/

```bash
cd etl
uv run scripts/parse_event.py context/2026-03.html 2026-03
uv run scripts/analyze_event.py 2026-03
uv run scripts/finalize_analysis.py 2026-03 --override-config etl/config/archetypes.json
uv run scripts/render_report.py 2026-03
```

## Report Structure

Each report is a **single HTML file** with no build step. Only the data and a short init script are inlined; styling and behavior are shared files:
- **Inlined JSON**: `DATA` (the analysis) plus `CARDS`/`CARD_CIDS` lookups for guide links and copy-decklist ids
- **Shared CSS**: `docs/assets/galaxy-report.css` (dark theme, Playfair Display and IBM Plex via Google Fonts)
- **Shared JS**: `docs/assets/galaxy-report.js` (tab navigation, animated charts, toggle views) and `copy-deck.js` (copy-decklist buttons)
- **Analytics**: third-party umami script

Report sections:
- **Top Cards**: Bar chart showing card popularity across all winning decks
- **Card Archetypes**: Clustered cards (Treasures, Candy, Mage, Pirates, Animals, Toys)
- **Captain Analysis**: Signature cards (lift) and best 12 picks per captain

## Analytics Events

Custom Umami events (self-hosted Umami records pageviews automatically). Naming convention: short, lowercase, kebab-case; never send usernames or search text. Smoke test: `node etl/tests/test_tracking_smoke.mjs`.

| Event | Where | Properties |
|---|---|---|
| `section-view` | report tabs | `report`, `section` |
| `captain-view` | report captain view toggle | `report`, `captain`, `view` |
| `decklist-open` | report decklist expand | `report`, `captain`, `archetype` |
| `captain-filter` | report archetype filter | `report`, `archetype` |
| `card-lookup` | report card link to guide.galaxy.fun | `report`, `card` |
| `month-filter` | captains index + captain page month chips | `captain` (page only), `months` |
| `best12-more` | captain page "show more" | `captain`, `shown` |
| `table-sort` | captain page table headers | `captain` (page only), `table`, `column`, `dir` |
| `deck-filter` | captain page deck search (once per load) | `captain` (page only) |
| `outbound-click` | GitHub link on landing/about pages | `destination` |

## Archetype Configuration

The `etl/config/archetypes.json` file defines **archetype overrides** that map card slugs to specific archetypes. This is useful when:

- Auto-generated cluster labels don't match domain knowledge
- Certain cards belong in specific archetypes regardless of clustering
- You want consistent archetype names across events

**Structure:**
```json
{
  "card_slug_here": {
    "archetype": "Treasures",
    "color": "#c8a96e"
  }
}
```

**How it works:**
1. During analysis, cards are auto-clustered into groups
2. During finalize, cards in `archetypes.json` are reassigned to specified archetypes
3. Reports show the overridden archetypes with player decklists

**When to edit:**
- Before running `make report` for a new event
- Review auto-generated clusters first (in `etl/dist/events/<event-id>/auto-analysis.json`)
- Add overrides for cards that should be in different archetypes

## Adding New Reports

1. **Download event HTML** from galaxy.fun → save to `etl/context/2026-04.html`
2. **Generate report**: `make report HTML_FILE=context/2026-04.html EVENT_ID=2026-04`
   - Uses archetype overrides from `etl/config/archetypes.json`
   - Or use `make report-auto` to skip overrides
3. **Verify locally**: Open `docs/reports/2026-04/index.html` in browser
4. **Review archetypes** (optional):
   - Check auto-generated clusters in `etl/dist/events/2026-04/auto-analysis.json`
   - Update `etl/config/archetypes.json` if needed
   - Re-run: `make etl-finalize-with-overrides EVENT_ID=2026-04` → `make etl-render` → `make copy-report`
5. **Commit and push**: GitHub Pages will auto-deploy

## Troubleshooting

**Wrong HTML path error**: Use `HTML_FILE=context/2026-03.html` (relative to etl/), NOT `etl/context/2026-03.html`

**Cluster names don't make sense**: Edit labels in `etl/dist/events/<event-id>/analysis.json` and re-run `make etl-render`

**Report renders with no CSS**: Reports link `../../assets/` relative to `docs/reports/<event-id>/`, so the copy at `etl/dist/events/<event-id>/report.html` has no styling. Open `docs/reports/<event-id>/index.html` instead.

**Wrong event data**: Delete `etl/dist/events/<event-id>/analysis.json` and re-run `make etl-analyze`
