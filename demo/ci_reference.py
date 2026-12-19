"""Replay the original local planner's structured choices for a fixed CI reference."""

import asyncio
import json
from pathlib import Path

from evalharness.dataset import digest, load
from evalharness.runner import run
from evalharness.store import Store
from evalharness.targets import Response
from evalharness.targets.local_planner import claim


def main():
    store = Store("build/ci.sqlite")
    if store.list():
        raise ValueError("Use a fresh CI database")
    ds = load("cp2000-notices")
    choices = json.loads(Path("tests/original_results.json").read_text())["local"]
    by_input = {
        digest(c["input"]): choices[c["id"]]
        for c in ds["cases"]
        if not c.get("deprecated")
    }

    async def replay(input_record):
        decision, refs, _, _ = by_input[digest(input_record)]
        return Response(
            {
                "decision": decision,
                "claims": [dict(**claim(k), citation_ids=[k]) for k in refs],
            }
        )

    cfg = {
        "type": "replay",
        "version": digest(choices),
        "timeout": 30,
        "concurrency": 4,
        "retries": 0,
    }
    asyncio.run(
        run(
            store,
            ds,
            adapter=("original-local-replay", cfg, replay),
            baseline=True,
            note="Frozen local actions and evidence IDs from CP2000 Lab.",
        )
    )
    store.close()


if __name__ == "__main__":
    main()
