"""``profile(graph)`` / ``graph.profile()``: classes with counts, the properties their instances use."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.graph import (
    RDF,
    XSD,
    GraphProfile,
    Namespace,
    PropertyUse,
    StarLayerDataset,
    StarLayerGraph,
    profile,
)

EX = Namespace("http://e/")
TTL = """
@prefix ex: <http://e/> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
ex:a a ex:Person ; ex:name "Ann" ; ex:age 30 ; ex:knows ex:b, ex:c ; ex:note "x"@en .
ex:b a ex:Person, ex:Agent ; ex:name "Bob", "Robert" ; ex:knows [ ex:name "anon" ] .
ex:c a ex:Agent ; ex:claim <<( ex:a ex:age 30 )>> .
ex:d ex:name "Untyped" .
"""


def _graph(cls=StarLayerGraph):
    g = cls()
    g.parse(data=TTL, format="turtle")
    return g


def test_classes_properties_and_types():
    p = profile(_graph())
    assert isinstance(p, GraphProfile)
    assert p.classes == {EX.Person: 2, EX.Agent: 2}
    assert p.properties[EX.name] == 5 and p.properties[RDF.type] == 4
    assert sorted(n.value for n in p.instances(EX.Person)) == ["http://e/a", "http://e/b"]
    assert p.types_of(EX.b) == {EX.Person, EX.Agent} and p.types_of(EX.d) == frozenset() and p.instances(EX.Nothing) == []


def test_subjects_include_the_untyped():
    p = profile(_graph())
    assert EX.d in p.subjects and EX.a in p.subjects and p.types_of(EX.d) == frozenset()


def test_how_the_instances_of_a_class_use_each_property():
    uses = {u.property: u for u in profile(_graph()).class_properties(EX.Person)}
    name = uses[EX.name]
    assert isinstance(name, PropertyUse) and (name.nodes, name.max_values, name.datatypes, name.kinds) == (2, 2, {XSD.string}, {"literal"})
    assert uses[EX.age] == PropertyUse(EX.age, 1, 1, frozenset({XSD.integer}), frozenset({"literal"}))
    knows = uses[EX.knows]
    assert (knows.nodes, knows.max_values, knows.kinds) == (2, 2, {"iri", "blank"}) and knows.datatypes == frozenset()
    note = uses[EX.note]
    assert note.datatypes == {ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#langString")}


def test_a_triple_term_value_is_a_kind_and_the_order_is_most_used_first():
    p = profile(_graph())
    (claim,) = [u for u in p.class_properties(EX.Agent) if u.property == EX.claim]
    assert claim.kinds == {"triple"}
    ordered = p.class_properties(EX.Person)
    assert [u.nodes for u in ordered] == sorted((u.nodes for u in ordered), reverse=True)
    assert ordered[0].property in (EX.name, RDF.type, EX.knows)


def test_properties_of_any_set_of_nodes():
    p = profile(_graph())
    uses = {u.property: u for u in p.properties_of([EX.a, EX.d])}
    assert uses[EX.name].nodes == 2 and EX.knows in uses and p.properties_of([]) == [] and p.properties_of([EX.nobody]) == []


def test_the_method_and_a_dataset():
    g = _graph()
    assert g.profile().classes == profile(g).classes
    d = StarLayerDataset(default_union=True)
    d.parse(data="<http://e/a> a <http://e/Person> .", format="turtle")
    d.update("INSERT DATA { GRAPH <urn:g> { <http://e/b> a <http://e/Person> } }")
    assert d.profile().classes == {EX.Person: 2}


def test_it_is_a_snapshot():
    g = _graph()
    p = g.profile()
    g.add((EX.z, RDF.type, EX.Person))
    assert p.classes[EX.Person] == 2 and g.profile().classes[EX.Person] == 3


# ---- a dataset's profile lists its graphs ------------------------------------------------------------------------------
def _dataset(default_union: bool):
    from starlayer.graph import RDF, StarLayerDataset

    ex = lambda name: ox.NamedNode("http://example.org/" + name)  # noqa: E731
    d = StarLayerDataset(default_union=default_union)
    d.default_graph.add((ex("d1"), RDF.type, ex("Thing")))
    d.graph(ex("g")).add((ex("a"), RDF.type, ex("Person")))
    d.graph(ex("g")).add((ex("a"), ex("name"), ex("n1")))
    d.graph(ex("h")).add((ex("b"), RDF.type, ex("Person")))
    d.graph(ex("h")).add((ex("b"), ex("age"), ex("n2")))
    d.ox.add_graph(ex("empty"))
    return d, ex


@pytest.mark.parametrize("default_union", [True, False])
def test_a_dataset_profile_has_the_profile_of_every_graph_whatever_default_union_is(default_union):
    d, ex = _dataset(default_union)
    p = d.profile()
    assert list(p.graphs) == [ox.DefaultGraph(), ex("empty"), ex("g"), ex("h")]  # the default graph first, the named graphs by name
    assert p.graphs[ex("g")].classes == {ex("Person"): 1} and p.graphs[ex("h")].classes == {ex("Person"): 1}
    assert p.graphs[ox.DefaultGraph()].classes == {ex("Thing"): 1} and p.graphs[ex("empty")].classes == {}
    assert p.graphs[ex("g")].classes == d.graph(ex("g")).profile().classes  # the same as profiling that graph alone
    # the profile itself is the union of all the graphs, whatever default_union is
    assert p.classes == {ex("Person"): 2, ex("Thing"): 1} and set(p.properties) == {ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), ex("name"), ex("age")}


def test_a_triple_held_by_several_graphs_counts_once_in_a_dataset_profile():
    from starlayer.graph import RDF, StarLayerDataset

    d = StarLayerDataset(default_union=False)
    a, thing = ox.NamedNode("http://example.org/a"), ox.NamedNode("http://example.org/Thing")
    for name in ("g", "h"):
        d.graph(ox.NamedNode("http://example.org/" + name)).add((a, RDF.type, thing))
    p = d.profile()
    assert p.classes == {thing: 1} and p.properties == {RDF.type: 1}
    assert all(gp.classes == {thing: 1} for name, gp in p.graphs.items() if name != ox.DefaultGraph())


def test_a_graph_profile_has_itself_under_its_own_name():
    from starlayer.graph import StarLayerGraph

    g = StarLayerGraph(identifier=ox.NamedNode("http://example.org/g"))
    p = g.profile()
    assert list(p.graphs) == [ox.NamedNode("http://example.org/g")] and p.graphs[ox.NamedNode("http://example.org/g")] is p
    assert list(StarLayerGraph().profile().graphs) == [ox.DefaultGraph()]


# ---- to_dict() and to_json() write the whole profile --------------------------------------------------------------------
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
XSD_STRING = "http://www.w3.org/2001/XMLSchema#string"
KEYS = ["classes", "properties", "subjects", "instances", "types", "class_properties"]
PEOPLE = """
@prefix ex: <http://example.org/> .
ex:a a ex:Person ; ex:name "Ann" ; ex:age 30 ; ex:knows ex:b .
ex:b a ex:Person ; ex:name "Bob", "Robert" .
"""


def _people(cls=StarLayerGraph):
    g = cls()
    g.parse(data=PEOPLE, format="turtle")
    return g


def _shown(p, **options):
    return json.loads(p.to_json(**options))


def _agrees(p):
    """``to_dict`` is what ``to_json(typed=True, prefixes="full")`` writes (appendix E)."""
    assert _shown(p, typed=True, prefixes="full") == p.to_dict()
    return p.to_dict()


def test_the_json_has_every_key_and_the_instances_types_and_property_uses():
    shown = _shown(_people().profile())
    assert list(shown) == KEYS
    assert shown["classes"] == {"ex:Person": 2} and shown["subjects"] == ["ex:a", "ex:b"]
    assert shown["instances"] == {"ex:Person": ["ex:a", "ex:b"]} and shown["types"] == {"ex:a": ["ex:Person"], "ex:b": ["ex:Person"]}
    uses = shown["class_properties"]["ex:Person"]
    assert uses[0] == {"property": "ex:name", "nodes": 2, "max_values": 2, "datatypes": [f"<{XSD_STRING}>"], "kinds": ["literal"]}
    assert [u["property"] for u in uses] == ["ex:name", f"<{RDF_TYPE}>", "ex:age", "ex:knows"]  # most used first, then by IRI text


def test_iris_are_abbreviated_with_the_prefixes_of_the_graph_the_profile_came_from():
    g = StarLayerGraph()
    g.parse(data="<http://example.org/a> a <http://example.org/Person> .", format="turtle")
    assert _shown(g.profile())["classes"] == {"<http://example.org/Person>": 1}  # no prefix bound: the whole IRI in angle brackets
    g.bind("ex", "http://example.org/")
    assert _shown(g.profile())["classes"] == {"ex:Person": 1} and _shown(profile(g))["classes"] == {"ex:Person": 1}


def test_the_prefix_map_and_full_iris():
    p = _people().profile()
    with_map = _shown(p, prefixes=True)
    assert list(with_map)[0] == "prefixes" and with_map["prefixes"] == {"ex": "http://example.org/"}
    assert {k: v for k, v in with_map.items() if k != "prefixes"} == _shown(p)
    full = _shown(p, prefixes="full")
    assert "prefixes" not in full and full["classes"] == {"http://example.org/Person": 2}
    assert full["instances"] == {"http://example.org/Person": ["http://example.org/a", "http://example.org/b"]} and "ex:" not in p.to_json(prefixes="full")


def test_a_profile_keeps_the_prefixes_it_was_made_with():
    g = _people()
    p = g.profile()
    g.bind("ex", "http://other.example/", override=True)
    assert _shown(p)["classes"] == {"ex:Person": 2} and _shown(p, prefixes=True)["prefixes"] == {"ex": "http://example.org/"}


def test_datatypes_are_abbreviated_when_their_prefix_is_bound():
    g = _people()
    g.bind("xsd", "http://www.w3.org/2001/XMLSchema#")
    assert _shown(g.profile())["class_properties"]["ex:Person"][0]["datatypes"] == ["xsd:string"]
    assert _shown(g.profile(), typed=True)["class_properties"]["ex:Person"][0]["datatypes"] == ["xsd:string"]


def test_to_dict_is_the_typed_full_json_and_has_whole_iris():
    whole = _agrees(_people().profile())
    assert list(whole) == KEYS and whole["classes"] == {"http://example.org/Person": 2}
    assert whole["types"]["http://example.org/a"] == ["http://example.org/Person"] and whole["properties"][RDF_TYPE] == 2


def test_kinds_and_datatypes_of_a_language_literal_a_blank_node_and_a_triple_term():
    g = StarLayerGraph()
    g.parse(data='@prefix ex: <http://example.org/> . ex:a a ex:T ; ex:note "x"@en ; ex:child [ ex:v 1 ] ; ex:claim <<( ex:a ex:v 1 )>> .', format="turtle")
    whole = _agrees(g.profile())
    uses = {u["property"]: u for u in whole["class_properties"]["http://example.org/T"]}
    assert uses["http://example.org/note"]["datatypes"] == ["http://www.w3.org/1999/02/22-rdf-syntax-ns#langString"] and uses["http://example.org/note"]["kinds"] == ["literal"]
    assert uses["http://example.org/child"]["kinds"] == ["blank"] and uses["http://example.org/child"]["datatypes"] == []
    assert uses["http://example.org/claim"]["kinds"] == ["triple"] and uses["http://example.org/claim"]["datatypes"] == []


def test_a_blank_node_has_the_label_the_graph_writes_for_it():
    g = StarLayerGraph()
    g.parse(data="@prefix ex: <http://example.org/> . [ a ex:T ] .", format="turtle")
    (node,) = [s for s, _p, _o in g.triples((None, RDF.type, ox.NamedNode("http://example.org/T")))]
    label = g.qname_term(node)
    whole = g.profile().to_dict()
    assert label.startswith("_:") and whole["subjects"] == [label] and whole["instances"] == {"http://example.org/T": [label]} and whole["types"] == {label: ["http://example.org/T"]}
    assert _shown(g.profile())["subjects"] == [label]


def test_a_dataset_profile_writes_each_graph_in_full():
    d = StarLayerDataset(default_union=False)
    d.bind("ex", "http://example.org/")
    d.parse(data='@prefix ex: <http://example.org/> . ex:a a ex:Person . GRAPH ex:g { ex:b a ex:Person ; ex:name "Bob"@en . ex:c a ex:Agent }', format="trig")
    d.ox.add_graph(ox.NamedNode("http://example.org/empty"))
    whole = _agrees(d.profile())
    assert list(whole) == [*KEYS, "graphs"] and set(whole["graphs"]) == {"DEFAULT", "http://example.org/empty", "http://example.org/g"}
    assert all(list(each) == KEYS for each in whole["graphs"].values())
    shown = _shown(d.profile())
    assert shown["instances"] == {"ex:Agent": ["ex:c"], "ex:Person": ["ex:a", "ex:b"]}  # the whole dataset, the graphs as one
    g = shown["graphs"]["ex:g"]
    assert g["classes"] == {"ex:Agent": 1, "ex:Person": 1} and g["instances"]["ex:Person"] == ["ex:b"] and g["types"] == {"ex:b": ["ex:Person"], "ex:c": ["ex:Agent"]}
    assert g["class_properties"]["ex:Person"][0]["property"] == "ex:name" and g["class_properties"]["ex:Person"][0]["datatypes"] == [f"<{RDF_TYPE[:-4]}langString>"]
    assert shown["graphs"]["ex:empty"] == {"classes": {}, "properties": {}, "subjects": [], "instances": {}, "types": {}, "class_properties": {}}
    assert shown["graphs"]["DEFAULT"]["instances"] == {"ex:Person": ["ex:a"]}
    assert _shown(d.profile(), prefixes=True)["prefixes"] == {"ex": "http://example.org/"}
    assert _shown(profile(d))["classes"] == {"ex:Agent": 1, "ex:Person": 2}


def test_the_output_does_not_depend_on_the_order_the_triples_were_read():
    reordered = "@prefix ex: <http://example.org/> .\n" + "\n".join(reversed([line for line in PEOPLE.splitlines() if line.startswith("ex:")]))
    other = StarLayerGraph()
    other.parse(data=reordered, format="turtle")
    assert _people().profile().to_json() == other.profile().to_json()
