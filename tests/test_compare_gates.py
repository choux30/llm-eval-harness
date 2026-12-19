import json
from copy import deepcopy

import pytest

from evalharness.cli import main
from evalharness.compare import compare
from evalharness.gates import evaluate, limits
from evalharness.report import report


@pytest.mark.parametrize(
    "field,cutoff",
    [("composite", 0.98), ("category", 0.95), ("coverage", 1), ("validity", 1)],
)
@pytest.mark.parametrize("margin", [0.00001, 0, -0.00001])
def test_boundary(trio, field, cutoff, margin):
    before = trio[1]["summary"]
    after = deepcopy(before)
    value = min(1, cutoff + margin)
    if field == "category":
        after["categories"]["answerable"]["exact"]["value"] = value
    elif field == "composite":
        after[field] = value
    else:
        after[field]["value"] = value
    assert evaluate(before, after, 0, limits())["verdict"] == (
        "Fail" if margin < 0 else "Pass"
    )


@pytest.mark.parametrize("cost,status", [(1.49, "Pass"), (1.5, "Pass"), (1.51, "Flag")])
def test_cost_only_flag(trio, cost, status):
    s = trio[1]["summary"]
    result = evaluate(dict(s, cost=1), dict(s, cost=cost), 0, limits())
    assert result["checks"][-1]["status"] == status and result["verdict"] == "Pass"


def test_no_average_override(trio):
    a, b, _ = trio
    assert evaluate(a["summary"], b["summary"], 1, limits())["verdict"] == "Fail"


def test_category_hidden(trio):
    _, b, _ = trio
    x = b["summary"]
    y = deepcopy(x)
    y["categories"]["missing-evidence"]["exact"]["value"] = 0
    assert evaluate(x, y, 0, limits())["verdict"] == "Fail"


def test_no_claims_cannot_bypass_gate(trio):
    s = trio[1]["summary"]
    assert (
        evaluate(s, dict(s, coverage={"value": None, "den": 0}), 0, limits())["verdict"]
        == "Fail"
    )


@pytest.mark.parametrize("key", ["dataset_hash", "weights"])
def test_incompatible(trio, key):
    a, b, _ = trio
    b[key] = None
    with pytest.raises(ValueError):
        compare(a, b)


def test_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("EVAL_DB", str(tmp_path / "cli.sqlite"))
    for t in ("first-result-baseline", "local-planner", "weakened-planner"):
        assert main(["run", "--target", t, "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["target"] == t
    for a, b, rc in ((1, 2, 0), (2, 3, 1), (2, 9, 2), (1, 1, 2)):
        assert main(["gate", "--baseline", str(a), "--candidate", str(b)]) == rc
    assert main(["compare", "--baseline", "2", "--candidate", "3"]) == 0
    assert main(["rescore", "--run", "2"]) == 0
    assert main(["list", "--json"]) == 0
    out = tmp_path / "result.html"
    assert main(["report", "--run", "3", "--out", str(out)]) == 0
    assert "S18" in out.read_text()


def test_variance(tmp_path, capsys):
    assert (
        main(
            ["run", "--db", str(tmp_path / "repeat.sqlite"), "--repeat", "2", "--json"]
        )
        == 0
    )
    r = json.loads(capsys.readouterr().out)
    assert r["exact_variance"] == 0 and r["unstable"] == []
    assert r["runs"][1]["summary"]["cached"] == 0


def test_html_escaping(trio, store, tmp_path):
    artifact = tmp_path / "report.html"
    store.db.execute(
        "UPDATE runs SET metadata=json_set(metadata,'$.note','</script><script>alert(1)</script>') WHERE id=1"
    )
    report(store, 3, artifact)
    html = artifact.read_text()
    assert "</script><script>alert" not in html and "/*__DATA__*/" not in html
