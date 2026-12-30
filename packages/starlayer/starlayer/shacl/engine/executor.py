"""Focus nodes, value nodes and constraint dispatch. No global state; everything flows through ``Context``."""

from __future__ import annotations

import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from typing import Any

from starlayer.errors import ExecutionError, ShapeError, reraise_unless
from starlayer.shacl.engine.deactivation import any_true, deactivated_at
from starlayer.shacl.engine.dynamic import Dynamic, mark
from starlayer.shacl.engine.expressions import evaluate_expression
from starlayer.shacl.engine.naming import add_where
from starlayer.shacl.engine.paths import eval_path
from starlayer.shacl.engine.plan import (
    SH,
    Path,
    Plan,
    Shape,
    Term,
    condition_shapes,
    most_severe,
)
from starlayer.shacl.engine.targets import focus_nodes
from starlayer.shacl.engine.terms import RDFS, Literal, engine_view, unmask


@dataclass(frozen=True)
class Result:
    """A single SHACL validation result; also used for nested ``sh:detail`` results."""

    focus: Term
    path: Path | None
    value: Term
    has_value: bool
    component: Term
    shape: Term
    severity: Term
    messages: tuple[Any, ...] = ()
    messages_stated: bool = False  # the messages are the constraint's own sh:message (a reifier annotation): kept, not replaced by generic wording
    source_constraint: Term = None
    annotations: tuple[tuple[Any, Any], ...] = ()  # (property, value) pairs: sh:resultAnnotation
    details: tuple[Result, ...] = ()  # nested results reported as sh:detail (SHACL 1.2 Core 6.9.2.6); never block conformance
    computed: tuple = ()  # ((parameter, values), ...): the parameters a node expression computed for this result (Dynamic SHACL); the wording reads them, not the shapes graph


@dataclass
class Context:
    """What a component function sees: ``data`` (the data graph view), ``shapes`` (the shapes graph view), ``plan``."""

    data: Any
    plan: Plan
    abort_on_first: bool = False  # stop at the first shape that produces a result (and the first component within it)
    max_validation_depth: int | None = None  # bound on shape nesting; exceeding it raises ShapeError (failure)
    _active: dict = field(default_factory=dict)  # (shape, node) pairs being evaluated -> sh:not crossings at entry
    _negations: int = 0  # sh:not crossings on the current evaluation stack
    _depth: int = 0
    _focus_cache: dict = field(default_factory=dict)
    recursion_revisits: int = 0  # times conforms() re-entered a (shape, node) pair already being evaluated
    cache: dict = field(default_factory=dict)  # per-run memo for components (keyed by the component's own tuple)
    _detail_memo: dict = field(default_factory=dict)  # (shape, node) -> the results reported as sh:detail (assumption-free only)
    _conforms_memo: dict = field(default_factory=dict)  # (shape, node) -> (bool, nesting height), assumption-free only
    _peak: int = 0  # deepest ``_depth`` at which a shape was entered since the enclosing conforms() started
    memoize: bool = True  # False: every conformance check is evaluated, so every triple it reads is read (extract_subgraph records reads)
    _assumed: int = 0  # how many times a re-entry assumed 'conforms' (the greatest-fixpoint reading) so far
    subclass_of_in_shapes_graph: bool = False  # SHACL 1.2 Core "Graph for rdfs:subClassOf Triples": read rdfs:subClassOf from the shapes graph too

    def __post_init__(self) -> None:
        """Wrap the data graph in the engine's term view."""
        self.data = engine_view(self.data, "data graph", data=True)

    @property
    def shapes(self) -> Any:
        """The plan's shapes graph, as an engine term view."""
        return self.plan.shapes_graph

    def superclasses_of(self, cls: Term) -> Iterator[Term]:
        """The direct ``rdfs:subClassOf`` objects of ``cls``: in the data view, and with ``subclass_of_in_shapes_graph`` in the
        shapes graph too. ``rdf:type`` is always read from the data view alone."""
        yield from self.data.objects(cls, RDFS.subClassOf)
        if self.subclass_of_in_shapes_graph:
            yield from self.shapes.objects(cls, RDFS.subClassOf)

    def subclasses_of(self, cls: Term) -> Iterator[Term]:
        """The direct ``rdfs:subClassOf`` subjects of ``cls``, read as :meth:`superclasses_of` reads."""
        yield from self.data.subjects(RDFS.subClassOf, cls)
        if self.subclass_of_in_shapes_graph:
            yield from self.shapes.subjects(RDFS.subClassOf, cls)

    def shape(self, node: Term) -> Shape:
        """The built shape for ``node``; delegates to the plan."""
        return self.plan.shape(node)

    def conforms(self, shape_node: Term, node: Term, *, negated: bool = False) -> bool:
        """True if ``node`` has no validation result against the shape.

        SHACL 1.2 Core 6.7.3: "The validation with recursive shapes is not defined in SHACL and is left to SHACL
        processor implementations." Choice made here: a re-entry on the same (shape, node) pair is assumed to conform
        (the greatest-fixpoint reading, as the removed pySHACL-era validator did), except when the cycle passes through ``sh:not``
        (``negated=True`` callers). Such a cycle is not stratified: it has no fixpoint (odd number of negations) or
        several (even number: ``ex:N sh:not [ sh:not [ ... sh:node ex:N ] ]`` is consistent both as conforming and as
        violating), so the answer would depend on evaluation order. It raises ``ShapeError`` (a validation failure).
        A cycle that meets the data only at positive links (sh:node, sh:property, sh:and, sh:or) keeps 'conforms'.
        """
        key = (shape_node, node)
        memo = self._conforms_memo.get(key) if self.memoize else None
        if memo is not None:
            limit = self.max_validation_depth
            # The evaluation entered shapes up to ``height`` levels below its start; replayed here it must not cross the
            # depth limit, else fall through and evaluate (which raises exactly as it would have without the memo).
            if limit is None or self._depth + memo[1] < limit:
                self._peak = max(self._peak, self._depth + memo[1])
                return memo[0]
        if key in self._active:
            self.recursion_revisits += 1
            if self._negations != self._active[key]:
                raise ExecutionError(f"recursive shape {shape_node!r} reaches itself on {node!r} through sh:not", kind="recursion")
            self._assumed += 1
            return True
        self._active[key] = self._negations
        if negated:
            self._negations += 1
        assumed_before = self._assumed
        start = self._depth
        outer_peak = self._peak
        self._peak = start
        try:
            answer = not validate_shape_at(self, self.shape(shape_node), node)
            height = self._peak - start
        finally:
            self._peak = max(outer_peak, self._peak)
            if negated:
                self._negations -= 1
            del self._active[key]
        # Memoise only an answer that did not lean on a recursion assumption, so it does not depend on which (shape, node)
        # pairs happened to be active. Its nesting height is kept so max_validation_depth is still enforced on replay.
        if self.memoize and self._assumed == assumed_before:
            self._conforms_memo[key] = (answer, height)
        return answer

    def detail_results(self, shape_node: Term, node: Term) -> tuple[Result, ...]:
        """The results of validating ``node`` against ``shape_node``, for use as ``sh:detail`` of an enclosing result. A
        (shape, node) pair already being evaluated yields none (the recursion assumption of ``conforms`` applies)."""
        key = (shape_node, node)
        if key in self._active:
            return ()
        memoise = self.memoize and self._negations == 0 and not self._active  # only an answer that leaned on no recursion assumption is reusable
        if memoise and key in self._detail_memo:
            return self._detail_memo[key]
        self._active[key] = self._negations
        try:
            results = tuple(validate_shape_at(self, self.shape(shape_node), node))
        finally:
            del self._active[key]
        if memoise:
            self._detail_memo[key] = results
        return results

    def shape_focus(self, shape: Shape) -> list[Term]:
        """The shape's focus nodes, cached (cross-node components such as sh:uniqueValuesFor need the whole set)."""
        if shape.node not in self._focus_cache:
            self._focus_cache[shape.node] = focus_nodes(
                self.data,
                self.plan.shapes_graph,
                shape.targets,
                self.conforms,
                lambda expr, shape_node=shape.node: self.target_expression(expr, shape_node),
                self.subclasses_of,
                self.shape,
            )
        return self._focus_cache[shape.node]

    def value_nodes(self, shape: Shape, focus: Term) -> list[Term]:
        """Path values, plus ``sh:values`` outputs, plus (only if that is still empty) ``sh:defaultValue`` outputs. An
        expression that fails on this focus node contributes no values."""
        if shape.path is None:
            return [focus]
        nodes = eval_path(self.data, shape.path, focus)
        if shape.values:
            nodes = list(dict.fromkeys([*nodes, *self._expression_values(shape.values, focus)]))
        if not nodes and shape.default_values:
            nodes = list(dict.fromkeys(self._expression_values(shape.default_values, focus)))
        return nodes

    def _expression_values(self, exprs: tuple, focus: Term | None) -> list[Term]:
        out: list[Term] = []
        for expr in exprs:
            try:
                out.extend(evaluate_expression(self, expr, focus))
            except ExecutionError as error:
                reraise_unless(error, "expression")
        return out

    def target_expression(self, expr: Term, shape_node: Term) -> list[Term]:
        """Focus nodes of a node-expression target (``sh:targetNode [ shnex:... ]``). Core 3.1.3.1: "the output nodes of
        evalExpr(expr, data graph, s, {}) are targets", so the focus node during evaluation is the shape ``s``."""
        return self._expression_values((expr,), shape_node)


def _deactivated(shape: Shape, pred: Term, value: Term) -> bool:
    a = shape.annotations.get((pred, value))
    return bool(a and a["deactivated"])


def _meets_conditions(ctx: Context, shape: Shape, focus: Term) -> bool:
    """Whether the focus node conforms to every ``sh:condition`` of the shape (SHACL 1.2 Core 3.1.7). Conditions are checked
    against the focus node itself, for a property shape too, here where every route to a shape (a target, ``sh:node``,
    ``sh:property``, ``sh:not``, conformance checks) passes. A failure while checking a condition propagates, so it is a
    failure of the shape."""
    key = ("conditions", shape.node)
    conditions = ctx.cache.get(key)
    if conditions is None:
        conditions = ctx.cache[key] = condition_shapes(ctx.shapes, shape.conditions, lambda c: ctx.shape(c).deactivated)
    return all(ctx.conforms(c, focus) for c in conditions)


def validate_shape_at(ctx: Context, shape: Shape, focus: Term) -> list[Result]:
    """Validate one focus node against a shape and its property shapes.

    A deactivated shape yields no results. Entering a shape beyond ``ctx.max_validation_depth`` raises an ``ExecutionError`` of kind ``"limit"``.
    """
    if shape.deactivated or deactivated_at(ctx, shape, focus):
        return []
    if shape.conditions and not _meets_conditions(ctx, shape, focus):
        return []
    limit = ctx.max_validation_depth
    if limit is not None and ctx._depth >= limit:
        raise ExecutionError(f"Validation path too deep: more than {limit} nested shapes at {shape.node!r} (depth {int(ctx._depth)}, limit {limit})", kind="limit", context="validation path depth")
    if ctx._depth > ctx._peak:
        ctx._peak = ctx._depth
    ctx._depth += 1
    try:
        try:
            return _validate_shape_at(ctx, shape, focus)
        except (ShapeError, ExecutionError) as error:
            raise add_where(error, ctx.plan.shapes_graph, shape.node) from None
    finally:
        ctx._depth -= 1


# The parameter whose own annotation wins when one constraint has several triples (SHACL 1.2 Core: an annotation may sit on
# any triple of the constraint). Components not listed here have no primary: their triples count equally.
_PRIMARY = {
    SH.QualifiedMinCountConstraintComponent: SH.qualifiedMinCount,
    SH.QualifiedMaxCountConstraintComponent: SH.qualifiedMaxCount,
    SH.ClosedConstraintComponent: SH.closed,
    SH.PatternConstraintComponent: SH.pattern,
    SH.ReifierShapeConstraintComponent: SH.reifierShape,
}


def _effective(spec: Any, shape: Shape, triples: list) -> tuple[Term, tuple, tuple]:
    """(severity, messages, deactivation expressions) of a constraint made of these (parameter, value) triples: the primary
    parameter's severity if it has one, else the most severe stated, else the shape's; the messages of every triple, united."""
    primary = _PRIMARY.get(spec.iri)
    infos = [(p, a) for p, v in triples if (a := shape.annotations.get((p, v)))]
    severity = (
        most_severe(a["severity"] for p, a in infos if p == primary)
        or most_severe(a["severity"] for p, a in infos)
        or shape.severity
    )
    messages = tuple(dict.fromkeys(m for _p, a in infos for m in a["messages"]))
    exprs = tuple(dict.fromkeys(e for _p, a in infos for e in a["exprs"]))
    return severity, messages, exprs


def constraints_of(plan: Any, shape: Shape) -> list:
    """The ``(spec, present parameters, severity, messages, deactivation expressions)`` constraints that apply to ``shape``:
    independent of the focus node (the expressions are evaluated per focus node).

    A component with several parameters is one constraint, annotated on any of its triples (a literal ``sh:deactivated`` on one
    of them deactivates it). A component with one parameter has one constraint per value, so values with different annotations
    run separately and values with equal annotations run together."""
    out = []
    for spec in plan.components():
        present = {p: shape.params[p] for p in spec.predicates if shape.params.get(p)}
        if not present or not all(r in present for r in spec.required):
            continue
        if len(spec.predicates) > 1:
            triples = [(p, v) for p, vs in present.items() for v in vs]
            if any(_deactivated(shape, p, v) for p, v in triples):
                continue
            out.append((spec, mark(plan.shapes_graph, present), *_effective(spec, shape, triples)))
            continue
        (pred,) = spec.predicates
        groups: dict = {}
        for v in present[pred]:
            if not _deactivated(shape, pred, v):
                groups.setdefault(_effective(spec, shape, [(pred, v)]), []).append(v)
        out.extend((spec, mark(plan.shapes_graph, {pred: tuple(vs)}), *eff) for eff, vs in groups.items())
    return out


def _shape_components(ctx: Context, shape: Shape) -> list:
    """``constraints_of`` the shape, computed once per shape per run."""
    key = ("components", shape.node)
    cached = ctx.cache.get(key)
    if cached is None:
        cached = ctx.cache[key] = constraints_of(ctx.plan, shape)
    return cached


def _restated(details: tuple, shape: Shape, severity: Term, messages: tuple) -> tuple:
    """The detail results a component built for this shape (unique members) carry the shape's severity and messages; they take
    the constraint's own when it has them. Details of other shapes are left alone."""
    if not details or (severity == shape.severity and not messages):
        return details
    return tuple(
        replace(d, severity=severity, messages=messages or d.messages, messages_stated=bool(messages) or d.messages_stated)
        if d.shape == shape.node
        else d
        for d in details
    )


def _references(ctx: Context, shape: Shape) -> list[Term]:
    """The shapes ``shape`` asks its value nodes to conform to, whichever of them is always asked: ``sh:node``, ``sh:not``, ``sh:qualifiedValueShape`` and the members
    of ``sh:and`` and ``sh:xone``. ``sh:or`` is left out: it stops at the first member a value node conforms to, so the others may never be asked about it."""
    from starlayer.shacl.engine.components.core_shape_based import _run_lists

    out: list[Term] = []
    for predicate in (SH.node, SH["not"], SH.qualifiedValueShape):
        out.extend(shape.params.get(predicate, ()))
    for predicate in (SH["and"], SH.xone):
        for members in _run_lists(ctx, shape.params.get(predicate, ()), f"sh:{predicate.value.rsplit('#', 1)[-1]}"):
            out.extend(members)
    return [t for t in out if not isinstance(t, Literal)]


def _worth_reading_ahead(ctx: Context, node: Term, visiting: frozenset = frozenset()) -> bool:
    """Whether the shape ``node``, or a shape it leads to (its property shapes, the shapes it refers to), has a component that can work on many focus
    nodes at once. Read once per shape per run; a shape that is only reached again on the way is not counted twice."""
    key = ("prefetch-worth", node)
    found = ctx.cache.get(key)
    if found is not None:
        return found
    if node in visiting:
        return False
    shape = ctx.shape(node)
    answer = any(spec.prefetch is not None for spec, *_ in _shape_components(ctx, shape))
    if not answer:
        inside = visiting | {node}
        answer = any(_worth_reading_ahead(ctx, ps, inside) for ps in shape.property_shapes) or any(
            _worth_reading_ahead(ctx, t, inside) for t in _references(ctx, shape)
        )
    if not visiting:  # (only a result for the shape asked about is final: below it, a shape on the way back to itself said no for want of the answer)
        ctx.cache[key] = answer
    return answer


def _prefetch(ctx: Context, starts: list[tuple[Shape, list]]) -> None:
    """Tell the components of the shapes of ``starts`` (each with its focus nodes), of their property shapes (a node shape's are checked at the same focus
    nodes) and of the shapes their value nodes must conform to, the focus nodes they are about to be asked about one by one, so a component that can do
    the work for all of them at once does it once (``ComponentSpec.prefetch``). A shape reached from several places is told all its nodes together. Nothing
    here decides a result: a component that does nothing, or fails, is asked node by node as it always was."""
    try:
        wanted: dict[Term, dict[Term, None]] = {}
        queue: list[tuple[Shape, list]] = [(shape, list(foci)) for shape, foci in starts]
        while queue:
            current, more = queue.pop()
            have = wanted.setdefault(current.node, {})
            fresh = [f for f in more if f not in have]
            if not fresh:
                continue
            have.update(dict.fromkeys(fresh))
            if current.path is None:  # (a property shape's own property shapes are checked at its value nodes, not at these)
                for ps in current.property_shapes:
                    link = current.annotations.get((SH.property, ps))
                    pshape = ctx.shape(ps)
                    if not pshape.deactivated and not (link and link["deactivated"]):
                        queue.append((pshape, fresh))
            reached = [ctx.shape(t) for t in _references(ctx, current) if _worth_reading_ahead(ctx, t)]
            reached = [t for t in reached if not t.deactivated]
            if reached:  # the value nodes are what the shapes it refers to are asked about
                values = list(dict.fromkeys(v for f in fresh for v in ([f] if current.path is None else ctx.value_nodes(current, f))))
                queue.extend((t, values) for t in reached)
        for node, nodes in wanted.items():
            if len(nodes) < 2:
                continue
            target = ctx.shape(node)
            for spec, present, _severity, _messages, _exprs in _shape_components(ctx, target):
                if spec.prefetch is not None:
                    spec.prefetch(ctx, target, present, list(nodes))
    except (ShapeError, ExecutionError):
        pass  # (the node-by-node run raises it, where it applies)


def _validate_shape_at(ctx: Context, shape: Shape, focus: Term) -> list[Result]:
    values = ctx.value_nodes(shape, focus)
    out: list[Result] = []
    for spec, present, severity, messages, exprs in _shape_components(ctx, shape):
        if exprs and any_true(ctx, exprs, focus):
            continue
        computed = ()
        if type(present) is Dynamic:
            present = present.resolve(ctx, spec, shape, focus)
            computed = present.computed
        for v in spec.fn(ctx, shape, present, focus, tuple(values)) or ():
            out.append(
                Result(
                    focus=focus,
                    path=v.path if v.path is not None else shape.path,
                    value=v.value,
                    has_value=v.value is not None,
                    component=v.component or spec.iri,
                    shape=shape.node,
                    severity=v.severity or severity,
                    messages=messages or v.messages or shape.messages or ((unmask(v.message),) if v.message else ()),
                    messages_stated=bool(messages),
                    source_constraint=v.source_constraint,
                    annotations=v.annotations,
                    details=_restated(v.details, shape, severity, messages),
                    computed=computed,
                )
            )
        if out and ctx.abort_on_first:
            return out
    for ps in shape.property_shapes:
        if out and ctx.abort_on_first:
            break
        link = shape.annotations.get((SH.property, ps))
        if link and (link["deactivated"] or (link["exprs"] and any_true(ctx, link["exprs"], focus))):
            continue
        pshape = ctx.shape(ps)
        for value in values:
            out.extend(validate_shape_at(ctx, pshape, value))
    return out


_FRAMES_PER_SHAPE_LEVEL = 12  # an upper estimate: a plain sh:node chain costs 5
_UNBOUNDED_RECURSION_LIMIT = 20_000

_limit_lock = threading.Lock()
_limit_users = 0
_limit_original = 0


@contextmanager
def _recursion_room(wanted: int) -> Iterator[None]:
    """Raise the interpreter's recursion limit to ``wanted`` for the duration of a run. The limit is process-wide, so
    concurrent runs share one raise and the last one out restores the original; only the main thread raises it (a
    secondary thread's stack is smaller), and there too a too-deep chain ends as a ShapeError."""
    global _limit_users, _limit_original
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    with _limit_lock:
        if _limit_users == 0:
            _limit_original = sys.getrecursionlimit()
        _limit_users += 1
        sys.setrecursionlimit(max(sys.getrecursionlimit(), wanted))
    try:
        yield
    finally:
        with _limit_lock:
            _limit_users -= 1
            if _limit_users == 0:
                sys.setrecursionlimit(_limit_original)


def run(
    plan: Plan,
    data: Any,
    *,
    abort_on_first: bool = False,
    max_validation_depth: int | None = None,
    stats: dict | None = None,
    subclass_of_in_shapes_graph: bool = False,
    focus_filter: Any = None,
) -> list[Result]:
    """Validate every declared shape. ``stats`` (optional) receives ``recursion_revisits`` for the run's diagnostics.

    ``focus_filter`` (a set of nodes) keeps only the focus nodes in it, after each shape's targets are resolved: resolving them is
    what decides which nodes a shape reaches (a node-expression target is evaluated over the whole graph), so cutting the targets
    earlier would change what is checked. Cross-node components still see the whole target set.

    Each shape nesting level costs several interpreter frames, so the recursion limit is raised to fit the documented
    ``max_validation_depth`` (``None``: a generous fixed allowance): the bound, not the interpreter's default limit, is
    what stops a deep chain. A chain that still exhausts the stack is a ShapeError, not a RecursionError.
    """
    ctx = Context(
        data=data,
        plan=plan,
        abort_on_first=abort_on_first,
        max_validation_depth=max_validation_depth,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
    )
    results: list[Result] = []
    wanted = _UNBOUNDED_RECURSION_LIMIT if max_validation_depth is None else max_validation_depth * _FRAMES_PER_SHAPE_LEVEL + 1000
    try:
        with _recursion_room(wanted):
            if ctx.memoize and not abort_on_first:  # (an early exit would waste what is read ahead; reads being recorded must be the node's own)
                try:  # (a shape whose focus nodes cannot be found is reached, and fails, in the loop below, where it always did)
                    _prefetch(
                        ctx,
                        [
                            (shape, [f for f in ctx.shape_focus(shape) if focus_filter is None or f in focus_filter])
                            for shape in (plan.shape(node) for node in plan.all_shape_nodes())
                            if not shape.deactivated
                        ],
                    )
                except (ShapeError, ExecutionError):
                    pass
            for node in plan.all_shape_nodes():
                shape = plan.shape(node)
                if shape.deactivated:
                    continue
                foci = [f for f in ctx.shape_focus(shape) if focus_filter is None or f in focus_filter]
                for focus in foci:
                    results.extend(validate_shape_at(ctx, shape, focus))
                    if results and abort_on_first:
                        return results
        return results
    except RecursionError as exc:
        raise ExecutionError("Validation path too deep: the shapes nest more deeply than the interpreter's recursion limit allows", kind="limit", context="validation path depth") from exc
    finally:
        if stats is not None:
            stats["recursion_revisits"] = ctx.recursion_revisits
