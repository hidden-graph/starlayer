"""``build_form(entailment=)``: the form views the entailed graph (the closure of the data graph is computed at build time and read as ``inferred_graph`` is); editing stays on the stored data."""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from starlayer.shacl import StarShaclProcessor, build_form
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
RDF_TYPE = NS("http://www.w3.org/1999/02/22-rdf-syntax-ns#").type
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    "@prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix stsh: <https://github.com/hidden-graph/starlayer/ns/shacl#> . "
    "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
)
RDFS = ENTAILMENT.RDFS


def g(turtle: str, **kw) -> StarGraph:
    return StarGraph(**kw).parse(data=PFX + turtle, format="turtle")


SHAPES = """
ex:S a sh:NodeShape ; sh:property ex:Label, ex:Kind, ex:Special, ex:Full .
ex:Label sh:path ex:label .
ex:Kind sh:path rdf:type .
ex:Special sh:path ex:special ; stsh:formOnlyFor ex:T .
ex:Full sh:path ex:full ; sh:values [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ex:label ] .
"""
DATA = """
ex:name rdfs:subPropertyOf ex:label . ex:Sub rdfs:subClassOf ex:T .
ex:x a ex:Sub ; ex:name "Al" ; ex:label "Stored" .
"""


def form(entailment=None, data=DATA, **options):
    return build_form(node_shape=EX.S, shapes_graph=g(SHAPES), data_graph=g(data), entailment=entailment, **options)


def seen(f, path):
    return [(getattr(v.term, "value", None), v.source, v.editable, v.reason) for v in f.data.field(path).values]


def test_an_entailed_value_is_inferred_and_read_only_and_a_stored_one_stays_editable():
    f = form(RDFS)
    f.load_data(EX.x)
    assert seen(f, EX.label) == [("Stored", "stored", True, None), ("Al", "inferred", False, "inferred")]
    kinds = {v.term: (v.source, v.editable) for v in f.data.field(RDF_TYPE).values}
    assert kinds[EX.Sub] == ("stored", True)
    assert kinds[EX.T] == ("inferred", False)  # entailed by rdfs:subClassOf, not stored


def test_an_entailed_type_selects_a_field_by_class():
    plain = form()
    plain.load_data(EX.x)
    assert plain.data.field(EX.special) is None
    entailed = form(RDFS)
    entailed.load_data(EX.x)
    assert entailed.data.field(EX.special) is not None


def test_sh_values_is_computed_over_the_closure():
    plain = form()
    plain.load_data(EX.x)
    assert {v.term.value for v in plain.data.field(EX.full).values} == {"Stored"}
    entailed = form(RDFS)
    entailed.load_data(EX.x)
    assert {v.term.value for v in entailed.data.field(EX.full).values} == {"Stored", "Al"}


def test_edits_write_the_stored_data_and_never_an_entailed_triple():
    data = g(DATA)
    f = build_form(node_shape=EX.S, shapes_graph=g(SHAPES), data_graph=data, entailment=RDFS)
    f.load_data(EX.x)
    field = f.data.field(EX.label)
    with pytest.raises(ValueError):
        field.remove_value("Al")  # the entailed value is not editable
    field.add_value("New")
    f.save(check="none")
    stored = {o.value for _s, _p, o in data.triples((EX.x, EX.label, None))}
    assert stored == {"Stored", "New"}
    assert (EX.x, RDF_TYPE, EX.T) not in set(data.triples((EX.x, RDF_TYPE, None)))


def test_the_processor_entailment_applies_to_forms_and_none_switches_it_off():
    proc = StarShaclProcessor(shacl_graph=g(SHAPES), entailment=RDFS)
    on = proc.build_form(EX.S, data_graph=g(DATA))
    on.load_data(EX.x)
    assert on.data.field(EX.special) is not None
    proc.entailment = None
    off = proc.build_form(EX.S, data_graph=g(DATA))
    off.load_data(EX.x)
    assert off.data.field(EX.special) is None
    proc.entailment = RDFS
    again = proc.build_form(EX.S, data_graph=g(DATA))
    again.load_data(EX.x)
    assert again.data.field(EX.special) is not None
    bare = StarShaclProcessor(shacl_graph=g(SHAPES)).build_form(EX.S, data_graph=g(DATA))
    bare.load_data(EX.x)
    assert bare.data.field(EX.special) is None


def test_an_explicit_inferred_graph_is_merged_with_the_closure():
    f = form(RDFS, inferred_graph=g('ex:x ex:label "Given" .'))
    f.load_data(EX.x)
    assert {v.term.value for v in f.data.field(EX.label).values if v.source == "inferred"} == {"Al", "Given"}


def test_load_data_on_another_data_graph_does_not_compute_a_closure_for_it():
    f = form(RDFS)
    f.load_data(EX.y, data_graph=g('ex:y a ex:Other ; ex:name "Bo" .'))
    assert seen(f, EX.label) == []  # no closure is computed for the graph load_data was given
    assert f.data.field(EX.special) is None


def test_a_shorthand_regime_and_a_star_entailment_with_an_ontology_graph():
    data = "ex:x a ex:Sub ."
    onto = g("ex:Sub rdfs:subClassOf ex:T .")
    shorthand = form(RDFS, data=data)
    shorthand.load_data(EX.x)
    assert shorthand.data.field(EX.special) is None  # the ontology is not in the data
    with_onto = form(StarEntailment(RDFS, ont_graph=onto), data=data)
    with_onto.load_data(EX.x)
    assert with_onto.data.field(EX.special) is not None
    listed = form([RDFS], data=DATA)
    listed.load_data(EX.x)
    assert listed.data.field(EX.special) is not None


def test_an_unresolved_import_raises_from_build_form_only_for_a_graph_that_follows_its_imports():
    data = "ex:o a owl:Ontology ; owl:imports ex:missing . ex:x a ex:Sub ."
    with pytest.raises(ExecutionError) as caught:
        build_form(node_shape=EX.S, shapes_graph=g(SHAPES), data_graph=g(data, follow_imports=True), entailment=StarEntailment(RDFS))
    assert caught.value.kind == "import"
    form(StarEntailment(RDFS), data=data).load_data(EX.x)  # not followed: nothing is read, nothing is raised
    form(None, data=data)


def test_with_nothing_entailed_the_form_is_the_same_with_and_without_the_regime():
    data = 'ex:x ex:label "A" . ex:x ex:special "s" .'
    shapes = SHAPES.replace("stsh:formOnlyFor ex:T", "").replace("ex:Label, ex:Kind,", "ex:Label,")  # RDFS entails rdfs:Resource as a type of everything

    def dump(entailment):
        f = build_form(node_shape=EX.S, shapes_graph=g(shapes), data_graph=g(data), entailment=entailment)
        f.load_data(EX.x)
        return f.to_json()

    assert dump(RDFS) == dump(None)
