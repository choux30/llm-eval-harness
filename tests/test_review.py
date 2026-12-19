from copy import deepcopy

import pytest

from demo.check_dataset import review


def test_review_unchanged(ds):
    review(ds, ds, [])


def test_require_version(ds):
    changed = deepcopy(ds)
    changed["cases"][0]["critical"] = True
    with pytest.raises(ValueError, match="version"):
        review(ds, changed, [])


def test_missing_note(ds):
    with pytest.raises(ValueError, match="explanation"):
        review(ds, dict(ds, version="2.0.0"), [])


def test_require_ids(ds):
    with pytest.raises(ValueError, match="IDs"):
        review(ds, dict(ds, version="2.0.0", cases=ds["cases"][1:]), [])


def test_new_note(ds):
    review(
        ds, dict(ds, version="1.0.1"), ["cp2000-notices 1.0.1 | Documented the corpus."]
    )
