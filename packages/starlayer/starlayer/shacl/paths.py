"""``path_values()`` and ``is_inverse()`` - SHACL property paths as a public function (GitHub issue #30).

A path as SHACL Core 2.3.1 defines it: a predicate, ``sh:inversePath``, ``sh:alternativePath``, a sequence (an RDF list of
paths), ``sh:zeroOrMorePath``, ``sh:oneOrMorePath`` and ``sh:zeroOrOnePath``. The path is *written* in one graph (the shapes
graph) and *followed* through another (the data graph); pass the same graph twice, or omit ``shacl_graph``, when they are one.
Terms are pyoxigraph terms.
"""

from __future__ import annotations

from starlayer.help import documented

from typing import TYPE_CHECKING, Any

from starlayer.shacl.engine.terms import SH, BlankNode, engine_view, to_engine

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader

__all__ = ["path_values", "is_inverse"]


@documented(see="05.12")
def path_values(
    focus: Any,
    path: Any,
    *,
    data_graph: Any,
    shacl_graph: Any | None = None,
    entailment: Any = None,
    rules: bool | None = None,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> frozenset[Any]:
    """The value nodes at the end of ``path``, followed from ``focus`` through ``data_graph``, as pyoxigraph terms.

    ``path`` is a predicate IRI or the root of a path expression written in ``shacl_graph`` (default: ``data_graph``). The data graph is read as
    ``validate()`` reads it: under ``entailment`` and the shapes graph's ``sh:entailment``, with what the shapes' rules infer when ``rules`` says so
    and the ``owl:imports`` resolved (``imports_loader``, ``follow_imports``); with none of them it is read as it stands. Repetition paths stop on a
    cycle. Raises ``ShapeError`` for a path expression that is malformed. The method of the same name of ``StarShacl`` uses the processor's own settings."""
    from starlayer.shacl.engine.entailment import read_data
    from starlayer.shacl.engine.paths import eval_path, parse_path

    data, shapes = read_data(data_graph, shacl_graph if shacl_graph is None else engine_view(shacl_graph, "shapes graph"), entailment=entailment, rules=rules,
                             imports_loader=imports_loader, follow_imports=follow_imports)
    return frozenset(eval_path(data, parse_path(shapes, to_engine(path)), to_engine(focus)))


@documented(see="05.12")
def is_inverse(shacl_graph: Any, path: Any) -> bool:
    """Whether ``path`` is an inverse path (``[ sh:inversePath <p> ]``) at its top level. A sequence or alternative that contains
    one is not."""
    path = to_engine(path)
    return isinstance(path, BlankNode) and (path, SH.inversePath, None) in engine_view(shacl_graph, "shapes graph")
