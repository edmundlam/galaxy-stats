# Captain pages

The captains index is a tier list of every captain, filtered by month. Each captain's page shows its rules text, its best cards for the selected months, a top-12 deck builder, and all winning decklists with copy-decklist buttons.

## Sub-features

- `captains-index` lists captains in a sortable table (`Captain`, `Months`, `Winning decks`) with a month filter. The latest months are checked by default.
- `captain-rules` shows the captain's current rules text in quotes.
- `captain-best-cards` lists the best cards for the checked months, with `Copy top 12`, `Customize` and `Show 12 more`.
- `captain-decklists` filters decks by archetype buttons (`All <n>`, `<Archetype> <n>`) or the textbox `Filter decks by archetype, month, or card`, and each deck has `Copy decklist`.

## How to get to it (user POV)

- Open `/captains/` or choose `Captains` in the site nav.
- Click a captain name in the index, or in a report's Captains tab.

## Driving it with Playwright MCP

Preconditions:

- The baseline preconditions hold, and `make captains` ran after the latest report.

- **Index months.** Navigate to `http://127.0.0.1:8765/captains/`. The checkbox for the newest event id exists and is `[checked]`.
- **Rules text.** Navigate to `/captains/<slug>/`, e.g. `/captains/bing-wu/`. The quoted rules text equals `etl/dist/captain_rules.json[<snake_key>]`, e.g. `After you cast your third spell in a turn, ...`.
- **Decklist filter.** Click an archetype button such as `Paint 273`. It becomes `[pressed]`, and the visible deck count matches its number.
- **Copy decklist.** Click a `Copy decklist` button, then take a snapshot right away. For 1.5 s the button's icon becomes a check mark, and its title is `Copied (no IDs)` if a card lacks an id. A title of `Copy failed` with a cross icon means the clipboard write failed.
- **Proof.** Save `captain-<slug>.aria.yml` / `.png`.

## Gotchas

- `make captains` scrapes a captain's rules text once and keeps it after that. After a balance patch, run `make etl-scrape-captain-rules REFRESH=1`, then `make etl-render-captains`. A plain run only warns with `⚠ Kept stored text for N changed captain(s)`.
- A captain's portrait shows only if `docs/assets/captains-img/<snake_key>__300.webp` exists. A missing file means no image, with no error.
- The clipboard may be blocked in headless runs, which shows `Copy failed`. Report that as an environment skip, not a page bug, unless it also fails in a headed browser.
