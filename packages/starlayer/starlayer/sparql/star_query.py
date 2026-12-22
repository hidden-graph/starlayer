"""``StarQuery`` - binds a SPARQL request (syntax-checked once) plus every per-call
option ``StarGraph.query()`` or ``StarGraph.update()`` otherwise takes, so the same text can be
run against several different graphs without re-passing the same
``entailment=``/``prefixes=``/etc. arguments every time. Query text is run with ``query()``, update text with ``update()``.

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

Oxigraph runs the text, so construction only checks the syntax and the prefixes (with StarLayer's own parser). A prefix the text uses
without declaring is looked up when the object is created, in ``prefixes``, the bound graph and the default prefixes, and what is found is
kept on the object (``found_prefixes``); one nothing has is an error then. ``prefixes`` is a ``StarPrefixSet`` as a graph's is: the object's own
(internal, with the text's ``PREFIX`` lines added to it) when it is made from a dict, pairs or nothing, or the caller's set (shared, read-only here)
when it is given one. A prefix found in the prefixes of ``data_graph`` is also written into an internal set (never a shared one, never from the defaults). The RDF / RDFS entailment regimes rewrite the text on each run,
inside ``StarGraph.query()``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from starlayer.errors import FormatError
from starlayer.graph.prefixes import StarPrefixSet
from starlayer.help import has_help
from starlayer.graph.show import plain, showable
from starlayer.sparql.prefix_resolution import explicit_map, held_prefixes, resolve_prefixes, scanned_used_prefixes, write_found, write_used

_OVERRIDABLE = frozenset({"prefixes", "initBindings", "entailment", "base", "custom_functions", "custom_aggregate_functions"})
_CHECK_OVERRIDABLE = frozenset({"prefixes", "base", "custom_functions", "custom_aggregate_functions"})
_UPDATE_OVERRIDABLE = frozenset({"prefixes", "initBindings", "base", "custom_functions", "custom_aggregate_functions"})
#: the parameters that can be assigned after construction, each checked as the constructor checks it
SETTABLE = ("prefixes", "initBindings", "entailment", "custom_functions", "custom_aggregate_functions", "data_graph")
_READ_ONLY = ("text", "base", "is_update", "found_prefixes")
#: the parameters update text cannot take: an update has no entailment
_NOT_FOR_UPDATE = ("entailment",)


def _check_mapping(name: str, value: Any) -> None:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping or None, not {type(value).__name__}: {value!r}")
    for key, item in value.items():
        if name in ("prefixes", "initBindings") and not (isinstance(key, str) or hasattr(key, "value")):
            what = "prefix names" if name == "prefixes" else "variable names"
            raise TypeError(f"{name} keys must be {what} (text), not {type(key).__name__}: {key!r}")
        if name in ("custom_functions", "custom_aggregate_functions") and not callable(item):
            raise TypeError(f"{name} values must be callable, not {type(item).__name__} for {key!r}")
        if name == "prefixes" and not (isinstance(item, str) or hasattr(item, "value")):
            raise TypeError(f"prefixes values must be a namespace IRI (text or a named node), not {type(item).__name__} for {key!r}")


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
    elif name == "prefixes":
        held_prefixes(value, {})
    else:
        _check_mapping(name, value)


@has_help(groups=("Read", "Query and infer", "Settings", "As data"),
          default_groups={"text": "Read", "is_update": "Read", "standard_query": "Read", "query": "Query and infer", "update": "Query and infer", "check": "Query and infer",
                          "found_prefixes": "Settings", "copy": "Settings"})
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
        prefixes: StarPrefixSet | Mapping[str, Any] | None = None,
        initBindings: Mapping[str, Any] | None = None,
        entailment: Any | None = None,
        custom_functions: Mapping[Any, Any] | None = None,
        custom_aggregate_functions: Mapping[Any, Any] | None = None,
        data_graph: Any | None = None,
        _resolved: Mapping[str, str] | None = None,
    ) -> None:
        """Parse and prepare ``text`` once; bind every other
        ``StarGraph.query()`` option alongside it.

        Args:
            text: The SPARQL query or update text (SPARQL 1.2, including RDF 1.2 triple-term/annotation syntax; an update may
                hold several operations separated by ``;``).
            base: Optional base IRI, passed through to query preparation.
            prefixes: Namespace bindings for the query, bound once here rather than repeated on every :meth:`query` call (a per-call
                ``prefixes`` replaces them), held as a graph holds its prefixes. A dict, pairs or ``None`` give the object a ``StarPrefixSet`` of
                its own (internal, made from a copy, so the caller's dict is neither held nor changed), to which the text's own ``PREFIX``
                lines are added (a name the set binds already keeps its binding, even when the text declares another namespace for it; the run still reads the text's line first); ``prefixes`` is then that set, fully editable.
                A ``StarPrefixSet`` is held as it is (shared): ``prefixes`` is then a read-only view of it that sees every change made to it,
                every edit through the object raises ``ExecutionError`` kind ``"shared"``, and the text's lines are not added to it. A prefix the
                text uses is taken from the text's own ``PREFIX`` line first, then from here, then, for one that neither declares, from
                ``data_graph`` and then from ``DEFAULT_PREFIX_SET``. Those it finds there are copied onto the object now (``found_prefixes``), so they do not change
                when the graph or the defaults do, and those found in ``data_graph`` are also written into an internal set (as the text's ``PREFIX`` lines are; a shared set is not changed, the defaults are never written); a prefix none of them has raises ``FormatError`` ("undeclared prefix") here.
            initBindings: Initial variable bindings, bound once; for update text they join into the ``WHERE`` of each operation
                (see ``StarGraph.update()``).
            entailment: What to apply on every :meth:`query` call, unless overridden per call: a ``StarEntailment`` or the shorthand
                for one (a regime or an iterable of regimes), as for ``StarGraph.query()``. Every other entailment setting
                (``ont_graph``, ``engine``, ``timeout``, ``cache``, ``imports_loader``, ``follow_imports``) lives on the object,
                which is held by reference: changing it changes this query, and runs sharing it share its kept copy. The triples of its ``ont_graph``
                are part of the data the query reads, together with the graph's and what the regime entails. Update text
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
                run, including after triples are added or removed. Its prefixes supply, when the object is created, those the text uses and nothing
                else declares, and are written into an internal ``prefixes`` set; assigning ``data_graph`` later supplies no prefixes. In the other
                direction, a run on a graph with an INTERNAL prefix set adds to it each prefix the text uses that the object resolved from itself (the text's
                own ``PREFIX`` line, else the ``prefixes`` of the run) and the graph does not bind (a name it binds, to the same namespace or another, is left as it is;
                a prefix only declared and not used, one found in the graph or the defaults, and a shared set are never written), after the run succeeded.
        """
        object.__setattr__(self, "_text", text)
        object.__setattr__(self, "_base", base)
        from .parse_sparql import parse_sparql, parse_sparql_update, sparql_form

        object.__setattr__(self, "_is_update", sparql_form(text, base, {}) == "update")
        given = dict(
            prefixes=prefixes,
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
        # With a custom aggregate bound the parser cannot be run (see above), so the prefixes the text uses are read from its tokens.
        parser = None if custom_aggregate_functions else (parse_sparql_update if self._is_update else parse_sparql)
        declared: dict[str, str] = {}
        used: dict[str, None] = {}
        if parser is None:
            from .parse_sparql import prologue_prefixes

            declared.update(prologue_prefixes(text, base))
            used.update(scanned_used_prefixes(text))
            run = None
        else:
            def run(source: str, base_iri: str | None, known: dict[str, str]) -> Any:
                declared.clear()  # a run that reads an undeclared prefix is repeated, so each run starts over
                used.clear()
                return parser(source, base_iri, known, declared=declared, used=used)

        # the prefixes held are not looked up; a shared set is read as it is now
        graph_found: dict[str, str] = {}
        resolved = resolve_prefixes(run, text, base, held_prefixes(prefixes, {}), carried=_resolved, graph=data_graph, parameter="prefixes", graph_found=graph_found)
        object.__setattr__(self, "_resolved", resolved)
        object.__setattr__(self, "_text_prefixes", declared)
        object.__setattr__(self, "_text_used", tuple(used))
        for name, value in given.items():
            object.__setattr__(self, name, value)
        write_found(self._prefixes, graph_found)  # only now: assigning prefixes or data_graph later writes nothing

    @property
    def prefixes(self) -> StarPrefixSet:
        """The prefixes of the query, as ``StarGraph.prefixes`` are those of a graph. Given a dict, pairs or nothing (``prefixes=`` or by
        assignment here), the object has a ``StarPrefixSet`` of its own (INTERNAL) and this is that set, fully editable; the ``PREFIX`` lines of the
        text are added to it when the object is made and when it is assigned (a name the set binds already is kept, not replaced). Given a
        ``StarPrefixSet``, the object holds that very set (SHARED) and this is a read-only view of it (``readonly``) that sees every change made to
        it; every write through it raises ``ExecutionError`` kind ``"shared"`` and the text's lines are not added. A run resolves a prefix in the
        text's own ``PREFIX`` lines, then here, then in ``found_prefixes``. An internal set also holds the prefixes found in the ``data_graph`` given when the object was made. ``copy()`` holds a shared set as it is and copies an internal one."""
        return self._prefixes

    @prefixes.setter
    def prefixes(self, value: Any) -> None:
        object.__setattr__(self, "_prefixes", held_prefixes(value, self._text_prefixes, "StarQuery.prefixes"))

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
        if "prefixes" not in changes and not self._prefixes.readonly:
            values["prefixes"] = self._prefixes.to_dict()  # the copy gets its own set; a shared one is held as it is
        for name in ("initBindings", "custom_functions", "custom_aggregate_functions"):
            if isinstance(values[name], Mapping):
                values[name] = dict(values[name])
        return StarQuery(self._text if text is None else text, **values, _resolved=self._resolved)

    __copy__ = copy

    def __repr__(self) -> str:
        text = " ".join(self._text.split())
        shown = repr(text if len(text) <= 60 else text[:60] + "...")
        names = ["base"] if self._base is not None else []
        names += [name for name in SETTABLE if (self._prefixes != self._text_prefixes if name == "prefixes" else getattr(self, name) is not None)]
        return f"StarQuery({', '.join([shown, *names])})"

    @property
    def is_update(self) -> bool:
        """``True`` for SPARQL Update text (run with :meth:`update`), ``False`` for a query (run with :meth:`query`)."""
        return self._is_update

    @property
    def found_prefixes(self) -> StarPrefixSet:
        """The prefixes looked up when the object was made: those the text uses that neither its ``PREFIX`` lines nor ``prefixes`` declare, as
        found in ``data_graph`` and then the default prefixes (those found in ``data_graph`` are also written into an internal ``prefixes``). The ``prefixes`` given are not in it. A copy: changing it changes nothing."""
        return self._resolved.copy()

    def standard_query(self) -> str:
        """The text in standard form, to keep or send on its own: a ``PREFIX`` line for every prefix it uses (one it declares and does not use is left out), each with the namespace a run resolves it
        to, then the body as ``tree_to_sparql`` writes it. It parses with no prefixes given and means what the object's text means. Standard text of
        standard text is itself. Nothing is written to any prefix set. Works for update text too, whatever the name says.

        Raises:
            FormatError: (kind ``"sparql"``) The text cannot be read by StarLayer's parser (a query that calls a custom aggregate).
        """
        from .syntax_tree import _sparql_to_tree, tree_to_sparql

        return tree_to_sparql(*_sparql_to_tree(self._text, None, None, self._base, self._prefixes_for(self._prefixes), True))

    def _prefixes_for(self, init_ns: Mapping[str, Any] | None) -> dict[str, str]:
        """What a run passes to the graph as ``initNs``: the prefixes found at creation, under the ``prefixes`` of the run."""
        return {**self._resolved.to_dict(), **explicit_map(init_ns)}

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
            "prefixes": self._prefixes.to_dict(),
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
        return sorted(resolve(self.entailment).regimes)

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
            **overrides: Any of ``prefixes``/``initBindings``/``entailment``/``base``/``custom_functions``/
                ``custom_aggregate_functions``, overriding the bound value (or ``StarGraph.query()``'s own default) for this
                call only. An ``entailment`` replaces the bound one as a whole, settings included. Any other name raises ``TypeError``.

        Returns:
            Whatever ``data_graph.query()`` itself returns for this query. A ``Result`` writes IRIs (``to_table``, ``to_csv``, ``to_json``) and a CONSTRUCT or
            DESCRIBE ``graph`` serializes with the graph's prefixes and, for names it does not bind, this query's (its text's ``PREFIX`` lines, then ``prefixes`` of the call or the bound set). A ``Result`` is written with the graph's prefixes, then the defaults, then the query's.
        """
        if self._is_update:
            raise _wrong_method("query", "update")
        kwargs: dict[str, Any] = dict(
            prefixes=self.prefixes,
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
        # a bare Store has no StarLayer query() keywords: it becomes a dataset; an rdflib graph is a TypeError
        # The wrapper runs the query text on Oxigraph. A regime the rewrite answers exactly rewrites the text; the others run on the copy
        # the entailment object keeps (see StarGraph.query), where a misuse of its settings raises.
        from starlayer.graph.entailment.star_entailment import held_entailment, resolve

        target, entailment = data_graph, kwargs["entailment"]
        if held_entailment(data_graph) is not None:  # the graph is only ever read as what it makes of itself: this entailment works over that (the graph's own call replaces it, a query's never does)
            target, entailment = resolve(entailment).view(data_graph), None
        result = target.query(
            self._text,
            initNs=self._prefixes_for(kwargs["prefixes"]),
            initBindings=kwargs["initBindings"],
            base=kwargs.get("base", self._base),
            entailment=entailment,
            custom_functions=kwargs["custom_functions"],
            custom_aggregate_functions=kwargs["custom_aggregate_functions"],
        )
        if hasattr(result, "_set_query_prefixes"):  # the fallback layer of the result: what the query was run with (its text's PREFIX lines, then this call's set), not with what was found in the graph or the defaults
            result._set_query_prefixes({**explicit_map(kwargs["prefixes"]), **self._text_prefixes})
        write_used(data_graph, self._text_used, self._text_prefixes, kwargs["prefixes"])  # only now the run succeeded
        return result

    def check(self, **overrides: Any) -> Any:
        """``starlayer.sparql.check_query`` on this object's text with its own parameters, so a caller repeats none of them; never run on the data.

        The prefixes that count as declared are the ones the object was created with (``found_prefixes``), with ``prefixes`` replacing the bound one for this call.

        Args:
            **overrides: Any of ``prefixes``/``base``/``custom_functions``/``custom_aggregate_functions``, replacing the bound value for this
                call only. Any other name raises ``TypeError``.
        """
        unknown = sorted(set(overrides) - _CHECK_OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.check() got unexpected option(s): {', '.join(unknown)}")
        kwargs: dict[str, Any] = dict(
            prefixes=self.prefixes,
            base=self._base,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )
        kwargs.update(overrides)
        from starlayer.sparql.check import check_query

        return check_query(
            self._text,
            self._prefixes_for(kwargs["prefixes"]),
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
            **overrides: Any of ``prefixes``/``initBindings``/``base``/``custom_functions``/``custom_aggregate_functions``, the options
                ``StarGraph.update()`` takes, replacing the bound value for this call only. Any other name raises ``TypeError``.
        """
        if not self._is_update:
            raise _wrong_method("update", "query")
        unknown = sorted(set(overrides) - _UPDATE_OVERRIDABLE)
        if unknown:
            raise TypeError(f"StarQuery.update() got unexpected option(s): {', '.join(unknown)}")
        kwargs: dict[str, Any] = dict(
            prefixes=self.prefixes,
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
        own = kwargs.pop("prefixes")
        kwargs["initNs"] = self._prefixes_for(own)  # the rdflib-style name the graph's update() takes
        data_graph.update(self._text, **kwargs)
        write_used(data_graph, self._text_used, self._text_prefixes, own)  # only now the run succeeded


def _wrong_method(called: str, instead: str) -> Any:
    from starlayer.errors import ExecutionError

    form = "SPARQL Update" if called == "query" else "a query"
    return ExecutionError(f"StarQuery.{called}() was given text that is {form}: call {instead}() instead", kind="unsupported",
                          context=f"StarQuery.{called}")
