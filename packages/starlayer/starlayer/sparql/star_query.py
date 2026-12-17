"""``StarQuery`` - binds a SPARQL request (syntax-checked once) plus every per-call
option ``StarGraph.query()`` or ``StarGraph.update()`` otherwise takes, so the same text can be
run against several different graphs without re-passing the same
``entailment=``/``initNs=``/etc. arguments every time. Query text is run with ``query()``, update text with ``update()``.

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

Oxigraph runs the text, so construction only checks the syntax (with StarLayer's own parser). A prefix the text uses without declaring
is not a syntax error there: the graph it runs on may declare it, so it is checked when the query runs (a query never run is never
refused for it); the RDF / RDFS
entailment regimes rewrite the text on each run, inside ``StarGraph.query()``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from starlayer.errors import FormatError
from starlayer.graph.show import plain, showable

_UNDECLARED_PREFIX = re.compile(r"undeclared prefix '([^']*)'")
_OVERRIDABLE = frozenset({"initNs", "initBindings", "entailment", "base", "custom_functions", "custom_aggregate_functions"})
_UPDATE_OVERRIDABLE = frozenset({"initNs", "base", "custom_functions", "custom_aggregate_functions"})


@showable
class StarQuery:
    """A SPARQL request, prepared once, bound with the options ``StarGraph.query()`` or ``StarGraph.update()`` otherwise takes per
    call. One object for either form, so a request is kept and reused the same way: :meth:`query` for query text, :meth:`update` for
    update text, each refusing the other's. :attr:`is_update` says which the text is.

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
        custom_functions: Mapping[Any, Any] | None = None,
        custom_aggregate_functions: Mapping[Any, Any] | None = None,
        data_graph: Any | None = None,
    ) -> None:
        """Parse and prepare ``text`` once; bind every other
        ``StarGraph.query()`` option alongside it.

        Args:
            text: The SPARQL query or update text (SPARQL 1.2, including RDF 1.2 triple-term/annotation syntax; an update may
                hold several operations separated by ``;``).
            base: Optional base IRI, passed through to query preparation.
            initNs: Namespace bindings for the query - bound once here
                rather than repeated on every :meth:`query` call. A prefix is taken from the query's own ``PREFIX`` line first, then
                from here (a per-call ``initNs`` replaces it), then from the prefixes of the graph the call runs on. One that none
                of them declares raises ``FormatError`` ("undeclared prefix") from :meth:`query` / :meth:`update`, not here: the
                graph is not known until then.
            initBindings: Initial variable bindings, bound once. ``StarGraph.update()`` has no such option, so update text refuses
                it (``TypeError``).
            entailment: What to apply on every :meth:`query` call, unless overridden per call: a ``StarEntailment`` or the shorthand
                for one (a regime or an iterable of regimes), as for ``StarGraph.query()``. Every other entailment setting
                (``ont_graph``, ``engine``, ``timeout``, ``cache``, ``imports_loader``, ``ignore_imports``) lives on the object,
                which is held by reference: changing it changes this query, and runs sharing it share its kept copy. Update text
                refuses it (``TypeError``), as ``StarGraph.update()`` takes none.
            custom_functions: Python functions for function IRIs used in
                the query, bound once. Not needed to construct: an IRI with
                no function bound fails only when the query runs.
            custom_aggregate_functions: Python aggregate classes for
                function IRIs used in the query, bound once; as for
                ``StarGraph.query()``. When given, the construction-time
                syntax check is skipped, because StarLayer's parser does not
                yet know a custom aggregate and rejects its GROUP BY use.
            data_graph: A graph or dataset to run against when :meth:`query` is
                given none. Held by reference, never copied, so one query
                run again and again sees whatever the graph holds at each
                run, including after triples are added or removed. Its prefixes, read at each run, declare what the text and ``initNs``
                do not. ``to_dict()`` does not list them as ``initNs``.
        """
        self._text = text
        self._base = base
        from .parse_sparql import parse_sparql, parse_sparql_update, sparql_form

        # A prefix the text does not declare is no error here: StarGraph.query() takes it from the graph the query runs on, which
        # is not known yet. The parse uses a placeholder namespace and keeps the names, to be resolved at each run.
        known: dict[str, str] = {}
        self._undeclared: set[str] = set()
        self._is_update = sparql_form(text, base, known) == "update"

        def parse(parser: Any) -> None:
            while True:
                try:
                    parser(text, base, known)
                    return
                except FormatError as error:
                    match = _UNDECLARED_PREFIX.match(error.why)
                    if match is None or match[1] in known:
                        raise
                    known[match[1]] = f"urn:starlayer:undeclared-prefix:{match[1]}/"
                    self._undeclared.add(match[1])

        # StarLayer's own parser checks the syntax, so a bad query raises here. It reads a custom aggregate call as an
        # ordinary function (so a GROUP BY query using one looks ungrouped), hence no check when aggregates are bound:
        # Oxigraph then rejects a bad query when it runs.
        if self._is_update:
            refused = [name for name, v in (("initBindings", initBindings), ("entailment", entailment)) if v is not None]
            if refused:
                raise TypeError(f"StarQuery update text does not take {' or '.join(refused)}: StarGraph.update() has no such option")
            if not custom_aggregate_functions:
                parse(parse_sparql_update)
        elif not custom_aggregate_functions:
            parse(parse_sparql)
        self.initNs = initNs
        self.initBindings = initBindings
        self.entailment = entailment
        self.data_graph = data_graph
        self.custom_functions = custom_functions
        self.custom_aggregate_functions = custom_aggregate_functions

    @property
    def is_update(self) -> bool:
        """``True`` for SPARQL Update text (run with :meth:`update`), ``False`` for a query (run with :meth:`query`)."""
        return self._is_update

    def _check_prefixes(self, graph: Any, init_ns: Mapping[str, Any] | None, base: str | None) -> None:
        """Raise the parser's ``FormatError`` for a prefix the text used without declaring, which neither ``initNs`` nor the graph does."""
        if not self._undeclared:
            return
        known = {str(k): str(getattr(v, "value", v)) for k, v in {**(getattr(graph, "prefixes", None) or {}), **(init_ns or {})}.items()}
        if self._undeclared - known.keys():
            from .parse_sparql import parse_sparql, parse_sparql_update

            (parse_sparql_update if self._is_update else parse_sparql)(self._text, base, known)  # raises with the line and column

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
            "entailment": self._entailment_shown(),
            "custom_functions": functions(self.custom_functions),
            "custom_aggregate_functions": functions(self.custom_aggregate_functions),
            "data_graph": graph_size(self.data_graph),
        }

    def _entailment_shown(self) -> Any:
        """A bound ``StarEntailment`` as its own ``to_dict()`` (nested, so its settings are visible), a shorthand as the sorted regime IRIs."""
        from starlayer.graph.entailment.star_entailment import StarEntailment, resolve

        if self.entailment is None:
            return None
        if isinstance(self.entailment, StarEntailment):
            return self.entailment.to_dict()
        return sorted(resolve(self.entailment).entailment)

    def query(self, data_graph: Any = None, **overrides: Any) -> Any:
        """Run the bound query against ``data_graph``. Update text raises ``ExecutionError`` (kind ``"unsupported"``) naming :meth:`update`.

        Any option bound at construction can be overridden for just this
        one call via ``**overrides`` - the bound value itself is never
        changed.

        Args:
            data_graph: The graph to query for this call only, the bound graph
                being kept; omit it to use the graph bound at construction.
                A ``StarGraph``, a dataset or a bare store. A
                ``TypeError`` is raised when there is neither.
            **overrides: Any of ``initNs``/``initBindings``/``entailment``/``base``/``custom_functions``/
                ``custom_aggregate_functions``, overriding the bound value (or ``StarGraph.query()``'s own default) for this
                call only. An ``entailment`` replaces the bound one as a whole, settings included. Any other name raises ``TypeError``.

        Returns:
            Whatever ``data_graph.query()`` itself returns for this query.
        """
        if self._is_update:
            raise _wrong_method("query", "update")
        kwargs: dict[str, Any] = dict(
            initNs=self.initNs,
            initBindings=self.initBindings,
            entailment=self.entailment,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )
        unknown = sorted(set(overrides) - _OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.query() got unexpected option(s): {', '.join(unknown)}")
        kwargs.update(overrides)

        if data_graph is None:
            data_graph = self.data_graph
        if data_graph is None:
            raise TypeError("StarQuery.query() needs a graph: pass one, or bind data_graph= at construction")
        from starlayer.graph.inputs import as_oxigraph

        data_graph = as_oxigraph(data_graph)
        self._check_prefixes(data_graph, kwargs["initNs"], kwargs.get("base", self._base))
        # a bare Store has no StarLayer query() keywords: it becomes a dataset; an rdflib graph is a TypeError
        # The wrapper runs the query text on Oxigraph. A regime the rewrite answers exactly rewrites the text; the others run on the copy
        # the entailment object keeps (see StarGraph.query), where a misuse of its settings raises.
        return data_graph.query(
            self._text,
            initNs=kwargs["initNs"],
            initBindings=kwargs["initBindings"],
            base=kwargs.get("base", self._base),
            entailment=kwargs["entailment"],
            custom_functions=kwargs["custom_functions"],
            custom_aggregate_functions=kwargs["custom_aggregate_functions"],
        )

    def update(self, data_graph: Any = None, **overrides: Any) -> None:
        """Run the bound SPARQL Update text on ``data_graph``, changing it. Query text raises ``ExecutionError`` (kind
        ``"unsupported"``) naming :meth:`query`.

        Args:
            data_graph: The graph to change for this call only, the bound graph being kept; omit it to use the bound one. A
                ``StarGraph``, a dataset or a bare store. A ``TypeError`` is raised when there is neither.
            **overrides: Any of ``initNs``/``base``/``custom_functions``/``custom_aggregate_functions``, the options
                ``StarGraph.update()`` takes, replacing the bound value for this call only. Any other name raises ``TypeError``.
        """
        if not self._is_update:
            raise _wrong_method("update", "query")
        unknown = sorted(set(overrides) - _UPDATE_OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.update() got unexpected option(s): {', '.join(unknown)}")
        kwargs: dict[str, Any] = dict(
            initNs=self.initNs,
            base=self._base,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )
        kwargs.update(overrides)
        if data_graph is None:
            data_graph = self.data_graph
        if data_graph is None:
            raise TypeError("StarQuery.update() needs a graph: pass one, or bind data_graph= at construction")
        from starlayer.graph.inputs import as_oxigraph

        data_graph = as_oxigraph(data_graph)
        self._check_prefixes(data_graph, kwargs["initNs"], kwargs["base"])
        data_graph.update(self._text, **kwargs)


def _wrong_method(called: str, instead: str) -> Any:
    from starlayer.errors import ExecutionError

    form = "SPARQL Update" if called == "query" else "a query"
    return ExecutionError(f"StarQuery.{called}() was given text that is {form}: call {instead}() instead", kind="unsupported",
                          context=f"StarQuery.{called}")
