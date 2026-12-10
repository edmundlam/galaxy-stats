#!/usr/bin/env python3
"""Render HTML report from analysis data.

This script generates a standalone HTML report from the analysis JSON.
It embeds the analysis data into a pre-defined HTML template.

Input:
    - etl/dist/events/<event_id>-analysis.json - Analysis data from analyze_event.py

Output:
    - etl/dist/events/<event_id>-report.html - Complete standalone HTML report
"""

import argparse
import json
import struct
import sys
from datetime import datetime
from pathlib import Path

try:  # imported as a package module (pytest)
    from scripts.render_captains import build_card_cids, deck_used_slugs
except ImportError:  # run directly via make: sys.path[0] is scripts/
    from render_captains import build_card_cids, deck_used_slugs

# Asset version for cache busting - increment when CSS/JS changes
ASSET_VERSION = "12"

OG_IMAGE_BASE_URL = "https://www.galaxy-stats.com"


def resolve_og_image(event_id: str, events_dir: Path) -> tuple[str, int, int]:
    """Return (og:image URL, width, height) for an event report.

    Uses docs/og-image-{event_id}.png when present, else the site-wide og-image.png.
    """
    docs_dir = events_dir.parents[2] / "docs" / "assets"
    preview = docs_dir / f"og-image-{event_id}.png"
    if not preview.exists():
        return f"{OG_IMAGE_BASE_URL}/assets/og-image.png", 1200, 630
    # PNG dimensions live in the IHDR chunk, right after the 8-byte signature.
    width, height = struct.unpack(">II", preview.read_bytes()[16:24])
    return f"{OG_IMAGE_BASE_URL}/assets/og-image-{event_id}.png", width, height


def load_analysis(event_id: str, events_dir: Path) -> dict:
    """Load analysis JSON file.

    Args:
        event_id: Event identifier (e.g., "2026-02")
        events_dir: Path to etl/dist/events directory

    Returns:
        Analysis data dictionary
    """
    analysis_path = events_dir / event_id / "analysis.json"

    if not analysis_path.exists():
        raise FileNotFoundError(f"Analysis data not found: {analysis_path}")

    with analysis_path.open(encoding="utf-8") as f:
        return json.load(f)


def format_date(date_str: str) -> str:
    """Format date string for display.

    Args:
        date_str: ISO date string (YYYY-MM-DD)

    Returns:
        Formatted date string (e.g., "February 2026")
    """
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%B %Y")
    except ValueError:
        return date_str


def get_html_template() -> str:
    """Return the HTML template for the report.

    Returns:
        HTML template string with DATA placeholder
    """
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Once Upon a Galaxy — {MONTH_YEAR} Meta Report | Galaxy Stats</title>
<meta name="description" content="OUAG {EVENT_TYPE} {EVENT_ID} results: {TOTAL_PLAYERS} players, top card {TOP_CARD_NAME} at {TOP_CARD_PCT}, top captain {TOP_CAPTAIN}. Tournament meta analysis with card popularity, captain synergies, and deck archetypes.">
<link rel="canonical" href="https://www.galaxy-stats.com/reports/{EVENT_ID}/">
<meta name="robots" content="index, follow">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="theme-color" content="#1c1747">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Galaxy Stats">
<meta property="og:title" content="Once Upon a Galaxy — {MONTH_YEAR} Meta Report | Galaxy Stats">
<meta property="og:description" content="OUAG {EVENT_TYPE} {EVENT_ID} results: {TOTAL_PLAYERS} players, top card {TOP_CARD_NAME} at {TOP_CARD_PCT}, top captain {TOP_CAPTAIN}. Tournament meta analysis with card popularity, captain synergies, and deck archetypes.">
<meta property="og:url" content="https://www.galaxy-stats.com/reports/{EVENT_ID}/">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:image:width" content="{OG_IMAGE_WIDTH}">
<meta property="og:image:height" content="{OG_IMAGE_HEIGHT}">
<meta name="twitter:card" content="summary_large_image">
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700;900&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@300;400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../assets/galaxy-report.css?v={ASSET_VERSION}">
<script defer src="https://umami-taupe-gamma.vercel.app/script.js" data-website-id="9d92bc0f-3019-480b-b295-2e79921d2792" data-domains="www.galaxy-stats.com"></script>
</head>
<body>

<header>
  <a href="../../" class="event-label">Once Upon A Galaxy · Meta Analysis</a>
  <h1>{MONTH_YEAR}<br>Gauntlet Report</h1>
  <div class="subtitle">{EVENT_DATE} · {TOTAL_CHAMPIONS} champions</div>
  <div class="stats-row">
    <div class="stat-item"><div class="stat-value">{TOTAL_PLAYERS}</div><div class="stat-label">Players</div></div>
    <div class="stat-item"><div class="stat-value">{TOTAL_CAPTAINS}</div><div class="stat-label">Captains played</div></div>
    <div class="stat-item"><div class="stat-value">{TOTAL_UNIQUE_CARDS}</div><div class="stat-label">Unique cards</div></div>
    <div class="stat-item"><div class="stat-value">{MOST_PLAYED_CARD}</div><div class="stat-label">Most-played card</div></div>
  </div>
</header>

<nav>
  <button class="active" onclick="showSection('top-cards',this)">Top Cards</button>
  <button onclick="showSection('clusters',this)">Card Archetypes</button>
  <button onclick="showSection('captains',this)">Captains</button>
</nav>

<main>

  <!-- TOP CARDS -->
  <div class="section active" id="top-cards">
    <div class="section-title">Card Popularity</div>
    <div class="section-desc">How often each card appeared across all {TOTAL_PLAYERS} winning decklists. These are the cards players voluntarily added on top of the shared default set — high playrates signal genuine conviction.</div>
    <div class="bar-chart" id="bar-chart-container"></div>
    <div class="note">Top 30 cards shown by playrate.</div>

    <div class="section-title" style="margin-top:48px">Captain Popularity</div>
    <div class="section-desc">How often each captain was played across all {TOTAL_PLAYERS} winning decklists. Shows which leaders players chose to pilot through the gauntlet. <a href="../../captains/">View captain stats across all months →</a></div>
    <div class="bar-chart" id="captains-chart-container"></div>
    <div class="note">All {TOTAL_CAPTAINS} captains shown by player count.</div>
  </div>

  <!-- CLUSTERS -->
  <div class="section" id="clusters">
    <div class="section-title">Card Archetypes</div>
    <div class="section-desc">Archetype popularity shows which strategic approaches players brought to the event. The cards below show which specific cards belong to each archetype.</div>
    <div class="bar-chart" id="archetypes-chart-container"></div>
    <div class="note">All archetypes shown by player count.</div>

    <div class="section-title" style="margin-top:48px">Cards by Archetype</div>
    <div class="section-desc">The specific cards that make up each archetype — curated by hand, informed by how often cards appear together in winning decks.</div>
    <div class="clusters-grid" id="clusters-container"></div>
  </div>

  <!-- CAPTAINS -->
  <div class="section" id="captains">
    <div class="section-title">Captain Analysis</div>
    <div class="section-desc">Toggle between <strong>Best 12</strong> (most picked), <strong>Decklists</strong> (individual player decklists grouped by captain), or <strong>Signature Cards</strong> (lift). Cards are color-coded by archetype cluster. Captains with fewer than 5 finishers are flagged; treat their data cautiously. Clicking a captain's name opens their full stats across all months — or view the <a href="../../captains/">captains index</a>.</div>
    <div class="legend" id="archetype-legend"></div>
    <div class="captain-filter" id="captain-filter"></div>
    <div class="captains-grid" id="captains-container"></div>
  </div>

</main>

<script src="../../assets/galaxy-report.js?v={ASSET_VERSION}"></script>
<script src="../../assets/copy-deck.js?v={ASSET_VERSION}" data-page="report"></script>
<script>
const DATA = {DATA_JSON};
const CARDS = {CARDS_JSON};
const CARD_CIDS = {CARD_CIDS_JSON};

// INIT - call render functions with data
renderBars();
renderCaptainBars();
setupCaptainObserver();
renderArchetypeBars();
renderClusters();
renderCaptains();
if (DATA.cluster_map) {
  renderArchetypeLegend();
  renderCaptainFilter();
}
setTimeout(animateBars, 80);
</script>
</body>
</html>"""


def extract_top_captain(captains: list) -> str:
    """Extract the top captain name by player count.

    Args:
        captains: List of captain dictionaries

    Returns:
        Top captain name or "N/A"
    """
    if not captains:
        return "N/A"
    # Sort by player count (n) descending and get the first one
    top_captain = max(captains, key=lambda c: c.get("n", 0))
    return top_captain.get("name", "N/A")


def extract_event_type(event_name: str) -> str:
    """Extract event type from event name.

    Args:
        event_name: Event name (e.g., "March Monthly", "April 2026 Gauntlet")

    Returns:
        Event type (e.g., "Monthly", "Gauntlet")
    """
    # The event type is typically the last word
    parts = event_name.split()
    return parts[-1] if parts else "Tournament"


def calculate_stats(analysis: dict) -> dict:
    """Calculate additional stats for the header.

    Args:
        analysis: Analysis data dictionary

    Returns:
        Dictionary with calculated stats
    """
    total_players = analysis.get("total_players", 0)
    top_cards = analysis.get("top_cards", [])
    clusters = analysis.get("clusters", [])
    captains = analysis.get("captains", [])

    # Calculate total unique cards
    unique_cards = 0
    for cluster in clusters:
        if "cards" in cluster:
            unique_cards += len(cluster["cards"])
        elif "core" in cluster and "situational" in cluster:
            unique_cards += len(cluster["core"]) + len(cluster["situational"])

    # Most-played card (name + percentage)
    most_played_card = f"{top_cards[0]['name']} ({top_cards[0]['pct']:.1f}%)" if top_cards else "N/A"

    # Get champions from event data
    event = analysis.get("event", {})
    total_champions = event.get("total_champions", total_players)

    # SEO data
    top_card_name = top_cards[0]["name"] if top_cards else "N/A"
    top_card_pct = f"{top_cards[0]['pct']:.1f}%" if top_cards else "0%"
    top_captain = extract_top_captain(captains)
    event_type = extract_event_type(event.get("name", ""))

    return {
        "total_players": total_players,
        "total_captains": len(captains),
        "total_champions": total_champions,
        "unique_cards": unique_cards,
        "most_played_card": most_played_card,
        # SEO data
        "top_card_name": top_card_name,
        "top_card_pct": top_card_pct,
        "top_captain": top_captain,
        "event_type": event_type,
    }


def load_cards(project_root: Path) -> dict:
    """Load cards JSON file.

    Args:
        project_root: Path to project root

    Returns:
        Cards data dictionary (slug -> name mapping)
    """
    cards_path = project_root / "etl" / "dist" / "cards.json"

    if not cards_path.exists():
        return {}

    with cards_path.open(encoding="utf-8") as f:
        return json.load(f)


def render_report(event_id: str, events_dir: Path) -> str:
    """Generate HTML report from analysis data.

    Args:
        event_id: Event identifier
        events_dir: Path to etl/dist/events directory

    Returns:
        Generated HTML string
    """
    # Load analysis data
    analysis = load_analysis(event_id, events_dir)

    # Load cards data for link generation
    project_root = Path(__file__).parent.parent.parent
    cards = load_cards(project_root)

    # Copy buttons: name -> cid over deck-used slugs (plus this event's captains);
    # stays undefined in the page when cards.json carries no cids, which keeps the
    # shared JS from rendering buttons at all.
    used_slugs = deck_used_slugs(events_dir) | {c["slug"] for c in analysis.get("captains", [])}
    card_cids = build_card_cids(cards, used_slugs)
    card_cids_json = json.dumps(card_cids, separators=(",", ":")) if card_cids else "undefined"

    # Calculate stats
    stats = calculate_stats(analysis)

    # Get event info
    event = analysis.get("event", {})
    event_name = event.get("name", "Event")
    event_date = event.get("date", "")

    # Format data for template
    month_year = format_date(event_date)

    og_image_url, og_image_w, og_image_h = resolve_og_image(event_id, events_dir)

    # Build template placeholders
    template_vars = {
        "OG_IMAGE": og_image_url,
        "OG_IMAGE_WIDTH": og_image_w,
        "OG_IMAGE_HEIGHT": og_image_h,
        "EVENT_ID": event_id,
        "EVENT_NAME": event_name,
        "MONTH_YEAR": month_year,
        "EVENT_DATE": event_date,
        "TOTAL_CHAMPIONS": stats["total_champions"],
        "TOTAL_PLAYERS": stats["total_players"],
        "TOTAL_CAPTAINS": stats["total_captains"],
        "TOTAL_UNIQUE_CARDS": stats["unique_cards"],
        "MOST_PLAYED_CARD": stats["most_played_card"],
        # SEO variables
        "TOP_CARD_NAME": stats["top_card_name"],
        "TOP_CARD_PCT": stats["top_card_pct"],
        "TOP_CAPTAIN": stats["top_captain"],
        "EVENT_TYPE": stats["event_type"],
        # Data
        "DATA_JSON": json.dumps(analysis, separators=(",", ":")),
        "CARDS_JSON": json.dumps(cards, separators=(",", ":")),
        "CARD_CIDS_JSON": card_cids_json,
        "ASSET_VERSION": ASSET_VERSION,
    }

    # Get template and fill placeholders
    template = get_html_template()
    for key, value in template_vars.items():
        template = template.replace(f"{{{key}}}", str(value))

    return template


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Render HTML report from analysis data")
    parser.add_argument("event_id", help="Event identifier (e.g., 2026-02)")
    args = parser.parse_args()

    try:
        # Setup paths
        project_root = Path(__file__).parent.parent.parent
        events_dir = project_root / "etl" / "dist" / "events"

        # Generate report
        print(f"Rendering report for {args.event_id}...")
        html = render_report(args.event_id, events_dir)

        # Write output to event-specific subdirectory
        output_path = events_dir / args.event_id / "report.html"
        with output_path.open("w", encoding="utf-8") as f:
            f.write(html)

        print(f"✓ Wrote {output_path}")

        # Log summary
        print("\nReport Stats:")
        print(f"  Event: {args.event_id}")
        print(f"  Output: {output_path}")
        print(f"  Size: {len(html):,} bytes")

        return 0

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        print("\nHint: Make sure you've run analyze_event.py first to generate the analysis JSON.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error rendering report: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
