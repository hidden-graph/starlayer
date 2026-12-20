"""Result types returned by ``validate()`` and ``apply_rules()``."""

from __future__ import annotations

from starlayer.help import has_help

from starlayer.help import documented, has_help

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from starlayer.graph.qnames import JsonTerms, graph_blank_labels, iris_option
from starlayer.graph.show import showable
from starlayer.shacl.engine.terms import SH, engine_view, to_engine
from starlayer.shacl.report_results import (
    ReportResult,
    deduplicate,
    report_results,
    results_csv,
    results_table,
    severity_name,
    severity_rank,
)


@dataclass(frozen=True)
class ExecutionDiagnostics:
    """Counters of one validation run: the type of ``ValidationReport.diagnostics``. The engine handles RDF 1.2 triple terms
    natively, so the encode/decode counters stay 0 (kept so code that reads them keeps working). Not a type you'd construct
    directly."""

    encode_graph_calls: int = 0
    decode_graph_calls: int = 0
    encoded_triple_terms: int = 0
    decoded_triple_terms: int = 0
    generated_support_triples: int = 0
    encoded_data_triples: int = 0
    report_triples: int = 0
    inplace_data_triples: int = 0
    recursion_revisits: int = 0
    """How many (shape, node) pairs were already being evaluated further up and were assumed to conform: the number of times a
    recursive shape met a cycle in the data (a (shape, node) pair already being evaluated further up is assumed to conform). 0 for data with no cycle."""


@has_help(groups=("Results", "Show", "As data"))
@dataclass(frozen=True, init=False)
class ValidationReport:
    """StarLayer's object holding the whole outcome of ``validate()``: ``conforms``, the ``sh:ValidationReport`` as a graph
    (``report_graph``) and as text (``report_text``), and ``diagnostics``. An individual result inside the report is an
    ``sh:ValidationResult`` node in ``report_graph``, not an instance of this class.

    ``data_graph`` is only populated when the call used ``inplace=True``
    (the ``"rules"`` mode's own default) - the caller's own data graph,
    mutated with any in-place changes decoded back; ``None`` otherwise,
    not an error. ``diagnostics`` is an ``ExecutionDiagnostics``.

    ``report_text`` is built on first read (it costs about as much as the validation itself on small data, and most callers only read
    ``conforms`` or the report graph); it may be passed to the constructor as a string or as a function that returns one. A lazily
    built text describes the graphs as they are when it is first read. ``report_graph`` and ``diagnostics`` may likewise be passed as a
    function; ``validate()`` does, and writes the graph when it is first read (or in the call, with ``build="graph"``), so a caller
    that never reads it never pays for it. The report graph is the same either way and is written once.
    """

    conforms: bool
    _report_graph: Any = field(repr=False)
    data_graph: Any | None = None
    _diagnostics: Any = field(default=None, repr=False)
    _report_text: Any = field(default=None, repr=False, compare=False)

    def __init__(
        self,
        conforms: bool,
        report_graph: Any,
        report_text: str | Callable[[], str],
        data_graph: Any | None = None,
        diagnostics: ExecutionDiagnostics | Callable[[], ExecutionDiagnostics] | None = None,
    ) -> None:
        """Build a result; ``report_text`` may be a string or a function that builds it on first read.

        Args:
            report_graph: the report graph, or a zero-argument function that writes and returns it on first read.
            report_text: the report text, or a zero-argument function that returns it; the result is cached after the first successful call.
            diagnostics: the diagnostics, or a zero-argument function that returns them on first read.
        """
        for name, value in (
            ("conforms", conforms),
            ("_report_graph", report_graph),
            ("data_graph", data_graph),
            ("_diagnostics", diagnostics),
            ("_report_text", report_text),
        ):
            object.__setattr__(self, name, value)

    @staticmethod
    def _is_function(value: Any) -> bool:
        return callable(value) and not hasattr(value, "triples")  # (a graph is a value, even one that can be called)

    @property
    @documented(group="Show")
    def report_graph(self) -> Any:
        """The ``sh:ValidationReport`` as a graph, written on first read and kept."""
        graph = self._report_graph
        if self._is_function(graph):
            graph = graph()
            object.__setattr__(self, "_report_graph", graph)
        return graph

    @property
    @documented(group="Results")
    def diagnostics(self) -> ExecutionDiagnostics | None:
        """The ``ExecutionDiagnostics`` of the run (``report_triples`` counts the report graph, so reading it writes the graph)."""
        found = self._diagnostics
        if self._is_function(found):
            found = found()
            object.__setattr__(self, "_diagnostics", found)
        return found

    @property
    @documented(group="Show")
    def report_text(self) -> str:
        """The validation report as text, built on first read and cached."""
        text = self._report_text
        if callable(text):
            text = text()
            object.__setattr__(self, "_report_text", text)
        return text

    @cached_property
    def results(self) -> tuple[ReportResult, ...]:
        """The top-level results of ``report_graph``, most severe first (see ``report_results``); read once."""
        return report_results(self.report_graph)

    def to_dict(self) -> dict[str, Any]:
        """The whole report as plain Python values: ``conforms``, the severities the report says count against conformance
        (``conformance_disallows``, most severe first, left out when the report names none) and the ``results`` as ``ReportResult.to_dict``
        writes them. ``to_json(typed=True, iris="full")`` writes the same."""
        return self._dict("full", False, True)

    def _dict(self, iris: str, prefix_map: bool, typed: bool) -> dict[str, Any]:
        full, with_map = iris_option(iris, prefix_map)
        terms = JsonTerms(getattr(self.report_graph, "prefixes", None), typed, full, graph_blank_labels(self.report_graph))
        out: dict[str, Any] = {"conforms": self.conforms}
        disallows = {severity_name(o): o for o in engine_view(self.report_graph, "report graph").objects(None, SH.conformanceDisallows)}
        if disallows:
            out["conformance_disallows"] = sorted(disallows, key=lambda name: severity_rank(disallows[name]))
        out["results"] = [r._dict(terms) for r in self.results]
        return {"prefixes": terms.mapping(), **out} if with_map else out

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The report as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefix_map=True`` adds the prefix map.
        ``typed=True`` and ``iris="full"`` together write what ``to_dict`` returns (see ``ReportResult.to_json``)."""
        return json.dumps(self._dict(iris, prefix_map, typed), indent=indent, ensure_ascii=False)

    def to_table(self, iris: str = "short", annotations: bool = True, skip_language: bool = False) -> str:
        """The results as aligned text for reading, one line for each: its severity, focus node, path, value, constraint component and message, most
        severe first (a blank cell where a result has no path or value), then a column for each property the results carry as a ``sh:resultAnnotation``
        (``annotations=False`` leaves them out). IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole. A language-tagged value is written ``"text"@lang``;
        ``skip_language=True`` writes its text alone."""
        return self._write(results_table, iris, "a table", annotations, skip_language)

    def to_csv(self, iris: str = "short", annotations: bool = True, skip_language: bool = False) -> str:
        """The cells of ``to_table()`` as CSV text: a header line, then one line for each result (several messages or annotation values in a cell are joined by ``;``).
        IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole, and ``annotations=False`` leaves the annotation columns out;
        a language-tagged value is written ``"text"@lang`` unless ``skip_language=True``."""
        return self._write(results_csv, iris, "a CSV", annotations, skip_language)

    def _write(self, write: Any, iris: str, what: str, annotations: bool, skip_language: bool = False) -> str:
        from starlayer.graph.show import tabular_full

        terms = JsonTerms(getattr(self.report_graph, "prefixes", None), full=tabular_full(iris, what), blanks=graph_blank_labels(self.report_graph), tagged=not skip_language)
        return write(self.results, terms, annotations=annotations)

    @documented(group="Results")
    def for_node(self, node: Any) -> tuple[ReportResult, ...]:
        """The results whose focus node is ``node``."""
        node = to_engine(node)
        return tuple(r for r in self.results if r.focus == node)

    @documented(group="Results")
    def for_field(self, node: Any, path: Any) -> tuple[ReportResult, ...]:
        """The results about ``node`` whose ``sh:resultPath`` is the term ``path`` (an IRI matches a result whose path is that IRI)."""
        node, path = to_engine(node), to_engine(path)
        return tuple(r for r in self.results if r.focus == node and r.path == path)

    @documented(group="Results")
    def node_level(self, node: Any) -> tuple[ReportResult, ...]:
        """The results about ``node`` itself: its focus is ``node`` and they have no ``sh:resultPath``."""
        node = to_engine(node)
        return tuple(r for r in self.results if r.focus == node and r.path is None)

    @documented(group="Results")
    def counts(self) -> dict[str, int]:
        """Top-level results per severity name, in severity order and only for severities present, plus ``"total"``."""
        found: dict[str, int] = {}
        for r in self.results:
            found[r.severity_name] = found.get(r.severity_name, 0) + 1
        found["total"] = len(self.results)
        return found

    @documented(group="Results")
    def deduplicated(self) -> tuple[ReportResult, ...]:
        """``results`` without a result that repeats an earlier one (same focus, path, value, component, source shape, severity and
        messages). A property shape that several shapes targeting the same node share is evaluated, and reported, once per
        targeting shape; a mistake inside a nested ``sh:node`` / ``sh:memberShape`` is reported once, as ``sh:detail``, not as
        a top-level result for each level."""
        return deduplicate(self.results)


@has_help
@has_help
@dataclass(frozen=True)
class RulesResult:
    """Result of ``apply_rules()``: what the rules produced, and nothing else (nothing is validated).

    The rules run on an overlay over the caller's data, which is neither copied nor changed.

    ``inferred_graph`` is strictly the SHACL 1.2 Inference Rules spec's own "inference graph": only the triples rule execution
    produced (shape-attached ``sh:rule``, global ``sh:SPARQLRule`` / ``sh:RuleSet``, and ``sh:sourceRule`` provenance reifiers when
    asked for). It holds neither the base triples nor anything an entailment regime (``sh:entailment`` or ``entailment=``) added:
    entailment only lets the rules match correctly and is never persisted into the result.
    """

    inferred_graph: Any


@showable
@dataclass(frozen=True)
class CheckedInferenceResult(RulesResult):
    """A ``RulesResult`` that also carries a validation: what an SRL ``StarRuleSet.apply_rules(schema=...)`` returns. ``apply_rules()`` never
    returns one, because it validates nothing; SRL's ``schema=`` keyword validates the base data together with the inferred triples
    against the shapes it was given, and ``validation`` is that report."""

    validation: ValidationReport

    def _show(self, terms: Any) -> dict[str, Any]:
        """What ``to_dict()`` and ``to_json()`` write: the ``validation``. The inferred triples are a graph, shown with ``inferred_graph.serialize()``."""
        return {"validation": self.validation._dict("full" if terms.full else "short", False, terms.typed)}


# EvaluationResult/SubgraphExtractionResult were removed - evaluate()/
# extract_subgraph() return a plain graph (or None) directly instead of a
# wrapper dataclass. See each function's own docstring (subgraph_extraction.py,
# validator.py) for what the returned graph contains.
