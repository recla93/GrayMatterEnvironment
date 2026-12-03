"""Rebuild the Gray Matter wheel that Neuron and NeuRAG carry for offline installs.

Any change under gray_matter/ makes it stale, and test_gm_vendor_wheel fails
until it is rebuilt (by hand three times on 03/12). One command:

    python tools/vendor_wheel.py
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TARGETS = (REPO / "neuron" / "src" / "neuron" / "_gm_vendor", REPO / "neurag" / "_gm_vendor")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="gm-wheel-") as out:
        p = subprocess.run([sys.executable, "-m", "pip", "wheel", str(REPO / "gray_matter"), "--no-deps",
                            "--no-build-isolation", "-q", "-w", out], capture_output=True, text=True)
        wheels = list(Path(out).glob("gray_matter-*.whl"))
        if p.returncode or len(wheels) != 1:
            print(p.stdout + p.stderr)
            return 1
        data = wheels[0].read_bytes()
        for t in TARGETS:
            for old in t.glob("gray_matter-*.whl"):   # one wheel per folder: the newest is the one
                old.unlink()
            (t / wheels[0].name).write_bytes(data)
            print(f"{wheels[0].name} -> {t.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
