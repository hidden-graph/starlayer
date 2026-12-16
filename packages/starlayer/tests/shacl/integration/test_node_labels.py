"""``node_label`` / ``node_labels``: the label of a node with no form open, by the rules the forms use for a value; and the path text of a field, which names a namespace
the shapes graph has no prefix for with the data graph's prefix."""

import pytest

from starlayer.graph import StarLayerGraph
from starlayer.shacl import SH, build_form, node_label, node_labels, select_widgets

PREFIXES = """@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix skos: <http://www.w3.org/2004/02/skos/core#> ."""
EX = "http://example.org/"


def graph(body: str, prefixes: str = PREFIXES) -> StarLayerGraph:
    return StarLayerGraph().parse(format="turtle", data=prefixes + "\n" + body)


DATA = graph(
    """ex:ada rdfs:label "Ada"@en, "Adaï"@fr, "Ada plain" . ex:bob a ex:Person ; ex:nick "Bobby" . ex:cy a ex:Person . ex:plain ex:p 1 .
    ex:box ex:holds [ ex:city "London" ] ."""
)
SHAPES = graph(
    """ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:nick ; shui:propertyRole shui:LabelRole ] .
    ex:NamedShape a sh:NodeShape ; sh:name "Named shape" ; rdfs:label "Label of the shape" ."""
)


def text(literal) -> str:
    return literal.value


def test_a_node_is_labelled_by_the_value_node_label_rules_of_the_draft():
    found = node_labels(SHAPES, [EX + "ada", EX + "bob", EX + "cy", EX + "plain"], DATA)
    assert text(found[EX + "ada"]) == "Ada", "the first language of the list: English"
    assert text(found[EX + "bob"]) == "Bobby", "the shui:LabelRole property shape of the shape that targets it"
    assert text(found[EX + "cy"]) == "cy", "targeted, but the role's path has no value: the local name"
    assert text(found[EX + "plain"]) == "plain"


def test_languages_and_the_label_preference_are_the_calls_as_in_build_form():
    assert node_label(SHAPES, EX + "ada", DATA, languages=["fr"]).language == "fr"
    assert text(node_label(SHAPES, EX + "ada", DATA, languages=[""])) == "Ada plain"
    assert text(node_label(SHAPES, EX + "NamedShape")) == "Label of the shape", "rdfs:label by default for a value"
    assert text(node_label(SHAPES, EX + "NamedShape", label_preference=[SH.name])) == "Named shape"


def test_the_configuration_of_the_shapes_graph_is_read_as_the_form_reads_it():
    configured = graph(
        """ex:Config a shui:Configuration ; shui:labelPreference ( sh:name rdfs:label ) . ex:NamedShape sh:name "Named shape" ; rdfs:label "Label of the shape" ."""
    )
    assert text(node_label(configured, EX + "NamedShape")) == "Named shape"


def test_a_node_may_be_given_as_text_in_any_of_the_three_ways():
    found = node_labels(SHAPES, [EX + "ada", "<" + EX + "ada>", "ex:ada"], DATA)
    assert {text(v) for v in found.values()} == {"Ada"}


def test_a_blank_node_is_its_contents_and_a_literal_is_itself():
    from starlayer.shacl.engine.terms import Literal

    holder = next(iter(DATA.objects(__import__("pyoxigraph").NamedNode(EX + "box"), __import__("pyoxigraph").NamedNode(EX + "holds"))))
    assert "London" in text(node_label(SHAPES, holder, DATA))
    assert text(node_label(SHAPES, Literal("plain words"), DATA)) == "plain words"


def test_the_label_is_the_one_the_form_gives_the_node_and_its_values():
    forms = graph("""ex:BobForm a sh:NodeShape ; sh:property [ sh:path ex:friend ] .""")
    data = graph("""ex:bob ex:friend ex:ada . ex:ada rdfs:label "Ada"@en . ex:bob rdfs:label "Bob" .""")
    loaded = build_form(node_shape=EX + "BobForm", shapes_graph=forms, data_graph=data).load_data(EX + "bob")
    value = next(v for f in loaded.fields if f.path_term is not None for v in f.values if v.term == __import__("pyoxigraph").NamedNode(EX + "ada"))
    assert node_label(forms, EX + "ada", data) == value.label
    assert node_label(forms, EX + "bob", data) == loaded.label


# ---- the path text of a field --------------------------------------------------------------------------------------------------------


NO_PREFIX = "@prefix sh: <http://www.w3.org/ns/shacl#> ."
FORM_SHAPES = graph("<http://example.org/S> a sh:NodeShape ; sh:property [ sh:path <http://example.org/name> ; sh:minCount 1 ] .", NO_PREFIX)
FORM_DATA = graph('ex:a ex:name "A" .')


def test_a_path_the_shapes_graph_has_no_prefix_for_takes_the_data_graphs():
    with_data = build_form(node_shape=EX + "S", shapes_graph=FORM_SHAPES, data_graph=FORM_DATA)
    assert [f.path for f in with_data.fields] == ["ex:name"]
    without = build_form(node_shape=EX + "S", shapes_graph=FORM_SHAPES)
    assert [f.path for f in without.fields] == ["<http://example.org/name>"], "no data graph: the shapes graph's prefixes alone"


def test_a_field_path_text_still_finds_the_field_and_the_widgets_of_select_widgets():
    form = build_form(node_shape=EX + "S", shapes_graph=FORM_SHAPES, data_graph=FORM_DATA)
    text_of_path = form.fields[0].path
    assert form.field(text_of_path) is form.fields[0]
    node_shape = __import__("pyoxigraph").NamedNode(EX + "S")
    chosen = select_widgets(node_shape=node_shape, path=text_of_path, shapes_graph=FORM_SHAPES, data_graph=FORM_DATA, role="editor")
    assert [field.path for field in chosen.values()] == [text_of_path], "the same text in the form and in the widgets, which is what the guide says"
    assert [f.path for f in select_widgets(node_shape=node_shape, shapes_graph=FORM_SHAPES, role="editor").values()] == ["<http://example.org/name>"]


# ---- a shape named by the label role of the companion graph (GitHub issue #12) ----------------------------------------------------------


SHAPE_NODES = graph(
    """ex:Person a sh:NodeShape ; sh:name "Person" . ex:Thing a sh:NodeShape ; rdfs:label "Thing" . ex:Nameless a sh:NodeShape .
    ex:Both a sh:NodeShape ; sh:name "Name wins" ; rdfs:label "Label loses" ."""
)
SHAPE_KEYS = [EX + "Person", EX + "Thing", EX + "Nameless", EX + "Both"]


def test_a_shape_is_named_by_its_sh_name_else_its_rdfs_label_through_the_role_of_the_companion_graph():
    from starlayer import starontology

    merged = SHAPE_NODES + starontology.get_ontology_graph("shacl_shacl_ui")
    found = node_labels(merged, SHAPE_KEYS, merged)
    assert [text(found[key]) for key in SHAPE_KEYS] == ["Person", "Thing", "nameless", "Name wins"], "no configuration and no label_preference: the role decides"
    without = node_labels(SHAPE_NODES, SHAPE_KEYS, SHAPE_NODES)
    assert text(without[EX + "Person"]) == "person" and text(without[EX + "Both"]) == "Label loses", "without the companion graph a value is named by rdfs:label alone"


def test_the_label_preference_names_a_shape_with_no_role_at_all():
    found = node_labels(SHAPE_NODES, SHAPE_KEYS, SHAPE_NODES, label_preference=[SH.name, "http://www.w3.org/2000/01/rdf-schema#label"])
    assert [text(found[key]) for key in SHAPE_KEYS] == ["Person", "Thing", "nameless", "Name wins"]
