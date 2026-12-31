"""``ValueValidation``: the answer of ``validate_value()``, whether one value is accepted by a property shape for a node."""

from __future__ import annotations

from starlayer.help import has_help

import json
from dataclasses import dataclass
from typing import Any

from starlayer.graph.qnames import JsonTerms, iris_option
from starlayer.shacl.report_results import (
    ValidationResults,
    results_blanks,
    results_prefixes,
)


@has_help
@dataclass(frozen=True)
class ValueValidation:
    """What ``validate_value()`` found for one value of one property shape.

    ``conforms`` is the validation's own rule (the severity floor included). ``results`` are the top-level results of validating the
    focus node against the property shape given, as a ``ValidationResults`` of ``ReportResult``, most severe first (``check.results.to_table()`` writes them).

    This is that property shape only: its own constraints and what it reaches (``sh:node``, ``sh:or``, nested property shapes). It is
    not the shapes-about-shapes layer, so a value this shape accepts but that is not, for example, a valid regular expression is
    accepted here; the regex and SPARQL-text checks of ``meta_validate`` are separate shapes (``stsh:RegexShape``,
    ``stsh:SPARQLQueryTextShape``) and answer a different question, whether the shapes graph being edited is well formed."""

    conforms: bool
    results: ValidationResults

    def to_dict(self) -> dict[str, Any]:
        """``conforms`` and the ``results`` as ``ReportResult.to_dict`` writes them. ``to_json(typed=True, iris="full")`` writes the same."""
        return self._dict("full", False, True)

    def _dict(self, iris: str, prefix_map: bool, typed: bool) -> dict[str, Any]:
        full, with_map = iris_option(iris, prefix_map)
        terms = JsonTerms(results_prefixes(self.results), typed, full, results_blanks(self.results))
        out = {"conforms": self.conforms, "results": [r._dict(terms) for r in self.results]}
        return {"prefixes": terms.mapping(), **out} if with_map else out

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The check as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefix_map=True`` adds the prefix
        map, and ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns."""
        return json.dumps(self._dict(iris, prefix_map, typed), indent=indent, ensure_ascii=False)
