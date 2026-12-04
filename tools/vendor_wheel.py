"""Rebuild the Gray Matter wheel that Neuron and NeuRAG carry for offline installs.

Any change under gray_matter/ makes it stale, and test_gm_vendor_wheel fails
until it is rebuilt (by hand three times on 03/12). One command:

    python tools/vendor_wheel.py

tools/gate.py runs it first, so a release never starts from a stale wheel.
build/ is wiped before building: setuptools reuses build/lib, and a module
deleted from the tree kept shipping (b75983b). A wheel whose files equal the
new build is left untouched, so a rebuild with nothing new changes no file.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TARGETS = (REPO / "neuron" / "src" / "neuron" / "_gm_vendor", REPO / "neurag" / "_gm_vendor")


def _files(whl: Path) -> dict:
    with zipfile.ZipFile(whl) as z:
        return {n: z.read(n) for n in z.namelist()}


def main() -> int:
    shutil.rmtree(REPO / "gray_matter" / "build", ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix="gm-wheel-") as out:
        p = subprocess.run([sys.executable, "-m", "pip", "wheel", str(REPO / "gray_matter"), "--no-deps",
                            "--no-build-isolation", "-q", "-w", out], capture_output=True, text=True)
        wheels = list(Path(out).glob("gray_matter-*.whl"))
        if p.returncode or len(wheels) != 1:
            print(p.stdout + p.stderr)
            return 1
        new = wheels[0]
        content = _files(new)
        for t in TARGETS:
            old = list(t.glob("gray_matter-*.whl"))
            if [o.name for o in old] == [new.name] and _files(old[0]) == content:
                print(f"{new.name} in {t.relative_to(REPO)}: up to date")
                continue
            for o in old:   # one wheel per folder: the newest is the one
                o.unlink()
            shutil.copyfile(new, t / new.name)
            print(f"{new.name} -> {t.relative_to(REPO)}: rebuilt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
