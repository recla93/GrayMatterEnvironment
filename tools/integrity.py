"""Integrity of the live suite around an update: a snapshot before, a check after.

    python tools/integrity.py snapshot          # before installing: copy the graphs into backups/
    python tools/integrity.py check             # after: against the newest snapshot
    python tools/integrity.py check --backup DIR --json

`check` is read-only on the live suite (2026-12-07: the checks two review agents ran
by hand after the deja-vu update, as one script). Graph files are copied to a temp
folder and opened there, so not even a WAL index is written. Exit 0 = no FAIL.

  packages  the installed gray_matter / neuron / neurag files equal the repo's
  workers   every Neuron worker started after the last install (else it runs old code)
  graphs    per graph: quick_check, no fact LOST since the snapshot, no NULL id/text/status
  msgvecs   the message store holds whole records of finite, unit-length vectors
  logs      no traceback or "skipped" warning in daemon.log since the install
  cohesion  tools/smoke.py --only cohesion: deployed hook copies equal the repo
  schemas   a fresh gateway serves the installed Neuron's tool descriptions and schemas (a daemon
            that outlived the install served old ones: 2026-12-07)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SUITE = Path(os.environ.get("GM_SUITE") or next((d for d in (
    Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "Programs" / "GrayMatterEnvironment",) if d.is_dir()),
    Path.home() / "GrayMatterEnvironment"))
VENV = SUITE / "graymatter" / ".venv"
PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
GRAPHS = Path(os.environ.get("NS_GRAPHS_DIR") or SUITE / "neuron" / "graphs")
BACKUPS = SUITE / "backups"
LOG = SUITE / "graymatter" / "logs" / "daemon.log"
SOURCES = {"gray_matter": REPO / "gray_matter", "neuron": REPO / "neuron" / "src" / "neuron",
           "neurag": REPO / "neurag"}
results: list = []


def report(group: str, ok, what: str, detail: str = "") -> None:
    results.append({"group": group, "status": "PASS" if ok is True else "SKIP" if ok is None else "FAIL",
                    "what": what, "detail": detail})


def site_packages() -> Path | None:
    hits = list(VENV.glob("Lib/site-packages")) + list(VENV.glob("lib/python*/site-packages"))
    return hits[0] if hits else None


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_packages() -> dict:
    """Returns each checked package's newest install time."""
    sp, when = site_packages(), {}
    if not sp:
        report("packages", None, "live venv", f"no site-packages under {VENV}")
        return when
    for name, src in SOURCES.items():
        inst = sp / name
        # gray_matter.server.paused_subservers: NeuRAG is off unless GM_WITH_NEURAG=1,
        # and the installers skip it too, so its installed copy stays old (10/12: a
        # FAIL on its vendored wheel after every install, with nothing broken).
        if name == "neurag" and os.environ.get("GM_WITH_NEURAG") != "1":
            report("packages", None, name, "paused (GM_WITH_NEURAG=1 brings it back): not served, not reinstalled")
            continue
        if not inst.is_dir() or not src.is_dir():
            report("packages", None, name, "not installed or no source in this checkout")
            continue
        files = [p for p in inst.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]
        when[name] = max(p.stat().st_mtime for p in files) if files else 0.0
        differ = [str(p.relative_to(inst)) for p in files
                  if (src / p.relative_to(inst)).is_file() and sha(p) != sha(src / p.relative_to(inst))]
        report("packages", not differ, f"{name}: {len(files)} installed files equal the repo",
               ", ".join(differ[:5]) + (f" (+{len(differ) - 5})" if len(differ) > 5 else ""))
    return when


def check_workers(installed: float) -> None:
    if os.name != "nt" or not installed:
        report("workers", None, "worker start time", "Windows only, after a package check")
        return
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? { $_.CommandLine -match "
          "'_worker neuron.server' } | % { '{0} {1}' -f $_.ProcessId, ([DateTimeOffset]$_.CreationDate).ToUnixTimeSeconds() }")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.split()
    procs = list(zip(out[::2], map(float, out[1::2])))
    if not procs:
        report("workers", None, "no Neuron worker running", "they start on the next call")
        return
    old = [pid for pid, t in procs if t < installed]
    report("workers", not old, f"{len(procs)} worker(s) started after the install",
           f"older than the install, still on old code: {old}" if old else "")


def _open_copy(db: Path, tmp: Path) -> sqlite3.Connection:
    dst = tmp / db.parent.name / db.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    for ext in ("", "-wal"):          # the WAL holds the newest commits; -shm is rebuilt
        if Path(str(db) + ext).exists():
            shutil.copy2(str(db) + ext, str(dst) + ext)
    return sqlite3.connect(dst)


def _facts(conn) -> dict:
    try:
        return {(c, i): s for c, i, s in conn.execute("select context, id, status from facts")}
    except sqlite3.Error:
        return {}


def check_graphs(backup: Path | None) -> None:
    dbs = sorted(GRAPHS.glob("graph_*.db"))
    if not dbs:
        report("graphs", None, "graphs", f"none in {GRAPHS}")
        return
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        for db in dbs:
            try:
                conn = _open_copy(db, tmp)
                qc = conn.execute("pragma quick_check").fetchone()[0]
                live = _facts(conn)
                nulls = conn.execute("select count(*) from facts where id is null or text is null or status is null "
                                     "or trim(text) = ''").fetchone()[0] if live else 0
                conn.close()          # Windows: an open file cannot be removed with the temp folder
            except sqlite3.Error as e:
                report("graphs", False, db.name, f"cannot open a copy: {e}")
                continue
            detail = f"{len(live)} facts"
            lost: list = []
            if backup and (backup / db.name).exists():
                bconn = _open_copy(backup / db.name, tmp / "bak")
                old = _facts(bconn)
                bconn.close()
                lost = sorted(i for k, i in old if (k, i) not in live)
                moved = sum(1 for k in old if k in live and old[k] != live[k])
                detail += f", +{len(live.keys() - old.keys())} since the snapshot, {moved} changed status"
            ok = qc == "ok" and not lost and not nulls
            report("graphs", ok, db.name, detail + (f"; quick_check: {qc}" if qc != "ok" else "")
                   + (f"; LOST {len(lost)}: {lost[:5]}" if lost else "") + (f"; {nulls} broken rows" if nulls else ""))


def check_msgvecs() -> None:
    files = sorted(GRAPHS.glob("msgvecs_*.f16"))
    if not files:
        report("msgvecs", None, "message store", "none yet")
        return
    try:
        import numpy as np
    except ImportError:
        report("msgvecs", None, "message store", "numpy missing: run with the suite's python")
        return
    for f in files:
        dim = int(f.stem.split("_")[1])
        raw = f.read_bytes()
        whole = len(raw) % (2 * dim) == 0
        v = np.frombuffer(raw[:len(raw) - len(raw) % (2 * dim)], dtype=np.float16).reshape(-1, dim).astype(np.float32)
        norms = np.linalg.norm(v, axis=1) if len(v) else np.ones(0)
        bad = int((~np.isfinite(v).all(axis=1)).sum() + (np.abs(norms - 1) > 0.01).sum())
        report("msgvecs", whole and not bad, f"{f.name}: {len(v)} vectors",
               ("a torn tail record; " if not whole else "") + (f"{bad} not finite or not unit length" if bad else ""))


def check_logs(since: float) -> None:
    if not LOG.exists():
        report("logs", None, "daemon.log", "missing")
        return
    if LOG.stat().st_mtime < since:
        report("logs", True, "daemon.log untouched since the install")
        return
    # ponytail: the whole tail since the last spawn marker, not a timestamp parse
    text = LOG.read_text(encoding="utf-8", errors="replace").split("--- spawn")[-1]
    hits = [ln.strip() for ln in text.splitlines()
            if "Traceback" in ln or " skipped:" in ln or "ERROR" in ln]
    report("logs", not hits, "no traceback or skipped warning since the daemon's last spawn", " | ".join(hits[:3]))


def check_cohesion() -> None:
    if not PY.exists():
        report("cohesion", None, "smoke cohesion", f"no {PY}")
        return
    r = subprocess.run([str(PY), "-I", str(REPO / "tools" / "smoke.py"), "--only", "cohesion"],
                       capture_output=True, text=True, cwd=tempfile.gettempdir())
    report("cohesion", r.returncode == 0, "tools/smoke.py --only cohesion",
           " | ".join(ln for ln in r.stdout.splitlines() if ln.startswith("FAIL"))[:300])


_INSTALLED_SCHEMAS = """
import asyncio, json, os
os.environ.setdefault("NEURON_NO_DOTENV", "1")
from neuron import server as S
print(json.dumps({t.name: [t.description, t.inputSchema] for t in asyncio.run(S.list_tools())}))
"""


def _served_schemas() -> dict:
    """tools/list from a fresh stdio gateway, as a client sees it at session start."""
    p = subprocess.Popen([str(PY), "-I", "-m", "gray_matter.server"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         cwd=tempfile.gettempdir())
    try:
        def ask(msg):
            p.stdin.write(json.dumps(msg) + "\n")
            p.stdin.flush()
        ask({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "integrity", "version": "0"}}})
        p.stdout.readline()
        ask({"jsonrpc": "2.0", "method": "notifications/initialized"})
        ask({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        # 2026-12-08: the description too: the `situation` change of 766db7a touched both
        return {t["name"]: [t.get("description"), t.get("inputSchema")]
                for t in json.loads(p.stdout.readline())["result"]["tools"]}
    finally:
        p.kill()


def check_schemas() -> None:
    if not PY.exists():
        report("schemas", None, "served schemas", f"no {PY}")
        return
    try:
        r = subprocess.run([str(PY), "-I", "-c", _INSTALLED_SCHEMAS], capture_output=True, text=True,
                           cwd=tempfile.gettempdir(), timeout=120)
        installed = json.loads(r.stdout.strip().splitlines()[-1])
        served = _served_schemas()
    except Exception as e:  # noqa: BLE001 — no daemon, a slow start: say so, do not guess
        report("schemas", None, "served schemas", f"could not compare: {e}")
        return
    both = sorted(set(installed) & set(served))
    stale = [n for n in both if installed[n] != served[n]]
    report("schemas", bool(both) and not stale, f"{len(both)} Neuron tools served as installed",
           f"stale: {stale[:5]} (restart the daemon)" if stale else "" if both else "no Neuron tool served")


_PROBE = """
import json, time
from gray_matter.cli import _send_ipc
from gray_matter.memhook import TIMEOUT
out = {}
for name, tool, args in (("pre_turn", "pre_turn", {"topic": "integrity probe: is the memory answering?"}),
                         ("confirm", "confirm", {"facts": [], "shown": []})):
    t = time.perf_counter()
    r = _send_ipc({"action": "call", "server": "neuron", "tool": tool, "args": args}, 30)
    ok = isinstance(r, dict) and "error" not in r and bool(str(r.get("result") or "").strip())
    out[name] = [ok, round(time.perf_counter() - t, 2), "" if ok else str(r)[:200]]
out["deadline"] = TIMEOUT
print(json.dumps(out))
"""


def check_probe() -> None:
    """MISURA 3.5: one recall and one empty confirm through the live daemon, timed. A
    pre_turn slower than the hook's wait shows nothing to the model, however right."""
    if not PY.exists():
        report("probe", None, "live probe", f"no {PY}")
        return
    try:
        r = subprocess.run([str(PY), "-I", "-c", _PROBE], capture_output=True, text=True,
                           cwd=tempfile.gettempdir(), timeout=120)
        p = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001 — no daemon: say so, do not guess
        report("probe", False, "live probe", f"no answer: {e}")
        return
    (ok, s, err), deadline = p["pre_turn"], p["deadline"]
    report("probe", ok and s < deadline, f"pre_turn answered in {s} s (hook waits {deadline} s)", err)
    ok, s, err = p["confirm"]
    report("probe", ok, f"empty confirm answered in {s} s", err)


def snapshot() -> Path:
    dst = BACKUPS / f"graphs-{time.strftime('%Y-%m-%d-%H%M%S')}"
    shutil.copytree(GRAPHS, dst, ignore=shutil.ignore_patterns("*.shm"))
    return dst


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("snapshot", "check"))
    ap.add_argument("--backup", help="snapshot to compare with (default: the newest in backups/)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.cmd == "snapshot":
        print(f"graphs copied to {snapshot()}")
        return 0
    backup = Path(a.backup) if a.backup else max(BACKUPS.glob("graphs-*"), key=lambda p: p.stat().st_mtime, default=None)
    installed = check_packages()
    check_workers(installed.get("neuron", 0.0))   # a Neuron worker against Neuron's install, not neurag's
    check_graphs(backup)
    check_msgvecs()
    check_logs(max(installed.values(), default=0.0))
    check_cohesion()
    check_schemas()
    check_probe()
    if a.json:
        print(json.dumps({"backup": str(backup or ""), "results": results}, indent=1))
    else:
        print(f"snapshot: {backup or 'none (no LOST check)'}")
        for r in results:
            print(f"{r['status']:4}  {r['group']:9} {r['what']}" + (f"  [{r['detail']}]" if r["detail"] else ""))
        fails = sum(r["status"] == "FAIL" for r in results)
        print(f"{len(results) - fails}/{len(results)} ok" + (f", {fails} FAIL" if fails else ""))
    return 1 if any(r["status"] == "FAIL" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
