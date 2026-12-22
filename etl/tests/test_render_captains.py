"""Tests for render_captains.py — captain page aggregation and rendering."""

import json
import re
import sys
from html import escape
from pathlib import Path

import pytest

from scripts.render_captains import (
    ASSET_VERSION,
    aggregate_captains,
    compute_best12,
    main,
    render_captain_page,
    render_index_page,
    slug_to_dash,
)
from scripts.site_nav import render_site_nav

REPO = Path(__file__).resolve().parents[2]
DIST = REPO / "etl" / "dist"
CAPTAINS_CSS = (REPO / "docs" / "assets" / "captains.css").read_text(encoding="utf-8")


@pytest.fixture()
def events_dir(tmp_path):
    """Two synthetic events with overlapping captains."""
    for event_id, name, date, captains in [
        (
            "2026-01",
            "January Monthly",
            "2026-01-16",
            [
                {
                    "slug": "galileo_galilei",
                    "name": "Galileo Galilei",
                    "n": 2,
                    "signature": [],
                    "best12": [],
                    "players": [
                        {"username": "adub", "archetype": "Treasures", "deck": ["Card A", "Card B", "Card C"]},
                        {"username": "bee", "archetype": "Candy", "deck": ["Card A", "Card D", "Card E"]},
                    ],
                }
            ],
        ),
        (
            "2026-02",
            "February Monthly",
            "2026-02-20",
            [
                {
                    "slug": "galileo_galilei",
                    "name": "Galileo Galilei",
                    "n": 1,
                    "signature": [],
                    "best12": [],
                    "players": [{"username": "cy", "archetype": "Mage", "deck": ["Card A", "Card F", "Card G"]}],
                },
                {
                    "slug": "mystery_captain",
                    "name": "Mystery Captain",
                    "n": 1,
                    "signature": [],
                    "best12": [],
                    "players": [{"username": "dee", "archetype": "Toys", "deck": ["Card H"]}],
                },
            ],
        ),
    ]:
        event_dir = tmp_path / event_id
        event_dir.mkdir()
        (event_dir / "analysis.json").write_text(
            json.dumps({"event": {"id": event_id, "name": name, "date": date}, "captains": captains})
        )
    return tmp_path


@pytest.fixture()
def captains_file(tmp_path):
    p = tmp_path / "captains.json"
    p.write_text(json.dumps({"galileo_galilei": "Galileo Galilei", "loki": "Loki"}))
    return p


def test_slug_to_dash():
    assert slug_to_dash("galileo_galilei") == "galileo-galilei"


def test_all_captain_keys_roundtrip_to_safe_slugs():
    keys = json.loads((DIST / "captains.json").read_text())
    assert len(keys) > 0
    for key in keys:
        assert re.fullmatch(r"[a-z0-9-]+", slug_to_dash(key)), key


def test_aggregation_groups_across_events_and_sorts_months(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    galileo = caps["galileo-galilei"]
    assert galileo["name"] == "Galileo Galilei"
    assert [m["id"] for m in galileo["months"]] == ["2026-01", "2026-02"]
    assert [p["username"] for m in galileo["months"] for p in m["players"]] == ["adub", "bee", "cy"]
    month = galileo["months"][0]
    assert month["date"] == "2026-01-16"
    assert month["event"] == "January Monthly"


def test_players_pass_through_unchanged(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    expected = {"username": "adub", "archetype": "Treasures", "deck": ["Card A", "Card B", "Card C"]}
    assert caps["galileo-galilei"]["months"][0]["players"][0] == expected


def test_captain_without_events_gets_empty_months(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    assert caps["loki"] == {"slug": "loki", "name": "Loki", "months": []}


def test_unknown_captain_falls_back_to_slug_name(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    assert caps["mystery-captain"]["name"] == "mystery_captain"


def test_best12_matches_analyze_event_parity():
    """Python mirror of the client-side algorithm must reproduce analyze_event.py's best12."""
    analysis = json.loads((DIST / "events" / "2026-08" / "analysis.json").read_text())
    captain = next(c for c in analysis["captains"] if c["slug"] == "galileo_galilei")
    decks = [p["deck"] for p in captain["players"]]
    mirror = [(r["card"], r["freq"]) for r in compute_best12(decks)]
    precomputed = [(r["card"], r["freq"]) for r in captain["best12"]]
    assert mirror == precomputed


def test_best12_caps_at_twelve():
    decks = [[f"Card {i}"] for i in range(20)]
    assert len(compute_best12(decks)) == 12


def extract_payload(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="captain-data">(.*?)</script>', html, re.DOTALL)
    assert m, "captain-data payload not found"
    return json.loads(m.group(1))


def test_captain_page_embeds_payload_and_deck_rows(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com/galaxy-stats")
    payload = extract_payload(html)
    assert payload["slug"] == "galileo-galilei"
    assert len(payload["months"]) == 2
    for username in ("adub", "bee", "cy"):
        assert username not in html, "usernames are gone from the decklist section"
    assert html.count('<details class="deck"') == 3
    assert '<link rel="canonical" href="https://example.com/galaxy-stats/captains/galileo-galilei/">' in html


def _capt(months: dict[str, list[dict]]) -> dict:
    """Build a minimal captain dict: month id -> list of {username, archetype, deck}."""
    return {
        "slug": "x",
        "name": "X",
        "months": [
            {
                "id": mid,
                "date": f"{mid}-15",
                "event": "E",
                "players": players,
            }
            for mid, players in months.items()
        ],
    }


def test_deck_rows_group_identical_decklists_regardless_of_order():
    captain = _capt(
        {
            "2026-01": [{"username": "a", "archetype": "Treasures", "deck": ["Card A", "Card B"]}],
            "2026-02": [{"username": "b", "archetype": "Treasures", "deck": ["Card B", "Card A"]}],
        }
    )
    html = render_captain_page(captain, "https://example.com")
    assert html.count('<details class="deck"') == 1
    assert "×2" in html
    for month in ("2026-01", "2026-02"):
        assert f'<a href="../../reports/{month}/">{month}</a>' in html


def test_deck_rows_show_each_month_once_when_a_deck_wins_twice_in_one_month():
    captain = _capt(
        {
            "2026-01": [
                {"username": "a", "archetype": "Mage", "deck": ["Card A"]},
                {"username": "b", "archetype": "Mage", "deck": ["Card A"]},
            ]
        }
    )
    html = render_captain_page(captain, "https://example.com")
    assert html.count('<details class="deck"') == 1
    assert "×2" in html
    summary = re.search(r'<details class="deck".*?<summary>(.*?)</summary>', html, re.DOTALL).group(1)
    assert summary.count(">2026-01</a>") == 1, "a month shows once per grouped row even when won twice in it"


def test_deck_rows_sort_by_count_then_recency():
    captain = _capt(
        {
            "2026-01": [
                {"username": "a", "archetype": "Mage", "deck": ["Card P"]},
                {"username": "b", "archetype": "Candy", "deck": ["Card Q"]},
            ],
            "2026-02": [
                {"username": "c", "archetype": "Mage", "deck": ["Card P"]},
                {"username": "d", "archetype": "Toys", "deck": ["Card R"]},
            ],
        }
    )
    html = render_captain_page(captain, "https://example.com")
    row = r'<details class="deck".*?<span class="ct">(×\d)</span>.*?class="tag"[^>]*>(\w+)</span>'
    order = re.findall(row, html, re.DOTALL)
    assert [(count, arch) for count, arch in order] == [("×2", "Mage"), ("×1", "Toys"), ("×1", "Candy")]


def test_captain_page_escapes_closing_tag_sequences():
    captain = {
        "slug": "x",
        "name": "X",
        "months": [
            {
                "id": "2026-01",
                "date": "2026-01-16",
                "event": "E",
                "players": [{"username": "u", "archetype": "a", "deck": ["</script><b>"]}],
            }
        ],
    }
    html = render_captain_page(captain, "https://example.com")
    m = re.search(r'<script type="application/json" id="captain-data">(.*?)</script>', html, re.DOTALL)
    assert "</" not in m.group(1)
    assert extract_payload(html)["months"][0]["players"][0]["deck"] == ["</script><b>"]


def test_captain_page_empty_state(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["loki"], "https://example.com/galaxy-stats")
    assert "No winning decks recorded yet." in html
    extract_payload(html)


def test_captain_page_with_image_uses_two_column_header(events_dir, captains_file):
    """Portrait pages wrap the header in .header-cols and point at the shared image."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", image="galileo-galilei__300.webp")
    assert '<div class="header-cols">' in html
    assert 'src="../../assets/captains-img/galileo-galilei__300.webp"' in html
    assert 'class="captain-portrait"' in html


def test_captain_portrait_links_to_guide(events_dir, captains_file):
    """The portrait itself is the Galaxy Guide link; no separate text link."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", image="galileo-galilei__300.webp")
    assert (
        '<a href="https://guide.galaxy.fun/cards/galileo_galilei/" target="_blank" rel="noopener"'
        ' aria-label="Galileo Galilei on Galaxy Guide">' in html
    )
    assert "Galaxy Guide ↗" not in html


def test_captain_page_breadcrumb_includes_all_captains(events_dir, captains_file):
    """'All Captains' lives in the breadcrumb line, not the subtitle."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert '<a href="../" class="event-label">All Captains</a>' in html
    assert "Meta Analysis" not in html
    assert "crumb-sep" not in html
    assert ".crumb-sep" not in CAPTAINS_CSS


def test_captain_page_omits_subtitle(events_dir, captains_file):
    """The subtitle line is gone; the intro paragraph carries that copy."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert 'class="subtitle"' not in html


def test_captain_page_without_image_keeps_flat_header(events_dir, captains_file):
    """No image → no portrait markup and no header-cols wrapper."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", image=None)
    assert '<img class="captain-portrait"' not in html
    assert '<div class="header-cols">' not in html
    assert "<h1>Galileo Galilei</h1>" in html


def test_captain_page_has_show_more_button(events_dir, captains_file):
    """Data pages ship the Best Cards show-more button; empty pages ship nothing."""
    caps = aggregate_captains(events_dir, captains_file)
    page = render_captain_page(caps["galileo-galilei"], "https://example.com")
    empty = render_captain_page(caps["loki"], "https://example.com")
    assert '<button type="button" id="best12-more" class="more-btn" hidden>Show 12 more</button>' in page
    assert "Best Cards" in page
    assert "best12-more" not in empty


def test_captain_page_has_no_raw_json_section(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    for captain in (caps["galileo-galilei"], caps["loki"]):
        html = render_captain_page(captain, "https://example.com")
        assert "Raw JSON" not in html


def test_pages_use_shared_captains_css(events_dir, captains_file):
    """CSS lives in docs/assets/captains.css; pages carry no inline <style>."""
    caps = aggregate_captains(events_dir, captains_file)
    index = render_index_page(caps, "https://example.com")
    page = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert f'<link rel="stylesheet" href="../assets/captains.css?v={ASSET_VERSION}">' in index
    assert f'<link rel="stylesheet" href="../../assets/captains.css?v={ASSET_VERSION}">' in page
    assert "<style>" not in index and "<style>" not in page


def test_index_links_every_captain(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_index_page(caps, "https://example.com/galaxy-stats")
    assert '<a href="galileo-galilei/">Galileo Galilei</a>' in html
    assert '<a href="loki/">Loki</a>' in html
    assert '<a href="mystery-captain/">mystery_captain</a>' in html
    assert '<link rel="canonical" href="https://example.com/galaxy-stats/captains/">' in html


@pytest.fixture()
def three_events_dir(tmp_path):
    """Three events so "last two months" is distinguishable from "all"."""
    decks = {
        "2026-01": [{"slug": "alpha", "players": [{"username": "u1", "archetype": "X", "deck": ["C"]}]}],
        "2026-02": [{"slug": "alpha", "players": [{"username": "u2", "archetype": "X", "deck": ["C"]}]}],
        "2026-03": [
            {"slug": "alpha", "players": [{"username": "u3", "archetype": "X", "deck": ["C"]}]},
            {"slug": "beta", "players": [{"username": "u4", "archetype": "X", "deck": ["C"]}]},
        ],
    }
    for event_id, captains in decks.items():
        event_dir = tmp_path / event_id
        event_dir.mkdir()
        (event_dir / "analysis.json").write_text(
            json.dumps({"event": {"id": event_id, "name": event_id, "date": event_id}, "captains": captains})
        )
    return tmp_path


def extract_index_payload(html: str) -> list[dict]:
    m = re.search(r'<script type="application/json" id="captains-data">(.*?)</script>', html, re.DOTALL)
    assert m, "captains-data payload not found"
    return json.loads(m.group(1))


def month_chip_state(html: str) -> tuple[set[str], set[str]]:
    """Return (all chip months, checked chip months) from an index page."""
    return (
        set(re.findall(r'data-month="([^"]+)"', html)),
        set(re.findall(r'checked data-month="([^"]+)"', html)),
    )


def test_index_embeds_compact_payload_with_monthly_deck_counts(three_events_dir, captains_file):
    caps = aggregate_captains(three_events_dir, captains_file)
    html = render_index_page(caps, "https://example.com")
    by_slug = {c["slug"]: c for c in extract_index_payload(html)}
    assert by_slug["alpha"]["months"] == [
        {"id": "2026-01", "decks": 1},
        {"id": "2026-02", "decks": 1},
        {"id": "2026-03", "decks": 1},
    ]
    assert by_slug["beta"]["months"] == [{"id": "2026-03", "decks": 1}]
    assert "username" not in html, "decklist/player data must not leak onto the index page"


def test_index_payload_includes_zero_deck_captains(three_events_dir, captains_file):
    caps = aggregate_captains(three_events_dir, captains_file)
    by_slug = {c["slug"]: c for c in extract_index_payload(render_index_page(caps, "https://example.com"))}
    assert by_slug["loki"]["months"] == []


def test_index_chips_default_to_last_two_months(three_events_dir, captains_file):
    caps = aggregate_captains(three_events_dir, captains_file)
    html = render_index_page(caps, "https://example.com")
    all_months, checked = month_chip_state(html)
    assert all_months == {"2026-01", "2026-02", "2026-03"}
    assert checked == {"2026-02", "2026-03"}


def test_index_table_is_js_rerenderable(three_events_dir, captains_file):
    caps = aggregate_captains(three_events_dir, captains_file)
    html = render_index_page(caps, "https://example.com")
    assert 'id="index-table"' in html
    assert f'<script src="../assets/captains.js?v={ASSET_VERSION}"></script>' in html


def test_pages_use_shared_captains_js(events_dir, captains_file):
    """JS lives in docs/assets/captains.js; only the JSON payload stays inline."""
    caps = aggregate_captains(events_dir, captains_file)
    index = render_index_page(caps, "https://example.com")
    page = render_captain_page(caps["galileo-galilei"], "https://example.com")
    empty = render_captain_page(caps["loki"], "https://example.com")
    assert f'<script src="../assets/captains.js?v={ASSET_VERSION}"></script>' in index
    assert f'<script src="../../assets/captains.js?v={ASSET_VERSION}"></script>' in page
    for html in (index, page):
        assert "function sortTable" not in html
        assert "function renderBest12" not in html
        assert "function renderIndex" not in html
    assert "captains.js" not in empty, "empty-state pages embed no JS"


def test_captain_page_chips_stay_all_checked(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    all_months, checked = month_chip_state(html)
    assert all_months == checked == {"2026-01", "2026-02"}


def test_captain_page_month_cells_link_to_reports(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    for month in ("2026-01", "2026-02"):
        assert f'<span class="mo"><a href="../../reports/{month}/">{month}</a></span>' in html


def test_captain_page_month_cells_stay_plain_when_report_missing(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", report_ids={"2026-01"})
    assert '<span class="mo"><a href="../../reports/2026-01/">2026-01</a></span>' in html
    assert '<span class="mo">2026-02</span>' in html


@pytest.fixture()
def rules_file(tmp_path):
    p = tmp_path / "captain_rules.json"
    p.write_text(json.dumps({"galileo_galilei": "Stars align.\nTwice."}))
    return p


def test_aggregation_attaches_rules_text(events_dir, captains_file, rules_file):
    caps = aggregate_captains(events_dir, captains_file, rules_file=rules_file)
    assert caps["galileo-galilei"]["rules"] == "Stars align.\nTwice."
    assert "rules" not in caps["loki"]


def test_captain_page_renders_rules_line_in_header(events_dir, captains_file, rules_file):
    html = render_captain_page(
        aggregate_captains(events_dir, captains_file, rules_file=rules_file)["galileo-galilei"], "https://example.com"
    )
    assert 'class="rules-line"' in html
    assert "Stars align.<br>Twice." in html


def test_captain_page_without_rules_omits_line_and_guide_link(events_dir, captains_file, rules_file):
    html = render_captain_page(
        aggregate_captains(events_dir, captains_file, rules_file=rules_file)["loki"], "https://example.com"
    )
    assert 'class="rules-line"' not in html
    assert "guide.galaxy.fun" not in html


def test_captain_page_title_includes_game_name(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert "<title>Galileo Galilei Decklists &amp; Best Cards | Once Upon a Galaxy</title>" in html
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    assert "OUAG" not in title, "titles spell out the game; the acronym lives in descriptions/body"


def test_index_page_title_includes_game_name(events_dir, captains_file):
    html = render_index_page(aggregate_captains(events_dir, captains_file), "https://example.com")
    assert "<title>Best Captains &amp; Tier List | Once Upon a Galaxy</title>" in html


def test_captain_page_description_mentions_decklists_and_ouag(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    desc = re.search(r'<meta name="description" content="([^"]+)">', html).group(1)
    assert desc == (
        "Galileo Galilei winning decklists and best cards from Once Upon a Galaxy (OUAG) "
        "monthly tournaments: 3 winning decks across 2 months."
    )


def test_captain_page_intro_prose_with_data(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    body = html.split("<body>", 1)[1]
    assert "Galileo Galilei has 3 winning decklists across 2 Once Upon a Galaxy (OUAG) monthly tournaments." in body
    assert "Most-played" not in body, "top cards are already in the Best Cards table"


def test_captain_page_intro_prose_skipped_when_empty(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["loki"], "https://example.com")
    assert "winning decklists across" not in html


def test_index_h1_and_description_target_tier_list_searches(events_dir, captains_file):
    html = render_index_page(aggregate_captains(events_dir, captains_file), "https://example.com")
    body = html.split("<body>", 1)[1]
    assert "<h1>Captain Tier List</h1>" in body
    assert "Best Once Upon a Galaxy (OUAG) captains ranked by winning decks" in body
    desc = re.search(r'<meta name="description" content="([^"]+)">', html).group(1)
    assert desc == (
        "Best Once Upon a Galaxy (OUAG) captains ranked by winning decks across monthly tournaments, "
        "with decklists for every captain."
    )


def test_captain_page_has_open_graph_and_twitter_tags(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", image="galileo_galilei__300.webp")
    assert '<meta property="og:type" content="website">' in html
    assert '<meta property="og:site_name" content="Galaxy Stats">' in html
    assert (
        '<meta property="og:title" content="Galileo Galilei Decklists &amp; Best Cards | Once Upon a Galaxy">' in html
    )
    assert '<meta property="og:url" content="https://example.com/captains/galileo-galilei/">' in html
    assert (
        '<meta property="og:image" content="https://example.com/assets/captains-img/galileo_galilei__300.webp">' in html
    )
    assert '<meta name="twitter:card" content="summary">' in html


def test_captain_page_og_description_matches_meta_description(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    m = re.search(r'<meta name="description" content="([^"]+)">', html)
    assert m
    assert f'<meta property="og:description" content="{m.group(1)}">' in html


def test_captain_page_without_image_falls_back_to_site_og_image(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", image=None)
    assert '<meta property="og:image" content="https://example.com/assets/og-image.png">' in html


def test_captain_pages_have_icon_and_manifest_tags(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    for html in (
        render_captain_page(caps["galileo-galilei"], "https://example.com"),
        render_index_page(caps, "https://example.com"),
    ):
        assert '<link rel="icon" href="/favicon.ico" sizes="32x32">' in html
        assert '<link rel="icon" href="/icon.svg" type="image/svg+xml">' in html
        assert '<link rel="apple-touch-icon" href="/apple-touch-icon.png">' in html
        assert '<link rel="manifest" href="/manifest.webmanifest">' in html
        assert '<meta name="theme-color" content="#1c1747">' in html


def test_index_page_has_open_graph_tags(events_dir, captains_file):
    html = render_index_page(aggregate_captains(events_dir, captains_file), "https://example.com")
    assert '<meta property="og:type" content="website">' in html
    assert '<meta property="og:site_name" content="Galaxy Stats">' in html
    assert '<meta property="og:title" content="Best Captains &amp; Tier List | Once Upon a Galaxy">' in html
    assert '<meta property="og:url" content="https://example.com/captains/">' in html
    assert "og:image" not in html


def test_section_titles_are_h2(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert '<h2 class="section-title">Best Cards</h2>' in html
    assert "Decklists</h2>" in html
    assert '<div class="section-title">' not in html
    assert "h2.section-title" in CAPTAINS_CSS, "h2 default margins must be reset so the look is unchanged"


def test_header_links_use_canonical_directory_urls(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    page = render_captain_page(caps["galileo-galilei"], "https://example.com")
    index = render_index_page(caps, "https://example.com")
    assert '<a href="../" class="event-label">All Captains</a>' in page
    assert "event-label" not in index
    for html in (page, index):
        assert 'href="../index.html"' not in html
        assert 'href="../../index.html"' not in html


def test_portrait_reserves_layout_space(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", image="galileo_galilei__300.webp")
    assert 'class="captain-portrait"' in html
    assert "aspect-ratio:300/453" in CAPTAINS_CSS, "all portraits are 300x453; reserving the ratio avoids layout shift"


def test_deck_pills_stay_plain_even_with_slugs_known(events_dir, captains_file):
    """Deck rows render plain pills only — a thousand outbound links per page
    dilutes link equity; guide links live in the Best Cards table alone."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", card_slugs={"Card A": "card_a"})
    deck_list = html.split('<div id="deck-list">')[1]
    assert "guide.galaxy.fun" not in deck_list
    assert '<span class="deck-pill">Card A</span>' in deck_list
    assert "guide.galaxy.fun/cards/card_a/" in best12_tbody(html), "Best Cards table keeps its guide links"


def test_deck_pills_plain_without_slug_map(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert '<span class="deck-pill">Card A</span>' in html
    assert "guide.galaxy.fun" not in html


def test_captain_page_escapes_rules_text(events_dir, captains_file, tmp_path):
    rules = tmp_path / "captain_rules.json"
    rules.write_text(json.dumps({"galileo_galilei": "KO'd <strong>captains</strong>"}))
    html = render_captain_page(
        aggregate_captains(events_dir, captains_file, rules_file=rules)["galileo-galilei"], "https://example.com"
    )
    assert "<strong>" not in html.split("rules-line")[1].split("</div>")[0]
    assert "&lt;strong&gt;" in html


def best12_tbody(html: str) -> str:
    """Return the inner HTML of the Best Cards table tbody."""
    m = re.search(r'id="best12-table".*?<tbody>(.*?)</tbody>', html, re.DOTALL)
    assert m, "best12 tbody not found"
    return m.group(1)


def forty_deck_captain() -> dict:
    """One 40-deck month: 'Solo' in a single deck, 'Workhorse' in the other 39."""
    players = [{"username": "solo", "archetype": "a", "deck": ["Solo"]}]
    players += [{"username": f"u{i}", "archetype": "a", "deck": ["Workhorse"]} for i in range(39)]
    return {"slug": "x", "name": "X", "months": [{"id": "2026-01", "date": "d", "event": "E", "players": players}]}


def test_best12_pct_rounds_half_up_like_js():
    """JS uses Math.round (half-up); Python round() is banker's — 2.5% must render as 3."""
    by_card = {r["card"]: r for r in compute_best12([["A"]] + [["B"] for _ in range(39)])}
    assert by_card["A"]["pct"] == 3
    assert by_card["B"]["pct"] == 98


def test_captain_page_best12_pct_renders_half_up():
    html = render_captain_page(forty_deck_captain(), "https://example.com")
    rows = best12_tbody(html)
    assert '<td class="num">3%</td>' in rows, "1 of 40 decks = 2.5%: half-up says 3, banker's says 2"
    assert '<td class="num">98%</td>' in rows


def test_captain_page_prerenders_twelve_best12_rows():
    captain = {
        "slug": "x",
        "name": "X",
        "months": [
            {
                "id": "2026-01",
                "date": "d",
                "event": "E",
                "players": [{"username": f"u{i}", "archetype": "a", "deck": [f"Card {i}"]} for i in range(13)],
            }
        ],
    }
    assert best12_tbody(render_captain_page(captain, "https://example.com")).count("<tr>") == 12


def test_captain_page_best12_first_row_matches_compute_best12(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    captain = caps["galileo-galilei"]
    decks = [p["deck"] for m in captain["months"] for p in m["players"]]
    top = compute_best12(decks)[0]
    first = re.search(r"<tr>(.*?)</tr>", best12_tbody(render_captain_page(captain, "https://example.com")), re.DOTALL)
    assert first
    assert escape(top["card"]) in first.group(1)
    assert f'<td class="num">{top["freq"]}</td>' in first.group(1)
    assert f'<td class="num">{top["pct"]}%</td>' in first.group(1)


def test_captain_page_best12_count_shows_total_decks(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert '<span id="best12-count">3</span>' in html


def test_best12_card_cells_link_to_guide_when_slug_known(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", card_slugs={"Card A": "card_a"})
    rows = best12_tbody(html)
    assert (
        '<a class="deck-pill" href="https://guide.galaxy.fun/cards/card_a/" target="_blank" rel="noopener">Card A</a>'
        in rows
    )
    assert '<span class="deck-pill">Card B</span>' in rows


def test_best12_card_cells_plain_without_slug_map(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    rows = best12_tbody(render_captain_page(caps["galileo-galilei"], "https://example.com"))
    assert '<span class="deck-pill">Card A</span>' in rows
    assert "guide.galaxy.fun" not in rows


def test_best12_card_cells_tinted_from_card_colors(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(
        caps["galileo-galilei"],
        "https://example.com",
        card_slugs={"Card A": "card_a"},
        card_colors={"Card A": "#c8a96e"},
    )
    rows = best12_tbody(html)
    assert (
        '<a class="deck-pill" style="color:#c8a96ecc;border-color:#c8a96e30"'
        ' href="https://guide.galaxy.fun/cards/card_a/" target="_blank" rel="noopener">Card A</a>' in rows
    )


def test_captain_page_payload_card_slugs_cover_only_deck_cards(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(
        caps["galileo-galilei"],
        "https://example.com",
        card_slugs={"Card A": "card_a", "Card F": "card_f", "Unrelated": "unrelated"},
    )
    assert extract_payload(html)["cardSlugs"] == {"Card A": "card_a", "Card F": "card_f"}


def test_captain_page_payload_card_colors_cover_only_deck_cards(events_dir, captains_file):
    """cardColors rides in the payload so JS re-renders keep the table tint."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(
        caps["galileo-galilei"],
        "https://example.com",
        card_colors={"Card A": "#c8a96e", "Unrelated": "#ffffff"},
    )
    assert extract_payload(html)["cardColors"] == {"Card A": "#c8a96e"}


# --- Accordion decklist (captain-page-accordion-implementation.md) ---

ARCH_COLORS = {"Treasures": "#c8a96e", "Candy": "#e87d9e", "Mage": "#9e6ec8", "Toys": "#5a5d6a"}


def test_deck_list_replaces_table_with_collapsed_details_rows(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    assert 'id="deck-list"' in html
    assert 'id="deck-table"' not in html, "the sortable deck table is dropped with the redesign"
    assert html.count("<details") == 3, "one collapsed row per unique decklist, all server-rendered"
    assert '<details class="deck" data-archetype="Treasures" data-month="2026-01">' in html
    summary = re.search(r"<summary>(.*?)</summary>", html, re.DOTALL).group(1)
    for part in ('class="mo"', 'class="ct"', 'class="tag"', 'class="chev"', 'aria-hidden="true"'):
        assert part in summary
    assert '<div class="dk">' in html


def test_deck_list_orders_newest_month_first_keeps_within_month_order(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    deck_list = html.split('id="deck-list"', 1)[1]  # skip the payload JSON, which stays oldest-first
    # All counts tie at 1: newest month (Card G) leads, then the 2026-01 decks keep source order (B before E)
    assert deck_list.index(">Card G<") < deck_list.index(">Card B<") < deck_list.index(">Card E<")


def test_archetype_chips_render_with_counts(events_dir, captains_file):
    html = render_captain_page(
        aggregate_captains(events_dir, captains_file)["galileo-galilei"],
        "https://example.com",
        arch_colors=ARCH_COLORS,
    )
    assert 'id="arch-filter"' in html
    all_chip = re.compile(r'<button type="button" class="arch-chip[^"]*" aria-pressed="true"[^>]*>\s*All 3\s*</button>')
    assert all_chip.search(html)
    for label in ("Treasures 1", "Candy 1", "Mage 1"):
        assert f">{label}</button>" in html
    assert html.count('class="arch-chip') == 4
    assert html.count('aria-pressed="false"') == 3, "only the All chip starts active"


def test_archetype_chips_hidden_for_single_archetype_captain():
    html = render_captain_page(forty_deck_captain(), "https://example.com")
    assert 'id="arch-filter"' not in html


def test_archetype_chips_count_unique_decklists_not_occurrences():
    captain = _capt(
        {
            "2026-01": [
                {"username": "a", "archetype": "Mage", "deck": ["Card A"]},
                {"username": "b", "archetype": "Mage", "deck": ["Card A"]},
                {"username": "c", "archetype": "Toys", "deck": ["Card T"]},
            ]
        }
    )
    html = render_captain_page(captain, "https://example.com")
    assert ">All 2</button>" in html
    assert ">Mage 1</button>" in html, "chips count grouped rows, matching the rows they filter"


def test_tags_tinted_from_archetype_colors(events_dir, captains_file):
    html = render_captain_page(
        aggregate_captains(events_dir, captains_file)["galileo-galilei"],
        "https://example.com",
        arch_colors=ARCH_COLORS,
    )
    assert 'style="background:#c8a96e20;color:#c8a96e;border-color:#c8a96e40"' in html
    assert 'style="background:#e87d9e20;color:#e87d9e;border-color:#e87d9e40"' in html


def test_tags_fall_back_to_fringe_gray_when_archetype_unknown(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    assert 'style="background:#7a7d8a20;color:#7a7d8a;border-color:#7a7d8a40"' in html


def test_deck_pills_colored_by_card_type(events_dir, captains_file):
    html = render_captain_page(
        aggregate_captains(events_dir, captains_file)["galileo-galilei"],
        "https://example.com",
        card_colors={"Card A": "#c8a96e"},
    )
    assert 'style="color:#c8a96ecc;border-color:#c8a96e30"' in html
    colored = re.search(r'style="color:#c8a96ecc[^"]*"[^>]*>([^<]+)<', html).group(1)
    assert colored == "Card A", "only cards with a known type get tinted"


def test_deck_pills_untinted_without_card_colors(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    assert '<span class="deck-pill">Card A</span>' in html


def test_deck_filter_input_has_aria_label(events_dir, captains_file):
    html = render_captain_page(aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com")
    assert 'id="deck-filter"' in html
    assert 'aria-label="Filter decks by archetype, month, or card"' in html


# --- Copy-decklist button ---


def cid_map() -> dict:
    return {
        "Galileo Galilei": 500,
        "Card A": 1,
        "Card B": 2,
        "Card C": 3,
        "Card D": 4,
        "Card E": 5,
        "Card F": 6,
        "Card G": 7,
    }


def galileo_page(events_dir, captains_file, card_cids=None):
    return render_captain_page(
        aggregate_captains(events_dir, captains_file)["galileo-galilei"], "https://example.com", card_cids=card_cids
    )


def test_copy_button_sits_between_tag_and_chevron(events_dir, captains_file):
    summary = re.search(
        r"<summary>(.*?)</summary>", galileo_page(events_dir, captains_file, cid_map()), re.DOTALL
    ).group(1)
    assert summary.index('class="tag"') < summary.index('class="copy-deck"') < summary.index('class="chev"')


def test_copy_button_carries_captain_first_cids_in_display_order(events_dir, captains_file):
    html = galileo_page(events_dir, captains_file, cid_map())
    assert '<button type="button" class="copy-deck" data-captain="Galileo Galilei" data-cids="500-1-2-3"' in html
    assert 'data-cids="500-1-4-5"' in html
    assert 'aria-label="Copy decklist"' in html


def test_missing_card_cid_omits_data_cids_but_keeps_button(events_dir, captains_file):
    cids = cid_map()
    del cids["Card B"]
    html = galileo_page(events_dir, captains_file, cids)
    assert 'data-cids="500-1-2-3"' not in html, "rows containing a cid-less card go names-only"
    assert 'data-cids="500-1-4-5"' in html, "rows with full cids keep the ID line"
    assert html.count('class="copy-deck"') == 3


def test_unknown_captain_cid_omits_data_cids_on_every_row(events_dir, captains_file):
    cids = cid_map()
    del cids["Galileo Galilei"]
    html = galileo_page(events_dir, captains_file, cids)
    assert "data-cids" not in html
    assert html.count('class="copy-deck"') == 3


def test_copy_button_renders_without_cid_map(events_dir, captains_file):
    html = galileo_page(events_dir, captains_file)
    assert 'class="copy-deck"' in html
    assert "data-cids" not in html


def test_captain_page_loads_copy_deck_script_with_page_attr(events_dir, captains_file):
    html = galileo_page(events_dir, captains_file)
    assert f'<script src="../../assets/copy-deck.js?v={ASSET_VERSION}" data-page="captain"></script>' in html


def test_empty_and_index_pages_omit_copy_deck_script(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    assert "copy-deck.js" not in render_captain_page(caps["loki"], "https://example.com")
    assert "copy-deck.js" not in render_index_page(caps, "https://example.com")


# --- Top-12 deck builder (context/specs/copy_decklists/top-12-copy-spec.md) ---


def test_captain_page_payload_card_cids_cover_deck_cards_and_captain(events_dir, captains_file):
    """cardCids rides in the payload, captain cid included, so JS can build the
    captain-first 13-value ID line and pre-check all 13 cids itself."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(
        caps["galileo-galilei"],
        "https://example.com",
        card_cids={"Galileo Galilei": 500, "Card A": 1, "Card F": 6, "Unrelated": 9},
    )
    assert extract_payload(html)["cardCids"] == {"Galileo Galilei": 500, "Card A": 1, "Card F": 6}


def test_captain_page_payload_card_cids_key_order_follows_cid_map(events_dir, captains_file):
    """cardCids key order must follow the cid map's own order (cards.json order),
    never set iteration — set order varies with PYTHONHASHSEED and would churn
    every regenerated captain page's git diff."""
    caps = aggregate_captains(events_dir, captains_file)
    cids = {"Galileo Galilei": 500, "Card G": 7, "Card A": 1, "Card F": 6, "Card B": 2, "Card E": 5, "Card C": 3}
    html = render_captain_page(caps["galileo-galilei"], "https://example.com", card_cids=cids)
    expected_keys = ["Galileo Galilei", "Card G", "Card A", "Card F", "Card B", "Card E", "Card C"]
    assert list(extract_payload(html)["cardCids"]) == expected_keys


def test_main_inverts_captain_cids_from_underscore_slug_keys(tmp_path, monkeypatch):
    """captains.json/cards.json key captains with underscores while aggregate keys are
    dashed — the cid inversion must union the underscore forms, or every multi-word
    captain silently copies names-only (no captain-first cid line anywhere)."""
    events = tmp_path / "events" / "2026-01"
    events.mkdir(parents=True)
    (events / "analysis.json").write_text(
        json.dumps(
            {
                "event": {"id": "2026-01", "name": "E", "date": "2026-01-16"},
                "captains": [
                    {
                        "slug": "galileo_galilei",
                        "name": "Galileo Galilei",
                        "n": 1,
                        "signature": [],
                        "best12": [],
                        "players": [{"username": "u", "archetype": "a", "deck": ["Card A"]}],
                    }
                ],
            }
        )
    )
    (events / "event.json").write_text(json.dumps({"players": [{"deck": ["card_a"]}]}))
    (tmp_path / "captains.json").write_text(json.dumps({"galileo_galilei": "Galileo Galilei"}))
    (tmp_path / "cards.json").write_text(
        json.dumps({"card_a": {"name": "Card A", "cid": 1}, "galileo_galilei": {"name": "Galileo Galilei", "cid": 500}})
    )
    docs = tmp_path / "docs"
    (docs / "reports").mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", ["render_captains.py", "--dist-dir", str(tmp_path), "--docs-dir", str(docs)])
    assert main() == 0
    html = (docs / "captains" / "galileo-galilei" / "index.html").read_text()
    assert extract_payload(html)["cardCids"] == {"Card A": 1, "Galileo Galilei": 500}
    assert 'data-cids="500-1"' in html, "per-deck copy buttons carry the captain-first ID line too"


def test_best12_region_wrapped_for_sticky_bar(events_dir, captains_file):
    """Month chips + toolbar + table + show-more + action bar share #best12-sec so
    the sticky bar scopes to the region and the chip observer has an element."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    start = html.index('id="best12-sec"')
    end = html.index('id="deck-list"')
    for marker in (
        'id="month-filter"',
        'id="best12-toolbar"',
        'id="best12-table"',
        'id="best12-more"',
        'id="best12-bar"',
    ):
        assert start < html.index(marker) < end, f"{marker} must live inside #best12-sec"
    assert html.index('id="month-filter"') < html.index('id="best12-toolbar"') < html.index('id="best12-table"'), (
        "toolbar sits between the month chips and the table"
    )
    assert html.index('id="best12-more"') < html.index('id="best12-bar"'), "bar follows show-more so it never covers it"


def test_captain_page_bakes_top12_toolbar(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert '<button type="button" id="best12-copy-top" class="tb-btn pri">Copy top 12</button>' in html
    assert '<button type="button" id="best12-customize" class="tb-btn sec">Customize</button>' in html
    assert 'id="best12-building"' in html
    assert ">Cancel</button>" in html
    assert "Top 12 pre-selected. Tap cards to swap." in html


def test_captain_page_bakes_action_bar_and_floating_chip(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    bar = html.split('id="best12-bar"', 1)[1]
    assert '<span id="best12-status" aria-live="polite"></span>' in bar
    assert ">Reset to top 12</button>" in bar
    assert ">Copy deck</button>" in bar
    assert ">Reset to top 12</button>" in html
    assert ">Copy deck</button>" in html
    assert 'id="best12-prog"' in html
    assert 'id="best12-chip" hidden' in html


def test_best12_thead_leads_with_hidden_checkbox_spacer(events_dir, captains_file):
    """The build-mode checkbox column must not shift sortTable's cell index:
    a leading no-sort th pairs with a chk-cell td in every prerendered row."""
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    thead = re.search(r'id="best12-table".*?<thead>(.*?)</thead>', html, re.DOTALL).group(1)
    assert thead.index('class="chk-col') < thead.index('data-sort="card"')
    tbody_html = best12_tbody(html)
    assert tbody_html.count('<td class="chk-cell"></td>') == tbody_html.count("<tr>")


def test_empty_page_omits_builder_ui(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["loki"], "https://example.com")
    body = html.split("<body>", 1)[1]
    for marker in ("best12-sec", "best12-toolbar", "best12-bar", "best12-chip"):
        assert marker not in body


def test_index_page_has_site_nav_with_captains_active(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_index_page(caps, "https://example.com/galaxy-stats")
    assert render_site_nav("captains", "../") in html
    assert html.index("site-nav") < html.index("<header>")


def test_captain_page_has_site_nav_with_captains_active_and_keeps_breadcrumb(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["loki"], "https://example.com/galaxy-stats")
    assert render_site_nav("captains", "../../") in html
    assert html.index("site-nav") < html.index("<header>")
    assert '<a href="../" class="event-label">All Captains</a>' in html


def test_captains_index_has_no_brand_eyebrow(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_index_page(caps, "https://example.com")
    assert "Meta Analysis</a>" not in html
    assert "<h1>Captain Tier List</h1>" in html


def month_preset_values(html: str) -> list[str]:
    """Preset button values inside the #month-filter div, in a row ahead of the month chips."""
    filt = re.search(r'<div class="captain-filter" id="month-filter">(.*?)</div>', html, re.S)
    assert filt, "month filter div missing"
    inner = filt.group(1)
    assert inner.index('class="month-presets"') < inner.index('class="month-chip"')
    return re.findall(r'<button type="button" class="month-preset" data-preset="(\w+)"', inner)


def test_index_renders_month_preset_buttons(three_events_dir, captains_file):
    caps = aggregate_captains(three_events_dir, captains_file)
    html = render_index_page(caps, "https://example.com")
    assert month_preset_values(html) == ["1", "3", "all"]


def test_captain_page_renders_month_preset_buttons(events_dir, captains_file):
    caps = aggregate_captains(events_dir, captains_file)
    html = render_captain_page(caps["galileo-galilei"], "https://example.com")
    assert month_preset_values(html) == ["1", "3", "all"]
