"""The gate before a push: one command, exit 0 = push allowed.

    python tools/gate.py && git push
    python tools/gate.py --oc-turn        # plus a real OpenCode turn (~30 s, a model)
    python tools/gate.py --skip smoke     # a step left out is reported, never passed

Steps, each in its own process:
  wheel         tools/vendor_wheel.py rebuilds the vendored Gray Matter wheels; a wheel that
                is not committed afterwards fails the step: commit it and rerun (runs first)
  deps         tools/deps.py --check: identical client twins, guidance only names the
                I/O contract, removed names do not come back (seconds; runs first)
  suite:<tool>  pytest of neuron, gray_matter, neurag, one process each (never together)
  standalone    tools/standalone.py: the CI's Standalone job, each tool from a copy outside
                the tree with its siblings uninstalled (~2 min; 02/12 went red only in CI)
  bench         neuron/bench --mode message, on recall.json and on the procedure
                task set recall_proc.json (ADR-022), each against the newest saved result of the
                same set: recall and full not lower, noise and off-topic not higher
                and on recall_mock.json (8 invented projects): the same, plus precision, exact,
                decoys shown and facts shown on quiet turns. It guards; it does not choose a
                recall: on 2026-12-15 it preferred a ranking that lost on real messages
  mutants       tools/mutants.py: known breakages of the recall path, each must fail a test
  replay        tools/replay.py: the newest 300 real user messages through the hook recall,
                working tree vs HEAD, each on its own copy of the live graphs; fails only
                on a crash or when recalls go empty, the rest is a report to read
  smoke         a FRESH isolated instance (copy of the real memory), the whole smoke
                (writes included) and the isolation check; the instance is removed after

A new baseline is a decision, not a side effect: save it by hand into
neuron/bench/results/ when a change is meant to move the numbers.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RESULTS = REPO / "neuron" / "bench" / "results"
# The suites' conftest drops these too; the gate must not even pass them on.
CLEAN = {k: v for k, v in os.environ.items()
         if k not in ("GM_HOME", "NS_GRAPHS_DIR", "NEURAG_HOME", "GM_PORT", "GM_INSTANCE")}
EPS = 1e-3
rows: list = []


def step(name: str, fn) -> None:
    t0 = time.monotonic()
    try:
        ok, detail = fn()
    except Exception as e:  # noqa: BLE001 — a crashing step is a failed step
        ok, detail = False, f"{type(e).__name__}: {e}"
    rows.append((name, ok, round(time.monotonic() - t0), detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name:20} {rows[-1][2]:>4}s  {detail}", flush=True)


def run(cmd: list, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=REPO, env=CLEAN, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


VENDOR = ("neuron/src/neuron/_gm_vendor", "neurag/_gm_vendor")


def wheel():
    p = run([sys.executable, "tools/vendor_wheel.py"], timeout=300)
    if p.returncode != 0:
        return False, (p.stdout + p.stderr)[-300:]
    dirty = run(["git", "status", "--porcelain", "--", *VENDOR]).stdout.strip()
    if dirty:   # the push would carry the old wheel: CI's test_gm_vendor_wheel goes red
        return False, "rebuilt, not committed: commit " + " and ".join(VENDOR) + ", then rerun"
    return True, "up to date and committed"


def deps():
    p = run([sys.executable, "tools/deps.py", "--check"], timeout=120)
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    return p.returncode == 0, ("; ".join(lines[:-1])[:400] or lines[-1]) if lines else p.stderr[-200:]


def suite(tool: str):
    def fn():
        p = run([sys.executable, "-m", "pytest", f"{tool}/tests", "-q", "-p", "no:cacheprovider"])
        tail = [ln for ln in p.stdout.splitlines() if ln.strip()][-1:] or [p.stderr[-200:]]
        return p.returncode == 0, tail[0]
    return fn


def baseline(version: int, set_name: str = "recall.json") -> "tuple[str, dict] | None":
    # The date written inside (`saved`) first: after a clone every file has the same mtime,
    # and "the newest" was any of them. Results from before 2026-12-15 have no date.
    saved = [(json.loads(p.read_text(encoding="utf-8")), p) for p in RESULTS.glob("*.json")]
    for d, f in sorted(saved, key=lambda x: (x[0].get("saved", ""), x[1].stat().st_mtime), reverse=True):
        m = next((r for r in d.get("results", []) if r["mode"] == "message"), None)
        # results saved before 2026-11-17 name no set: they are recall.json's
        if d.get("set", "recall.json") == set_name and d.get("set_version") == version and m:
            return f.name, m
    return None


def bench(set_name: str = "recall.json"):
    def fn():
        p = run([sys.executable, "neuron/bench/run.py", "--mode", "message", "--json",
                 "--set", f"neuron/bench/{set_name}"])
        if p.returncode != 0:
            return False, p.stderr[-200:]
        now = json.loads(p.stdout)
        cur = now["results"][0]
        base = baseline(now["set_version"], set_name)
        if not base:
            return False, f"no saved result for {set_name} v{now['set_version']} in {RESULTS}"
        name, b = base
        # The severe measures count once a saved result has them.
        up = [k for k in ("stored", "recall", "full", "precision", "exact") if k in b]
        down = [k for k in ("noise", "off_topic", "tempted", "quiet_facts") if k in b]
        worse = [k for k in up if cur[k] < b[k] - EPS] + [k for k in down if cur[k] > b[k] + EPS]
        nums = " ".join(f"{k} {cur[k]}/{b[k]}" for k in up + down)
        return not worse, (f"WORSE: {worse} | " if worse else "") + f"{nums} (now/{name})"
    return fn


def replay():
    p = run([sys.executable, "-X", "utf8", "tools/replay.py", "--limit", "300", "--json"], timeout=900)
    try:
        r = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return False, (p.stdout + p.stderr)[-300:]
    return p.returncode == 0, (f"{r['changed']}/{r['messages']} changed, {r['chars_per_msg']:+} chars/msg, "
                               f"ids lost {r['lost_ids']} gained {r['gained_ids']}, emptied {r['emptied']}, "
                               f"notes {r['notes'][0]}->{r['notes'][1]} ({r['folder']})")


def smoke(oc_turn: bool):
    def fn():
        iso = [sys.executable, "tools/isolated.py"]
        up = run(iso + ["up"], timeout=300)
        if up.returncode != 0:
            return False, "isolated up: " + (up.stdout + up.stderr)[-200:]
        try:
            out = []
            for cmd in (["run", "--", sys.executable, "tools/smoke.py", "--json"], ["check"]):
                p = run(iso + cmd, timeout=600)
                out.append(p)
            if oc_turn:
                out.append(run(iso + ["run", "--", sys.executable, "tools/smoke.py", "--json", "--only", "oc-turn"],
                               timeout=600))
        finally:
            run(iso + ["down", "--purge"], timeout=120)
        smokes = [json.loads(p.stdout[p.stdout.find("{"):]) for p in out if "--json" in p.args]
        failed = [f"{r['group']}: {r['check']}: {r['detail']}" for s in smokes for r in s["results"]
                  if r["status"] == "FAIL"]
        total = sum(len(s["results"]) for s in smokes)
        check = out[1]
        if check.returncode != 0:
            failed.append(check.stdout.strip()[-160:])
        return not failed, (f"{total} checks + isolation ok" if not failed else "; ".join(failed)[:400])
    return fn


def mutants():
    """tools/mutants.py: break the code on purpose, the tests must notice."""
    p = run([sys.executable, "-X", "utf8", "tools/mutants.py"], timeout=1800)
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    return p.returncode == 0, "; ".join(ln for ln in lines if not ln.startswith("caught"))[:400] or p.stderr[-200:]


def standalone():
    """The CI's Standalone job: each tool from a copy outside the tree (02/12)."""
    p = run([sys.executable, "tools/standalone.py"], timeout=1800)
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    return p.returncode == 0, " | ".join(ln.split(None, 1)[1][:90] for ln in lines) or p.stderr[-200:]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--oc-turn", action="store_true", help="add a real OpenCode turn to the smoke")
    ap.add_argument("--skip", default="", help="comma-separated: wheel, deps, suite, standalone, bench, mutants, replay, smoke")
    a = ap.parse_args(argv)
    skip = {s for s in a.skip.split(",") if s}
    sys.stdout.reconfigure(encoding="utf-8")
    if "wheel" not in skip:
        step("wheel", wheel)
    if "deps" not in skip:
        step("deps", deps)
    if "suite" not in skip:
        for tool in ("neuron", "gray_matter", "neurag"):
            step(f"suite:{tool}", suite(tool))
    if "standalone" not in skip:
        step("standalone", standalone)
    if "bench" not in skip:
        step("bench", bench())
        step("bench:procedures", bench("recall_proc.json"))   # ADR-022
        step("bench:mock", bench("recall_mock.json"))         # 8 projects, decoys, quiet turns: a guard, not a judge
    if "mutants" not in skip:
        step("mutants", mutants)
    if "replay" not in skip:
        step("replay", replay)
    if "smoke" not in skip:
        step("smoke (isolated)", smoke(a.oc_turn))
    failed = [r for r in rows if not r[1]]
    print(f"\ngate: {len(rows) - len(failed)}/{len(rows)} ok"
          + (f", skipped {sorted(skip)}" if skip else "")
          + (" — NO PUSH" if failed or skip else " — push allowed"))
    return 1 if failed or skip else 0


if __name__ == "__main__":
    sys.exit(main())
