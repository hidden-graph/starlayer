"""SHACL validation for ``sqe:`` graphs - a thin wrapper combining this
vocabulary's own hand-authored shapes (``sqe_shapes.ttl``) with the shared
expression shapes and ontology (``spexpr:``, from ``..expr_validation``),
since ``sqe:Filter``/``sqe:Bind`` reference ``spexpr:ExpressionShape`` by name
(``sh:node``) - that shape's own *definition* has to be present in the shapes
graph being validated against, not just its ontology class for RDFS reasoning.
Nothing here imports or loads ``salg``.

No public ``ontology_graph()``/``shapes_graph()`` of its own - same choice
``srl.py`` already made ("to avoid two paths to the same two graphs"; see
that module's own comment) and the same reason Manchester doesn't have
them either (`starontology.get_ontology_graph("sqe_owl")`/`"sqe_shacl"`
is the one real path to those graphs). The shapes for the ordered children (``tree:ord``) are the shared ``tree:`` ones, merged in by
``..expr_validation``. ``validate_tree()`` combines them
privately below, then adds what shapes cannot say: each query and update in a conforming tree must write out as text that the library's own parser reads, and the rules of a
rule set must be orderable (SRL section 4.4). One shapes graph holds the query, update and rule-set shapes.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any

from starlayer import starontology
from starlayer.errors import ExecutionError, FormatError, reraise_unless

from .._oxterms import RDF
from .vocab import SQE
from ..expr_validation import rdfs_entailed_copy, rdfs_schema

if TYPE_CHECKING:
    from starlayer.shacl.results import ValidationReport

RDF_TYPE = RDF.type
SHAPES_TURTLE = starontology.get_ontology_graph("sqe_shacl").serialize(format="turtle12")


def _merge_into(dst, src):
    """``dst += src``."""
    dst.extend(src)


@functools.lru_cache(maxsize=1)
def _schema() -> tuple[dict, dict, dict, dict]:
    """The closed schema maps of the ``sqe:`` + ``spexpr:`` ontology (see ``expr_validation.rdfs_schema``)."""
    return rdfs_schema(_ontology_graph())


def _entailed_copy(data_graph: Any) -> Any:
    """``data_graph`` closed under the RDFS rules the ``sqe:`` shapes rely on (see ``expr_validation.rdfs_entailed_copy``)."""
    return rdfs_entailed_copy(data_graph, _schema())


@functools.lru_cache(maxsize=1)
def _shapes_graph() -> Any:
    """The ``StarLayerGraph`` combining ``sqe:``'s own shapes with the shared expression shapes (``spexpr:``; see
    ``..expr_validation``), built once: validation never changes its shapes graph. Nothing here comes from ``salg:``."""
    from ..expr_validation import shapes_graph as spexpr_shapes_graph

    g = spexpr_shapes_graph()
    g.parse(data=SHAPES_TURTLE, format="turtle")
    return g


_PLANS: dict = {}  # the parsed Plan of ``_shapes_graph()``, kept across calls (see ``shacl._adapter.shared_plans``)


def _ontology_graph() -> Any:
    """A fresh ``StarLayerGraph`` combining ``sqe:``'s own RDFS ontology with the shared ``spexpr:`` one, which
    the RDFS-subclass entailment behind ``sh:node spexpr:ExpressionShape`` depends on."""
    from ..expr_validation import ontology_graph as spexpr_ontology_graph

    g = spexpr_ontology_graph()
    _merge_into(g, starontology.get_ontology_graph("sqe_owl"))
    return g


def _validate_shapes(tree_graph: Any) -> ValidationReport:
    """Only the ``sqe:`` shapes: the report ``validate_tree`` starts from. ``check_query`` uses it and runs the engine itself."""

    from starlayer.shacl._adapter import (  # lazy: avoids a circular-import deadlock at module load time
        shared_plans,
        validate_bounded,
    )

    from ._memtree import as_engine_graph

    tree_graph, _ = as_engine_graph(tree_graph)
    with shared_plans(_PLANS):
        result = validate_bounded(_entailed_copy(tree_graph), _shapes_graph(), max_validation_depth=100)
    return result


def _text_problems(tree_graph: Any) -> list[tuple[Any, str]]:
    """``(root, message)`` for each query and update in ``tree_graph`` that its own rendered text shows to be wrong: the tree cannot be
    written out, the text is not in the grammar, or it contradicts its ``VERSION``. Nothing is run: a query that calls an extension
    function is fine, and an update could change data."""
    from starlayer.sparql.check import _parse, _version_problem

    from ._memtree import as_engine_graph
    from .to_text import render_sqe_tree
    from .vocab import QUERY, UPDATE_REQUEST

    graph, _ = as_engine_graph(tree_graph)
    found = []
    for cls, name in ((QUERY, "query"), (UPDATE_REQUEST, "update")):
        for root in sorted(set(graph.subjects(RDF_TYPE, cls)), key=str):
            try:
                text = render_sqe_tree(graph, root)
            except (ValueError, FormatError) as error:
                found.append((root, f"The {name} cannot be written out as SPARQL text: {' '.join(str(error).split())}"))
                continue
            except ExecutionError as error:  # nested too deeply, or a node with no text form; any other kind is a real failure
                reraise_unless(error, "limit", "unsupported")
                found.append((root, f"The {name} cannot be written out as SPARQL text: {' '.join(str(error).split())}"))
                continue
            _, _, error = _parse(text, None)
            problem = error or _version_problem(text)
            if problem is not None:
                who = {"syntax": "The rendered text is not SPARQL 1.2", "version": "The rendered text contradicts its VERSION"}
                found.append((root, f"{who.get(problem.kind, f'The rendered {name} is wrong')}: {problem.message}"))
    return found


# The shapes of ``sqe_shapes.ttl`` that state the SRL section 4.2 well-formedness conditions, one per condition. A result of one of
# these is a rule-set problem (the tree decodes and means what it says, but the rule set is not well-formed); a result of any other
# shape means the tree itself is malformed.
_WELL_FORMEDNESS_SHAPES = frozenset(
    SQE[name].value
    for name in (
        "TripleTermSubjectShape",
        "TripleTermPredicateShape",
        "VariableInDataShape",
        "AggregateInExpressionShape",
        "UnboundHeadVariableShape",
        "UnboundFilterVariableShape",
        "UnboundAssignmentExpressionVariableShape",
        "ReusedAssignmentVariableShape",
        "VariableInUseShape",
        "GroupKeyUnboundShape",
        "AggregationVariableInScopeShape",
        "DuplicateAggregationVariableShape",
        "UnboundAggregationArgumentShape",
        "UnsupportedVariableNameShape",
    )
)


def _violated_shapes(report: ValidationReport) -> list[str | None]:
    """The source shape IRI of each ``sh:Violation`` result in ``report``."""
    from starlayer.shacl.engine.terms import SH

    graph = report.report_graph
    out = []
    for result in graph.subjects(SH.resultSeverity, SH.Violation):
        shape = next(iter(graph.objects(result, SH.sourceShape)), None)
        out.append(getattr(shape, "value", None))
    return out


_UNRESOLVED_IMPORTS_SHAPE = SQE["UnresolvedImportsShape"]


def _tolerate_unresolved_imports(report: ValidationReport) -> ValidationReport:
    """``report``, conforming when its only results are the ``sh:Warning`` of ``sqe:UnresolvedImportsShape`` (an ``IMPORTS`` entry that is
    not resolved is advice that does not make a rule set non-conforming). Any other warning, such as one a query shape raises, still
    makes it non-conforming."""
    from starlayer.shacl.engine.terms import SH
    from starlayer.shacl.results import ValidationReport

    if report.conforms:
        return report
    graph = report.report_graph
    results = list(graph.subjects(RDF_TYPE, SH.ValidationResult))
    if not results or any(
        (r, SH.resultSeverity, SH.Warning) not in graph or (r, SH.sourceShape, _UNRESOLVED_IMPORTS_SHAPE) not in graph for r in results
    ):
        return report
    import pyoxigraph as ox

    top = next(iter(graph.subjects(SH.conforms, None)))
    graph.remove((top, SH.conforms, None))
    graph.add((top, SH.conforms, ox.Literal("true", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean"))))
    text = report.report_text.replace("Conforms: False", "Conforms: True", 1)
    return ValidationReport(True, graph, text, diagnostics=report.diagnostics)


def validate_tree(tree_graph: Any) -> ValidationReport:
    """Validate ``tree_graph`` (e.g. from ``sparql_to_tree``, or an LLM- or UI-authored ``sqe:`` graph not yet decoded) against the
    shapes above, and run the checks the shapes cannot state. The graph may hold queries, updates and rule sets.

    Goes through ``starlayer.shacl`` (the native SHACL 1.2 engine): a tree may embed genuine RDF 1.2 content (a triple term).

    **Queries and updates.** Only when the shapes conform, each query root (every ``sqe:Query`` in the graph, which may hold several) and
    update root is rendered with ``render_sqe_tree`` and read back by the library's own parser: the text must be in the grammar and
    agree with its ``VERSION``. Nothing is run (an update could change data, and a query that calls an extension function is fine; the
    engine is asked only by ``check_query``). A structurally broken tree may not render, so it is left to the shapes. A problem is an
    ``sh:ValidationResult`` (severity ``sh:Violation``, focus node the root, readable ``sh:resultMessage``) in the report, which then does
    not conform.

    **Rule sets.** The shapes cover the tree's structure and the spec's section 4.2 well-formedness conditions: a triple term as a
    subject or predicate, a variable in ``DATA``, an aggregate or ``EXISTS`` in an expression, a head, filter or assignment variable
    that is not bound, a ``SET`` or aggregation variable that is already bound or in use, a variable that is in use, a group key or
    aggregation argument that is not bound, a repeated aggregation variable, a variable name above U+FFFF. Each is an ``sh:Violation``
    whose focus node is the offending element (a triple pattern, FILTER, SET, group or aggregation), so an editor can point at it.
    Running a rule set checks the same conditions in Python (``srl_semantic_checks``, a ``FormatError``): a SPARQL constraint per
    element costs too much to run on every ``infer()``, and ``test_srl_wellformedness_agreement.py`` keeps the two the same. Three
    things shapes cannot say are added when the structure is sound (every violation is a well-formedness one): that the tree decodes
    and its text reads back as SRL; that the rules can be ordered (section 4.4, an ``ExecutionError`` of kind ``"rule"`` when running) is an ``sh:Violation`` with the ``sqe:RuleSet`` node
    as its focus node; and an ``IMPORTS`` entry that is not resolved is an ``sh:Warning`` (``sqe:UnresolvedImportsShape``, one result
    per import IRI, focus node the ``sqe:RuleSet``), which does not make the report non-conforming: the ordering check covers only the
    rules in the document, and an imported rule can add a dependency that makes them unorderable.

    Args:
        tree_graph: The ``sqe:`` RDF graph (a ``StarLayerGraph``) to validate.

    Returns:
        The ``ValidationReport`` ``starlayer.shacl.validate()`` gives, with any text or ordering problem added; it is
        not iterable, so read ``conforms``, ``report_text`` and the rest by name.
    """
    from ._memtree import as_engine_graph
    from ..srl import _rule_set_problems

    report = _tolerate_unresolved_imports(_validate_shapes(tree_graph))
    if any(shape not in _WELL_FORMEDNESS_SHAPES for shape in _violated_shapes(report)):
        return report  # the tree itself is malformed: it may not render or decode, so there is nothing to run or to order
    problems = _text_problems(tree_graph) if report.conforms else []
    problems += _rule_set_problems(as_engine_graph(tree_graph)[0])
    if not problems:
        return report
    return _with_violations(report, problems)


def _with_violations(report: ValidationReport, problems: list[tuple[Any, str]], *, severity: str = "Violation") -> ValidationReport:
    """``report`` with one result of ``severity`` (``"Violation"``, or ``"Warning"``) added per ``(focus node, message)`` of
    ``problems``, for a finding a check outside the shapes makes (text that does not read back, an SRL ordering problem). A
    ``Violation`` makes the report non-conforming; a ``Warning`` does not. The report's own results and text are kept."""
    import pyoxigraph as ox

    from starlayer.shacl.engine.terms import SH
    from starlayer.shacl.results import ValidationReport

    graph = report.report_graph
    top = next(iter(graph.subjects(SH.conforms, None)))
    kind = SH.Violation if severity == "Violation" else SH.Warning
    conforms = report.conforms and severity != "Violation"
    if report.conforms != conforms:
        graph.remove((top, SH.conforms, None))
        graph.add((top, SH.conforms, ox.Literal("false", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean"))))
    blocks = []
    for root, message in problems:
        result = ox.BlankNode()
        graph.extend(
            [
                (top, SH.result, result),
                (result, RDF_TYPE, SH.ValidationResult),
                (result, SH.focusNode, root),
                (result, SH.resultSeverity, kind),
                (result, SH.sourceConstraintComponent, SH.SPARQLConstraintComponent),
                (result, SH.resultMessage, ox.Literal(message)),
            ]
        )
        label = "Constraint Violation" if severity == "Violation" else "Validation Result"
        blocks.append(f"{label} in the engine check:\n\tSeverity: sh:{severity}\n\tFocus Node: {root}\n\tMessage: {message}")
    earlier = report.report_text.split("\n")
    kept = earlier[3:] if len(earlier) > 3 and earlier[2].startswith("Results (") else []  # the report's own result blocks
    total = len(list(graph.objects(top, SH.result)))
    text = "\n".join(["Validation Report", f"Conforms: {conforms}", f"Results ({total}):", *kept, *blocks])
    return ValidationReport(conforms, graph, text, diagnostics=report.diagnostics)
