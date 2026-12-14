"""SHACL 1.2 SPARQL-Related Features, the parts every SPARQL-based construct shares.

* Prefix declarations (``sh:prefixes`` / ``sh:declare`` / ``owl:imports``, with the ontology fallback).
* Query checking: the queries the spec forbids (MINUS, VALUES over a pre-bound variable, SERVICE, ``AS ?prebound``) raise ``ShapeError``.
* Running a query on the data graph with pre-bound variables: through the graph's own ``sparql_query``
  (``interface.SparqlCapable``; every engine graph is Oxigraph-backed and has one).
* Mapping solutions to validation results, message templates, the ``$PATH`` substitution, and the two SPARQL node
  expressions (``sh:select``, ``sh:sparqlExpr``); ``expressions.py`` dispatches to them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any

from starlayer.errors import ExecutionError, ShapeError
from starlayer.shacl.engine.builtin_functions import BUILTIN_FUNCTIONS
from starlayer.shacl.engine.components.registry import Violation
from starlayer.shacl.engine.interface import Solutions
from starlayer.shacl.engine.plan import SH, Path, Plan, Shape, Term
from starlayer.shacl.engine.terms import OWL, RDF, XSD, BlankNode, Literal
from starlayer.shacl.engine.terms import NamedNode as URIRef
from starlayer.shacl.engine.terms import text as text_of

# --------------------------------------------------------------------------------------------------------------------
# Prefix declarations

_PREFIX_HOLDER_TYPES = (OWL.Ontology, SH.DataGraph, SH.ShapesGraph, SH.RulesGraph)


def _declarations(graph: Any, holders: Iterable[Term]) -> dict[str, str]:
    found: dict[str, str] = {}
    for holder in holders:
        for decl in graph.objects(holder, SH.declare):
            prefixes = [text_of(p) for p in graph.objects(decl, SH.prefix)]
            namespaces = [text_of(n) for n in graph.objects(decl, SH.namespace)]
            if len(prefixes) != 1 or len(namespaces) != 1:
                raise ShapeError(f"{decl!r}: a prefix declaration needs exactly one sh:prefix and one sh:namespace", kind="compile")
            if found.setdefault(prefixes[0], namespaces[0]) != namespaces[0]:
                raise ShapeError(f"prefix {prefixes[0]!r} is declared with two different namespaces", kind="compile")
    return found


def _import_closure(graph: Any, starts: Iterable[Term]) -> list[Term]:
    """``sh:prefixes/(^owl:versionIRI)?/(owl:imports/(^owl:versionIRI)?)*``: the declaring nodes, version IRIs resolved."""
    seen: dict = {}
    queue = list(starts)
    while queue:
        node = queue.pop()
        if node in seen:
            continue
        seen[node] = None
        queue.extend(graph.subjects(OWL.versionIRI, node))
        queue.extend(graph.objects(node, OWL.imports))
    return list(seen)


def prefixes_of(graph: Any, holder: Term) -> dict[str, str]:
    """The prefix map for a query whose ``sh:prefixes`` lives on ``holder``, read from ``graph`` (no plan, no cache)."""
    explicit = list(graph.objects(holder, SH.prefixes))
    if explicit:
        return _declarations(graph, _import_closure(graph, explicit))
    # no sh:prefixes: the declarations of every instance of owl:Ontology, sh:DataGraph, sh:ShapesGraph and sh:RulesGraph, as one set (SHACL 1.2
    # SPARQL-Related Features, section 2); a prefix with two namespaces is an error, whichever of the nodes declare them
    return _declarations(graph, [s for t in _PREFIX_HOLDER_TYPES for s in graph.subjects(RDF.type, t)])


def prefixes_for(plan: Plan, holder: Term) -> dict[str, str]:
    """The prefix map for a query whose ``sh:prefixes`` lives on ``holder`` (cached per plan)."""
    key = ("prefixes", holder)
    if key not in plan.sparql_cache:
        plan.sparql_cache[key] = prefixes_of(plan.shapes_graph, holder)
    return plan.sparql_cache[key]


def with_prefixes(plan: Plan, holder: Term, text: str) -> str:
    """The query text with a ``PREFIX`` header for the prefixes declared for ``holder`` (see ``prefixes_for``)."""
    header = "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in prefixes_for(plan, holder).items())  # str-ok: prefix and namespace strings
    return header + text


# --------------------------------------------------------------------------------------------------------------------
# Query checking (the forbidden constructs of the spec's pre-binding appendix)


@lru_cache(maxsize=512)
def _analyse(text: str) -> tuple[str, tuple[str, ...], tuple]:
    """Parse ``text`` with StarLayer's own SPARQL parser and collect what the checks need.

    Returns ``(query form, projected variable names, constructs)``, ``constructs`` being, in document order,
    ``("minus",)``, ``("service",)``, ``("values", {names})`` and ``("assign", name)`` (a BIND, a SELECT expression or a
    GROUP BY alias target) found anywhere in the query, sub-selects and EXISTS patterns included."""
    from starlayer.sparql.parse_sparql import (
        Node,
        _pattern_vars,
        _values_vars,
        parse_sparql,
    )

    ast = parse_sparql(text)
    found: list[tuple] = []

    def walk(item: Any) -> None:
        if isinstance(item, Node):
            if item.kind == "Minus":
                found.append(("minus",))
            elif item.kind == "Service":
                found.append(("service",))
            elif item.kind == "Values":
                found.append(("values", frozenset(_var_name(v) for v in item.f["vars"])))
            elif item.kind in ("Bind", "ProjectExpr", "GroupAs"):
                found.append(("assign", _var_name(item.f["var"])))
            for value in item.f.values():
                walk(value)
        elif isinstance(item, (list, tuple)):
            for value in item:
                walk(value)

    walk(ast.f.get("where"))
    walk(ast.f.get("projection"))
    walk(ast.f.get("group_by"))
    walk(ast.f.get("having"))  # an EXISTS pattern can hide MINUS / SERVICE in HAVING and ORDER BY
    walk(ast.f.get("order_by"))
    walk(ast.f.get("values"))  # the trailing VALUES clause
    projection = ast.f.get("projection")
    if ast.kind != "SelectQuery":
        projected: tuple[str, ...] = ()
    elif projection is None:  # SELECT *: every variable in scope
        projected = tuple(sorted(_var_name(v) for v in _pattern_vars(ast.f.get("where")) | _values_vars(ast)))
    else:
        projected = tuple(_var_name(p.f["var"]) for p in projection)
    return ast.kind, projected, tuple(found)


_MUST_PROJECT_THIS = "a SHACL SPARQL SELECT query must project ?this"


def forbidden_construct(constructs: Iterable[tuple], prebound: Iterable[str], *, pre_binding: bool = True) -> str | None:
    """What the spec forbids in a SHACL SPARQL query, as the ``ShapeError`` text ``check_query`` raises, else None: SERVICE (always, because it would
    send a request from the shapes graph); with ``pre_binding`` also MINUS, a VALUES block that mentions a pre-bound variable, and the assignment of one.
    ``constructs`` is what ``_analyse`` found. The meta check (``stsh:sparqlProblem``) asks this function, so it and the engine cannot disagree."""
    prebound = frozenset(prebound)
    for item in constructs:
        if item[0] == "service":
            return "SERVICE is not allowed in a SHACL SPARQL query"
        if not pre_binding:
            continue
        if item[0] == "minus":
            return "MINUS is not allowed in a SHACL SPARQL query"
        if item[0] == "values":
            # SHACL 1.2 SPARQL Appendix A: "SPARQL queries MUST not contain a VALUES clause that mentions any potentially
            # pre-bound variable". A VALUES that mentions only other variables is allowed.
            clash = sorted(item[1] & prebound)
            if clash:
                return f"VALUES must not mention the pre-bound variable ?{clash[0]} in a SHACL SPARQL query"  # str-ok: a variable name
        if item[0] == "assign" and item[1] in prebound:
            return f"a SHACL SPARQL query must not assign the pre-bound variable ?{item[1]}"  # str-ok: a variable name
    return None


def restriction_problem(text: str, prebound: Iterable[str], *, pre_binding: bool = True, require_this: bool = False) -> str | None:
    """The ``ShapeError`` text ``check_query`` (and, with ``require_this``, ``run_select``) would raise for a query of the right form that parses, else
    None: the forbidden constructs of ``forbidden_construct``, and a SELECT that does not project ``?this``. For a tool that has no plan; a query that does not
    parse, or is of another form, is not this function's business (``stsh:sparqlProblem`` says so first)."""
    try:
        _form, projected, constructs = _analyse(text)
    except Exception:  # noqa: BLE001  (the parser's own report is the meta check's other result)
        return None
    problem = forbidden_construct(constructs, prebound, pre_binding=pre_binding)
    if problem is None and require_this and "this" not in projected:
        return _MUST_PROJECT_THIS
    return problem


_AGGREGATE_KINDS = frozenset({"COUNT", "SUM", "MIN", "MAX", "AVG", "SAMPLE", "GROUP_CONCAT"})
_ACROSS_NODES_KINDS = frozenset({"SubSelect", "Minus", "Service"}) | _AGGREGATE_KINDS
_ACROSS_NODES_MODIFIERS = ("limit", "offset", "group_by", "having")


@lru_cache(maxsize=512)
def batch_blocker(text: str, ask: bool = False, construct: bool = False) -> str | None:
    """Why the SELECT ``text`` (or, with ``ask``, the ASK ``text``, with ``construct`` the CONSTRUCT ``text`` of a rule) cannot be run once for many focus
    nodes and then split by ``?this``, or ``None`` when it can. A CONSTRUCT is not split: its triples are the union of the triples of each node.

    With ``?this`` pre-bound in every group, a query's rows for one node are a function of that node alone, so a run for many nodes gives each
    node the rows a run for it alone gives, unless the query combines rows ACROSS nodes: ``LIMIT`` / ``OFFSET`` (taken over the whole answer),
    ``GROUP BY`` / ``HAVING`` / an aggregate (a group can span nodes when ``?this`` is not what it groups by), a sub-select (its own limit,
    grouping or projection can span nodes), ``MINUS`` and ``SERVICE``. It also has to project ``?this``, or the rows cannot be told apart. The
    rule is deliberately narrow: a query it refuses is run for each node as before. ``ORDER BY`` and ``DISTINCT`` are allowed (the rows of one
    node stay in their order, and a distinct row is distinct within its node)."""
    try:
        form, projected, _constructs = _analyse(text)
    except Exception:  # noqa: BLE001  (the per-node run says what is wrong with it)
        return "the query does not parse"
    if form != ("AskQuery" if ask else "ConstructQuery" if construct else "SelectQuery"):
        return "not an ASK query" if ask else "not a CONSTRUCT query" if construct else "not a SELECT query"
    if not ask and not construct and "this" not in projected:  # (an ASK is run as a SELECT of ?this and ?value, which it need not mention)
        return "it does not project ?this"
    from starlayer.sparql.parse_sparql import Node, parse_sparql

    ast = parse_sparql(text)
    for modifier in _ACROSS_NODES_MODIFIERS:
        if ast.f.get(modifier):
            return f"it has {modifier.replace('_', ' ').upper()}"
    blockers: set[str] = set()

    def walk(item: Any) -> None:
        if isinstance(item, Node):
            if item.kind in _ACROSS_NODES_KINDS:
                blockers.add(item.kind)
            for value in item.f.values():
                walk(value)
        elif isinstance(item, (list, tuple)):
            for value in item:
                walk(value)

    walk(ast)
    return f"it has {', '.join(sorted(blockers))}" if blockers else None


_VOLATILE_KINDS = frozenset({"BNODE", "RAND", "UUID", "STRUUID"})  # a run gives different answers to the same data (NOW() is fixed for a rule run)


@lru_cache(maxsize=512)
def query_reads(text: str) -> tuple[frozenset | None, bool]:
    """What the query ``text`` can read, as ``(predicates, volatile)``: the set of predicates of the triples it can match, or ``None`` when it can match a
    triple of any predicate (a variable in predicate position, a negated property set, a path that can be of length zero: its answer depends on the
    nodes of the data, a triple term or annotation, a function that reads the data); and whether it is ``volatile`` (``BNODE()``, ``RAND()``, ``UUID()``,
    ``STRUUID()``, a blank node in the CONSTRUCT template: the same data gives other answers). The set is a superset: every IRI in a predicate position or path. Used to see that a rule whose
    inputs did not change would give what it gave (``rules._Run``); anything this does not understand is ``None``, so that nothing is assumed."""
    import pyoxigraph as ox

    from starlayer.sparql.parse_sparql import Node, parse_sparql

    predicates: set = set()
    anything = False
    volatile = False

    def path(item: Any) -> None:
        nonlocal anything
        if isinstance(item, ox.NamedNode):
            predicates.add(item)
        elif isinstance(item, Node) and item.kind in ("PathInverse", "PathSequence", "PathAlternative"):
            for value in item.f.values():
                for part in value if isinstance(value, (list, tuple)) else (value,):
                    path(part)
        elif isinstance(item, Node) and item.kind == "PathElt" and item.f.get("mod") == "+":
            path(item.f.get("path"))
        else:  # a zero-length path (``*``, ``?``), a negated set, or a form this does not know
            anything = True

    def walk(item: Any) -> None:
        nonlocal anything, volatile
        if isinstance(item, Node):
            if item.kind in _VOLATILE_KINDS:
                volatile = True
            elif item.kind in ("FunctionCall", "TripleTerm"):
                anything = True
            elif item.kind == "TriplePattern":
                if isinstance(item.f.get("p"), ox.Variable):
                    anything = True
                else:
                    path(item.f.get("p"))
            for value in item.f.values():
                walk(value)
        elif isinstance(item, (list, tuple)):
            for value in item:
                walk(value)

    def has_blank(item: Any) -> bool:
        if isinstance(item, ox.BlankNode):
            return True
        if isinstance(item, Node):
            return any(has_blank(value) for value in item.f.values())
        if isinstance(item, (list, tuple)):
            return any(has_blank(value) for value in item)
        return False

    ast = parse_sparql(text)
    for name, part in ast.f.items():
        if name != "template":  # (what a CONSTRUCT writes is not read: a rule is not made to see its own output as changed input)
            walk(part)
        elif has_blank(part):  # ... but a blank node in it is a new node in every run, so a run is never the same as the one before
            volatile = True
    return (None if anything else frozenset(predicates)), volatile


def check_query(plan: Plan, text: str, prebound: Iterable[str], *, ask: bool = False, construct: bool = False, pre_binding: bool = True) -> tuple[str, ...]:
    """Parse ``text`` with StarLayer's own SPARQL parser and reject what the spec forbids; return the projected variable names.

    Rejected: unparseable text; a SELECT where an ASK is required and vice versa; MINUS; SERVICE; a VALUES block that
    mentions a pre-bound variable (the draft's rule, SPARQL Appendix A; a VALUES over other variables is allowed, which
    is a DELIBERATE DEVIATION from the vendored W3C fixture ``unsupported-sparql-002`` and from pySHACL, both of which
    follow the older rule that forbids every VALUES); ``AS`` (BIND, or a SELECT expression) of a pre-bound variable.

    ``construct=True`` is for an ``sh:construct`` text (a rule): a CONSTRUCT query instead of a SELECT. ``pre_binding=False``
    is for a global rule, which has no pre-binding: the draft lifts the pre-binding limits for it (MINUS, VALUES, assignment),
    but SERVICE stays rejected because it would send a request from the shapes graph.

    The checks read the parser's AST; no rdflib parse is involved (running the query is a separate step)."""
    prebound = frozenset(prebound)
    key = ("checked", text, prebound, ask, construct, pre_binding)
    if key in plan.sparql_cache:
        return plan.sparql_cache[key]
    try:
        form, projected, constructs = _analyse(text)
    except Exception as exc:  # noqa: BLE001  (any parser failure means the shapes graph is ill-formed)
        raise ShapeError(f"SPARQL query does not parse: {exc}", kind="compile") from exc
    want = "ConstructQuery" if construct else "AskQuery" if ask else "SelectQuery"
    if form != want:
        if construct:
            raise ShapeError("sh:construct must be a CONSTRUCT query", kind="compile")
        raise ShapeError(f"expected a {want}, got {form}", kind="compile")  # str-ok: want is the query form name
    problem = forbidden_construct(constructs, prebound, pre_binding=pre_binding)
    if problem:
        raise ShapeError(problem, kind="compile")
    plan.sparql_cache[key] = projected
    return projected


# --------------------------------------------------------------------------------------------------------------------
# Running queries


def _var_name(variable: Any) -> str:
    """The name of a variable of the parser's AST (a ``pyoxigraph.Variable``)."""
    return variable.value


def run_query(
    graph: Any, text: str, init_bindings: Mapping[str, Term] | None = None, custom_functions: Mapping[Any, Any] | None = None
) -> Solutions:
    """Run ``text`` on ``graph`` through its ``sparql_query`` (every engine graph has one: Oxigraph runs the text).
    ``custom_functions`` maps function IRIs to Python callables."""
    return graph.sparql_query(text, init_bindings, custom_functions)


_PENDING = ("shacl-function-failure",)


def run_query_with_functions(ctx: Any, text: str, bindings: Mapping[str, Term]) -> Solutions:
    """``run_query`` on the data graph with the shapes graph's functions, then raises the first failure of a function body that is not
    a SPARQL error (see ``shacl_functions``); the engine's own queries all go through here. A query a function body runs has its own
    list, so it cannot clear the failure of the query around it."""
    outer = ctx.cache.get(_PENDING)
    pending: list[Exception] = []
    ctx.cache[_PENDING] = pending
    try:
        result = run_query(ctx.data, text, bindings, shacl_functions(ctx))
    finally:
        ctx.cache[_PENDING] = outer
    if pending:
        raise pending[0]
    return result


def shacl_functions(ctx: Any) -> dict[Any, Any]:
    """The shapes graph's ``sh:ListParameterExpressionFunction`` instances as callables by IRI, for the query being run
    (SPARQL Extensions 7.3: "SHOULD register a function"). The call's arguments become the scope ``0, 1, ...`` of the
    body expression, which must have exactly one output node, else the call is a SPARQL error (the function call gives no
    value). The (function, body) pairs are read once per plan (the shapes graph does not change during a run); the callables
    close over ``ctx`` and so are made once per run, because a plan can be shared by several data graphs. StarLayer's own functions
    (``builtin_functions.BUILTIN_FUNCTIONS``, ``stsh:``) are added to them, so a constraint a user writes can call them too."""
    cache = ctx.cache
    functions = cache.get(("shacl-functions",))
    if functions is not None:
        return functions
    shapes = ctx.shapes
    plan_cache = ctx.plan.sparql_cache
    pairs = plan_cache.get(("shacl-function-bodies",))
    if pairs is None:
        pairs = plan_cache[("shacl-function-bodies",)] = [
            (fn, body)
            for fn in shapes.subjects(RDF.type, SH.ListParameterExpressionFunction)
            if isinstance(fn, URIRef) and (body := next(iter(shapes.objects(fn, SH.bodyExpression)), None)) is not None
        ]
    from starlayer.shacl.engine.expressions import (
        evaluate_expression,
    )

    def make(fn: Term, body: Term) -> Any:
        def call(*args: Term) -> Term | None:
            if any(isinstance(a, BlankNode) for a in args):
                return None  # SPARQL-Related Features 7.3: an argument that is a blank node is an evaluation failure, hence an error
            try:
                # 7.3: "the focusNode passed into a custom SPARQL function based on a node expression is the IRI of the function"
                out = evaluate_expression(ctx, body, fn, {i: [a] for i, a in enumerate(args)})
            except (ExecutionError, ShapeError) as error:
                # Only an expression that cannot be evaluated (kind "expression") is a SPARQL error, so the call gives no value. Any
                # other failure (nesting, recursion, rule ..., a wrong shapes graph) must reach the caller, as it does when the same
                # body is evaluated directly. pyoxigraph turns any exception a custom function raises into an unbound value, so the
                # failure is kept for ``run_query_with_functions``, which raises it once the query has run.
                if not (isinstance(error, ExecutionError) and error.kind == "expression"):
                    pending = ctx.cache.get(_PENDING)
                    if pending is not None and not pending:
                        pending.append(error)
                return None
            return out[0] if len(out) == 1 else None

        return call

    functions = cache[("shacl-functions",)] = {**{fn: make(fn, body) for fn, body in pairs}, **BUILTIN_FUNCTIONS}
    return functions


class _Batch:
    """The rows of one SELECT already run for many focus nodes (``prefetch_select``): ``covered`` are the nodes it was run for, ``rows`` the rows of
    each node that has any."""

    __slots__ = ("variables", "rows", "covered")

    def __init__(self) -> None:
        self.variables: tuple[str, ...] = ()
        self.rows: dict[Term, list[dict[str, Term]]] = {}
        self.covered: set[Term] = set()


class _AskBatch:
    """The answers of one ASK already run for many (focus node, value node) pairs (``prefetch_ask``): ``covered`` are the pairs it was run for,
    ``true`` those it answered true for."""

    __slots__ = ("covered", "true")

    def __init__(self) -> None:
        self.covered: set[tuple[Term, Term]] = set()
        self.true: set[tuple[Term, Term]] = set()


_BATCH_SIZE = 5000  # focus nodes in one run: the VALUES block is written into every group of the query, so the text grows with this
BATCH_FALLBACKS = ("select-batch-fallbacks",)  # ctx.cache key: how many batches were refused or failed and are run node by node (tests read it)


def _constants_key(constants: Mapping[str, Term] | None) -> tuple:
    """The pre-bound variables other than ``?this`` / ``?value``, as part of the key of a batch: a batch is for one set of them."""
    return tuple(sorted((constants or {}).items(), key=lambda item: item[0]))


def _batchable(ctx: Any, text: str, *, ask: bool = False) -> bool:
    """Whether a batch of ``text`` may be run: reads are not being recorded (``extract_subgraph``), the graph can run one, and the query allows it."""
    return bool(ctx.memoize) and hasattr(ctx.data, "sparql_query_batch") and batch_blocker(text, ask) is None


def prefetch_select(ctx: Any, text: str, foci: Iterable[Term], constants: Mapping[str, Term] | None = None) -> None:
    """Run the SHACL SPARQL SELECT ``text`` once for many focus nodes, so ``run_select`` answers each from the result instead of running the query
    for each node. ``constants`` are the other pre-bound variables of the run (the parameters of a constraint component), the same for every node.
    Only for a query whose rows for one node do not depend on the others (``batch_blocker``), on a graph that can do it (``SparqlBatchCapable``),
    for IRI focus nodes, and not when reads are being recorded (``extract_subgraph``). Anything else, and any failure, leaves the node-by-node run
    to do what it always did (and to raise what it raises), so this changes how fast, never what."""
    if not _batchable(ctx, text):
        return
    key = ("select-batch", text, _constants_key(constants))
    batch = ctx.cache.get(key)
    if batch is None:
        batch = ctx.cache[key] = _Batch()
    todo = [f for f in dict.fromkeys(foci) if isinstance(f, URIRef) and f not in batch.covered]
    if len(todo) < 2:
        return
    try:
        check_query(ctx.plan, text, ("this", *(constants or {})))
    except ShapeError:
        return
    for start in range(0, len(todo), _BATCH_SIZE):
        chunk = todo[start : start + _BATCH_SIZE]
        try:
            found = run_query_batch_with_functions(ctx, text, "this", chunk, constants)
        except Exception:  # noqa: BLE001  (the node-by-node run raises it, for the node it belongs to)
            found = None
        if found is None:
            ctx.cache[BATCH_FALLBACKS] = ctx.cache.get(BATCH_FALLBACKS, 0) + 1
            return
        batch.variables, grouped = found
        batch.rows.update(grouped)
        batch.covered.update(chunk)


def _ask_as_select(text: str) -> str:
    """The ASK ``text`` as a SELECT of the pairs it holds for: the same pattern, ``SELECT DISTINCT ?this ?value`` in place of ``ASK``."""
    from starlayer.graph.execution.run import _mask

    m = re.search(r"(?i)\bASK\b", _mask(text))
    return text[: m.start()] + "SELECT DISTINCT $this $value" + text[m.end() :]  # type: ignore[union-attr]


def prefetch_ask(ctx: Any, text: str, pairs: Iterable[tuple[Term, Term]], constants: Mapping[str, Term] | None = None) -> None:
    """``prefetch_select`` for an ASK validator, which is run for each (focus node, value node) pair: the pattern is run once as a SELECT of ``?this``
    and ``?value`` over all the pairs, and a pair it gives a row for is a pair the ASK is true for. ``run_ask`` answers each covered pair from that.
    Pairs with a blank node, and everything ``prefetch_select`` leaves alone, are run one by one."""
    from starlayer.graph.execution.run import _has_blank

    if not _batchable(ctx, text, ask=True):
        return
    key = ("ask-batch", text, _constants_key(constants))
    batch = ctx.cache.get(key)
    if batch is None:
        batch = ctx.cache[key] = _AskBatch()
    todo = [p for p in dict.fromkeys(pairs) if p not in batch.covered and not _has_blank(p[0]) and not _has_blank(p[1])]
    if len(todo) < 2:
        return
    try:
        check_query(ctx.plan, text, ("this", "value", *(constants or {})), ask=True)
        select = _ask_as_select(text)
    except ShapeError:
        return
    for start in range(0, len(todo), _BATCH_SIZE):
        chunk = todo[start : start + _BATCH_SIZE]
        try:
            found = run_query_batch_with_functions(ctx, select, ("this", "value"), chunk, constants)
        except Exception:  # noqa: BLE001  (the one-by-one run raises it, for the pair it belongs to)
            found = None
        if found is None:
            ctx.cache[BATCH_FALLBACKS] = ctx.cache.get(BATCH_FALLBACKS, 0) + 1
            return
        batch.true.update(found[1])
        batch.covered.update(chunk)


def run_query_batch_with_functions(
    ctx: Any, text: str, name: str | tuple[str, ...], nodes: list, constants: Mapping[str, Term] | None = None
) -> tuple[tuple[str, ...], dict[Any, list[dict[str, Term]]]] | None:
    """``run_query_with_functions`` for ``sparql_query_batch``: the shapes graph's functions, and the first failure of a function body that is not a
    SPARQL error is raised once the query has run."""
    outer = ctx.cache.get(_PENDING)
    pending: list[Exception] = []
    ctx.cache[_PENDING] = pending
    try:
        result = ctx.data.sparql_query_batch(text, name, nodes, constants, shacl_functions(ctx))
    finally:
        ctx.cache[_PENDING] = outer
    if pending:
        raise pending[0]
    return result


def run_select(ctx: Any, text: str, bindings: Mapping[str, Term], *, require_this: bool = True) -> Solutions:
    """Check a SHACL SPARQL SELECT and run it on the data graph with ``bindings`` pre-bound.

    Raises ``ShapeError`` if ``check_query`` rejects the query or, unless ``require_this`` is false, it does not project
    ``?this``. A node the query was already run for (``prefetch_select``) is answered from that run.
    """
    projected = check_query(ctx.plan, text, bindings)
    if require_this and "this" not in projected:
        raise ShapeError(_MUST_PROJECT_THIS, kind="compile")
    node = bindings.get("this")
    if node is not None:
        batch = ctx.cache.get(("select-batch", text, _constants_key({k: v for k, v in bindings.items() if k != "this"})))
        if batch is not None and node in batch.covered:
            return Solutions(variables=batch.variables, rows=tuple(batch.rows.get(node, ())))
    return run_query_with_functions(ctx, text, bindings)


def run_ask(ctx: Any, text: str, bindings: Mapping[str, Term]) -> bool:
    """Check a SHACL SPARQL ASK and run it on the data graph with ``bindings`` pre-bound.

    A blank node (or a triple term containing one) can be pre-bound only in a SELECT, so then the query is run as a SELECT
    of the same pattern and any solution counts as true.
    """
    check_query(ctx.plan, text, bindings, ask=True)
    node, value = bindings.get("this"), bindings.get("value")
    if node is not None and value is not None:
        batch = ctx.cache.get(("ask-batch", text, _constants_key({k: v for k, v in bindings.items() if k not in ("this", "value")})))
        if batch is not None and (node, value) in batch.covered:
            return (node, value) in batch.true
    from starlayer.graph.execution.run import _has_blank, _mask

    if any(_has_blank(v) for v in bindings.values()):
        # A blank node can be pre-bound only in a SELECT query (the graph layer widens its projection): ask the same
        # pattern as a SELECT and read "any solution" as true.
        m = re.search(r"(?i)\bASK\b", _mask(text))
        select = text[: m.start()] + "SELECT (1 AS ?ask__)" + text[m.end() :]
        return bool(run_query_with_functions(ctx, select, bindings).rows)
    return bool(run_query_with_functions(ctx, text, bindings).boolean)


# --------------------------------------------------------------------------------------------------------------------
# $PATH, messages, solutions -> violations


def path_to_sparql(path: Path) -> str:
    """The SPARQL property-path text for a parsed ``sh:path``, with every composite parenthesised."""
    if path.kind == "pred":
        return f"<{path.iri.value}>"
    args = [path_to_sparql(a) for a in path.args]
    if path.kind == "inverse":
        return f"^({args[0]})"  # str-ok: args are SPARQL path strings
    if path.kind == "seq":
        return "(" + "/".join(args) + ")"
    if path.kind == "alt":
        return "(" + "|".join(args) + ")"
    suffix = {"zero_or_more": "*", "one_or_more": "+", "zero_or_one": "?"}[path.kind]
    return f"({args[0]}){suffix}"  # str-ok: args are SPARQL path strings


_PATH_VAR = re.compile(r"[$?]PATH\b")


def substitute_path(text: str, shape: Shape) -> str:
    """For a property shape, replace ``$PATH`` by the SPARQL form of ``sh:path``; node shapes leave it unbound."""
    if shape.path is None:
        return text
    return _PATH_VAR.sub(lambda _m: path_to_sparql(shape.path), text)


_TEMPLATE = re.compile(r"\{[?$]([A-Za-z_][A-Za-z0-9_]*)\}")


def fill_template(message: Term, values: Mapping[str, Term]) -> Term:
    """Replace ``{?var}`` / ``{$var}`` in a message literal by the lexical form of the variable's value."""
    if not isinstance(message, Literal):
        return message

    def one(m: re.Match) -> str:
        v = values.get(m.group(1))
        return m.group(0) if v is None else text_of(v)

    filled = _TEMPLATE.sub(one, message.value)
    if message.language:
        return Literal(filled, language=message.language, direction=message.direction)
    return Literal(filled, datatype=message.datatype)


def is_true(value: Term) -> bool:
    """Whether ``value`` is the boolean true: an ``xsd:boolean`` literal with lexical form ``true`` or ``1`` (SHACL SPARQL
    3.3.2: a failure needs ``true`` as the binding; the integer 1 and the strings "1" / "TRUE" are not it)."""
    return isinstance(value, Literal) and value.datatype == XSD.boolean and value.value in ("true", "1")


def violations_from_solutions(
    solutions: Solutions,
    *,
    shape: Shape,
    focus: Term,
    bindings: Mapping[str, Term],
    messages: Iterable[Term],
    source_constraint: Term = None,
    severity: Term = None,
    graph: Any = None,
    annotation_source: Term = None,
) -> list[Violation]:
    """One violation per solution: ``?this`` -> focus (the pre-bound node), ``?path`` (an IRI) -> sh:resultPath else the
    property shape's path, ``?value`` -> sh:value else (node shapes) the focus node, ``?message`` -> message else the
    given templates, filled. A solution with ``?failure true`` makes the whole validation fail."""
    messages = tuple(messages)
    out: list[Violation] = []
    for row in solutions.rows:
        failure = row.get("failure")
        if failure is not None and isinstance(failure, Literal) and is_true(failure):
            raise ExecutionError("a SPARQL constraint query reported ?failure true", kind="constraint-query")
        path_term = row.get("path")
        path = Path(kind="pred", iri=path_term, node=path_term) if isinstance(path_term, URIRef) else None
        value = row.get("value", None if shape.is_property else focus)
        if "message" in row:
            msgs: tuple[Term, ...] = (row["message"],)
        else:
            known = {**bindings, **row}
            msgs = tuple(fill_template(m, known) for m in messages)
        annotations = (
            result_annotations(graph, annotation_source, row) if graph is not None and annotation_source is not None else ()
        )
        out.append(
            Violation(
                value=value,
                path=path,
                messages=msgs,
                source_constraint=source_constraint,
                severity=severity,
                annotations=annotations,
            )
        )
    return out


def _local_name(prop: Term) -> str:
    """The local name of an IRI: what follows its last ``#`` or ``/``."""
    iri = prop.value if isinstance(prop, URIRef) else ""
    return iri[max(iri.rfind("#"), iri.rfind("/")) + 1 :]


def result_annotations(graph: Any, source: Term, row: Mapping[str, Term]) -> tuple[tuple[Term, Term], ...]:
    """``sh:resultAnnotation`` of a ``sh:sparql`` constraint or a SELECT validator (SHACL 1.2 SPARQL-Related Features):
    each annotation has one ``sh:annotationProperty``. Its value is the solution row's binding of the variable named by
    ``sh:annotationVarName`` (by default the local name of the property); where that variable is unbound, every
    ``sh:annotationValue`` is used instead. Entries without exactly one property are ignored, as the old validator does."""
    out: list[tuple[Term, Term]] = []
    for ann in graph.objects(source, SH.resultAnnotation):
        props = list(graph.objects(ann, SH.annotationProperty))
        if len(props) != 1:
            continue
        names = list(graph.objects(ann, SH.annotationVarName))
        name = text_of(names[0]) if names else _local_name(props[0])
        value = row.get(name)
        if value is not None:
            out.append((props[0], value))
            continue
        for fixed in graph.objects(ann, SH.annotationValue):
            out.append((props[0], fixed))
    return tuple(out)


# --------------------------------------------------------------------------------------------------------------------
# SPARQL node expressions (sh:select, sh:sparqlExpr)


def _single_string(graph: Any, node: Term, pred: Term) -> str:
    values = list(graph.objects(node, pred))
    if len(values) != 1 or not isinstance(values[0], Literal):
        raise ShapeError(f"{node!r}: exactly one string literal {text_of(pred)} is required", kind="compile")
    return values[0].value


_VARNAME = re.compile(r"[\w][\w·̀-ͯ‿⁀]*")  # SPARQL VARNAME, close enough: PN_CHARS_U | digit, then more
_RESULT_ALIAS = "sparqlExpr__result"


def _scope_variable(name: Any) -> str:
    """SPARQL variable for a scope entry: a string as is; an integer n is ``arg<n>``; a parameter path IRI its local name."""
    if isinstance(name, int):
        return f"arg{name}"
    if isinstance(name, URIRef):
        iri = name.value
        return iri[max(iri.rfind("#"), iri.rfind("/")) + 1 :]
    return str(name)


def eval_node_expression(ctx: Any, expr: Term, focus: Term | None, scope: Mapping[str, list] | None = None) -> list[Term]:
    """Output nodes of a ``sh:select`` or ``sh:sparqlExpr`` expression (called by ``expressions.py`` for those two
    operators; every other kind is evaluated there). ``this`` is pre-bound to ``focus`` when there is one, and every
    scope variable with exactly one value is pre-bound under its name (``sh:expression`` binds ``value``)."""
    from starlayer.shacl.engine.expressions import scope_nodes

    plan = ctx.plan
    graph = plan.shapes_graph
    bindings = {}
    for key, value in (scope or {}).items():
        name = _scope_variable(key)
        # SPARQL-Related Features 6.1 / 6.2: a scope variable called "this", or whose name is no SPARQL VARNAME, is a failure
        if name == "this" or not _VARNAME.fullmatch(name):
            raise ExecutionError(f"the scope variable {name!r} cannot be a SPARQL variable of a sparql expression", kind="expression")
        nodes = scope_nodes(ctx, value, focus)
        if len(nodes) == 1:
            bindings[name] = nodes[0]
    if focus is not None:
        bindings["this"] = focus
    if (expr, SH.select, None) in graph:
        text = with_prefixes(plan, expr, _single_string(graph, expr, SH.select))
        projected = check_query(plan, text, bindings)
        if len(projected) != 1:
            raise ShapeError(f"{expr!r}: a select expression must project exactly one variable", kind="compile")
        var = projected[0]
    elif (expr, SH.sparqlExpr, None) in graph:
        body = _single_string(graph, expr, SH.sparqlExpr)
        # a newline before AS: a body may end in a # comment; the alias cannot collide with a scope variable called ``result``
        text = with_prefixes(plan, expr, f"SELECT ({body}\n AS ?{_RESULT_ALIAS}) WHERE {{}}")
        check_query(plan, text, bindings)
        var = _RESULT_ALIAS
    else:
        raise ShapeError(f"{expr!r}: not a SPARQL node expression", kind="compile")
    rows = run_query_with_functions(ctx, text, bindings).rows
    return [row[var] for row in rows if var in row]
