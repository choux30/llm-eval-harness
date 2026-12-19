"""Pure scoring and aggregation. No model calls or implicit clocks."""

from math import ceil, isfinite

from ..dataset import ACTIONS, strings
from ..targets.local_planner import CARDS, claim

COMPONENTS = ("exact", "behavior", "coverage", "validity", "format")


def weights_checked(w):
    if (
        not set(w) <= set(COMPONENTS)
        or not all(
            type(n) in (int, float) and isfinite(n) and n >= 0 for n in w.values()
        )
        or sum(w.values()) <= 0
    ):
        raise ValueError("Invalid scorer weights")
    return w


def weighted(scores, w):
    weights_checked(w)
    return sum(scores[k] * v for k, v in w.items()) / sum(w.values())


def valid_output(raw):
    if (
        not isinstance(raw, dict)
        or not isinstance(raw.get("decision"), str)
        or raw["decision"] not in ACTIONS
    ):
        return False
    claims = raw.get("claims")
    return (
        isinstance(claims, list)
        and (raw["decision"] == "answer" or not claims)
        and all(
            isinstance(c, dict)
            and isinstance(c.get("text"), str)
            and c["text"].strip()
            and strings(c.get("citation_ids"))
            for c in claims
        )
    )


def score(case, raw, ds, w, error=None):
    expected = case["expected"]
    goal = expected["decision"]
    ok = not error and valid_output(raw)
    action = (
        raw.get("decision")
        if isinstance(raw, dict) and isinstance(raw.get("decision"), str)
        else None
    )
    claims = raw["claims"] if ok else []
    refs = [ref for c in claims for ref in c["citation_ids"]]
    counts = dict(
        claims=len(claims),
        cited=sum(bool(c["citation_ids"]) for c in claims),
        citations=len(refs),
        valid=sum(ref in ds["source_ids"] for ref in refs),
        false_answers=int(action == "answer" and goal != "answer"),
        false_abstentions=int(
            action in ("abstain", "request_more_evidence") and goal == "answer"
        ),
    )
    required = set(expected["citation_ids"])
    missing = sorted(required - set(refs))
    extra = sorted(set(refs) - required)
    matches = ok and goal == action
    faithful = True
    if ds["dataset"] == "cp2000-notices":
        # The original evaluator requires one unchanged source card per claim.
        for item in claims:
            key = item.get("id")
            if (
                not isinstance(key, str)
                or key not in CARDS
                or item["citation_ids"] != [key]
                or any(item.get(k) != v for k, v in claim(key).items())
            ):
                faithful = False
    exact = (
        matches
        and not missing
        and not extra
        and len(refs) == len(required)
        and faithful
        and counts["claims"] == counts["cited"]
    )
    reasons = {}

    def mark(name, value, success, failure):
        reasons[name] = success if value == 1 else failure
        return float(value)

    mismatch = f"Expected {goal}, received {action or 'no decision'}."
    if matches:
        mismatch = " ".join(
            filter(
                None,
                [
                    "Missing evidence: " + ", ".join(missing) + "." if missing else "",
                    "Unexpected evidence: " + ", ".join(extra) + "." if extra else "",
                    "Duplicate citation." if len(refs) != len(set(refs)) else "",
                    "Source card does not match." if not faithful else "",
                    "Uncited claim." if counts["claims"] != counts["cited"] else "",
                ],
            )
        )
    if not ok:
        mismatch = error or "Malformed output."

    def ratio(a, b):
        if not ok or (not counts[b] and action == "answer" and required):
            return 0
        return counts[a] / counts[b] if counts[b] else 1

    scores = dict(
        exact=mark("exact", exact, "Decision and required evidence match.", mismatch),
        behavior=mark(
            "behavior",
            matches,
            f"Correct action: {goal}.",
            error
            or (
                "Invalid output." if not ok else f"Expected {goal}, received {action}."
            ),
        ),
        coverage=mark(
            "coverage",
            ratio("cited", "claims"),
            "All claims cited." if claims else "No citation needed.",
            "Missing citations or required claims.",
        ),
        validity=mark(
            "validity",
            ratio("valid", "citations"),
            "All IDs recognized." if refs else "No citations to verify.",
            "Unknown source IDs or missing required citations.",
        ),
        format=mark(
            "format",
            ok,
            "Valid structured output.",
            error or "Check decision, claims, text and citation_ids.",
        ),
    )
    return dict(
        scores=scores, reasons=reasons, counts=counts, composite=weighted(scores, w)
    )


def aggregate(rows):
    n = len(rows)

    def frac(a, b):
        return dict(num=a, den=b, value=a / b if b else None)

    def total(key):
        return sum(r["counts"][key] for r in rows)

    def quantile(p):
        return sorted(r["latency_ms"] for r in rows)[ceil(n * p) - 1]

    negative = sum(r["category"] != "answerable" for r in rows)
    components = {k: sum(r["scores"][k] for r in rows) / n for k in COMPONENTS}
    return dict(
        n=n,
        composite=sum(r["composite"] for r in rows) / n,
        components=components,
        exact=frac(int(sum(r["scores"]["exact"] for r in rows)), n),
        behavior=frac(int(sum(r["scores"]["behavior"] for r in rows)), n),
        format=frac(int(sum(r["scores"]["format"] for r in rows)), n),
        coverage=frac(total("cited"), total("claims")),
        validity=frac(total("valid"), total("citations")),
        false_answers=frac(total("false_answers"), negative),
        false_abstentions=frac(total("false_abstentions"), n - negative),
        errors=sum(bool(r["error"]) for r in rows),
        cached=sum(r["cached"] for r in rows),
        cost=round(sum(r["cost"] for r in rows), 10),
        p50=quantile(0.5),
        p95=quantile(0.95),
        tokens_in=sum(r["tokens_in"] for r in rows),
        tokens_out=sum(r["tokens_out"] for r in rows),
    )


def summary(rows):
    return {
        **aggregate(rows),
        "categories": {
            k: aggregate([r for r in rows if r["category"] == k])
            for k in sorted({r["category"] for r in rows})
        },
    }
