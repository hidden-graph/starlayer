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

# Sentinel for "no timeout= override bound" - lets run() omit the kwarg
# entirely and fall through to StarLayerGraph.query()'s own real default,
# rather than this module hardcoding (and risking drifting out of sync
# with) that default's actual numeric value.
_TIMEOUT_NOT_BOUND = object()

_OVERRIDABLE = frozenset({"initNs", "initBindings", "entailment", "recompute", "engine", "timeout", "base", "custom_functions", "custom_aggregate_functions"})


class StarQuery:
    """A SPARQL query, prepared once, bound with the options
    ``StarLayerGraph.query()`` otherwise takes per call - run it against as
    many graphs as you like via :meth:`run`.
    """

    def __init__(
        self,
        text: str,
        *,
        base: str | None = None,
        initNs: Mapping[str, Any] | None = None,
        initBindings: Mapping[str, Any] | None = None,
        entailment: Any | None = None,
        recompute: str = "onChange",
        engine: str = "hermit",
        timeout: Any = _TIMEOUT_NOT_BOUND,
        custom_functions: Mapping[Any, Any] | None = None,
        custom_aggregate_functions: Mapping[Any, Any] | None = None,
        graph: Any | None = None,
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
            recompute: Passed through to ``StarLayerGraph.query()`` - only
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
        self.recompute = recompute
        self.engine = engine
        self.timeout = timeout
        self.graph = graph
        self.custom_functions = custom_functions
        self.custom_aggregate_functions = custom_aggregate_functions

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
                ``recompute``/``engine``/``timeout``/``base``/``custom_functions``/
                ``custom_aggregate_functions``, overriding the bound
                value (or ``StarLayerGraph.query()``'s own default) for this
                call only. Any other name raises ``TypeError``.

        Returns:
            Whatever ``graph.query()`` itself returns for this query.
        """
        kwargs: dict[str, Any] = dict(
            initNs=self.initNs,
            initBindings=self.initBindings,
            entailment=self.entailment,
            recompute=self.recompute,
            engine=self.engine,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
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
            recompute=kwargs["recompute"],
            engine=kwargs["engine"],
            timeout=kwargs.get("timeout"),
            custom_functions=kwargs["custom_functions"],
            custom_aggregate_functions=kwargs["custom_aggregate_functions"],
        )
