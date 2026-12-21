#!/usr/bin/env python3
"""Print the numbers a monthly Reddit post quotes, for the reddit-post skill.

Reads etl/dist/events/<event-id>/analysis.json (and the previous event's, when
given) and prints a markdown brief: headline counts, top cards and captains,
signature-card picks in the post's sentence format, archetype shares with
month-over-month change, and each top captain's archetype mix.

Usage: uv run scripts/post_stats.py 2026-12 [--prev 2026-11]
"""

import argparse
import json
from collections import Counter
from pathlib import Path

EVENTS_DIR = Path(__file__).resolve().parent.parent / "dist" / "events"
SITE = "https://www.galaxy-stats.com"


def _qualifies(rate: float, lift: float, n: int) -> bool:
    return (rate >= 50 and lift >= 3) or (n >= 10 and rate >= 50) or (rate >= 47 and lift >= 8)


def signature_picks(analysis: dict, min_n: int = 5, limit: int = 5, per_captain: int = 2) -> list[dict]:
    """Captains (most-played first) with their top signature cards by play rate."""
    picks = []
    for captain in sorted(analysis["captains"], key=lambda c: -c["n"]):
        if captain["n"] < min_n:
            continue
        cards = [
            {"card": s["card"], "rate": round(100 * s["freq"] / s["n"]), "lift": s["lift"]}
            for s in captain["signature"]
            if _qualifies(100 * s["freq"] / s["n"], s["lift"], captain["n"])
        ]
        if cards:
            cards.sort(key=lambda c: -c["rate"])
            picks.append(
                {"name": captain["name"], "url_slug": captain["slug"].replace("_", "-"), "cards": cards[:per_captain]}
            )
    return picks[:limit]


def archetype_reach(analysis: dict, label: str) -> float:
    """Percent of decks holding at least one core card of the archetype."""
    cluster = next(c for c in analysis["clusters"] if c["label"] == label)
    core = {c["name"] for c in cluster.get("core", [])}
    decks = [p["deck"] for c in analysis["captains"] for p in c["players"]]
    return round(100 * sum(1 for d in decks if core & set(d)) / len(decks), 1)


def _link(name: str, slug: str) -> str:
    return f"[{name}]({SITE}/captains/{slug.replace('_', '-')}/)"


def brief(cur: dict, prev: dict | None, earlier_captains: set[str] = frozenset()) -> str:
    out = [
        f"# {cur['event']['name']}: {cur['total_players']} players, {len(cur['captains'])} captains",
        "",
        "## Top cards",
    ]
    out += [f"{i}. {c['name']}, {c['pct']:.1f}%" for i, c in enumerate(cur["top_cards"][:3], 1)]
    out += ["", "## Most-played captains"]
    top_captains = enumerate(cur["top_captains"][:3], 1)
    out += [f"{i}. {_link(c['name'], c['slug'])}, {c['freq']} players" for i, c in top_captains]
    out += ["", "## Signature picks"]
    for p in signature_picks(cur):
        parts = [f"{c['card']} in {c['rate']}% (lift {c['lift']:.1f}×)" for c in p["cards"]]
        out.append(f"- {_link(p['name'], p['url_slug'])} plays {' and '.join(parts)}.")
    prev_share = {a["name"]: a["pct"] for a in prev["top_archetypes"]} if prev else {}
    out += ["", "## Archetype share of winning decks (previous event in brackets)"]
    for a in cur["top_archetypes"]:
        out.append(f"- {a['name']}: {a['pct']:.1f}% [{prev_share.get(a['name'], 0):.1f}%]")
    top = cur["top_archetypes"][0]["name"]
    out.append(f"- Decks with at least one core {top} card: {archetype_reach(cur, top)}%")
    out += ["", "## Archetype mix of the top captains"]
    by_name = {c["name"]: c for c in cur["captains"]}
    for c in cur["top_captains"][:5]:
        mix = Counter(p["archetype"] for p in by_name[c["name"]]["players"]).most_common()
        out.append(f"- {c['name']} ({c['freq']}): " + ", ".join(f"{k} {v}" for k, v in mix))
    debut = sorted(c["name"] for c in cur["captains"] if c["name"] not in earlier_captains)
    out += ["", "## Captains winning for the first time in any event"]
    out += [f"- {_link(name, by_name[name]['slug'])}, {by_name[name]['n']} players" for name in debut] or ["none"]
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the stats brief for a monthly Reddit post")
    parser.add_argument("event_id")
    parser.add_argument("--prev", help="Previous event id, for month-over-month comparisons")
    args = parser.parse_args()
    load = lambda eid: json.loads((EVENTS_DIR / eid / "analysis.json").read_text(encoding="utf-8"))  # noqa: E731
    earlier = {
        c["name"]
        for d in EVENTS_DIR.iterdir()
        if d.name < args.event_id and (d / "analysis.json").exists()
        for c in load(d.name)["captains"]
    }
    print(brief(load(args.event_id), load(args.prev) if args.prev else None, earlier))


if __name__ == "__main__":
    main()
