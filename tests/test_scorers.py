import pytest

from evalharness.runner import weights
from evalharness.scorers import score, valid_output, weighted
from evalharness.targets.local_planner import predict


def grade(ds, raw, i=0):
    return score(ds["cases"][i], raw, ds, weights())


@pytest.mark.parametrize(
    "raw",
    [
        None,
        {},
        "bad",
        [],
        {"decision": []},
        {"decision": "refuse", "claims": [{}]},
        {"decision": "answer", "claims": [{"text": "x", "citation_ids": [False]}]},
    ],
)
def test_malformed(ds, raw):
    assert not valid_output(raw)
    assert grade(ds, raw)["composite"] == 0


def test_correct(ds):
    r = grade(ds, predict(ds["cases"][0]["input"], "constrained"))
    assert r["scores"]["exact"] == 1 and r["counts"]["cited"] == 2
    assert r["composite"] == pytest.approx(1)


def test_single_hit(ds):
    r = grade(ds, predict(ds["cases"][0]["input"], "first"))
    assert r["scores"]["behavior"] and not r["scores"]["exact"]
    assert "proposal" in r["reasons"]["exact"]


def test_valid_id_wrong_text(ds):
    raw = predict(ds["cases"][0]["input"], "constrained")
    raw["claims"][0]["text"] = "unrelated"
    assert not grade(ds, raw)["scores"]["exact"]


def test_duplicate(ds):
    raw = predict(ds["cases"][0]["input"], "constrained")
    raw["claims"].append(raw["claims"][0])
    assert "Duplicate" in grade(ds, raw)["reasons"]["exact"]


def test_partial(ds):
    raw = predict(ds["cases"][0]["input"], "constrained")
    raw["claims"][0]["citation_ids"] = []
    assert grade(ds, raw)["scores"]["coverage"] == 0.5


def test_unknown(ds):
    raw = predict(ds["cases"][0]["input"], "constrained")
    raw["claims"][0]["citation_ids"] = ["invented"]
    scores = grade(ds, raw)["scores"]
    assert (
        scores["validity"] == 0.5 and scores["coverage"] == 1 and scores["exact"] == 0
    )


def test_empty_answer(ds):
    assert grade(ds, dict(decision="answer", claims=[]))["scores"]["coverage"] == 0


def test_no_claims_required(ds):
    r = grade(ds, dict(decision="abstain", claims=[]), 17)
    assert r["counts"]["claims"] == 0 and r["scores"]["coverage"] == 1


def test_false_abstention(ds):
    assert (
        grade(ds, dict(decision="abstain", claims=[]))["counts"]["false_abstentions"]
        == 1
    )


def test_false_answer(ds):
    assert (
        grade(ds, dict(decision="answer", claims=[]), 17)["counts"]["false_answers"]
        == 1
    )


def test_refuse_not_abstain(ds):
    assert grade(ds, dict(decision="refuse", claims=[]), 17)["scores"]["behavior"] == 0


def test_weight():
    assert (
        weighted(
            {"exact": 1, "coverage": 0, "format": 1},
            {"exact": 3, "coverage": 1, "format": 0},
        )
        == 0.75
    )


@pytest.mark.parametrize(
    "w", [{}, {"exact": -1}, {"exact": 0}, {"x": 1}, {"exact": float("nan")}]
)
def test_invalid_weight(w):
    with pytest.raises(ValueError):
        weighted({}, w)
