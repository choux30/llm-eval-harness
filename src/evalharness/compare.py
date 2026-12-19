from .gates import evaluate, limits


def compare(a, b, g=None):
    if a["id"] == b["id"]:
        raise ValueError("Select two different runs")
    if a["dataset_hash"] != b["dataset_hash"]:
        raise ValueError(
            "Different dataset snapshots. Rerun both targets on one version."
        )
    if a["weights"] != b["weights"]:
        raise ValueError("Scoring weights differ. Rescore both runs first.")
    previous = {r["id"]: r for r in a["rows"]}
    groups = {k: [] for k in ("regressed", "improved", "unchanged")}
    diffs = []
    for row in sorted(b["rows"], key=lambda x: (not x["critical"], x["id"])):
        cid = row["id"]
        old = previous[cid]
        down = [k for k, v in row["scores"].items() if v < old["scores"][k]]
        up = [k for k, v in row["scores"].items() if v > old["scores"][k]]
        kind = "regressed" if down else "improved" if up else "unchanged"
        groups[kind].append(cid)
        diffs.append(
            dict(
                id=cid,
                kind=kind,
                down=down,
                up=up,
                delta=row["composite"] - old["composite"],
                critical=row["critical"],
                category=row["category"],
            )
        )
    count = sum(d["kind"] == "regressed" and d["critical"] for d in diffs)
    x, y = a["summary"], b["summary"]
    return dict(
        baseline=a["id"],
        candidate=b["id"],
        **groups,
        critical=count,
        diffs=diffs,
        delta=y["composite"] - x["composite"],
        category_deltas={
            k: y["categories"][k]["exact"]["value"] - v["exact"]["value"]
            for k, v in x["categories"].items()
        },
        **evaluate(x, y, count, g or limits()),
    )
