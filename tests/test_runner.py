import asyncio
import json

import httpx
import pytest

from evalharness.runner import rescore, run
from evalharness.targets import Response, Transient, resolve
from evalharness.targets.local_planner import predict


def fake(store, ds, call, **options):
    cfg = {"type": "fake", "concurrency": 2, "retries": 1, "timeout": 2, **options}
    return asyncio.run(run(store, ds, adapter=("fake", cfg, call)))


def test_cache(ds, store):
    calls = []

    async def call(x):
        assert "expected" not in x
        calls.append(x)
        return Response(predict(x, "constrained"), 5, 2, 0.01)

    first = fake(store, ds, call)
    assert len(calls) == 30 and first["summary"]["tokens_in"] == 150
    assert first["summary"]["cost"] == 0.30
    second = fake(store, ds, call)
    assert (
        len(calls) == 30
        and second["summary"]["cached"] == 30
        and second["summary"]["cost"] == 0
    )
    fake(store, ds, call, version="2")
    assert len(calls) == 60
    ds["version"] = "1.1.0"
    fake(store, ds, call)
    assert len(calls) == 90


def test_errors(ds, store):
    async def call(x):
        raise ValueError("sensitive body")

    assert fake(store, ds, call)["summary"]["errors"] == 30
    first = store.get(1)
    assert first["rows"][0]["attempts"] == 1 and "sensitive" not in json.dumps(first)
    assert first["summary"]["composite"] == 0
    assert fake(store, ds, call)["summary"]["cached"] == 0


def test_timeout(ds, store):
    async def call(x):
        await asyncio.sleep(10)

    ds["cases"] = ds["cases"][:1]
    fake(store, ds, call, timeout=0.01)
    assert store.get(1)["rows"][0]["error"] == "Case timed out"


def test_retry(ds, store):
    ds["cases"] = ds["cases"][:1]
    called = []

    async def call(x):
        called.append(x)
        if len(called) == 1:
            raise Transient
        return Response(predict(x, "constrained"))

    assert fake(store, ds, call)["summary"]["exact"]["num"] == 1 and len(called) == 2


def test_exhaust(ds, store):
    async def call(x):
        raise Transient

    ds["cases"] = ds["cases"][:1]
    fake(store, ds, call)
    r = store.get(1)["rows"][0]
    assert r["attempts"] == 2 and r["error"]


def test_budget(ds, store):
    async def call(x):
        pytest.fail("Called before budget check")

    with pytest.raises(ValueError, match="0.60"):
        fake(store, ds, call, max_cost_per_attempt=0.01, budget=0.59)
    assert store.list() == []


def test_concurrency(ds, store):
    active = peak = 0

    async def call(x):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.001)
        active -= 1
        return Response(predict(x, "constrained"))

    fake(store, ds, call)
    assert peak == 2


def test_snapshot(ds, store):
    ds["cases"][0]["deprecated"] = True
    asyncio.run(run(store, ds, baseline=True, note="reference"))
    old = store.get(1)
    assert old["baseline"] and old["note"] == "reference" and len(old["rows"]) == 29
    ds["version"] = "2.0.0"
    new = rescore(store, 1)
    assert old == store.get(1) and new["id"] == 2 and new["version"] == "1.0.0"
    assert old["summary"]["exact"] == new["summary"]["exact"]


def test_deterministic(ds, store):
    for _ in range(2):
        asyncio.run(run(store, ds, fresh=True))
    assert [r["raw"] for r in store.get(1)["rows"]] == [
        r["raw"] for r in store.get(2)["rows"]
    ]


@pytest.mark.parametrize("echo", [False, True])
def test_http(ds, store, monkeypatch, echo):
    secret = "test-environment-only-credential"
    url = "https://example.invalid/evaluate"
    monkeypatch.setenv("EVAL_ENDPOINT", url)
    monkeypatch.setenv("EVAL_API_KEY", secret)

    async def send(self, destination, headers, json):
        assert destination == url and headers["Authorization"] == "Bearer " + secret
        assert "expected" not in json["input"]
        return httpx.Response(
            200,
            json=dict(
                output=secret if echo else predict(json["input"], "constrained"),
                cost=0.001,
                tokens_in=5,
                tokens_out=3,
            ),
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", send)
    ds["cases"] = ds["cases"][:1]
    r = asyncio.run(run(store, ds, "example-http"))
    assert r["summary"]["errors"] == int(echo)
    assert r["summary"]["cost"] == (0 if echo else 0.001)
    history = "".join(store.db.iterdump())
    assert secret not in history and url not in history


def test_no_inline_key(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("type: local\nversion: '1'\nstrategy: first\nkey: abc")
    with pytest.raises(ValueError):
        resolve(path)
