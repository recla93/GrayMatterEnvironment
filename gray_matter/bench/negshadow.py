"""V8 pillar 1 in shadow mode: a LOCAL judge grades every fact a turn was shown, and the
rule 'skip a fact never useful, after n useless showings' is simulated on those verdicts.
It changes nothing in the recall: it only says what the rule would have cut.

    python -m gray_matter.bench.negshadow judge [--model M] [--limit N]   # grades new pairs, resumes
    python -m gray_matter.bench.negshadow report [--n 1]                   # what the rule would cut

Reads logs/use_experiment.jsonl (lines with "msg", from 2026-12-08 on), writes the verdicts to
logs/negshadow.json {"<t>|<fid>": 0/1}. The judge is Ollama on this machine: nothing leaves it.
Kill test of 08/12 (bench, 307 showings): qwen35-9b-fable with n=1 kept 91% of the useful
showings and lifted precision 0.358 -> 0.397; one pair per call, no order effect.
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
MODEL = "qwen35-9b-fable:latest"
SYSTEM = ("An AI coding assistant works with a user on a software project. Before it answers each user "
          "message, a memory system shows it some facts saved in earlier sessions.\n"
          "Below: the previous exchange, the user's message and ONE candidate fact. Is the fact USEFUL for "
          "answering THIS message? It is useful only if the assistant would need it or clearly benefit from "
          "it: it states something the assistant would otherwise have to rediscover, check again, or could "
          "get wrong. Merely on the same broad topic is NOT useful; most facts are not useful. "
          'Reply with JSON only: {"useful": true} or {"useful": false}.')


def _ollama_up(wait: float = 0.0) -> bool:
    """Ollama answers /api/tags, within `wait` seconds."""
    end = time.time() + wait
    while True:
        try:
            urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5).read()
            return True
        except OSError:
            if time.time() >= end:
                return False
            time.sleep(1)


def _start_ollama():
    """`ollama serve` in the background, or None. The PC is off at night, so the task
    runs at wake, before Ollama is up (09/12: 20 pairs skipped)."""
    import shutil
    import subprocess
    exe = shutil.which("ollama") or os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe")
    if not os.path.exists(exe):
        return None
    return subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _stop(proc) -> None:
    """Stop `ollama serve` and its model runners: terminate() alone left llama-server.exe
    orphaned holding ~6 GB of VRAM (09/12)."""
    import subprocess
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.terminate()


def _logs() -> Path:
    from gray_matter.paths import logs_dir
    return logs_dir()


def turns(log: Path) -> list:
    """The logged turns that carry their message, oldest first."""
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("msg") and r.get("shown"):
            out.append(r)
    return sorted(out, key=lambda r: r["t"])


def fact_texts(graphs: str) -> dict:
    """id -> text over every graph, read-only."""
    out = {}
    for db in glob.glob(os.path.join(graphs, "graph_*.db")):
        con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
        try:
            out.update(con.execute("select id, text from facts"))
        except sqlite3.Error:
            pass
        finally:
            con.close()
    return out


def ask(model: str, turn: dict, fact: str) -> "int | None":
    user = (f"Previous exchange (end): {turn.get('around', '')[-1400:] or '(none)'}\n"
            f"User message: {turn['msg'][:1200]}\n\nCandidate fact: {fact}")
    body = {"model": model, "stream": False, "format": "json", "think": False,
            "options": {"temperature": 0, "num_ctx": 4096},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]}
    req = urllib.request.Request(f"{OLLAMA}/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    raw = json.loads(urllib.request.urlopen(req, timeout=600).read())["message"]["content"]
    try:
        return int(bool(json.loads(raw).get("useful")))
    except (ValueError, AttributeError):
        return None


def simulate(rows: list, verdicts: dict, n: int = 1) -> dict:
    """Replay the turns in time order under 'skip a fact never useful, after n useless'.
    A fact the turn used (memhook.used_facts) counts as useful: it protects, never silences.
    A skipped showing gets no new verdict, as it would not have been shown."""
    neg, pos = collections.Counter(), collections.Counter()
    c = collections.Counter()
    silenced = collections.Counter()
    for r in rows:
        used = set(r.get("used") or [])
        for fid in r["shown"]:
            v = 1 if fid in used else verdicts.get(f"{r['t']}|{fid}")
            if v is None:
                continue
            c["judged"] += 1
            c["useful"] += v
            if neg[fid] >= n and pos[fid] == 0:
                c["cut_useful" if v else "cut_useless"] += 1
                silenced[fid] += 1
                continue
            neg[fid] += v == 0
            pos[fid] += v == 1
    kept = c["judged"] - c["cut_useful"] - c["cut_useless"]
    return {"judged": c["judged"], "useful": c["useful"],
            "cut_useless": c["cut_useless"], "cut_useful": c["cut_useful"],
            "precision_before": c["useful"] / c["judged"] if c["judged"] else 0.0,
            "precision_after": (c["useful"] - c["cut_useful"]) / kept if kept else 0.0,
            "useful_kept": (c["useful"] - c["cut_useful"]) / c["useful"] if c["useful"] else 1.0,
            "silenced": silenced.most_common()}


def _graphs(arg: str) -> str:
    if arg:
        return arg
    try:
        from neuron.paths import graphs_dir
        return str(graphs_dir())
    except ImportError:
        sys.exit("pass --graphs <Neuron graphs folder>")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="negshadow")
    ap.add_argument("cmd", choices=["judge", "report"])
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--limit", type=int, default=0, help="judge at most N pairs")
    ap.add_argument("--n", type=int, default=1, help="useless showings before the rule skips")
    ap.add_argument("--graphs", default="")
    a = ap.parse_args(argv)
    log, out = _logs() / "use_experiment.jsonl", _logs() / "negshadow.json"
    rows = turns(log) if log.exists() else []
    verdicts = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    text = fact_texts(_graphs(a.graphs))
    if a.cmd == "judge":
        todo = [(r, f) for r in rows for f in r["shown"]
                if f"{r['t']}|{f}" not in verdicts and f in text and f not in (r.get("used") or [])]
        todo = todo[:a.limit] if a.limit else todo
        if not todo:
            print(f"{time.strftime('%Y-%m-%d %H:%M')} nothing to judge")
            return 0
        started = None if _ollama_up() else _start_ollama()   # started here, stopped here
        try:
            if not _ollama_up(90 if started else 0):
                print(f"{time.strftime('%Y-%m-%d %H:%M')} Ollama not reachable"
                      f"{'' if started else ', not startable'}: {len(todo)} pairs left")
                return 0
            t0 = time.time()
            for i, (r, f) in enumerate(todo, 1):
                verdicts[f"{r['t']}|{f}"] = ask(a.model, r, text[f])
                if i % 20 == 0 or i == len(todo):
                    out.write_text(json.dumps(verdicts), encoding="utf-8")
                    print(f"  {i}/{len(todo)}  {(time.time() - t0) / i:.1f}s/pair", flush=True)
            print(f"{time.strftime('%Y-%m-%d %H:%M')} {len(rows)} turns with a message, "
                  f"{len(todo)} pairs judged -> {out}")
            return 0
        finally:
            if started:
                _stop(started)
    s = simulate(rows, verdicts, a.n)
    print(f"turns {len(rows)}  showings judged {s['judged']}  useful {s['useful']}")
    print(f"rule n={a.n}: cut {s['cut_useless']} useless, {s['cut_useful']} useful | precision "
          f"{s['precision_before']:.3f} -> {s['precision_after']:.3f} | useful kept {s['useful_kept']:.0%}")
    for fid, k in s["silenced"][:10]:
        print(f"  #{fid} x{k}  {text.get(fid, '?')[:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
