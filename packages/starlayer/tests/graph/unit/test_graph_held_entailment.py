"""A graph or dataset holds its own entailment: every action that targets it reads what that makes of it (its imports, its ontology, what its regimes
entail), and a caller's own entailment works over that; the graph's entailment is its property and its own ``query()`` and ``infer()`` take none; ``stored()`` plus an ``entailment`` of its own
is the way to see another transformation. ``apply_rules()`` runs a ``StarRuleSet``."""

from __future__ import annotations

import copy
import pickle

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarDataset, StarEntailment, StarGraph
from starlayer.graph.entailment import cache
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRuleSet
from tests.support.entailment import entail

EX = "http://example.org/"
TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
SUB = ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf")
RDFS = ENTAILMENT.RDFS
RL = ENTAILMENT["OWL-RDF-Based"]  # the regime that takes the copy path, so a build is countable
Q = f"SELECT ?x WHERE {{ ?x a <{EX}Animal> }}"


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def animals(**kw) -> StarGraph:
    g = StarGraph(**kw)
    g.add((n("Dog"), SUB, n("Animal")))
    g.add((n("rex"), TYPE, n("Dog")))
    return g


def _chain(sub: str, sup: str) -> StarGraph:
    o = StarGraph()
    o.add((n(sub), SUB, n(sup)))
    return o


def _plain(g: StarGraph) -> StarGraph:
    out = StarGraph()
    out.extend(g.triples())
    return out


def has_rex_animal(g) -> bool:
    return (n("rex"), TYPE, n("Animal")) in set(g.triples())


@pytest.fixture
def builds(monkeypatch) -> list:
    out: list = []
    real = cache.build_entailed_copy
    monkeypatch.setattr(cache, "build_entailed_copy", lambda *a, **k: out.append(1) or real(*a, **k))
    return out


# --- construction and assignment ----------------------------------------------------------------------------------


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_held_entailment_forms(make):
    assert make().entailment.regimes == frozenset()
    assert make(entailment=None).entailment.regimes == frozenset()
    assert make(entailment=RDFS).entailment.regimes == {RDFS.value}
    assert make(entailment=[RDFS, ENTAILMENT.RDF]).entailment.regimes == {RDFS.value, ENTAILMENT.RDF.value}
    mine = StarEntailment(RDFS)
    assert make(entailment=mine).entailment is mine


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_assignment_is_checked_like_construction(make):
    g = make()
    g.entailment = RDFS
    assert g.entailment.regimes == {RDFS.value}
    mine = StarEntailment(RDFS)
    g.entailment = mine
    assert g.entailment is mine
    with pytest.raises(Exception) as bad:
        g.entailment = 42
    with pytest.raises(type(bad.value)):
        make(entailment=42)
    assert g.entailment is mine  # a refused value changes nothing
    g.entailment = None
    assert g.entailment.regimes == frozenset()


# --- infer() ------------------------------------------------------------------------------------------------------


def test_infer_uses_the_held_entailment_when_none_is_given():
    g = animals(entailment=RDFS)
    assert has_rex_animal(g.infer())
    g.entailment = None  # to entail nothing, hold nothing
    assert len(g.infer()) == len(g) and len(g.infer(mode="delta")) == 0
    g.entailment = ENTAILMENT.RDF
    assert not has_rex_animal(g.infer())
    with pytest.raises(TypeError):
        g.infer(RDFS, RDFS)  # one entailment, nothing else positional


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_graph_and_a_dataset_refuse_an_entailment_on_infer_and_query(make):
    g = make(entailment=RDFS)
    with pytest.raises(TypeError, match="entailment"):
        g.query(Q, entailment=ENTAILMENT.RDFS)
    with pytest.raises(TypeError, match="entailment"):
        g.query(Q, entailment=None)


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_infer_has_two_modes_and_no_target_graph(make):
    g = make(entailment=RDFS)
    g.add((n("Dog"), SUB, n("Animal")))
    g.add((n("rex"), TYPE, n("Dog")))
    assert len(g.infer()) > len(g) and len(g.infer(mode="delta")) > 0
    with pytest.raises(ValueError, match="mode must be one of"):
        g.infer(mode="in-place")
    with pytest.raises(TypeError, match="target_graph"):
        g.infer(target_graph=make())
    g.extend(g.infer(mode="delta"))  # the in-place form
    assert (n("rex"), TYPE, n("Animal")) in set(g.triples())


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_two_stored_views_with_different_entailments_give_two_closures_and_follow_the_store(make):
    g = make()
    g.add((n("Dog"), SUB, n("Animal")))
    g.add((n("rex"), TYPE, n("Dog")))
    plain, rdfs, rdf = g.stored(), g.stored(), g.stored()
    rdfs.entailment = RDFS
    rdf.entailment = ENTAILMENT.RDF
    assert not has_rex_animal(plain.infer()) and has_rex_animal(rdfs.infer()) and not has_rex_animal(rdf.infer())
    assert {r.x.value for r in rdfs.query(Q)} == {EX + "rex"} and {r.x.value for r in plain.query(Q)} == set()
    g.add((n("tom"), TYPE, n("Dog")))  # one store: the views are in step with a write through the original
    assert (n("tom"), TYPE, n("Animal")) in set(rdfs.infer().triples())
    assert {r.x.value for r in rdfs.query(Q)} == {EX + "rex", EX + "tom"}
    assert (n("tom"), TYPE, n("Animal")) not in set(plain.infer().triples())
    assert g.entailment.regimes == frozenset()  # the original holds none


def test_infer_with_no_held_entailment_is_no_regime():
    g = animals()
    assert len(g.infer()) == len(g) and len(g.infer(mode="delta")) == 0
    with pytest.raises(ValueError, match="mode must be one of"):
        g.infer(mode="in-place")


def test_infer_held_entailment_dataset_and_delta_extend():
    d = StarDataset(entailment=RDFS)
    d.add((n("Dog"), SUB, n("Animal")))
    d.add((n("rex"), TYPE, n("Dog")))
    assert has_rex_animal(d.infer())
    g = animals(entailment=RDFS)
    g.extend(g.infer(mode="delta"))
    assert has_rex_animal(g)


# --- nothing else reads it ----------------------------------------------------------------------------------------


def test_query_reads_the_held_entailment():
    g = animals(entailment=RDFS)
    held = g.entailment
    assert {r.x.value for r in g.query(Q)} == {EX + "rex"}
    assert {r.x.value for r in entail(g, None).query(Q)} == set()  # another view of the store, with another entailment
    assert {r.x.value for r in entail(g, ENTAILMENT.RDF).query(Q)} == set()
    assert {r.x.value for r in g.query(Q)} == {EX + "rex"} and g.entailment is held
    # another object that targets the graph can neither replace nor drop it
    assert {r.x.value for r in StarQuery(Q, entailment=None).query(g)} == {EX + "rex"}
    assert {r.x.value for r in StarQuery(Q, entailment=ENTAILMENT.RDF).query(g)} == {EX + "rex"}
    assert len(g) == 2


def test_stored_reads_only_what_is_stored():
    g = animals(entailment=RDFS)
    s = g.stored()
    assert {r.x.value for r in s.query(Q)} == set() and s.entailment.regimes == frozenset() and s.follow_imports is False
    assert {r.x.value for r in entail(s, RDFS).query(Q)} == {EX + "rex"}  # stored() composes with an entailment of its own
    g.add((n("tom"), TYPE, n("Dog")))
    assert len(s) == 3 and s.prefixes is not None  # one store: a write through the graph shows in the view
    assert {r.x.value for r in g.query(Q)} == {EX + "rex", EX + "tom"}
    d = StarDataset(entailment=RDFS)
    d.add((n("Dog"), SUB, n("Animal")))
    d.add((n("rex"), TYPE, n("Dog")))
    assert {r.x.value for r in d.stored().query(Q)} == set() and {r.x.value for r in d.query(Q)} == {EX + "rex"}


def test_dataset_query_reads_the_held_entailment():
    d = StarDataset(entailment=RDFS)
    d.add((n("Dog"), SUB, n("Animal")))
    d.add((n("rex"), TYPE, n("Dog")))
    assert {r.x.value for r in d.query(Q)} == {EX + "rex"}


def test_star_query_rule_set_and_processor_read_the_held_entailment():
    g = animals(entailment=RDFS)
    assert {r.x.value for r in StarQuery(Q).query(g)} == {EX + "rex"}
    text = f"RULE {{ ?x <{EX}seen> true }} WHERE {{ ?x a <{EX}Animal> }}"
    assert len(StarRuleSet(text).apply_srl_rules(data_graph=g)) == 1
    assert len(StarRuleSet(text, entailment=RDFS).apply_srl_rules(data_graph=g)) == 1
    sub = StarGraph(entailment=RDFS)
    sub.add((n("p"), ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subPropertyOf"), n("q")))
    sub.add((n("a"), n("p"), n("b")))
    shapes = StarGraph()
    shapes.parse(
        data=f"""@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <{EX}> .
        ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:q ; sh:minCount 1 ] .""",
        format="turtle",
    )
    assert StarShacl(shacl_graph=shapes).validate(data_graph=sub).conforms  # ex:a ex:q is entailed by what the graph holds
    assert StarShacl(shacl_graph=shapes, entailment=RDFS).validate(data_graph=sub).conforms
    assert not StarShacl(shacl_graph=shapes).validate(data_graph=_plain(sub)).conforms


def test_the_held_copy_is_built_once_and_shared_by_every_caller(builds):
    g = animals(entailment=RL)
    g.query(Q)
    StarQuery(Q).query(g)
    g.query(Q)
    assert builds == [1]
    g.add((n("tom"), TYPE, n("Dog")))  # a write makes it stale: made again, once
    assert {r.x.value for r in g.query(Q)} == {EX + "rex", EX + "tom"}
    assert builds == [1, 1]


def test_a_callers_entailment_works_over_the_held_one(builds):
    held = StarEntailment(RDFS, ont_graph=_chain("Dog", "Animal"))
    g = StarGraph(entailment=held)
    g.add((n("rex"), TYPE, n("Dog")))
    own = StarEntailment(RL, ont_graph=_chain("Animal", "Thing"))
    thing = f"SELECT ?x WHERE {{ ?x a <{EX}Thing> }}"
    assert {r.x.value for r in g.query(thing)} == set()
    assert {r.x.value for r in entail(g, own).query(thing)} == set()  # a view with E2 alone does not know Dog < Animal
    assert {r.x.value for r in StarQuery(thing, entailment=own).query(g)} == {EX + "rex"}  # another object's E2 sees what E1 entailed
    assert {r.x.value for r in StarQuery(thing, entailment=own).query(g)} == {EX + "rex"}
    assert len(builds) == 3  # held, replaced (E2 over the graph), chained: each once
    assert len(g) == 1


# --- copies, results and views carry it ---------------------------------------------------------------------------


def test_copies_sums_and_views_carry_the_same_object():
    mine = StarEntailment(RDFS)
    g = animals(entailment=mine)
    other = animals(entailment=StarEntailment(ENTAILMENT.RDF))
    assert g.copy().entailment is mine
    assert copy.copy(g).entailment is mine and copy.deepcopy(g).entailment is mine
    assert (g + other).entailment is mine
    assert g.empty_like().entailment is mine
    assert g.infer().entailment.regimes == frozenset()  # a result is closed already: it holds no entailment
    d = StarDataset(entailment=mine)
    assert d.copy().entailment is mine
    assert d.graph(n("g1")).entailment is mine
    assert d.default_graph.entailment is mine
    assert all(v.entailment is mine for v in d.graphs())
    assert d.to_graph().entailment is mine
    assert (d + StarDataset()).entailment is mine
    d.entailment = None
    assert d.graph(n("g2")).entailment.regimes == frozenset()


def test_pickle_keeps_it_as_it_keeps_the_loader():
    assert pickle.loads(pickle.dumps(StarGraph(entailment=RDFS))).entailment.regimes == StarGraph(entailment=RDFS).entailment.regimes != frozenset()
    assert pickle.loads(pickle.dumps(StarDataset(entailment=RDFS))).entailment.regimes == StarDataset(entailment=RDFS).entailment.regimes != frozenset()


def test_two_graphs_with_one_object_share_its_kept_copy(builds):
    mine = StarEntailment(RL)
    g, h = animals(entailment=mine), animals(entailment=mine)
    assert g.entailment is h.entailment
    g.query(Q)
    h.query(Q)
    assert len(builds) == 2  # one copy per store ...
    g.query(Q)
    assert len(builds) == 2  # ... and the second call on one graph finds it
    assert mine.view(g) is mine.view(g)


# --- apply_rules() ------------------------------------------------------------------------------------------------

STAFF = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:isStaff true }} WHERE {{ ?x a ex:Employee }}"
LEADS = f"PREFIX ex: <{EX}>\nRULE {{ ?x a ex:Manager }} WHERE {{ ?x ex:leads ?t }}"
MANAGER = (n("bob"), TYPE, n("Manager"))
IS_STAFF = (n("bob"), n("isStaff"), ox.Literal("true", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean")))


def staff_graph(**kw) -> StarGraph:
    g = StarGraph(**kw)
    g.add((n("bob"), n("leads"), n("team1")))
    return g


def onto() -> StarGraph:
    o = StarGraph()
    o.add((n("Manager"), SUB, n("Employee")))
    return o






def test_rules_with_a_bound_regime_do_not_return_the_closure():
    g = staff_graph()
    g.add(MANAGER)
    r = StarRuleSet(STAFF, entailment=StarEntailment(RDFS, ont_graph=onto()))
    assert set(r.apply_srl_rules(data_graph=g).triples()) == {IS_STAFF}
    assert set((g + r.apply_srl_rules(data_graph=g)).triples()) == set(g.triples()) | {IS_STAFF}  # none of the RDFS closure
    before = set(g.triples())
    g.extend(r.apply_srl_rules(data_graph=g))
    assert set(g.triples()) == before | {IS_STAFF}


def test_rules_closure_is_applied_once_before_the_rules():
    g = staff_graph()
    rules = StarRuleSet(LEADS.replace("\nRULE", "\nRULE", 1) + f"\nRULE {{ ?x ex:isStaff true }} WHERE {{ ?x a ex:Employee }}",
                        entailment=StarEntailment(RDFS, ont_graph=onto()))
    # bob is a Manager only after the first rule ran; the closure that makes Managers Employees was applied before it, and is not applied again
    assert set(rules.apply_srl_rules(data_graph=g).triples()) == {MANAGER}


def test_rules_read_the_graphs_held_entailment():
    g = staff_graph(entailment=StarEntailment(RDFS, ont_graph=onto()))
    g.add(MANAGER)
    assert set(StarRuleSet(STAFF).apply_srl_rules(data_graph=g).triples()) == {IS_STAFF}  # the held regime makes bob an Employee


def test_rules_on_a_dataset():
    d = StarDataset()
    d.add((n("bob"), n("leads"), n("team1")))
    out = StarRuleSet(LEADS).apply_srl_rules(data_graph=d)
    assert MANAGER in set(out.triples())
    d.extend(out)
    assert MANAGER in set(d.triples())




@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_a_graph_has_no_apply_rules(make):
    g = make()
    with pytest.raises(AttributeError):
        g.apply_rules(StarRuleSet(LEADS))  # the old name
    assert not hasattr(make, "apply_rules")


def test_infer_takes_no_rules_and_a_rule_set_has_no_infer():
    g = staff_graph()
    with pytest.raises(TypeError):
        g.infer(rules=StarRuleSet(LEADS))
    with pytest.raises(TypeError):
        StarDataset().infer(rules=StarRuleSet(LEADS))
    assert not hasattr(StarRuleSet, "infer")


def test_two_wrappers_of_one_store_with_one_object_share_the_kept_copy(builds):
    mine = StarEntailment(RL)
    g = animals(entailment=mine)
    h = StarGraph(store=g.store, entailment=mine)
    g.query(Q)
    h.query(Q)
    assert len(builds) == 1


def test_a_result_holds_no_entailment():
    g = animals(entailment=RDFS)
    closed = g.infer()
    assert closed.entailment.regimes == frozenset() and g.entailment.regimes
    assert {r.x.value for r in closed.query(Q)} == {EX + "rex"}
    delta = g.infer(mode="delta")
    assert delta.entailment.regimes == frozenset()


# --- infer(E) chains ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_infer_given_an_entailment_chains_over_what_the_graph_makes_of_itself(make):
    plain = make()
    held = make(entailment=RDFS)
    for g in (plain, held):
        g.add((n("Dog"), SUB, n("Animal")))
        g.add((n("rex"), TYPE, n("Dog")))
    rex_animal = (n("rex"), TYPE, n("Animal"))
    # a graph that holds none: the common case, E runs over the graph
    assert rex_animal in set(plain.infer(RDFS).triples()) and rex_animal in set(plain.infer(RDFS, mode="delta").triples())
    assert rex_animal in set(plain.infer(entailment=StarEntailment(RDFS)).triples())  # the object, or the shorthand
    assert len(plain.infer(None)) == len(plain) and len(plain.infer(None, mode="delta")) == 0  # None is a real value: no regime
    # a graph that holds RDFS: the held entailment is in the base and in no result; E adds beyond it
    assert set(held.infer(RDFS, mode="delta").triples()) == set()
    assert set(held.infer(RDFS).triples()) == set(held.triples()) and rex_animal not in set(held.infer(RDFS).triples())  # its OWN triples
    both = held.infer(ENTAILMENT["OWL-RDF-Based"], mode="delta")  # beyond RDFS: nothing the held entailment already made is repeated
    assert rex_animal not in set(both.triples())
    # the graph alone, with no imports and no held entailment
    assert set(held.stored().infer(RDFS, mode="delta").triples()) == set(plain.infer(RDFS, mode="delta").triples())
    with pytest.raises(ValueError, match="mode must be one of"):
        held.infer(RDFS, mode="in-place")
