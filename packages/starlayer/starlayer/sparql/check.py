"""``check_query()``: is this text a SPARQL 1.2 query or update, and what is wrong or doubtful about it. ``StarRuleSet.check()`` gives the same
report for a rule set."""

from __future__ import annotations

from starlayer.graph.prefixes import prefix_header

from starlayer.help import documented

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from starlayer.errors import ExecutionError, FormatError, reraise_unless
from starlayer.graph.show import showable
from starlayer.help import documented, has_help
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


__all__ = ["Check", "Problem", "check_query"]

_FORMS = {
    "SelectQuery": "SELECT",
    "AskQuery": "ASK",
    "ConstructQuery": "CONSTRUCT",
    "DescribeQuery": "DESCRIBE",
    "UpdateRequest": "UPDATE",
}
_SHACL_RESULT_MESSAGE = "http://www.w3.org/ns/shacl#resultMessage"


@has_help
@showable
@dataclass(frozen=True)
class Problem:
    """One finding of a check: about a query text, a rule set or a shapes graph.

    ``kind`` is ``"syntax"`` (outside the grammar), ``"prefix"`` (a prefix the text does not declare: a warning when no ``prefixes`` were given, else an error), ``"version"`` (a ``VERSION``
    directive the text contradicts, or an unknown one), ``"engine"`` (Oxigraph rejected it) or ``"shape"``
    (a finding of the ``sqe:`` shapes, such as a variable that is never bound). A rule set (``StarRuleSet.check()``) adds ``"srl"`` (a §4.2
    well-formedness condition), ``"plan"`` (the rules cannot be ordered) and ``"imports"`` (an ``IMPORTS`` that is not resolved, a warning). A shapes graph (``StarShacl.check()``) has ``"imports"`` (an ``owl:imports`` that is not resolved, an error), ``"meta"`` (a result of the
    meta-SHACL check) and ``"compile"`` (a malformed or unsupported shape).
    ``severity`` is ``"error"`` or ``"warning"``: a warning is legal text that is probably a mistake. ``line`` and ``column`` (1-based) are known for syntax and prefix findings.
    """

    kind: str
    severity: str
    message: str
    line: int | None = None
    column: int | None = None


@has_help
@showable
@dataclass(frozen=True)
class Check:
    """What a check found: the ``form`` and every ``problems`` entry, and ``ok`` when none is an error. ``StarQuery.check()`` and ``check_query`` give the form of the query
    text (``"SELECT"``, ``"ASK"``, ``"CONSTRUCT"``, ``"DESCRIBE"`` or ``"UPDATE"``; ``None`` when the text does not parse), ``StarRuleSet.check()`` gives ``"RULES"`` and
    ``StarShacl.check()`` gives ``"SHAPES"`` (``None`` when the processor has no shapes graph)."""

    form: str | None
    problems: tuple[Problem, ...] = ()

    @property
    def errors(self) -> tuple[Problem, ...]:
        """The problems that make the text wrong."""
        return tuple(p for p in self.problems if p.severity == "error")

    @property
    def warnings(self) -> tuple[Problem, ...]:
        """The problems that leave the text legal."""
        return tuple(p for p in self.problems if p.severity == "warning")

    @property
    def ok(self) -> bool:
        """True when there is no error; warnings do not count."""
        return not self.errors


_UNDECLARED_PREFIX = re.compile(r"undeclared prefix '([^']*)'")


def _parse_once(text: str, prefixes: Mapping[str, str], base: str | None = None) -> tuple[Any, Problem | None]:
    """The AST of a query, else of an update, else the problem the better-matching grammar found."""
    from starlayer.sparql.parse_sparql import (
        parse_sparql,
        parse_sparql_update,
    )

    try:
        return parse_sparql(text, base, dict(prefixes) or None), None
    except ExecutionError as error:  # nested too deeply to parse: a problem of the text, at its start
        reraise_unless(error, "limit")
        return None, Problem("syntax", "error", str(error), 1, 1)
    except FormatError as query_error:
        # the update parser takes no prefixes, so they go in front as PREFIX lines
        head = prefix_header(prefixes)
        try:
            return parse_sparql_update(head + text, base), None
        except ExecutionError as error:
            reraise_unless(error, "limit")
            return None, Problem("syntax", "error", str(error), 1, 1)
        except FormatError as update_error:
            # the text is meant as whichever grammar read further before failing: a query typo is far in, a non-query fails at the start
            if update_error.pos - len(head) > query_error.pos:
                error, line = update_error, update_error.line - head.count("\n")
            else:
                error, line = query_error, query_error.line
            kind = "prefix" if error.why.startswith("undeclared prefix") else "syntax"
            return None, Problem(kind, "error", error.why, line, error.col)


def _parse(text: str, prefixes: Mapping[str, str] | None, base: str | None = None) -> tuple[Any, list[Problem], Problem | None]:
    """The AST, the undeclared prefixes found on the way as warnings, and the error that stopped the parse, if any.

    Without ``prefixes`` the graph the text will run against may declare them, so an undeclared prefix is a warning: it gets a
    placeholder namespace and the parse goes on, so the rest of the text is still checked.
    """
    declared = dict(prefixes or {})
    found: list[Problem] = []
    while True:
        ast, error = _parse_once(text, declared, base)
        if error is None:
            return ast, found, None
        match = _UNDECLARED_PREFIX.match(error.message)
        if match is None or prefixes is not None or match[1] in declared:
            return None, found, error
        found.append(Problem("prefix", "warning", error.message, error.line, error.column))
        declared[match[1]] = f"urn:starlayer:undeclared-prefix:{match[1]}/"


def _has_service(x: Any) -> bool:
    """Whether the tree has a ``SERVICE`` pattern: preparing such a query would send the request."""
    if hasattr(x, "kind") and hasattr(x, "f"):
        return x.kind == "Service" or any(_has_service(v) for v in x.f.values())
    if isinstance(x, (list, tuple)):
        return any(_has_service(v) for v in x)
    return False


def _version_problem(text: str) -> Problem | None:
    """The error ``query()`` would raise for the ``VERSION`` directive of ``text``."""
    from starlayer.graph.execution.sparql_text import check_native_version_conformance

    try:
        check_native_version_conformance(text)
    except FormatError as error:
        return Problem("version", "error", " ".join(str(error).split()))
    return None


def _engine_problem(text: str, prefixes: Mapping[str, str] | None, functions: dict[str, Any], base: str | None = None) -> Problem | None:
    """What Oxigraph says about a query run on an empty graph. Oxigraph has no prepare-only call."""
    from starlayer.graph import StarGraph

    try:
        StarGraph(prefixes=dict(prefixes or {}))._query_with(text, base=base, **functions)
    except FormatError as error:
        if error.context == "VERSION":
            return None  # reported as a version problem
        return Problem("engine", "error", " ".join(str(error).split()))
    except ExecutionError as error:  # the engine's RuntimeError, wrapped at the boundary; any other kind is not a problem of the query
        reraise_unless(error, "query")
        return Problem("engine", "error", " ".join(str(error).split()))
    except (ValueError, NotImplementedError) as error:  # a bad argument or a refusal of the wrapper
        return Problem("engine", "error", " ".join(str(error).split()))
    return None


def _shape_problems(ast: Any) -> list[Problem]:
    """The findings of the ``sqe:`` shapes on the query tree, as warnings."""
    import warnings

    from starlayer.graph import StarGraph
    from starlayer.shacl.engine.terms import StarLayerFidelityWarning
    from starlayer.sparql.parse_sparql import ast_to_triples
    from starlayer.sparql.sqe.shapes import _validate_shapes

    triples, _ = ast_to_triples(ast)
    tree = StarGraph(prefixes={})
    tree.extend(triples)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", StarLayerFidelityWarning)
        report = _validate_shapes(tree)
    if report.conforms:
        return []
    messages = {row.message.value for row in report.report_graph.query(f"SELECT ?message WHERE {{ ?result <{_SHACL_RESULT_MESSAGE}> ?message }}")}
    return [Problem("shape", "warning", message) for message in sorted(messages)]


@documented(see="03.03")
def check_query(
    text: str,
    prefixes: Mapping[str, str] | None = None,
    *,
    custom_functions: Mapping[Any, Any] | None = None,
    custom_aggregate_functions: Mapping[Any, Any] | None = None,
    base: str | None = None,
) -> Check:
    """Check ``text`` as a SPARQL 1.2 query or update: the grammar, its ``VERSION`` directive, the ``sqe:`` shapes and, for a query,
    Oxigraph, which has the last word on what it accepts.

    ``prefixes`` (prefix to namespace, such as ``graph.prefixes``) are taken as declared before the text. Without them an undeclared
    prefix is a warning, since the graph the text runs against may declare it; with them it is an error. Oxigraph runs the query on an
    empty graph, so ``custom_functions`` and ``custom_aggregate_functions`` (as for ``query()``) must name the functions the text calls.
    ``base`` resolves the relative IRIs of the text, as for ``query()``.
    An update, a query with a ``SERVICE`` clause (which would send the request) and a text with an undeclared prefix are not run.
    """
    ast, problems, error = _parse(text, prefixes, base)
    if error is not None:
        return Check(None, (*problems, error))
    form = _FORMS.get(ast.kind)
    undeclared = bool(problems)
    version = _version_problem(text)
    if version is not None:
        problems.append(version)
    if form != "UPDATE" and not undeclared and not _has_service(ast):
        functions = {"custom_functions": custom_functions, "custom_aggregate_functions": custom_aggregate_functions}
        engine = _engine_problem(text, prefixes, {name: value for name, value in functions.items() if value}, base)
        if engine is not None:
            problems.append(engine)
    problems.extend(_shape_problems(ast))
    return Check(form, tuple(problems))


def _shape_results(report: Any, skip_messages: frozenset[str]) -> list[Problem]:
    """The results of a ``validate_sparql_tree`` report that nothing else of ``_check_rules`` has already said: the §4.2 shapes are the
    ``srl`` problems and the ordering finding is the ``plan`` one (``skip_messages``), and ``IMPORTS`` are the ``imports`` ones."""
    from starlayer.shacl.engine.terms import SH
    from starlayer.sparql.sqe.shapes import (
        _UNRESOLVED_IMPORTS_SHAPE,
        _WELL_FORMEDNESS_SHAPES,
    )

    graph = report.report_graph
    found = []
    for result in graph.subjects(SH.resultSeverity, None):
        shape = next(iter(graph.objects(result, SH.sourceShape)), None)
        message = " ".join(next(iter(graph.objects(result, SH.resultMessage))).value.split())
        if getattr(shape, "value", None) in _WELL_FORMEDNESS_SHAPES or shape == _UNRESOLVED_IMPORTS_SHAPE or message in skip_messages:
            continue
        severity = "warning" if (result, SH.resultSeverity, SH.Warning) in graph else "error"
        found.append(Problem("shape", severity, message))
    return sorted(found, key=lambda problem: problem.message)


def _check_rules(rules: Any, prefixes: Mapping[str, str] | None, base: str | None, imports_loader: StarLoader | None = None, follow_imports: bool = True) -> Check:
    """``StarRuleSet.check()``: the problems of the rule set's text with ``prefixes`` taken as declared before it (``None``: the graph it runs on may
    declare them, so an undeclared prefix is a warning and gets a placeholder namespace, as in ``check_query``), ``imports_loader`` the rule set's (or
    the call's) loader that resolves the ``IMPORTS`` when ``follow_imports`` is true. Reads the rule set as its text gives it, so ``base`` can differ from the bound one. Nothing is run."""
    from starlayer.graph.imports import ImportProblems

    from . import srl, srl_eval, srl_semantic_checks
    from .parse_srl import parse_srl
    from .prefix_resolution import _PLACEHOLDER_NAMESPACE
    from .syntax_tree import validate_sparql_tree

    text = rules.source
    declared = {name: str(namespace) for name, namespace in (prefixes or {}).items()}
    problems: list[Problem] = []
    while True:
        try:
            parsed = parse_srl(text, base, dict(declared))
            break
        except FormatError as error:
            match = _UNDECLARED_PREFIX.match(error.why)
            kind = "prefix" if match else "syntax"
            if match is None or prefixes is not None or match[1] in declared:
                return Check(None, (*problems, Problem(kind, "error", error.why, error.line, error.col)))
            problems.append(Problem("prefix", "warning", error.why, error.line, error.col))
            declared[match[1]] = f"{_PLACEHOLDER_NAMESPACE}{match[1]}/"
    if parsed.imports and not follow_imports:
        parsed = parsed._copy(imports=[])
    elif parsed.imports and not problems:  # the names in an IMPORTS may be among the undeclared prefixes: nothing is loaded for a placeholder
        gathered = ImportProblems()
        try:
            parsed = parsed._with_imports_resolved(imports_loader, True, collect=gathered)
        except (ExecutionError, FormatError) as error:  # a loader that raises, or text that is no rule set
            if isinstance(error, ExecutionError):
                reraise_unless(error, "import")
            problems.append(Problem("imports", "warning", " ".join(str(error).split())))
            parsed = parsed._copy(imports=[])
        why = "no imports_loader was given" if imports_loader is None else "the imports_loader returned no rule set for it"
        problems.extend(Problem("imports", "warning", f"IMPORTS <{iri.value}> is not resolved: {why}") for iri in gathered.unresolved)
    problems.extend(
        Problem("srl", "error", srl_semantic_checks._describe(issue)) for issue in srl_semantic_checks._check_ruleset(parsed)
    )
    ordering = frozenset()
    try:
        srl_eval._stratify(parsed)
    except ExecutionError as error:
        reraise_unless(error, "rule")
        message = " ".join(str(error).split())
        ordering = frozenset({message})
        problems.append(Problem("plan", "error", message))
    import warnings

    from starlayer.shacl.engine.terms import StarLayerFidelityWarning

    tree, _ = srl._ruleset_to_tree(parsed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", StarLayerFidelityWarning)  # as in _shape_problems: a literal's stored form is not the rule set's problem
        report = validate_sparql_tree(tree)
    problems.extend(_shape_results(report, ordering))
    return Check("RULES", tuple(problems))
