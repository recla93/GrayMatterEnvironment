"""tools/integrity.py fails where it must: a fact lost since the snapshot, a torn
message-store record. The live suite is never touched: GRAPHS points at tmp."""
import importlib.util
import sqlite3
from pathlib import Path

import numpy as np
import pytest

TOOL = Path(__file__).resolve().parents[2] / "tools" / "integrity.py"
SPEC = importlib.util.spec_from_file_location("integrity", TOOL)
# tools/ lives in the umbrella only: the gray-matter mirror and the Standalone job have none.
pytestmark = pytest.mark.skipif(not TOOL.exists(), reason="tools/integrity.py is in the umbrella repo only")


def _load():
    m = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(m)
    return m


def _graph(folder: Path, ids):
    folder.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(folder / "graph_x.db")
    c.execute("create table facts (context text, id text, text text, status text)")
    c.executemany("insert into facts values ('x', ?, 'some text', 'active')", [(i,) for i in ids])
    c.commit()
    c.close()


def test_a_lost_fact_and_a_torn_record_fail_the_check(tmp_path):
    m = _load()
    live, bak = tmp_path / "live", tmp_path / "bak"
    _graph(bak, ["a", "b"])
    _graph(live, ["a", "c"])
    m.GRAPHS = live
    m.check_graphs(bak)
    (r,) = m.results
    assert r["status"] == "FAIL" and "LOST 1: ['b']" in r["detail"], r

    m.results.clear()
    _graph(bak2 := tmp_path / "bak2", ["a"])
    m.check_graphs(bak2)
    assert m.results[0]["status"] == "PASS", "a new fact is not a loss"

    m.results.clear()
    (live / "msgvecs_2.f16").write_bytes(np.array([[0.6, 0.8]] * 3, dtype=np.float16).tobytes() + b"\x01")
    m.check_msgvecs()
    assert m.results[0]["status"] == "FAIL" and "torn" in m.results[0]["detail"]


def test_a_recall_slower_than_the_hook_fails_the_probe(tmp_path, monkeypatch):
    """MISURA 3.5: a pre_turn past the hook's wait shows nothing, however right."""
    import json
    import subprocess
    from types import SimpleNamespace
    m = _load()
    m.PY = tmp_path / "python.exe"
    m.PY.write_text("")
    answer = {"pre_turn": [True, 5.2, ""], "confirm": [True, 0.0, ""], "deadline": 4.0}
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=json.dumps(answer)))
    m.check_probe()
    assert [r["status"] for r in m.results] == ["FAIL", "PASS"], m.results
    m.results.clear()
    answer["pre_turn"][1] = 1.2
    m.check_probe()
    assert [r["status"] for r in m.results] == ["PASS", "PASS"]
