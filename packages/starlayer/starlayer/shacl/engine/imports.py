"""``owl:imports`` resolution of a shapes graph (SHACL 1.2 Core): the generic rule of ``starlayer.graph.imports`` (``resolve_or_raise``).

``resolve_imports(shapes_graph, imports_loader, follow_imports)`` returns the graph to validate against. The caller's graph is
never modified: the result is the caller's graph itself when nothing is added (a ``StarGraph``), else a new ``StarGraph`` (a copy of the caller's triples plus the imported ones).

The shapes graph's imports belong to the SHACL processor (#226, stage 2): ``follow_imports`` (``StarShacl.follow_imports``, ``True`` by
default; SHACL asks a processor to follow them) and ``imports_loader`` (the processor's own, a separate setting from the ``StarEntailment``'s and from the
data graph's). The shapes graph's own ``imports_loader`` is not read. ``resolve_inputs`` does this for the graphs of a run.

Every declared ``owl:imports`` must be satisfied (the IRI is a subject of the resulting graph, or a built-in ontology: ``sh:``, SHACL UI,
SHACL-SHACL, SKOS) or the call raises ``ExecutionError`` kind ``"import"`` with the IRIs on ``error.unresolved``: no loader, a loader that
returns ``None``, or one that returns a graph without the IRI as a subject. A loader that raises is wrapped in the same error. An
``owl:imports`` object that is not an IRI is a ``ShapeError`` (the shapes graph is wrong). With ``follow_imports=False`` nothing is loaded
and nothing is checked. A fetched graph is never fetched again (cycles end; a versioned and an unversioned name of one module are one fetch), and
further imports are read from every ``owl:imports`` triple of a fetched graph, whatever its subject.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple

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


def _imports_of(graph: Any, imports_loader: Loader | None, collect: ImportProblems | None = None) -> frozenset:
    return graph_imports(
        graph, imports_loader, collect=collect, own_settings=False,  # the owner's loader only: the graph's own is for the graph as data
        view=lambda g: engine_view(g, "imported graph"),  # a loader may return a StarGraph or StarDataset, not an rdflib graph
        malformed=_malformed, loader_name="imports_loader",
    )


def resolve_imports(shapes_graph: Any, imports_loader: Loader | None = None, follow_imports: bool = True, *,
                    collect: ImportProblems | None = None) -> Any:
    """The shapes graph extended with its ``owl:imports`` closure (see the module docstring). Never mutates its input. ``follow_imports=False``
    returns the shapes graph as it is, loading and checking nothing. With ``collect`` an unresolved import is gathered there instead of raised
    (``resolve_inputs``)."""
    shapes_graph = engine_view(shapes_graph, "shapes graph")
    if not follow_imports:
        return shapes_graph
    imported = _imports_of(shapes_graph, imports_loader, collect)
    delta = [t for t in imported if t not in shapes_graph]
    if not delta:
        return shapes_graph
    result = new_graph(shapes_graph)
    result.extend(list(shapes_graph.triples((None, None, None))))
    result.extend(delta)
    return result


def resolve_extra_graphs(extras: Any, imports_loader: Loader | None = None, follow_imports: bool = True, *,
                         collect: ImportProblems | None = None) -> tuple:
    """``extras`` (graphs, or iterables of triples: the ``meta_shapes_extra`` and the like) with the ``owl:imports`` closure of each added as one more triples list,
    followed when ``follow_imports`` is true with the processor's ``imports_loader`` (the one pair that reads the imports of every graph the processor holds, as for
    the shapes graph) and not read, with nothing raised, when it is false. A non-graph extra is read once, so a generator works. ``collect`` as for ``resolve_imports``."""
    out: list = []
    for extra in extras:
        if not hasattr(extra, "triples"):
            extra = list(extra)
        out.append(extra)
        if not follow_imports:
            continue
        if hasattr(extra, "triples"):
            graph = engine_view(extra, "extra graph")
        else:
            declared = [t for t in extra if isinstance(t, tuple) and len(t) == 3 and t[1] == OWL.imports]
            if not declared:
                continue
            graph = new_graph(None)
            graph.extend(declared)
        imported = _imports_of(graph, imports_loader, collect)
        if imported:
            out.append(sorted(imported, key=repr))
    return tuple(out)


def resolve_inputs(
    data_graph: Any, shapes_graph: Any = None, ont_graph: Any = None, *, imports_loader: Loader | None = None,
    follow_imports: bool = True, ontology_loader: Loader | None = None, ontology_follow: bool = True,
) -> tuple[Any, Any]:
    """The ``owl:imports`` a run reads, resolved or raising (``ExecutionError`` kind ``"import"``): ``(shapes, ont)``. All are resolved before the
    call raises, once, with every unresolved IRI on ``error.unresolved``. ``shapes`` is ``shapes_graph`` extended with its imports (the shapes
    graph's import closure is part of the shapes), followed when ``follow_imports`` is true with ``imports_loader`` (the processor's own pair); with
    no shapes graph the data graph is its own shapes graph and its imports are resolved AS SHAPES by the same pair, whatever the data graph's own
    ``follow_imports`` and loader (``None`` is returned when that adds nothing). ``ont`` is ``ont_graph`` with its imports, read with
    ``ontology_loader`` when ``ontology_follow`` is true (the ``StarEntailment``'s pair; the ontology graph's own settings are not read). The data
    graph's own imports are checked here (they are read by ``StarEntailment.view`` from the graph's kept copy) when the DATA graph's own
    ``follow_imports`` is true, with its own loader. No loader stands in for another."""
    from starlayer.graph.followed import followed
    from starlayer.graph.imports import ontology_imports

    data_graph = engine_view(data_graph, "data graph", data=True)
    problems = ImportProblems()
    src = engine_view(shapes_graph, "shapes graph") if shapes_graph is not None else data_graph
    resolved = resolve_imports(src, imports_loader, follow_imports, collect=problems)
    shapes = resolved if shapes_graph is not None else (resolved if resolved is not src else None)
    ont = engine_view(ont_graph, "ontology graph") if ont_graph is not None else None
    ont_extra = ontology_imports(ont, ontology_loader, follow=ontology_follow, collect=problems)
    if ont is not None and ont_extra:
        merged = [t for t in ont.triples((None, None, None))] if hasattr(ont, "triples") else list(ont)
        ont = list(dict.fromkeys([*merged, *ont_extra]))
    followed(data_graph, collect=problems)
    problems.raise_if_any()
    return shapes, ont


class ShapesImports(NamedTuple):
    """The imports setting of the SHACL processor for one run: ``follow`` (``StarShacl.follow_imports``) and its own ``loader``."""

    follow: bool = True
    loader: Loader | None = None


def effective(imports_loader: Loader | None = None, follow_imports: bool | None = None, default: ShapesImports | None = None) -> ShapesImports:
    """The setting of one call: the call's keywords where they are given (``None``: not given), else ``default`` (the processor's), else the built-in
    ``follow=True`` with no loader."""
    base = default or ShapesImports()
    return ShapesImports(base.follow if follow_imports is None else bool(follow_imports), base.loader if imports_loader is None else imports_loader)


__all__ = ["SHACL_VOCABULARY", "ShapesImports", "builtin_import_keys", "declared_imports", "effective", "is_builtin_import", "resolve_extra_graphs", "resolve_imports", "resolve_inputs"]
