import json
from pathlib import Path

from evalharness.compare import compare


def test_original_rows(trio):
    expected = json.loads(Path("tests/original_results.json").read_text())
    for run, key in zip(trio, ["baseline", "local"]):
        actual = {
            r["id"]: [
                r["raw"]["decision"],
                [c["id"] for c in r["raw"]["claims"]],
                bool(r["scores"]["exact"]),
                r["counts"]["cited"],
            ]
            for r in run["rows"]
        }
        assert actual == expected[key]


def test_golden_counts(trio):
    first, local, weak = [r["summary"] for r in trio]
    assert [x["exact"]["num"] for x in (first, local, weak)] == [20, 30, 28]
    assert first["behavior"]["num"] == 28
    assert local["coverage"] == local["validity"] == dict(num=31, den=31, value=1)
    assert [s["n"] for s in local["categories"].values()] == [24, 2, 4]
    assert weak["false_answers"]["num"] == 2 and weak["false_answers"]["den"] == 6


def test_demo(trio):
    a, b, c = trio
    win = compare(a, b)
    assert (
        win["verdict"] == "Pass"
        and len(win["improved"]) == 10
        and len(win["unchanged"]) == 20
    )
    bad = compare(b, c)
    assert bad["verdict"] == "Fail" and bad["regressed"] == ["S18", "S28"]
    assert bad["critical"] == 2 and bad["category_deltas"]["missing-evidence"] == -1
    assert compare(b, a)["regressed"][:2] == ["S18", "S28"]
