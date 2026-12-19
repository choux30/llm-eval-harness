import asyncio

import pytest

from evalharness.dataset import load
from evalharness.runner import run
from evalharness.store import Store


@pytest.fixture
def ds():
    return load("cp2000-notices")


@pytest.fixture
def store():
    db = Store(":memory:")
    yield db
    db.close()


@pytest.fixture
def trio(ds, store):
    for target in ("first-result-baseline", "local-planner", "weakened-planner"):
        asyncio.run(run(store, ds, target))
    return [store.get(i) for i in (1, 2, 3)]
