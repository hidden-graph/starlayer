"""``StarQuery`` - binds a SPARQL query (syntax-checked once) plus every per-call
option ``StarLayerGraph.query()`` otherwise takes, so the same query can be
run against several different graphs without re-passing the same
``entailment=``/``initNs=``/etc. arguments every time.

Mirrors ``starlayer.shacl.StarShaclProcessor``'s own "bind the thing to
interpret, plus cross-cutting config, once at construction" shape -
``StarShaclProcessor`` binds a shapes graph; this binds a query instead.
Deliberately does not validate a ``CONSTRUCT`` query's own result graph
against a SHACL shape - considered and rejected as out of scope for this
class.

A graph can be bound too, held by reference, for one query run repeatedly against a graph that changes.

Python functions named by IRI (``custom_functions``, ``custom_aggregate_functions``) are bound
the same way; SPARQL allows extension functions named by an IRI, so the syntax check accepts a call such as
``<urn:fn:shout>(?n)`` and the functions are only looked up when the query runs.

Oxigraph runs the query text, so construction only checks the syntax (with StarLayer's own parser); the RDF / RDFS
entailment regimes rewrite the text on each run, inside ``StarLayerGraph.query()``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from starlayer.graph.show import plain, showable

# Sentinel for "no timeout= override bound" - lets run() omit the kwarg
# entirely and fall through to StarLayerGraph.query()'s own real default,
# rather than this module hardcoding (and risking drifting out of sync
# with) that default's actual numeric value.
_TIMEOUT_NOT_BOUND = object()

_OVERRIDABLE = frozenset({"initNs", "initBindings", "entailment", "cache", "engine", "timeout", "base", "custom_functions", "custom_aggregate_functions", "ont_graph", "imports_loader", "ignore_imports"})


@showable
class StarQuery:
    """A SPARQL query, prepared once, bound with the options
    ``StarLayerGraph.query()`` otherwise takes per call - run it against as
    many graphs as you like via :meth:`run`.

    ``to_dict()`` and ``to_json()`` report what is bound (every option, ``None`` when unset), to read or log, not to rebuild the query.
    """

    def __init__(
        self,
        text: str,
        *,
        base: str | None = None,
        initNs: Mapping[str, Any] | None = None,
        initBindings: Mapping[str, Any] | None = None,
        entailment: Any | None = None,
        cache: str = "auto",
        engine: str = "hermit",
        timeout: Any = _TIMEOUT_NOT_BOUND,
        custom_functions: Mapping[Any, Any] | None = None,
        custom_aggregate_functions: Mapping[Any, Any] | None = None,
        graph: Any | None = None,
        ont_graph: Any | None = None,
        imports_loader: Any | None = None,
        ignore_imports: bool | None = None,
    ) -> None:
        """Parse and prepare ``text`` once; bind every other
        ``StarLayerGraph.query()`` option alongside it.

        Args:
            text: The SPARQL query text (SPARQL 1.2, including RDF 1.2
                triple-term/annotation syntax).
            base: Optional base IRI, passed through to query preparation.
            initNs: Namespace bindings for the query - bound once here
                rather than repeated on every :meth:`run` call.
            initBindings: Initial variable bindings, bound once.
            entailment: The entailment regime to use on every :meth:`run`
                call, unless overridden per call - see
                ``StarLayerGraph.query()``'s own ``entailment=`` for the
                full set of accepted values.
            cache: Passed through to ``StarLayerGraph.query()`` - only
                consulted for the two entailment regimes that cache a
                delta (``OWL-RDF-Based``/``OWL-Direct``).
            engine: Passed through to ``StarLayerGraph.query()`` - only
                consulted for ``entailment=ENTAILMENT["OWL-Direct"]``.
            timeout: Passed through to ``StarLayerGraph.query()``. Left
                unset by default (the sentinel below), in which case
                ``StarLayerGraph.query()``'s own default is used instead of
                this module duplicating that default's actual value.
            custom_functions: Python functions for function IRIs used in
                the query, bound once. Not needed to construct: an IRI with
                no function bound fails only when the query runs.
            custom_aggregate_functions: Python aggregate classes for
                function IRIs used in the query, bound once; as for
                ``StarLayerGraph.query()``. When given, the construction-time
                syntax check is skipped, because StarLayer's parser does not
                yet know a custom aggregate and rejects its GROUP BY use.
            graph: A graph or dataset to run against when :meth:`run` is
                given none. Held by reference, never copied, so one query
                run again and again sees whatever the graph holds at each
                run, including after triples are added or removed.
            ont_graph: An ontology kept apart from the data, as for
                ``StarLayerGraph.query()``. Held by reference like ``graph``.
            imports_loader: The one imports loader (the IRI as a ``NamedNode``, ``kind="graph"`` if it declares ``kind``; returns the
                graph for an ``owl:imports`` IRI), as for ``StarLayerGraph.query()``. It is used for the queried graph and for
                ``ont_graph`` unless a ``run()`` gives its own.
            ignore_imports: ``True`` to load and check no imports; unset
                leaves the queried graph's own setting.
        """
        self._text = text
        self._base = base
        from .parse_sparql import parse_sparql

        # StarLayer's own parser checks the syntax, so a bad query raises here. It reads a custom aggregate call as an
        # ordinary function (so a GROUP BY query using one looks ungrouped), hence no check when aggregates are bound:
        # Oxigraph then rejects a bad query when it runs.
        if not custom_aggregate_functions:
            parse_sparql(text, base, {k: str(getattr(v, "value", v)) for k, v in (initNs or {}).items()})
        self.initNs = initNs
        self.initBindings = initBindings
        self.entailment = entailment
        self.cache = cache
        self.engine = engine
        self.timeout = timeout
        self.graph = graph
        self.custom_functions = custom_functions
        self.custom_aggregate_functions = custom_aggregate_functions
        self.ont_graph = ont_graph
        self.imports_loader = imports_loader
        self.ignore_imports = ignore_imports

    def _show(self, terms: Any) -> dict[str, Any]:
        """The query text and every option as bound, for reading and logging (``to_dict()`` / ``to_json()``): an unset option is
        ``None`` so the defaults are visible, a function is shown by its name and a bound graph by its size, never its content."""

        def functions(bound: Any) -> Any:
            if bound is None:
                return None
            return {str(getattr(k, "value", k)): getattr(f, "__qualname__", type(f).__name__) for k, f in bound.items()}

        def graph_size(bound: Any) -> Any:
            if bound is None:
                return None
            kind = type(bound).__name__
            if not hasattr(bound, "__len__"):
                return {"type": kind}
            return {"type": kind, "quads" if "Dataset" in kind else "triples": len(bound)}

        return {
            "text": self._text,
            "base": self._base,
            "initNs": None if self.initNs is None else {k: str(getattr(v, "value", v)) for k, v in self.initNs.items()},
            "initBindings": None if self.initBindings is None else {str(k): plain(v, terms) for k, v in self.initBindings.items()},
            "entailment": plain(self.entailment, terms),
            "cache": self.cache,
            "engine": self.engine,
            "timeout": None if self.timeout is _TIMEOUT_NOT_BOUND else self.timeout,
            "custom_functions": functions(self.custom_functions),
            "custom_aggregate_functions": functions(self.custom_aggregate_functions),
            "graph": graph_size(self.graph),
            "ont_graph": graph_size(self.ont_graph),
            "imports_loader": None if self.imports_loader is None else getattr(self.imports_loader, "__qualname__", type(self.imports_loader).__name__),
            "ignore_imports": self.ignore_imports,
        }

    def run(self, graph: Any = None, **overrides: Any) -> Any:
        """Run the bound query against ``graph``.

        Any option bound at construction can be overridden for just this
        one call via ``**overrides`` - the bound value itself is never
        changed.

        Args:
            graph: The graph to query for this call only, the bound graph
                being kept; omit it to use the graph bound at construction.
                A ``StarLayerGraph``, a dataset or a bare store. A
                ``TypeError`` is raised when there is neither.
            **overrides: Any of ``initNs``/``initBindings``/``entailment``/
                ``cache``/``engine``/``timeout``/``base``/``custom_functions``/
                ``custom_aggregate_functions``/``ont_graph``/``imports_loader``/``ignore_imports``, overriding the bound
                value (or ``StarLayerGraph.query()``'s own default) for this
                call only. Any other name raises ``TypeError``.

        Returns:
            Whatever ``graph.query()`` itself returns for this query.
        """
        kwargs: dict[str, Any] = dict(
            initNs=self.initNs,
            initBindings=self.initBindings,
            entailment=self.entailment,
            cache=self.cache,
            engine=self.engine,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
            ont_graph=self.ont_graph,
            imports_loader=self.imports_loader,
            ignore_imports=self.ignore_imports,
        )
        if self.timeout is not _TIMEOUT_NOT_BOUND:
            kwargs["timeout"] = self.timeout
        unknown = sorted(set(overrides) - _OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.run() got unexpected option(s): {', '.join(unknown)}")
        kwargs.update(overrides)

        if graph is None:
            graph = self.graph
        if graph is None:
            raise TypeError("StarQuery.run() needs a graph: pass one, or bind graph= at construction")
        from starlayer.graph.inputs import as_oxigraph

        graph = as_oxigraph(graph)  # a bare Store has no StarLayer query() keywords: it becomes a dataset; an rdflib graph is a TypeError
        # The wrapper runs the query text on Oxigraph. RDF / RDFS entailment rewrites the text; the OWL regimes run on a temporary
        # closure copy (see StarLayerGraph.query). timeout is only meaningful for OWL-Direct, as on StarLayerGraph.query(), which is
        # where a misuse raises.
        return graph.query(
            self._text,
            initNs=kwargs["initNs"],
            initBindings=kwargs["initBindings"],
            base=kwargs.get("base", self._base),
            entailment=kwargs["entailment"],
            cache=kwargs["cache"],
            engine=kwargs["engine"],
            timeout=kwargs.get("timeout"),
            custom_functions=kwargs["custom_functions"],
            custom_aggregate_functions=kwargs["custom_aggregate_functions"],
            ont_graph=kwargs["ont_graph"],
            imports_loader=kwargs["imports_loader"],
            ignore_imports=kwargs["ignore_imports"],
        )
