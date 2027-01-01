"""Evaluate a SHACL 1.2 node expression, and list what one can call: the public face of the engine's expression evaluator.

An application that previews an expression (an editor, a debugger) uses these instead of reaching into the evaluator's
modules. Terms go in and come out in the caller's term model (rdflib / StarLayer terms, or pyoxigraph terms); the
evaluation itself is the native engine's (``starlayer.shacl.engine.expressions``).
"""

from __future__ import annotations

from starlayer.help import documented

from collections.abc import Mapping
from typing import Any

__all__ = ["NODE_EXPRESSION_FUNCTIONS", "NODE_EXPRESSION_OPERATORS", "evaluate_expression"]

_SPARQL_NS = "http://www.w3.org/ns/sparql#"
_SHNEX_NS = "http://www.w3.org/ns/shacl-node-expr#"


@documented(see="05.06")
def evaluate_expression(
    expression: Any,
    focus: Any = None,
    *,
    shacl_graph: Any,
    data_graph: Any,
    scope: Mapping[Any, Any] | None = None,
    entailment: Any = None,
    rules: bool | str = "auto",
    imports_loader: Any = None,
    follow_imports: bool | None = None,
) -> list:
    """The nodes ``expression`` gives for ``focus`` over ``data_graph``, in order. The data graph is read as ``validate()`` reads it: under ``entailment`` and the shapes graph's ``sh:entailment``, with what the
    shapes' rules infer when ``rules`` says so and the ``owl:imports`` resolved (``imports_loader``, ``follow_imports``); with none of them it is read as it stands. The method of the same name of ``StarShacl``
    uses the processor's own settings.

    ``shacl_graph`` holds the expression and what it refers to (shapes, declared functions). ``scope`` binds variables
    (``shnex:var "name"``) by name to a term or a list of terms, and the arguments of a function call by position (``0``, ``1``,
    ...); ``focusNode`` is the focus node unless given. An expression that has an evaluation failure raises
    an ``ExecutionError`` of kind ``"expression"`` (SHACL 1.2 Node Expressions 3.2). A ``sh:targetNode`` expression is evaluated with the shape as the focus node
    (Core 3.1.3.1): pass the shape. The nodes come back as pyoxigraph terms when ``expression``, ``focus`` and the ``scope`` values
    are all pyoxigraph terms (no rdflib needed), and as rdflib / StarLayer terms as soon as one of them is one."""

    from starlayer.shacl.engine import expressions
    from starlayer.shacl.engine.executor import Context
    from starlayer.shacl.engine.plan import Plan
    from starlayer.shacl.engine.terms import (
        engine_view,
        to_engine,
    )

    from starlayer.shacl.engine.entailment import read_data

    data, shapes = read_data(data_graph, engine_view(shacl_graph, "shapes graph"), entailment=entailment, rules=rules, imports_loader=imports_loader, follow_imports=follow_imports)
    plan = Plan(shacl_graph=shapes)
    ctx = Context(data=data, plan=plan)

    def bound(value: Any) -> Any:
        return [to_engine(v) for v in value] if isinstance(value, (list, tuple)) else to_engine(value)

    bindings = {key: bound(value) for key, value in (scope or {}).items()}
    nodes = expressions.evaluate_expression(
        ctx, to_engine(expression), None if focus is None else to_engine(focus), bindings
    )
    return list(nodes)


def _names(namespace: str) -> tuple[str, ...]:
    from starlayer.shacl.engine.component_table import operator_rows

    return tuple(sorted(row["operator"] for row in operator_rows() if row["namespace"] == namespace))


#: The SPARQL functions and operators a node expression can call (``[ sparql:concat ( ... ) ]``), as IRIs, sorted: what the engine implements. The same for every call.
NODE_EXPRESSION_FUNCTIONS: tuple[str, ...] = _names("sparql")

#: The SHACL node expression operators (``shnex:filterShape``, ``shnex:pathValues``, ``shnex:if``, ...), as IRIs, sorted: what the engine implements. The same for every call.
NODE_EXPRESSION_OPERATORS: tuple[str, ...] = _names("shnex")
