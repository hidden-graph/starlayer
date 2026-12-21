"""Test helpers for ``select_widgets`` and ``explain_widgets``, which answer one field per path.

The library names a field by a ``node_shape`` with a ``path`` or a ``property_shape`` of it. Many fixtures here are one property shape written on its own,
so the wrappers below find the node shape that has it (or give it one) and then call the library, which keeps those tests about the widget and not the setup.
"""

from starlayer.shacl.engine.terms import NS, SH
from starlayer.shacl.ui import widget_selection as _library
from starlayer.shacl.ui.widget_selection import EVERY_WIDGET

_NODE = NS("http://example.org/")["__node_of_a_lone_property_shape__"]


SHIFT = 100


def above_w3c(scoring_graph):
    """The catalog of a test with every ``shui:score`` raised by ``SHIFT``. The W3C widgets and their scores (0 to 30) are always in a catalog
    (decided 2026-12-16), so a test's own small scores (1, 2, 5) would no longer decide; as an application's layer does, the test's scores sit
    above the W3C's. The graph given is not changed; a group, ``None`` and a graph that is the shapes graph are left as they are."""
    from starlayer.graph import StarGraph
    from starlayer.shacl.ui.widget_selection import SHUI

    if not isinstance(scoring_graph, StarGraph):
        return scoring_graph
    shifted = scoring_graph.empty_like()  # (keeps the imports loader)
    shifted.prefixes.update(scoring_graph.prefixes)
    for s, p, o in scoring_graph.triples():
        if p == SHUI.score:
            try:
                o = type(o)(str(float(o.value) + SHIFT) if "." in o.value else str(int(o.value) + SHIFT), datatype=o.datatype)
            except (ValueError, AttributeError):
                pass  # a malformed score stays malformed
        shifted.add((s, p, o))
    return shifted


def scored_by(scoring_graph, widgets) -> tuple:
    """``widgets`` (a result's ``unimplemented`` list) without the W3C widgets the test's own catalog does not score: the W3C layer is always in the
    catalog, so a widget it scores can be unimplemented too."""
    from starlayer.shacl.ui.widget_selection import SHUI

    own = set(scoring_graph.objects(None, SHUI.widget))
    return tuple(w for w in widgets if w in own)


def _with_node(kw: dict) -> dict:
    """``kw`` with a ``node_shape`` when it names a ``property_shape`` and none: the node shape that has it, else a synthetic one added to the graph."""
    if kw.get("node_shape") is None and kw.get("property_shape") is not None:
        shapes, shape = kw["shapes_graph"], kw["property_shape"]
        owners = list(shapes.subjects(SH.property, shape))
        if not owners:
            shapes.add((_NODE, SH.property, shape))
            owners = [_NODE]
        kw = {**kw, "node_shape": owners[0]}
    shift = kw.pop("shift", True)  # shift=False: a test of a real catalog (the baseline, the shacl_shacl layer), which keeps its own scores
    if shift and kw.get("scoring_graph") is not None and kw.get("scoring_graph") is not kw.get("shapes_graph"):
        kw = {**kw, "scoring_graph": above_w3c(kw["scoring_graph"])}
    return kw


def select_widgets(**kw):
    return _library.select_widgets(**_with_node(kw))


def explain_widgets(**kw):
    return _library.explain_widgets(**_with_node(kw))


def without_value(widgets):
    """``{property_shape: widget}`` from the ``default_widget`` of each field, by the field's first property shape (the result itself is keyed by path)."""
    return {row.property_shapes[0]: row.default_widget for row in widgets.values()}


def select_widget(*, property_shape, value_node=None, data_graph=None, shapes_graph, scoring_graph=None, role, implemented=EVERY_WIDGET, shift=True, **extra):
    """The widget of one property shape for one value (the field's ``default_widget`` without one): what ``select_widgets`` gives for it."""
    row = select_widgets(
        property_shape=property_shape, value_node=value_node, data_graph=data_graph, shapes_graph=shapes_graph,
        scoring_graph=scoring_graph, role=role, implemented=implemented, shift=shift, **extra,
    )[property_shape]
    return row.value_widgets.get(value_node, row.default_widget) if value_node is not None else row.default_widget
