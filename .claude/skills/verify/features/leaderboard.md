# Leaderboard

The leaderboard ranks players across all events, with four sections: `Most wins`, `Longest streaks`, `Active streaks` and `Records`.

## Sub-features

- `leaderboard-sections` renders all four section headings with populated tables.
- `leaderboard-latest` includes results from the newest event.

## How to get to it (user POV)

- Choose `Leaderboard` in the site nav, or the Leaderboard quick link on the landing page.

## Driving it with Playwright MCP

Preconditions:

- The baseline preconditions hold, and `make leaderboard` ran after the latest report.

- **Sections.** Navigate to `http://127.0.0.1:8765/leaderboard/`. The snapshot has the headings `Most wins`, `Longest streaks`, `Active streaks` and `Records`, each followed by rows.
- **Latest event.** `grep -c <event-id> docs/leaderboard/index.html` is at least 1. A player who won the newest event shows a count matching `etl/dist/leaderboard.json`.
- **Proof.** Save `leaderboard.aria.yml` / `.png`.

## Gotchas

- The table data is inlined as `#leaderboard-data` JSON and rendered by JS, so check the snapshot rather than the raw HTML.
