"""The library entry points that run on rdflib code accept an ``StarGraph`` / ``StarDataset`` / bare ``pyoxigraph.Store``.

SHACL (``validate``, ``StarShacl``, ``apply_rules``, ``extract_subgraph``, ``select_widgets``, ``derive_conforms_to``), SQE and
SRL (tree encode / decode, ``StarRules.apply_rules`` / ``query``), ``rdfc10_hash`` and ``isomorphic``. Each takes a snapshot at the
boundary, so the answers must equal the ones for the same data held in a plain rdflib graph.
"""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarDataset, StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.sparql import sparql_to_tree, tree_to_sparql
from tests.support.datasets import dataset_of, name_of

EX = "http://example.org/"
SHAPES = """
@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:NameProp .
ex:NameProp sh:path ex:name ; sh:minCount 1 .
"""
DATA = """
@prefix ex: <http://example.org/> .
ex:alice a ex:Person ; ex:name "Alice" .
ex:bob a ex:Person .
"""
FIXED_DATA = DATA.replace("ex:bob a ex:Person .", 'ex:bob a ex:Person ; ex:name "Bob" .')


def _ox(cls, text):
    g = cls()
    g.parse(data=text, format="turtle")
    return g


def _rdflib(text):
    from starlayer.graph import StarGraph as Graph

    g = Graph()
    g.parse(data=text, format="turtle")
    return g


def _store(text):
    store = ox.Store()
    store.load(text.encode(), format=ox.RdfFormat.TURTLE)
    return store


KINDS = {"StarGraph": lambda t: _ox(StarGraph, t), "StarDataset": lambda t: _ox(StarDataset, t), "Store": _store}


@pytest.fixture(params=sorted(KINDS))
def kind(request):
    return KINDS[request.param]


# ---------------------------------------------------------------------------------------------------------------------
# SHACL


def test_validate_takes_oxigraph_graphs(kind):
    from starlayer.shacl import validate

    bad = validate(data_graph=kind(DATA), shacl_graph=_ox(StarGraph, SHAPES))
    good = validate(data_graph=kind(FIXED_DATA), shacl_graph=_ox(StarGraph, SHAPES))
    assert bad.conforms is False
    assert good.conforms is True
    assert bad.conforms == validate(data_graph=_rdflib(DATA), shacl_graph=_rdflib(SHAPES)).conforms


def test_validate_takes_oxigraph_shapes_and_ontology(kind):
    from starlayer.shacl import validate

    onto = _ox(StarGraph, "@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:Student rdfs:subClassOf ex:Person .")
    data = kind(DATA.replace("ex:bob a ex:Person", "ex:bob a ex:Student"))
    result = validate(data_graph=data, shacl_graph=kind(SHAPES), entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=onto))
    assert result.conforms is False


def test_validate_inplace_writes_back_to_the_oxigraph_graph():
    from starlayer.shacl import validate

    data = _ox(StarGraph, DATA.replace("ex:bob a ex:Person", "ex:bob a ex:Student"))
    onto = _ox(StarGraph, "@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:Student rdfs:subClassOf ex:Person .")
    before = len(data)
    result = validate(data_graph=data, shacl_graph=_ox(StarGraph, SHAPES), entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=onto), inplace=True)
    assert result.data_graph is data
    assert len(data) > before


def test_schema_methods_take_oxigraph_graphs(kind):
    from starlayer.shacl import StarShacl

    schema = StarShacl(source=_ox(StarGraph, SHAPES))
    assert schema.validate(kind(DATA)).conforms is False
    schema.rules = True
    assert schema.validate(kind(DATA)).conforms is False
    assert len(schema.apply_shacl_rules(kind(DATA)).inferred_graph) == 0  # no rules in these shapes
    assert schema.evaluate(kind(DATA)) is not None


def test_schema_bound_oxigraph_graphs():
    from starlayer.shacl import StarShacl

    schema = StarShacl(source=_ox(StarDataset, SHAPES))
    assert schema.validate(_ox(StarDataset, DATA)).conforms is False


def test_apply_rules_takes_oxigraph_graphs(kind):
    from starlayer.shacl import apply_shacl_rules

    rules = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
    @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
    ex:R a sh:NodeShape ; sh:targetClass ex:Person ;
        sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:kind ; sh:object ex:Human ] .
    """
    result = apply_shacl_rules(data_graph=kind(DATA), shacl_graph=_ox(StarGraph, rules))
    assert len(result.inferred_graph) >= 2


def test_validate_each_takes_oxigraph_graphs():
    from starlayer.shacl import validate_each

    results = validate_each(dataset=dataset_of([_ox(StarGraph, DATA), _ox(StarGraph, FIXED_DATA)]), shacl_graph=_ox(StarGraph, SHAPES))
    assert {k: r.conforms for k, r in results.items()} == {name_of(0): False, name_of(1): True}


def test_extract_subgraph_takes_one_graph_and_refuses_a_dataset(kind):
    from starlayer.shacl import extract_subgraph

    want = extract_subgraph(data_graph=_rdflib(FIXED_DATA), shacl_graph=_rdflib(SHAPES))
    if kind is KINDS["StarGraph"]:
        assert len(extract_subgraph(data_graph=kind(FIXED_DATA), shacl_graph=kind(SHAPES))) == len(want) > 0
    else:  # a StarDataset, or a bare pyoxigraph Store (which is read as one): a fragment would not say which graph a triple is from
        with pytest.raises(TypeError, match="not a dataset"):
            extract_subgraph(data_graph=kind(FIXED_DATA), shacl_graph=kind(SHAPES))


def test_extract_subgraph_with_pyoxigraph_shape_and_focus_node():
    from starlayer.shacl import extract_subgraph

    got = extract_subgraph(
        data_graph=_ox(StarGraph, FIXED_DATA),
        shacl_graph=_ox(StarGraph, SHAPES),
        shape=ox.NamedNode(EX + "PersonShape"),
        focus_node=ox.NamedNode(EX + "alice"),
    )
    assert isinstance(got, StarGraph)
    assert (ox.NamedNode(EX + "alice"), ox.NamedNode(EX + "name"), ox.Literal("Alice")) in got


def test_normalize_to_starlayer_graph_keeps_oxigraph_input_and_wraps_a_store(kind):
    from starlayer.shacl.normalization import normalize_to_starlayer_graph

    graph = normalize_to_starlayer_graph(kind(DATA), name="data_graph")
    assert isinstance(graph, (StarGraph, StarDataset))
    assert len(graph) == 3


def test_normalize_to_starlayer_graph_converts_an_old_style_graph_to_an_oxgraph():
    from starlayer.shacl.normalization import normalize_to_starlayer_graph

    graph = normalize_to_starlayer_graph(_rdflib(DATA), name="data_graph")
    assert isinstance(graph, StarGraph)
    assert len(graph) == 3


def test_normalize_keeps_a_named_graph_identifier():
    from starlayer.shacl.normalization import normalize_to_starlayer_graph

    ds = _ox(StarDataset, "")
    named = ds.graph(ox.NamedNode(EX + "g"))
    named.parse(data=DATA, format="turtle")
    graph = normalize_to_starlayer_graph(named, name="data_graph")
    assert graph.identifier == ox.NamedNode(EX + "g")


def test_unsupported_input_still_names_the_argument():
    from starlayer.shacl import validate

    with pytest.raises(TypeError, match="data_graph must be"):
        validate(data_graph=42, shacl_graph=_rdflib(SHAPES))


def test_select_widgets_with_oxigraph_graphs():
    from starlayer.shacl.ui.widget_selection import select_widgets
    from tests.support.terms import NamedNode

    shapes = """
    @prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
    ex:PersonShape a sh:NodeShape ; sh:property ex:NameProp .
    ex:NameProp sh:path ex:name ; shui:editor shui:TextFieldEditor .
    """
    g = _ox(StarGraph, shapes)
    rdflib_style = select_widgets(node_shape=NamedNode(EX + "PersonShape"), shapes_graph=g, role="editor")
    assert list(rdflib_style) == [f"<{EX}name>"]  # keyed by the path text
    ox_style = select_widgets(node_shape=ox.NamedNode(EX + "PersonShape"), shapes_graph=g, role="editor")
    assert list(ox_style) == [f"<{EX}name>"]
    assert str(next(iter(ox_style.values())).default_widget.value).endswith("TextFieldEditor")


def test_derive_conforms_to_takes_oxigraph_reports():
    from starlayer.shacl import validate
    from starlayer.shacl.profiling.profiles import derive_conforms_to

    result = validate(data_graph=_ox(StarGraph, FIXED_DATA), shacl_graph=_ox(StarGraph, SHAPES), data_graph_iri=EX + "data", shapes_graph_iri=EX + "shapes", provenance=True)
    report = _ox(StarGraph, "")
    report.extend(list(result.provenance.graph))
    derived = derive_conforms_to(report, conforms_only=True)
    assert len(derived) == 1


# ---------------------------------------------------------------------------------------------------------------------
# SQE


QUERY = "PREFIX ex: <http://example.org/> SELECT ?s WHERE { ?s ex:p ?o FILTER(?o > 1) }"


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_sqe_round_trip_in_an_oxigraph_graph(cls):
    from starlayer.sparql import sqe

    tree = cls()
    graph, root = sparql_to_tree(QUERY, tree)
    assert graph is tree and len(tree) > 0
    assert isinstance(root, (ox.BlankNode, ox.NamedNode))
    assert tree_to_sparql(tree, root) == tree_to_sparql(*sparql_to_tree(QUERY))


def test_sqe_given_root_and_shared_graph():
    from starlayer.sparql import sqe

    tree = StarGraph()
    r1 = ox.NamedNode(EX + "q1")
    r2 = ox.NamedNode(EX + "q2")
    _, got1 = sparql_to_tree(QUERY, tree, r1)
    _, got2 = sparql_to_tree(QUERY.replace("> 1", "> 2"), tree, r2)
    assert (got1, got2) == (r1, r2)
    assert "> 2" in tree_to_sparql(tree, r2) and "> 1" in tree_to_sparql(tree, r1)


def test_validate_sparql_tree_takes_an_oxigraph_tree():
    from starlayer.sparql import sqe, validate_sparql_tree

    tree, _root = sparql_to_tree(QUERY, StarGraph())
    outcome = validate_sparql_tree(tree)
    conforms = outcome.conforms
    assert conforms is True


def test_sqe_root_may_be_given_as_an_rdflib_term():
    from starlayer.sparql import sqe
    from tests.support.terms import NamedNode

    tree = StarGraph()
    _, root = sparql_to_tree(QUERY, tree, NamedNode(EX + "q"))
    assert root == ox.NamedNode(EX + "q")
    assert "SELECT" in tree_to_sparql(tree, NamedNode(EX + "q"))


# ---------------------------------------------------------------------------------------------------------------------
# SRL

RULES = "PREFIX ex: <http://example.org/>\nRULE { ?x ex:q ?y } WHERE { ?x ex:p ?y }"
BASE = "@prefix ex: <http://example.org/> . ex:a ex:p ex:b . ex:b ex:p ex:c ."


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_srl_infer_and_query_on_oxigraph(cls):
    Variable = ox.Variable
    from starlayer.sparql import srl
    from tests.support.terms import NamedNode

    ruleset = srl.StarRules(RULES)
    inferred = ruleset.apply_srl_rules(_ox(cls, BASE))
    assert isinstance(inferred, StarGraph)
    assert set(inferred) == {
        (ox.NamedNode(EX + "a"), ox.NamedNode(EX + "q"), ox.NamedNode(EX + "b")),
        (ox.NamedNode(EX + "b"), ox.NamedNode(EX + "q"), ox.NamedNode(EX + "c")),
    }
    goal = srl.TriplePattern(subject=Variable("x"), predicate=NamedNode(EX + "q"), object=Variable("y"))
    rows = ruleset.query(goal, _ox(cls, BASE))
    assert len(rows) == 2
    assert all(isinstance(v, ox.NamedNode) for row in rows for v in row)


def test_srl_tree_round_trip_in_an_oxigraph_graph():
    from starlayer.sparql import srl

    ruleset = srl.StarRules(RULES)
    tree, root = srl._ruleset_to_tree(ruleset, StarGraph())
    assert isinstance(tree, StarGraph) and len(tree) > 0
    assert srl.ruleset_to_text(srl._tree_to_ruleset(tree, root)) == srl.ruleset_to_text(ruleset)
    assert tree_to_sparql(tree, root) == tree_to_sparql(*sparql_to_tree(RULES))


def test_srl_infer_with_a_schema_on_oxigraph():
    from starlayer.sparql import srl

    schema = _ox(StarGraph, SHAPES)
    result = srl.StarRules(RULES).apply_srl_rules(_ox(StarGraph, BASE), shapes=schema)
    assert isinstance(result.inferred_graph, StarGraph)
    assert result.validation.conforms is True


# ---------------------------------------------------------------------------------------------------------------------
# RDFC and isomorphism


def test_rdfc10_hash_of_oxigraph_matches_the_old_class(kind):
    from starlayer.graph.rdfc import rdfc10_hash, to_canonical_nquads

    text = '@prefix ex: <http://example.org/> . ex:a ex:p [ ex:q "x" ] . _:z ex:p [ ex:q "y" ] .'
    assert rdfc10_hash(kind(text)) == rdfc10_hash(_rdflib(text))
    assert to_canonical_nquads(kind(text)) == to_canonical_nquads(_rdflib(text))


def test_rdfc10_hash_ignores_blank_node_labels():
    from starlayer.graph.rdfc import rdfc10_hash

    a = _ox(StarGraph, "@prefix ex: <http://example.org/> . _:one ex:p _:two . _:two ex:p 1 .")
    b = _ox(StarGraph, "@prefix ex: <http://example.org/> . _:x ex:p _:y . _:y ex:p 1 .")
    assert rdfc10_hash(a) == rdfc10_hash(b)


def test_rdfc10_hash_of_a_dataset_counts_graph_names():
    from starlayer.graph.rdfc import rdfc10_hash

    a, b = StarDataset(), StarDataset()
    quad_text = "<http://example.org/s> <http://example.org/p> <http://example.org/o> <http://example.org/%s> ."
    a.parse(data=quad_text % "g1", format="nquads")
    b.parse(data=quad_text % "g2", format="nquads")
    assert rdfc10_hash(a) != rdfc10_hash(b)
    assert rdfc10_hash(a) == rdfc10_hash(_ox_nquads(quad_text % "g1"))


def _ox_nquads(text):
    ds = StarDataset()
    ds.parse(data=text, format="nquads")
    return ds


def test_isomorphic_across_graph_classes():
    from starlayer.graph.compare import isomorphic

    a = _ox(StarGraph, "@prefix ex: <http://example.org/> . ex:s ex:p [ ex:q 1 ] .")
    b = _ox(StarGraph, "@prefix ex: <http://example.org/> . ex:s ex:p [ ex:q 1 ] .")
    c = _ox(StarGraph, "@prefix ex: <http://example.org/> . ex:s ex:p [ ex:q 2 ] .")
    assert isomorphic(a, b)
    assert not isomorphic(a, c)
    assert isomorphic(a, _rdflib("@prefix ex: <http://example.org/> . ex:s ex:p [ ex:q 1 ] ."))


def test_isomorphic_with_a_triple_term():
    from starlayer.graph.compare import isomorphic

    text = "@prefix ex: <http://example.org/> . ex:s ex:says <<( ex:a ex:p ex:b )>> ."
    assert isomorphic(_ox(StarGraph, text), _ox(StarGraph, text))
    assert not isomorphic(_ox(StarGraph, text), _ox(StarGraph, text.replace("ex:b", "ex:c")))


def test_ruleset_to_text_takes_prefixes_from_an_oxigraph_graph():
    from starlayer.sparql import srl

    ruleset = srl.StarRules("RULE { ?x <http://example.org/q> ?y } WHERE { ?x <http://example.org/p> ?y }")  # no declarations of its own
    graph = _ox(StarGraph, BASE)
    assert "ex:q" in srl.ruleset_to_text(ruleset, namespace_manager=graph)
    assert "ex:q" in srl.ruleset_to_text(ruleset, namespace_manager={"ex": EX})
    assert "ex:q" not in srl.ruleset_to_text(ruleset)
    assert "ex:q" in srl.ruleset_to_text(srl.StarRules(RULES))  # a rule set's own declarations abbreviate by default
