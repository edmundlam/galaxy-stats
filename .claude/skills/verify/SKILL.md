---
name: verify
description: Verify the Galaxy Stats static site (www.galaxy-stats.com) by serving docs/ locally and driving pages in a browser, or by proving a staging push is deployed live. Use after regenerating reports, captain pages or the leaderboard, after changing docs/assets CSS/JS, or after publishing to staging.
---

# Verify Galaxy Stats

The site is static HTML in `docs/`, with no build step. GitHub Pages serves the `staging` branch's `/docs` folder at https://www.galaxy-stats.com (legacy build, custom domain from `docs/CNAME`). Pages link assets with relative paths, so a plain static server over `docs/` behaves like production.

All commands run from the repo root. The helper is `.claude/skills/verify/scripts/verify.sh`. Run it with no arguments to print its usage.

## Launch

```bash
.claude/skills/verify/scripts/verify.sh serve        # PORT=8765 by default
```

The helper starts `python3 -m http.server` bound to 127.0.0.1 over `docs/` and stores its pid in `$TMPDIR/galaxy-stats-verify/<PORT>.pid`. Ready means it prints `✓ serving ... (pid N)`, which happens only after `/index.html` returns 200. The command refuses to start if the port is already taken. To run a second instance alongside, set another port, e.g. `PORT=8766`.

The server serves the working tree, so re-render first (`make etl-render ...`, `make captains`, `make leaderboard`) if you changed ETL code. The server needs no restart after a re-render.

## Doctor

Run the doctor before driving, and again whenever something looks off. Both checks are read-only.

- `verify.sh doctor local` confirms three things: our pid is alive, it owns the port, and the served `/index.html` is byte-identical to this checkout's `docs/index.html`.
- `verify.sh doctor live` fetches `origin/staging`. It requires the newest `pages-build-deployment` run for branch `staging` to be for that exact commit, `completed` and `success`. It fails while the run is still pending, and the failure message names `gh run watch <id>`. A push takes about 1 minute to deploy.

## Drive

**Page integrity (curl).** `verify.sh check local|live [URL_PATH...]` fetches each path and saves the body as evidence. It then compares each body byte-for-byte with its source: the working tree for `local`, or `git show origin/staging:docs/...` for `live`. The default paths are `/`, `/about.html`, `/reports/<latest event>/`, `/captains/`, `/leaderboard/`, `/sitemap.xml` and `/robots.txt`. Name extra paths to check pages you changed, e.g. `check live /captains/bing-wu/ /reports/2026-12/`.

**Behavior (browser).** Use the Playwright MCP tools against `http://127.0.0.1:$PORT/...`:

1. `browser_navigate` to the page.
2. `browser_snapshot`, then click by accessible name (e.g. the button `Captains`). Report tabs are real `<button>`s in a `nav`.
3. `browser_snapshot` with `filename` and `browser_take_screenshot` with `filename` under the run's evidence directory.
4. `browser_console_messages` at level `error` must report 0 errors.

The feature recipes are in [features/README.md](features/README.md).

## Evidence

Evidence goes under `context/verify/<RUN_ID>/{local,live}/`, which git ignores through the user's global `context` rule. `RUN_ID` defaults to a timestamp. Set it once per run so the curl and browser artifacts share one folder, for example `RUN_ID=dec-report verify.sh check local`. `summary.txt` records the base URL, the `origin/staging` SHA for live runs, and one verdict per path.

Proof standards:
- Drive the page the way a reader does: click tabs, toggles and filters. Don't call page JS from `browser_evaluate` to set state.
- Capture the action and the resulting state. A tab proof needs that tab's `[active]` button in the snapshot plus content that exists only on that tab.
- For data changes, compare the numbers against `etl/dist/events/<id>/analysis.json`. A page that renders is not enough.
- A deploy proof needs both `doctor live` and `check live` for the pages the change touched.

## Cleanup

```bash
.claude/skills/verify/scripts/verify.sh stop          # same PORT you served on
```

`stop` kills only the pid from this script's pidfile. Never kill `http.server` or `python3` by name. Close the browser with `browser_close`. Cleanup never deletes `context/verify/`. Remove old runs by hand when you no longer need them.

## Gotchas

- Don't drive the live site in a browser. Its Umami script (`data-domains="www.galaxy-stats.com"`) counts real visits, which pollutes the analytics. Use `check live` (curl) for live proof. Local browser runs are on 127.0.0.1, so nothing is tracked.
- Playwright MCP writes automatic snapshots to `.playwright-mcp/` (git-ignored). Pass explicit `filename`s to keep evidence in `context/verify/`.
- Asset URLs carry `?v=<ASSET_VERSION>`. If a CSS/JS change looks stale live, check that the version was bumped and the pages were re-rendered (see CLAUDE.md, Styling and Design).
- `check local` compares bytes with the working tree, so it shows the server serves the files, not that they're correct. Correctness comes from the browser recipes and the data comparisons.
