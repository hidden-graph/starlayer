"""``owl:imports`` resolution of a shapes graph (SHACL 1.2 Core): the generic rule of ``starlayer.graph.imports`` (``resolve_or_raise``).

``resolve_imports(shapes_graph, imports_loader, ignore_imports)`` returns the graph to validate against. The caller's graph is
never modified: the result is the caller's graph itself when nothing is added (a ``StarGraph``), else a new ``StarGraph`` (a copy of the caller's triples plus the imported ones).

The settings come from the graph itself (``StarGraph.imports_loader`` / ``ignore_imports``, ``graph.imports.graph_imports``); a
``imports_loader`` or ``ignore_imports`` argument overrides them for the call. ``resolve_inputs`` does this for the three graphs of a run.

Every declared ``owl:imports`` must be satisfied (the IRI is a subject of the resulting graph, or a built-in ontology: ``sh:``, SHACL UI,
SHACL-SHACL, SKOS) or the call raises ``ExecutionError`` kind ``"import"`` with the IRIs on ``error.unresolved``: no loader, a loader that
returns ``None``, or one that returns a graph without the IRI as a subject. A loader that raises is wrapped in the same error. An
``owl:imports`` object that is not an IRI is a ``ShapeError`` (the shapes graph is wrong). ``ignore_imports=True`` loads and checks
nothing. A fetched graph is never fetched again (cycles end; a versioned and an unversioned name of one module are one fetch), and
further imports are read from every ``owl:imports`` triple of a fetched graph, whatever its subject.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from starlayer.errors import ShapeError
from starlayer.graph.imports import (
    SHACL_VOCABULARY,
    ImportProblems,
    builtin_import_keys,
    graph_imports,
    is_builtin_import,
)
from starlayer.shacl.engine.graphs import new_graph
from starlayer.shacl.engine.terms import OWL, engine_view, text

Loader = Callable[[Any], Any]


def declared_imports(graph: Any) -> tuple[Any, ...]:
    """Every object of an ``owl:imports`` triple, deduplicated, in first-seen order."""
    seen: dict[Any, None] = {}
    for _, _, o in graph.triples((None, OWL.imports, None)):
        seen.setdefault(o, None)
    return tuple(seen)


def _malformed(term: Any) -> Exception:
    return ShapeError(f"owl:imports needs an IRI, not {text(term)}", context=f"owl:imports {text(term)}", kind="compile")


def _imports_of(graph: Any, imports_loader: Loader | None, ignore_imports: bool | None, fallback: Loader | None = None,
                collect: ImportProblems | None = None) -> frozenset:
    return graph_imports(
        graph, imports_loader, ignore_imports, fallback_loader=fallback, collect=collect,
        view=lambda g: engine_view(g, "imported graph"),  # a loader may return a StarGraph or StarDataset, not an rdflib graph
        malformed=_malformed, loader_name="imports_loader",
    )


def resolve_imports(shapes_graph: Any, imports_loader: Loader | None = None, ignore_imports: bool | None = None, *,
                    fallback_loader: Loader | None = None, collect: ImportProblems | None = None) -> Any:
    """The shapes graph extended with its ``owl:imports`` closure (see the module docstring). Never mutates its input.
    ``imports_loader`` and ``ignore_imports`` override the graph's own settings; ``None``: the graph's, and ``fallback_loader`` (the data graph's)
    when it has none. With ``collect`` an unresolved import is gathered there instead of raised (``resolve_inputs``)."""
    shapes_graph = engine_view(shapes_graph, "shapes graph")
    imported = _imports_of(shapes_graph, imports_loader, ignore_imports, fallback_loader, collect)
    delta = [t for t in imported if t not in shapes_graph]
    if not delta:
        return shapes_graph
    result = new_graph(shapes_graph)
    result.extend(list(shapes_graph.triples((None, None, None))))
    result.extend(delta)
    return result


def resolve_inputs(
    data_graph: Any, shapes_graph: Any = None, ont_graph: Any = None, *, imports_loader: Loader | None = None,
    ignore_imports: bool | None = None, follow_imports: bool = True,
) -> tuple[Any, Any]:
    """The ``owl:imports`` a run reads, resolved or raising (``ExecutionError`` kind ``"import"``): ``(shapes, ont)``. All are resolved before the
    call raises, once, with every unresolved IRI on ``error.unresolved``. ``shapes`` is ``shapes_graph`` extended with its imports (the shapes
    graph's import closure is part of the shapes); with no shapes graph the data graph is its own shapes graph and its imports are resolved AS SHAPES
    (a shapes graph's imports are followed whatever the data graph's ``follow_imports``, with ``imports_loader``, else the data graph's own loader;
    ``None`` is returned when that adds nothing; stage 2 of #226 gives the shapes graph its own setting). ``ont`` is ``ont_graph`` with its imports, read with
    ``imports_loader`` when ``follow_imports`` is true (the ontology graph's own settings are not read). The data graph's own imports are checked
    here (they are read by ``StarEntailment.view`` from the graph's kept copy) when the DATA graph's ``follow_imports`` is true, with its own loader;
    nothing the call passes changes that. The shapes graph falls back to the data graph's loader when it has none."""
    from starlayer.graph.followed import followed
    from starlayer.graph.imports import ontology_imports

    data_graph = engine_view(data_graph, "data graph")
    problems = ImportProblems()
    data_loader = getattr(data_graph, "imports_loader", None)
    src = engine_view(shapes_graph, "shapes graph") if shapes_graph is not None else data_graph
    resolved = resolve_imports(src, imports_loader, ignore_imports, fallback_loader=data_loader, collect=problems)
    shapes = resolved if shapes_graph is not None else (resolved if resolved is not src else None)
    ont = engine_view(ont_graph, "ontology graph") if ont_graph is not None else None
    ont_extra = ontology_imports(ont, imports_loader, ignore_imports, follow=follow_imports, collect=problems)
    if ont is not None and ont_extra:
        merged = [t for t in ont.triples((None, None, None))] if hasattr(ont, "triples") else list(ont)
        ont = list(dict.fromkeys([*merged, *ont_extra]))
    followed(data_graph, collect=problems)
    problems.raise_if_any()
    return shapes, ont


def ignoring(ignore_imports: bool | None, *graphs: Any) -> bool:
    """Whether a run skipped imports: the call said so, or (with no say) every graph it read has the flag set."""
    if ignore_imports is not None:
        return bool(ignore_imports)
    read = [g for g in graphs if g is not None and hasattr(g, "ignore_imports")]
    return bool(read) and all(g.ignore_imports for g in read)


__all__ = ["SHACL_VOCABULARY", "builtin_import_keys", "declared_imports", "is_builtin_import", "ignoring", "resolve_imports", "resolve_inputs"]
