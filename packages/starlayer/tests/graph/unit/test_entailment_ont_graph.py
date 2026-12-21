"""``ont_graph=`` of ``infer()`` and ``query(entailment=)``: an ontology kept apart from the data, read by the reasoner and not in the result."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pytest
from starlayer.graph import StarEntailment, StarGraph
from starlayer.graph.entailment.infer import ENTAILMENT

EX = "http://example.org/"
PREFIXES = f"@prefix ex: <{EX}> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
ONTOLOGY = PREFIXES + "ex:Manager rdfs:subClassOf ex:Employee . ex:Employee rdfs:subClassOf ex:Person ."
DATA = PREFIXES + "ex:alice a ex:Manager ."

ALICE_EMPLOYEE = (f"{EX}alice", "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", f"{EX}Employee")


def graph(text, **kw):
    g = StarGraph(**kw)
    g.parse(data=text, format="turtle")
    return g


def has(g, s, p, o):
    return any((a.value, b.value, c.value) == (s, p, o) for a, b, c in g.triples() if hasattr(c, "value"))


def holds_ontology(g):
    return has(g, f"{EX}Manager", "http://www.w3.org/2000/01/rdf-schema#subClassOf", f"{EX}Employee")


@pytest.mark.parametrize("regime", [ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]])
def test_infer_reads_the_ontology_graph_and_leaves_its_triples_out_of_the_result(regime):
    data, ontology = graph(DATA), graph(ONTOLOGY)
    closed = data.infer(entailment=StarEntailment(regime, ont_graph=ontology))
    assert has(closed, *ALICE_EMPLOYEE)
    assert not holds_ontology(closed)
    assert len(data) == 1 and len(ontology) == 2  # neither input is changed


def test_infer_without_the_ontology_graph_does_not_know_the_ontology():
    assert not has(graph(DATA).infer(entailment=ENTAILMENT.RDFS), *ALICE_EMPLOYEE)


def test_infer_delta_and_in_place_modes_take_the_ontology_graph_too():
    data = graph(DATA)
    delta = data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=graph(ONTOLOGY)), mode="delta")
    assert has(delta, *ALICE_EMPLOYEE) and not holds_ontology(delta)
    same = data.infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=graph(ONTOLOGY)), mode="in-place")
    assert same is data and has(data, *ALICE_EMPLOYEE) and not holds_ontology(data)


def test_infer_takes_an_iterable_of_triples_as_the_ontology():
    triples = list(graph(ONTOLOGY).triples())
    assert has(graph(DATA).infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=triples)), *ALICE_EMPLOYEE)


def test_infer_rejects_an_ontology_that_is_not_triples():
    with pytest.raises(TypeError, match="ont_graph"):
        graph(DATA).infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=5))
    with pytest.raises(TypeError, match="triples"):
        graph(DATA).infer(entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=["not a triple"]))


ASK = f"ASK {{ <{EX}alice> a <{EX}Employee> }}"


def test_query_with_an_owl_regime_reads_the_ontology_graph():
    data = graph(DATA)
    assert not data.query(ASK, entailment=ENTAILMENT["OWL-RDF-Based"]).askAnswer
    assert data.query(ASK, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=graph(ONTOLOGY))).askAnswer
    assert len(data) == 1


def test_query_sees_a_change_to_the_ontology_graph_with_cache_auto():
    data, ontology = graph(DATA), graph(PREFIXES)
    assert not data.query(ASK, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ontology)).askAnswer
    ontology.parse(data=ONTOLOGY, format="turtle")
    assert data.query(ASK, entailment=StarEntailment(ENTAILMENT["OWL-RDF-Based"], ont_graph=ontology)).askAnswer


@pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS])
def test_query_with_rdf_or_rdfs_reads_the_ontology_graph_through_the_closed_copy(regime):
    data = graph(DATA)
    assert not data.query(ASK, entailment=regime).askAnswer
    answer = data.query(ASK, entailment=StarEntailment(regime, ont_graph=graph(ONTOLOGY))).askAnswer
    assert answer is (regime == ENTAILMENT.RDFS)
    assert len(data) == 1


def test_query_with_rdfs_reads_the_imported_ontology_of_a_graph_that_follows_its_imports():
    ontology = graph(ONTOLOGY + f" <{EX}ont> a owl:Ontology .")
    data = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .", follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))
    assert data.query(ASK, entailment=ENTAILMENT.RDFS).askAnswer
    plain = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .", imports_loader=as_test_loader(lambda iri: ontology))  # follow_imports false: nothing is read
    assert not plain.query(ASK, entailment=ENTAILMENT.RDFS).askAnswer
    assert not plain.query(ASK, entailment=StarEntailment(ENTAILMENT.RDFS, follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))).askAnswer


# ---- queries read the ontology graph's own triples (issue #223) -----------------------------------------------------------------

DESCRIPTION = f'<{EX}Employee> <{EX}hasDescription> "A person employed by the company" .'
JOIN = f"SELECT ?c ?d WHERE {{ <{EX}alice> a ?c . ?c <{EX}hasDescription> ?d }}"
ASK_AXIOM = f"ASK {{ <{EX}Manager> <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{EX}Employee> }}"
ONE_ROW = [(f"{EX}Employee", "A person employed by the company")]


def rows(result):
    return sorted((r["c"].value, r["d"].value) for r in result)


def described(regime=ENTAILMENT.RDFS, **kw):
    return StarEntailment(regime, ont_graph=graph(ONTOLOGY + " " + DESCRIPTION), **kw)


def test_a_query_joins_the_data_the_ontology_and_what_the_regime_entails():
    data = graph(DATA)
    assert rows(data.query(JOIN, entailment=described())) == ONE_ROW
    assert data.query(ASK_AXIOM, entailment=described()).askAnswer
    assert not data.query(ASK_AXIOM, entailment=ENTAILMENT.RDFS).askAnswer  # no ontology graph: nothing to read
    assert len(data) == 1  # the data graph is never changed


def test_a_dataset_query_reads_the_ontology_graph_too():
    from starlayer.graph import StarDataset

    ds = StarDataset()
    ds.parse(data=DATA, format="turtle")
    assert rows(ds.query(JOIN, entailment=described())) == ONE_ROW


def test_a_star_query_reads_the_ontology_graph():
    from starlayer.sparql import StarQuery

    assert rows(StarQuery(JOIN, entailment=described()).query(graph(DATA))) == ONE_ROW


def test_the_rdfs_query_with_an_ontology_graph_answers_as_the_merged_graph_does():
    merged = graph(DATA)
    merged += graph(ONTOLOGY + " " + DESCRIPTION)
    assert rows(graph(DATA).query(JOIN, entailment=described())) == rows(merged.query(JOIN, entailment=ENTAILMENT.RDFS)) == ONE_ROW


def test_an_ontology_graph_makes_the_closed_copy_and_a_bare_regime_keeps_the_rewrite(monkeypatch):
    # with an ont_graph the closed copy is made (it holds the merged ontology); RDF and RDFS alone stay on the rewrite, with no copy
    from starlayer.graph.entailment import cache

    made = []
    real = cache.build_entailed_copy
    monkeypatch.setattr(cache, "build_entailed_copy", lambda *a, **k: made.append(1) or real(*a, **k))
    data = graph(DATA)
    data.query(ASK, entailment=ENTAILMENT.RDFS)
    assert made == []
    data.query(ASK, entailment=described())
    assert made == [1]


def test_a_change_to_the_ontology_graph_reaches_the_next_query_and_no_refresh_keeps_the_old_answer():
    data, ontology = graph(DATA), graph(ONTOLOGY)
    auto = StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology)
    frozen = StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology, cache="no-refresh")
    assert rows(data.query(JOIN, entailment=auto)) == [] and rows(data.query(JOIN, entailment=frozen)) == []
    ontology.parse(data=PREFIXES + DESCRIPTION, format="turtle")
    assert rows(data.query(JOIN, entailment=auto)) == ONE_ROW
    assert rows(data.query(JOIN, entailment=frozen)) == []  # no-refresh uses whatever is kept


def test_clear_drops_the_copy_that_holds_the_ontology_and_the_next_query_makes_it_again():
    data = graph(DATA)
    settings = described()
    assert rows(data.query(JOIN, entailment=settings)) == ONE_ROW
    settings.clear()
    assert rows(data.query(JOIN, entailment=settings)) == ONE_ROW


def test_the_same_object_serves_a_query_and_infer_with_different_content():
    data = graph(DATA)
    settings = described()
    assert data.query(ASK_AXIOM, entailment=settings).askAnswer
    closed = data.infer(entailment=settings)
    assert has(closed, *ALICE_EMPLOYEE) and not holds_ontology(closed)  # infer() is the closure of the data only
    assert not has(closed, f"{EX}Employee", f"{EX}hasDescription", "A person employed by the company")
    assert data.query(ASK_AXIOM, entailment=settings).askAnswer


def test_infer_leaves_out_the_imported_ontology():
    ontology = graph(ONTOLOGY + f" <{EX}ont> a owl:Ontology .")
    data = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .", follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))
    closed = data.infer(entailment=ENTAILMENT.RDFS)
    assert has(closed, *ALICE_EMPLOYEE) and not holds_ontology(closed)


def test_a_query_with_an_ontology_graph_also_reads_its_imported_ontology():
    ontology = graph(PREFIXES + f"<{EX}ont> owl:imports <{EX}more> .")
    more = graph(ONTOLOGY + f" <{EX}more> a owl:Ontology .")
    settings = StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology, imports_loader=as_test_loader(lambda iri: more))
    assert graph(DATA).query(ASK_AXIOM, entailment=settings).askAnswer


def test_shacl_validation_reads_the_ontology_graph_as_data():
    # #225 (reverses #224): the ontology holds a node of the targeted class; it is part of the base graph, so it is validated and fails the shape
    from starlayer.shacl import validate

    shapes = graph(PREFIXES + "@prefix sh: <http://www.w3.org/ns/shacl#> . ex:S a sh:NodeShape ; sh:targetClass ex:Marker ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    ontology = graph(PREFIXES + "ex:ghost a ex:Marker .")
    report = validate(graph(DATA), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology))
    assert not report.conforms
    assert "ex:ghost" in report.report_text
    assert validate(graph(DATA), shapes, entailment=ENTAILMENT.RDFS).conforms  # without the ontology there is no such node


def test_a_sparql_rule_set_reads_the_imports_of_the_data_graph_only_when_the_graph_follows_them_and_apply_rules_leaves_them_out():
    from starlayer.sparql import StarRuleSet

    ontology = graph(ONTOLOGY + f" <{EX}ont> a owl:Ontology . ex:Employee ex:hasDescription 'D' .")
    text = f"RULE {{ ?x <{EX}described> ?d }} WHERE {{ ?x a ?c . ?c <{EX}hasDescription> ?d }}"
    rules = StarRuleSet(text, entailment=ENTAILMENT.RDFS)
    plain = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .")  # follow_imports false (the default): no import, no loader needed
    assert not has(rules.apply_rules(data_graph=plain), f"{EX}alice", f"{EX}described", "D")
    data = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .", follow_imports=True, imports_loader=as_test_loader(lambda iri: ontology))
    out = rules.apply_rules(data_graph=data)
    assert has(out, f"{EX}alice", f"{EX}described", "D")
    assert not holds_ontology(out)
    # the entailment object cannot switch it off
    off = StarRuleSet(text, entailment=StarEntailment(ENTAILMENT.RDFS, follow_imports=False)).apply_rules(data_graph=data)
    assert has(off, f"{EX}alice", f"{EX}described", "D")
    data.follow_imports = False  # the graph's own flag does
    skipped = rules.apply_rules(data_graph=data)
    assert not has(skipped, f"{EX}alice", f"{EX}described", "D")


def test_the_kept_copy_is_remade_when_the_imported_ontology_changes():
    state = {"g": graph(ONTOLOGY + f" <{EX}ont> a owl:Ontology .")}
    data = graph(DATA + f" <{EX}data> owl:imports <{EX}ont> .", follow_imports=True, imports_loader=as_test_loader(lambda iri: state["g"]))
    settings = StarEntailment(ENTAILMENT.RDFS)
    ask = f"ASK {{ <{EX}Employee> <{EX}hasDescription> 'D' }}"
    assert not data.query(ask, entailment=settings).askAnswer
    state["g"] = graph(ONTOLOGY + f" <{EX}ont> a owl:Ontology . ex:Employee ex:hasDescription 'D' .")
    data.refresh_imports()  # the loader's answer changed: the kept document is dropped, the copy and the entailed copy are made again
    assert data.query(ask, entailment=settings).askAnswer
