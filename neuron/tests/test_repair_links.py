"""2026-12-20: `neuron manage --repair-links` removes dangling links only."""
import sqlite3

from neuron import db, manage
from neuron.models import Graph, Link, Node


def _graph(tmp_path):
    g = Graph()
    for kw in ("docker", "compose"):
        g.add_node(Node(keyword=kw, turn=1, topic="t", domain="d", sentiment="neutral", salience=3))
    mk = lambda s, t, **k: Link(source=s, target=t, link_type=k.pop("lt", "deepening"), weight="medium",
                                rationale="", created_turn=1, last_active_turn=1, **k)
    g.links += [mk("docker", "compose"), mk("docker", "ghost"),
                mk("docker", "python", lt="drift", target_context="studio/python")]
    path = tmp_path / "graph_ai.db"
    g.save_sqlite(str(path), context="ai")
    return path


def _links(path):
    c = sqlite3.connect(path)
    try:
        return sorted(r[0] for r in c.execute("SELECT target FROM links"))
    finally:
        c.close()


def test_a_drift_link_is_not_dangling(tmp_path, monkeypatch):
    path = _graph(tmp_path)
    monkeypatch.setattr(manage, "_graphs_dir", lambda: str(tmp_path))
    monkeypatch.setattr(manage, "_contexts", lambda: ["ai"])
    monkeypatch.setattr(db, "graphs_in_use", lambda d: [])
    assert manage.do_repair_links() == 0
    assert _links(path) == ["compose", "python"], "only the link to a missing node goes"


def test_its_own_reads_do_not_count_as_in_use(tmp_path, monkeypatch):
    """The in-use check runs once, before this process opens a graph: asked
    after the first read, its own handles made it refuse (found live 2026-12-20)."""
    path = _graph(tmp_path)
    monkeypatch.setattr(manage, "_graphs_dir", lambda: str(tmp_path))
    monkeypatch.setattr(manage, "_contexts", lambda: ["ai"])
    calls = []
    monkeypatch.setattr(db, "graphs_in_use", lambda d: calls.append(d) or [])
    assert manage.do_repair_links() == 0 and len(calls) == 1
    assert _links(path) == ["compose", "python"]


def test_it_refuses_to_delete_while_the_daemon_holds_the_graph(tmp_path, monkeypatch, capsys):
    path = _graph(tmp_path)
    monkeypatch.setattr(manage, "_graphs_dir", lambda: str(tmp_path))
    monkeypatch.setattr(manage, "_contexts", lambda: ["ai"])
    monkeypatch.setattr(db, "graphs_in_use", lambda d: ["graph_ai.db"])
    assert manage.do_repair_links() == 1
    assert "refused" in capsys.readouterr().err
    assert _links(path) == ["compose", "ghost", "python"]
