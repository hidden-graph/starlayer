"""Test helper: the widget of each property when it does not depend on a value (``select_widgets`` answers ``{property: {value: widget}}``)."""

from starlayer.shacl.ui.widget_selection import ANY_VALUE


def any_value(widgets):
    """``{property_shape: widget}`` from the ``ANY_VALUE`` entry of each property."""
    return {prop: by_value[ANY_VALUE] for prop, by_value in widgets.items()}
