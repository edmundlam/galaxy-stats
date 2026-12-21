"""Tests for post_stats.py — picking the numbers a monthly Reddit post quotes."""

from scripts.post_stats import archetype_reach, signature_picks


def _captain(name, n, signature, players=()):
    slug = name.lower().replace(" ", "_")
    return {"name": name, "slug": slug, "n": n, "signature": signature, "players": list(players)}


def _sig(card, freq, n, lift):
    return {"card": card, "freq": freq, "n": n, "lift": lift}


def test_signature_picks_orders_by_popularity_and_skips_small_or_weak_captains():
    analysis = {
        "captains": [
            _captain("Remi", 11, [_sig("Splatter", 11, 11, 5.4)]),
            _captain("Bing Wu", 29, [_sig("Comety", 17, 29, 9.0), _sig("Owlabaster", 27, 29, 3.8)]),
            _captain("Tiny", 2, [_sig("Anything", 2, 2, 50.0)]),
            _captain("Weak", 20, [_sig("Rare", 4, 20, 12.0), _sig("Common", 15, 20, 1.2)]),
        ]
    }
    picks = signature_picks(analysis, min_n=5)
    assert [(p["name"], p["url_slug"], [c["card"] for c in p["cards"]]) for p in picks] == [
        ("Bing Wu", "bing-wu", ["Owlabaster", "Comety"]),
        ("Weak", "weak", ["Common"]),
        ("Remi", "remi", ["Splatter"]),
    ]
    assert picks[0]["cards"][0] == {"card": "Owlabaster", "rate": 93, "lift": 3.8}


def test_signature_picks_allows_near_half_cards_with_high_lift():
    analysis = {"captains": [_captain("Mira", 29, [_sig("Calypso", 14, 29, 13.8), _sig("Meh", 14, 29, 4.0)])]}
    assert [c["card"] for c in signature_picks(analysis)[0]["cards"]] == ["Calypso"]


def test_archetype_reach_counts_decks_with_any_core_card():
    analysis = {
        "clusters": [{"label": "Paint", "core": [{"name": "Marigold"}, {"name": "Rocky"}], "situational": []}],
        "captains": [
            _captain("A", 2, [], [{"deck": ["Marigold", "X"]}, {"deck": ["Y"]}]),
            _captain("B", 2, [], [{"deck": ["Rocky", "Marigold"]}, {"deck": ["Z"]}]),
        ],
    }
    assert archetype_reach(analysis, "Paint") == 50.0
