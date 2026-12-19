"""Create three fresh runs. Existing user databases are never overwritten."""

import argparse
import asyncio
from pathlib import Path

from evalharness.cli import brief, describe
from evalharness.compare import compare
from evalharness.dataset import load
from evalharness.report import report
from evalharness.runner import run
from evalharness.store import Store


async def seed(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "runs.sqlite"
    if path.exists() or (folder / "index.html").exists():
        raise SystemExit(
            "Choose a new destination with --out. Demo files already exist."
        )
    store = Store(path)
    try:
        ds = load("cp2000-notices")
        for name, note in [
            ("first-result-baseline", "Return the top result after scope checks."),
            ("local-planner", "Reference planner with evidence and scope checks."),
            (
                "weakened-planner",
                "Deliberate regression. Return the first hit when the exact date or processing time is unknown.",
            ),
        ]:
            print(
                brief(
                    await run(
                        store,
                        ds,
                        name,
                        note=note,
                        baseline=name == "local-planner",
                        fresh=True,
                    )
                )
            )
        good = compare(store.get(1), store.get(2))
        bad = compare(store.get(2), store.get(3))
        print(describe(good), describe(bad), sep="\n")
        if (
            good["verdict"] != "Pass"
            or bad["verdict"] != "Fail"
            or bad["regressed"] != ["S18", "S28"]
        ):
            raise SystemExit("Unexpected gate results. Inspect the database.")
        report(store, 3, folder / "index.html", 2)
        print("Open", folder / "index.html")
    finally:
        store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("build/demo"))
    asyncio.run(seed(parser.parse_args().out))
