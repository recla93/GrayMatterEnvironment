"""Recalled facts arrive whole or in a short form with their id, never cut (2026-12-15).

Until then pre_turn cut its context at max_tokens*4 characters, in the middle of a fact: 216 of 557
real recalls since 1/12 ended with a fact without its #id, which cannot be opened or counted."""

import asyncio
import re

import pytest

from neuron import models as M
from neuron import server as S
from neuron.registry import GraphRegistry

LONG = "The worker keeps the embedding model warm between calls so that the first message does not pay the load " * 4


@pytest.fixture
def recall(tmp_path, monkeypatch):
    monkeypatch.setattr(S, "_g", GraphRegistry(graphs_dir=str(tmp_path)))
    monkeypatch.setattr(S, "TURSO_ENGINE", False)
    monkeypatch.setattr(S, "_loop_hint_sent", S._loop_hint_sent)
    S._turn_search_cache.clear()
    S._OUTDATED_CACHE.clear()
    monkeypatch.setattr(S, "_get_embedding", lambda text: [1.0, 0.0, 0.0])
    g = S._g.get()

    def run(facts, max_tokens, **extra):
        ids = [g.add_fact(k, t, ["worker"], gist=gist)["id"] for k, t, gist in facts]
        out = asyncio.run(S.call_tool("pre_turn", {"topic": "worker", "max_tokens": max_tokens, **extra}))[0].text
        line = next((l for l in out.splitlines() if "facts: " in l), "")
        return ids, line.split("facts: ", 1)[-1], out
    return run


def _records(text):
    return [r for r in re.split(r" \| (?=\[|links:|nodes:|files:)", text) if r.startswith("[")]


def test_an_opening_message_gets_the_state_and_no_recalled_fact(recall, monkeypatch):
    """Nothing to compare the first message with (the user, 2026-12-15). Where the work stopped still comes,
    and the next message gets the facts."""
    facts = [("decision", "Keep the worker warm.", ""), ("progress", "Worker restarted, tests next.", "")]
    _ids, text, out = recall(facts, 265, profile=True, _opening=True)
    assert "last: " in out and "Worker restarted" in out and "facts: " not in out and "already seen" not in out, out
    _ids, text, out = recall(facts, 265)
    assert "Keep the worker warm" in text, out


@pytest.mark.parametrize("max_tokens", [50, 100, 150, 200, 262, 400])
def test_no_record_arrives_without_its_id(recall, max_tokens):
    _ids, text, _ = recall([("decision", "Keep the worker. " + LONG, ""), ("fix", "Lock on purge. " + LONG, ""),
                            ("fact", "Pipe per server. " + LONG, "")], max_tokens)
    recs = _records(text)
    assert recs, text
    assert all(re.search(r"#[0-9a-f]{8}( \([\d/]+\))?$", r.strip()) for r in recs), recs
    assert len(" | ".join(recs)) <= max_tokens * 4


@pytest.mark.parametrize("kind, short", [("decision", True), ("procedure", False)])
def test_a_fact_seen_long_ago_comes_back_short(recall, kind, short):
    """2026-12-16: far back in the context, a short line with its id refreshes it. A procedure stays whole."""
    (fid,), text, _ = recall([(kind, "When the worker dies, restart it. " + LONG, "")], 600)
    assert LONG.strip() in text
    out = asyncio.run(S.call_tool("pre_turn", {"topic": "worker", "max_tokens": 600, "_brief": [fid]}))[0].text
    assert "When the worker dies" in out and f"#{fid}" in out and (LONG.strip() not in out) is short, out


def test_the_best_fact_is_whole_and_the_others_say_there_is_more(recall):
    _ids, text, _ = recall([("decision", "Keep the worker. " + LONG, ""), ("fix", "Lock on purge. " + LONG, ""),
                            ("fact", "Pipe per server. " + LONG, "")], 200)
    recs = _records(text)
    assert len(recs) == 3, recs
    assert " + (" not in recs[0] and len(recs[0]) > 400, recs[0]
    assert all(" + (worker) #" in r for r in recs[1:]), recs


def test_a_short_form_can_be_opened(recall):
    ids, text, _ = recall([("decision", "Keep the worker. " + LONG, ""), ("fix", "Lock on purge. " + LONG, "")], 180)
    short = next(r for r in _records(text) if " + (" in r)
    fid = re.search(r"#([0-9a-f]{8})", short).group(1)
    full = asyncio.run(S.call_tool("pre_turn", {"topic": "#" + fid}))[0].text
    assert fid in ids and LONG.strip() in full


def test_a_procedure_is_whole_or_absent(recall):
    proc = "When the worker hangs: " + "stop it, wait, start it again, then check the log. " * 8
    for mt in (60, 100, 150, 262):
        _ids, text, _ = recall([("procedure", proc, "")], mt)
        assert (proc.strip() in text) or "[procedure]" not in text, (mt, text)


def test_with_room_the_graph_lines_still_follow(recall):
    recall([], 200)
    for text, cs in (("Keep the worker.", ["worker", "pipe"]), ("Retry the purge.", ["worker", "purge"])):
        asyncio.run(S.call_tool("store_turn", {"facts": [{"kind": "decision", "text": text, "concepts": cs}]}))
    wide, tight = (asyncio.run(S.call_tool("pre_turn", {"topic": "worker", "max_tokens": mt}))[0].text for mt in (400, 30))
    assert "[decision] Keep the worker. (worker)" in wide and "nodes:" in wide, wide
    assert "[decision]" in tight and "nodes:" not in tight, tight      # no room: the facts stay, the graph goes


def test_pack_gives_the_room_to_the_best_first():
    a, b, c = ("A" * 300, "a" * 50), ("B" * 300, "b" * 50), ("C" * 60, "C" * 60)
    assert M.pack([a, b, c], 10_000) == [a[0], b[0], c[0]]
    assert M.pack([a, b, c], 430) == [a[0], b[1], c[0]]
    assert M.pack([a, b], 360) == [a[0], b[1]]             # the best one whole first
    proc = ("P" * 300, "P" * 300)                          # no short form: the best one makes room for it
    assert M.pack([a, proc], 400) == [a[1], proc[0]]
    assert M.pack([a, proc], 290) == [a[1]]
    assert M.pack([a, b, c], 120) == [a[1], b[1]]
    assert M.pack([a], 40) == [] and M.pack([], 100) == []


def test_the_short_form():
    f = lambda kind, text, gist="": {"kind": kind, "text": text, "gist": gist}
    assert M.fact_short(f("fix", "Short enough.")) == "Short enough."
    assert M.fact_short(f("fix", LONG, "the gist")) == "the gist +"
    s = M.fact_short(f("fix", LONG))
    assert s.endswith(" +") and len(s) <= M.SHORT_MAX_CHARS + 2 and LONG.startswith(s[:-2]) and LONG[len(s) - 2] == " "
    assert M.fact_short(f("procedure", LONG, "the gist")) == LONG
