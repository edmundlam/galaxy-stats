# Event report

A monthly report shows the event's headline numbers, then three tabs. Top Cards ranks cards by play rate, Card Archetypes shows the clustered archetypes, and Captains shows one card per captain with Best 12 / Decklists / Signature views.

## Sub-features

- `report-header` shows the player count, captains played, unique cards and the most-played card with its percentage.
- `report-tabs` switches between `Top Cards`, `Card Archetypes` and `Captains`.
- `report-captain-card` shows each captain's n (finishers) and Best 12 list, with Decklists and Signature toggles.
- `report-captain-filter` filters captain cards by archetype or by the `Captain name...` search.

## How to get to it (user POV)

- Open `/reports/<event-id>/`, e.g. `/reports/2026-12/`.
- Choose a row on the landing page.

## Driving it with Playwright MCP

Preconditions:

- The baseline preconditions hold, and `docs/reports/<event-id>/index.html` exists.

- **Header.** Navigate to `http://127.0.0.1:8765/reports/<event-id>/`. The heading reads `<Month Year> Gauntlet Report`, and the header numbers equal `total_players`, `len(captains)` and `top_cards[0]` from `analysis.json`.
- **Captains tab.** Click the button `Captains`. The snapshot shows `button "Captains" [active]`, and the first captain card is `top_captains[0]`, whose `n=` equals its finisher count.
- **Archetypes tab.** Click the button `Card Archetypes`. The button becomes `[active]` and the archetype names from `analysis.json` `clusters` appear.
- **Console.** `browser_console_messages` at level `error` returns 0.
- **Proof.** Save `report-<tab>.aria.yml` and `report-<tab>.png` for each tab you drove.

## Gotchas

- Bars animate in on tab switch. Snapshot after the click returns, not mid-animation, if you read bar widths.
- Reports render from the committed `analysis.json`. If the numbers disagree, re-run `make etl-render EVENT_ID=<id>` and `make copy-report EVENT_ID=<id>` before calling it a page bug.
