"""The widgets the SHACL-for-SHACL forms (shacl_shacl_ui) get with the scoring layer for editing SHACL (shacl_shacl_ui_scores) on the baseline.
The W3C accept matchers apply to every layer (EnumSelectEditor needs sh:in on the field's shape, InstancesSelectEditor needs sh:class), so the fields
they turn down (sh:severity, sh:class, sh:rootClass, sh:datatype, sh:ignoredProperties) get CUSTOM editors of the layer (stsh:), and an application
that does not implement those falls back to the W3C pick (see docs/working/widget-scores-w3c-vs-baseline.md)."""

import pytest
from starlayer import starontology
from starlayer.graph import StarGraph
from starlayer.shacl.ui.widget_selection import select_widgets
from tests.support.terms import NamedNode

STSH = "https://github.com/hidden-graph/starlayer/ns/shacl#"
SH = "http://www.w3.org/ns/shacl#"
SHUI = "http://www.w3.org/ns/shacl-ui/"


@pytest.fixture(scope="module")
def shapes() -> StarGraph:
    merged = StarGraph()
    for name in ("shacl_shacl_ui", "shacl_shacl"):
        for triple in starontology.get_ontology_graph(name):
            merged.add(triple)
    return merged


@pytest.fixture(scope="module")
def catalog() -> list:
    return [starontology.get_ontology_graph("shacl_ui_baseline"), starontology.get_ontology_graph("shacl_shacl_ui_scores")]


def pick(shapes, catalog, form: str, predicate: str, role: str = "editor", **kwargs) -> str | None:
    result = select_widgets(node_shape=NamedNode(STSH + form), shapes_graph=shapes, scoring_graph=catalog, role=role, **kwargs)
    (field,) = (f for f in result.values() if str(f.path).strip("<>") == predicate)
    return field.default_widget.value.removeprefix(STSH).removeprefix(SHUI) if field.default_widget is not None else None


@pytest.mark.parametrize(
    ("form", "predicate", "widget"),
    [
        # a field whose shape has a W3C accept matcher's condition: the layer's choice stands
        ("PropertyShapeForm", SH + "group", "InstancesSelectEditor"),  # sh:class sh:PropertyGroup on the form field (was AutoCompleteEditor, the W3C's 10)
        ("ParameterForm", SH + "group", "InstancesSelectEditor"),
        ("NodeShapeForm", SH + "nodeKind", "EnumSelectEditor"),  # sh:in on the form field
        ("PropertyShapeForm", SH + "nodeKind", "EnumSelectEditor"),
        ("PropertyShapeForm", SH + "minCount", "NumberFieldEditor"),
        ("PropertyShapeForm", SH + "singleLine", "BooleanEditor"),
        ("PropertyShapeForm", SH + "name", "TextFieldWithLangEditor"),
        ("PropertyShapeForm", SH + "targetClass", "IRIEditor"),
        ("NodeShapeForm", SH + "property", "TextFieldEditor"),
        ("NodeShapeForm", SH + "closed", "BooleanEditor"),
    ],
)
def test_editor_pick(shapes, catalog, form, predicate, widget):
    assert pick(shapes, catalog, form, predicate) == widget


# The custom editors of the layer (stsh:), for the fields the W3C accept matchers turn down (no sh:in / sh:class on the form field, or a list value).
# (form, predicate, custom widget, the W3C pick an application gets when it does not implement the custom widgets)
CUSTOM = [
    ("NodeShapeForm", SH + "severity", "SeverityEditor", "IRIEditor"),
    ("PropertyShapeForm", SH + "severity", "SeverityEditor", "IRIEditor"),
    ("SPARQLConstraintForm", SH + "severity", "SeverityEditor", "IRIEditor"),
    ("NodeShapeForm", SH + "class", "ClassPickerEditor", "IRIEditor"),
    ("PropertyShapeForm", SH + "class", "ClassPickerEditor", "IRIEditor"),
    ("ParameterForm", SH + "class", "ClassPickerEditor", "IRIEditor"),
    ("NodeShapeForm", SH + "rootClass", "ClassPickerEditor", "IRIEditor"),
    ("PropertyShapeForm", SH + "rootClass", "ClassPickerEditor", "IRIEditor"),
    ("NodeShapeForm", SH + "datatype", "DatatypePickerEditor", "IRIEditor"),
    ("ParameterForm", SH + "datatype", "DatatypePickerEditor", "IRIEditor"),
    ("PropertyShapeForm", SH + "datatype", "DatatypePickerEditor", "IRIEditor"),
    ("NodeShapeForm", SH + "ignoredProperties", "PropertyListEditor", "TextFieldEditor"),
]
CUSTOM_WIDGETS = [STSH + w for w in ("SeverityEditor", "ClassPickerEditor", "DatatypePickerEditor", "PropertyListEditor")]


RDF_TYPE = NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")


def w3c_widgets() -> list[str]:
    """Every widget of the W3C layer (typed as a shui editor or viewer): what an application that implements only the W3C widgets lists."""
    graph = starontology.get_ontology_graph("shacl_ui_widgets")
    kinds = [NamedNode(SHUI + k) for k in ("SingleEditor", "SingleViewer", "MultiEditor", "MultiViewer", "Editor", "Viewer")]
    return sorted({s.value for kind in kinds for s in graph.subjects(RDF_TYPE, kind)})


@pytest.mark.parametrize(("form", "predicate", "custom", "fallback"), CUSTOM)
def test_custom_editor_is_picked_when_implemented(shapes, catalog, form, predicate, custom, fallback):
    assert pick(shapes, catalog, form, predicate) == custom  # the default, implemented=EVERY_WIDGET: the catalog's widgets, the custom ones too
    assert pick(shapes, catalog, form, predicate, implemented=[*w3c_widgets(), *CUSTOM_WIDGETS]) == custom


@pytest.mark.parametrize(("form", "predicate", "custom", "fallback"), CUSTOM)
def test_w3c_pick_when_the_custom_editors_are_not_implemented(shapes, catalog, form, predicate, custom, fallback):
    assert pick(shapes, catalog, form, predicate, implemented=w3c_widgets()) == fallback


def test_the_custom_editors_are_typed_editors_with_a_comment(catalog):
    layer = catalog[1]
    for widget in CUSTOM_WIDGETS:
        node = NamedNode(widget)
        assert (node, RDF_TYPE, NamedNode(SHUI + "SingleEditor")) in layer
        assert any(True for _ in layer.objects(node, NamedNode("http://www.w3.org/2000/01/rdf-schema#comment")))
        assert not any(True for _ in layer.subjects(NamedNode(SHUI + "widget"), node) if (_, RDF_TYPE, NamedNode(SHUI + "WidgetAcceptMatcher")) in layer)


def test_a_viewer_is_not_changed_by_the_layer(shapes, catalog):
    assert pick(shapes, catalog, "PropertyShapeForm", SH + "group", "viewer") == pick(shapes, [catalog[0]], "PropertyShapeForm", SH + "group", "viewer")
