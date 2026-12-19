"""Targets receive only case input and return a response with optional usage."""

import hashlib
import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

import httpx

from ..dataset import check, encode, settings
from .local_planner import predict


@dataclass
class Response:
    output: object
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0


class Target(Protocol):
    async def __call__(self, value: dict) -> Response: ...


class Transient(Exception):
    pass


class Local:
    def __init__(self, strategy):
        self.strategy = strategy

    async def __call__(self, value):
        return Response(predict(value, self.strategy))


class Remote:
    def __init__(self, url, key, config):
        self.url = url
        self.key = key
        self.config = config

    async def __call__(self, value):
        payload = {
            k: self.config[k]
            for k in (
                "model",
                "prompt_version",
                "temperature",
                "seed",
                "max_cost_per_attempt",
            )
            if k in self.config
        }
        async with httpx.AsyncClient(timeout=None, trust_env=False) as client:
            try:
                reply = await client.post(
                    self.url,
                    headers={"Authorization": "Bearer " + self.key} if self.key else {},
                    json={**payload, "input": value},
                )
            except (httpx.NetworkError, httpx.TimeoutException) as exc:
                raise Transient from exc
        if reply.status_code in (408, 429, 500, 502, 503, 504):
            raise Transient
        reply.raise_for_status()
        result = reply.json()
        serialized = encode(result)
        if any(s and s in serialized for s in (self.key, self.url)):
            raise ValueError("Endpoint echoed credentials")
        usage = [result.get(k, 0) for k in ("tokens_in", "tokens_out")]
        cost = result["cost"]
        if (
            not all(type(n) is int and n >= 0 for n in usage)
            or type(cost) not in (int, float)
            or not 0 <= cost <= self.config["max_cost_per_attempt"]
        ):
            raise ValueError("Invalid usage")
        return Response(result["output"], *usage, cost)


def resolve(name):
    path = Path(name)
    if not path.is_file():
        path = Path("config/targets") / (str(name) + ".yaml")
    cfg = {"timeout": 30, "concurrency": 4, "retries": 2, **settings(path)}
    for k, low, high in [
        ("timeout", 0.001, 3600),
        ("concurrency", 1, 64),
        ("retries", 0, 6),
    ]:
        check(
            type(cfg[k]) in ((int, float) if k == "timeout" else (int,))
            and low <= cfg[k] <= high,
            "target",
            k,
        )
    common = {"type", "version", "timeout", "concurrency", "retries", "budget"}
    check(isinstance(cfg.get("version"), str), "target", "version")
    if "budget" in cfg:
        check(
            type(cfg["budget"]) in (float, int)
            and math.isfinite(cfg["budget"])
            and cfg["budget"] >= 0,
            "target",
            "budget",
        )
    if cfg.get("type") == "local":
        check(
            set(cfg) <= common | {"strategy"}
            and cfg.get("strategy") in ("first", "constrained", "weak"),
            "local",
            "strategy or fields",
        )
        root = Path(__file__).parent
        cfg["implementation"] = hashlib.sha256(
            b"".join(
                (root / p).read_bytes()
                for p in (
                    "__init__.py",
                    "local_planner.py",
                    "rules.py",
                    "guidance.json",
                )
            )
        ).hexdigest()
        return path.stem, cfg, Local(cfg["strategy"])
    check(
        cfg.get("type") == "http"
        and set(cfg)
        <= common
        | {
            "endpoint_env",
            "key_env",
            "model",
            "prompt_version",
            "temperature",
            "seed",
            "max_cost_per_attempt",
        },
        "http",
        "type or fields",
    )
    for k in ("endpoint_env", "model", "prompt_version"):
        check(isinstance(cfg.get(k), str) and cfg[k], "http", k)
    for k in ("endpoint_env", "key_env"):
        if k in cfg:
            check(
                isinstance(cfg[k], str) and cfg[k].isidentifier() and os.getenv(cfg[k]),
                "http",
                k,
            )
    if "temperature" in cfg:
        t = cfg["temperature"]
        check(
            type(t) in (int, float) and math.isfinite(t) and 0 <= t <= 2,
            "http",
            "temperature",
        )
    if "seed" in cfg:
        check(type(cfg["seed"]) is int, "http", "seed")
    price = cfg.get("max_cost_per_attempt")
    check(
        type(price) in (int, float) and math.isfinite(price) and price >= 0,
        "http",
        "max_cost_per_attempt",
    )
    url = os.environ[cfg["endpoint_env"]]
    parts = urlsplit(url)
    check(
        parts.hostname
        and not parts.username
        and not parts.password
        and not parts.query
        and (
            parts.scheme == "https"
            or (
                parts.scheme == "http"
                and parts.hostname in ("localhost", "127.0.0.1", "::1")
            )
        ),
        "http",
        "endpoint",
    )
    cfg["endpoint_hash"] = hashlib.sha256(url.encode()).hexdigest()
    return path.stem, cfg, Remote(url, os.getenv(cfg.get("key_env", ""), ""), cfg)
