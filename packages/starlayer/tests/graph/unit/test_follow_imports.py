"""``follow_imports`` on ``StarGraph`` and ``StarDataset`` (#226, stage 1): the data graph owns its imports. With ``follow_imports=True`` it keeps a
cached, imports-resolved copy of itself that every action reads; with ``False`` (the default) none of its imports is read for any action and no
loader is needed. The copy is built lazily, merged again after a write without calling the loader, and each imported document gets its own blank
nodes. The entailment's part (``StarEntailment.follow_imports``, the ontology) is tested in ``test_entailment_ont_graph.py`` and
``test_star_entailment.py``."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pickle

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarDataset, StarEntailment, StarGraph
from starlayer.shacl import (
    StarShacl,
    build_form,
    evaluate,
    extract_subgraph,
    select_widgets,
    target_nodes,
    target_shapes,
    validate,
)
from starlayer.sparql import StarRules
from tests.support.entailment import entail

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")
PFX = (f"@prefix ex: <{EX}> . @prefix owl: <{OWL}> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
       "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . ")


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def turtle(text: str, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.parse(data=PFX + text, format="turtle")
    return g


def doc(iri: str, text: str = "") -> StarGraph:
    return turtle(f"<{EX}{iri}> a owl:Ontology . " + text)


class Loader:
    def __init__(self, graphs: dict | None = None) -> None:
        self.graphs = graphs or {}
        self.calls: list = []

    def __call__(self, iri):
        self.calls.append(iri.value.removeprefix(EX))
        return self.graphs.get(iri.value.removeprefix(EX))


LIB_TEXT = "ex:ghost a ex:Marker . ex:Mammal ex:hasFeature ex:Hair . ex:myCat a ex:Other ."


def lib_loader() -> Loader:
    return Loader({"lib": doc("lib", LIB_TEXT)})


def following(text: str = "ex:myCat a ex:Mammal .", via: Loader | None = None, imports: str = "lib", **kw) -> StarGraph:
    g = turtle(f"<{EX}data> owl:imports <{EX}{imports}> . " + text, follow_imports=True, **kw)
    g.imports_loader = as_test_loader(via if via is not None else lib_loader())
    return g


ASK_GHOST = f"ASK {{ <{EX}ghost> a <{EX}Marker> }}"
ASK_FEATURE = f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Hair> }}"


# ---- laziness and the default ---------------------------------------------------------------------------------------------

def test_defaults_and_validation_of_the_setting():
    assert StarGraph().follow_imports is False and StarDataset().follow_imports is False
    assert StarGraph(follow_imports=True).follow_imports is True
    with pytest.raises(TypeError):
        StarGraph(follow_imports=None)
    with pytest.raises(TypeError):
        StarDataset(follow_imports="yes")


def test_nothing_is_loaded_until_the_first_use_and_then_once():
    loader = lib_loader()
    g = following(via=loader)
    len(g), list(g.triples()), g.serialize(format="turtle"), g.copy(), g.empty_like()
    assert loader.calls == []
    assert g.query(ASK_GHOST).askAnswer
    assert loader.calls == ["lib"]
    g.query(ASK_FEATURE)
    validate(data_graph=g, shacl_graph=turtle("ex:S a sh:NodeShape ; sh:targetClass ex:Marker ."))
    assert loader.calls == ["lib"]


@pytest.mark.parametrize("regime", [None, ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]])
@pytest.mark.parametrize("loader", ["none", "raises"])
def test_with_follow_imports_false_no_import_is_loaded_even_with_a_regime(regime, loader):
    pytest.importorskip("owlrl")
    calls = []

    def boom(iri):
        calls.append(iri)
        raise OSError("down")

    g = turtle(f"<{EX}data> owl:imports <{EX}lib> . ex:myCat a ex:Mammal .", imports_loader=as_test_loader(boom if loader == "raises" else None))
    assert not entail(g, regime).query(ASK_GHOST).askAnswer
    shapes = turtle("ex:S a sh:NodeShape ; sh:targetClass ex:Mammal .")
    assert validate(data_graph=g, shacl_graph=shapes, entailment=regime).conforms
    assert len(entail(g, regime or ENTAILMENT.RDFS).infer(mode="delta")) >= 0
    assert StarRules("RULE { ?x a <http://example.org/Seen> } WHERE { ?x a <http://example.org/Mammal> }", entailment=regime).apply_srl_rules(data_graph=g) is not None
    assert calls == []


# ---- what reads the resolved copy -----------------------------------------------------------------------------------------

def test_a_plain_query_reads_the_imports_with_no_regime():
    g = following()
    assert g.query(ASK_GHOST).askAnswer and g.query(ASK_FEATURE).askAnswer
    rows = list(g.query("SELECT ?s WHERE { ?s a <http://example.org/Marker> }"))
    assert [r["s"] for r in rows] == [n("ghost")]
    assert not turtle("ex:myCat a ex:Mammal .").query(ASK_GHOST).askAnswer


SHAPES = (
    "ex:S a sh:NodeShape ; sh:targetClass ex:Marker ; sh:property [ sh:path ex:name ; sh:minCount 1 ] . "
    "ex:V a sh:NodeShape ; sh:targetClass ex:Mammal ; sh:property [ sh:path ex:feature ; sh:values [ shnex:pathValues ( rdf:type ex:hasFeature ) ] ] . "
    "ex:R a sh:NodeShape ; sh:targetClass ex:Marker ; sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:seen ; sh:object true ] ."
)


def test_validate_reads_the_imports():
    shapes = turtle(SHAPES)
    assert not validate(data_graph=following(), shacl_graph=shapes).conforms  # ghost, imported, has no ex:name
    assert validate(data_graph=turtle("ex:myCat a ex:Mammal ."), shacl_graph=shapes).conforms


def test_validate_each_reads_the_imports():
    from starlayer.shacl import validate_each

    shapes = turtle(SHAPES)
    ds = StarDataset(follow_imports=True, imports_loader=as_test_loader(lib_loader()))
    ds.graph(n("g1")).parse(data=PFX + f"<{EX}data> owl:imports <{EX}lib> . ex:myCat a ex:Mammal .", format="turtle")
    ds.graph(n("g2")).parse(data=PFX + "ex:myDog a ex:Mammal .", format="turtle")
    reports = validate_each(dataset=ds, shacl_graph=shapes)
    assert not reports[n("g1")].conforms and reports[n("g2")].conforms  # the import declared in g1 is read for g1 only


def test_target_nodes_and_target_shapes_read_the_imports():
    shapes = turtle(SHAPES)
    assert target_nodes(data_graph=following(), shacl_graph=shapes, shape=n("S")) == (n("ghost"),)
    assert target_nodes(data_graph=turtle("ex:myCat a ex:Mammal ."), shacl_graph=shapes, shape=n("S")) == ()
    assert n("S") in target_shapes(data_graph=following(), shacl_graph=shapes, node=n("ghost"))


def test_evaluate_reads_the_imports():
    shapes = turtle(SHAPES)
    feature = (n("myCat"), n("feature"), n("Hair"))
    assert feature in set(evaluate(data_graph=following(), shacl_graph=shapes).triples((None, None, None)))
    assert feature not in set(evaluate(data_graph=turtle("ex:myCat a ex:Mammal ."), shacl_graph=shapes).triples((None, None, None)))


def test_extract_subgraph_reads_the_imports_but_returns_only_the_graphs_own_triples():
    shapes = turtle("ex:E a sh:NodeShape ; sh:targetClass ex:Other ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    named = (n("myCat"), n("name"), ox.Literal("c"))
    text = "ex:myCat a ex:Mammal ; ex:name 'c' ."
    found = set(extract_subgraph(data_graph=following(text), shacl_graph=shapes).triples((None, None, None)))
    assert named in found and (n("myCat"), RDF_TYPE, n("Other")) not in found  # the imported type made myCat a target; it is not part of the answer
    assert named not in set(extract_subgraph(data_graph=turtle(text), shacl_graph=shapes).triples((None, None, None)))


def test_build_form_reads_the_imports():
    shapes = turtle("ex:F a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:feature ; sh:values [ shnex:pathValues ( rdf:type ex:hasFeature ) ] .")

    def values(data):
        form = build_form(node_shape=n("F"), shapes_graph=shapes, data_graph=data)
        form.load_data(n("myCat"))
        return [v.term for v in form.data.field(n("feature")).values]

    assert values(following()) == [n("Hair")]
    assert values(turtle("ex:myCat a ex:Mammal .")) == []


def test_select_widgets_reads_the_imports_and_a_missing_loader_is_the_import_error():
    shapes = turtle("ex:F a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:feature .")
    plain = turtle(f"<{EX}data> owl:imports <{EX}lib> . ex:myCat a ex:Mammal .")
    select_widgets(node_shape=n("F"), focus_node=n("myCat"), data_graph=plain, shapes_graph=shapes, role="editor")
    with pytest.raises(ExecutionError) as caught:
        select_widgets(node_shape=n("F"), focus_node=n("myCat"), data_graph=turtle(f"<{EX}data> owl:imports <{EX}lib> . ex:myCat a ex:Mammal .", follow_imports=True), shapes_graph=shapes, role="editor")
    assert caught.value.kind == "import"


def test_sparql_rules_and_shacl_rules_read_the_imports():
    rule = "RULE { ?x <http://example.org/seen> true } WHERE { ?x a <http://example.org/Marker> }"
    for entailment in (None, ENTAILMENT.RDFS):
        out = StarRules(rule, entailment=entailment).apply_srl_rules(data_graph=following())
        assert (n("ghost"), n("seen"), ox.Literal("true", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean"))) in set(out.triples((None, None, None)))
        assert not set(StarRules(rule, entailment=entailment).apply_srl_rules(data_graph=turtle("ex:myCat a ex:Mammal .")).triples((None, None, None)))
    inferred = StarShacl(source=turtle(SHAPES)).apply_shacl_rules(data_graph=following()).inferred_graph
    assert n("ghost") in {t[0] for t in inferred.triples((None, None, None))}


def test_infer_and_apply_rules_read_the_copy_but_never_return_imported_triples():
    g = following("ex:myCat a ex:Cat .", via=Loader({"lib": doc("lib", "ex:Cat rdfs:subClassOf ex:Mammal . ex:ghost a ex:Marker .")}))
    closed = entail(g, ENTAILMENT.RDFS).infer()
    triples = set(closed.triples((None, None, None)))
    assert (n("myCat"), RDF_TYPE, n("Mammal")) in triples  # entailed from the imported subclass axiom
    assert (n("ghost"), RDF_TYPE, n("Marker")) not in triples and (n("Cat"), ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf"), n("Mammal")) not in triples
    delta = set(entail(g, ENTAILMENT.RDFS).infer(mode="delta").triples((None, None, None)))
    assert (n("ghost"), RDF_TYPE, n("Marker")) not in delta
    rules = StarRules("RULE { ?x <http://example.org/seen> ?x } WHERE { ?x a <http://example.org/Marker> }")
    out = set((g + rules.apply_srl_rules(data_graph=g)).triples((None, None, None)))
    assert (n("ghost"), n("seen"), n("ghost")) in out and (n("ghost"), RDF_TYPE, n("Marker")) not in out


def test_len_iteration_and_serialize_show_only_the_graphs_own_triples():
    g = following()
    g.query(ASK_GHOST)
    assert len(g) == 2 and n("ghost") not in {t[0] for t in g.triples()}
    assert "ghost" not in g.serialize(format="turtle")
    assert len(g.copy()) == 2 and g.copy().follow_imports is True


# ---- refresh --------------------------------------------------------------------------------------------------------------

def test_a_write_makes_the_copy_stale_and_merges_again_without_calling_the_loader():
    loader = lib_loader()
    g = following(via=loader)
    assert not g.query(f"ASK {{ <{EX}late> a <{EX}Marker> }}").askAnswer
    g.add((n("late"), RDF_TYPE, n("Marker")))
    assert g.query(f"ASK {{ <{EX}late> a <{EX}Marker> }}").askAnswer and g.query(ASK_GHOST).askAnswer
    g.remove((n("late"), RDF_TYPE, n("Marker")))
    assert not g.query(f"ASK {{ <{EX}late> a <{EX}Marker> }}").askAnswer
    assert loader.calls == ["lib"]


def test_a_changed_set_of_imported_iris_fetches_only_the_new_one():
    loader = Loader({"lib": doc("lib", LIB_TEXT), "more": doc("more", "ex:extra a ex:Marker .")})
    g = following(via=loader)
    g.query(ASK_GHOST)
    g.add((n("data"), IMPORTS, n("more")))
    assert g.query(f"ASK {{ <{EX}extra> a <{EX}Marker> }}").askAnswer and g.query(ASK_GHOST).askAnswer
    assert loader.calls == ["lib", "more"]
    g.remove((n("data"), IMPORTS, n("more")))
    assert not g.query(f"ASK {{ <{EX}extra> a <{EX}Marker> }}").askAnswer
    assert loader.calls == ["lib", "more"]


def test_refresh_imports_drops_the_documents_and_the_copy():
    loader = lib_loader()
    g = following(via=loader)
    g.query(ASK_GHOST)
    loader.graphs["lib"] = doc("lib", "ex:other a ex:Marker .")
    g.query(ASK_GHOST)
    assert loader.calls == ["lib"]  # the kept document is used
    assert g.refresh_imports() is g
    assert g.query(f"ASK {{ <{EX}other> a <{EX}Marker> }}").askAnswer and not g.query(ASK_GHOST).askAnswer
    assert loader.calls == ["lib", "lib"]


def test_a_failure_is_not_kept_and_the_next_use_asks_again():
    loader = Loader()
    g = following(via=loader)
    for _ in range(2):
        with pytest.raises(ExecutionError):
            g.query(ASK_GHOST)
    loader.graphs["lib"] = doc("lib", LIB_TEXT)
    assert g.query(ASK_GHOST).askAnswer
    assert loader.calls == ["lib", "lib", "lib"]


# ---- the closure ----------------------------------------------------------------------------------------------------------

def test_unresolved_imports_raise_the_import_error_listing_every_iri():
    g = turtle(f"<{EX}data> owl:imports <{EX}a>, <{EX}b>, <{EX}lib> .", follow_imports=True, imports_loader=as_test_loader(lib_loader()))
    with pytest.raises(ExecutionError) as caught:
        g.query(ASK_GHOST)
    assert caught.value.kind == "import" and caught.value.unresolved == (n("a"), n("b"))
    no_loader = turtle(f"<{EX}data> owl:imports <{EX}a> .", follow_imports=True)
    with pytest.raises(ExecutionError) as caught:
        no_loader.query(ASK_GHOST)
    assert caught.value.kind == "import" and caught.value.unresolved == (n("a"),)


def test_a_loader_that_raises_is_wrapped():
    def boom(iri):
        raise OSError("down")

    g = turtle(f"<{EX}data> owl:imports <{EX}a> .", follow_imports=True, imports_loader=as_test_loader(boom))
    with pytest.raises(ExecutionError) as caught:
        g.query(ASK_GHOST)
    assert caught.value.kind == "import" and isinstance(caught.value.__cause__, OSError)


def test_follow_imports_false_on_the_graph_skips_them():
    g = following(via=Loader())
    g.follow_imports = False
    assert not g.query(ASK_GHOST).askAnswer  # nothing loaded, nothing checked, nothing raised
    g.follow_imports = True
    with pytest.raises(ExecutionError):
        g.query(ASK_GHOST)


def test_the_closure_is_transitive_fetches_a_document_once_and_ends_cycles():
    a, b = "a-ont", "b-ont"
    loader = Loader({a: doc(a, f"<{EX}{a}> owl:imports <{EX}{b}> . ex:fromA a ex:Marker ."), b: doc(b, f"<{EX}{b}> owl:imports <{EX}{a}>, <{EX}{b}> . ex:fromB a ex:Marker .")})
    g = following(via=loader, imports=a)
    assert g.query(f"ASK {{ <{EX}fromB> a <{EX}Marker> }}").askAnswer and g.query(f"ASK {{ <{EX}fromA> a <{EX}Marker> }}").askAnswer
    assert sorted(loader.calls) == [a, b]


def test_built_in_ontologies_need_no_loader():
    calls = []
    g = turtle("<http://example.org/data> owl:imports <http://www.w3.org/ns/shacl#> . ex:x a ex:Y .", follow_imports=True, imports_loader=as_test_loader(lambda iri: calls.append(iri)))
    assert g.query(f"ASK {{ <{EX}x> a <{EX}Y> }}").askAnswer and calls == []
    assert turtle("<http://example.org/data> owl:imports <http://www.w3.org/ns/shacl#> .", follow_imports=True).query("ASK { ?s ?p ?o }").askAnswer


def test_blank_nodes_of_each_imported_document_are_standardized_apart():
    def document(iri):
        d = StarGraph()
        d.add((ox.NamedNode(EX + iri), RDF_TYPE, ONTOLOGY))
        d.add((ox.BlankNode("b0"), n("p"), n("o")))  # the same fixed label in every document, and in the data
        return d

    def build():
        g = StarGraph(follow_imports=True, imports_loader=as_test_loader(Loader({"lib1": document("lib1"), "lib2": document("lib2")})))
        g.add((n("data"), IMPORTS, n("lib1")))
        g.add((n("data"), IMPORTS, n("lib2")))
        g.add((ox.BlankNode("b0"), n("p"), n("o")))
        return g

    count = "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s <http://example.org/p> <http://example.org/o> }"
    g = build()
    assert next(iter(g.query(count)))["n"].value == "3"  # the data's, lib1's and lib2's: no two share a node
    # a loader that hands back the same graph object when it is asked again (after a refresh) gives the same labels, not new ones
    again = build()
    labels = lambda graph: {t[0].value for t in graph.query("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }").graph.triples((None, None, None)) if isinstance(t[0], ox.BlankNode)}  # noqa: E731
    assert labels(g) == labels(again) and len(labels(g)) == 3


def test_one_graph_object_returned_for_two_iris_does_not_join_their_blank_nodes():
    shared = StarGraph()
    shared.add((ox.NamedNode(EX + "lib1"), RDF_TYPE, ONTOLOGY))
    shared.add((ox.BlankNode("b0"), n("p"), n("o")))
    shared.add((n("lib1"), IMPORTS, n("lib2")))  # lib2 is declared by the first document and answered with the same object
    shared.add((ox.NamedNode(EX + "lib2"), n("alias"), n("lib1")))  # ... which has lib2 as a subject, so it is satisfied once; the label must still be renamed
    g = StarGraph(follow_imports=True, imports_loader=as_test_loader(Loader({"lib1": shared, "lib2": shared})))
    g.add((n("data"), IMPORTS, n("lib1")))
    g.add((ox.BlankNode("b0"), n("p"), n("o")))
    count = "SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { ?s <http://example.org/p> <http://example.org/o> }"
    assert next(iter(g.query(count)))["n"].value == "2"  # the data's blank node and the document's, which is not the data's


# ---- datasets -------------------------------------------------------------------------------------------------------------

def dataset(default_union: bool = True, via: Loader | None = None, **kw) -> StarDataset:
    ds = StarDataset(default_union=default_union, follow_imports=True, imports_loader=as_test_loader(via or lib_loader()), **kw)
    ds.graph(n("g1")).parse(data=PFX + f"<{EX}d1> owl:imports <{EX}lib> . ex:one a ex:Thing .", format="turtle")
    ds.graph(n("g2")).parse(data=PFX + "ex:two a ex:Thing .", format="turtle")
    ds.default_graph.parse(data=PFX + "ex:zero a ex:Thing .", format="turtle")
    return ds


def test_a_dataset_query_reads_the_union_plus_the_imports():
    ds = dataset()
    assert ds.query(ASK_GHOST).askAnswer
    assert {r["s"] for r in ds.query("SELECT ?s WHERE { ?s a <http://example.org/Thing> }")} == {n("zero"), n("one"), n("two")}
    assert len(ds) == len(dataset())  # the dataset's own quads are unchanged


def test_a_dataset_with_default_union_false_reads_its_default_graph_and_the_imports_declared_there():
    loader = lib_loader()
    ds = dataset(default_union=False, via=loader)
    assert not ds.query(ASK_GHOST).askAnswer  # the import is declared in a named graph, which the default graph does not read
    ds.default_graph.add((n("data"), IMPORTS, n("lib")))
    assert ds.query(ASK_GHOST).askAnswer
    assert {r["s"] for r in ds.query("SELECT ?s WHERE { ?s a <http://example.org/Thing> }")} == {n("zero")}


def test_a_named_graph_reads_its_triples_and_only_the_imports_declared_in_it():
    ds = dataset()
    g1, g2 = ds.graph(n("g1")), ds.graph(n("g2"))
    assert g1.query(ASK_GHOST).askAnswer and not g2.query(ASK_GHOST).askAnswer  # an import declared in g1 does not leak into g2
    assert {r["s"] for r in g1.query("SELECT ?s WHERE { ?s a <http://example.org/Thing> }")} == {n("one")}


def test_the_imported_triples_sit_in_the_default_graph_of_the_copy_not_in_a_named_graph():
    ds = dataset()
    g1 = ds.graph(n("g1"))
    assert g1.query(ASK_GHOST).askAnswer
    in_graph = f"ASK {{ GRAPH <{EX}g1> {{ <{EX}ghost> a <{EX}Marker> }} }}"
    assert not g1.query(in_graph).askAnswer and not ds.query(in_graph).askAnswer
    assert g1.query(f"ASK {{ GRAPH <{EX}g1> {{ <{EX}one> a <{EX}Thing> }} }}").askAnswer  # the graph's own quads are still there
    assert not ds.query(f"ASK {{ GRAPH ?g {{ <{EX}ghost> ?p ?o }} }}").askAnswer


def test_a_write_to_any_graph_of_the_dataset_makes_every_copy_stale_without_a_new_fetch():
    loader = lib_loader()
    ds = dataset(via=loader)
    ds.query(ASK_GHOST)
    ds.graph(n("g1")).query(ASK_GHOST)
    ds.graph(n("g2")).add((n("late"), RDF_TYPE, n("Thing")))
    assert ds.query(f"ASK {{ <{EX}late> a <{EX}Thing> }}").askAnswer and ds.query(ASK_GHOST).askAnswer
    assert ds.graph(n("g1")).query(ASK_GHOST).askAnswer
    assert loader.calls == ["lib"] * 1  # one document fetch served the dataset and the named graph (same store, same loader)


def test_graphs_made_by_the_dataset_start_with_its_setting_and_can_change_it():
    ds = StarDataset(follow_imports=True)
    assert ds.graph(n("g")).follow_imports is True and ds.default_graph.follow_imports is True and all(g.follow_imports for g in ds.graphs())
    off = ds.graph(n("g"))
    off.follow_imports = False
    assert off.follow_imports is False and ds.graph(n("g")).follow_imports is True
    assert StarDataset().graph(n("g")).follow_imports is False


def test_a_graph_that_follows_and_one_that_does_not_share_a_store_without_mixing_copies():
    loader = lib_loader()
    ds = StarDataset(imports_loader=as_test_loader(loader))
    ds.graph(n("g1")).parse(data=PFX + f"<{EX}d1> owl:imports <{EX}lib> .", format="turtle")
    ds.graph(n("g2")).parse(data=PFX + f"<{EX}d2> owl:imports <{EX}lib> .", format="turtle")
    on = ds.graph(n("g1"))
    on.follow_imports = True
    off = ds.graph(n("g2"))
    for _ in range(2):
        assert on.query(ASK_GHOST).askAnswer and not off.query(ASK_GHOST).askAnswer
    assert not ds.query(ASK_GHOST).askAnswer  # the dataset itself does not follow
    with_entailment = StarEntailment(ENTAILMENT.RDFS)
    assert entail(on, with_entailment).query(ASK_GHOST).askAnswer and not entail(off, with_entailment).query(ASK_GHOST).askAnswer
    assert entail(on, with_entailment).query(ASK_GHOST).askAnswer and not entail(off, with_entailment).query(ASK_GHOST).askAnswer


# ---- the entailment object cannot reach the data graph ---------------------------------------------------------------------

def test_entailment_settings_do_not_affect_the_data_graphs_imports():
    own, other = lib_loader(), lib_loader()
    g = following(via=own)
    for ent in (StarEntailment(ENTAILMENT.RDFS, imports_loader=as_test_loader(other)), StarEntailment(ENTAILMENT.RDFS, follow_imports=False)):
        assert entail(g, ent).query(ASK_GHOST).askAnswer
    assert other.calls == []
    plain = turtle(f"<{EX}data> owl:imports <{EX}lib> .", imports_loader=as_test_loader(own))
    assert not entail(plain, StarEntailment(ENTAILMENT.RDFS, follow_imports=True, imports_loader=as_test_loader(other))).query(ASK_GHOST).askAnswer
    assert other.calls == []


def test_the_entailments_follow_imports_governs_the_ontologys_imports_with_the_entailments_loader():
    ont = turtle(f"<{EX}ont> owl:imports <{EX}lib> . ")
    own = Loader({"lib": doc("lib", "ex:Dog rdfs:subClassOf ex:Animal .")})
    ont.imports_loader = as_test_loader(own)  # the ontology graph's own loader is not read
    mine = Loader({"lib": doc("lib", "ex:Dog rdfs:subClassOf ex:Animal .")})
    data = turtle("ex:rex a ex:Dog .")
    ask = f"ASK {{ <{EX}rex> a <{EX}Animal> }}"
    assert entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(mine))).query(ask).askAnswer
    assert mine.calls == ["lib"] and own.calls == []
    with pytest.raises(ExecutionError):
        entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).query(ask)  # no loader on the object: not the ontology graph's own)
    assert not entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, follow_imports=False)).query(ask).askAnswer  # not followed: not read, no loader needed
    ont.follow_imports = False  # the ontology graph's own flag is not read either
    with pytest.raises(ExecutionError):
        entail(data, StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).query(ask)


def test_the_kept_entailed_copy_follows_the_graphs_resolved_copy():
    loader = lib_loader()
    g = following(via=loader)
    ent = StarEntailment(ENTAILMENT.RDFS)
    first = ent.view(g)
    assert ent.view(g) is first  # unchanged: the kept copy is found
    g.add((n("late"), RDF_TYPE, n("Marker")))
    second = ent.view(g)
    assert second is not first and (n("late"), RDF_TYPE, n("Marker")) in set(second.triples((None, None, None)))
    g.refresh_imports()
    assert ent.view(g) is not second  # a new resolved copy is a new base: the kept copy is made again
    assert loader.calls == ["lib", "lib"]


def test_the_setting_is_carried_by_copies_and_pickling():
    g = following()
    assert g.copy().follow_imports and (g + g).follow_imports and g.empty_like().follow_imports
    assert pickle.loads(pickle.dumps(g)).follow_imports is True
    ds = StarDataset(follow_imports=True)
    assert ds.copy().follow_imports and pickle.loads(pickle.dumps(ds)).follow_imports is True
