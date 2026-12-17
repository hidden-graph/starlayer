"""The graph objects StarLayer's functions take, and the error for anything else.

A function that takes a graph takes a ``StarGraph``, a ``StarDataset`` or a ``pyoxigraph.Store``. An rdflib graph is a
``TypeError`` that names ``StarGraph.from_rdflib``, the one explicit conversion (``rdflib_bridge``, which imports rdflib
only when it runs).
"""

from __future__ import annotations

import sys
from typing import Any

import pyoxigraph as ox

__all__ = ["as_oxigraph", "is_oxigraph_dataset", "is_oxigraph_input"]


def is_oxigraph_input(value: Any) -> bool:
    """True for a ``StarGraph`` / ``StarDataset`` or a bare ``pyoxigraph.Store``."""
    from starlayer.graph.core import StarDataset, StarGraph

    return isinstance(value, (StarGraph, StarDataset, ox.Store))


def is_oxigraph_dataset(value: Any) -> bool:
    """True for a ``StarDataset`` or a bare ``pyoxigraph.Store`` (something with named graphs)."""
    from starlayer.graph.core import StarDataset

    return isinstance(value, (StarDataset, ox.Store))


def as_oxigraph(value: Any, where: str = "graph") -> Any:
    """``value`` as a ``StarGraph`` or ``StarDataset``: those as they are, a ``pyoxigraph.Store`` as a dataset over it,
    ``None`` as ``None``. Anything else, an rdflib graph above all, is a ``TypeError`` (``where`` names the argument)."""
    if value is None:
        return None
    from starlayer.graph.core import StarDataset, StarGraph

    if isinstance(value, (StarGraph, StarDataset)):
        return value
    if isinstance(value, ox.Store):
        return StarDataset(store=value)
    rdflib = sys.modules.get("rdflib")
    if rdflib is not None and isinstance(value, rdflib.Graph):
        raise TypeError(
            f"an rdflib graph ({type(value).__name__}) is not accepted as the {where}: convert it with StarGraph.from_rdflib(graph) "
            "(StarDataset.from_rdflib for a Dataset)"
        )
    raise TypeError(f"the {where} must be a StarGraph, StarDataset or pyoxigraph Store, not {type(value).__name__}")
