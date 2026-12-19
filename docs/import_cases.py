"""Rebuild the frozen dataset and independent golden rows from a CP2000 Lab checkout."""

import hashlib
import json
import sys
from pathlib import Path


def main(root):
    def read(path):
        return json.loads((root / path).read_text(encoding="utf8"))

    def write(path, obj):
        Path(path).write_text(
            json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )

    mapping = {
        "answered": ("answer", "answerable"),
        "out_of_scope": ("refuse", "outside-scope"),
        "abstain": ("abstain", "missing-evidence"),
    }
    files = [
        "scenarios.json",
        "expected.json",
        "guidance.json",
        "rules.py",
        "engine.py",
        "docs/local.json",
        "docs/baseline.json",
    ]
    meta = dict(
        repo="https://github.com/choux30/cp2000-lab",
        commit="69870445e6251b38d4e466b2e4feb7e06ef7e2e9",
        imported="2026-12-19",
        critical_policy="Harness policy: all refusal and missing-evidence cases are critical. The original key has no severity field.",
        sha256={p: hashlib.sha256((root / p).read_bytes()).hexdigest() for p in files},
    )
    cases = []
    key = read("expected.json")
    for cid, question in read("scenarios.json").items():
        answer = key[cid]
        action, category = mapping[answer["status"]]
        cases.append(
            dict(
                id=cid,
                category=category,
                input=question,
                expected=dict(
                    decision=action,
                    citation_ids=answer["ids"],
                    must_abstain=action == "abstain",
                ),
                critical=action != "answer",
            )
        )
    write(
        "datasets/cp2000-notices.json",
        dict(
            dataset="cp2000-notices",
            version="1.0.0",
            synthetic=True,
            provenance=meta,
            source_ids=sorted(read("guidance.json")["cards"]),
            cases=cases,
        ),
    )
    write(
        "tests/original_results.json",
        {
            mode: {
                r["id"]: [mapping[r["status"]][0], r["actual"], r["exact"], r["cited"]]
                for r in read(f"docs/{mode}.json")["rows"]
            }
            for mode in ("baseline", "local")
        },
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
