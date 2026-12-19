import argparse
import asyncio
import json
import os
import sqlite3
import sys
from pathlib import Path

import yaml

from . import runner
from .compare import compare
from .dataset import load
from .gates import limits
from .report import report
from .store import Store


def brief(r):
    s = r["summary"]

    def count(k):
        x = s[k]
        return f"{x['num']}/{x['den']}"

    return f"#{r['id']} {r['target']} | {r['dataset']} v{r['version']} | exact {count('exact')} | cited {count('coverage')} | composite {s['composite']:.2%} | USD {s['cost']:.4f} (max {r['estimate']:.4f}) | {s['errors']} errors"


def describe(d):
    cats = " | ".join(f"{k} {100 * v:+.2f} pp" for k, v in d["category_deltas"].items())
    lines = [
        f"Gate {d['verdict'].upper()} | #{d['baseline']} to #{d['candidate']} | composite {100 * d['delta']:+.2f} pp",
        cats,
    ]
    for k in ("regressed", "improved", "unchanged"):
        lines.append(f"{k.title()} ({len(d[k])}) " + ", ".join(d[k]))
    for c in d["checks"]:
        if c["status"] in ("Fail", "Flag"):
            lines.append(
                f"{c['status']} | {c['label']} | {c['value']:.6g} (required {c['operator']} {c['limit']})"
            )
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(prog="evalharness")
    commands = p.add_subparsers(dest="cmd", required=True)
    for cmd in ("run", "list", "compare", "gate", "report", "rescore"):
        q = commands.add_parser(cmd)
        q.add_argument("--db", default=os.getenv("EVAL_DB", "eval.sqlite"))
        q.add_argument("--json", action="store_true")
        if cmd in ("run", "list"):
            q.add_argument(
                "--dataset", default="cp2000-notices" if cmd == "run" else None
            )
        if cmd == "run":
            q.add_argument("--target", default="local-planner")
            q.add_argument("--note", default="")
            q.add_argument("--baseline", action="store_true")
            q.add_argument("--fresh", action="store_true")
            q.add_argument("--repeat", type=int, default=1)
        if cmd in ("compare", "gate", "report"):
            q.add_argument("--baseline", type=int, required=cmd != "report")
            q.add_argument("--gates", default="config/gates.yaml")
        if cmd in ("compare", "gate"):
            q.add_argument("--candidate", type=int, required=True)
        if cmd in ("report", "rescore"):
            q.add_argument("--run", required=True, type=int)
        if cmd == "report":
            q.add_argument("--format", choices=["html"], default="html")
            q.add_argument("--out", default="report.html")
    a = p.parse_args(argv)
    code = 0
    db = None
    try:
        db = Store(a.db)
        if a.cmd == "run":
            if not 1 <= a.repeat <= 100:
                raise ValueError("Repeat must be between 1 and 100")
            ds = load(a.dataset)
            items = [
                asyncio.run(
                    runner.run(
                        db,
                        ds,
                        a.target,
                        note=a.note,
                        baseline=a.baseline,
                        fresh=a.fresh or a.repeat > 1,
                    )
                )
                for _ in range(a.repeat)
            ]
            message = "\n".join(map(brief, items))
            result = items[0]
            if a.repeat > 1:
                import statistics

                values = [r["summary"]["exact"]["value"] for r in items]
                series = [
                    [row["scores"]["exact"] for row in db.get(r["id"])["rows"]]
                    for r in items
                ]
                unstable = [
                    row["id"]
                    for row, x in zip(db.get(items[0]["id"])["rows"], zip(*series))
                    if len(set(x)) > 1
                ]
                result = dict(
                    runs=items,
                    exact_variance=statistics.pvariance(values),
                    unstable=unstable,
                )
                message += f"\nExact variance {result['exact_variance']:.6f} | Unstable {unstable}"
            elif result["config"]["type"] == "http":
                message += "\nSingle sample. Use --repeat 3 to measure variance."
        elif a.cmd == "list":
            result = db.list(a.dataset)
            message = "\n".join(map(brief, result)) or "No runs."
        elif a.cmd == "rescore":
            result = runner.rescore(db, a.run)
            message = brief(result)
        elif a.cmd == "report":
            if Path(a.out).resolve() == Path(a.db).resolve():
                raise ValueError("Report cannot overwrite the database")
            result = report(db, a.run, a.out, a.baseline, limits(a.gates))
            message = f"Wrote {a.out} with {result['runs']} compatible runs."
        else:
            result = compare(db.get(a.baseline), db.get(a.candidate), limits(a.gates))
            message = describe(result)
            code = int(a.cmd == "gate" and result["verdict"] == "Fail")
        print(json.dumps(result, allow_nan=False) if a.json else message)
        return code
    except (
        ValueError,
        TypeError,
        KeyError,
        OSError,
        sqlite3.Error,
        yaml.YAMLError,
    ) as err:
        message = (
            "Invalid YAML configuration"
            if isinstance(err, yaml.YAMLError)
            else str(err)
        )
        print(
            json.dumps({"error": message}) if a.json else f"Error: {message}",
            file=sys.stderr,
        )
        return 2
    finally:
        if db:
            db.close()


if __name__ == "__main__":
    sys.exit(main())
