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
from starlayer.shacl.engine.components.core_value import (
    ComputedList,
    is_expression_value,
)
from starlayer.shacl.engine.expressions import evaluate_expression
from starlayer.shacl.engine.plan import SH
from starlayer.shacl.engine.terms import RDF, BlankNode, text

_SHNEX = "http://www.w3.org/ns/shacl-node-expr#"
_SPARQL = "http://www.w3.org/ns/sparql#"
# The operators whose output depends only on the outputs of their arguments, so an expression made of them and of constants gives the same nodes at every focus node
# (the others read the data, the focus node or the scope, or are not repeatable). A SPARQL function is pure unless it is one of these.
_PURE_SHNEX = frozenset({"sum", "count", "min", "max", "concat", "distinct", "limit", "offset", "intersection", "remove", "if"})
_NOT_PURE_SPARQL = frozenset({"bnode", "rand", "now", "uuid", "struuid", "bound"})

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


LISTED = frozenset({SH.languageIn, SH["class"], SH.datatype, SH.nodeKind})


class Resolved(dict):
    """The parameters of a constraint at one focus node, with each node expression replaced by the nodes it computed."""

    __slots__ = ("computed",)  # ((parameter, values), ...) of the parameters that were expressions

    def __init__(self, *args: Any, computed: tuple = ()) -> None:
        super().__init__(*args)
        self.computed = computed


class Dynamic(dict):
    """The parameters of a constraint, some of which are node expressions to be computed at each focus node. ``expressions`` are the ``(parameter, value)`` pairs
    that are (found once, when the constraint was collected); ``fixed`` is the parameters when every expression is constant, kept after the first focus node."""

    __slots__ = ("expressions", "fixed")

    def __init__(self, *args: Any, expressions: frozenset = frozenset()) -> None:
        super().__init__(*args)
        self.expressions = expressions
        self.fixed: Resolved | None = None

    def resolve(self, ctx: Any, spec: Any, shape: Any, focus: Any) -> Resolved:
        """The parameters at ``focus``. A computed value is checked as the parameter's own syntax rules check a written one."""
        if self.fixed is not None:
            return self.fixed
        out = self._resolve(ctx, spec, shape, focus)
        if all(is_constant(ctx.shapes, value) for _pred, value in self.expressions):
            self.fixed = out  # (nothing in it depends on the focus node, the data or the scope: the same at every focus node of the run)
        return out

    def _resolve(self, ctx: Any, spec: Any, shape: Any, focus: Any) -> Resolved:
        out, computed = Resolved(), []
        for pred, values in self.items():
            if pred in LISTED:
                members = [ComputedList(_computed(ctx, v, focus)) if (pred, v) in self.expressions else v for v in values]
                out[pred] = tuple(members)
                computed.extend((pred, (m,)) for m in members if type(m) is ComputedList)
                continue
            if pred not in SCALAR:
                out[pred] = values
                continue
            computed_values: list[Any] = []
            for value in values:
                if (pred, value) not in self.expressions:
                    computed_values.append(value)
                    continue
                nodes = _computed(ctx, value, focus)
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


def is_constant(shapes: Any, expression: Any, depth: int = 0) -> bool:
    """Whether the node expression gives the same nodes at every focus node, for sure: constants, list expressions of constants and the operators of ``_PURE_SHNEX``
    and the SPARQL functions that are repeatable, applied to such. Anything not understood is not constant (it is evaluated at each focus node, as before)."""
    from starlayer.shacl.engine.expressions import OPERATORS

    if depth > 20:
        return False
    if not isinstance(expression, BlankNode):
        return True
    pairs = list(shapes.predicate_objects(expression))
    if not pairs:
        return True
    keys = [p for p, _o in pairs if p in OPERATORS]
    if RDF.first in {p for p, _o in pairs}:
        return all(not isinstance(m, BlankNode) for m in _members(shapes, expression))
    if len(keys) != 1:
        return False
    key = keys[0].value
    if key.startswith(_SHNEX):
        if key[len(_SHNEX) :] not in _PURE_SHNEX:
            return False
    elif key.startswith(_SPARQL):
        if key[len(_SPARQL) :] in _NOT_PURE_SPARQL:
            return False
    else:
        return False
    for predicate, value in pairs:
        if predicate == RDF.type:
            continue
        members = _members(shapes, value) if isinstance(value, BlankNode) and (value, RDF.first, None) in shapes else [value]
        if not all(is_constant(shapes, m, depth + 1) for m in members):
            return False
    return True


def _members(shapes: Any, head: Any) -> list:
    out: list = []
    while head != RDF.nil and len(out) < 10_000:
        firsts, rests = list(shapes.objects(head, RDF.first)), list(shapes.objects(head, RDF.rest))
        if len(firsts) != 1 or len(rests) != 1:
            return [BlankNode()]  # not a well-formed list: not constant
        out.append(firsts[0])
        head = rests[0]
    return out


def mark(shapes: Any, present: dict) -> dict:
    """``present`` as a ``Dynamic`` when a value of a scalar parameter is a node expression, else unchanged."""
    found = frozenset((pred, value) for pred in present.keys() & (SCALAR | LISTED) for value in present[pred] if is_expression_value(shapes, value))
    return Dynamic(present, expressions=found) if found else present


def _computed(ctx: Any, expression: Any, focus: Any) -> list:
    """The output nodes of ``expression`` at ``focus``; an expression that is constant (``is_constant``) is evaluated once for the run."""
    key = ("dynamic-constant", expression)
    found = ctx.cache.get(key)
    if found is None:
        constant = is_constant(ctx.shapes, expression)
        nodes = evaluate_expression(ctx, expression, focus)
        found = ctx.cache[key] = (constant, nodes)
        return nodes
    constant, nodes = found
    return nodes if constant else evaluate_expression(ctx, expression, focus)
