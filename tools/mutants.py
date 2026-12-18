"""Test the tests: break the code on purpose, one line at a time, and see that a test fails.

    python tools/mutants.py            # exit 0 = every breakage caught
    python tools/mutants.py opening    # only the names containing a word

A test that passes on broken code checks nothing (on 2026-12-15, 3 of 14 breakages went unseen).
Each entry: name, file, the text of today, the broken text, the test file that must notice. A text
that is no longer in the code exactly once FAILS here: the line moved, so decide again what would
break it. Works on a copy; the tree is never edited. Add one entry for each rule worth keeping.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
N, MD = "neuron/src/neuron/server.py", "neuron/src/neuron/models.py"
G, H = "gray_matter/server.py", "gray_matter/memhook.py"
ATOM, WHOLE = "neuron/tests/test_atomization.py", "neuron/tests/test_whole_facts.py"
RECALL, HOOK = "gray_matter/tests/test_hook_recall.py", "gray_matter/tests/test_memhook.py"
MUTANTS = [
    ("arc without a check", N, "if len(found) < 3:", "if len(found) < 2:", ATOM),
    ("arc follows any link", N, 'if k == "comes_from" and s in todo', "if s in todo", ATOM),
    ("drop reason hidden", N, "if _fact_notes and not _facts_in:", "if False:", ATOM),
    ("opening message recalls facts", N, '_opening = bool(arguments.get("_opening"))', "_opening = False", WHOLE),
    ("opening message flashes", G, 'opening = (first and not (around or "").strip())', "opening = (False)", RECALL),
    ("resumed session counts as opening", G, 'opening = (first and not (around or "").strip())', "opening = first", RECALL),
    ("short message recalls facts", G, " or _too_short(q)", "", RECALL),
    ("a pasted error is silenced", G, " and not _SPECIFIC.search(q)", "", RECALL),
    ("a compacted fact stays hidden", H, 'if e.get("isCompactSummary"):\n            seen.clear()', 'if e.get("isCompactSummary"):\n            pass', RECALL),
    ("the daemon outlives the transcript", G, "        flashed.clear()          #", "        pass          #", RECALL),
    ("facts in context are recalled", H, "    ids, far = in_context(entries)\n", "    far = []\n", RECALL),
    ("a far fact comes back whole", N, 'kw, f["id"] in brief)', "kw, False)", WHOLE),
    ("the hook forgets the far facts", H, '"brief": far', '"brief": []', RECALL),
    ("a far fact stays hidden", H, "if now - at < window}", "}", RECALL),
    ("a cited id counts as shown", H, "ids.update(SHOWN_ID.findall(c))", 'ids.update(re.findall(r"#([0-9a-f]{8})", c))', RECALL),
    ("an opened fact is not used", H, "return sorted(shown), sorted(opened | {", "return sorted(shown), sorted(set() | {", HOOK),
    ("measures not counted", H, "|procedure|measure|limit|surprise", "|procedure", HOOK),
    ("recall without its room", G, '"max_tokens": (BUDGET - HOOK_WRAP) // 4}', '"max_tokens": 200}', RECALL),
]


def main(argv: list) -> int:
    todo = [m for m in MUTANTS if not argv or any(a in m[0] for a in argv)]
    bad = 0
    with tempfile.TemporaryDirectory(prefix="gm-mutants-", ignore_cleanup_errors=True) as tmp:
        for tool in ("neuron", "gray_matter"):
            shutil.copytree(REPO / tool, Path(tmp) / tool,
                            ignore=shutil.ignore_patterns("__pycache__", "build", "*.egg-info", "results", ".pytest_cache"))
        for f in ("pyproject.toml", "conftest.py", "pytest.ini"):
            if (REPO / f).exists():
                shutil.copy2(REPO / f, tmp)

        def passes(test: str) -> bool:
            tool, rest = test.split("/", 1)
            cwd, rel = (Path(tmp) / tool, rest) if tool == "neuron" else (Path(tmp), test)
            return subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", rel],
                                  cwd=cwd, capture_output=True).returncode == 0
        for test in sorted({m[4] for m in todo}):       # a test red on good code catches everything
            if not passes(test):
                print(f"RED on the unbroken code: {test}")
                return 1
        for name, file, old, new, test in todo:
            p = Path(tmp) / file
            src = p.read_bytes()
            if src.count(old.encode()) != 1:
                print(f"MOVED: {name}: its text is in {file} {src.count(old.encode())} times")
                bad += 1
                continue
            p.write_bytes(src.replace(old.encode(), new.encode()))
            seen = not passes(test)
            p.write_bytes(src)
            print(f"{'caught' if seen else 'SURVIVED'}: {name}", flush=True)
            bad += not seen
    print(f"{len(todo) - bad}/{len(todo)} breakages noticed")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
