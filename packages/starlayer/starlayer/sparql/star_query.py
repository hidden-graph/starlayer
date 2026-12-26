"""``StarQuery`` - binds a SPARQL request (syntax-checked once) plus every setting of its run (``prefixes``, ``base``, ``initBindings``,
``entailment``, ``custom_functions``, ``custom_aggregate_functions``), so the same text can be run against several different graphs. A graph's
``query()`` / ``update()`` take exactly SPARQL text or a ``StarQuery``. Query text is run with ``query()``, update text with ``update()``; a run
takes only the graph, and other settings are an assigned property or a ``copy(...)``.

Mirrors ``starlayer.shacl.StarShacl``'s own "bind the thing to
interpret, plus cross-cutting config, once at construction" shape -
``StarShacl`` binds a shapes graph; this binds a query instead.
Deliberately does not validate a ``CONSTRUCT`` query's own result graph
against a SHACL shape - considered and rejected as out of scope for this
class.

A graph can be bound too, held by reference, for one query run repeatedly against a graph that changes.

Python functions named by IRI (``custom_functions``, ``custom_aggregate_functions``) are bound
the same way; SPARQL allows extension functions named by an IRI, so the syntax check accepts a call such as
``<urn:fn:shout>(?n)`` and the functions are only looked up when the query runs.

Oxigraph runs the text, so construction only checks the syntax and the prefixes (with StarLayer's own parser). A prefix the text uses
without declaring is looked up in ``prefixes`` and the default prefixes when the object is created (what is found is kept on the object, ``found_prefixes``),
and, for one neither has, in the prefixes of the graph the query runs on when it runs (the object holds no graph); one nobody has is a ``FormatError`` then. ``prefixes`` is a ``StarPrefixSet`` as a graph's is: the object's own
(internal, with the text's ``PREFIX`` lines added to it) when it is made from a dict, pairs or nothing, or the caller's set (shared, read-only here)
when it is given one. The RDF / RDFS entailment regimes rewrite the text on each run,
inside ``StarGraph.query()``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from starlayer.errors import FormatError
from starlayer.graph.prefixes import StarPrefixSet
from starlayer import help_examples as _examples
from starlayer.help import documented, has_help
from starlayer.graph.show import plain, showable
from starlayer import last_operation as _lo
from starlayer.sparql.prefix_resolution import explicit_map, held_prefixes, resolve_prefixes, scanned_used_prefixes, write_used

#: the parameters that can be assigned after construction, each checked as the constructor checks it
SETTABLE = ("prefixes", "initBindings", "entailment", "custom_functions", "custom_aggregate_functions")
_READ_ONLY = ("source", "base", "is_update", "found_prefixes")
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
    elif name == "prefixes":
        held_prefixes(value, {})
    else:
        _check_mapping(name, value)


@has_help(groups=("Read", "Query and infer", "Settings", "As data"),
          default_groups={"source": "Read", "is_update": "Read", "standard_query": "Read", "query": "Query and infer", "update": "Query and infer", "check": "Query and infer",
                          "found_prefixes": "Settings", "copy": "Settings"})
@showable
class StarQuery:
    """A SPARQL request, prepared once, bound with the options ``StarGraph.query()`` or ``StarGraph.update()`` otherwise takes per
    call. One object for either form, so a request is kept and reused the same way: :meth:`query` for query text, :meth:`update` for
    update text, each refusing the other's. :attr:`is_update` says which the text is.

    ``to_dict()`` and ``to_json()`` report what is bound (every option, ``None`` when unset), to read or log, not to rebuild the query.

    The text is fixed, since the syntax check and the form (query or update) belong to it: :attr:`source`, :attr:`base` and :attr:`is_update`
    are read-only, and a different text is a new object, made by :meth:`copy`. ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote (a function is only named there, so it is given back as a keyword). ``SETTINGS`` names the settings (the constructor arguments, which are also what ``copy()`` accepts); those in ``SETTABLE`` can be assigned and are
    checked on assignment as on construction, as ``StarEntailment`` checks its settings; any other name is an ``AttributeError``, so a
    misspelt attribute does not pass silently.
    """

    #: what the last basic method did, when ``starlayer.RECORD_LAST_OPERATION`` is on (``None`` otherwise)
    last_operation: Any = None
    #: the names of this object's settings (the constructor arguments that are settings), in the order ``to_dict()`` lists them
    SETTINGS = ("base", *SETTABLE)

    def __init__(
        self,
        source: str,
        *,
        base: str | None = None,
        prefixes: StarPrefixSet | Mapping[str, Any] | None = None,
        initBindings: Mapping[str, Any] | None = None,
        entailment: Any | None = None,
        custom_functions: Mapping[Any, Any] | None = None,
        custom_aggregate_functions: Mapping[Any, Any] | None = None,
        _resolved: Mapping[str, str] | None = None,
        _form: str | None = None,
    ) -> None:
        """Parse and prepare ``source`` once; bind every other
        ``StarGraph.query()`` option alongside it.

        Args:
            source: The SPARQL query or update text (SPARQL 1.2, including RDF 1.2 triple-term/annotation syntax; an update may
                hold several operations separated by ``;``).
            base: Optional base IRI, passed through to query preparation.
            prefixes: Namespace bindings for the query, bound once here rather than repeated on every :meth:`query` call (a per-call
                ``prefixes`` replaces them), held as a graph holds its prefixes. A dict, pairs or ``None`` give the object a ``StarPrefixSet`` of
                its own (internal, made from a copy, so the caller's dict is neither held nor changed), to which the text's own ``PREFIX``
                lines are added (a name the set binds already keeps its binding, even when the text declares another namespace for it; the run still reads the text's line first); ``prefixes`` is then that set, fully editable.
                A ``StarPrefixSet`` is held as it is (shared): ``prefixes`` is then a read-only view of it that sees every change made to it,
                every edit through the object raises ``ExecutionError`` kind ``"shared"``, and the text's lines are not added to it. A prefix the
                text uses is taken from the text's own ``PREFIX`` line first, then from here, then, for one that neither declares, from
                ``DEFAULT_PREFIX_SET`` (copied onto the object now, ``found_prefixes``) and, when the query runs, from the prefixes of the graph it runs on; a prefix none
                of them has raises ``FormatError`` ("undeclared prefix") when the query runs.
            initBindings: Initial variable bindings, bound once; for update text they join into the ``WHERE`` of each operation
                (see ``StarGraph.update()``).
            entailment: What to apply on every :meth:`query` call (a call takes no other): a ``StarEntailment`` or the shorthand
                for one (a regime or an iterable of regimes), as for ``StarGraph.query()``. Every other entailment setting
                (``ont_graph``, ``engine``, ``timeout``, ``imports_loader``, ``follow_imports``) lives on the object,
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
        """
        object.__setattr__(self, "_text", source)
        object.__setattr__(self, "_base", base)
        from .parse_sparql import parse_sparql, parse_sparql_update, sparql_form

        object.__setattr__(self, "_is_update", (_form or sparql_form(source, base, {})) == "update")  # ``_form``: a graph's update() says the text is an update, so text with nothing after its prologue is an update with no operation
        given = dict(
            prefixes=prefixes,
            initBindings=initBindings,
            entailment=entailment,
            custom_functions=custom_functions,
            custom_aggregate_functions=custom_aggregate_functions,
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

            declared.update(prologue_prefixes(source, base))
            used.update(scanned_used_prefixes(source))
            run = None
        else:
            def run(source: str, base_iri: str | None, known: dict[str, str]) -> Any:
                declared.clear()  # a run that reads an undeclared prefix is repeated, so each run starts over
                used.clear()
                return parser(source, base_iri, known, declared=declared, used=used)

        # the prefixes held are not looked up; a shared set is read as it is now
        graph_found: dict[str, str] = {}
        resolved = resolve_prefixes(run, source, base, held_prefixes(prefixes, {}), carried=_resolved, graph=None, parameter="prefixes", graph_found=graph_found, defer_missing=True)
        object.__setattr__(self, "_resolved", resolved)
        object.__setattr__(self, "_text_prefixes", declared)
        object.__setattr__(self, "_text_used", tuple(used))
        for name, value in given.items():
            object.__setattr__(self, name, value)

    @property
    def prefixes(self) -> StarPrefixSet:
        """The prefixes of the query, as ``StarGraph.prefixes`` are those of a graph. Given a dict, pairs or nothing (``prefixes=`` or by
        assignment here), the object has a ``StarPrefixSet`` of its own (INTERNAL) and this is that set, fully editable; the ``PREFIX`` lines of the
        text are added to it when the object is made and when it is assigned (a name the set binds already is kept, not replaced). Given a
        ``StarPrefixSet``, the object holds that very set (SHARED) and this is a read-only view of it (``readonly``) that sees every change made to
        it; every write through it raises ``ExecutionError`` kind ``"shared"`` and the text's lines are not added. A run resolves a prefix in the
        text's own ``PREFIX`` lines, then here, then in ``found_prefixes``. ``copy()`` holds a shared set as it is and copies an internal one."""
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
    def source(self) -> str:
        """The SPARQL text as given."""
        return self._text

    @property
    def base(self) -> str | None:
        """The base IRI as given, or ``None``."""
        return self._base

    def copy(self, source: str | None = None, **changes: Any) -> StarQuery:
        """A new, separately checked ``StarQuery`` with the same parameters but ``source`` and ``changes`` applied: the way to a different text,
        which an object never takes by assignment. The mappings are copied shallowly, so the copy and the original do not share them; the
        bound graph and the entailment object are shared by reference, as they are held by reference anyway. Text of the other form is
        allowed (query to update and back), but a parameter the new text cannot take, an ``entailment`` carried to update
        text, raises the constructor's ``TypeError`` and is not dropped silently: pass ``None`` for it in ``changes``."""
        names = self.SETTINGS
        unknown = sorted(set(changes) - set(names))
        if unknown:
            raise TypeError(f"StarQuery has no parameter {unknown[0]!r}; the parameters are {['source', *names]!r}")
        values = {"base": self._base, **{name: getattr(self, name) for name in SETTABLE}, **changes}
        if "prefixes" not in changes and not self._prefixes.readonly:
            values["prefixes"] = self._prefixes.to_dict()  # the copy gets its own set; a shared one is held as it is
        for name in ("initBindings", "custom_functions", "custom_aggregate_functions"):
            if isinstance(values[name], Mapping):
                values[name] = dict(values[name])
        return StarQuery(self._text if source is None else source, **values, _resolved=self._resolved)

    __copy__ = copy

    def __eq__(self, other: object) -> bool:
        """Equal by value, as a ``StarRuleSet`` is: the same ``source``, ``base``, ``prefixes`` (as a mapping), ``initBindings``, ``entailment`` (equal objects) and
        custom functions (the same functions). The object is unhashable, since it is mutable."""
        if not isinstance(other, StarQuery):
            return NotImplemented
        return (
            self._text == other._text
            and self._base == other._base
            and dict(self._prefixes) == dict(other._prefixes)
            and (self.initBindings or {}) == (other.initBindings or {})
            and self._same_entailment(other)
            and (self.custom_functions or {}) == (other.custom_functions or {})
            and (self.custom_aggregate_functions or {}) == (other.custom_aggregate_functions or {})
        )

    def _same_entailment(self, other: StarQuery) -> bool:
        """Whether the two hold the same entailment, a shorthand (a regime or a list of them) counting as the object it stands for."""
        from starlayer.graph.entailment.star_entailment import resolve

        a, b = self.entailment, other.entailment
        return a is b or (a is not None and b is not None and resolve(a) == resolve(b))

    __hash__ = None  # type: ignore[assignment]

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
        found in the default prefixes (the graph a run reads is asked when it runs and is not recorded here). The ``prefixes`` given are not in it. A copy: changing it changes nothing."""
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

        from starlayer.graph.from_data import settings_terms

        terms = settings_terms(terms)  # whole IRIs and typed literals in to_json too, so from_json reads what it writes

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
            "source": self._text,
            "base": self._base,
            "prefixes": self._prefixes.to_dict(),
            "initBindings": None if self.initBindings is None else {str(k): plain(v, terms) for k, v in self.initBindings.items()},
            "entailment": self._entailment_shown(),
            "custom_functions": functions(self.custom_functions),
            "custom_aggregate_functions": functions(self.custom_aggregate_functions),
        }

    @classmethod
    @documented(group="As data", example=_examples.FROM_DICT)
    def from_dict(cls, data: Any, **objects: Any) -> StarQuery:
        """The query ``to_dict()`` described. ``custom_functions`` and ``custom_aggregate_functions`` are shown only by name, and an ``entailment`` that holds an ``ont_graph`` or a
        loader that is not a plain ``StarLoader`` only by description: pass them as keywords named as the settings (``custom_functions=``, ``entailment=``) when the dict says they
        were set, else ``FormatError`` kind ``"settings"`` names the setting. An unknown key is the same error; a value of the wrong type is the constructor's error."""
        from starlayer.graph import from_data
        from starlayer.graph.entailment.star_entailment import StarEntailment

        data = from_data.mapping(cls, data)
        from_data.keys(cls, data, ("source", *cls.SETTINGS))
        from_data.keywords(cls, objects)
        if "source" not in data:
            raise from_data.error(cls, "the dict has no 'source'", "source")
        values: dict[str, Any] = {"base": data.get("base"), "prefixes": data.get("prefixes")}
        if data.get("initBindings") is not None:
            values["initBindings"] = {name: from_data.term(value) for name, value in data["initBindings"].items()}
        shown = data.get("entailment")
        if isinstance(shown, Mapping):
            values["entailment"] = objects.get("entailment") or StarEntailment._read(shown, {}, "entailment")
        elif shown is not None:
            values["entailment"] = shown
        for name in ("custom_functions", "custom_aggregate_functions"):
            if data.get(name) is not None and name not in objects:
                raise from_data.needs_object(cls, name, "functions, shown by name", name)
        return cls(data["source"], **{**values, **objects})

    @classmethod
    def from_json(cls, text: str, **objects: Any) -> StarQuery:
        """The query ``to_json()`` wrote (see :meth:`from_dict`)."""
        from starlayer.graph import from_data

        return cls.from_dict(from_data.parse_json(cls, text), **objects)

    def _entailment_shown(self) -> Any:
        """A bound ``StarEntailment`` as its own ``to_dict()`` (nested, so its settings are visible), a shorthand as the sorted regime IRIs."""
        from starlayer.graph.entailment.star_entailment import StarEntailment, resolve

        if self.entailment is None:
            return None
        if isinstance(self.entailment, StarEntailment):
            return self.entailment.to_dict()
        return sorted(resolve(self.entailment).regimes)

    def query(self, data_graph: Any) -> Any:
        """Run the bound query against ``data_graph``. Update text raises ``ExecutionError`` (kind ``"unsupported"``) naming :meth:`update`.

        Every setting is the object's own (``prefixes``, ``base``, ``initBindings``, ``entailment``, ``custom_functions``, ``custom_aggregate_functions``):
        to run with others, assign the property or make a ``copy(...)`` with the change. Naming one here is a ``TypeError``.

        Args:
            data_graph: The graph to query (required): a ``StarGraph``, a dataset or a bare store. The object holds no graph.
        Returns:
            Whatever ``data_graph.query()`` itself returns for this query. A ``Result`` writes IRIs (``to_table``, ``to_csv``, ``to_json``) and a CONSTRUCT or
            DESCRIBE ``graph`` serializes with the graph's prefixes and, for names it does not bind, this query's (its text's ``PREFIX`` lines, then the object's ``prefixes``). A ``Result`` is written with the graph's prefixes, then the defaults, then the query's.
        """
        if _lo.enabled():
            _lo.record(self, "query", data_graph)
        if self._is_update:
            raise _wrong_method("query", "update")
        kwargs: dict[str, Any] = dict(
            prefixes=self.prefixes,
            initBindings=self.initBindings,
            entailment=self.entailment,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )

        from starlayer.graph.inputs import as_oxigraph

        data_graph = as_oxigraph(data_graph)
        # a bare Store has no StarLayer query() keywords: it becomes a dataset; an rdflib graph is a TypeError
        # The wrapper runs the query text on Oxigraph. A regime the rewrite answers exactly rewrites the text; the others run on the copy
        # the entailment object keeps (see StarGraph.query), where a misuse of its settings raises.
        from starlayer.graph.entailment.star_entailment import held_entailment, resolve

        entailment = resolve(kwargs["entailment"])
        arguments = (self._text, self._prefixes_for(kwargs["prefixes"]), kwargs["initBindings"], kwargs.get("base", self._base))
        functions = (kwargs["custom_functions"], kwargs["custom_aggregate_functions"])
        if held_entailment(data_graph) is not None and (entailment.regimes or entailment.ont_graph is not None):  # the graph is only ever read as what it makes of itself: this entailment works over that (a query's never replaces it)
            result = entailment.view(data_graph)._run_query(*arguments, resolve(None), *functions)
        elif held_entailment(data_graph) is not None:  # this query adds nothing: the graph is read as it reads itself
            result = data_graph._query_with(arguments[0], arguments[1], arguments[2], arguments[3], custom_functions=functions[0], custom_aggregate_functions=functions[1])
        else:  # the graph holds none: this query's own is the one applied
            result = data_graph._run_query(*arguments, entailment, *functions)
        if hasattr(result, "_set_query_prefixes"):  # the fallback layer of the result: what the query was run with (its text's PREFIX lines, then this call's set), not with what was found in the graph or the defaults
            result._set_query_prefixes({**explicit_map(kwargs["prefixes"]), **self._text_prefixes})
        write_used(data_graph, self._text_used, self._text_prefixes, kwargs["prefixes"])  # only now the run succeeded
        return result

    def check(self, data_graph: Any = None) -> Any:
        """``starlayer.sparql.check_query`` on this object's text with its own parameters, so a caller repeats none of them; never run on the data.

        The prefixes that count as declared are the ones the object was created with (``found_prefixes``) and, when ``data_graph`` is given (data for its prefixes, not
        a setting), those the graph binds. Nothing is run on it.
        """
        kwargs: dict[str, Any] = dict(
            prefixes=self.prefixes,
            base=self._base,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )
        from starlayer.sparql.check import check_query

        graph_prefixes = {} if data_graph is None else explicit_map(getattr(data_graph, "prefixes", None))
        return check_query(
            self._text,
            {**graph_prefixes, **self._prefixes_for(kwargs["prefixes"])},
            custom_functions=kwargs["custom_functions"],
            custom_aggregate_functions=kwargs["custom_aggregate_functions"],
            base=kwargs["base"],
        )

    def update(self, data_graph: Any) -> None:
        """Run the bound SPARQL Update text on ``data_graph``, changing it. Query text raises ``ExecutionError`` (kind
        ``"unsupported"``) naming :meth:`query`.

        Args:
            data_graph: The graph to change (required): a ``StarGraph``, a dataset or a bare store.

        """
        if _lo.enabled():
            _lo.record(self, "update", data_graph)
        if not self._is_update:
            raise _wrong_method("update", "query")
        kwargs: dict[str, Any] = dict(
            prefixes=self.prefixes,
            initBindings=self.initBindings,
            base=self._base,
            custom_functions=self.custom_functions,
            custom_aggregate_functions=self.custom_aggregate_functions,
        )
        from starlayer.graph.inputs import as_oxigraph

        data_graph = as_oxigraph(data_graph)
        own = kwargs.pop("prefixes")
        kwargs["initNs"] = self._prefixes_for(own)  # the rdflib-style name the graph's update() takes
        data_graph._update_with(self._text, **kwargs)
        write_used(data_graph, self._text_used, self._text_prefixes, own)  # only now the run succeeded


def _wrong_method(called: str, instead: str) -> Any:
    from starlayer.errors import ExecutionError

    form = "SPARQL Update" if called == "query" else "a query"
    return ExecutionError(f"StarQuery.{called}() was given text that is {form}: call {instead}() instead", kind="unsupported",
                          context=f"StarQuery.{called}")
