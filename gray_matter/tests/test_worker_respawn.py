"""A respawned worker is alive again: a managed server once marked dead stayed
dead, and _reap_dead_workers killed every new worker mid-call (2026-11-27)."""
from gray_matter import server
from gray_matter.registry import Registry


class _FakeProc:
    def poll(self):
        return None


def test_respawn_clears_dead(monkeypatch):
    reg = Registry()
    reg.register_managed("neuron", ["pre_turn"])
    reg.mark_dead("neuron")
    monkeypatch.setattr(server, "_registry", reg)
    monkeypatch.setattr(server, "_workers", {})
    monkeypatch.setattr(server.subprocess, "Popen", lambda *a, **k: _FakeProc())
    server._worker_for("neuron")
    assert reg.get_server("neuron").status == "alive"


def test_a_respawned_worker_has_its_schemas_read_again(monkeypatch):
    """The workers were stopped for a reinstall, the daemon kept running: the
    new worker's tool schemas must replace the old one's (2026-12-07)."""
    reg = Registry()
    reg.register_managed("neuron", ["store_turn"], {"store_turn": {"description": "old"}})
    monkeypatch.setattr(server, "_registry", reg)
    monkeypatch.setattr(server, "_workers", {})
    monkeypatch.setattr(server, "_schemas_cache", {"neuron": {"store_turn": {"description": "old"}}})
    monkeypatch.setattr(server.subprocess, "Popen", lambda *a, **k: _FakeProc())
    server._worker_for("neuron")
    assert "neuron" not in server._schemas_cache and reg.get_server("neuron").tool_schemas == {}
    server._schemas_cache["neuron"] = {"store_turn": {"description": "new"}}
    server._worker_for("neuron")                       # alive: not respawned, cache kept
    assert server._schemas_cache["neuron"]["store_turn"]["description"] == "new"
