"""Gateway flip (register --gateway) + daemon singleton — minimal checks."""
import asyncio
import json
import socket

import pytest

from gray_matter import clients


def test_register_json_gateway_evicts_neuron(tmp_path):
    cfg = tmp_path / "claude_desktop_config.json"
    cfg.write_text(json.dumps({"mcpServers": {
        "neuron5": {"command": "py", "args": ["-m", "neuron"]},
        "neurag": {"command": "py", "args": ["-m", "neurag.server"]},
        "other": {"command": "x"},
    }}), encoding="utf-8")
    spec = {"label": "Claude Desktop", "style": "args"} | {"keys": ["mcpServers"]}
    r = clients._register_json(spec, str(cfg), ["gray-matter"], "py",
                               evict=clients.GATEWAY_EVICT)
    assert r["ok"]
    data = json.loads(cfg.read_text(encoding="utf-8"))["mcpServers"]
    assert "gray-matter" in data
    assert "neuron5" not in data and "neurag" not in data and "neuron" not in data
    assert data["other"] == {"command": "x"}          # untouched
    assert (tmp_path / "claude_desktop_config.json.bak").exists()


def test_a_second_register_keeps_the_original_bak(tmp_path):
    """Il .bak è l'originale del client: la seconda installazione non lo
    sovrascrive con un file che contiene già le nostre voci."""
    cfg = tmp_path / "claude_desktop_config.json"
    original = json.dumps({"mcpServers": {"other": {"command": "x"}}})
    cfg.write_text(original, encoding="utf-8")
    spec = {"label": "Claude Desktop", "style": "args"} | {"keys": ["mcpServers"]}
    for _ in range(2):
        assert clients._register_json(spec, str(cfg), ["gray-matter"], "py")["ok"]
    assert (tmp_path / "claude_desktop_config.json.bak").read_text(encoding="utf-8") == original


def test_register_json_non_dict_root_returns_error_not_crash(tmp_path):
    """JSON valido ma root non-oggetto: un tempo esplodeva (setdefault su str/list),
    ora error pulito e file lasciato intatto."""
    spec = {"label": "Test", "style": "args"} | {"keys": ["mcpServers"]}
    for i, bad in enumerate(["string", ["list"], 42, True, None]):
        cfg = tmp_path / f"cfg_{i}.json"
        raw = json.dumps(bad)
        cfg.write_text(raw, encoding="utf-8")
        r = clients._register_json(spec, str(cfg), ["gray-matter"], "py")
        assert r["ok"] is False and r["action"] == "error", r
        assert cfg.read_text(encoding="utf-8") == raw   # non toccato


def test_ipc_listener_exits_when_port_taken(monkeypatch):
    pytest.importorskip("mcp")  # imports gray_matter.server; needs real MCP (local/CI)
    from gray_matter import server
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    port = blocker.getsockname()[1]
    monkeypatch.setattr(server, "GRAY_MATTER_HOST", "127.0.0.1")
    monkeypatch.setattr(server, "GRAY_MATTER_PORT", port)
    monkeypatch.setattr(server, "GRAY_MATTER_PORT_SPAN", 1)  # only try the blocked port
    try:
        with pytest.raises(SystemExit):
            asyncio.run(server._ipc_listener())
        # stdio mode: same conflict must NOT kill the instance, just skip the listener
        asyncio.run(server._ipc_listener(exit_on_busy=False))
    finally:
        blocker.close()


def test_prewarm_dismisses_local_workers_when_daemon_appears(monkeypatch):
    """La race dei 30 s: due gateway partiti nello stesso secondo.

    Chi perde l'elezione aveva gia' messo `_daemon_gone_until` a +30 s, quindi
    `_daemon_reachable()` continuava a dire "nessun daemon" per mezzo minuto —
    abbastanza perche' il prewarm spawnasse un set locale completo, che poi
    teneva i file di grafo per tutta la vita del processo. Il prewarm ora
    ri-sonda a ogni giro scavalcando il backoff, e dismette cio' che ha aperto.
    """
    pytest.importorskip("mcp")
    from gray_matter import server

    monkeypatch.setattr(server, "_IS_DAEMON", False)
    monkeypatch.setattr(server, "_daemon_gone_until", __import__("time").time() + 30)
    monkeypatch.setattr(server.os, "environ", {**server.os.environ, "GM_PREWARM": "1"})
    monkeypatch.setattr(server, "_cfg", {**server._cfg, "prewarm": True})

    answers = [False, True]          # primo giro: nessun daemon; secondo: c'e'
    monkeypatch.setattr(server, "gm_answers", lambda *a, **k: answers.pop(0) if answers else True)
    monkeypatch.setattr(server, "resolve_port", lambda: 9876)

    spawned, dismissed = [], []
    monkeypatch.setattr(server, "_worker_for", lambda n: spawned.append(n))
    monkeypatch.setattr(server, "_shutdown_workers", lambda: dismissed.append(True))

    class _S:
        name, collaborative = "neuron", True
    monkeypatch.setattr(server._registry, "alive_servers", lambda: [_S()])
    monkeypatch.setattr(server, "_WARM_TOOL", {})
    monkeypatch.setattr(server, "_prewarmed", set())

    async def _fast_sleep(_s):
        return
    monkeypatch.setattr(server.asyncio, "sleep", _fast_sleep)

    asyncio.run(asyncio.wait_for(server._prewarm_workers(), timeout=5))

    assert spawned == ["neuron"], "primo giro: nessun daemon, il prewarm scalda in locale"
    assert dismissed, "daemon apparso: i worker locali vanno dismessi, non lasciati sul DB"


def test_a_daemon_error_is_the_answer_never_a_local_fallback(monkeypatch):
    """02/12: a gateway older than the NeuRAG pause asked the daemon for NeuRAG,
    read the 'paused' error as 'daemon down', spawned local workers and stored a
    fact there; the daemon's graph never saw it ('no fact #31aa9abb to link to').
    Only an unreachable daemon may send a gateway to its own workers."""
    pytest.importorskip("mcp")
    import threading
    from gray_matter import cli, server

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def _answer_once():
        conn, _ = srv.accept()
        with conn:
            n = int.from_bytes(cli._recv_exact(conn, 4), "big")
            cli._recv_exact(conn, n)
            body = json.dumps({"error": "neurag is paused"}).encode()
            conn.sendall(len(body).to_bytes(4, "big") + body)
    threading.Thread(target=_answer_once, daemon=True).start()
    monkeypatch.setattr(cli, "GRAY_MATTER_HOST", "127.0.0.1")
    monkeypatch.setattr(cli, "resolve_port", lambda: port)
    assert cli._send_raw({"action": "call"}, 5) == {"error": "neurag is paused", "alive": True}
    srv.close()
    refused = cli._send_raw({"action": "call"}, 5)          # nobody listens now
    assert "error" in refused and "alive" not in refused

    monkeypatch.setattr(server, "_daemon_reachable", lambda: True)
    monkeypatch.setattr(server, "_send_ipc", lambda *a, **k: {"error": "neurag is paused", "alive": True})
    spawned = []
    monkeypatch.setattr(server, "_worker_for", lambda n: spawned.append(n))
    with pytest.raises(RuntimeError, match="paused"):
        asyncio.run(server._call_server_async("neurag", "knowledge_query", {}))
    assert spawned == [], "the daemon answered: no second writer"


def test_daemon_prewarms_its_workers():
    """The daemon owns the shared workers but never warmed them: the first hook
    recall paid the model load (2.59 s measured, hook timeout 2.5 s) and the
    session opener arrived empty (2026-11-19)."""
    pytest.importorskip("mcp")
    import inspect
    from gray_matter import server
    assert "_prewarm_workers()" in inspect.getsource(server.run_daemon)


def test_ipc_shutdown_flushes_workers_before_exiting(monkeypatch):
    """`action: shutdown` usciva con os._exit(0), che salta atexit E la pulizia
    in fondo a _run(): i worker del daemon gli sopravvivevano come writer orfani
    sugli stessi file di grafo, senza checkpoint finale. Il flush va PRIMA."""
    pytest.importorskip("mcp")
    import inspect
    from gray_matter import server
    src = inspect.getsource(server._ipc_listener)
    i_flush = src.find("_shutdown_workers()")
    i_exit = src.find("os._exit(0)")
    assert i_flush != -1, "lo shutdown IPC non fa il flush dei worker"
    assert i_flush < i_exit, "il flush deve precedere os._exit, o non viene eseguito"


def test_a_failed_verification_restores_the_file_as_it_was(tmp_path, monkeypatch):
    """Il rollback rimette il file di un attimo prima, non il .bak più vecchio."""
    cfg = tmp_path / "claude_desktop_config.json"
    (tmp_path / "claude_desktop_config.json.bak").write_text("{}", encoding="utf-8")   # the original
    now = json.dumps({"mcpServers": {"other": {"command": "x"}}})
    cfg.write_text(now, encoding="utf-8")
    real, calls = json.loads, {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] > 1:                       # the re-read after the write
            raise json.JSONDecodeError("truncated", "", 0)
        return real(*a, **k)
    monkeypatch.setattr(clients.json, "loads", flaky)
    spec = {"label": "Claude Desktop", "style": "args"} | {"keys": ["mcpServers"]}
    r = clients._register_json(spec, str(cfg), ["gray-matter"], "py")
    monkeypatch.undo()
    assert r["ok"] is False and "rolled back" in r["detail"]
    assert cfg.read_text(encoding="utf-8") == now
