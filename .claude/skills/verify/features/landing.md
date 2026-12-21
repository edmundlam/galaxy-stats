# Landing page

The landing page lists every monthly report, newest first. It shows each event's player, captain and card counts, its top card and top captain with month-over-month deltas, and a LATEST badge on the newest row.

## Sub-features

- `landing-latest` shows the newest event first, and it is the only row with the LATEST badge.
- `landing-row-link` opens that event's report.
- `landing-nav` links Reports, Leaderboard, Captains and About.

## How to get to it (user POV)

- Open `/`.
- Choose the `Galaxy Stats` link in the nav of any page.

## Driving it with Playwright MCP

Preconditions:

- The baseline preconditions hold.

- **Latest row.** Navigate to `http://127.0.0.1:8765/`. The snapshot's first report link points to `reports/<latest event>/` and shows `LATEST`, and the page has exactly one `LATEST` in each of the desktop table and the mobile cards. `grep -c latest-badge docs/index.html` returns 3: the CSS rule plus 2 badges.
- **Row numbers.** The newest row's players, captains, cards, top card and top captain match `etl/dist/events/<id>/analysis.json`. The cards count comes from `auto-analysis.json` clusters, as in the `process-month` skill.
- **Open report.** Click the newest row's link. The page title becomes `Once Upon a Galaxy — <Month Year> Meta Report | Galaxy Stats`.
- **Proof.** Save a snapshot and a screenshot of `/` as `landing.aria.yml` / `landing.png`.

## Gotchas

- The page is maintained by hand (step 6 of `process-month`), so its numbers can drift from the data. Check them against the JSON rather than trusting the page.
- The desktop table and the mobile cards are separate markup. Check both when a row changes.
