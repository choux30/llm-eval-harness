from pathlib import Path

from .compare import compare
from .dataset import encode
from .gates import limits


def report(store, rid, out, baseline=None, g=None):
    run = store.get(rid)
    runs = [
        store.get(r["id"])
        for r in store.list(run["dataset"])
        if r["dataset_hash"] == run["dataset_hash"] and r["weights"] == run["weights"]
    ]
    if baseline is None:
        others = [r for r in runs if r["id"] < rid]
        baseline = next(
            (r["id"] for r in others if r["baseline"]),
            others[0]["id"] if others else None,
        )
    g = g or limits()
    if baseline is not None:
        compare(store.get(baseline), run, g)
    comparisons = [compare(a, b, g) for a in runs for b in runs if a["id"] != b["id"]]
    for item in runs:
        item.pop("snapshot")
    data = dict(
        runs=runs,
        comparisons=comparisons,
        dataset=run["snapshot"],
        candidate=rid,
        baseline=baseline,
    )
    html = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    Path(out).write_text(
        html.replace("/*__DATA__*/", encode(data).replace("<", r"\u003c")),
        encoding="utf8",
    )
    return dict(path=str(out), runs=len(runs), candidate=rid, baseline=baseline)
