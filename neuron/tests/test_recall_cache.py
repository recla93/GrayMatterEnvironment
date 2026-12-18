"""The recall's caches (2026-12-18): one warm-up thread at a time, a matrix that follows
the graph, one model load. Before, they were shared between threads with no lock."""
import threading
import time

import numpy as np

from neuron import search, server as S
from neuron.models import Graph, Node


class _Slow:
    """An embedder that counts its calls and is slow enough for two searches to overlap."""
    def __init__(self):
        self.calls = 0

    def embed(self, texts, batch_size=1):
        self.calls += 1
        time.sleep(0.05)
        for t in texts:
            yield np.asarray([len(t), 1.0])


def _fresh(monkeypatch, emb):
    for name, value in (("_RECALL_VECS", {}), ("_RECALL_LIVE", {}), ("_recall_warming", False)):
        monkeypatch.setattr(search, name, value)
    monkeypatch.setattr(S, "_embedder", emb)


def test_searches_at_the_same_time_start_one_warm_up(monkeypatch):
    emb = _Slow()
    _fresh(monkeypatch, emb)
    g = Graph()
    for i in range(search._RECALL_INLINE_MAX + 5):
        g.add_fact("fix", f"fact number {i} " + "x" * i, ["k"], 1)
    go = threading.Barrier(8)
    errors = []

    def ask():
        try:
            go.wait()
            for _ in range(20):
                search._ensure_recall_vecs(g)
        except Exception as e:  # noqa: BLE001
            errors.append(e)
    ts = [threading.Thread(target=ask) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    while search._recall_warming:
        time.sleep(0.01)
    assert not errors and emb.calls == 1, (errors, emb.calls)
    assert len(search._RECALL_VECS) >= search._RECALL_INLINE_MAX + 5


def test_a_failed_warm_up_says_so_and_is_tried_again(monkeypatch, caplog):
    class Broken:
        def embed(self, texts, batch_size=1):
            raise RuntimeError("no model")
    _fresh(monkeypatch, Broken())
    g = Graph()
    for i in range(search._RECALL_INLINE_MAX + 5):
        g.add_fact("fix", f"fact number {i}", ["k"], 1)
    search._ensure_recall_vecs(g)
    for _ in range(200):
        if not search._recall_warming:
            break
        time.sleep(0.01)
    assert not search._recall_warming and "no model" in caplog.text


def test_the_model_is_loaded_once(monkeypatch):
    made = []

    class Model:
        def __init__(self, *a, **k):
            made.append(1)
            time.sleep(0.05)
    monkeypatch.setattr(S, "_embedder", None)
    monkeypatch.setattr(S, "TextEmbedding", Model)
    ts = [threading.Thread(target=search._get_embedder) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(made) == 1


def test_the_matrix_follows_the_nodes(monkeypatch):
    monkeypatch.setattr(S, "_get_embedding", lambda t: {"a": [1.0, 0.0], "b": [0.0, 1.0]}[t])
    g = Graph()
    g.add_node(Node(keyword="a", turn=1, topic="", domain="x", sentiment="neutral"))
    g.nodes[0].vector = [1.0, 0.0]
    ask = lambda: (S._turn_search_cache.clear(), dict(search._search_embeddings(["a"], 9, g)))[1]  # noqa: E731
    assert ask() == {"a": 1.0}
    g.nodes[0].vector = [0.0, 1.0]
    assert ask() == {}, "a changed vector is read, not the cached one"
