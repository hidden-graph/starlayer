"""``candidate_values``: what an editor can offer for a field (a property shape)."""

from __future__ import annotations

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import Candidates, StarShacl, candidate_values
from starlayer.shacl.engine.terms import NS, literal

EX = NS("http://example.org/")
XSD = NS("http://www.w3.org/2001/XMLSchema#")
SH = NS("http://www.w3.org/ns/shacl#")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


SHAPES = """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
  sh:property ex:PetShape .
ex:PetShape sh:path ex:pet ; sh:class ex:Animal ; sh:disjoint ex:allergicTo .
"""
DATA = """
ex:Dog rdfs:subClassOf ex:Animal . ex:Cat rdfs:subClassOf ex:Animal .
ex:Rex a ex:Dog . ex:Tom a ex:Cat . ex:Happy a ex:Animal . ex:Fern a ex:Plant .
ex:Ann a ex:Person ; ex:allergicTo ex:Tom .
"""


DATA_BOB = DATA + "ex:Bob a ex:Animal . ex:Ann ex:allergicTo ex:Bob ."


def values(shapes: str, data: str = DATA, shape=EX.PetShape, **kw):
    return candidate_values(shape, shapes_graph=g(shapes), data_graph=g(data), **kw)


def test_instances_include_subclasses_and_never_the_classes_or_other_types():
    found = values(SHAPES)
    assert found == Candidates("instances", (EX.Happy, EX.Rex, EX.Tom), False, ())


def test_a_focus_drops_what_the_other_constraints_reject():
    found = values(SHAPES, focus=EX.Ann)
    assert found.values == (EX.Happy, EX.Rex) and found.kind == "instances"


def test_a_focus_replaces_the_current_values_so_max_count_does_not_trip():
    shapes = SHAPES.replace("sh:disjoint ex:allergicTo", "sh:maxCount 1")
    data = DATA + "ex:Ann ex:pet ex:Rex ."
    assert values(shapes, data, focus=EX.Ann).values == (EX.Happy, EX.Rex, EX.Tom)


def test_the_callers_data_is_not_changed():
    data = g(DATA + "ex:Ann ex:pet ex:Rex .")
    before = set(data.triples((None, None, None)))
    candidate_values(EX.PetShape, shapes_graph=g(SHAPES), data_graph=data, focus=EX.Ann)
    assert set(data.triples((None, None, None))) == before


def test_subclass_triples_of_the_shapes_graph_are_read_only_on_request():
    shapes = SHAPES + "ex:Dog rdfs:subClassOf ex:Animal ."
    data = DATA.replace("ex:Dog rdfs:subClassOf ex:Animal .", "")
    assert values(shapes, data).values == (EX.Happy, EX.Tom)
    assert values(shapes, data, subclass_of_in_shapes_graph=True).values == (EX.Happy, EX.Rex, EX.Tom)


def test_sh_in_is_a_closed_list_in_a_stable_order():
    found = values("ex:P sh:path ex:p ; sh:in ( ex:b ex:a 2 1 ) .", "", EX.P)
    assert found.kind == "list" and found.closed and found.entry == ()
    assert found.values == (EX.a, EX.b, literal("1", XSD.integer), literal("2", XSD.integer))


def test_sh_in_is_intersected_with_sh_class():
    found = values("ex:P sh:path ex:p ; sh:in ( ex:Rex ex:Fern ex:Tom ) ; sh:class ex:Animal .", DATA, EX.P)
    assert found.kind == "list" and found.values == (EX.Rex, EX.Tom)


def test_has_value_is_a_closed_list_of_that_value():
    found = values("ex:P sh:path ex:p ; sh:hasValue ex:a .", "", EX.P)
    assert found == Candidates("list", (EX.a,), True, ())


def test_or_of_two_classes_is_the_union():
    shapes = "ex:P sh:path ex:p ; sh:or ( [ sh:class ex:Dog ] [ sh:class ex:Plant ] ) ."
    assert values(shapes, DATA, EX.P).values == (EX.Fern, EX.Rex)


def test_or_of_a_list_and_a_class_is_the_union_and_not_closed():
    shapes = "ex:P sh:path ex:p ; sh:or ( [ sh:in ( ex:z ) ] [ sh:class ex:Plant ] ) ."
    found = values(shapes, DATA, EX.P)
    assert found.values == (EX.Fern, EX.z) and found.kind == "instances" and not found.closed


def test_or_with_an_open_alternative_is_open_with_the_entries_of_the_alternatives():
    shapes = "ex:P sh:path ex:p ; sh:or ( [ sh:class ex:Dog ] [ sh:datatype xsd:string ] [ sh:datatype xsd:integer ] ) ."
    assert values(shapes, DATA, EX.P) == Candidates("open", (), False, (XSD.integer, XSD.string))


def test_a_datatype_only_is_open_with_that_entry():
    assert values("ex:P sh:path ex:p ; sh:datatype xsd:date .", "", EX.P) == Candidates("open", (), False, (XSD.date,))


def test_a_node_kind_only_is_open_with_that_entry():
    assert values("ex:P sh:path ex:p ; sh:nodeKind sh:IRI .", "", EX.P) == Candidates("open", (), False, (SH.IRI,))


def test_a_datatype_wins_over_a_node_kind_for_the_entry():
    found = values("ex:P sh:path ex:p ; sh:datatype xsd:date ; sh:nodeKind sh:Literal .", "", EX.P)
    assert found.entry == (XSD.date,)


def test_root_class_offers_the_root_and_its_subclasses_not_instances():
    found = values("ex:P sh:path ex:p ; sh:rootClass ex:Animal .", DATA, EX.P)
    assert found.kind == "instances" and found.values == (EX.Animal, EX.Cat, EX.Dog)


def test_literal_lists_are_tried_against_the_datatype():
    shapes = "ex:P sh:path ex:p ; sh:in ( 1 2 \"x\" ) ; sh:datatype xsd:integer ."
    found = values(shapes, "", EX.P, focus=EX.Ann)
    assert found.values == (literal("1", XSD.integer), literal("2", XSD.integer))
    assert len(values(shapes, "", EX.P).values) == 3


def test_open_candidates_are_not_tried():
    assert values("ex:P sh:path ex:p ; sh:datatype xsd:date .", "", EX.P, focus=EX.Ann).kind == "open"


def test_without_a_focus_the_candidates_are_unchecked_and_with_one_they_are_tried():
    unchecked = values(SHAPES, DATA_BOB, focus=None)
    assert not unchecked.checked and EX.Bob in unchecked.values
    checked = values(SHAPES, DATA_BOB, focus=EX.Ann)
    assert checked.checked and EX.Bob not in checked.values and EX.Rex in checked.values


def test_only_valid_is_an_unknown_argument_of_the_function_and_the_method():
    with pytest.raises(TypeError):
        values(SHAPES, only_valid=True, focus=EX.Ann)
    with pytest.raises(TypeError):
        StarShacl(g(SHAPES)).candidate_values(EX.PetShape, data_graph=g(DATA), only_valid=True)


@pytest.mark.parametrize("suggestions", [True, False])
def test_the_method_ignores_the_processors_suggestions(suggestions):
    processor = StarShacl(g(SHAPES), suggestions=suggestions)
    found = processor.candidate_values(EX.PetShape, data_graph=g(DATA), focus=EX.Ann)
    assert found.checked and found.values == (EX.Happy, EX.Rex)
    assert not processor.candidate_values(EX.PetShape, data_graph=g(DATA)).checked


def test_a_focus_on_a_node_with_a_value_at_max_count_still_offers_the_replacement():
    shapes = SHAPES.replace("sh:disjoint ex:allergicTo", "sh:maxCount 1")
    found = StarShacl(g(shapes)).candidate_values(EX.PetShape, data_graph=g(DATA + "ex:Ann ex:pet ex:Rex ."), focus=EX.Ann)
    assert found.checked and found.values == (EX.Happy, EX.Rex, EX.Tom)


def test_a_node_that_is_not_a_property_shape_is_a_value_error():
    with pytest.raises(ValueError, match="property_shape"):
        values(SHAPES, shape=EX.PersonShape)
    with pytest.raises(ValueError, match="property_shape"):
        values(SHAPES, shape=EX.Missing)


def test_an_rdflib_graph_is_refused():
    rdflib = pytest.importorskip("rdflib")
    with pytest.raises(TypeError, match="from_rdflib"):
        candidate_values(EX.PetShape, shapes_graph=rdflib.Graph(), data_graph=g(DATA))


def test_the_method_form_matches_the_function_and_uses_the_constructor_default():
    shapes = g(SHAPES + "ex:Dog rdfs:subClassOf ex:Animal .")
    data = g(DATA.replace("ex:Dog rdfs:subClassOf ex:Animal .", ""))
    assert StarShacl(source=shapes).candidate_values(EX.PetShape, data_graph=data) == candidate_values(EX.PetShape, shapes_graph=shapes, data_graph=data)
    on = StarShacl(source=shapes, subclass_of_in_shapes_graph=True)
    assert on.candidate_values(EX.PetShape, data_graph=data) == candidate_values(EX.PetShape, shapes_graph=shapes, data_graph=data, subclass_of_in_shapes_graph=True)
    assert EX.Rex in on.candidate_values(EX.PetShape, data_graph=data).values
    on.subclass_of_in_shapes_graph = False
    assert EX.Rex not in on.candidate_values(EX.PetShape, data_graph=data).values
    on.subclass_of_in_shapes_graph = True
    on.suggestions = True  # with a node, a form's candidates are tried on it
    assert on.candidate_values(EX.PetShape, focus=EX.Ann, data_graph=data).values == (EX.Happy, EX.Rex)
