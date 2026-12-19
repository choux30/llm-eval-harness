"""Compare against the base revision without running the base checkout."""

import json
import subprocess
import sys
from pathlib import Path

from evalharness.dataset import validate


def review(old, new, added_note):
    validate(new)
    if old == new:
        return
    if old:

        def version(ds):
            return tuple(map(int, ds["version"].split(".")))

        if version(new) <= version(old):
            raise ValueError("Increase the dataset version when editing cases.")
        if {r["id"] for r in old["cases"]} - {r["id"] for r in new["cases"]}:
            raise ValueError("Preserve IDs. Mark old cases deprecated.")
    entry = new["dataset"] + " " + new["version"]
    if not any(
        entry in line and len(line.split(entry, 1)[1].strip()) > 8
        for line in added_note
    ):
        raise ValueError(f"Add an explanation after '{entry}' in datasets/CHANGELOG.md")


def main(base):
    def git(*args):
        return subprocess.check_output(["git", *args], text=True)

    old_files = set(git("ls-tree", "-r", "--name-only", base, "datasets/").splitlines())
    files = {p.as_posix() for p in Path("datasets").glob("*.json")}
    if {f for f in old_files if f.endswith(".json")} - files:
        raise ValueError("Existing datasets cannot be deleted or renamed")
    added = [
        line[1:]
        for line in git(
            "diff", base, "HEAD", "--", "datasets/CHANGELOG.md"
        ).splitlines()
        if line.startswith("+")
    ]
    for f in files:
        old = json.loads(git("show", base + ":" + f)) if f in old_files else None
        review(old, json.loads(Path(f).read_text()), added)


if __name__ == "__main__":
    main(sys.argv[1])
