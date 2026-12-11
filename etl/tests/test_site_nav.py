"""Tests for the shared site navigation bar (scripts/site_nav.py) and its embeds on handwritten pages."""

import re
from pathlib import Path

import pytest

from scripts.site_nav import render_site_nav

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs"
TABS = ["reports", "leaderboard", "captains", "about"]
NAV_BLOCK = re.compile(r'<nav aria-label="Site" class="site-nav">.*?</nav>', re.S)
NAV_CSS = re.compile(r"/\* SITE NAV \*/.*?/\* END SITE NAV \*/", re.S)


def hrefs(html: str) -> list[str]:
    return re.findall(r'<a href="([^"]*)"', html)


@pytest.mark.parametrize("active", TABS)
def test_exactly_one_tab_is_current_and_active(active):
    html = render_site_nav(active, "")
    assert html.count('aria-current="page"') == 1
    assert html.count('class="active"') == 1
    current = re.search(r'class="active" aria-current="page">(\w+)</a>', html)
    assert current.group(1).lower() == active


@pytest.mark.parametrize(
    ("root", "home"),
    [("", "./"), ("../", "../"), ("../../", "../../")],
)
def test_hrefs_follow_root_prefix(root, home):
    assert hrefs(render_site_nav("reports", root)) == [
        home,
        home,
        f"{root}leaderboard/",
        f"{root}captains/",
        f"{root}about.html",
    ]


def test_unknown_active_raises():
    with pytest.raises(ValueError):
        render_site_nav("decklists", "")


@pytest.mark.parametrize(("page", "active"), [("about.html", "about"), ("index.html", "reports")])
def test_handwritten_page_embeds_helper_output(page, active):
    embedded = NAV_BLOCK.search((DOCS / page).read_text(encoding="utf-8")).group(0)
    assert embedded == render_site_nav(active, "")


@pytest.mark.parametrize("page", ["about.html", "index.html"])
def test_handwritten_page_inlines_shared_nav_css(page):
    shared = NAV_CSS.search((DOCS / "assets" / "galaxy-report.css").read_text(encoding="utf-8")).group(0)
    assert shared in (DOCS / page).read_text(encoding="utf-8")


def test_shared_css_has_focus_ring_and_accessible_tab_colour():
    css = NAV_CSS.search((DOCS / "assets" / "galaxy-report.css").read_text(encoding="utf-8")).group(0)
    assert ".site-tabs a:focus-visible { outline:2px solid var(--accent); outline-offset:-2px; }" in css
    assert "color:#838693" in css


def test_brand_reads_galaxy_stats():
    assert '<a href="../" class="site-brand">Galaxy Stats</a>' in render_site_nav("about", "../")


@pytest.mark.parametrize("page", ["about.html", "index.html"])
def test_handwritten_pages_have_no_brand_eyebrow(page):
    html = (DOCS / page).read_text(encoding="utf-8")
    assert "event-label" not in html
