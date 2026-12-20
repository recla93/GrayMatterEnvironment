"""Persistent tool-call worker for ONE server module (neuron.server / neurag.server).

Imports the module ONCE — so Neuron's fastembed model loads once — then serves tool
calls over stdin/stdout as JSON lines. This is what makes Gray-Matter's pulse fast:
no cold-import (and no model reload) per call.

Freshness: for a graph-backed server (Neuron) the in-memory graph cache is cleared
before each call, so reads re-hit the DB and stay current while the expensive model
stays warm. NeuRAG queries hit SQL live, so nothing to clear there.

Protocol: one JSON request per line on stdin -> one JSON response per line on stdout.
    {"tool": "get_context", "args": {...}}  ->  {"ok": true, "text": "..."}
"""
import asyncio
import importlib
import json
import os
import sys
import time

from mcp import types as _mcp_types

# Freshness TTL: prima il graph cache veniva svuotato a OGNI chiamata, cioè
# grafo interamente riletto dal DB per ogni tool call — con pulse che ne fa
# 2-3 per turno, e sul tier Turso cloud ogni rilettura passa dalla rete, era
# QUESTO il collo dei 2-3s, non il calcolo dell'embedding (il modello è già
# caldo qui). Ora si rilegge al massimo ogni TTL secondi: dentro lo stesso
# turno il grafo resta in memoria. 0 = comportamento vecchio (clear sempre).
_FRESH_TTL = float(os.environ.get("GM_WORKER_FRESH_TTL", "5"))

# Checkpoint periodico (fix B): ogni N mutazioni il grafo viene salvato su
# disco, cosi' anche un kill sporco del processo (niente shutdown via pipe)
# perde al massimo l'ultimo intervallo, non l'intera sessione. 0 = off.
_CHECKPOINT_EVERY = int(os.environ.get("GM_WORKER_CHECKPOINT", "8"))
_MUTATING = {"store_turn", "consolidate", "merge", "confirm", "dismiss"}
_mutations = 0


class _UnlistedToolNotice:
    """Drops ONE warning of the MCP library: "Tool 'x' not listed, no validation
    will be performed". The daemon calls tools the clients are not shown on
    purpose (forgotten, confirm, export: the tool diet of 2026-11-14), and each
    call wrote that line: 476 of the daemon log's lines by 2026-11-19, burying
    everything else. Every other record of that logger still goes through."""

    def filter(self, record) -> bool:
        return not str(record.msg).startswith("Tool '%s' not listed")


def model_cache() -> str:
    """Where fastembed keeps the embedding models when FASTEMBED_CACHE_PATH is unset.

    Its own default is %TEMP%\\fastembed_cache. A daemon started by Claude Desktop
    did not inherit the user's variable, so on 2026-11-28 every Neuron worker
    re-downloaded mpnet (1.1 GB) there, was killed at the 60 s call timeout and
    left one more partial file (46 of them): every pre_turn timed out. An existing
    %LOCALAPPDATA%\\gray-matter\\fastembed_cache (the installers' download) wins;
    else a folder of the suite, which Windows does not clean like TEMP."""
    from gray_matter.paths import _user_base
    legacy = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"),
                          "gray-matter", "fastembed_cache")
    return legacy if os.path.isdir(legacy) else str(_user_base() / "fastembed_cache")


def main() -> None:
    import logging
    logging.getLogger("mcp.server.lowlevel.server").addFilter(_UnlistedToolNotice())
    # Il worker tiene aperto lo store: se resta indietro quando il daemon muore,
    # è un writer di troppo sullo stesso DB. Si registra da solo perché il PID
    # che vede lo spawner è quello del redirector del venv, non il suo.
    try:
        from gray_matter import pids as _pids
        _pids.record_self(f"worker:{sys.argv[1].split('.')[0]}")
    except Exception:  # noqa: BLE001 — il registro non deve mai bloccare il worker
        pass
    os.environ.setdefault("FASTEMBED_CACHE_PATH", model_cache())
    mod = importlib.import_module(sys.argv[1])   # e.g. "neuron.server"
    app = mod.app
    reg = getattr(mod, "_g", None)               # graph registry (Neuron); NeuRAG has none
    if reg is not None and hasattr(reg, "upgrade_all"):
        try:                                     # graphs from older versions, once, before serving
            reg.upgrade_all()
        except Exception:  # noqa: BLE001 — an upgrade must never keep the worker from starting
            pass
    loop = asyncio.new_event_loop()
    last_clear = 0.0
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            # F12: schema introspection. Return this server's real tool list
            # (name + description + inputSchema) so Gray-Matter can re-publish
            # accurate pass-through schemas instead of empty ones.
            if req.get("op") == "list_tools":
                lt = app.request_handlers[_mcp_types.ListToolsRequest]
                lresp = loop.run_until_complete(lt(_mcp_types.ListToolsRequest(method="tools/list")))
                lres = lresp.root if hasattr(lresp, "root") else lresp
                tools = [{"name": t.name, "description": t.description,
                          "inputSchema": t.inputSchema} for t in lres.tools]
                sys.stdout.write(json.dumps({"ok": True, "tools": tools}) + "\n")
                sys.stdout.flush()
                continue
            if req.get("op") == "shutdown":
                # Flush sincrono prima di morire: il gateway attende la fine.
                # Su Windows non esistono segnali (Popen.terminate() = kill duro),
                # questa pipe è l'unico modo per un checkpoint finale pulito.
                if reg is not None:
                    try:
                        reg.save_all()
                    except Exception:  # noqa: BLE001 — mai bloccare l'exit
                        pass
                sys.exit(0)
            # ponytail: removed reg._graphs.clear() — it caused L2 race condition
            # (multiple workers clearing + reloading the same DB simultaneously).
            # So a graph stays in memory for the worker's life, and what another process
            # writes to its file is not seen: writers go through the daemon (2026-12-20).
            _t0 = time.monotonic()
            handler = app.request_handlers[_mcp_types.CallToolRequest]
            mcp_req = _mcp_types.CallToolRequest(
                params=_mcp_types.CallToolRequestParams(
                    name=req["tool"], arguments=req.get("args", {})
                )
            )
            # The user's own CLI/GUI (daemon `gm-neurag`), never an MCP caller:
            # NeuRAG lets it ingest outside the AI's declared roots.
            tok = None
            if req.get("user"):
                try:
                    from neurag.ingest import USER_INITIATED
                    tok = USER_INITIATED.set(True)
                except ImportError:
                    pass
            try:
                resp = loop.run_until_complete(handler(mcp_req))
            finally:
                if tok is not None:
                    USER_INITIATED.reset(tok)
            # Checkpoint periodico: le mutazioni vengono flushato su disco
            # ogni _CHECKPOINT_EVERY, indipendentemente dallo shutdown pulito.
            global _mutations
            if reg is not None and req["tool"] in _MUTATING and _CHECKPOINT_EVERY > 0:
                _mutations += 1
                if _mutations >= _CHECKPOINT_EVERY:
                    try:
                        reg.save_all()
                    except Exception as e:  # noqa: BLE001 — mai rompere il turno
                        # ...ma non in silenzio: stderr è il log del daemon.
                        print(f"[worker] checkpoint failed: {e!r}", file=sys.stderr, flush=True)
                    _mutations = 0
            result = resp.root if hasattr(resp, "root") else resp
            text = ""
            if hasattr(result, "content") and result.content:
                text = result.content[0].text if hasattr(result.content[0], "text") else str(result.content[0])
            sys.stdout.write(json.dumps({
                "ok": True, "text": text,
                "ms": round((time.monotonic() - _t0) * 1000, 1)}) + "\n")
        except Exception as e:  # noqa: BLE001
            import traceback
            sys.stdout.write(json.dumps({"ok": False, "error": str(e),
                                         "trace": traceback.format_exc()}) + "\n")
        try:
            sys.stdout.flush()
        except OSError:
            # The parent went away mid-answer and the pipe is gone: nobody is
            # left to read this line. Was a noisy `OSError: [Errno 22]` at every
            # gateway shutdown, and now that the workers are long-lived and
            # shared it would fire on every daemon restart. Nothing to do but
            # stop — the next request cannot arrive either.
            break


if __name__ == "__main__":
    main()
