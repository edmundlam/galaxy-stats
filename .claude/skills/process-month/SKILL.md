---
name: process-month
description: Generate a tournament report and update the index.html page
---

You are processing a new tournament month for Galaxy Stats. This involves generating the report, reporting new uncategorized cards, refreshing captain pages/art, and updating the index.html page.

## Input

The user will provide:
- **EVENT_ID**: The event ID (e.g., "2026-08")
- **HTML_FILE** (optional): The source HTML file path (default: `context/2026-08.html`)

## Process

### Step 0: Fetch the event page

Results go up at `https://galaxy.fun/events/monthly-{YYYYMM}/` (e.g. `monthly-202612` for `2026-12`). The page lists one deck per champion and says "N players were crowned as champions!". A plain curl save parses the same as a browser save:

```bash
curl -sL -A "Mozilla/5.0" https://galaxy.fun/events/monthly-{YYYYMM}/ -o etl/context/{EVENT_ID}.html
grep -o '[0-9]* players were crowned' etl/context/{EVENT_ID}.html
```

If the page has no "crowned" line, the results aren't posted yet. `etl/context/` is git-ignored.

### Step 1: Generate the report

Run the full report generation pipeline from the repository root:

```bash
make report HTML_FILE=context/{EVENT_ID}.html EVENT_ID={EVENT_ID}
```

If the user doesn't provide HTML_FILE, assume `context/{EVENT_ID}.html`.

Compare `Total players` in the finalize summary with the page's "crowned" count from Step 0. A one-player gap has happened before when a champion's deck was missing on galaxy.fun (2026-09: 203 on the page, 202 parsed; 2026-11: 349 and 348). Report any gap to the user.

### Step 2: Report new uncategorized cards

Cards not assigned an archetype in `etl/config/archetypes.json` land in the "Other" cluster of `analysis.json`. Report the NEW ones in chat (by name, against the previous month) so the user can categorize them:

```bash
python3 << 'EOF'
import json
eid, prev_id = "{EVENT_ID}", "{PREVIOUS_EVENT_ID}"
cur = json.load(open(f'etl/dist/events/{eid}/analysis.json'))
prev = json.load(open(f'etl/dist/events/{prev_id}/analysis.json'))
other = next(c for c in cur['clusters'] if c['label'] == 'Other')
known = {c['name'] for cl in prev['clusters'] for c in cl.get('cards', [])}
new = [c['name'] for c in other.get('cards', []) if c['name'] not in known]
print(f"New cards with no archetype ({len(new)}):")
for name in sorted(new): print(" ", name)
EOF
```

If the user categorizes them (edit `etl/config/archetypes.json`), re-run before continuing:
`make etl-finalize-with-overrides EVENT_ID={EVENT_ID}` → `make etl-render EVENT_ID={EVENT_ID}` → `make copy-report EVENT_ID={EVENT_ID}`

### Step 3: Fetch missing captain art

Captain pages show a portrait only if `docs/assets/captains-img/{slug}__300.webp` exists (missing = silently no image). Fetch any missing from the source and run this BEFORE `make captains`:

```bash
python3 << 'EOF'
import json, pathlib, urllib.request
eid = "{EVENT_ID}"
caps = json.load(open(f'etl/dist/events/{eid}/analysis.json'))['captains']
imgdir = pathlib.Path('docs/assets/captains-img')
for c in caps:
    dest = imgdir / f"{c['slug']}__300.webp"
    if dest.exists(): continue
    url = f"https://static.galaxy.fun/cards/{c['slug']}__default__300.webp"
    dest.write_bytes(urllib.request.urlopen(url).read())
    print(f"fetched {dest.name}")
EOF
```

### Step 4: Regenerate captain pages + leaderboard

`make report` does NOT refresh captain pages or the cross-event leaderboard. Run from repo root:

```bash
make captains
make leaderboard
```

`make captains` first scrapes card ids and captain rules from guide.galaxy.fun (`etl-scrape-cards`, `etl-scrape-captain-rules`), so new cards and captains get their ids and rules text automatically.

Stored rules text is never overwritten by default. If `make captains` prints `⚠ Kept stored text for N changed captain(s): ...`, a balance patch changed those captains. Confirm against the patch notes at https://galaxy.fun/articles/tags/patch-notes/, then refresh and re-render:

```bash
make etl-scrape-captain-rules REFRESH=1
make etl-render-captains
```

### Step 5: Extract stats for index.html

Read both the analysis.json and auto-analysis.json to extract the stats needed for the index page:

```bash
python3 << 'EOF'
import json
event_id = "{EVENT_ID}"
with open(f'etl/dist/events/{event_id}/analysis.json') as f:
    data = json.load(f)
with open(f'etl/dist/events/{event_id}/auto-analysis.json') as f:
    auto = json.load(f)

players = data['total_players']
captains = len(data['captains'])
cards = sum(len(c.get('cards', [])) for c in auto['clusters'])
top_card = data['top_cards'][0]
top_captain = data['top_captains'][0]

print(f"Players: {players}")
print(f"Captains: {captains}")
print(f"Cards: {cards}")
print(f"Top card: {top_card['name']} ({top_card['pct']:.1f}%)")
print(f"Top captain: {top_captain['name']} ({top_captain['pct']:.1f}%)")
EOF
```

Also read the previous month's data to calculate deltas. For example, if processing 2026-08, read 2026-07:

```bash
python3 << 'EOF'
import json
prev_id = "{PREVIOUS_EVENT_ID}"
with open(f'etl/dist/events/{prev_id}/analysis.json') as f:
    prev = json.load(f)
with open(f'etl/dist/events/{prev_id}/auto-analysis.json') as f:
    prev_auto = json.load(f)

prev_players = prev['total_players']
prev_captains = len(prev['captains'])
prev_cards = sum(len(c.get('cards', [])) for c in prev_auto['clusters'])
prev_top_card = prev['top_cards'][0]
prev_top_captain = prev['top_captains'][0]

# Calculate deltas for current event
# (use these values to update the index.html)
EOF
```

### Step 6: Update docs/index.html

Verify the row title against the canonical event name first (don't assume the "{Month} {Year} Monthly" format):

```bash
python3 -c "import json; print(json.load(open('etl/dist/events/{EVENT_ID}/event.json'))['event']['name'])"
```

Update `docs/index.html` to add the new event row. This involves:

1. **Insert the new row at the top** of both:
   - The desktop table (`.report-table`)
   - The mobile cards (`.report-cards`)

2. **Add the LATEST badge** to the new row

3. **Remove the LATEST badge** from the previous month's row

4. **Update deltas** for all rows that need comparison to the new previous month

The new row should follow this format (desktop):

```html
<a href="reports/{EVENT_ID}/" class="report-row latest">
  <div class="latest-badge">LATEST</div>
  <div class="row-event">
    <span class="row-title">{Month} {Year} Monthly</span>
    <span class="row-date">{EVENT_ID}</span>
  </div>
  <div>
    <div class="row-num">{PLAYERS}</div>
    <div class="row-sub">players</div>
  </div>
  <div class="row-stat">
    <span class="row-stat-num">{CAPTAINS}</span>
    <span class="delta {DIRECTION}">{ICON} {DELTA}</span>
  </div>
  <div class="row-stat">
    <span class="row-stat-num">{CARDS}</span>
    <span class="delta {DIRECTION}">{ICON} {DELTA}</span>
  </div>
  <div class="row-pick">
    <span class="row-pick-name">{TOP_CARD_NAME}</span>
    <div class="row-pick-meta">
      <span class="row-pick-pct">{TOP_CARD_PCT}%</span>
      <span class="delta {DIRECTION}">{ICON} {DELTA}</span>
    </div>
  </div>
  <div class="row-pick">
    <span class="row-pick-name">{TOP_CAPTAIN_NAME}</span>
    <div class="row-pick-meta">
      <span class="row-pick-pct">{TOP_CAPTAIN_PCT}%</span>
      <span class="delta {DIRECTION}">{ICON} {DELTA}</span>
    </div>
  </div>
  <span class="row-link">View →</span>
</a>
```

**Delta calculation rules:**
- Use `▼` for decrease, `▲` for increase
- Use `NEW` if the item wasn't in the previous month's top spot
- For percentages, show the absolute difference (e.g., `▼ 13.9`)
- For counts, show the absolute difference (e.g., `▼ 36`)
- If no previous data exists, use `&mdash;` (em dash)

**Mobile card format** (similar structure, different classes):
- Use `.report-card-m` instead of `.report-row`
- Structure: `.card-m-title`, `.card-m-date`, `.card-m-nums`, `.card-m-picks`, `.card-m-footer`

### Step 7: Make the social preview image

Reddit and Discord link cards use `docs/assets/og-image-{EVENT_ID}.png` when it exists, or else the generic site image. The image is a screenshot of the report's Card Archetypes tab: the heading, the description and the archetype bar chart, at 2× scale. Serve `docs/` with the `verify` skill (`.claude/skills/verify/scripts/verify.sh serve`), then run this with the Playwright MCP `browser_run_code_unsafe` tool:

```js
async (page) => {
  const ctx = await page.context().browser().newContext({ deviceScaleFactor: 2, viewport: { width: 520, height: 1200 } });
  const p = await ctx.newPage();
  await p.goto('http://127.0.0.1:8765/reports/{EVENT_ID}/');
  await p.getByRole('button', { name: 'Card Archetypes' }).click();
  await p.waitForTimeout(1500); // bars animate in
  const b = await p.evaluate(() => {
    const t = document.querySelector('#clusters .section-title').getBoundingClientRect();
    const c = document.querySelector('#archetypes-chart-container').getBoundingClientRect();
    return { x: t.left, y: t.top + scrollY, right: c.right, bottom: c.bottom + scrollY, vw: document.documentElement.clientWidth };
  });
  const x = Math.max(0, b.x - 11);
  await p.screenshot({
    path: '<absolute repo path>/docs/assets/og-image-{EVENT_ID}.png',
    clip: { x, y: b.y - 8, width: Math.min(b.vw, b.right + 11) - x, height: b.bottom - b.y + 26 },
  });
  await ctx.close();
}
```

Look at the image, then re-render so the report's `og:image` tags pick it up (the width and height are read from the PNG):

```bash
make etl-render EVENT_ID={EVENT_ID} && make copy-report EVENT_ID={EVENT_ID}
grep -o 'og:image" content="[^"]*"' docs/reports/{EVENT_ID}/index.html   # expect og-image-{EVENT_ID}.png
```

Stop the server with `verify.sh stop` afterwards.

### Step 8: Verify

```bash
grep -c "latest-badge" docs/index.html                  # expect 3: CSS rule + desktop + mobile badges
grep -q "{PLAYERS}" docs/reports/{EVENT_ID}/index.html && echo "report ok"
grep -q "{EVENT_ID}" docs/captains/index.html && echo "captains ok"
```

Then use the `verify` skill to check the pages in a browser, starting with the Event report recipe.

### Step 9: Commit, publish, and check the deploy

Do this step only when the user asks. They usually review the changes before anything is committed or pushed. Commit on master as `feat :: add {Month} {Year} monthly report`, with a body listing the player, captain and card counts, the LATEST badge move, and any fetched captain art. Publish with `/publish-it`. GitHub Pages serves the `staging` branch's `/docs`, and the deploy takes about a minute. Then confirm it is live:

```bash
.claude/skills/verify/scripts/verify.sh doctor live
.claude/skills/verify/scripts/verify.sh check live /reports/{EVENT_ID}/ /captains/
```

## Output

Confirm completion with:
- Report location: `docs/reports/{EVENT_ID}/index.html`
- New uncategorized cards listed (for categorization)
- Captain art fetched (if any) + captain pages regenerated
- Index.html updated with new row
- Preview image made (`docs/assets/og-image-{EVENT_ID}.png`)
- Player count compared with the galaxy.fun page
- Stats summary for the new event

## Example

For event 2026-08:
- Previous month: 2026-07
- Players: 183 (▼ 36 from 219)
- Captains: 22 (▼ 6 from 28)
- Cards: 158 (▼ 1 from 159)
- Top card: Miseria (46.4%, ▼ 13.9 from 60.3%)
- Top captain: Galileo Galilei (7.7%, NEW - different from Baba Yaga)