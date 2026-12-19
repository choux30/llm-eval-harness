"""Inclusive limits on unrounded values, allowing floating point noise."""

import math

from .dataset import check, settings


def limits(path="config/gates.yaml"):
    cfg = settings(path).get("gates")
    keys = {
        "composite_drop_max",
        "category_drop_max",
        "critical_regressions_max",
        "citation_coverage_min",
        "citation_validity_min",
        "cost_increase_max_pct",
    }
    check(isinstance(cfg, dict) and set(cfg) == keys, "gates", "threshold keys")
    for k, v in cfg.items():
        check(
            type(v) in (int, float)
            and math.isfinite(v)
            and v >= 0
            and (k in ("cost_increase_max_pct", "critical_regressions_max") or v <= 1),
            "gates",
            k,
        )
    check(
        type(cfg["critical_regressions_max"]) is int,
        "gates",
        "critical_regressions_max",
    )
    return cfg


def evaluate(a, b, critical, g):
    checks = []

    def add(label, value, limit, unit="points", minimum=False, flag=False):
        if unit in ("points", "percent"):
            value = max(0, value)
        ok = value is None or (
            value >= limit - 1e-12 if minimum else value <= limit + 1e-12
        )
        status = (
            "N/A" if value is None else "Pass" if ok else "Flag" if flag else "Fail"
        )
        checks.append(
            dict(
                label=label,
                value=value,
                limit=limit,
                operator="≥" if minimum else "≤",
                unit=unit,
                status=status,
            )
        )

    add("Composite drop", a["composite"] - b["composite"], g["composite_drop_max"])
    for k, prev in a["categories"].items():
        add(
            k,
            prev["exact"]["value"] - b["categories"][k]["exact"]["value"],
            g["category_drop_max"],
        )
    add("Critical regressions", critical, g["critical_regressions_max"], "cases")
    for key in ("coverage", "validity"):
        value = b[key]["value"]
        if value is None and (a[key]["den"] or b["categories"].get("answerable")):
            value = 0
        add("Citation " + key, value, g["citation_" + key + "_min"], "rate", True)
    add("Case errors", b["errors"], 0, "cases")
    if a["cost"]:
        add(
            "Cost increase",
            100 * (b["cost"] / a["cost"] - 1),
            g["cost_increase_max_pct"],
            "percent",
            flag=True,
        )
    else:
        add("Cost from zero", b["cost"], 0, "usd", flag=True)
    return dict(
        verdict="Fail" if any(x["status"] == "Fail" for x in checks) else "Pass",
        checks=checks,
    )
