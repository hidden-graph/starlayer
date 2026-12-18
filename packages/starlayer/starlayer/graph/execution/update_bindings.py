"""``initBindings`` for SPARQL Update, which Oxigraph's ``Store.update`` has no argument for.

``bind_update(text, bindings)`` is the text of an update in which each variable is pre-bound as if a single-row ``VALUES`` clause
headed the ``WHERE`` group of every operation that has one (``DELETE`` / ``INSERT`` ... ``WHERE`` and ``DELETE WHERE``). The update
is parsed (``sparql.parse_sparql.parse_sparql_update``), edited on the tree and written back as text (``render_sqe_tree``), as
``update_scope`` does; nothing is read from the text itself. A variable the ``WHERE`` binds too is joined with the given value, so
rows that disagree are dropped, as ``query(initBindings=)`` does. Operations with no ``WHERE`` have nothing to bind and are left
as written, and a variable no operation uses is not an error.

``DELETE WHERE { Q }`` is its own pattern and its own template, so it is rewritten as ``DELETE { Q } WHERE { VALUES .. Q }``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pyoxigraph as ox

from starlayer.graph import terms


def _has_blank(t: Any) -> bool:
    if isinstance(t, ox.BlankNode):
        return True
    return isinstance(t, ox.Triple) and any(_has_blank(x) for x in (t.subject, t.predicate, t.object))


def _value(t: Any, Node: Any) -> Any:
    """A bound term as the parser holds a ``VALUES`` cell: the term, with a triple term as a ``TripleTerm`` node."""
    if isinstance(t, ox.Triple):
        return Node("TripleTerm", subject=_value(t.subject, Node), predicate=_value(t.predicate, Node), object=_value(t.object, Node))
    return t


def _quads_to_pattern(items: list[Any], Node: Any) -> list[Any]:
    """The quads of ``DELETE WHERE`` as the elements of a group: a ``GRAPH`` block of triples is a ``Graph`` pattern."""
    return [Node("Graph", term=i.f["term"], where=list(i.f["triples"])) if i.kind == "QuadGraph" else i for i in items]


def bind_update(text: str, bindings: Mapping[Any, Any], *, base: str | None = None, prefixes: Mapping[str, str] | None = None) -> str:
    """``text`` with ``bindings`` (variable name or ``Variable`` -> term) pre-bound in the ``WHERE`` of each operation; ``text`` itself
    when nothing is bound or no operation has a ``WHERE``.

    Raises:
        TypeError: A value is not an RDF term (or a 3-tuple for a triple term).
        NotImplementedError: A value is a blank node, or a triple term holding one: a blank node in ``VALUES`` is not a stored
            node, so it cannot be written (the query path refuses the same where it has to write ``VALUES``).
        FormatError: (kind "sparql") The text is not valid SPARQL Update.
    """
    from starlayer.sparql.parse_sparql import Node, ast_to_tree, parse_sparql_update
    from starlayer.sparql.sqe.to_text import render_sqe_tree

    if not bindings:
        return text
    pairs = [(ox.Variable(str(getattr(k, "value", k)).lstrip("?$")), terms.term(v)) for k, v in bindings.items()]
    for name, value in pairs:
        if value is None or isinstance(value, ox.Variable):
            raise TypeError(f"initBindings[{name.value!r}] must be an RDF term, not {value!r}")
        if _has_blank(value):
            raise NotImplementedError(
                f"initBindings[{name.value!r}] is a blank node (or a triple term holding one), which an update cannot pre-bind: "
                "a blank node cannot be written in VALUES; use a named node"
            )
    from starlayer.graph.prefixes import prefix_header

    head = prefix_header(prefixes)
    ast = parse_sparql_update(head + text, base)
    changed = False
    for op in ast.f["operations"]:
        if op.kind not in ("Modify", "DeleteWhere"):
            continue
        values = Node("Values", vars=[n for n, _ in pairs], rows=[[_value(v, Node) for _, v in pairs]])
        if op.kind == "DeleteWhere":
            quads = op.f["quads"]
            op.kind = "Modify"
            prologue = op.f.get("prologue")
            op.f.clear()
            op.f.update(with_=None, delete=quads, insert=None, using=[], where=[values, *_quads_to_pattern(quads, Node)], prologue=prologue)
        else:
            where = op.f["where"]
            if any(el.kind == "SubSelect" for el in where):  # a group holding only a sub-select cannot take a sibling: nest it
                where = [Node("Union", alts=[where])]
            op.f["where"] = [values, *where]
        changed = True
    if not changed:
        return text
    tree, root = ast_to_tree(ast)
    return render_sqe_tree(tree, root)
