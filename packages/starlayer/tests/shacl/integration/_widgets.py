"""Test helpers for ``select_widgets`` and ``explain_widgets``, which answer one field per path.

The library names a field by a ``node_shape`` with a ``path`` or a ``property_shape`` of it. Many fixtures here are one property shape written on its own,
so the wrappers below find the node shape that has it (or give it one) and then call the library, which keeps those tests about the widget and not the setup.
"""

from starlayer.shacl.engine.terms import SH, NS
from starlayer.shacl.ui import widget_selection as _library
from starlayer.shacl.ui.widget_selection import EVERY_WIDGET

_NODE = NS("http://example.org/")["__node_of_a_lone_property_shape__"]


def _with_node(kw: dict) -> dict:
    """``kw`` with a ``node_shape`` when it names a ``property_shape`` and none: the node shape that has it, else a synthetic one added to the graph."""
    if kw.get("node_shape") is None and kw.get("property_shape") is not None:
        shapes, shape = kw["shapes_graph"], kw["property_shape"]
        owners = list(shapes.subjects(SH.property, shape))
        if not owners:
            shapes.add((_NODE, SH.property, shape))
            owners = [_NODE]
        kw = {**kw, "node_shape": owners[0]}
    return kw


def select_widgets(**kw):
    return _library.select_widgets(**_with_node(kw))


def explain_widgets(**kw):
    return _library.explain_widgets(**_with_node(kw))


def without_value(widgets):
    """``{property_shape: widget}`` from the ``default_widget`` of each field, by the field's first property shape (the result itself is keyed by path)."""
    return {row.property_shapes[0]: row.default_widget for row in widgets.values()}


def select_widget(*, property_shape, value_node=None, data_graph=None, shapes_graph, scoring_graph=None, role, implemented=EVERY_WIDGET):
    """The widget of one property shape for one value (the field's ``default_widget`` without one): what ``select_widgets`` gives for it."""
    row = select_widgets(
        property_shape=property_shape, value_node=value_node, data_graph=data_graph, shapes_graph=shapes_graph,
        scoring_graph=scoring_graph, role=role, implemented=implemented,
    )[property_shape]
    return row.value_widgets.get(value_node, row.default_widget) if value_node is not None else row.default_widget
