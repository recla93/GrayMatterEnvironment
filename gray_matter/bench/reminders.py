"""SELF's fourth mirror indicator, offline: the Stop reminders a model let pass.

The memory hook ends a working turn that saved no fact with a reminder ("No
fact saved this turn"). Per session this counts the reminders and how many
were followed by no saved fact before the next user message: the model said
"nothing to keep" or ignored it. The two are not told apart: a high share is
the signal, read on the transcripts it comes from.

It never calls a model and never touches the memory: it only reads files.

    python gray_matter/bench/reminders.py                       # every project
    python gray_matter/bench/reminders.py --project GrayMatter  # name filter
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# The rules of a saved fact live in the hook; loaded by path, as ledger.py does.
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("gm_memhook", Path(__file__).resolve().parents[1] / "memhook.py")
_mh = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_mh)

REMINDER = "No fact saved this turn"


def _is_reminder(e: dict) -> bool:
    a = e.get("attachment") or {}
    return (a.get("type") == "hook_blocking_error" and a.get("hookEvent") == "Stop"
            and REMINDER in json.dumps(a.get("blockingError"), ensure_ascii=False))


def session(entries: list) -> "tuple[int, int]":
    """(reminders, let pass): a reminder passes when no fact is saved before
    the next user message, the next reminder or the end of the transcript."""
    total = passed = 0
    pending, asked = False, set()
    for e in entries:
        if _is_reminder(e):
            passed += pending
            total, pending, asked = total + 1, True, set()
        elif not pending:
            continue
        elif _mh._is_user_turn(e):
            passed, pending = passed + 1, False
        elif e.get("type") == "assistant":
            asked |= {b.get("id") for b in _mh._blocks(e) if _mh._wrote_fact(b)}
        elif e.get("type") == "user" and any(
                b.get("type") == "tool_result" and b.get("tool_use_id") in asked
                and _mh.SAVED.search(json.dumps(b.get("content"), ensure_ascii=False))
                for b in _mh._blocks(e)):
            pending = False
    return total, passed + pending


def _read(path: Path) -> list:
    out = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=os.path.expanduser("~/.claude/projects"))
    ap.add_argument("--project", default="", help="substring of the project folder name")
    a = ap.parse_args(argv)
    rows = []
    for p in sorted(Path(a.root).glob("*/*.jsonl")):
        if a.project.lower() in p.parent.name.lower():
            n, k = session(_read(p))
            if n:
                rows.append((p.stem[:8], n, k))
    for sid, n, k in rows:
        print(f"{sid}  reminders {n:3d}  let pass {k:3d}  ({k / n:.0%})")
    n, k = sum(r[1] for r in rows), sum(r[2] for r in rows)
    print(f"total: {len(rows)} sessions, {n} reminders, {k} let pass" + (f" ({k / n:.0%})" if n else ""))
    return 0


def _demo() -> None:
    rem = {"attachment": {"type": "hook_blocking_error", "hookEvent": "Stop",
                          "blockingError": {"blockingError": "[memory] No fact saved this turn."}}}
    user = {"type": "user", "message": {"content": "next"}}
    fact = {"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "t1", "name": "mcp__gray-matter__store_turn", "input": {"handoff": "x"}}]}}
    saved = {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "facts: 1 saved — #abcd1234 progress"}]}}
    said = {"type": "assistant", "message": {"content": [{"type": "text", "text": "Nothing to keep."}]}}
    assert session([user, rem, fact, saved, user]) == (1, 0)
    assert session([user, rem, said, user]) == (1, 1)
    assert session([user, rem, said, rem, fact, saved]) == (2, 1)
    assert session([user, rem, said]) == (1, 1), "the end of the transcript closes it"


if __name__ == "__main__":
    if "--demo" in sys.argv:
        _demo()
        print("ok")
    else:
        sys.exit(main())
