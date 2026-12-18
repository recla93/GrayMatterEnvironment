"""A read that fails is not an empty memory (2026-12-18). The facts' read error was a
debug line: the session went on with no facts, and nobody knew."""
import sqlite3

import pytest

from neuron import models
from neuron.models import Graph
from neuron.registry import GraphRegistry


def _store(path) -> None:
    g = Graph()
    g.add_fact("decision", "The gate runs before every push.", ["gate"], 1)
    g.save_sqlite(str(path), context="ai", force=True)


def test_only_a_missing_table_reads_as_empty():
    con = sqlite3.connect(":memory:")
    assert models._rows(con, "SELECT * FROM nowhere") == ()
    assert models._rows(con, "SELECT * FROM nowhere", missing=None) is None
    con.execute("CREATE TABLE here (a)")
    with pytest.raises(sqlite3.Error):
        models._rows(con, "SELECT b FROM here")


def test_facts_that_cannot_be_read_are_an_error(tmp_path, monkeypatch):
    _store(tmp_path / "graph_ai.db")
    real = models._rows

    def locked(conn, sql, args=(), missing=()):
        if "FROM facts" in sql:
            raise sqlite3.OperationalError("database is locked")
        return real(conn, sql, args, missing)
    monkeypatch.setattr(models, "_rows", locked)
    with pytest.raises(sqlite3.OperationalError):
        Graph().load_sqlite(str(tmp_path / "graph_ai.db"), context="ai")


def test_one_damaged_graph_does_not_stop_the_others(tmp_path, caplog):
    _store(tmp_path / "graph_ai.db")
    (tmp_path / "graph_broken.db").write_bytes(b"not a database, " * 64)
    reg = GraphRegistry(str(tmp_path))
    assert reg.readable_contexts() == ["ai"]
    assert "broken" in caplog.text
    caplog.clear()
    assert reg.readable_contexts() == ["ai"] and "broken" not in caplog.text, "said once a minute, not at each message"
