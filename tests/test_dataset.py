import json

import pytest

from evalharness.dataset import digest, validate


def test_counts(ds):
    assert len(ds["cases"]) == 30
    assert sum(c["critical"] for c in ds["cases"]) == 6
    assert len(ds["source_ids"]) == 20


@pytest.mark.parametrize("key", ["category", "critical", "input", "expected"])
def test_missing(ds, key):
    ds["cases"][0].pop(key)
    with pytest.raises(ValueError, match="S01.*" + key):
        validate(ds)


@pytest.mark.parametrize(
    "key,value",
    [
        ("category", "unexpected"),
        ("critical", 1),
        ("deprecated", "yes"),
        ("id", "S02"),
        ("input", {}),
        ("expected", []),
    ],
)
def test_bad_case(ds, key, value):
    ds["cases"][0][key] = value
    with pytest.raises(ValueError, match=key):
        validate(ds)


@pytest.mark.parametrize(
    "key,value",
    [
        ("must_abstain", True),
        ("decision", "abstain"),
        ("citation_ids", ["missing"]),
        ("citation_ids", ["date", "date"]),
    ],
)
def test_expectation(ds, key, value):
    ds["cases"][0]["expected"][key] = value
    with pytest.raises(ValueError, match="S01.*" + key):
        validate(ds)


@pytest.mark.parametrize(
    "key,value",
    [
        ("version", "1"),
        ("dataset", ""),
        ("synthetic", False),
        ("cases", []),
        ("source_ids", None),
    ],
)
def test_root(ds, key, value):
    ds[key] = value
    with pytest.raises(ValueError, match=key):
        validate(ds)


def test_hash(ds):
    before = digest(ds)
    assert before == digest(json.loads(json.dumps(ds, indent=4, sort_keys=True)))
    ds["cases"][3]["input"]["title"] += "!"
    assert before != digest(ds)
