"""The widgets the SHACL-for-SHACL forms (shacl_shacl_ui) get with the scoring layer for editing SHACL (shacl_shacl_ui_scores) on the baseline,
now that the W3C widget scores and their accept matchers are always in the catalog: EnumSelectEditor needs sh:in on the field's shape and
InstancesSelectEditor needs sh:class, so a field whose form shape has neither gets the W3C's pick (see docs/working/widget-scores-w3c-vs-baseline.md)."""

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


def pick(shapes, catalog, form: str, predicate: str, role: str = "editor") -> str | None:
    result = select_widgets(node_shape=NamedNode(STSH + form), shapes_graph=shapes, scoring_graph=catalog, role=role)
    (field,) = (f for f in result.values() if str(f.path).strip("<>") == predicate)
    return field.default_widget.value.removeprefix(SHUI) if field.default_widget is not None else None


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
        # no sh:in / sh:class on the form field, so the W3C accept matcher turns the layer's choice down: the W3C's rule applies
        ("NodeShapeForm", SH + "severity", "IRIEditor"),  # EnumSelectEditor before the W3C scores were always in the catalog
        ("PropertyShapeForm", SH + "severity", "IRIEditor"),
        ("PropertyShapeForm", SH + "class", "IRIEditor"),  # InstancesSelectEditor before
        ("PropertyShapeForm", SH + "datatype", "IRIEditor"),
        ("PropertyShapeForm", SH + "rootClass", "IRIEditor"),
        ("NodeShapeForm", SH + "ignoredProperties", "TextFieldEditor"),
    ],
)
def test_editor_pick(shapes, catalog, form, predicate, widget):
    assert pick(shapes, catalog, form, predicate) == widget


def test_a_viewer_is_not_changed_by_the_layer(shapes, catalog):
    assert pick(shapes, catalog, "PropertyShapeForm", SH + "group", "viewer") == pick(shapes, [catalog[0]], "PropertyShapeForm", SH + "group", "viewer")
