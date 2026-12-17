"""The guide a ``help()`` points at (``@documented(see="03.01")``) is a guide notebook that exists."""

import inspect
from pathlib import Path

import pytest

from starlayer import StarDataset, StarGraph

GUIDES = Path(__file__).resolve().parents[4] / "docs" / "guides"
pytestmark = pytest.mark.skipif(not GUIDES.is_dir(), reason="guides are not in this checkout")


def _links():
    found = {}
    for cls in (StarGraph, StarDataset):
        for name, method in inspect.getmembers(cls, inspect.isfunction):
            see = getattr(method, "_help_extra", {}).get("see")
            if see:
                found[f"{cls.__name__}.{name}"] = see
    return found


def test_some_methods_point_at_a_guide():
    assert _links()


@pytest.mark.parametrize("method,see", sorted(_links().items()))
def test_the_guide_a_help_points_at_exists(method, see):
    assert list(GUIDES.glob(f"{see}-*.ipynb")), f"{method}: no guide notebook numbered {see!r} in docs/guides"
