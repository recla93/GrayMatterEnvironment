"""The notes of a release: its version's section of the tool's CHANGELOG, then
the compare link to the previous release of the SAME tool.

    python tools/release_notes.py neuron neuron-v7.1.0                   # umbrella repo
    python tools/release_notes.py neuron neuron-v7.1.0 recla93/Neuron    # its mirror (tags vX)

GitHub's generated notes did two things wrong here: the page showed only a
"Full Changelog" link, and on the umbrella repo that link compared against the
newest tag of ANY tool (neuron-v7.1.0 against gray_matter-v1.11.0). A tag with
no CHANGELOG section fails: a release says what it changes.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UMBRELLA = "recla93/GrayMatterEnvironment"


def section(changelog: str, version: str) -> str:
    """The body under '## <version>', up to the next '## ' heading."""
    m = re.search(r"^## %s\b.*?\n(.*?)(?=^## |\Z)" % re.escape(version), changelog, re.M | re.S)
    return m.group(1).strip() if m else ""


def previous(tag: str) -> str:
    """The release before ``tag`` among the tags of the same tool, or ''."""
    prefix = tag.rsplit("-v", 1)[0]
    tags = subprocess.run(["git", "tag", "--list", prefix + "-v*", "--sort=-v:refname"],
                          cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    return tags[tags.index(tag) + 1] if tag in tags and tags.index(tag) + 1 < len(tags) else ""


def notes(folder: str, tag: str, mirror: str = "") -> str:
    version = tag.rsplit("-v", 1)[1]
    body = section((ROOT / folder / "CHANGELOG.md").read_text(encoding="utf-8"), version)
    if not body:
        sys.exit("no '## %s' section in %s/CHANGELOG.md" % (version, folder))
    prev = previous(tag)
    if prev:
        old = prev.rsplit("-v", 1)[1]
        link = ("https://github.com/%s/compare/v%s...v%s" % (mirror, old, version) if mirror
                else "https://github.com/%s/compare/%s...%s" % (UMBRELLA, prev, tag))
        body += "\n\n**Full Changelog**: " + link
    return body + "\n"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(notes(*sys.argv[1:4]), end="")
