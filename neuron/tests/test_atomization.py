"""Fact atomization, phase 1 (2026-12-12): measure/limit/surprise, comes_from,
no fallback to 'fact', measures that age, and the arc computed at read time."""

import asyncio

from neuron import server as S
from neuron.registry import GraphRegistry


def _setup(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "_g", GraphRegistry(graphs_dir=str(tmp_path)))
    monkeypatch.setattr(S, "TURSO_ENGINE", False)
    monkeypatch.setattr(S, "_loop_hint_sent", S._loop_hint_sent)
    S._turn_search_cache.clear()
    S._OUTDATED_CACHE.clear()
    monkeypatch.setattr(S, "_get_embedding", lambda text: [1.0, 0.0, 0.0])
    return S._g.get(), lambda tool, args: asyncio.run(S.call_tool(tool, args))[0].text


def _store(call, kind, text, link=None, **extra):
    call("store_turn", {"facts": [dict({"kind": kind, "text": text, "concepts": ["cache"], "link": link}, **extra)]})


def _id(g, kind):
    return next(i for i, f in g.facts.items() if f["kind"] == kind)


def test_new_kinds_are_stored_and_a_limit_keeps_its_level(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    _store(call, "measure", "Recall on 40 questions: 31 hits")
    _store(call, "surprise", "Expected a miss, got a hit: the cache was warm")
    _store(call, "limit", "When the graph passes 5000 facts: recall slows down", level="soft")
    assert sorted(f["kind"] for f in g.facts.values()) == ["limit", "measure", "surprise"]
    assert "level:soft" in g.facts[_id(g, "limit")]["concepts"]


def test_a_limit_without_level_an_unknown_kind_and_a_bare_procedure_are_dropped(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    notes = []
    kept = S._parse_facts({"facts": [
        {"kind": "limit", "text": "When full: stops", "concepts": ["cache"]},
        {"kind": "limit", "text": "When full: stops", "concepts": ["cache"], "level": "medium"},
        {"kind": "detail", "text": "Some detail", "concepts": ["cache"]},
        {"kind": "procedure", "text": "When x: do y", "concepts": ["cache"]},
        {"kind": "fact", "text": "Kept", "concepts": ["cache"]}]}, notes)
    assert [f["text"] for f in kept] == ["Kept"], notes
    text = " ".join(notes)
    assert "without a valid `level`" in text and "kind 'detail': unknown" in text and "without evidence" in text, notes


def test_a_turn_whose_facts_are_all_dropped_says_why(tmp_path, monkeypatch):
    """It answered "no usable keywords", which the model cannot act on (2026-12-15)."""
    g, call = _setup(tmp_path, monkeypatch)
    for fact, why in (({"kind": "detail"}, "kind 'detail': unknown"), ({"kind": "limit"}, "without a valid `level`"),
                      ({"kind": "procedure"}, "without evidence")):
        out = call("store_turn", {"facts": [dict(fact, text="When the cache is full: stop", concepts=["cache"])]})
        assert "Nothing saved" in out and why in out and "keywords" not in out, out
    assert not g.facts and g.turn_count == 0
    assert "no usable keywords" in call("store_turn", {"keywords": ["./x/y.py"]})      # its own case stays


def test_comes_from_is_stored_and_measures_age_like_progress(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    _store(call, "idea", "Try a bigger cache")
    idea = _id(g, "idea")
    _store(call, "progress", "Bigger cache applied", link={"type": "comes_from", "to": idea})
    prog = _id(g, "progress")
    assert (prog, idea, "comes_from") in g.fact_links
    for n in range(4):
        _store(call, "measure", f"Recall on set {n}: {n} hits")
    ms = sorted((i for i, f in g.facts.items() if f["kind"] == "measure"), key=lambda i: g.facts[i]["turn"])
    old = S._outdated(g)
    assert old == {ms[0]}      # only the first has 3 newer measures
    assert prog not in old     # newer measures do not age a progress


def _chain(call, g, check_kind):
    _store(call, "idea", "Try a bigger cache")
    idea = _id(g, "idea")
    _store(call, "progress", "Bigger cache applied", link={"type": "comes_from", "to": idea})
    prog = _id(g, "progress")
    if check_kind:
        _store(call, check_kind, "Recall on 40 questions: 31 hits", link={"type": "comes_from", "to": prog})
    return idea, prog


def test_a_complete_arc_shows_in_the_recall_and_notes_the_completion(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    idea, prog = _chain(call, g, "measure")
    meas = _id(g, "measure")
    out = call("store_turn", {"facts": [{"kind": "decision", "text": "Keep the bigger cache", "concepts": ["cache"],
                                         "link": {"type": "comes_from", "to": meas}}]})
    dec = _id(g, "decision")
    assert f"arc complete for #{dec}" in out, out
    rec = call("pre_turn", {"topic": "cache"})
    line = next(l for l in rec.splitlines() if "[decision]" in l)
    assert f"arc: idea #{idea}, progress #{prog}, measure #{meas}" in line, line


def test_an_arc_without_a_check_is_not_shown(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    _idea, prog = _chain(call, g, None)
    out = call("store_turn", {"facts": [{"kind": "decision", "text": "Keep the bigger cache", "concepts": ["cache"],
                                         "link": {"type": "comes_from", "to": prog}}]})
    assert "arc complete" not in out, out
    rec = call("pre_turn", {"topic": "cache"})
    assert "[decision] Keep the bigger cache" in rec and "arc:" not in rec, rec     # shown, not a failed call


def test_an_arc_follows_only_active_facts_and_comes_from_links(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    _chain(call, g, "measure")
    meas = _id(g, "measure")
    _store(call, "fix", "Purge retried for thirty seconds", link={"type": "disputes", "to": meas})
    _store(call, "decision", "Keep the bigger cache", link={"type": "comes_from", "to": meas})
    fix, dec = g.facts[_id(g, "fix")], g.facts[_id(g, "decision")]
    assert (fix["id"], meas, "disputes") in g.fact_links and S._arc(g, fix) == ""
    assert "measure" in S._arc(g, dec)
    assert g.retire_fact(meas) and S._arc(g, dec) == ""


def test_a_measure_is_not_aged_by_measures_sharing_one_generic_concept(tmp_path, monkeypatch):
    g, call = _setup(tmp_path, monkeypatch)
    _store(call, "measure", "Recall with granite on set A: 31 hits", concepts=["recall", "granite"])
    first = _id(g, "measure")
    for n in range(3):
        _store(call, "measure", f"Latency on run {n}: {n} ms", concepts=["recall", "latency"])
    assert first not in S._outdated(g)      # only 'recall' is shared
    for n in range(3):
        _store(call, "measure", f"Recall with granite on set B{n}: {n} hits", concepts=["recall", "granite"])
    assert first in S._outdated(g)
