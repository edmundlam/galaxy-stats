# Live deploy

Pushing `staging` triggers GitHub's `pages-build-deployment` workflow, which serves `staging:/docs` at https://www.galaxy-stats.com. The reader sees the new pages once that run succeeds.

## Sub-features

- `deploy-run` checks that the newest Pages run is for `origin/staging` HEAD and that it succeeded.
- `deploy-content` checks that live pages are byte-identical to `origin/staging:docs/...`.

## How to get to it (user POV)

- Run `/publish-it` from master, which pushes master and fast-forwards staging, or push `staging` directly.

## Driving it with verify.sh

Preconditions:

- `gh auth status` passes for this repo.
- The change is pushed to `origin/staging`.

- **Run.** Run `.claude/skills/verify/scripts/verify.sh doctor live`. It prints `✓ live: origin/staging HEAD is deployed by Pages run <id>`. If the run is pending, follow the printed `gh run watch <id>` and re-run.
- **Content.** Run `RUN_ID=<name> .claude/skills/verify/scripts/verify.sh check live` plus the paths the change touched, e.g. `/reports/2026-12/ /captains/bing-wu/`. Every line reads `ok` and it ends with `✓ all N pages match`.
- **Proof.** `context/verify/<RUN_ID>/live/summary.txt` records the `origin/staging` SHA and one verdict per path. The fetched bodies sit beside it.

## Gotchas

- The CDN can serve a stale copy for a few minutes after the run succeeds. If `check live` says `content differs` right after a green run, wait a minute and re-run before treating it as a failure.
- No other CI runs on this repo. `pages-build-deployment` is the only workflow, so tests (`cd etl && uv run pytest`) and lint (`make lint`) must be run locally before publishing.
