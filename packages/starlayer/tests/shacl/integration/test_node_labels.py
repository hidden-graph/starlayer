"""``node_labels``: the label of a node with no form open, as the forms label a value; and the path text of a field, which names a namespace
the shapes graph has no prefix for with the data graph's prefix."""

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import SH, build_form, node_labels, select_widgets


def node_label(node, **options):
    """The label of one node: ``node_labels`` takes one node."""
    return node_labels(node, **options)[node]


PREFIXES = """@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix skos: <http://www.w3.org/2004/02/skos/core#> ."""
EX = "http://example.org/"


def graph(body: str, prefixes: str = PREFIXES) -> StarGraph:
    return StarGraph().parse(format="turtle", data=prefixes + "\n" + body)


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
    found = node_labels([EX + "ada", EX + "bob", EX + "cy", EX + "plain"], shacl_graph=SHAPES, data_graph=DATA)
    assert text(found[EX + "ada"]) == "Ada", "the first language of the list: English"
    assert text(found[EX + "bob"]) == "Bobby", "the shui:LabelRole property shape of the shape that targets it"
    assert text(found[EX + "cy"]) == "cy", "targeted, but the role's path has no value: the local name"
    assert text(found[EX + "plain"]) == "plain"


def test_languages_and_the_label_preference_are_the_calls_as_in_build_form():
    assert node_label(EX + "ada", shacl_graph=SHAPES, data_graph=DATA, languages=["fr"]).language == "fr"
    assert text(node_label(EX + "ada", shacl_graph=SHAPES, data_graph=DATA, languages=[""])) == "Ada plain"
    assert text(node_label(EX + "NamedShape", shacl_graph=SHAPES)) == "Label of the shape", "rdfs:label by default for a value"
    assert text(node_label(EX + "NamedShape", shacl_graph=SHAPES, label_preference=[SH.name])) == "Named shape"


def test_the_configuration_of_the_shapes_graph_is_read_as_the_form_reads_it():
    configured = graph(
        """ex:Config a shui:Configuration ; shui:labelPreference ( sh:name rdfs:label ) . ex:NamedShape sh:name "Named shape" ; rdfs:label "Label of the shape" ."""
    )
    assert text(node_label(EX + "NamedShape", shacl_graph=configured)) == "Named shape"


def test_a_node_may_be_given_as_text_in_any_of_the_three_ways():
    found = node_labels([EX + "ada", "<" + EX + "ada>", "ex:ada"], shacl_graph=SHAPES, data_graph=DATA)
    assert {text(v) for v in found.values()} == {"Ada"}


def test_a_blank_node_is_its_contents_and_a_literal_is_itself():
    from starlayer.shacl.engine.terms import Literal

    holder = next(iter(DATA.objects(__import__("pyoxigraph").NamedNode(EX + "box"), __import__("pyoxigraph").NamedNode(EX + "holds"))))
    assert "London" in text(node_label(holder, shacl_graph=SHAPES, data_graph=DATA))
    assert text(node_label(Literal("plain words"), shacl_graph=SHAPES, data_graph=DATA)) == "plain words"


def test_the_label_is_the_one_the_form_gives_the_node_and_its_values():
    forms = graph("""ex:BobForm a sh:NodeShape ; sh:property [ sh:path ex:friend ] .""")
    data = graph("""ex:bob ex:friend ex:ada . ex:ada rdfs:label "Ada"@en . ex:bob rdfs:label "Bob" .""")
    loaded = build_form(node_shape=EX + "BobForm", shacl_graph=forms, data_graph=data).load_data(EX + "bob")
    value = next(v for f in loaded.fields if f.path_term is not None for v in f.values if v.term == __import__("pyoxigraph").NamedNode(EX + "ada"))
    assert node_label(EX + "ada", shacl_graph=forms, data_graph=data) == value.label
    assert node_label(EX + "bob", shacl_graph=forms, data_graph=data) == loaded.label


# ---- the path text of a field --------------------------------------------------------------------------------------------------------


NO_PREFIX = "@prefix sh: <http://www.w3.org/ns/shacl#> ."
FORM_SHAPES = graph("<http://example.org/S> a sh:NodeShape ; sh:property [ sh:path <http://example.org/name> ; sh:minCount 1 ] .", NO_PREFIX)
FORM_DATA = graph('ex:a ex:name "A" .')


def test_a_path_the_shapes_graph_has_no_prefix_for_takes_the_data_graphs():
    with_data = build_form(node_shape=EX + "S", shacl_graph=FORM_SHAPES, data_graph=FORM_DATA)
    assert [f.path for f in with_data.fields] == ["ex:name"]
    without = build_form(node_shape=EX + "S", shacl_graph=FORM_SHAPES)
    assert [f.path for f in without.fields] == ["<http://example.org/name>"], "no data graph: the shapes graph's prefixes alone"


def test_a_field_path_text_still_finds_the_field_and_the_widgets_of_select_widgets():
    form = build_form(node_shape=EX + "S", shacl_graph=FORM_SHAPES, data_graph=FORM_DATA)
    text_of_path = form.fields[0].path
    assert form.field(text_of_path) is form.fields[0]
    node_shape = __import__("pyoxigraph").NamedNode(EX + "S")
    chosen = select_widgets(node_shape=node_shape, path=text_of_path, shacl_graph=FORM_SHAPES, data_graph=FORM_DATA, role="editor")
    assert [field.path for field in chosen.values()] == [text_of_path], "the same text in the form and in the widgets, which is what the guide says"
    assert [f.path for f in select_widgets(node_shape=node_shape, shacl_graph=FORM_SHAPES, role="editor").values()] == ["<http://example.org/name>"]


# ---- a shape is named by the shapes graph's shui:Configuration, not by roles of the companion graph (GitHub issue #12) -------------------


SHAPE_NODES = (
    """ex:Both a sh:NodeShape ; sh:name "Name wins" ; rdfs:label "Label wins" . ex:OnlyLabel a sh:NodeShape ; rdfs:label "Only label" .
    ex:OnlyName a sh:NodeShape ; sh:name "Only name" . ex:Neither a sh:NodeShape ."""
)
SHAPE_KEYS = [EX + "Both", EX + "OnlyLabel", EX + "OnlyName", EX + "Neither"]


def _named(extra: str = "", companion: bool = False) -> list[str]:
    from starlayer import starontology

    shapes = graph(SHAPE_NODES + extra)
    if companion:
        shapes = shapes + starontology.get_ontology_graph("shacl_shacl_ui")
    found = node_labels(SHAPE_KEYS, shacl_graph=shapes, data_graph=shapes)
    return [text(found[key]) for key in SHAPE_KEYS]


def test_the_configuration_of_the_shapes_graph_decides_between_sh_name_and_rdfs_label():
    name_first = "ex:C a shui:Configuration ; shui:labelPreference ( sh:name rdfs:label ) ."
    label_first = "ex:C a shui:Configuration ; shui:labelPreference ( rdfs:label sh:name ) ."
    assert _named(name_first) == ["Name wins", "Only label", "Only name", "neither"]
    assert _named(label_first) == ["Label wins", "Only label", "Only name", "neither"]


def test_with_the_companion_graph_and_no_configuration_the_draft_default_applies():
    """The companion graph adds no precedence: rdfs:label, then the local name; a shape with only sh:name shows its local name."""
    assert _named(companion=True) == ["Label wins", "Only label", "only name", "neither"]
    assert _named(companion=False) == _named(companion=True)


def test_the_companion_graph_does_not_override_a_configuration():
    name_first = "ex:C a shui:Configuration ; shui:labelPreference ( sh:name rdfs:label ) ."
    assert _named(name_first, companion=True) == ["Name wins", "Only label", "Only name", "neither"]
