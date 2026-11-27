"""SHACL 1.2 Node Expressions (https://www.w3.org/TR/shacl12-node-expr/), the current ``shnex:`` and ``sparql:`` forms only.

Public API::

    evaluate_expression(ctx, expr, focus, bindings=None) -> list[Term]

``expr`` is a node of the shapes graph (``ctx.shapes``); ``focus`` the focus node (``None`` for none); ``bindings`` maps variable names to a term or a list of terms (``shnex:var``). The result
is the ordered list of output nodes; an evaluation failure raises an ``ExecutionError`` of kind ``"expression"``, a malformed expression
``ShapeError``. Expressions read the shapes graph; paths, class membership and shape conformance run on the data graph
(the "focus graph").

Dispatch is a table: ``OPERATORS`` maps the *key* predicate of a blank-node expression to ``fn(ctx, expr, focus,
scope) -> list``. A non-blank node is a constant, a blank node without triples is empty, a blank node that is an RDF list
is a list expression. Auxiliary predicates (``shnex:nodes``, ``then``, ``else``, ``desc``, ``focusNode``) are read by the
operator that owns them. The ``sparql:`` functions are built into the same table by ``_register_sparql``.
"""

from __future__ import annotations

import re
import struct
from collections.abc import Callable, Mapping
from decimal import Decimal
from functools import cmp_to_key
from typing import Any

from starlayer.errors import ExecutionError, ShapeError, reraise_unless
from starlayer.shacl.engine import xsd_values as xv
from starlayer.shacl.engine.components.core_shape_based import shacl_list
from starlayer.shacl.engine.paths import eval_path, parse_path
from starlayer.shacl.engine.plan import SH, Term
from starlayer.shacl.engine.targets import _all_nodes, _class_closure
from starlayer.shacl.engine.terms import (
    FALSE,
    RDF,
    TRUE,
    XSD,
    Literal,
    text,
)
from starlayer.shacl.engine.terms import BlankNode as BNode
from starlayer.shacl.engine.terms import NamedNode as URIRef

SHNEX = "http://www.w3.org/ns/shacl-node-expr#"
SPARQL_NS = "http://www.w3.org/ns/sparql#"


Scope = Mapping[str, list]
Operator = Callable[[Any, Term, "Term | None", Scope], list]
OPERATORS: dict[URIRef, Operator] = {}

# How many argument expressions the operators that need an exact count take (a list of that many members; ``rdf:nil`` is none, a value that is
# not a list is one). The meta check asks ``arity_problem`` for the same verdict (``stsh:argumentCountProblem``), so it and the engine agree.
ARITY: dict[URIRef, tuple[int, ...]] = {}


def arity_problem(pred: URIRef, count: int) -> str | None:
    """Why ``count`` argument expressions are wrong for the call ``pred``, else None (also for a predicate with no fixed count)."""
    arity = ARITY.get(pred)
    if arity is None or count in arity:
        return None
    return f"{text(pred)} needs a list of {' or '.join(str(n) for n in arity)} expression(s), got {count}"  # str-ok: counts


def operator(*iris: str):
    """Register the decorated function in ``OPERATORS`` as the evaluator of each given key predicate IRI."""

    def deco(fn: Operator) -> Operator:
        for iri in iris:
            OPERATORS[URIRef(iri)] = fn
        return fn

    return deco


def _n(name: str) -> URIRef:
    return URIRef(SHNEX + name)


# --------------------------------------------------------------------------------------------------------------------
# Entry points


def evaluate_expression(
    ctx: Any, expr: Term, focus: Term | None, bindings: Mapping[str, Any] | None = None
) -> list[Term]:
    """Evaluate the node expression ``expr`` of the shapes graph at ``focus`` and return its output nodes in order.

    Args:
        focus: The focus node, or ``None`` when the evaluation has none.
        bindings: Variable name to a term or a list of terms, read by ``shnex:var``.
    """
    scope = {
        k: (list(v) if isinstance(v, (list, tuple)) else [v])
        for k, v in (bindings or {}).items()
    }
    return _eval(ctx, expr, focus, scope)


def _path_reads(path: Any) -> frozenset | None:
    """The predicates a parsed path reads, or ``None`` when that depends on more than them (a path that can be of length zero depends on the nodes)."""
    if path.kind == "pred":
        return frozenset({path.iri})
    if path.kind in ("inverse", "seq", "alt", "one_or_more"):
        parts = [_path_reads(a) for a in path.args]
        return None if any(r is None for r in parts) else frozenset().union(*parts)
    return None


def expression_reads(shapes: Any, expr: Term, depth: int = 0) -> frozenset | None:
    """The predicates the node expression ``expr`` can read from the data, or ``None`` when that cannot be told. Only what is understood is told: a constant,
    a list expression, ``shnex:var``, and ``shnex:pathValues`` of a path of predicates with a ``shnex:focusNode`` that is itself understood. Anything else is
    ``None`` (there are over a hundred operators; a function or a SPARQL expression can read anything, and some give other answers to the same data)."""
    if depth > 20:
        return None
    if not isinstance(expr, BNode):
        return frozenset()
    preds = _predicates(shapes, expr)
    if not preds or RDF.first in preds:
        return frozenset()
    keys = [p for p in preds if p in OPERATORS]
    if len(keys) != 1:
        return None
    key = keys[0]
    if key == _n("var"):
        return frozenset() if preds == {key} else None
    if key == _n("pathValues") and preds <= {key, _n("focusNode")}:
        nodes = list(shapes.objects(expr, key))
        if len(nodes) != 1:
            return None
        try:
            reads = _path_reads(parse_path(shapes, nodes[0]))
        except (ShapeError, ExecutionError):
            return None
        for sub in shapes.objects(expr, _n("focusNode")):
            inner = expression_reads(shapes, sub, depth + 1)
            if inner is None or reads is None:
                return None
            reads = reads | inner
        return reads
    return None


def is_expression(graph: Any, node: Term) -> bool:
    """True if ``node`` is a blank node that is an operator expression (not a plain blank-node data value)."""
    return isinstance(node, BNode) and any(
        p in OPERATORS for p in _predicates(graph, node)
    )


def _predicates(graph: Any, node: Term) -> set:
    return {p for p, _o in graph.predicate_objects(node)}


_MAX_EXPRESSION_DEPTH = 100  # nested evaluations; a cyclic expression or a function that calls itself forever hits it


def _eval(ctx: Any, expr: Term, focus: Term | None, scope: Scope) -> list[Term]:
    """Evaluate ``expr``; nesting deeper than ``_MAX_EXPRESSION_DEPTH`` (a blank-node expression that refers to itself, a
    function that never stops calling itself) is an ``ExecutionError`` of kind ``"limit"``, not a Python RecursionError."""
    state = ctx.cache.setdefault(("expression-depth",), [0])
    if state[0] >= _MAX_EXPRESSION_DEPTH:
        raise ExecutionError(f"{expr!r}: node expressions nest deeper than {_MAX_EXPRESSION_DEPTH} levels (depth {int(state[0])}, limit {_MAX_EXPRESSION_DEPTH}; a cyclic expression or a recursive function)", kind="limit", context="node expression depth")
    state[0] += 1
    try:
        return _eval_once(ctx, expr, focus, scope)
    finally:
        state[0] -= 1


def _eval_once(ctx: Any, expr: Term, focus: Term | None, scope: Scope) -> list[Term]:
    if not isinstance(expr, BNode):
        return [expr]  # constant: IRI, literal, triple term (rdf:nil included)
    g = ctx.shapes
    preds = _expression_predicates(ctx, expr)
    if not preds:
        return []  # the empty expression
    if RDF.first in preds:
        members = list(shacl_list(g, expr))  # list expression: its members, which are constants (Node Expressions 4.1.3)
        for member in members:
            if isinstance(member, BNode) and is_expression(g, member):
                raise ShapeError(f"{member!r}: a member of a list expression is not a constant, it is a node expression", kind="compile")
        return members
    keys = [p for p in preds if p in OPERATORS]
    if not keys:  # a call of a custom function declared in the shapes graph
        custom = _custom_functions(ctx)
        called = [p for p in preds if p in custom]
        if len(called) == 1 and len({custom[p] for p in called}) == 1:
            return _call_custom(ctx, expr, custom[called[0]], called[0], focus, scope)
        if len(called) > 1:
            raise ShapeError(f"{expr!r}: a node expression may call only one custom function, found {sorted(text(c) for c in called)}", kind="compile")
    if len(keys) != 1:
        raise ShapeError(
            f"{expr!r}: a node expression needs exactly one operator predicate, found {sorted(text(k) for k in keys)}", kind="compile"
        )
    return OPERATORS[keys[0]](ctx, expr, focus, scope)


# --------------------------------------------------------------------------------------------------------------------
# Custom functions (Node Expressions, "Custom Node Expressions"): sh:ListParameterExpressionFunction (called by its own IRI
# with a list of argument expressions, read in the body as [ shnex:arg 0 ]) and sh:NamedParameterExpressionFunction (called by
# the sh:path of one of its sh:keyParameter parameters, read in the body as [ shnex:arg <path> ]).


def _custom_functions(ctx: Any) -> dict[URIRef, Term]:
    """Call predicate -> function node, for the functions the shapes graph declares (built-in operators win)."""
    key = ("custom-functions",)
    cache = ctx.plan.sparql_cache
    if key not in cache:
        g = ctx.shapes
        reg: dict[URIRef, Term] = {}
        for fn in g.subjects(RDF.type, SH.ListParameterExpressionFunction):
            if isinstance(fn, URIRef) and fn not in OPERATORS:
                reg[fn] = fn
        for fn in g.subjects(RDF.type, SH.NamedParameterExpressionFunction):
            for param in g.objects(fn, SH.parameter):
                if (param, SH.keyParameter, TRUE) not in g:
                    continue
                for path in g.objects(param, SH.path):
                    if isinstance(path, URIRef) and path not in OPERATORS:
                        reg[path] = fn
        cache[key] = reg
    return cache[key]


class _LazyArgument:
    """The argument expression of a named-parameter call, kept unevaluated in the scope until ``shnex:arg`` reads it."""

    __slots__ = ("expr",)

    def __init__(self, expr: Term) -> None:
        self.expr = expr


def scope_nodes(ctx: Any, value: Any, focus: Term | None) -> list[Term]:
    """The nodes of one scope entry: a list as is, a named-parameter argument expression evaluated now (at ``focus``, empty scope)."""
    if isinstance(value, _LazyArgument):
        return _eval(ctx, value.expr, focus, {})
    return list(value)


def _call_custom(ctx: Any, expr: Term, fn: Term, pred: URIRef, focus: Term | None, scope: Scope) -> list:
    g = ctx.shapes
    body = next(iter(g.objects(fn, SH.bodyExpression)), None)
    if body is None:
        raise ShapeError(f"{fn!r}: a custom node expression function needs an sh:bodyExpression", kind="compile")
    arg_scope: dict = {}
    if (fn, RDF.type, SH.ListParameterExpressionFunction) in g:
        head = _one(ctx, expr, pred)
        any_empty = False
        for i, arg in enumerate(_arg_terms(ctx, head)):
            nodes = _eval(ctx, arg, focus, scope)  # arguments are evaluated in the caller's scope
            if len(nodes) > 1:
                raise ExecutionError(f"argument {i} of a call of {text(fn)} has more than one output node", kind="expression")
            if nodes:
                arg_scope[i] = nodes
            else:
                any_empty = True
        if any_empty:
            return []
        out = _eval(ctx, body, focus, arg_scope)
        if len(out) > 1:
            raise ExecutionError(f"the body of the list parameter function {text(fn)} has more than one output node", kind="expression")
        return out
    for param in g.objects(fn, SH.parameter):  # every declared parameter, not only the key ones
        for path in g.objects(param, SH.path):
            exprs = list(g.objects(expr, path))
            if exprs:
                # Node Expressions 6.1: the scope maps the parameter to the argument *expression*; shnex:arg evaluates it, at the
                # focus node current there, with an empty scope (6.3). So an argument the body never reads is never evaluated.
                arg_scope[path] = _LazyArgument(exprs[0])
    return _eval(ctx, body, focus, arg_scope)


@operator(SHNEX + "arg")
def _arg(ctx, expr, focus, scope):
    key = _one(ctx, expr, _n("arg"))
    if isinstance(key, Literal):
        try:
            key = int(key.value)
        except ValueError:
            raise ShapeError(f"{expr!r}: shnex:arg must be an integer or a parameter path IRI", kind="compile") from None
    return scope_nodes(ctx, scope.get(key, []), focus)


def _values(ctx: Any, expr: Term, pred: URIRef) -> list:
    """The values of ``pred`` on the expression node ``expr``, read from the shapes graph once per run (it does not change during one)."""
    key = ("expression-values", expr, pred)
    found = ctx.cache.get(key)
    if found is None:
        found = ctx.cache[key] = tuple(ctx.shapes.objects(expr, pred))
    return list(found)


def _expression_predicates(ctx: Any, expr: Term) -> frozenset:
    """The predicates of the expression node ``expr``, read once per run."""
    key = ("expression-predicates", expr)
    found = ctx.cache.get(key)
    if found is None:
        found = ctx.cache[key] = frozenset(_predicates(ctx.shapes, expr))
    return found


def _one(ctx: Any, expr: Term, pred: URIRef, *, required: bool = True) -> Term | None:
    vs = _values(ctx, expr, pred)
    if len(vs) > 1 or (required and not vs):
        raise ShapeError(f"{expr!r}: exactly one {text(pred)} is required", kind="compile")
    return vs[0] if vs else None


def _sub(
    ctx: Any,
    expr: Term,
    pred: URIRef,
    focus: Term | None,
    scope: Scope,
    *,
    default_focus: bool = False,
) -> list:
    """Output of the expression at ``expr pred ?x``; if absent: the focus node (``default_focus``) or ShapeError."""
    x = _one(ctx, expr, pred, required=not default_focus)
    if x is None:
        return [] if focus is None else [focus]
    return _eval(ctx, x, focus, scope)


def _arg_terms(ctx: Any, head: Term) -> list[Term]:
    """The argument expressions of a list parameter function whose argument object is ``head`` (Node Expressions, "List
    Parameter Functions", rules in order): ``rdf:nil`` is no arguments; a SHACL list is its members; anything else is the one
    argument given without a list, so ``[ sparql:abs -42 ]`` is ``[ sparql:abs ( -42 ) ]``. To pass one argument that is itself
    a list expression, wrap it: ``[ ex:f ( ( 1 2 ) ) ]``."""
    if head == RDF.nil or next(iter(ctx.shapes.objects(head, RDF.first)), None) is not None:
        return shacl_list(ctx.shapes, head)
    return [head]


def _args(ctx: Any, expr: Term, pred: URIRef) -> list[Term]:
    """The argument expressions of the list parameter function ``expr pred ...`` (see ``_arg_terms``)."""
    return _arg_terms(ctx, _one(ctx, expr, pred))


def _integer(term: Term, what: str) -> int:
    if (
        isinstance(term, Literal)
        and term.datatype == XSD.integer
        and re.fullmatch(r"[+-]?[0-9]+", term.value)  # ASCII digits only: str.isdigit() accepts "²"
    ):
        n = int(term.value)
        if n >= 0:
            return n
    raise ShapeError(f"{what} must be a non-negative xsd:integer, got {term!r}", kind="compile")


def _bool(value: bool) -> list:
    return [TRUE if value else FALSE]


def _integer_literal(n: int) -> Literal:
    return Literal(str(n), datatype=XSD.integer)  # str-ok: n is an int


# --------------------------------------------------------------------------------------------------------------------
# Core operators


@operator(SHNEX + "var")
def _var(ctx, expr, focus, scope):
    name = text(_one(ctx, expr, _n("var")))
    if name == "focusNode":
        return [] if focus is None else [focus]
    return list(scope.get(name, []))


@operator(SHNEX + "pathValues")
def _path_values(ctx, expr, focus, scope):
    node = _one(ctx, expr, _n("pathValues"))
    fexpr = _one(ctx, expr, _n("focusNode"), required=False)
    foci = [] if focus is None else [focus]
    if fexpr is not None:
        foci = _eval(ctx, fexpr, focus, scope)
    if len(foci) > 1:
        raise ExecutionError(
            "shnex:focusNode of a path values expression has more than one output node"
        , kind="expression")
    if not foci:
        return []
    key = ("path", node)
    path = ctx.plan.sparql_cache.get(key) or ctx.plan.sparql_cache.setdefault(
        key, parse_path(ctx.shapes, node)
    )
    return list(dict.fromkeys(eval_path(ctx.data, path, foci[0])))


@operator(SHNEX + "exists")
def _exists(ctx, expr, focus, scope):
    return _bool(bool(_eval(ctx, _one(ctx, expr, _n("exists")), focus, scope)))


@operator(SHNEX + "if")
def _if(ctx, expr, focus, scope):
    cond = _eval(ctx, _one(ctx, expr, _n("if")), focus, scope)
    branch = _one(ctx, expr, _n("then" if cond == [TRUE] else "else"), required=False)
    return (
        [] if branch is None else _eval(ctx, branch, focus, scope)
    )  # lazy: only the selected branch runs


@operator(SHNEX + "distinct")
def _distinct(ctx, expr, focus, scope):
    return list(
        dict.fromkeys(_eval(ctx, _one(ctx, expr, _n("distinct")), focus, scope))
    )


@operator(SHNEX + "intersection")
def _intersection(ctx, expr, focus, scope):
    outs = [_eval(ctx, m, focus, scope) for m in _args(ctx, expr, _n("intersection"))]
    if not outs:
        return []
    return [t for t in dict.fromkeys(outs[0]) if all(t in o for o in outs[1:])]


@operator(SHNEX + "concat")
def _concat(ctx, expr, focus, scope):
    return [
        t for m in _args(ctx, expr, _n("concat")) for t in _eval(ctx, m, focus, scope)
    ]


@operator(SHNEX + "remove")
def _remove(ctx, expr, focus, scope):
    drop = set(_eval(ctx, _one(ctx, expr, _n("remove")), focus, scope))
    return [t for t in _sub(ctx, expr, _n("nodes"), focus, scope) if t not in drop]


@operator(SHNEX + "limit")
def _limit(ctx, expr, focus, scope):
    return _sub(ctx, expr, _n("nodes"), focus, scope)[
        : _integer(_one(ctx, expr, _n("limit")), "shnex:limit")
    ]


@operator(SHNEX + "offset")
def _offset(ctx, expr, focus, scope):
    return _sub(ctx, expr, _n("nodes"), focus, scope)[
        _integer(_one(ctx, expr, _n("offset")), "shnex:offset") :
    ]


def _order_cmp(a: Term | None, b: Term | None) -> int:
    """SPARQL ORDER BY order: unbound < blank node < IRI < literal; literals by value where comparable, else by
    (datatype, lexical form, language) so the order is total and stable."""

    def rank(t: Term | None) -> int:
        return 0 if t is None else 1 if isinstance(t, BNode) else 2 if isinstance(t, URIRef) else 3 if isinstance(t, Literal) else 4

    ra, rb = rank(a), rank(b)
    if ra != rb:
        return -1 if ra < rb else 1
    if ra == 3:
        c = xv.compare(a, b)
        if c is not None:
            return c
        ka, kb = (a.datatype.value, a.value, a.language or ""), (b.datatype.value, b.value, b.language or "")
        return (ka > kb) - (ka < kb)
    ta, tb = ("" if a is None else text(a)), ("" if b is None else text(b))
    return (ta > tb) - (ta < tb)


_order_key = cmp_to_key(_order_cmp)


@operator(SHNEX + "orderBy")
def _order_by(ctx, expr, focus, scope):
    nodes = _sub(ctx, expr, _n("nodes"), focus, scope)
    key_expr = _one(ctx, expr, _n("orderBy"))
    desc = _one(ctx, expr, _n("desc"), required=False)

    def key(n: Term) -> tuple:
        out = _eval(ctx, key_expr, n, scope)
        return _order_key(out[0] if out else None)

    return sorted(
        nodes, key=key, reverse=desc is not None and text(desc) in ("true", "1")
    )


@operator(SHNEX + "flatMap")
def _flat_map(ctx, expr, focus, scope):
    body = _one(ctx, expr, _n("flatMap"))
    return [
        t
        for n in _sub(ctx, expr, _n("nodes"), focus, scope, default_focus=True)
        for t in _eval(ctx, body, n, scope)
    ]


@operator(SHNEX + "filterShape")
def _filter_shape(ctx, expr, focus, scope):
    shape = _one(ctx, expr, _n("filterShape"))
    return [
        n for n in _sub(ctx, expr, _n("nodes"), focus, scope) if ctx.conforms(shape, n)
    ]


@operator(SHNEX + "findFirst")
def _find_first(ctx, expr, focus, scope):
    shape = _one(ctx, expr, _n("findFirst"))
    nodes = _sub(ctx, expr, _n("nodes"), focus, scope, default_focus=True)
    return next(([n] for n in nodes if ctx.conforms(shape, n)), [])


@operator(SHNEX + "matchAll")
def _match_all(ctx, expr, focus, scope):
    shape = _one(ctx, expr, _n("matchAll"))
    return _bool(
        all(
            ctx.conforms(shape, n)
            for n in _sub(ctx, expr, _n("nodes"), focus, scope, default_focus=True)
        )
    )


# --- aggregates ---------------------------------------------------------------------------------------------------


@operator(SHNEX + "count")
def _count(ctx, expr, focus, scope):
    return [
        _integer_literal(len(_eval(ctx, _one(ctx, expr, _n("count")), focus, scope)))
    ]


def _extremum(name: str, pick: Callable) -> Operator:
    def fn(ctx, expr, focus, scope):
        nodes = _eval(ctx, _one(ctx, expr, _n(name)), focus, scope)  # blank nodes count: SPARQL MIN / MAX order them first
        return [pick(nodes, key=_order_key)] if nodes else []

    return fn


OPERATORS[_n("min")] = _extremum("min", min)
OPERATORS[_n("max")] = _extremum("max", max)

_NUMERIC_RANK = {XSD.integer: 0, XSD.decimal: 1, XSD.float: 2, XSD.double: 3}


@operator(SHNEX + "sum")
def _sum(ctx, expr, focus, scope):
    """SPARQL SUM: numeric type promotion integer < decimal < float < double; a non-numeric input is a failure."""
    values: list = []
    rank = 0
    for n in _eval(ctx, _one(ctx, expr, _n("sum")), focus, scope):
        parsed = xv.parse(n) if isinstance(n, Literal) else None
        v = parsed.value if parsed is not None and parsed.kind == xv.NUMERIC else None
        if v is None:
            raise ExecutionError(f"shnex:sum: {text(n)!r} is not a number", kind="expression")
        rank = max(rank, _NUMERIC_RANK.get(n.datatype, 0 if isinstance(v, int) else 1))
        values.append(v)
    if rank == 0:
        return [Literal(str(sum(values)), datatype=XSD.integer)]
    if rank == 1:
        total = sum((Decimal(str(v)) for v in values), Decimal(0))  # str-ok: v is a python int / Decimal
        return [Literal(format(total, "f"), datatype=XSD.decimal)]
    total_f = float(sum(float(v) for v in values))
    if rank == 2:
        return [Literal(_float32_lexical(total_f), datatype=XSD.float)]
    return [Literal(_float_lexical(total_f), datatype=XSD.double)]


def _float_lexical(x: float) -> str:
    """xsd:float / xsd:double lexical form: INF, -INF, NaN, else Python's shortest repr."""
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "INF" if x > 0 else "-INF"
    return repr(x)


def _float32_lexical(x: float) -> str:
    """The shortest lexical form that reads back as the same single-precision value (what SPARQL SUM gives for xsd:float)."""
    try:
        single = struct.unpack("f", struct.pack("f", x))[0]
    except OverflowError:
        return _float_lexical(float("inf") if x > 0 else float("-inf"))
    if single != single or single in (float("inf"), float("-inf")):
        return _float_lexical(single)
    for digits in range(1, 10):
        candidate = float(f"{single:.{digits}g}")  # str-ok: a float and a digit count, not terms
        if struct.unpack("f", struct.pack("f", candidate))[0] == single:
            return repr(candidate)
    return repr(single)


# --- graph-wide ---------------------------------------------------------------------------------------------------


@operator(SHNEX + "instancesOf")
def _instances_of(ctx, expr, focus, scope):
    out: dict = {}
    for cls in _eval(ctx, _one(ctx, expr, _n("instancesOf")), focus, scope):
        if not isinstance(cls, URIRef):
            raise ExecutionError(f"shnex:instancesOf: {text(cls)!r} is not an IRI", kind="expression")
        for c in _class_closure(ctx.data, cls, ctx.subclasses_of):
            for inst in ctx.data.subjects(RDF.type, c):
                out.setdefault(inst, None)
    return list(out)


@operator(SHNEX + "nodesMatching")
def _nodes_matching(ctx, expr, focus, scope):
    shape = _one(ctx, expr, _n("nodesMatching"))
    return [n for n in _all_nodes(ctx.data) if ctx.conforms(shape, n)]


@operator(SHNEX + "conformsToShape")
def _conforms_to_shape(ctx, expr, focus, scope):
    members = _args(ctx, expr, _n("conformsToShape"))
    if problem := arity_problem(_n("conformsToShape"), len(members)):
        raise ShapeError(f"{expr!r}: {problem}", kind="compile")  # str-ok: the text of arity_problem
    outs = [_eval(ctx, m, focus, scope) for m in members]
    if any(len(o) > 1 for o in outs):
        raise ExecutionError(
            "an argument of shnex:conformsToShape has more than one output node"
        , kind="expression")
    if not all(outs):
        return []
    node, shape = outs[0][0], outs[1][0]
    if not isinstance(shape, URIRef):
        raise ExecutionError(
            f"shnex:conformsToShape: the shape {text(shape)!r} is not an IRI"
        , kind="expression")
    return _bool(ctx.conforms(shape, node))


# --- SPARQL-Related Features: sh:select, sh:sparqlExpr (query machinery lives in sparql_support) -----------------------


@operator(SH.select.value, SH.sparqlExpr.value)
def _sparql_query_expression(ctx, expr, focus, scope):
    from starlayer.shacl.engine.sparql_support import eval_node_expression

    return eval_node_expression(ctx, expr, focus, scope)


# --------------------------------------------------------------------------------------------------------------------
# sparql: functions. Each call becomes ``SELECT (<template> AS ?result) WHERE {}`` on a scratch graph with the
# argument values pre-bound as ?a0, ?a1, ...; StarLayer's query layer supplies the SPARQL 1.2 built-ins.

_CALLS = (
    "abs bnode ceil concat contains datatype day encode_for_uri floor hours iri isBlank isIRI isLiteral isNumeric "
    "isTriple isURI lang langdir langMatches lcase md5 minutes month now object predicate rand regex replace round "
    "sameTerm seconds sha1 sha256 sha384 sha512 str strafter strbefore strdt strends strlang strlangdir strlen "
    "strstarts struuid subject substr timezone triple tz ucase uri uuid year hasLangdir"
).split()
_RENAMED = {"encode-for-uri": "ENCODE_FOR_URI"}  # sparql:encode-for-uri is SPARQL ENCODE_FOR_URI (named sparql:encode until the 2026-11-16 draft)
_INFIX = {
    "equals": "=", "sameValue": "=", "not-equals": "!=", "less-than": "<", "greater-than": ">",
    "less-than-or-equal": "<=", "greater-than-or-equal": ">=", "plus": "+", "subtract": "-", "multiply": "*",
    "divide": "/",
}  # fmt: skip
_PREFIX = {"logical-not": "!", "unary-plus": "+", "unary-minus": "-"}

_SCRATCH_STORE = None  # an empty store: a call needs no data, only the argument values


def _run_call(template: str, values: list) -> list:
    import pyoxigraph as ox

    global _SCRATCH_STORE
    if _SCRATCH_STORE is None:
        _SCRATCH_STORE = ox.Store()
    from starlayer.graph.execution import run as oxrun

    names = [f"a{i}" for i in range(len(values))]
    try:
        if values and not any(oxrun._has_blank(v) for v in values):
            # the values go in as VALUES text: Oxigraph's ``=`` on a substituted decimal and integer answers false (pyoxigraph 0.5.13)
            row = " ".join(oxrun._sparql_term(v) for v in values)
            query = f"SELECT ({template} AS ?result) WHERE {{ VALUES ({' '.join('?' + n for n in names)}) {{ ({row}) }} }}"  # str-ok: SPARQL text
            result = _SCRATCH_STORE.query(query)
        else:
            # a blank node cannot be written in VALUES: pre-bind it; Oxigraph applies a pre-binding only to a projected variable
            result = _SCRATCH_STORE.query(
                f"SELECT {' '.join('?' + n for n in names)} ({template} AS ?result) WHERE {{}}",  # str-ok: SPARQL text
                substitutions={ox.Variable(n): v for n, v in zip(names, values, strict=True)} or None,
            )
        rows = [sol["result"] for sol in result]
    except Exception as exc:  # noqa: BLE001  (a SPARQL evaluation error is an evaluation failure)
        raise ExecutionError(f"SPARQL error in {template}: {exc}", kind="expression") from exc  # str-ok: SPARQL text
    if not rows or rows[0] is None:
        raise ExecutionError(f"SPARQL error in {template}", kind="expression")  # str-ok: SPARQL text
    return [rows[0]]


_ERROR, _UNBOUND, _VALUE = "error", "unbound", "value"


def _arg_state(ctx, arg, focus, scope) -> tuple[str, Term | None]:
    try:
        out = _eval(ctx, arg, focus, scope)
    except ExecutionError as error:
        reraise_unless(error, "expression")
        return (_ERROR, None)
    if len(out) > 1:
        return (_ERROR, None)
    return (_VALUE, out[0]) if out else (_UNBOUND, None)


def _sparql_args(ctx, expr, pred, focus, scope) -> list[tuple[str, Term | None]]:
    """The state of each argument of the call ``expr pred ( ... )``; the count is checked first when ``ARITY`` has one for ``pred``: a call with
    another count is a malformed expression, a ShapeError."""
    members = _args(ctx, expr, pred)
    if problem := arity_problem(pred, len(members)):
        raise ShapeError(f"{expr!r}: {problem}", kind="compile")  # str-ok: the text of arity_problem
    return [_arg_state(ctx, a, focus, scope) for a in members]


def _bound_values(states: list) -> list | None:
    """Values of the arguments; None if one is unbound; failure if one is in error (an error beats an unbound)."""
    if any(k == _ERROR for k, _ in states):
        raise ExecutionError(
            "an argument of a sparql: function has more than one output node or failed"
        , kind="expression")
    return None if any(k == _UNBOUND for k, _ in states) else [v for _, v in states]


def _ebv(term: Term | None) -> bool | None:
    """SPARQL 17.2.2 effective boolean value; ``None`` for a type error."""
    return xv.ebv(term) if isinstance(term, Literal) else None


def _register_sparql() -> None:
    def simple(pred: URIRef, template: Callable[[int], str], arity: tuple[int, ...] | None = None) -> None:
        if arity is not None:
            ARITY[pred] = arity

        def fn(ctx, expr, focus, scope):
            values = _bound_values(_sparql_args(ctx, expr, pred, focus, scope))
            return [] if values is None else _run_call(template(len(values)), values)

        OPERATORS[pred] = fn

    def args_of(n: int) -> str:
        return ", ".join(f"?a{i}" for i in range(n))

    for name in _CALLS:
        simple(
            URIRef(SPARQL_NS + name),
            lambda n, name=name: (
                f"{name.upper() if name.islower() else name}({args_of(n)})"
            ),
        )
    # sparql:tz: the timezone of the *value*; rdflib's Turtle parser rewrites "...Z" as "...+00:00", and UTC is "Z"
    simple(
        URIRef(SPARQL_NS + "tz"),
        lambda _n_: 'IF(TZ(?a0) IN ("+00:00", "-00:00"), "Z", TZ(?a0))',
    )
    for name, sql in _RENAMED.items():
        simple(URIRef(SPARQL_NS + name), lambda n, sql=sql: f"{sql}({args_of(n)})")  # str-ok: SPARQL function name
    for name, op in _INFIX.items():
        simple(URIRef(SPARQL_NS + name), lambda _n_, op=op: f"(?a0 {op} ?a1)", (2,))
    for name, op in _PREFIX.items():
        simple(URIRef(SPARQL_NS + name), lambda _n_, op=op: f"({op}?a0)", (1,))


_register_sparql()


def _s(name: str) -> URIRef:
    return URIRef(SPARQL_NS + name)


# the operators that are not one of the plain calls above but take a fixed number of argument expressions (sparql:bound, sparql:if, sparql:hasLang, shnex:conformsToShape)
ARITY.update({_s("bound"): (1,), _s("if"): (3,), _s("hasLang"): (1, 2), _n("conformsToShape"): (2,)})


@operator(SPARQL_NS + "bound")
def _sp_bound(ctx, expr, focus, scope):
    ((kind, _),) = _sparql_args(ctx, expr, _s("bound"), focus, scope)
    if kind == _ERROR:
        raise ExecutionError("the argument of sparql:bound failed", kind="expression")
    return _bool(kind == _VALUE)


@operator(SPARQL_NS + "coalesce")
def _sp_coalesce(ctx, expr, focus, scope):
    for kind, value in _sparql_args(ctx, expr, _s("coalesce"), focus, scope):
        if kind == _VALUE:
            return [value]
    raise ExecutionError("every argument of sparql:coalesce is unbound or failed", kind="expression")


@operator(SPARQL_NS + "if")
def _sp_if(ctx, expr, focus, scope):
    members = _args(ctx, expr, _s("if"))
    if problem := arity_problem(_s("if"), len(members)):
        raise ShapeError(f"{expr!r}: {problem}", kind="compile")  # str-ok: the text of arity_problem
    cond, then, other = members
    kind, c = _arg_state(ctx, cond, focus, scope)
    truth = _ebv(c) if kind == _VALUE else None
    if truth is None:
        raise ExecutionError(
            "the condition of sparql:if is unbound, failed or not boolean"
        , kind="expression")
    kind, value = _arg_state(
        ctx, then if truth else other, focus, scope
    )  # lazy: only the selected branch
    if kind != _VALUE:
        raise ExecutionError("the selected branch of sparql:if is unbound or failed", kind="expression")
    return [value]


def _logical(name: str, absorbing: bool) -> None:
    def fn(ctx, expr, focus, scope):
        errored = False
        for kind, value in _sparql_args(ctx, expr, _s(name), focus, scope):
            truth = _ebv(value) if kind == _VALUE else None
            if truth is None:
                errored = True
            elif truth == absorbing:
                return _bool(absorbing)
        if errored:
            raise ExecutionError(f"an operand of sparql:{name} is unbound or failed", kind="expression")
        return _bool(not absorbing)

    OPERATORS[_s(name)] = fn


_logical("logical-or", True)
_logical("logical-and", False)


@operator(SPARQL_NS + "hasLang")
def _sp_has_lang(ctx, expr, focus, scope):
    """``sparql:hasLang ( literal tag )``: the fixtures give hasLang a language-tag argument (SPARQL's hasLANG has one
    argument); true if the literal's language tag equals ``tag``, case-insensitively."""
    values = _bound_values(_sparql_args(ctx, expr, _s("hasLang"), focus, scope))
    if values is None:
        return []
    if len(values) == 1:
        return _run_call("hasLANG(?a0)", values)
    lit, tag = values
    return _bool(
        isinstance(lit, Literal)
        and bool(lit.language)
        and lit.language.lower() == text(tag).lower()
    )
