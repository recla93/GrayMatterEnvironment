"""The recall set (neuron/bench/recall.json) stays measurable as it is edited.

A broken reference or two facts sharing a signature would not fail the bench:
it would quietly count the wrong thing.
"""
import json
import pathlib

SET = pathlib.Path(__file__).resolve().parents[1] / "bench" / "recall.json"
KINDS = {"progress", "decision", "fix", "fact", "idea", "user", "habit", "procedure"}   # ADR-015 D3
SIG = 40   # bench/run.py SIG


def test_the_recall_set_is_consistent():
    data = json.loads(SET.read_text(encoding="utf-8"))
    facts = {f["id"]: f for f in data["facts"]}
    assert len(facts) == len(data["facts"]), "duplicate fact id"
    assert {f["kind"] for f in facts.values()} <= KINDS
    sigs = [f["text"][:SIG] for f in facts.values()]
    assert len(set(sigs)) == len(sigs), "two facts share a signature"
    for f in facts.values():
        assert 1 <= len(f["concepts"]) <= 5, f["id"]
        assert len(f["text"]) <= 400, f["id"]
    ids = [m["id"] for m in data["messages"] + data["off_topic"]]
    assert len(set(ids)) == len(ids), "duplicate message id"
    for m in data["messages"]:
        assert m["expect"] and set(m["expect"]) <= facts.keys(), m["id"]


def test_the_mock_set_stays_severe():
    """recall_mock.json: every message is tempted by facts on the same component, and no project is alone."""
    data = json.loads((SET.parent / "recall_mock.json").read_text(encoding="utf-8"))
    facts = {f["id"]: f for f in data["facts"]}
    assert len(facts) == len(data["facts"]) and len({f["text"][:SIG] for f in facts.values()}) == len(facts)
    assert len({f["context"] for f in facts.values()}) >= 8 and len(data["quiet"]) >= len(data["messages"]) / 2
    for m in data["messages"]:
        exp, tempt = set(m["expect"]), set(m["tempt"])
        assert exp and len(tempt) >= 3 and not exp & tempt and exp | tempt <= facts.keys(), m["id"]
        assert {facts[i]["context"] for i in exp | tempt} == {m["context"]}, m["id"]
        need = {c.lower() for i in exp for c in facts[i]["concepts"]}
        assert sum(bool(need & {c.lower() for c in facts[i]["concepts"]}) for i in tempt) >= 2, m["id"]
