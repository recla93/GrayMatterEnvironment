"""Api.graphs: the Graphs panel reads through the tools (daemon IPC), never the
stores (ADR-016), and one source failing never blanks the other two."""
import json
import re

import pytest

webgui = pytest.importorskip("gray_matter.webgui")
from gray_matter import bridges, cli  # noqa: E402

NEURON = {"nodes": [{"keyword": "release"}], "links": [],
          "facts": [{"id": "ab12", "kind": "fact", "text": "t", "concepts": ["release"],
                     "status": "active"}]}
NEURAG = {"nodes": [{"id": 0, "name": "Root", "layer": 2}], "links": []}


@pytest.fixture
def ipc(monkeypatch):
    calls = []

    def fake(msg, timeout=0, connect_timeout=None):
        calls.append(msg)
        return {"result": json.dumps(NEURON if msg["action"] == "gm-neuron" else NEURAG)}
    monkeypatch.setattr(cli, "_send_ipc", fake)
    monkeypatch.setattr(bridges, "all_bridges", lambda: [
        {"neuron": "#ab12", "neurag": "Root", "rationale": "why", "weight": 2.0,
         "promoted": 0, "neuron_key": "#ab12", "created": 1.0}])
    return calls


def test_graphs_asks_the_tools_and_returns_the_three_graphs(ipc):
    out = webgui.Api().graphs()
    assert out["neuron_contexts"] == {"neuron": {"facts": 1, "links": [],
                                                 "nodes": [{"keyword": "release", "domain": "", "facts": 1}]}}
    assert out["neurag"] == NEURAG
    assert out["facts"] == {"ab12": {"id": "ab12", "kind": "fact", "text": "t", "concepts": ["release"],
                                     "context": "neuron"}}          # a bridge ends on it
    assert out["bridges"] == [{"neuron": "#ab12", "neurag": "Root", "rationale": "why",
                               "weight": 2.0, "promoted": 0}]
    assert [(c["action"], c["tool"]) for c in ipc] == [
        ("gm-neuron", "list_contexts"), ("gm-neuron", "export"), ("gm-neurag", "knowledge_link_graph")]
    assert ipc[2]["args"] == {"format": "json"}


LISTING = ("  graymatter                     nodes=2 links=1 turns=9 <- active\n"
           "  inbox                          nodes=0 links=0 turns=0\n"
           "  pending                        nodes=0 links=0 turns=0\n"
           "  studio/bash                    nodes=1 links=0 turns=3")


def test_graphs_exports_every_context_that_holds_something(monkeypatch):
    calls = []
    graphs = {"graymatter": {"nodes": [{"keyword": "A", "references": ["x"] * 99}, {"keyword": "b"}], "links": [],
                             "facts": [{"id": "1", "status": "active", "kind": "fix", "text": "old", "concepts": ["a"],
                                        "created_at": "2026-01-01", "confirmed": 2},
                                       {"id": "2", "status": "active", "kind": "fix", "text": "new", "concepts": ["A", "b"],
                                        "created_at": "2026-02-01"},
                                       {"id": "3", "status": "retired", "text": "gone", "concepts": ["a"]}],
                             "episodes": {"1": {}}},
              "inbox": {"nodes": [], "links": [], "facts": [{"id": "x", "status": "retired"}]},
              "pending": {"nodes": [], "links": [], "facts": [{"id": "p", "status": "active", "text": "todo"}]},
              "studio/bash": {"nodes": [{"keyword": "sed"}], "links": [], "facts": []}}

    def fake(msg, timeout=0, connect_timeout=None):
        calls.append(msg)
        if msg["tool"] == "list_contexts":
            return {"result": LISTING}
        if msg["tool"] == "export":
            return {"result": json.dumps(graphs[msg["args"]["context"]])}
        return {"result": json.dumps(NEURAG)}
    monkeypatch.setattr(cli, "_send_ipc", fake)
    monkeypatch.setattr(bridges, "all_bridges", lambda: [])
    api = webgui.Api()
    out = api.graphs()
    assert out["active_context"] == "graymatter"
    # an empty context (inbox: no concept, no open fact) is left out; an open pending stays
    assert list(out["neuron_contexts"]) == ["graymatter", "pending", "studio/bash"]
    assert {c["args"].get("context") for c in calls if c["tool"] == "export"} == set(graphs)
    # Only what the page draws travels: no text but the pendings', which are nodes.
    gm = out["neuron_contexts"]["graymatter"]
    assert gm == {"facts": 2, "links": [], "nodes": [{"keyword": "A", "domain": "", "facts": 2},
                                                     {"keyword": "b", "domain": "", "facts": 1}]}
    assert list(out["facts"]) == ["p"]
    # Opening a node asks for its facts: newest first, and no new export.
    before = len(calls)
    got = api.node_facts(json.dumps({"context": "graymatter", "concept": "a"}))
    assert [(f["id"], f["text"], f["confirmed"]) for f in got["facts"]] == [("2", "new", None), ("1", "old", 2)]
    assert len(calls) == before
    # A page that outlived its server still gets them.
    again = webgui.Api().node_facts(json.dumps({"context": "graymatter", "concept": "a"}))
    assert again == got


def test_the_page_keeps_its_origin_and_two_windows_never_share_a_port(monkeypatch):
    import socket
    with socket.socket() as s:                      # a port free right now
        s.bind(("127.0.0.1", 0))
        free = s.getsockname()[1]
    monkeypatch.setattr(webgui, "GUI_PORT", free)
    first, port1, _ = webgui._build_server(webgui.Api())
    try:
        second, port2, _ = webgui._build_server(webgui.Api())
        second.server_close()
    finally:
        first.server_close()
    assert port1 == free                            # same origin: localStorage survives a restart
    assert port2 not in (0, free)                   # with SO_REUSEADDR Windows gave it the same port


def test_a_failing_source_is_an_error_in_its_slot_not_a_blank_panel(monkeypatch):
    def fake(msg, timeout=0, connect_timeout=None):
        if msg["action"] == "gm-neuron":
            raise ConnectionRefusedError("daemon down")
        return {"result": "No links. Run knowledge_rebuild_links first."}   # an old NeuRAG
    monkeypatch.setattr(cli, "_send_ipc", fake)
    monkeypatch.setattr(bridges, "all_bridges", lambda: (_ for _ in ()).throw(OSError("locked")))
    out = webgui.Api().graphs()
    assert "daemon down" in out["neuron_contexts"]["neuron"]["error"]
    assert "No links" in out["neurag"]["error"]
    assert out["bridges"] == {"error": "locked"}


def test_the_page_works_offline():
    """The graph library left the package (689 KB): the page draws its own, and
    nothing comes from the network."""
    html = webgui._HTML.read_text(encoding="utf-8")
    assert "<canvas" not in html and 'el("canvas"' in html
    assert not [u for u in re.findall(r"https?://[^\"'` )]+", html) if "www.w3.org" not in u]
