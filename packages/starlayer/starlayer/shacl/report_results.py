"""Reading a validation report: ``ReportResult``, ``report_results()`` and ``diff_reports()``.

An application shows each problem beside the node and field it is about; this module is the one place that reads the
``sh:ValidationResult`` nodes of a report graph (the ``report_graph`` of a ``ValidationReport``, of a ``ShapeError`` of kind ``"meta"``, or any
graph holding ``sh:ValidationReport`` nodes), so the application does not re-read the vocabulary itself.
"""

from __future__ import annotations

from starlayer.help import documented, has_help

import json
from dataclasses import dataclass, field, replace
from typing import Any

import pyoxigraph as ox

from starlayer.graph.qnames import JsonTerms, graph_blank_labels, iris_option
from starlayer.shacl.engine.terms import SH, engine_view, n3, text

_RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")

# Most severe first; a user-defined severity sorts after these, by its IRI.
_SEVERITIES = ("Violation", "Warning", "Info", "Debug", "Trace")
_SEVERITY_RANK = {SH[name]: rank for rank, name in enumerate(_SEVERITIES)}

# What a result node says through its own fields; any other predicate on it is an annotation (sh:resultAnnotation of a shape).
_OWN_PREDICATES = frozenset(
    {
        _RDF_TYPE,
        SH.focusNode,
        SH.resultPath,
        SH.value,
        SH.sourceConstraintComponent,
        SH.sourceShape,
        SH.sourceConstraint,
        SH.resultSeverity,
        SH.resultMessage,
        SH.detail,
    }
)


def severity_rank(severity: Any) -> int:
    """0 for the most severe; a user-defined severity ranks after the five of SHACL 1.2."""
    return _SEVERITY_RANK.get(severity, len(_SEVERITIES))


def severity_name(severity: Any) -> str:
    """The name of a severity term as ``ReportResult.severity_name`` gives it."""
    rank = _SEVERITY_RANK.get(severity)
    return _SEVERITIES[rank] if rank is not None else text(severity)


def _key(term: Any) -> tuple[str, str]:
    """A total order for terms that may be absent: by text, then by the N-Triples form so equal text of different kinds stays ordered."""
    return ("", "") if term is None else (text(term), n3(term))


def _message(terms: Any, message: Any) -> Any:
    """A message as ``terms`` writes it, with the whole IRIs in its text abbreviated as ``ValidationResults.to_table()`` does (the default
    message is stored with whole IRIs; ``iris="full"`` leaves them)."""
    out = terms(message)
    if isinstance(out, str):
        return terms.text(out)
    if isinstance(out, dict) and isinstance(out.get("value"), str):
        return {**out, "value": terms.text(out["value"])}
    return out


@has_help
@dataclass(frozen=True)
class ReportResult:
    """One ``sh:ValidationResult`` of a report, read into plain fields.

    ``node`` is the result node in the report graph. ``path`` is the ``sh:resultPath`` term as written (a blank node for a complex
    path), ``None`` for a result about the node itself. ``value`` is only meaningful when ``has_value`` is true: a result such as
    ``sh:minCount`` has no value, which is different from a value that is ``None``. ``severity`` is ``sh:Violation`` when the result
    names none. ``messages`` and ``annotations`` are in a stable order. ``details`` are the nested ``sh:detail`` results, which are
    not results of the report on their own. ``focus``, ``component`` and ``source_shape`` are ``None`` only for a hand-written
    result that lacks them."""

    node: Any
    focus: Any
    path: Any
    value: Any
    has_value: bool
    component: Any
    source_shape: Any
    source_constraint: Any
    severity: Any
    messages: tuple[Any, ...]
    details: tuple[ReportResult, ...]
    annotations: tuple[tuple[Any, Any], ...] = ()
    _graph: Any = field(default=None, repr=False, compare=False)

    def to_dict(self) -> dict[str, Any]:
        """The whole result as plain Python values: whole IRIs, each literal as a dict with its datatype or language, and the blank-node
        labels (the result's own node, and a blank source shape or constraint), which differ between runs. ``to_json(typed=True, iris="full")``
        writes the same."""
        return self._dict(JsonTerms(getattr(self._graph, "prefixes", None), typed=True, full=True, blanks=graph_blank_labels(self._graph)))

    def _json_dict(self, iris: str, prefix_map: bool, typed: bool) -> dict[str, Any]:
        full, with_map = iris_option(iris, prefix_map)
        terms = JsonTerms(getattr(self._graph, "prefixes", None), typed, full, graph_blank_labels(self._graph))
        out = self._dict(terms)
        return {"prefixes": terms.mapping(), **out} if with_map else out

    def _dict(self, terms: Any) -> dict[str, Any]:
        out: dict[str, Any] = {"node": terms(self.node)}
        out["focus"] = terms(self.focus)
        if self.path is not None:
            out["path"] = terms(self.path)
        if self.has_value:
            out["value"] = terms(self.value)
        out["component"] = terms(self.component)
        if self.source_shape is not None:
            out["source_shape"] = terms(self.source_shape)
        if self.source_constraint is not None:
            out["source_constraint"] = terms(self.source_constraint)
        out["severity"] = self.severity_name
        out["messages"] = [_message(terms, m) for m in self.messages]
        if self.details:
            out["details"] = [d._dict(terms) for d in self.details]
        if self.annotations:
            out["annotations"] = [{"predicate": terms(p), "value": terms(o)} for p, o in self.annotations]
        return out

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The result as JSON text for reading, IRIs abbreviated with the prefixes of the report graph. ``prefix_map=True`` adds a ``"prefixes"``
        entry saying what the ones used stand for; ``typed=True`` and ``iris="full"`` together write what ``to_dict`` returns."""
        return json.dumps(self._json_dict(iris, prefix_map, typed), indent=indent, ensure_ascii=False)

    @property
    def severity_name(self) -> str:
        """``"Violation"``, ``"Warning"``, ``"Info"``, ``"Debug"`` or ``"Trace"``; the IRI text for a user-defined severity."""
        return severity_name(self.severity)

    def identity(self) -> tuple:
        """What makes two results the same mistake: the node, field and value it is about, the constraint and the severity; not the
        result node's label and not the message text."""
        return (self.focus, self.path, self.value if self.has_value else None, self.has_value, self.component, self.source_shape, self.severity)

    def _sort_key(self) -> tuple:
        rank = severity_rank(self.severity)
        return (
            rank,
            _key(self.severity) if rank == len(_SEVERITIES) else ("", ""),
            _key(self.focus),
            _key(self.path),
            _key(self.component),
            self.has_value,
            _key(self.value),
            _key(self.source_shape),
            _key(self.source_constraint),
            tuple(_key(m) for m in self.messages),
        )


def _one(graph: Any, node: Any, predicate: Any) -> Any:
    """The value of a property that has one; the first in text order when a hand-written result has several."""
    found = sorted(graph.objects(node, predicate), key=_key)
    return found[0] if found else None


def _read(graph: Any, node: Any, seen: frozenset = frozenset()) -> ReportResult:
    """``node`` as a ``ReportResult``; ``seen`` stops a ``sh:detail`` cycle in a hand-written graph."""
    values = list(graph.objects(node, SH.value))
    annotations = sorted(
        ((p, o) for _s, p, o in graph.triples((node, None, None)) if p not in _OWN_PREDICATES),
        key=lambda po: (_key(po[0]), _key(po[1])),
    )
    nested = seen | {node}
    details = sorted(
        (_read(graph, d, nested) for d in set(graph.objects(node, SH.detail)) if d not in nested),
        key=ReportResult._sort_key,
    )
    return ReportResult(
        node=node,
        focus=_one(graph, node, SH.focusNode),
        path=_one(graph, node, SH.resultPath),
        value=min(values, key=_key) if values else None,
        has_value=bool(values),
        component=_one(graph, node, SH.sourceConstraintComponent),
        source_shape=_one(graph, node, SH.sourceShape),
        source_constraint=_one(graph, node, SH.sourceConstraint),
        severity=_one(graph, node, SH.resultSeverity) or SH.Violation,
        messages=tuple(sorted(graph.objects(node, SH.resultMessage), key=_key)),
        details=tuple(details),
        annotations=tuple(annotations),
    )


@documented(see="05.01")
def report_results(report_graph: Any) -> ValidationResults:
    """The top-level results of every ``sh:ValidationReport`` in ``report_graph`` (its ``sh:result`` values), most severe first, then by
    focus, path, component, value and source shape text, so the order never depends on how the store enumerates.

    ``report_graph`` is a ``StarGraph``, ``StarDataset`` or store, as for the other entry points (an rdflib graph is a
    ``TypeError`` naming ``StarGraph.from_rdflib``); it is not changed. Nested ``sh:detail`` results are in ``ReportResult.details``
    and are not listed here."""
    graph = engine_view(report_graph, "report graph")
    nodes = {
        result
        for report in graph.subjects(_RDF_TYPE, SH.ValidationReport)
        for result in graph.objects(report, SH.result)
    }
    found = tuple(sorted((_read(graph, n) for n in nodes), key=ReportResult._sort_key))
    return ValidationResults(_with_graph(r, report_graph) for r in found)


def _with_graph(result: ReportResult, source: Any) -> ReportResult:
    """``result`` and its details remember the graph they were read from, whose prefixes ``to_dict`` uses."""
    return replace(result, details=tuple(_with_graph(d, source) for d in result.details), _graph=source)


def deduplicate(results: tuple[ReportResult, ...]) -> ValidationResults:
    """``results`` without a result that repeats an earlier one in focus, path, value, component, source shape, severity and messages."""
    seen: set = set()
    kept = []
    for result in results:
        key = (result.identity(), result.messages)
        if key not in seen:
            seen.add(key)
            kept.append(result)
    return ValidationResults(kept)


@has_help(groups=("Read", "As data"), default_groups={"count": "Read", "index": "Read"})
class ValidationResults(tuple):
    """The results of a validation as a ``tuple`` of ``ReportResult``, most severe first: what ``ValidationReport.results``, ``for_node()``, ``node_level()``,
    ``for_field()``, ``deduplicated()`` and ``report_results()`` return. Indexing, iteration, ``len``, equality and pickling are a tuple's (a slice is a plain
    tuple). It writes itself as a table, CSV or JSON, so ``report.for_node(x).to_table()`` is the table of those results; a collection with no results gives the header
    only. IRIs are abbreviated with the prefixes of the report graph the results were read from."""

    __slots__ = ()

    def __new__(cls, items: Any = ()) -> ValidationResults:
        return super().__new__(cls, items)

    def to_dict(self) -> list[dict[str, Any]]:
        """The results as a list of ``ReportResult.to_dict`` dicts. ``to_json(typed=True, iris="full")`` writes the same."""
        return self._dicts("full", False, True)[1]

    def _dicts(self, iris: str, prefix_map: bool, typed: bool) -> tuple[dict[str, str] | None, list[dict[str, Any]]]:
        full, with_map = iris_option(iris, prefix_map)
        terms = JsonTerms(results_prefixes(self), typed, full, results_blanks(self))
        listed = [r._dict(terms) for r in self]
        return (terms.mapping() if with_map else None), listed

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The results as a JSON list for reading, IRIs abbreviated with the prefixes of the report graph. With ``prefix_map=True`` the JSON is an object
        ``{"prefixes": ..., "results": [...]}`` (a list has no place for the map). ``typed=True`` and ``iris="full"`` together write what ``to_dict`` returns."""
        prefixes, listed = self._dicts(iris, prefix_map, typed)
        return json.dumps(listed if prefixes is None else {"prefixes": prefixes, "results": listed}, indent=indent, ensure_ascii=False)

    def to_table(self, iris: str = "short", annotations: bool = True, skip_language: bool = False) -> str:
        """The results as aligned text for reading, one line for each: its severity, focus node, path, value, constraint component and message, most
        severe first (a blank cell where a result has no path or value), then a column for each property the results carry as a ``sh:resultAnnotation``
        (``annotations=False`` leaves them out). IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole. A language-tagged value is written ``"text"@lang``;
        ``skip_language=True`` writes its text alone. No results give the header only."""
        return self._write(results_table, iris, "a table", annotations, skip_language)

    def to_csv(self, iris: str = "short", annotations: bool = True, skip_language: bool = False) -> str:
        """The cells of ``to_table()`` as CSV text: a header line, then one line for each result (several messages or annotation values in a cell are joined by ``;``).
        IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole, and ``annotations=False`` leaves the annotation columns out;
        a language-tagged value is written ``"text"@lang`` unless ``skip_language=True``."""
        return self._write(results_csv, iris, "a CSV", annotations, skip_language)

    def _write(self, write: Any, iris: str, what: str, annotations: bool, skip_language: bool = False) -> str:
        from starlayer.graph.show import tabular_full

        terms = JsonTerms(results_prefixes(self), full=tabular_full(iris, what), blanks=results_blanks(self), tagged=not skip_language)
        return write(self, terms, annotations=annotations)


class _TargetTerms(tuple):
    """What ``target_nodes`` and ``target_shapes`` return: a ``tuple`` of pyoxigraph terms, in the order the engine found them and without duplicates. Every
    ``tuple`` operation is unchanged; the class adds the output family of the other result objects. A term is written as a prefixed name with the prefixes of
    the data graph it was found in and then the default prefix set (``<iri>`` when none fits), a literal as its text, a blank node as ``_:label`` and a triple term in N3."""

    _column = "node"

    def __new__(cls, items: Any = (), prefixes: Any = None) -> Any:
        self = super().__new__(cls, items)
        self._prefixes = prefixes
        return self

    def to_dict(self) -> list[Any]:
        """The terms as a list, written as ``to_json()`` writes them by default."""
        return self._dicts("short", False, False)[1]

    def _dicts(self, iris: str, prefix_map: bool, typed: bool) -> tuple[dict[str, str] | None, list[Any]]:
        full, with_map = iris_option(iris, prefix_map)
        terms = JsonTerms(self._prefixes, typed, full)
        listed = [terms(t) for t in self]
        return (terms.mapping() if with_map else None), listed

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The terms as a JSON list for reading. With ``prefix_map=True`` the JSON is an object ``{"prefixes": ..., "terms": [...]}``; ``iris="full"`` writes whole
        IRIs and ``typed=True`` writes a literal as a dict with its datatype or language."""
        prefixes, listed = self._dicts(iris, prefix_map, typed)
        return json.dumps(listed if prefixes is None else {"prefixes": prefixes, "terms": listed}, indent=indent, ensure_ascii=False)

    def to_table(self, iris: str = "short", skip_language: bool = False) -> str:
        """The terms as aligned text for reading, a one-column table; no terms give the header only. ``iris="full"`` writes whole IRIs and
        ``skip_language=True`` writes a language-tagged literal as its text alone."""
        from starlayer.graph.show import table_text

        return table_text(*self._rows(iris, skip_language))

    def to_csv(self, iris: str = "short", skip_language: bool = False) -> str:
        """The cells of ``to_table()`` as CSV text."""
        from starlayer.graph.show import csv_text

        return csv_text(*self._rows(iris, skip_language))

    def _rows(self, iris: str, skip_language: bool) -> tuple[list[str], list[list[str]]]:
        from starlayer.graph.show import tabular_full

        terms = JsonTerms(self._prefixes, full=tabular_full(iris), tagged=not skip_language)
        return [self._column], [[str(terms(t))] for t in self]


@has_help(groups=("Read", "As data"), default_groups={"count": "Read", "index": "Read"})
class TargetNodes(_TargetTerms):
    """The nodes a shape targets, as ``target_nodes()`` returns them; ``to_table()`` has one column, ``node``."""

    _column = "node"


@has_help(groups=("Read", "As data"), default_groups={"count": "Read", "index": "Read"})
class TargetShapes(_TargetTerms):
    """The shapes that target a node, as ``target_shapes()`` returns them; ``to_table()`` has one column, ``shape``."""

    _column = "shape"


@has_help
@dataclass(frozen=True)
class ReportDiff:
    """The difference between two validations of the same data: ``added`` results are in the new report only, ``fixed`` ones in the old
    report only, ``unchanged`` ones in both (taken from the new report)."""

    added: ValidationResults
    fixed: ValidationResults
    unchanged: ValidationResults

    def to_dict(self) -> dict[str, Any]:
        """``added``, ``fixed`` and ``unchanged``, each a list of results as ``ReportResult.to_dict`` writes them. ``to_json(typed=True,
        iris="full")`` writes the same."""
        return self._dict("full", False, True)

    def _dict(self, iris: str, prefix_map: bool, typed: bool) -> dict[str, Any]:
        full, with_map = iris_option(iris, prefix_map)
        terms = JsonTerms(results_prefixes(self.added + self.fixed + self.unchanged), typed, full, results_blanks(self.added + self.fixed + self.unchanged))
        out = {name: [r._dict(terms) for r in getattr(self, name)] for name in ("added", "fixed", "unchanged")}
        return {"prefixes": terms.mapping(), **out} if with_map else out

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The difference as JSON text for reading, IRIs abbreviated with the prefixes of the report graphs; ``prefix_map=True`` adds the
        prefix map, and ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns."""
        return json.dumps(self._dict(iris, prefix_map, typed), indent=indent, ensure_ascii=False)

    def to_table(self, iris: str = "short", annotations: bool = True, skip_language: bool = False) -> str:
        """The results as aligned text for reading, one line each, with a first column ``change`` that says ``added``, ``fixed`` or ``unchanged``; the other columns are those of
        ``ValidationResults.to_table()``. IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole; ``skip_language=True`` writes a language-tagged value as its text alone."""
        return self._write(results_table, iris, "a table", annotations, skip_language)

    def to_csv(self, iris: str = "short", annotations: bool = True, skip_language: bool = False) -> str:
        """The cells of ``to_table()`` as CSV text: a ``change`` column, then the columns of ``ValidationResults.to_csv()``."""
        return self._write(results_csv, iris, "a CSV", annotations, skip_language)

    def _write(self, write: Any, iris: str, what: str, annotations: bool, skip_language: bool = False) -> str:
        from starlayer.graph.show import tabular_full

        every = self.added + self.fixed + self.unchanged
        terms = JsonTerms(results_prefixes(every), full=tabular_full(iris, what), blanks=results_blanks(every), tagged=not skip_language)
        changes = ["added"] * len(self.added) + ["fixed"] * len(self.fixed) + ["unchanged"] * len(self.unchanged)
        return write(every, terms, ("change", changes), annotations)


def results_table(results: Any, terms: JsonTerms, lead: Any = None, annotations: bool = True) -> str:
    """``results`` as aligned text (``results_rows`` says what the cells are)."""
    from starlayer.graph.show import table_text

    return table_text(*results_rows(results, terms, lead, annotations))


def results_csv(results: Any, terms: JsonTerms, lead: Any = None, annotations: bool = True) -> str:
    """The cells of ``results_table`` as CSV text."""
    from starlayer.graph.show import csv_text

    return csv_text(*results_rows(results, terms, lead, annotations))


def results_rows(results: Any, terms: JsonTerms, lead: Any = None, annotations: bool = True) -> tuple[list[str], list[list[str]]]:
    """The header and the rows of ``results``, one row each: severity, focus node, path, value, constraint component and message (a blank cell where a result has no path or value;
    several messages are joined by ``;``). ``lead`` is an optional ``(heading, text for each result)`` column written first. Each property a result carries as
    an annotation (``sh:resultAnnotation``) has a column after ``message``, headed by the property and blank for a result without it, several values joined by
    ``;``; ``annotations=False`` leaves them out."""
    header = ["severity", "focus", "path", "value", "component", "message"]
    body = [
        [
            r.severity_name,
            terms(r.focus),
            "" if r.path is None else terms(r.path),
            terms(r.value) if r.has_value else "",
            terms(r.component),
            terms.text("; ".join(getattr(m, "value", str(m)) for m in r.messages)),
        ]
        for r in results
    ]
    if annotations:
        properties = sorted({p for r in results for p, _o in r.annotations}, key=lambda p: terms(p))
        header += [terms(p) for p in properties]
        for row, r in zip(body, results, strict=True):
            row += ["; ".join(terms(o) for q, o in r.annotations if q == p) for p in properties]
    if lead is not None:
        header = [lead[0], *header]
        body = [[text, *row] for text, row in zip(lead[1], body, strict=True)]
    return header, body


def results_blanks(results: Any) -> Any:
    """The short blank-node labels of the report graph of the first of ``results`` that has one."""
    for result in results:
        graph = getattr(result, "_graph", None)
        if graph is not None:
            return graph_blank_labels(graph)
    return None


def results_prefixes(results: Any) -> dict[str, str] | None:
    """The prefixes of the report graph of the first of ``results`` that has one (the results of one report share their graph)."""
    for result in results:
        graph = getattr(result, "_graph", None)
        if graph is not None:
            return getattr(graph, "prefixes", None)
    return None


def _distinct(report: Any) -> dict:
    """The de-duplicated results of a ``ValidationReport`` or a report graph by identity, the first of each."""
    graph = getattr(report, "report_graph", report)
    found: dict = {}
    for result in deduplicate(report_results(graph)):
        found.setdefault(result.identity(), result)
    return found


@documented(see="05.12")
def diff_reports(old: Any, new: Any) -> ReportDiff:
    """Compare two validations by what each result is about (focus, path, value, component, source shape, severity), not by the
    result node's label or the message text; a mistake reported twice counts once. ``old`` and ``new`` are each a ``ValidationReport``
    or a report graph.

    A focus node (or value) that is a blank node compares by its label, so two validations of different parses of the same data do not
    line up on blank nodes: such results show as both ``fixed`` and ``added``. Compare validations of one loaded graph, or of graphs
    whose blank nodes keep their labels."""
    before, after = _distinct(old), _distinct(new)
    return ReportDiff(
        added=ValidationResults(r for k, r in after.items() if k not in before),
        fixed=ValidationResults(r for k, r in before.items() if k not in after),
        unchanged=ValidationResults(r for k, r in after.items() if k in before),
    )
