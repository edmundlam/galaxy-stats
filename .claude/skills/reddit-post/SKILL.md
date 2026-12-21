---
name: reddit-post
description: Draft the monthly Reddit post for a new Galaxy Stats tournament report, append it to context/reddit.md, and print copy-ready title, link and description blocks. Use after a month's report is published.
---

Draft the Reddit post that announces a monthly Galaxy Stats report. The post opens with one data-backed point about the meta, lists the headline numbers, and closes with the site updates readers will notice.

## Input

- **EVENT_ID**, e.g. `2026-12`. The previous event is the latest earlier folder under `etl/dist/events/`.

## Process

### Step 1: Read the last post

Read the last post in `context/reddit.md` (git-ignored). Match its structure and tone unless the user asks for a change. The template below is the December 2026 post, which the user approved.

### Step 2: Get the numbers

```bash
make post-stats EVENT_ID={EVENT_ID} PREV_ID={PREVIOUS_EVENT_ID}
```

The brief contains:
- Headline counts.
- Top 3 cards and top 3 captains, with captain links.
- Signature picks, already in the post's sentence format.
- Archetype shares, with the previous event's share in brackets.
- The share of decks running a core card of the top archetype.
- Each top captain's archetype mix.
- Captains winning for the first time in any event.

Signature picks list captains with at least 5 players, most-played first. A card qualifies if it meets any of these:
- It's played in at least 50% of the captain's decks with a lift of at least 3×.
- It's played in at least 50% of the decks of a captain with 10 or more players.
- It's played in at least 47% of the decks with a lift of at least 8×.

Keep 3 to 5 picks. One debut captain with a striking card is worth a line, e.g. "Old Brightflower, a new captain this month, played Antiquitoy in all 6 of its winning decks."

### Step 3: Find the story

Pick one point the numbers support, usually the top archetype's dominance or a change in the top captains. Back it with 3 or 4 figures from the brief. Add a captain that goes against the trend if there is one.

Rules for the opening paragraphs:
- **Don't attribute changes to a balance patch.** The data is one snapshot per month, and the field size, new captains and player choices all change between events. It's fine to say a patch happened. Never say it caused a number to move. The user corrected this in December 2026.
- **The data covers winning decks only.** A high share can mean strong or merely popular. "The deck to beat" fits either. "The best deck" claims more than the data shows.

### Step 4: List site updates

List the commits since the previous month's report was added:

```bash
git log --format='%h %ad %s' --date=short $(git log --diff-filter=A --format=%h -- docs/reports/{PREVIOUS_EVENT_ID}/index.html)..HEAD
```

Keep only features a reader would notice and use, such as copy buttons, new pages, deck tools or new data. Drop docs, tests, refactors, scraping, styling, navigation and rules-text refreshes. The user cut the last two from the December post as not interesting. If nothing qualifies, leave the section out.

### Step 5: Write the post

Follow the template. Run `/unslop` on the draft. Keep community phrasing such as "the deck to beat". Append the post to `context/reddit.md` under `## {Month} {Year} Post`.

```
## {Month} {Year} Post

Galaxy Stats: {Month} {Year} Tournament Meta Report

The {Event Name} has concluded with **{N} players** winning day 2, and I've updated Galaxy Stats with the latest meta analysis.

{Story paragraph: the point, then 3-4 supporting figures with captain links.}

{Optional: the counter-trend captain.}

**Top cards this month, by share of winning decks:**

1. {Card}, {pct}%
2. {Card}, {pct}%
3. {Card}, {pct}%

**Most-played captains:**

1. [{Captain}](https://www.galaxy-stats.com/captains/{slug}/), {N} players
2. ...
3. ...

**Notable signature cards**, meaning cards played in at least half of a captain's decks:

- [{Captain}](https://www.galaxy-stats.com/captains/{slug}/) plays {Card} in {rate}% of decks (lift {lift}×) and {Card} in {rate}% (lift {lift}×).
- ...

---

**Site updates since last month:**

- **{Feature}.** {What it does for the reader, in one or two sentences.}

---

The [full report](https://www.galaxy-stats.com/reports/{EVENT_ID}/) has every captain's signature cards and best-12 picks, plus the full card breakdowns.

Previous months' reports are on the [home page](https://www.galaxy-stats.com/).
```

Formatting rules:
- Use no em dashes or arrows, and write list items as "Name, value".
- Percentages in lists take one decimal place (52.5%). Signature rates are whole numbers (93%), and lifts take one decimal place (3.8×).
- Captain links use `https://www.galaxy-stats.com/captains/<slug with hyphens>/`. Check each with `ls docs/captains/<slug>/index.html`.

### Step 6: Hand it over for posting

The user posts from the Reddit app, often through mobile remote control. Print three separate code blocks:
- **Title:** a `text` block with the title line.
- **Link:** a `text` block with `https://www.galaxy-stats.com/reports/{EVENT_ID}/`.
- **Description:** a `markdown` block with the post body, from the "has concluded" sentence to the end, without the `##` heading or the title line.

Before handing over, check that `docs/assets/og-image-{EVENT_ID}.png` exists and that the live report's `og:image` points to it. Otherwise the Reddit link card shows the generic site image. The `process-month` skill makes this image.
