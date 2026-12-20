"""2026-12-20: every road to consolidate has the same protections."""
import json
import sqlite3

import pytest

import neuron.models as m
from neuron.models import Graph, Link, Node


def _vec(*on):
    v = [0.0] * m.VECTOR_DIM
    for i in on:
        v[i] = 1.0
    return v


def _node(g, kw, vec, salience=3):
    g.add_node(Node(keyword=kw, turn=1, topic="t", domain="d", sentiment="neutral", salience=salience))
    g.get_node(kw).vector = vec


def _link(s, t, weight="medium", co=0):
    return Link(source=s, target=t, link_type="deepening", weight=weight, rationale="", created_turn=1,
                last_active_turn=1, co_activation_count=co)


def test_a_chain_of_duplicates_ends_in_one_concept():
    g = Graph()
    for kw in ("migrazione", "migrations", "migration"):
        _node(g, kw, _vec(0))
    _node(g, "docker", _vec(1))
    g.consolidate()
    assert sorted(n.keyword for n in g.nodes) == ["docker", "migration"]
    assert g.get_node("migration").salience == 9
    assert g.consolidate() == []


def test_blocks_find_a_pair_far_apart():
    """The matrix pass works in blocks of 512 rows: a pair across two blocks is found once."""
    g = Graph()
    _node(g, "migration", _vec(0))
    for i in range(600):
        _node(g, f"filler-{i}", _vec(1 + i % 300, 301 + i // 300))
    _node(g, "migrazione", _vec(0))
    assert [(r["kept"], r["absorbed"]) for r in g.consolidate() if "kept" in r] == [("migration", "migrazione")]


def test_a_threshold_that_matches_most_of_the_graph_merges_nothing():
    g = Graph()
    for i in range(20):
        _node(g, "concept" + chr(97 + i), _vec(0))
    rep = g.consolidate()
    assert len(g.nodes) == 20 and rep[0]["refused_merge"] == 20
    assert not g._needs_diff_delete
    assert len(g.consolidate(max_merge_fraction=None)) == 19


def test_merged_links_keep_the_stronger_side():
    g = Graph()
    for kw, i in (("migration", 0), ("migrazione", 0), ("docker", 1)):
        _node(g, kw, _vec(i))
    g.add_link(_link("migration", "docker", "tangential", co=5))
    g.add_link(_link("migrazione", "docker", "strong", co=2))
    g.consolidate()
    assert [(lk.source, lk.weight, lk.co_activation_count) for lk in g.links] == [("migration", "strong", 5)]


def test_a_gone_concept_leaves_no_file_references(tmp_path):
    g = Graph()
    _node(g, "migration", _vec(0))
    _node(g, "migrazione", _vec(0))
    g.get_node("migrazione").references = [{"path": "/p/old.py", "project_id": "", "by": "x"}]
    path = str(tmp_path / "graph_x.db")
    g.save_sqlite(path, context="x")
    g.consolidate()
    g.save_sqlite(path, context="x")
    con = sqlite3.connect(path)
    try:
        assert con.execute("SELECT DISTINCT keyword FROM refs").fetchall() == [("migration",)]
    finally:
        con.close()


def test_a_vector_made_without_an_embedder_is_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "_embed_fn", None)
    g = Graph()
    _node(g, "alpha", _vec(0))
    _node(g, "gamma", [0.0] * m.VECTOR_DIM)
    path = str(tmp_path / "graph_x.db")
    for full in (False, True):
        if full:
            g.mark_full_rewrite()
        g.save_sqlite(path, context="x", force=True)
        con = sqlite3.connect(path)
        try:
            assert con.execute("SELECT keyword FROM node_vectors").fetchall() == [("alpha",)]
        finally:
            con.close()


@pytest.fixture
def store(tmp_path, monkeypatch):
    """A saved graph with one near-duplicate pair, served by the real tool."""
    pytest.importorskip("mcp")
    from neuron import db, server as S
    from neuron.registry import GraphRegistry
    g = Graph()
    for kw, i in (("migration", 0), ("migrazione", 0), ("docker", 1)):
        _node(g, kw, _vec(i))
    g.save_sqlite(str(tmp_path / "graph_ai.db"), context="ai")
    reg = GraphRegistry(str(tmp_path))
    monkeypatch.setattr(S, "_g", reg)
    monkeypatch.setattr("neuron.config.graphs_dir", lambda: str(tmp_path))
    monkeypatch.setattr(db, "graphs_in_use", lambda d: [])
    return tmp_path


def _copies(store):
    d = store / "_backups"
    return sorted(p.name for p in d.glob("graph_ai.pre-consolidate-*.db")) if d.exists() else []


def test_the_cli_takes_a_copy_and_an_empty_run_does_not_replace_it(store, capsys):
    from neuron.__main__ import _consolidate_cli
    assert _consolidate_cli(["--context", "ai"]) == 0
    assert "migrazione -> migration" in capsys.readouterr().out
    first = _copies(store)
    assert len(first) == 1
    con = sqlite3.connect(store / "_backups" / first[0])
    assert con.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 3      # the state before
    con.close()
    assert _consolidate_cli(["--context", "ai"]) == 0
    assert _copies(store) == first


def test_manage_takes_the_same_road(store):
    from neuron import manage
    assert manage.do_consolidate("ai") == 0 and len(_copies(store)) == 1


def test_no_copy_no_merge(store, monkeypatch, capsys):
    from neuron import server as S
    from neuron.__main__ import _consolidate_cli

    def broken(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(S._db, "snapshot", broken)
    assert _consolidate_cli(["--context", "ai"]) == 1
    assert "disk full" in capsys.readouterr().err
    assert S._g.get("ai").get_node("migrazione") is not None


def test_graphs_in_use_go_through_the_daemon(store, monkeypatch, capsys):
    cli = pytest.importorskip("gray_matter.cli")
    from neuron import db, server as S
    from neuron.__main__ import _consolidate_cli
    asked = []

    def send(msg, **k):
        asked.append(msg)
        return {"result": json.dumps({"merged": [], "dropped": [], "nodes": 3, "links": 0})}
    monkeypatch.setattr(db, "graphs_in_use", lambda d: ["graph_ai.db"])
    monkeypatch.setattr(cli, "_send_ipc", send)
    monkeypatch.setattr(S, "call_tool", lambda *a: pytest.fail("a second writer beside the daemon"))
    assert _consolidate_cli(["--context", "ai"]) == 0
    assert asked[0]["tool"] == "consolidate" and asked[0]["args"] == {"context": "ai", "merge": True, "drop_orphans": False}
    monkeypatch.setattr(cli, "_send_ipc", lambda msg, **k: {"error": "refused"})
    assert _consolidate_cli(["--context", "ai"]) == 1 and "does not answer" in capsys.readouterr().err
