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
from starlayer.help import has_help
from starlayer.graph.show import plain, showable

_UNDECLARED_PREFIX = re.compile(r"undeclared prefix '([^']*)'")
#: the namespace an undeclared prefix is parsed with until the graph that declares it is known
_PLACEHOLDER_NAMESPACE = "urn:starlayer:undeclared-prefix:"
_OVERRIDABLE = frozenset({"initNs", "initBindings", "entailment", "base", "custom_functions", "custom_aggregate_functions"})
_CHECK_OVERRIDABLE = frozenset({"initNs", "base", "custom_functions", "custom_aggregate_functions"})
_UPDATE_OVERRIDABLE = frozenset({"initNs", "initBindings", "base", "custom_functions", "custom_aggregate_functions"})
#: the parameters that can be assigned after construction, each checked as the constructor checks it
SETTABLE = ("initNs", "initBindings", "entailment", "custom_functions", "custom_aggregate_functions", "data_graph")
_READ_ONLY = ("text", "base", "is_update")
#: the parameters update text cannot take: an update has no entailment
_NOT_FOR_UPDATE = ("entailment",)


def parse_deferring_prefixes(parser: Any, text: str, base: str | None, known: dict[str, str]) -> tuple[Any, set[str]]:
    """Run ``parser(text, base, known)`` so that a prefix the text uses without declaring is no error yet: it is added to ``known`` with a
    placeholder namespace and parsing goes on, so every other syntax error still raises. Returns the undeclared prefixes, to be resolved
    (and the text parsed again) when the graph the text runs on is known. Shared by ``StarQuery`` and ``StarRuleSet``, whose text both
    may rely on the prefixes of the graph. Returns ``(what parser returned, undeclared)``."""
    undeclared: set[str] = set()
    while True:
        try:
            return parser(text, base, known), undeclared
        except FormatError as error:
            match = _UNDECLARED_PREFIX.match(error.why)
            if match is None or match[1] in known:
                raise
            known[match[1]] = f"{_PLACEHOLDER_NAMESPACE}{match[1]}/"
            undeclared.add(match[1])


def _check_mapping(name: str, value: Any) -> None:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping or None, not {type(value).__name__}: {value!r}")
    for key, item in value.items():
        if name in ("initNs", "initBindings") and not (isinstance(key, str) or hasattr(key, "value")):
            what = "prefixes" if name == "initNs" else "variable names"
            raise TypeError(f"{name} keys must be {what} (text), not {type(key).__name__}: {key!r}")
        if name in ("custom_functions", "custom_aggregate_functions") and not callable(item):
            raise TypeError(f"{name} values must be callable, not {type(item).__name__} for {key!r}")
        if name == "initNs" and not (isinstance(item, str) or hasattr(item, "value")):
            raise TypeError(f"initNs values must be a namespace IRI (text or a named node), not {type(item).__name__} for {key!r}")


def _check_setting(name: str, value: Any, is_update: bool) -> None:
    """The one check of a parameter, run by the constructor and by assignment alike, so an invalid value raises the same error either way."""
    if value is None:
        return
    if is_update and name in _NOT_FOR_UPDATE:
        raise TypeError(f"StarQuery update text does not take {name}: an update has no entailment")
    if name == "entailment":
        from starlayer.graph.entailment.star_entailment import resolve

        resolve(value)
    elif name == "data_graph":
        from starlayer.graph.inputs import as_oxigraph

        as_oxigraph(value, "data_graph")
    else:
        _check_mapping(name, value)


@has_help
@showable
class StarQuery:
    """A SPARQL request, prepared once, bound with the options ``StarGraph.query()`` or ``StarGraph.update()`` otherwise takes per
    call. One object for either form, so a request is kept and reused the same way: :meth:`query` for query text, :meth:`update` for
    update text, each refusing the other's. :attr:`is_update` says which the text is.

    ``to_dict()`` and ``to_json()`` report what is bound (every option, ``None`` when unset), to read or log, not to rebuild the query.

    The text is fixed, since the syntax check and the form (query or update) belong to it: :attr:`text`, :attr:`base` and :attr:`is_update`
    are read-only, and a different text is a new object, made by :meth:`copy`. The parameters in ``SETTABLE`` can be assigned and are
    checked on assignment as on construction, as ``StarEntailment`` checks its settings; any other name is an ``AttributeError``, so a
    misspelt attribute does not pass silently.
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
            initBindings: Initial variable bindings, bound once; for update text they join into the ``WHERE`` of each operation
                (see ``StarGraph.update()``).
            entailment: What to apply on every :meth:`query` call, unless overridden per call: a ``StarEntailment`` or the shorthand
                for one (a regime or an iterable of regimes), as for ``StarGraph.query()``. Every other entailment setting
                (``ont_graph``, ``engine``, ``timeout``, ``cache``, ``imports_loader``, ``ignore_imports``) lives on the object,
                which is held by reference: changing it changes this query, and runs sharing it share its kept copy. Update text
                refuses it (``TypeError``): an update has no entailment.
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
        object.__setattr__(self, "_text", text)
        object.__setattr__(self, "_base", base)
        from .parse_sparql import parse_sparql, parse_sparql_update, sparql_form

        # A prefix the text does not declare is no error here: StarGraph.query() takes it from the graph the query runs on, which
        # is not known yet. The parse uses a placeholder namespace and keeps the names, to be resolved at each run.
        known: dict[str, str] = {}
        object.__setattr__(self, "_undeclared", set())
        object.__setattr__(self, "_is_update", sparql_form(text, base, known) == "update")
        given = dict(
            initNs=initNs,
            initBindings=initBindings,
            entailment=entailment,
            custom_functions=custom_functions,
            custom_aggregate_functions=custom_aggregate_functions,
            data_graph=data_graph,
        )
        refused = [name for name in _NOT_FOR_UPDATE if self._is_update and given[name] is not None]
        if refused:
            raise TypeError(f"StarQuery update text does not take {' or '.join(refused)}: an update has no entailment")
        for name, value in given.items():
            _check_setting(name, value, self._is_update)

        # StarLayer's own parser checks the syntax, so a bad query raises here. It reads a custom aggregate call as an
        # ordinary function (so a GROUP BY query using one looks ungrouped), hence no check when aggregates are bound:
        # Oxigraph then rejects a bad query when it runs.
        if self._is_update:
            if not custom_aggregate_functions:
                self._undeclared.update(parse_deferring_prefixes(parse_sparql_update, text, base, known)[1])
        elif not custom_aggregate_functions:
            self._undeclared.update(parse_deferring_prefixes(parse_sparql, text, base, known)[1])
        for name, value in given.items():
            object.__setattr__(self, name, value)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in _READ_ONLY:
            raise AttributeError(f"StarQuery.{name} is read-only; for a different {name}, make a new object with copy()")
        if name not in SETTABLE:
            raise AttributeError(f"StarQuery has no parameter {name!r}; the parameters that can be assigned are {list(SETTABLE)!r}")
        _check_setting(name, value, self._is_update)
        object.__setattr__(self, name, value)

    @property
    def text(self) -> str:
        """The SPARQL text as given."""
        return self._text

    @property
    def base(self) -> str | None:
        """The base IRI as given, or ``None``."""
        return self._base

    def copy(self, text: str | None = None, **changes: Any) -> StarQuery:
        """A new, separately checked ``StarQuery`` with the same parameters but ``text`` and ``changes`` applied: the way to a different text,
        which an object never takes by assignment. The mappings are copied shallowly, so the copy and the original do not share them; the
        bound graph and the entailment object are shared by reference, as they are held by reference anyway. Text of the other form is
        allowed (query to update and back), but a parameter the new text cannot take, an ``entailment`` carried to update
        text, raises the constructor's ``TypeError`` and is not dropped silently: pass ``None`` for it in ``changes``."""
        names = ("base", *SETTABLE)
        unknown = sorted(set(changes) - set(names))
        if unknown:
            raise TypeError(f"StarQuery has no parameter {unknown[0]!r}; the parameters are {['text', *names]!r}")
        values = {"base": self._base, **{name: getattr(self, name) for name in SETTABLE}, **changes}
        for name in ("initNs", "initBindings", "custom_functions", "custom_aggregate_functions"):
            if isinstance(values[name], Mapping):
                values[name] = dict(values[name])
        return StarQuery(self._text if text is None else text, **values)

    __copy__ = copy

    def __repr__(self) -> str:
        text = " ".join(self._text.split())
        shown = repr(text if len(text) <= 60 else text[:60] + "...")
        names = ["base"] if self._base is not None else []
        names += [name for name in SETTABLE if getattr(self, name) is not None]
        return f"StarQuery({', '.join([shown, *names])})"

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

    def check(self, data_graph: Any = None, **overrides: Any) -> Any:
        """``starlayer.sparql.check_query`` on this object's text with its own parameters, so a caller repeats none of them; never run on the data.

        A check needs no data, so a missing graph is no error: the prefixes are those of ``data_graph`` (else the bound graph), overridden
        by ``initNs``, as at run time, and none when there is neither (an undeclared prefix is then a warning, as in ``check_query``).

        Args:
            data_graph: The graph whose prefixes count as declared for this call only; omit it to use the bound graph.
            **overrides: Any of ``initNs``/``base``/``custom_functions``/``custom_aggregate_functions``, replacing the bound value for this
                call only. Any other name raises ``TypeError``.
        """
        unknown = sorted(set(overrides) - _CHECK_OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.check() got unexpected option(s): {', '.join(unknown)}")
        kwargs: dict[str, Any] = dict(
            initNs=self.initNs,
            base=self._base,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )
        kwargs.update(overrides)
        if data_graph is None:
            data_graph = self.data_graph
        from starlayer.sparql.check import check_query

        prefixes = None
        if data_graph is not None or kwargs["initNs"] is not None:
            import pyoxigraph as ox

            from starlayer.graph.inputs import as_oxigraph

            graph_prefixes = getattr(as_oxigraph(data_graph), "prefixes", None) if data_graph is not None else None
            prefixes = {str(k): (v.value if isinstance(v, ox.NamedNode) else str(v)) for k, v in {**(graph_prefixes or {}), **(kwargs["initNs"] or {})}.items()}
        return check_query(
            self._text,
            prefixes,
            custom_functions=kwargs["custom_functions"],
            custom_aggregate_functions=kwargs["custom_aggregate_functions"],
            base=kwargs["base"],
        )

    def update(self, data_graph: Any = None, **overrides: Any) -> None:
        """Run the bound SPARQL Update text on ``data_graph``, changing it. Query text raises ``ExecutionError`` (kind
        ``"unsupported"``) naming :meth:`query`.

        Args:
            data_graph: The graph to change for this call only, the bound graph being kept; omit it to use the bound one. A
                ``StarGraph``, a dataset or a bare store. A ``TypeError`` is raised when there is neither.
            **overrides: Any of ``initNs``/``initBindings``/``base``/``custom_functions``/``custom_aggregate_functions``, the options
                ``StarGraph.update()`` takes, replacing the bound value for this call only. Any other name raises ``TypeError``.
        """
        if not self._is_update:
            raise _wrong_method("update", "query")
        unknown = sorted(set(overrides) - _UPDATE_OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.update() got unexpected option(s): {', '.join(unknown)}")
        kwargs: dict[str, Any] = dict(
            initNs=self.initNs,
            initBindings=self.initBindings,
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
