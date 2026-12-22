"""Tests for the copy-decklist feature: export builder (JS) + name->cid inversion (Python)."""

import json
import subprocess
from pathlib import Path

import pytest

from scripts.render_captains import build_card_cids, deck_used_slugs

REPO = Path(__file__).resolve().parents[2]
JS = REPO / "docs" / "assets" / "copy-deck.js"
CAPTAINS_JS = REPO / "docs" / "assets" / "captains.js"

GOLDEN = """Once Upon a Galaxy - Galaxy Stats Decklist
4052-4036-4014-4005-4043-4039-4011-4049-2159-4048-4001-2006-4029
Captain: Bing Wu
Antiquitoy
Happy Little Painter
Blue Paintkin
The Mad Splatter
Yellow Paintkin
Mana Potion
Varnish
Crystal
Owlabaster
Selphiea
Cotton Candy Dandy
Rocky, the Roller"""

DOM_STUB = """
const listeners = {};
const document = {
  currentScript: { dataset: { page: 'report' } },
  addEventListener(type, fn) { (listeners[type] ??= []).push(fn); },
};
"""

CAPTURE_STUB = """
const navigator = { clipboard: { writeText: () => Promise.resolve() } };
const window = {};
const registrations = [];
const document = {
  currentScript: { dataset: { page: 'report' } },
  addEventListener(type, fn, opts) { registrations.push({ fn, capture: opts === true || !!opts?.capture }); },
};
"""


def run_builder(captain, cards, cids) -> dict:
    """Load copy-deck.js in node with DOM stubs, call buildDeckExport, return its result."""
    setup = (
        DOM_STUB
        + f"const result = buildDeckExport({json.dumps(captain)}, {json.dumps(cards)}, {json.dumps(cids)});\n"
        + "console.log(JSON.stringify(result));\n"
    )
    result = subprocess.run(["node", "-e", setup + JS.read_text()], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def test_golden_fixture_is_byte_exact():
    """The spec's in-game-verified decklist must come out byte-exact."""
    cards = GOLDEN.splitlines()[3:]
    cids = [int(x) for x in GOLDEN.splitlines()[1].split("-")]
    assert run_builder("Bing Wu", cards, cids) == {"text": GOLDEN, "missing": []}


def test_punctuation_names_survive():
    cards = ["Maverick & Icewing", "Rocky, the Roller", "Al-mi'raj"]
    out = run_builder("Hannibal", cards, [1, 2, 3, 4])["text"]
    for name in cards:
        assert name in out


def test_short_and_long_decks_emit_whatever_they_contain():
    one = run_builder("Cap", ["X"], [1, 2])["text"].splitlines()
    assert one == ["Once Upon a Galaxy - Galaxy Stats Decklist", "1-2", "Captain: Cap", "X"]
    many = run_builder("Cap", [f"C{i}" for i in range(15)], list(range(1, 17)))["text"].splitlines()
    assert len(many) == 18
    assert many[-1] == "C14"


def test_missing_cid_drops_id_line_and_reports_missing_names():
    out = run_builder("Cap", ["A", "B", "C"], [10, None, 30])
    assert out["text"] == "Once Upon a Galaxy - Galaxy Stats Decklist\nCaptain: Cap\nA\nB\nC"
    assert out["missing"] == ["B"]


def test_null_cids_go_names_only():
    out = run_builder("Cap", ["A", "B"], None)
    assert out["text"] == "Once Upon a Galaxy - Galaxy Stats Decklist\nCaptain: Cap\nA\nB"
    assert out["missing"] == ["A", "B"]


def test_collision_drops_ambiguous_name():
    """A display name mapping to two used slugs is dropped — never guess a cid."""
    cards = {
        "char_a": {"name": "Beanie Baby", "cid": 1036},
        "token_a": {"name": "Beanie Baby", "cid": 908},
        "solo": {"name": "Solo Card", "cid": 7},
    }
    assert build_card_cids(cards, {"char_a", "token_a", "solo"}) == {"Solo Card": 7}


def test_deck_used_variant_resolves_unique_name():
    cards = {
        "char_a": {"name": "Beanie Baby", "cid": 1036},
        "token_a": {"name": "Beanie Baby", "cid": 908},
    }
    assert build_card_cids(cards, {"char_a"}) == {"Beanie Baby": 1036}


def test_entries_without_cid_are_skipped():
    assert build_card_cids({"old": {"name": "Old Card"}}, {"old"}) == {}


def test_deck_used_slugs_collects_across_events(tmp_path):
    for event_id, decks in [("2026-01", [["a", "b"], ["c"]]), ("2026-02", [["b"]])]:
        event_dir = tmp_path / event_id
        event_dir.mkdir()
        (event_dir / "event.json").write_text(json.dumps({"players": [{"deck": d} for d in decks]}))
    assert deck_used_slugs(tmp_path) == {"a", "b", "c"}


def test_copy_click_stops_propagation_before_ancestor_handlers():
    """Report deck rows carry inline onclick on the header, which fires during bubble —
    before any document-level bubble listener. The copy handler must register in
    capture phase to stop the event before the ancestor toggles the row."""
    sim = """
let prevented = false;
let stopped = false;
const row = { querySelectorAll: (sel) => [{ textContent: 'Card A' }] };
const btn = {
  dataset: { captain: 'Cap', cids: '1-2' },
  closest: (sel) => sel === 'button.copy-deck' ? btn : row,
  innerHTML: '<svg/>',
  setAttribute() {},
  removeAttribute() {},
};
const e = {
  target: btn,
  preventDefault: () => { prevented = true; },
  stopPropagation: () => { stopped = true; },
};
const capture = registrations.filter((r) => r.capture);
const bubble = registrations.filter((r) => !r.capture);
// dispatch order for a click inside .player-row-header: document capture →
// target → ancestor inline onclick (bubble) → document bubble
capture[0].fn(e);
const ancestorFired = !stopped;
console.log(JSON.stringify({
  captureListeners: capture.length,
  prevented,
  ancestorFired,
  bubbleListeners: bubble.length,
}));
"""
    script = CAPTURE_STUB + JS.read_text() + sim
    result = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert result["captureListeners"] == 1
    assert result["bubbleListeners"] == 0, "a bubble-phase registration runs after the ancestor onclick"
    assert result["prevented"], "preventDefault must cancel the <summary> toggle on captain pages"
    assert not result["ancestorFired"], "inline onclick on the header must never fire"


def click_copy(clipboard_ok: bool, cids: str | None) -> list[dict]:
    """Click a copy-deck button in node and return the umami events it tracked."""
    cids_field = f", cids: {json.dumps(cids)}" if cids else ""
    clipboard = "Promise.resolve()" if clipboard_ok else "Promise.reject(new Error('denied'))"
    sim = f"""
const tracked = [];
window.umami = {{ track: (name, props) => tracked.push({{ name, props }}) }};
navigator.clipboard.writeText = () => {clipboard};
document.execCommand = () => false;
document.body = {{ appendChild() {{}} }};
document.createElement = () => ({{ setAttribute() {{}}, style: {{}}, select() {{}}, remove() {{}} }});
const row = {{ querySelectorAll: () => [{{ textContent: 'Card A' }}] }};
const btn = {{
  dataset: {{ captain: 'Cap'{cids_field} }},
  closest: (sel) => sel === 'button.copy-deck' ? btn : row,
  innerHTML: '', setAttribute() {{}}, removeAttribute() {{}},
}};
registrations.find((r) => r.capture).fn({{ target: btn, preventDefault() {{}}, stopPropagation() {{}} }});
setTimeout(() => console.log(JSON.stringify(tracked)), 0);
"""
    script = CAPTURE_STUB + JS.read_text() + sim
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_deck_copy_with_all_ids_tracks_ids_true():
    assert click_copy(True, "1-2") == [
        {"name": "deck-copy", "props": {"page": "report", "captain": "Cap", "ids": True}}
    ]


def test_deck_copy_without_ids_tracks_ids_false():
    assert click_copy(True, None) == [
        {"name": "deck-copy", "props": {"page": "report", "captain": "Cap", "ids": False}}
    ]


def month_filter_events(steps: str, months: int = 5) -> dict:
    """Load captains.js in node, wire a month filter of `months` chips, run `steps`, return renders + tracked events."""
    sim = f"""
const tracked = [], timers = new Map();
let nextTimer = 1, renders = 0;
const pageListeners = {{}};
const window = {{ umami: {{ track: (name, props) => tracked.push({{ name, props }}) }},
                 addEventListener: (type, fn) => {{ pageListeners[type] = fn; }} }};
globalThis.setTimeout = (fn) => {{ timers.set(nextTimer, fn); return nextTimer++; }};
globalThis.clearTimeout = (id) => timers.delete(id);
const settle = () => {{ [...timers.values()].forEach((fn) => fn()); timers.clear(); }};
const chips = Array.from({{ length: {months} }}, (_, i) => {{
  const handlers = {{}};
  return {{ checked: true, dataset: {{ month: 'm' + (i + 1) }}, handlers,
            addEventListener: (_t, fn) => {{ handlers.change = fn; }} }};
}});
const presets = ['1', '3', 'all'].map((preset) => {{
  const btn = {{ dataset: {{ preset }}, addEventListener: (_t, fn) => {{ btn.click = fn; }} }};
  return btn;
}});
const filter = {{
  querySelectorAll: (sel) => sel === 'input' ? chips : presets,
}};
const document = {{
  getElementById: (id) => id === 'month-filter' ? filter : null,
  querySelectorAll: () => [],
  visibilityState: 'visible',
  addEventListener: (type, fn) => {{ pageListeners[type] = fn; }},
}};
"""
    script = (
        sim
        + CAPTAINS_JS.read_text()
        + f"""
wireMonthFilter(() => renders++);
const clickChip = (i) => {{ chips[i].checked = !chips[i].checked; chips[i].handlers.change(); }};
const clickPreset = (name) => presets.find((p) => p.dataset.preset === name).click();
{steps}
console.log(JSON.stringify({{ renders, tracked }}));
"""
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_rapid_chip_clicks_render_each_time_but_track_once_with_settled_months():
    out = month_filter_events("clickChip(0); clickChip(1); clickChip(2); settle();")
    assert out["renders"] == 3
    assert out["tracked"] == [{"name": "month-filter", "props": {"months": "m4,m5", "via": "chip"}}]


def test_preset_latest_checks_only_newest_chip():
    out = month_filter_events("clickPreset('1'); settle();")
    assert out["tracked"] == [{"name": "month-filter", "props": {"months": "m5", "via": "preset"}}]


def test_preset_last_three_checks_newest_three():
    out = month_filter_events("clickPreset('3'); settle();")
    assert out["tracked"][0]["props"]["months"] == "m3,m4,m5"


def test_preset_last_three_with_two_chips_checks_both():
    out = month_filter_events("clickChip(0); clickPreset('3'); settle();", months=2)
    assert out["tracked"][0]["props"]["months"] == "m1,m2"


def test_preset_all_checks_every_chip():
    out = month_filter_events("clickPreset('1'); clickPreset('all'); settle();")
    assert out["tracked"][0]["props"] == {"months": "m1,m2,m3,m4,m5", "via": "preset"}


def test_via_reports_source_of_last_change():
    out = month_filter_events("clickPreset('1'); clickChip(0); settle();")
    assert out["tracked"][0]["props"]["via"] == "chip"


def test_pagehide_flushes_pending_month_filter_event_once():
    out = month_filter_events("clickPreset('1'); pageListeners.pagehide(); settle();")
    assert out["tracked"] == [{"name": "month-filter", "props": {"months": "m5", "via": "preset"}}]


def test_hidden_visibility_flushes_pending_month_filter_event():
    out = month_filter_events(
        "clickPreset('3'); document.visibilityState = 'hidden'; pageListeners.visibilitychange(); settle();"
    )
    assert [e["props"]["months"] for e in out["tracked"]] == ["m3,m4,m5"]


def test_visible_visibility_change_does_not_flush():
    out = month_filter_events("clickPreset('3'); pageListeners.visibilitychange();")
    assert out["tracked"] == []


def test_pagehide_with_nothing_pending_tracks_nothing():
    out = month_filter_events("pageListeners.pagehide();")
    assert out["tracked"] == []


def test_pagehide_after_settled_event_does_not_repeat_it():
    out = month_filter_events("clickPreset('1'); settle(); pageListeners.pagehide();")
    assert len(out["tracked"]) == 1


def captain_copy_events(clipboard_ok: bool, action: str) -> list[dict]:
    """Load copy-deck.js + captains.js on a captain page stub, run `action`, return tracked umami events."""
    clipboard = "Promise.resolve()" if clipboard_ok else "Promise.reject(new Error('denied'))"
    sim = f"""
const tracked = [];
const window = {{ umami: {{ track: (name, props) => tracked.push({{ name, props }}) }},
                 addEventListener() {{}} }};
const navigator = {{ clipboard: {{ writeText: () => {clipboard} }} }};
const payload = {{ name: 'Cap', months: [], cardCids: {{ Cap: '1' }} }};
const stubEl = {{ rows: [], dataset: {{}}, classList: {{ add() {{}}, remove() {{}}, toggle() {{}} }}, style: {{}},
                  appendChild() {{}}, append() {{}}, setAttribute() {{}}, select() {{}}, remove() {{}},
                  addEventListener() {{}}, querySelector: () => null }};
const document = {{
  currentScript: {{ dataset: {{ page: 'captain' }} }},
  getElementById: (id) => id === 'captain-data' ? {{ textContent: JSON.stringify(payload) }}
    : id === 'month-filter' ? {{ querySelectorAll: () => [] }} : null,
  querySelector: () => stubEl,
  querySelectorAll: () => [],
  createElement: () => ({{ ...stubEl }}),
  body: {{ appendChild() {{}} }},
  execCommand: () => false,
  addEventListener() {{}},
}};
"""
    script = (
        sim
        + JS.read_text()
        + CAPTAINS_JS.read_text()
        + f"""
{action}
setTimeout(() => console.log(JSON.stringify(tracked)), 0);
"""
    )
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_copy_top_12_tracks_captain_page_and_ids():
    assert captain_copy_events(True, "copyTop12();") == [
        {"name": "copy-top-12", "props": {"captain": "Cap", "page": "captain", "ids": True}}
    ]


def test_captain_page_copy_failure_tracks_source():
    assert captain_copy_events(False, "copyTop12();") == [
        {"name": "deck-copy-fail", "props": {"captain": "Cap", "page": "captain", "source": "copy-top-12"}}
    ]


def test_report_copy_failure_tracks_source():
    assert click_copy(False, "1-2") == [
        {"name": "deck-copy-fail", "props": {"page": "report", "captain": "Cap", "source": "deck-copy"}}
    ]


@pytest.fixture(autouse=True)
def require_node():
    subprocess.run(["node", "--version"], capture_output=True, check=True)
