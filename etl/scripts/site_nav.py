"""Shared site-level navigation bar, rendered once here so every non-report page uses identical markup."""

TABS = (
    ("reports", "Reports", ""),
    ("leaderboard", "Leaderboard", "leaderboard/"),
    ("captains", "Captains", "captains/"),
    ("about", "About", "about.html"),
)


def render_site_nav(active: str, root: str) -> str:
    """Return the site bar; `root` is the relative path from the page to docs/ ("", "../", "../../")."""
    if active not in {key for key, _, _ in TABS}:
        raise ValueError(f"unknown site nav tab: {active!r}")
    home = root or "./"
    links = []
    for key, label, path in TABS:
        href = home if key == "reports" else f"{root}{path}"
        current = ' class="active" aria-current="page"' if key == active else ""
        links.append(f'    <a href="{href}"{current}>{label}</a>')
    return (
        '<nav aria-label="Site" class="site-nav">\n'
        f'  <a href="{home}" class="site-brand">Once Upon A Galaxy · Meta</a>\n'
        '  <div class="site-tabs">\n' + "\n".join(links) + "\n  </div>\n</nav>"
    )
