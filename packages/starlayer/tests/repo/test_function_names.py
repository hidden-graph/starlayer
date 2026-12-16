"""The syntax-tree function names (maintainer decision 2026-11-26).

SPARQL, SPARQL Update and SRL share ``sparql_to_tree`` / ``tree_to_sparql`` / ``validate_sparql_tree`` (``starlayer.sparql``); Manchester has
``manchester_to_tree`` / ``tree_to_manchester`` / ``tree_to_owl`` / ``validate_manchester_tree``. The old per-language names are removed
with no alias, so none may appear in the package, the tests or the tools.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from starlayer.errors import FormatError
from starlayer.graph import StarLayerGraph
from starlayer.sparql import sparql_to_tree, tree_to_sparql, validate_sparql_tree
from starlayer.sparql import srl as srl_module
from starlayer.starontology import manchester
from starlayer.starontology.manchester import (
    manchester_to_tree,
    tree_to_manchester,
    tree_to_owl,
    validate_manchester_tree,
)

ROOT = Path(__file__).resolve().parents[2]  # packages/starlayer
TOOLS = ROOT.parents[1] / "tools"

REMOVED = (
    "sqe_parse_to_tree",
    "sqe_tree_to_text",
    "sqe_validate",
    "srl_parse_to_tree",
    "srl_tree_to_text",
    "srl_validate",
    "manchester_parse_to_tree",
    "manchester_tree_to_text",
    "manchester_tree_to_owl",
    "manchester_validate",
    "sparql_update_to_tree",
    "parse_ruleset",
)
_PATTERN = re.compile(r"\b(" + "|".join(REMOVED) + r")\b")


def _files():
    for base in (ROOT / "starlayer", ROOT / "tests", TOOLS):
        for path in base.rglob("*"):
            if path.suffix in {".py", ".md", ".ttl"} and "__pycache__" not in path.parts and path != Path(__file__).resolve():
                yield path


def test_no_removed_function_name_is_left_in_the_package_the_tests_or_the_tools():
    found = {str(path.relative_to(ROOT.parents[1])): sorted(set(_PATTERN.findall(path.read_text()))) for path in _files()}
    found = {path: names for path, names in found.items() if names}
    assert not found, found


def test_the_removed_names_are_not_attributes_of_the_modules_that_had_them():
    from starlayer.sparql import parse_sparql, sqe

    for module in (sqe, srl_module, manchester, parse_sparql):
        for name in REMOVED:
            assert not hasattr(module, name), (module.__name__, name)


# ---------------------------------------------------------------------------------------------------------------------
# SPARQL, Update and SRL

SELECT = "SELECT ?s WHERE { ?s ?p ?o }"
ASK = "ASK { ?s ?p ?o }"
CONSTRUCT = "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }"
UPDATE = "INSERT DATA { <http://e/a> <http://e/b> <http://e/c> }"
RULES = "PREFIX : <http://e/>\nRULE { ?x :anc ?y } WHERE { ?x :parent ?y }\nRULE { ?x :anc ?z } WHERE { ?x :anc ?y . ?y :parent ?z }"
DATA = "PREFIX : <http://e/>\nDATA { :a :parent :b }"
SQE_TYPE = "https://github.com/hidden-graph/starlayer/ns/sparql/query-edit#"


def _types(graph, root):
    from pyoxigraph import NamedNode

    return {str(o.value) for o in graph.objects(root, NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"))}


@pytest.mark.parametrize(
    ("text", "type_iri"),
    [
        (SELECT, SQE_TYPE + "SelectQuery"),
        (ASK, SQE_TYPE + "AskQuery"),
        (CONSTRUCT, SQE_TYPE + "ConstructQuery"),
        (UPDATE, SQE_TYPE + "UpdateRequest"),
        ("", SQE_TYPE + "UpdateRequest"),
        ("PREFIX : <http://e/>\n# nothing else", SQE_TYPE + "UpdateRequest"),
        (RULES, SQE_TYPE + "RuleSet"),
        (DATA, SQE_TYPE + "RuleSet"),
    ],
)
def test_sparql_to_tree_finds_the_kind_and_the_tree_writes_back_and_validates(text, type_iri):
    graph, root = sparql_to_tree(text)
    assert isinstance(graph, StarLayerGraph)
    assert type_iri in _types(graph, root)
    assert validate_sparql_tree(graph).conforms
    written = tree_to_sparql(graph, root)
    again_graph, again_root = sparql_to_tree(written)
    assert tree_to_sparql(again_graph, again_root) == written
    assert tree_to_sparql(graph) == written  # the one root, left out


def test_text_that_is_neither_is_a_sparql_format_error_with_a_position():
    with pytest.raises(FormatError) as caught:
        sparql_to_tree("hello world")
    assert caught.value.kind == "sparql"
    assert caught.value.line == 1


def test_a_broken_rule_set_reports_the_srl_grammar_and_a_broken_update_the_update_grammar():
    with pytest.raises(FormatError) as rule:
        sparql_to_tree("RULE { ?x <http://e/p> ?y } WHERE { ?x <http://e/q> ?y")
    assert rule.value.kind == "srl"
    with pytest.raises(FormatError) as update:
        sparql_to_tree("INSERT DATA {")
    assert update.value.kind == "sparql"
    assert update.value.col > 1


def test_two_queries_in_one_graph_are_told_apart_by_their_roots():
    from pyoxigraph import NamedNode

    graph = StarLayerGraph()
    first, second = NamedNode("http://e/q1"), NamedNode("http://e/q2")
    sparql_to_tree(SELECT, graph, first)
    sparql_to_tree(ASK, graph, second)
    assert tree_to_sparql(graph, first).startswith("SELECT")
    assert tree_to_sparql(graph, second).startswith("ASK")
    with pytest.raises(ValueError, match="pass root="):
        tree_to_sparql(graph)
    with pytest.raises(FormatError, match="no root") as caught:
        tree_to_sparql(StarLayerGraph())
    assert (caught.value.kind, caught.value.context) == ("sparql", "tree root")


def test_a_rule_set_and_a_query_share_a_graph_and_take_a_root():
    from pyoxigraph import NamedNode

    graph = StarLayerGraph()
    query_root, rules_root = NamedNode("http://e/q"), NamedNode("http://e/r")
    sparql_to_tree(SELECT, graph, query_root)
    sparql_to_tree(RULES, graph, rules_root)
    assert "RULE" in tree_to_sparql(graph, rules_root)
    assert tree_to_sparql(graph, query_root).startswith("SELECT")
    assert validate_sparql_tree(graph).conforms  # a mixed graph is checked as both and gives one report


def test_the_base_resolves_relative_iris_in_every_kind_of_text():
    for text in (SELECT.replace("?p", "<p>"), "INSERT DATA { <a> <b> <c> }", "RULE { ?x <p> ?y } WHERE { ?x <q> ?y }"):
        graph, root = sparql_to_tree(text, base="http://e/")
        assert "http://e/" in tree_to_sparql(graph, root)


def test_an_unbound_projected_variable_is_reported_by_the_sqe_shapes():
    graph, _ = sparql_to_tree("SELECT ?x WHERE { ?s ?p ?o }")
    report = validate_sparql_tree(graph)
    assert not report.conforms
    assert "never bound" in report.report_text


def test_an_unbound_head_variable_is_reported_by_the_srl_shapes():
    graph, _ = sparql_to_tree("RULE { ?x <http://e/p> ?z } WHERE { ?x <http://e/q> ?y }")
    assert not validate_sparql_tree(graph).conforms


def test_a_mixed_graph_with_a_problem_in_each_kind_reports_both_in_one_report():
    graph = StarLayerGraph()
    sparql_to_tree("SELECT ?x WHERE { ?s ?p ?o }", graph)
    sparql_to_tree("RULE { ?x <http://e/p> ?z } WHERE { ?x <http://e/q> ?y }", graph)
    report = validate_sparql_tree(graph)
    assert not report.conforms
    assert "SelectQueryShape" in report.report_text
    assert "UnboundHeadVariableShape" in report.report_text


def test_a_rule_set_that_cannot_be_ordered_is_a_violation():
    graph, _ = sparql_to_tree("RULE { ?x <http://e/p> ?y } WHERE { ?x <http://e/q> ?y NOT { ?x <http://e/p> ?y } }")
    report = validate_sparql_tree(graph)
    assert not report.conforms


def test_the_tree_graph_and_root_keywords_and_the_old_graph_keyword():
    target = StarLayerGraph()
    graph, root = sparql_to_tree(SELECT, tree_graph=target)
    assert graph is target
    assert tree_to_sparql(tree_graph=graph, root=root).startswith("SELECT")
    with pytest.raises(TypeError):
        sparql_to_tree(SELECT, graph=StarLayerGraph())  # pyright: ignore[reportCallIssue]
    with pytest.raises(TypeError):
        sparql_to_tree(SELECT, root="not a node")


# ---------------------------------------------------------------------------------------------------------------------
# Manchester (the example of guide 06.03)

MANCHESTER = """Prefix: : <http://example.org/vehicles#>

Class: Vehicle
Class: Car
    SubClassOf: Vehicle

ObjectProperty: hasWheelCount
"""


def test_manchester_text_to_tree_back_to_text_to_owl_and_validated():
    tree = manchester_to_tree(MANCHESTER, tree_graph=StarLayerGraph())
    assert validate_manchester_tree(tree).conforms
    text = tree_to_manchester(tree)
    assert "SubClassOf: <http://example.org/vehicles#Vehicle>" in text
    again = manchester_to_tree(text)
    assert tree_to_manchester(again) == text
    owl = tree_to_owl(tree)
    assert len(owl) > 0
    assert manchester_to_tree(MANCHESTER, base="http://example.org/") is not tree


def test_a_second_document_in_one_graph_and_a_graph_without_one_are_refused():
    tree = manchester_to_tree(MANCHESTER)
    with pytest.raises(ValueError):
        manchester_to_tree(MANCHESTER, tree_graph=tree)
    with pytest.raises(ValueError):
        tree_to_manchester(StarLayerGraph())


def test_a_manchester_tree_that_breaks_the_shapes_is_reported():
    from pyoxigraph import BlankNode

    tree = manchester_to_tree(MANCHESTER)
    frame = next(tree.subjects(manchester.MANCH.frames, None))
    assert validate_manchester_tree(tree).conforms
    tree.add((frame, manchester.MANCH.frames, BlankNode()))  # a child with no type and no ordinal
    assert not validate_manchester_tree(tree).conforms


# ---------------------------------------------------------------------------------------------------------------------
# The entailment regime option is ``entailment=`` everywhere; ``inference=`` was removed with no alias (maintainer decision 2026-12-15)


def _entailment_taking_callables():
    import starlayer.shacl as shacl
    from starlayer.graph import StarLayerGraph
    from starlayer.sparql import StarQuery, StarRuleSet

    callables = [StarRuleSet, StarRuleSet.infer, StarRuleSet.query, StarRuleSet.materialize, StarQuery, StarLayerGraph.query, StarLayerGraph.infer]
    callables += [shacl.StarShaclProcessor] + [getattr(shacl.StarShaclProcessor, name) for name in dir(shacl.StarShaclProcessor) if not name.startswith("_")]
    callables += [getattr(shacl, name) for name in getattr(shacl, "__all__", ()) if callable(getattr(shacl, name))]
    return [c for c in callables if callable(c)]


def test_no_public_shacl_or_srl_callable_has_a_parameter_called_inference():
    import inspect

    offenders = []
    for func in _entailment_taking_callables():
        try:
            parameters = inspect.signature(func).parameters
        except (TypeError, ValueError):
            continue
        if "inference" in parameters:
            offenders.append(getattr(func, "__qualname__", repr(func)))
    assert not offenders, offenders


def test_the_processor_and_the_rule_set_still_take_entailment():
    import inspect

    from starlayer.shacl import StarShaclProcessor
    from starlayer.sparql import StarRuleSet

    assert "entailment" in inspect.signature(StarShaclProcessor).parameters
    assert "entailment" in inspect.signature(StarRuleSet).parameters


def test_inference_is_a_plain_type_error_on_a_rule_set_and_on_a_processor():
    from starlayer.shacl import StarShaclProcessor
    from starlayer.sparql import StarRuleSet

    with pytest.raises(TypeError, match="inference"):
        StarRuleSet(RULES, inference=None)
    with pytest.raises(TypeError, match="inference"):
        StarShaclProcessor(inference=None)


# ---------------------------------------------------------------------------------------------------------------------
# The option that says when the kept entailed copy is built again is ``cache=`` (values "auto", "no-refresh", "drop"); ``recompute=``
# was removed with no alias (maintainer decision 2026-12-16)


def test_no_public_entailment_applying_callable_has_a_parameter_called_recompute():
    import inspect

    offenders = []
    for func in _entailment_taking_callables():
        try:
            parameters = inspect.signature(func).parameters
        except (TypeError, ValueError):
            continue
        if "recompute" in parameters:
            offenders.append(getattr(func, "__qualname__", repr(func)))
    assert not offenders, offenders


def test_the_cache_option_exists_where_a_kept_copy_is_made():
    import inspect

    import starlayer.shacl as shacl

    # query() and StarQuery keep the cache setting on their StarEntailment (stage 2); SHACL keeps the plain keyword until stage 3
    for func in (shacl.StarShaclProcessor, shacl.StarShaclProcessor.evaluate, shacl.evaluate):
        parameters = inspect.signature(func).parameters
        assert "cache" in parameters, func
        assert "entailment" in parameters, func


# ---------------------------------------------------------------------------------------------------------------------
# Every call that applies an entailment regime takes the same seven options under the same names (2026-12-16, stage 4 of
# docs/working/entailment-and-imports-unification-design-2026-12-16.md); one that cannot use one accepts it and ignores it.

STANDARD_ENTAILMENT_OPTIONS = ("entailment", "ont_graph", "engine", "timeout", "cache", "imports_loader", "ignore_imports")


def _accepted_names(func):
    """The keyword names ``func`` takes: its parameters, and for a ``**kwargs`` that is checked against a closed set (``validate``,
    ``apply_rules``) the names of that set."""
    import inspect

    from starlayer.shacl import _adapter, validator

    parameters = inspect.signature(func).parameters
    names = set(parameters)
    if any(p.kind is p.VAR_KEYWORD for p in parameters.values()):
        rules = getattr(func, "__name__", "") == "apply_rules"
        names |= set(_adapter.RULES_OPTIONS if rules else _adapter.VALIDATE_OPTIONS)
        if not rules:
            names |= set(inspect.signature(validator.validate).parameters)
    return names


def _object_signatures():
    """The callables that take their entailment settings as one ``StarEntailment`` (stage 2 of docs/working/star-entailment-object-design-2026-12-16.md)."""
    from starlayer.graph import StarLayerGraph
    from starlayer.graph.entailment import infer as infer_module
    from starlayer.sparql import StarQuery

    return [StarLayerGraph.query, StarLayerGraph.infer, infer_module.infer, StarQuery]


def _applying_signatures():
    """The callables that still take the seven plain keywords: SHACL and ``StarRuleSet`` until their own stages."""
    import starlayer.shacl as shacl
    from starlayer.sparql import StarRuleSet

    processor = shacl.StarShaclProcessor
    functions = [getattr(shacl, name) for name in ("validate", "validate_each", "apply_rules", "evaluate", "target_nodes", "target_shapes", "extract_subgraph")]
    methods = [getattr(processor, name) for name in ("validate", "validate_each", "apply_rules", "evaluate", "target_nodes", "target_shapes", "extract_subgraph", "select_widgets")]
    rule_set = [StarRuleSet, StarRuleSet.infer, StarRuleSet.query, StarRuleSet.materialize]
    return [processor, *functions, *methods, *rule_set]


@pytest.mark.parametrize("func", _applying_signatures(), ids=lambda f: getattr(f, "__qualname__", repr(f)))
def test_every_entailment_applying_signature_has_the_seven_standard_names(func):
    missing = [name for name in STANDARD_ENTAILMENT_OPTIONS if name not in _accepted_names(func)]
    assert not missing, f"{func.__qualname__} lacks {missing}"


@pytest.mark.parametrize("func", _object_signatures(), ids=lambda f: getattr(f, "__qualname__", repr(f)))
def test_query_infer_and_star_query_take_entailment_and_none_of_the_six_settings(func):
    names = set(_accepted_names(func))
    assert "entailment" in names, func.__qualname__
    present = [n for n in STANDARD_ENTAILMENT_OPTIONS[1:] if n in names]
    assert not present, f"{func.__qualname__} still takes {present}"


def test_each_removed_keyword_is_a_plain_type_error_on_query_infer_and_star_query():
    from starlayer.graph import StarLayerGraph
    from starlayer.sparql import StarQuery

    g = StarLayerGraph()
    values = {"ont_graph": None, "engine": "hermit", "timeout": None, "cache": "auto", "imports_loader": None, "ignore_imports": True}
    for name, value in values.items():
        with pytest.raises(TypeError, match=name):
            g.query("ASK { ?s ?p ?o }", **{name: value})
        with pytest.raises(TypeError, match=name):
            g.infer(**{name: value})
        with pytest.raises(TypeError, match=name):
            StarQuery("ASK { ?s ?p ?o }", **{name: value})
        with pytest.raises(TypeError, match=name):
            StarQuery("ASK { ?s ?p ?o }").run(g, **{name: value})


def test_no_other_public_callable_that_takes_entailment_lacks_the_seven_names():
    """A new callable that takes ``entailment=`` must join ``_applying_signatures`` (or be a callable that only forwards ``**kwargs``)."""
    import inspect

    import starlayer.shacl as shacl

    known = {id(f) for f in _applying_signatures()}
    unlisted = []
    for name in dir(shacl.StarShaclProcessor):
        func = getattr(shacl.StarShaclProcessor, name)
        if name.startswith("_") or not callable(func) or id(func) in known:
            continue
        if "entailment" in inspect.signature(func).parameters:
            unlisted.append(name)
    assert not unlisted, unlisted


def test_infer_and_rule_set_timeout_none_and_no_recompute_or_inference_parameter_anywhere():
    import inspect

    offenders = []
    for func in _applying_signatures():
        names = set(inspect.signature(func).parameters)
        offenders += [f"{func.__qualname__}:{bad}" for bad in ("recompute", "inference") if bad in names]
    assert not offenders, offenders
    from starlayer.sparql import StarRuleSet

    assert inspect.signature(StarRuleSet).parameters["timeout"].default is None
