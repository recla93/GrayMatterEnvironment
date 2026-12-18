"""The Standalone CI job, locally: each tool's tests from a copy outside the tree.

The CI copies a tool out of the monorepo into a venv where its siblings were
never installed. Here the system Python has all three installed in editable
mode, pointing at this repo, so a copy alone proves nothing: `import neurag`
still finds the repo (02/12: a test that read `neurag/install.*` passed here and
failed in CI). So a throwaway sitecustomize takes the editable installs out of
the interpreter, as if they were never there, and the copies come first; it
rides PYTHONPATH, so the processes the tests start get it too (not a child
started with -I or -E: that one sees the repo).

    python tools/standalone.py               # the three configurations of the CI
    python tools/standalone.py neuron        # just one
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
# The editable installs point at the main checkout, also when this runs in a worktree
# inside it: the paths to take out are all those under the main one (2026-12-18).
MAIN = Path(subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.strip()).resolve().parent
# name -> (the folders copied, the tool whose tests run); as in standalone.yml
CONFIGS = {
    "neuron": (("neuron",), "neuron"),
    "neurag": (("neurag",), "neurag"),
    "gray_matter+neuron": (("gray_matter", "neuron"), "gray_matter"),
}
IGNORE = shutil.ignore_patterns("__pycache__", "build", "*.egg-info", ".pytest_cache")

# site imports sitecustomize after the .pth files: the editable finders are in
# place by then, and this takes them out with every path into the repo.
SITECUSTOMIZE = """import sys
_repo = {repo!r}.lower()
sys.meta_path[:] = [f for f in sys.meta_path
                    if not str(getattr(f, "__module__", "")).startswith("__editable__")]
sys.path[:] = [p for p in sys.path if not p.lower().startswith(_repo)]
"""


def run(name: str) -> tuple[bool, str]:
    folders, tool = CONFIGS[name]
    home = Path(tempfile.mkdtemp(prefix=f"gm-standalone-{tool}-"))
    try:
        boot = home / "_boot"
        boot.mkdir()
        (boot / "sitecustomize.py").write_text(SITECUSTOMIZE.format(repo=str(MAIN)), encoding="utf-8")
        for f in folders:
            shutil.copytree(REPO / f, home / f, ignore=IGNORE)
        roots = [str(home / "neuron" / "src") if f == "neuron" else str(home) for f in folders]
        env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(boot), *roots])}
        env.pop("PYTHONHOME", None)

        def py(*args, cwd=home / tool, timeout=900):
            return subprocess.run([sys.executable, *args], cwd=cwd, env=env, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=timeout)

        # The tool under test comes from the copy, the absent ones from nowhere.
        where = py("-c", "import importlib.util as u;"
                   "print(';'.join(f'{m}={(u.find_spec(m) or type(\"x\",(),{\"origin\":None})).origin}'"
                   " for m in ('neuron','neurag','gray_matter')))", timeout=60).stdout.strip()
        for part in where.split(";"):
            m, _, origin = part.partition("=")
            if (m in folders) != (origin not in ("None", "")) or (m in folders and not origin.startswith(str(home))):
                return False, f"isolation broken: {where}"
        p = py("-m", "pytest", "tests", "-q", "-p", "no:cacheprovider")
        lines = [ln for ln in (p.stdout + p.stderr).splitlines() if ln.strip()]
        failed = [ln for ln in lines if ln.startswith(("FAILED", "ERROR"))]
        return p.returncode == 0, "; ".join(failed[:3] or lines[-1:])
    finally:
        shutil.rmtree(home, ignore_errors=True)


def main(argv: list[str]) -> int:
    bad = 0
    for n in argv or list(CONFIGS):
        ok, detail = run(n)
        bad += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {n:20} {detail}", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
