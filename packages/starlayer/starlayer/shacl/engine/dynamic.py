"""Dynamic SHACL (SHACL 1.2 Node Expressions, section 8): a constraint parameter computed by a node expression.

A parameter value that is a blank node with properties and no ``rdf:first`` is a node expression. It is found when the constraints of a shape
are collected (``constraints_of`` calls ``mark``), so a shape with no such value keeps a plain ``dict`` of parameters and takes the path it always
took: one ``type(...) is Dynamic`` test per constraint and focus node, no evaluation. A constraint that has one is a ``Dynamic``: for each focus node the
expression is evaluated, with an empty scope, against the data graph; the computed values replace it in a ``Resolved`` copy that the component reads
as it reads any parameters, and the component's own parameter check (``ComponentSpec.check``) runs on that copy.

Parameters in ``SCALAR`` take exactly one computed node (none or several is an ``ExecutionError`` kind ``"expression"``). Parameters in ``LISTED`` take a list,
and the output nodes of the expression are its members, in order (none is the empty list): the component gets them as a ``ComputedList`` where it would get
the head of an ``rdf:List``.
"""

from __future__ import annotations

from typing import Any

from starlayer.errors import ExecutionError
from starlayer.shacl.engine.components.core_value import is_expression_value
from starlayer.shacl.engine.expressions import evaluate_expression
from starlayer.shacl.engine.plan import SH
from starlayer.shacl.engine.terms import text

SCALAR = frozenset(
    {
        SH.minCount,
        SH.maxCount,
        SH.minLength,
        SH.maxLength,
        SH.minExclusive,
        SH.minInclusive,
        SH.maxExclusive,
        SH.maxInclusive,
        SH.hasValue,
        SH.pattern,
        SH.flags,
    }
)


LISTED = frozenset({SH.languageIn})


class ComputedList(tuple):
    """The members a node expression computed for a list parameter, standing where the head of its ``rdf:List`` would (hashable, so a per-value cache keys on it)."""

    __slots__ = ()


class Resolved(dict):
    """The parameters of a constraint at one focus node, with each node expression replaced by the nodes it computed."""

    __slots__ = ("computed",)  # ((parameter, values), ...) of the parameters that were expressions

    def __init__(self, *args: Any, computed: tuple = ()) -> None:
        super().__init__(*args)
        self.computed = computed


class Dynamic(dict):
    """The parameters of a constraint, some of which are node expressions to be computed at each focus node."""

    __slots__ = ()

    def resolve(self, ctx: Any, spec: Any, shape: Any, focus: Any) -> Resolved:
        """The parameters at ``focus``. A computed value is checked as the parameter's own syntax rules check a written one."""
        out, computed = Resolved(), []
        for pred, values in self.items():
            if pred in LISTED:
                members = [ComputedList(evaluate_expression(ctx, v, focus)) if is_expression_value(ctx.shapes, v) else v for v in values]
                out[pred] = tuple(members)
                computed.extend((pred, (m,)) for m in members if type(m) is ComputedList)
                continue
            if pred not in SCALAR:
                out[pred] = values
                continue
            computed_values: list[Any] = []
            for value in values:
                if not is_expression_value(ctx.shapes, value):
                    computed_values.append(value)
                    continue
                nodes = evaluate_expression(ctx, value, focus)
                if len(nodes) != 1:
                    raise ExecutionError(
                        f"{text(shape.node)}: the node expression of {text(pred)} gave {len(nodes)} nodes at {text(focus)}, a scalar parameter needs exactly one",
                        kind="expression",
                    )
                computed_values.append(nodes[0])
            out[pred] = tuple(computed_values)
            if computed_values != list(values):
                computed.append((pred, out[pred]))
        out.computed = tuple(computed)
        if spec.check is not None:
            spec.check(ctx.shapes, shape, out)
        return out


def mark(shapes: Any, present: dict) -> dict:
    """``present`` as a ``Dynamic`` when a value of a scalar parameter is a node expression, else unchanged."""
    for pred in present.keys() & (SCALAR | LISTED):
        for value in present[pred]:
            if is_expression_value(shapes, value):
                return Dynamic(present)
    return present
