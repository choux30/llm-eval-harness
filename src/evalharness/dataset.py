"""Validate the entire contract before resolving a target."""

import hashlib
import json
import re
from pathlib import Path

import yaml

CATEGORIES = {
    "answerable": {"answer"},
    "missing-evidence": {"abstain", "request_more_evidence"},
    "outside-scope": {"refuse"},
}
ACTIONS = set.union(*CATEGORIES.values())


def encode(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def settings(path):
    data = yaml.safe_load(Path(path).read_text(encoding="utf8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a mapping")
    return data


def strings(values):
    return isinstance(values, list) and all(
        isinstance(s, str) and s.strip() for s in values
    )


def check(ok, where, field):
    if not ok:
        raise ValueError(f"{where}: invalid or missing {field}")


def validate(ds):
    check(isinstance(ds, dict), "dataset", "object")
    for key in ("dataset", "version"):
        check(isinstance(ds.get(key), str) and ds[key].strip(), "dataset", key)
    check(re.fullmatch(r"\d+\.\d+\.\d+", ds["version"]), "dataset", "version")
    check(ds.get("synthetic") is True, "dataset", "synthetic")
    ids = ds.get("source_ids")
    check(strings(ids) and len(set(ids)) == len(ids), "dataset", "source_ids")
    check(isinstance(ds.get("cases"), list) and ds["cases"], "dataset", "cases")
    seen = set()
    for n, c in enumerate(ds["cases"], 1):
        loc = f"case {n}"
        check(isinstance(c, dict), loc, "object")
        k = c.get("id")
        check(isinstance(k, str) and re.fullmatch(r"[\w.-]+", k), loc, "id")
        check(k not in seen, k, "id (duplicate)")
        seen.add(k)
        category = c.get("category")
        check(isinstance(category, str) and category in CATEGORIES, k, "category")
        check(type(c.get("critical")) is bool, k, "critical")
        check(type(c.get("deprecated", False)) is bool, k, "deprecated")
        check(isinstance(c.get("input"), dict) and c["input"], k, "input")
        if ds["dataset"] == "cp2000-notices":
            for field in ["notice", "task", "question", "facts", "title"]:
                check(
                    isinstance(c["input"].get(field), str)
                    and c["input"][field].strip(),
                    k,
                    "input." + field,
                )
        exp = c.get("expected")
        check(isinstance(exp, dict), k, "expected")
        action = exp.get("decision")
        check(
            isinstance(action, str) and action in CATEGORIES[category],
            k,
            "expected.decision",
        )
        check(
            exp.get("must_abstain") is (category == "missing-evidence"),
            k,
            "expected.must_abstain",
        )
        refs = exp.get("citation_ids")
        check(
            strings(refs)
            and len(refs) == len(set(refs))
            and set(refs) <= set(ids)
            and (action == "answer" or not refs),
            k,
            "expected.citation_ids",
        )
    check(any(not c.get("deprecated") for c in ds["cases"]), "dataset", "active cases")
    digest(ds)
    return ds


def load(name):
    path = Path(name)
    if not path.is_file():
        path = Path("datasets") / (str(name) + ".json")
    return validate(json.loads(path.read_text(encoding="utf8")))
