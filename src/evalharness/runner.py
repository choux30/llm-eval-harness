"""A bounded batch and immutable rescoring of stored snapshots."""

import asyncio
import subprocess
from datetime import UTC, datetime
from decimal import Decimal
from time import perf_counter

from .dataset import digest, encode, settings, validate
from .scorers import score, summary, weights_checked
from .targets import Response, Transient, resolve


def now():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def weights():
    return weights_checked(settings("config/weights.yaml"))


async def run(
    store,
    ds,
    target="local-planner",
    *,
    note="",
    baseline=False,
    fresh=False,
    adapter=None,
):
    validate(ds)
    w = weights()
    name, cfg, call = adapter or resolve(target)
    if not adapter and cfg["type"] == "local" and ds["dataset"] != "cp2000-notices":
        raise ValueError("Choose an HTTP target or an adapter for this dataset")
    dh, ch = digest(ds), digest(cfg)
    cached = {} if fresh else store.cached(dh, ch)
    cases = [c for c in ds["cases"] if not c.get("deprecated")]
    count = sum(c["id"] not in cached for c in cases)
    estimate = (
        Decimal(str(cfg.get("max_cost_per_attempt", 0))) * count * (1 + cfg["retries"])
    )
    if "budget" in cfg and estimate > Decimal(str(cfg["budget"])):
        raise ValueError(
            "Estimated maximum $"
            + str(estimate)
            + " exceeds budget $"
            + str(cfg["budget"])
            + ". No calls made."
        )
    started = now()
    git = commit()
    start = perf_counter()
    slots = asyncio.Semaphore(cfg["concurrency"])

    async def one(c):
        cid = c["id"]
        hit = cid in cached
        attempts = 0
        error = None
        result = Response(None)
        async with slots:
            t = perf_counter()
            if hit:
                result = Response(cached[cid])
            else:
                try:
                    async with asyncio.timeout(cfg["timeout"]):
                        for attempt in range(1 + cfg["retries"]):
                            attempts += 1
                            try:
                                output = await call(c["input"])
                                encode(output.output)
                                result = output
                                break
                            except Transient:
                                if attempt == cfg["retries"]:
                                    raise
                                await asyncio.sleep(0.05 * 2**attempt)
                except TimeoutError:
                    error = "Case timed out"
                except Transient:
                    error = "Transient failure after retries"
                except Exception:
                    error = "Target failed"
            elapsed = round((perf_counter() - t) * 1000, 3)
        return dict(
            id=cid,
            category=c["category"],
            critical=c["critical"],
            raw=result.output,
            latency_ms=elapsed,
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            cost=result.cost,
            cached=hit,
            attempts=attempts,
            error=error,
            **score(c, result.output, ds, w, error),
        )

    rows = await asyncio.gather(*(one(c) for c in cases))
    meta = dict(
        dataset=ds["dataset"],
        version=ds["version"],
        dataset_hash=dh,
        target=name,
        config=cfg,
        config_hash=ch,
        started=started,
        finished=now(),
        duration_ms=round(1000 * (perf_counter() - start), 2),
        git=git,
        note=note,
        baseline=baseline,
        status="completed",
        estimate=float(estimate),
        summary=summary(rows),
        weights=w,
    )
    return store.save(meta, ds, rows)


def rescore(store, rid):
    run = store.get(rid)
    ds = run.pop("snapshot")
    cases = {c["id"]: c for c in ds["cases"]}
    w = weights()
    rows = run.pop("rows")
    run.pop("id")
    started = now()
    t = perf_counter()
    for r in rows:
        r.update(score(cases[r["id"]], r["raw"], ds, w, r["error"]))
        r.update(
            cost=0, tokens_in=0, tokens_out=0, attempts=0, cached=True, latency_ms=0
        )
    run.update(
        started=started,
        finished=now(),
        duration_ms=round(1000 * (perf_counter() - t), 2),
        estimate=0,
        weights=w,
        summary=summary(rows),
        note=f"Rescored run {rid}",
        parent=rid,
        git=commit(),
        baseline=False,
    )
    return store.save(run, ds, rows)
