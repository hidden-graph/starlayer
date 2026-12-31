"""The syntax-tree function names (maintainer decision 2026-11-26).

SPARQL, SPARQL Update and SRL share ``sparql_to_tree`` / ``tree_to_sparql`` / ``validate_sparql_tree`` (``starlayer.sparql``); Manchester has
``manchester_to_tree`` / ``tree_to_manchester`` / ``tree_to_owl`` / ``validate_manchester_tree``. The old per-language names are removed
with no alias, so none may appear in the package, the tests or the tools.
"""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import re
from pathlib import Path

import pyoxigraph as ox
import pytest
from starlayer.errors import FormatError
from starlayer.graph import StarGraph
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
    assert isinstance(graph, StarGraph)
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

    graph = StarGraph()
    first, second = NamedNode("http://e/q1"), NamedNode("http://e/q2")
    sparql_to_tree(SELECT, graph, first)
    sparql_to_tree(ASK, graph, second)
    assert tree_to_sparql(graph, first).startswith("SELECT")
    assert tree_to_sparql(graph, second).startswith("ASK")
    with pytest.raises(ValueError, match="pass root="):
        tree_to_sparql(graph)
    with pytest.raises(FormatError, match="no root") as caught:
        tree_to_sparql(StarGraph())
    assert (caught.value.kind, caught.value.context) == ("sparql", "tree root")


def test_a_rule_set_and_a_query_share_a_graph_and_take_a_root():
    from pyoxigraph import NamedNode

    graph = StarGraph()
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
    graph = StarGraph()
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
    target = StarGraph()
    graph, root = sparql_to_tree(SELECT, tree_graph=target)
    assert graph is target
    assert tree_to_sparql(tree_graph=graph, root=root).startswith("SELECT")
    with pytest.raises(TypeError):
        sparql_to_tree(SELECT, graph=StarGraph())  # pyright: ignore[reportCallIssue]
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
    tree = manchester_to_tree(MANCHESTER, tree_graph=StarGraph())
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
        tree_to_manchester(StarGraph())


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
    from starlayer.graph import StarGraph
    from starlayer.sparql import StarQuery, StarRules

    callables = [StarRules, StarRules.apply_srl_rules, StarRules.query, StarRules.materialize, StarQuery, StarGraph.query, StarGraph.infer]
    callables += [shacl.StarShacl] + [getattr(shacl.StarShacl, name) for name in dir(shacl.StarShacl) if not name.startswith("_")]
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

    from starlayer.shacl import StarShacl
    from starlayer.sparql import StarRules

    assert "entailment" in inspect.signature(StarShacl).parameters
    assert "entailment" in inspect.signature(StarRules).parameters


def test_inference_is_a_plain_type_error_on_a_rule_set_and_on_a_processor():
    from starlayer.shacl import StarShacl
    from starlayer.sparql import StarRules

    with pytest.raises(TypeError, match="inference"):
        StarRules(RULES, inference=None)
    with pytest.raises(TypeError, match="inference"):
        StarShacl(inference=None)


# ---------------------------------------------------------------------------------------------------------------------
# ``recompute=`` was removed with no alias (maintainer decision 2026-12-16), and so was ``cache=`` (2026-12-24): a kept copy is reused while the
# store is unchanged and made again after a write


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


def test_the_cache_option_is_gone_from_the_object_and_from_every_call():
    import inspect

    from starlayer.graph import StarEntailment

    assert "cache" not in inspect.signature(StarEntailment).parameters
    with pytest.raises(TypeError, match="cache"):
        StarEntailment(cache="auto")
    for func in _applying_signatures():
        assert "cache" not in _accepted_names(func), func


# ---------------------------------------------------------------------------------------------------------------------
# Every call that applies an entailment regime takes ``entailment=`` (a ``StarEntailment`` or the shorthand for one) and none of the settings it
# carries (stages 2 and 3 of docs/working/star-entailment-object-design-2026-12-16.md; no aliases). #226 stage 2: the settings are seven
# (``imports_loader`` and ``follow_imports`` govern the ONTOLOGY's imports), and the calls that read a SHAPES graph or a rule set take
# ``imports_loader=`` / ``follow_imports=`` of their own for the imports of that graph or rule set (``SHAPES_IMPORT_CALLS``)), never the entailment's.

STANDARD_ENTAILMENT_OPTIONS = ("entailment", "ont_graph", "engine", "timeout", "imports_loader", "follow_imports")
REMOVED_SETTINGS = STANDARD_ENTAILMENT_OPTIONS[1:]
OBJECT_ONLY_SETTINGS = ("ont_graph", "engine", "timeout")  # no call takes these
IMPORT_KEYWORDS = ("imports_loader", "follow_imports")  # the shapes graph's / the rule set's own, on the calls of SHAPES_IMPORT_CALLS


def _accepted_names(func):
    """The keyword names ``func`` takes: its parameters, and for a ``**kwargs`` that is checked against a closed set (``validate``,
    ``apply_rules``) the names of that set."""
    import inspect

    from starlayer.shacl import _adapter, validator

    parameters = inspect.signature(func).parameters
    names = set(parameters)
    if any(p.kind is p.VAR_KEYWORD for p in parameters.values()):
        rules = getattr(func, "__name__", "") == "apply_shacl_rules"
        names |= set(_adapter.RULES_OPTIONS if rules else _adapter.VALIDATE_OPTIONS)
        if not rules:
            names |= set(inspect.signature(validator.validate).parameters)
    return names


def _applying_signatures():
    """The callables that apply a regime, or read the imports settings the same object carries: ``query()``, ``infer()``, ``StarQuery``, the SHACL
    functions and processor methods, and ``StarRules`` with its methods."""
    import starlayer.shacl as shacl
    from starlayer.graph import StarGraph
    from starlayer.graph.entailment import infer as infer_module
    from starlayer.sparql import StarQuery, StarRules

    graph_side = [infer_module.infer, StarQuery]
    processor = shacl.StarShacl
    names = ("validate", "validate_each", "apply_shacl_rules", "evaluate", "target_nodes", "target_shapes", "extract_subgraph", "select_widgets", "close_shape", "derive_shape", "build_form")
    functions = [getattr(shacl, name) for name in names]
    return [*graph_side, processor, *functions, StarRules]


def _shapes_import_calls():
    """Every call that reads the imports of a shapes graph or a rule set (#226 stage 2): the SHACL functions and processor methods that resolve
    the shapes graph, the processor, the rule set and its methods."""
    import starlayer.shacl as shacl
    from starlayer.sparql import StarRules

    names = ("validate", "validate_each", "apply_shacl_rules", "evaluate", "target_nodes", "target_shapes", "extract_subgraph", "select_widgets", "close_shape", "derive_shape", "build_form")
    return [shacl.StarShacl, *[getattr(shacl, name) for name in names], StarRules]


#: the methods of the objects: the transformation settings are the object's own (2026-12-22), so none takes ``entailment=``, ``imports_loader=`` or ``follow_imports=``
METHODS_WITHOUT_SETTINGS = [
    *[("StarShacl", name) for name in ("validate", "validate_each", "apply_shacl_rules", "evaluate", "target_nodes", "target_shapes", "extract_subgraph", "select_widgets", "close_shape", "build_form", "check")],
    *[("StarRules", name) for name in ("apply_srl_rules", "query", "materialize", "plan", "check")],
    ("StarQuery", "query"),
    ("StarGraph", "query"),
    ("StarDataset", "query"),
]


SHAPES_IMPORT_CALLS = _shapes_import_calls()
#: calls that read a shapes graph but apply no regime: they take the imports keywords and no ``entailment=``
NO_REGIME_CALLS = ("close_shape", "derive_shape")


@pytest.mark.parametrize("func", _applying_signatures(), ids=lambda f: getattr(f, "__qualname__", repr(f)))
def test_every_entailment_applying_signature_takes_entailment_and_none_of_the_object_settings(func):
    names = _accepted_names(func)
    if getattr(func, "__name__", "") not in NO_REGIME_CALLS:
        assert "entailment" in names, func.__qualname__
    else:
        assert "entailment" not in names, func.__qualname__  # no regime applies to a shapes graph read as it is
    forbidden = [n for n in (OBJECT_ONLY_SETTINGS if func in SHAPES_IMPORT_CALLS else REMOVED_SETTINGS) if n in names]
    assert not forbidden, f"{func.__qualname__} still takes {forbidden}"
    assert not {"recompute", "inference"} & names, func.__qualname__


@pytest.mark.parametrize("func", SHAPES_IMPORT_CALLS, ids=lambda f: getattr(f, "__qualname__", repr(f)))
def test_every_call_that_reads_a_shapes_graph_or_a_rule_set_takes_its_own_import_keywords(func):
    names = _accepted_names(func)
    assert set(IMPORT_KEYWORDS) <= names, (func.__qualname__, sorted(set(IMPORT_KEYWORDS) - names))


@pytest.mark.parametrize("owner, name", METHODS_WITHOUT_SETTINGS, ids=lambda v: v)
def test_a_method_of_an_object_takes_none_of_the_transformation_settings(owner, name):
    import inspect

    import starlayer.shacl as shacl
    from starlayer.sparql import StarQuery, StarRules

    from starlayer.graph import StarDataset, StarGraph

    func = getattr({"StarShacl": shacl.StarShacl, "StarRules": StarRules, "StarQuery": StarQuery, "StarGraph": StarGraph, "StarDataset": StarDataset}[owner], name)
    taken = {"entailment", "imports_loader", "follow_imports"} & set(inspect.signature(func).parameters)
    assert not taken, (owner, name, sorted(taken))


def test_the_object_less_calls_have_no_entailment_parameter_and_ignore_imports_is_gone_from_every_signature():
    import inspect

    import starlayer.shacl as shacl

    for name in NO_REGIME_CALLS:
        assert "entailment" not in inspect.signature(getattr(shacl, name)).parameters
    assert "entailment" not in inspect.signature(shacl.StarShacl.close_shape).parameters
    for func in [*_applying_signatures(), *SHAPES_IMPORT_CALLS]:
        assert "ignore_imports" not in _accepted_names(func), func


def test_each_removed_keyword_is_a_plain_type_error_on_query_infer_and_star_query():
    from starlayer.graph import StarGraph
    from starlayer.sparql import StarQuery

    g = StarGraph()
    values = {"ont_graph": None, "engine": "hermit", "timeout": None, "imports_loader": None, "follow_imports": True}
    for name, value in values.items():
        with pytest.raises(TypeError, match=name):
            g.query("ASK { ?s ?p ?o }", **{name: value})
        with pytest.raises(TypeError, match=name):
            g.infer(**{name: value})
        with pytest.raises(TypeError, match=name):
            StarQuery("ASK { ?s ?p ?o }", **{name: value})
        with pytest.raises(TypeError, match=name):
            StarQuery("ASK { ?s ?p ?o }").query(g, **{name: value})


def test_each_removed_keyword_is_a_plain_type_error_on_the_processor_the_functions_and_the_rule_set():
    from starlayer.graph import StarDataset, StarGraph
    from starlayer.shacl import (
        StarShacl,
        apply_shacl_rules,
        evaluate,
        extract_subgraph,
        target_nodes,
        target_shapes,
        validate,
        validate_each,
    )
    from starlayer.sparql import StarRules

    shapes, data = StarGraph(), StarGraph()
    values = {"ont_graph": None, "engine": "hermit", "timeout": None, "cache": "auto", "ignore_imports": True}  # (imports_loader and follow_imports are the shapes graph's and rule set's own, #226)
    processor = StarShacl(shapes)
    rules = StarRules(RULES)
    ds = StarDataset()
    ds.default_graph.add((ox.NamedNode("urn:a"), ox.NamedNode("urn:p"), ox.NamedNode("urn:b")))  # an empty dataset has no graph to hand the keywords to
    for name, value in values.items():
        kw = {name: value}
        with pytest.raises(TypeError, match=name):
            StarShacl(shapes, **kw)
        with pytest.raises(TypeError, match=name):
            validate(data_graph=data, shacl_graph=shapes, **kw)
        with pytest.raises(TypeError, match=name):
            validate_each(dataset=ds, shacl_graph=shapes, **kw)
        with pytest.raises(TypeError, match=name):
            apply_shacl_rules(data_graph=data, shacl_graph=shapes, **kw)
        with pytest.raises(TypeError, match=name):
            evaluate(data_graph=data, shacl_graph=shapes, **kw)
        with pytest.raises(TypeError, match=name):
            extract_subgraph(data_graph=data, shacl_graph=shapes, **kw)
        with pytest.raises(TypeError, match=name):
            target_nodes(data_graph=data, shacl_graph=shapes, shape=None, **kw)
        with pytest.raises(TypeError, match=name):
            target_shapes(data_graph=data, shacl_graph=shapes, node=None, **kw)
        with pytest.raises(TypeError, match=name):
            processor.validate(data, **kw)
        with pytest.raises(TypeError, match=name):
            processor.apply_shacl_rules(data, **kw)
        with pytest.raises(TypeError, match=name):
            processor.evaluate(data, **kw)
        with pytest.raises(TypeError, match=name):
            processor.extract_subgraph(data, **kw)
        with pytest.raises(TypeError, match=name):
            processor.target_nodes(data_graph=data, shape=None, **kw)
        with pytest.raises(TypeError, match=name):
            StarRules(RULES, **kw)
        with pytest.raises(TypeError, match=name):
            rules.apply_srl_rules(data, **kw)
        with pytest.raises(TypeError, match=name):
            rules.query("?s ?p ?o", data, **kw)
        with pytest.raises(TypeError, match=name):
            rules.materialize(data, **kw)
        with pytest.raises(TypeError, match=name):
            rules.plan(**kw)


def test_the_settings_of_an_object_are_refused_per_call_with_a_type_error():
    from starlayer.graph import StarDataset, StarGraph
    from starlayer.shacl import StarShacl
    from starlayer.sparql import StarQuery, StarRules

    data = StarGraph()
    processor, rules, query = StarShacl(StarGraph()), StarRules(RULES), StarQuery("ASK { ?s ?p ?o }")
    for name, value in (("entailment", None), ("imports_loader", None), ("follow_imports", True), ("prefixes", None), ("base", None), ("custom_functions", {}), ("custom_aggregate_functions", {})):
        kw = {name: value}
        for call in (
            *([] if name in ("prefixes", "base", "custom_functions", "custom_aggregate_functions") else [
            lambda: processor.validate(data, **kw),
            lambda: processor.validate_each(StarDataset(), **kw),
            lambda: processor.apply_shacl_rules(data, **kw),
            lambda: processor.evaluate(data, **kw),
            lambda: processor.target_nodes(data_graph=data, shape=None, **kw),
            lambda: processor.target_shapes(node=None, data_graph=data, **kw),
            lambda: processor.extract_subgraph(data, **kw),
            lambda: processor.close_shape(None, **kw),
            lambda: processor.check(**kw)]),
            lambda: rules.apply_srl_rules(data, **kw),
            lambda: rules.query("?s ?p ?o", data, **kw),
            lambda: rules.materialize(data, **kw),
            lambda: rules.plan(**kw),
            lambda: rules.check(**kw),
            lambda: query.query(data, **kw),
        ):
            with pytest.raises(TypeError, match=name):
                call()


def test_no_other_public_callable_that_takes_entailment_lacks_the_listed_names():
    """A new callable that takes ``entailment=`` must join ``_applying_signatures`` (or be a callable that only forwards ``**kwargs``)."""
    import inspect

    import starlayer.shacl as shacl

    known = {id(f) for f in _applying_signatures()}
    unlisted = []
    for name in dir(shacl.StarShacl):
        func = getattr(shacl.StarShacl, name)
        if name.startswith("_") or not callable(func) or id(func) in known:
            continue
        if "entailment" in inspect.signature(func).parameters:
            unlisted.append(name)
    assert not unlisted, unlisted


def test_a_rule_set_timeout_default_lives_on_the_object():
    import inspect

    from starlayer.graph import StarEntailment

    assert inspect.signature(StarEntailment).parameters["timeout"].default is None


def test_no_star_object_binds_or_takes_its_data_graph_as_graph():
    """The data graph is ``data_graph`` on every Star* object (decided 2026-12-17): no public method of one has a parameter called
    ``graph``, and a query or rule set built with ``data_graph=`` has no ``graph`` attribute. ``StarGraph`` and ``StarDataset`` are
    the graphs themselves, not objects that bind one."""
    import inspect

    import starlayer.graph as graph_package
    import starlayer.shacl as shacl_package
    import starlayer.sparql as sparql_package
    from starlayer.sparql import StarQuery, StarRules, srl

    objects = {}
    for module in (graph_package, shacl_package, sparql_package, srl):
        for name in dir(module):
            member = getattr(module, name)
            if inspect.isclass(member) and (name.startswith("Star") or name == "Materialization") and name not in ("StarGraph", "StarDataset"):
                objects[name] = member
    from starlayer.sparql.srl_eval import Materialization

    objects["Materialization"] = Materialization
    assert {"StarQuery", "StarRules", "StarShacl", "StarEntailment"} <= set(objects)
    offenders = []
    for name, cls in objects.items():
        for member_name, member in inspect.getmembers(cls):
            if (member_name.startswith("_") and member_name != "__init__") or not callable(member):
                continue
            try:
                parameters = inspect.signature(member).parameters
            except (TypeError, ValueError):
                continue
            if "graph" in parameters:
                offenders.append(f"{name}.{member_name}")
    assert not offenders, offenders
    from starlayer.shacl import StarShacl

    rules_text = "RULE { ?x <urn:p> ?y } WHERE { ?x <urn:q> ?y }"
    for bound in (StarQuery("ASK { ?s ?p ?o }"), StarRules(rules_text)):
        assert not hasattr(bound, "graph") and not hasattr(bound, "data_graph")  # no star object binds a graph (2026-12-24)
        assert "graph" not in bound.to_dict() and "data_graph" not in bound.to_dict()
    for call in (lambda: StarQuery("ASK { ?s ?p ?o }", data_graph=StarGraph()), lambda: StarRules(rules_text, data_graph=StarGraph()), lambda: StarShacl(data_graph=StarGraph())):
        with pytest.raises(TypeError, match="data_graph"):
            call()
    for call in (lambda: StarQuery("ASK { ?s ?p ?o }", graph=StarGraph()), lambda: StarRules(rules_text, graph=StarGraph())):
        with pytest.raises(TypeError, match="graph"):
            call()


def test_star_query_runs_a_query_with_query_and_an_update_with_update_and_has_no_run():
    """``StarQuery.run()`` was renamed ``StarQuery.query()`` (2026-12-17, no alias): the verb matches ``StarGraph.query()``."""
    from starlayer.sparql import StarQuery

    assert not hasattr(StarQuery, "run")
    assert callable(StarQuery.query) and callable(StarQuery.update)


def test_apply_rules_is_gone_under_the_old_name_everywhere():
    import starlayer.shacl as shacl
    from starlayer.graph import StarDataset, StarGraph
    from starlayer.sparql import StarRules

    for owner in (StarRules, shacl.StarShacl, shacl):
        assert not hasattr(owner, "apply_rules"), owner
    assert hasattr(StarRules, "apply_srl_rules") and hasattr(shacl.StarShacl, "apply_shacl_rules") and hasattr(shacl, "apply_shacl_rules")
    for graph in (StarGraph, StarDataset):
        assert not hasattr(graph, "apply_rules") and not hasattr(graph, "evaluate")  # evaluate is not a basic method
    with pytest.raises(ImportError):
        from starlayer.shacl import apply_rules  # noqa: F401


def test_a_graph_has_the_four_new_graph_first_methods_and_the_old_graph_apply_rules_is_still_gone():
    from starlayer.graph import StarDataset, StarGraph

    for graph in (StarGraph, StarDataset):
        for name in ("query", "update", "apply_srl_rules", "apply_shacl_rules", "validate"):
            assert graph.__dict__.get(name) is not None or hasattr(graph, name), (graph, name)
            assert getattr(graph, name).help().group == "Run a configuration", (graph, name)
        assert not hasattr(graph, "apply_rules")


def test_the_old_class_name_star_shacl_processor_is_gone():
    import starlayer
    import starlayer.shacl as shacl

    assert shacl.StarShacl is starlayer.StarShacl
    for owner in (starlayer, shacl):
        assert not hasattr(owner, "StarShaclProcessor")
    with pytest.raises(ImportError):
        from starlayer.shacl import StarShaclProcessor  # noqa: F401


def test_the_configuration_objects_read_what_they_write_and_graphs_do_not():
    """``from_dict`` / ``from_json`` (maintainer decision 2026-12-26): on the six objects whose settings can be written, not on a graph or a dataset."""
    from starlayer.graph import StarDataset, StarEntailment, StarLoader, StarPrefixSet
    from starlayer.shacl import StarShacl
    from starlayer.sparql import StarQuery, StarRules

    for cls in (StarEntailment, StarPrefixSet, StarLoader, StarQuery, StarRules, StarShacl):
        assert callable(cls.from_dict) and callable(cls.from_json), cls
    for cls in (StarGraph, StarDataset):
        assert not hasattr(cls, "from_dict") and not hasattr(cls, "from_json"), cls


def test_clear_cache_is_the_one_name_for_dropping_what_an_object_kept():
    """Maintainer decision 2026-12-26: ``clear_cache()`` on the objects that keep something; the old names are gone with no alias."""
    from starlayer.graph import StarDataset, StarEntailment, StarLoader, StarPrefixSet
    from starlayer.shacl import StarShacl
    from starlayer.sparql import StarQuery, StarRules

    for cls in (StarGraph, StarDataset, StarEntailment, StarShacl, StarRules, StarLoader):
        assert callable(cls.clear_cache), cls
    for cls in (StarQuery, StarPrefixSet):
        assert not hasattr(cls, "clear_cache"), cls
    for cls in (StarGraph, StarDataset):
        assert not hasattr(cls, "clear_entailment_cache") and not hasattr(cls, "clear_imports_cache"), cls
    assert not hasattr(StarEntailment, "clear")


def test_validation_results_write_themselves_and_the_report_does_not():
    """Maintainer decision 2026-12-30: ``to_table`` / ``to_csv`` are on ``ValidationResults``, not on ``ValidationReport`` or ``ValueValidation``."""
    from starlayer.shacl import ValidationReport, ValidationResults
    from starlayer.shacl.value_validation import ValueValidation

    for name in ("to_table", "to_csv", "to_dict", "to_json"):
        assert callable(getattr(ValidationResults, name))
    for cls in (ValidationReport, ValueValidation):
        assert not hasattr(cls, "to_table") and not hasattr(cls, "to_csv"), cls
    assert callable(ValidationReport.to_dict) and callable(ValidationReport.to_json)


def test_the_provenance_record_is_a_setting_and_a_class_and_include_used_configuration_is_gone():
    """Maintainer decision 2026-12-30: provenance is a separate optional ``ProvenanceReport``; ``report_graph`` is the Core report only."""
    import starlayer.shacl as sh
    from starlayer.shacl import ProvenanceReport, StarShacl, ValidationReport

    assert "provenance" in StarShacl.SETTINGS and "include_used_configuration" not in StarShacl.SETTINGS
    for name in ("report", "data_graph_iri", "shapes_graph_iri", "agent", "started", "ended", "options", "graph", "to_dict", "to_json", "serialize"):
        assert hasattr(ProvenanceReport, name) or name in ProvenanceReport.__dataclass_fields__, name
    assert "provenance" in ValidationReport.__dataclass_fields__ and "data_graph_iri" in ValidationReport.__dataclass_fields__
    assert "ProvenanceReport" in sh.__all__
