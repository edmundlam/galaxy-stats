# Galaxy Stats verification map

This directory is the maintained source for verifying the reader-facing behavior of Galaxy Stats. Read the index before driving the site, then use the matching feature file as the recipe.

## Baseline preconditions

- `verify.sh serve` is running and `verify.sh doctor local` passes (the default URL is `http://127.0.0.1:8765`).
- `docs/` holds the rendered output you mean to verify. Re-render with the Makefile targets before serving if you changed ETL code.
- Live recipes need `gh` authenticated for this repo and `origin` reachable.

## Driving conventions

- Drive the browser with the Playwright MCP tools. Click by accessible role and name from `browser_snapshot`.
- Never drive https://www.galaxy-stats.com in a browser. Use `verify.sh check live` for live proof (see the Umami gotcha in SKILL.md).
- Each recipe starts from a fresh `browser_navigate` to its page.

## Proof and skip reporting

- Browser proof is a snapshot plus a screenshot saved under `context/verify/<RUN_ID>/local/`, and 0 console errors.
- Data proof quotes the number on the page next to its value in `etl/dist/events/<id>/analysis.json`.
- Deploy proof is the output of `doctor live` and `check live`.
- Report an unreachable path with the command you tried and the unmet precondition. Don't report a skipped entry point as verified through another path.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing what the reader sees. It then has four H2 sections in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with <harness>`, and `Gotchas`.

## Features

- [Landing page](./landing.md) covers the reports table, the LATEST badge and the site nav.
- [Event report](./event-report.md) covers the stats header, the three tabs and the captain cards.
- [Captain pages](./captain-pages.md) covers the tier list with its month filter, and a captain's rules text, best cards and decklists.
- [Leaderboard](./leaderboard.md) covers the cross-event win and streak tables.
- [Live deploy](./live-deploy.md) covers proving a staging push is served at www.galaxy-stats.com.
