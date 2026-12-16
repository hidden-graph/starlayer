"""SPARQL-based constraint components (SHACL 1.2 SPARQL-Related Features, section 4), declared in the shapes graph.

``declared_components(plan)`` reads every ``sh:ConstraintComponent`` (including instances of its ``rdfs:subClassOf``
subclasses) that has ``sh:parameter`` declarations and returns one ``ComponentSpec`` per component, to be added to the
plan's registry. A shape uses a component when it has a value for each non-optional parameter (the parameter's
``sh:path`` is the predicate). A component with one parameter gets one constraint per value, all of which apply (Core 2.1.1); a component that
declares more than one parameter, optional ones too, refuses a shape with more than one value for any of them (``check_parameter_counts``).

Validator choice: node shapes use ``sh:nodeValidator`` else ``sh:validator``; property shapes use
``sh:propertyValidator`` else ``sh:validator``; no validator means the constraint is ignored. An ASK validator runs once
per value node with ``$this`` / ``$value`` pre-bound and a violation when it returns false. A SELECT validator runs once
per focus node, ``$this`` pre-bound (and ``$PATH`` substituted on property shapes). Parameters are pre-bound by the local
name of their path; an absent optional parameter is left unbound. ``sh:labelTemplate`` is not used for results.
"""

from __future__ import annotations

import itertools
import re
from typing import Any

from starlayer.errors import ShapeError
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl.engine.components.registry import (
    REGISTRY,
    ComponentSpec,
    Violation,
)
from starlayer.shacl.engine.plan import SH, Plan, Shape, Term
from starlayer.shacl.engine.sparql_support import (
    fill_template,
    is_true,
    prefetch_ask,
    prefetch_select,
    run_ask,
    run_select,
    substitute_path,
    violations_from_solutions,
    with_prefixes,
)
from starlayer.shacl.engine.terms import RDF, RDFS
from starlayer.shacl.engine.terms import NamedNode as URIRef

_RESERVED = {"this", "path", "PATH", "value", "message", "failure"}
_VARNAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _subclass_closure(graph: Any, root: Term) -> list[Term]:
    seen: dict = {root: None}
    queue = [root]
    while queue:
        for sub in graph.subjects(RDFS.subClassOf, queue.pop()):
            if sub not in seen:
                seen[sub] = None
                queue.append(sub)
    return list(seen)


def _local_name(iri: Term) -> str:
    return re.split(r"[#/]", iri.value)[-1]


def _parameters(graph: Any, comp: Term, *, allow_all_optional: bool = False) -> list[tuple[URIRef, str, bool]]:
    """(path predicate, variable name, optional) per ``sh:parameter`` of the component, or of a SPARQL rule template, whose
    parameters may all be optional (``allow_all_optional``; a constraint component needs one that is not)."""
    out: list[tuple[URIRef, str, bool]] = []
    for param in graph.objects(comp, SH.parameter):
        paths = list(graph.objects(param, SH.path))
        if len(paths) != 1 or not isinstance(paths[0], URIRef):
            raise ShapeError(f"{param!r}: a parameter needs exactly one IRI sh:path", kind="compile")
        name = _local_name(paths[0])
        if not _VARNAME.match(name) or name in _RESERVED:
            raise ShapeError(f"{param!r}: {name!r} is not a usable parameter name", kind="compile")
        optionals = list(graph.objects(param, SH.optional))
        if len(optionals) > 1:
            raise ShapeError(f"{param!r}: more than one sh:optional", kind="compile")
        out.append((paths[0], name, bool(optionals) and is_true(optionals[0])))
    if len({n for _p, n, _o in out}) != len(out):
        raise ShapeError(f"{comp!r}: two parameters have the same name", kind="compile")
    if out and all(opt for _p, _n, opt in out) and not allow_all_optional:
        raise ShapeError(f"{comp!r}: a constraint component needs at least one non-optional parameter", kind="compile")
    return out


def _validator(graph: Any, comp: Term, shape: Shape) -> Term | None:
    first = SH.propertyValidator if shape.is_property else SH.nodeValidator
    for pred in (first, SH.validator):
        found = list(graph.objects(comp, pred))
        if found:
            return found[0]
    return None


def _validator_of(ctx, comp: Term, shape: Shape) -> Term | None:
    """``_validator``, read once per component and kind of shape per run (the shapes graph does not change during one)."""
    key = ("validator-of", comp, shape.is_property)
    if key not in ctx.cache:
        ctx.cache[key] = _validator(ctx.shapes, comp, shape)
    return ctx.cache[key]


def _prepared(ctx, comp: Term, validator: Term, shape: Shape) -> tuple[list, bool, str]:
    """What a validator needs per focus node, read once per run: ``(its messages, whether it is an ASK, its query text)``. The text of a SELECT validator has
    ``$PATH`` replaced by the path of ``shape``, so it is kept for each shape."""
    key = ("validator-prepared", comp, validator, shape.node)
    prepared = ctx.cache.get(key)
    if prepared is None:
        graph = ctx.shapes
        messages = list(graph.objects(validator, SH.message)) or list(graph.objects(comp, SH.message))
        asks = list(graph.objects(validator, SH.ask))
        selects = list(graph.objects(validator, SH.select))
        if len(asks) + len(selects) != 1:
            raise ShapeError(f"{validator!r}: a validator needs exactly one sh:ask or sh:select", kind="compile")
        text = with_prefixes(ctx.plan, validator, asks[0].value) if asks else substitute_path(with_prefixes(ctx.plan, validator, selects[0].value), shape)
        prepared = ctx.cache[key] = (messages, bool(asks), text)
    return prepared


def _make_fn(comp: Term, params: list[tuple[URIRef, str, bool]]):
    def fn(ctx, shape: Shape, present, focus: Term, values: tuple):
        validator = _validator_of(ctx, comp, shape)
        if validator is None:
            return []
        choices = [list(present.get(pred, ())) or [None] for pred, _n, _o in params]
        out: list[Violation] = []
        for combo in itertools.product(*choices):
            bound = {name: v for (_p, name, _o), v in zip(params, combo, strict=True) if v is not None}
            out.extend(_run_validator(ctx, comp, validator, shape, focus, values, bound))
        return out

    return fn


def _make_queries(comp: Term, params: list[tuple[URIRef, str, bool]]):
    def queries(ctx, shape: Shape, present, focus: Term, values: tuple) -> list[tuple[str, dict]]:
        graph = ctx.shapes
        validator = _validator(graph, comp, shape)
        if validator is None:
            return []
        choices = [list(present.get(pred, ())) or [None] for pred, _n, _o in params]
        out: list[tuple[str, dict]] = []
        for combo in itertools.product(*choices):
            bound = {name: v for (_p, name, _o), v in zip(params, combo, strict=True) if v is not None}
            asks = list(graph.objects(validator, SH.ask))
            selects = list(graph.objects(validator, SH.select))
            if len(asks) + len(selects) != 1:
                raise ShapeError(f"{validator!r}: a validator needs exactly one sh:ask or sh:select", kind="compile")
            if asks:
                text = with_prefixes(ctx.plan, validator, asks[0].value)
                out.extend((text, {"this": focus, "value": value, **bound}) for value in values)
            else:
                text = substitute_path(with_prefixes(ctx.plan, validator, selects[0].value), shape)
                out.append((text, {"this": focus, **bound}))
        return out

    return queries


def _make_prefetch(comp: Term, params: list[tuple[URIRef, str, bool]]):
    def prefetch(ctx, shape: Shape, present, foci: list) -> None:
        """Run a validator's query once for all the focus nodes (a SELECT validator) or all the (focus node, value node) pairs (an ASK validator)
        of each combination of the parameter values, as ``fn`` will ask for them; ``fn`` then reads each answer (``sparql_support.prefetch_select``,
        ``prefetch_ask``). Whatever is wrong with the validator is for ``fn`` to raise."""
        validator = _validator_of(ctx, comp, shape)
        if validator is None:
            return
        _messages, is_ask, text = _prepared(ctx, comp, validator, shape)
        choices = [list(present.get(pred, ())) or [None] for pred, _n, _o in params]
        for combo in itertools.product(*choices):
            bound = {name: v for (_p, name, _o), v in zip(params, combo, strict=True) if v is not None}
            if is_ask:
                prefetch_ask(ctx, text, [(focus, value) for focus in foci for value in ctx.value_nodes(shape, focus)], bound)
            else:
                prefetch_select(ctx, text, foci, bound)

    return prefetch


def _run_validator(ctx, comp: Term, validator: Term, shape: Shape, focus: Term, values: tuple, params: dict):
    graph = ctx.shapes
    messages, is_ask, text = _prepared(ctx, comp, validator, shape)
    if is_ask:
        out = []
        for value in values:
            bindings = {"this": focus, "value": value, **params}
            if not run_ask(ctx, text, bindings):
                out.append(
                    Violation(value=value, messages=tuple(fill_template(m, bindings) for m in messages))
                )
        return out
    bindings = {"this": focus, **params}
    return violations_from_solutions(
        run_select(ctx, text, bindings),
        shape=shape,
        focus=focus,
        bindings=bindings,
        messages=messages,
        graph=graph,
        annotation_source=validator,
    )


def declared_components(plan: Plan) -> list[ComponentSpec]:
    """One ComponentSpec per parameterised sh:ConstraintComponent (or subclass instance) in the plan's shapes graph.

    Components already in the registry, and non-IRI components, are skipped, so a re-declared built-in stays native. A
    component with no validator still gets a spec, whose check reports nothing. Raises ShapeError on a malformed
    parameter declaration, including one whose parameters are all optional.
    """
    graph = plan.shapes_graph
    comps: dict = {}
    for cls in _subclass_closure(graph, SH.ConstraintComponent):
        for comp in graph.subjects(RDF.type, cls):
            comps.setdefault(comp, None)
    specs: list[ComponentSpec] = []
    for comp in comps:
        if comp in REGISTRY or not isinstance(comp, URIRef):
            continue  # a built-in component re-declared in the shapes graph (e.g. the SHACL vocabulary) stays native
        params = _parameters(graph, comp)
        if not params:
            continue
        preds = tuple(p for p, _n, _o in params)
        required = tuple(p for p, _n, opt in params if not opt)
        specs.append(ComponentSpec(comp, preds, _make_fn(comp, params), required, _make_queries(comp, params), prefetch=_make_prefetch(comp, params)))
    return specs


_NOT_A_CONSTRAINT = frozenset({SH.path, SH.optional, SH.keyParameter, SH.name, SH.description, SH.order, SH.group, RDF.type})


def check_parameter_counts(plan: Plan, used: dict) -> None:
    """Refuse a shape with several values for a parameter of a component that declares more than one parameter (issue 174).

    SHACL Core 2.1.1 (3.1.1 in the 1.2 draft): a component with one parameter gets one constraint per value, all of which apply (the evaluation
    here does that); "Shapes that have more than one value for any of the parameters of such components [that declare more than one parameter]
    are ill-formed". Optional parameters count as declared ones (``sh:pattern`` with its optional ``sh:flags``): a ``ShapeError`` kind ``"compile"``
    naming the shape, the component and the parameter. ``used`` is the one ``check_parameter_values`` takes."""
    from starlayer.shacl.engine.naming import describe

    graph = plan.shapes_graph
    for node, comps in used.items():
        for comp in comps:
            params = _parameters(graph, comp)
            if len(params) < 2:
                continue
            for pred, _name, _opt in params:
                if len(set(graph.objects(node, pred))) > 1:
                    error = ShapeError(f"{describe(graph, node)}: more than one value of {describe(graph, pred)}, a parameter of {describe(graph, comp)}, which declares {len(params)} parameters (SHACL Core 2.1.1: such a shape is ill-formed)", kind="compile")
                    error.located = True  # type: ignore[attr-defined]
                    raise error


def check_parameter_values(plan: Plan, used: dict) -> None:
    """Refuse a shape that gives a declared component a parameter value the component's own parameter declaration forbids.

    SPARQL Extensions 4.2.1: a shape that does not conform with the constraints declared for the parameters is ill-formed, and an
    implementation MAY use them to keep the component from running with an invalid value; StarLayer does (decision 2026-12-15, issue 194):
    a ``ShapeError`` kind ``"compile"`` naming the component, the parameter, the value and the constraint it breaks. ``used`` maps a shape
    node to the declared components it gives parameters of (``Plan.compile`` collects it). Nothing runs for a graph whose used components
    declare no constraint on any parameter. A value that is a node expression (Dynamic SHACL) is computed per focus node and is not refused here,
    and the built-in components are not declared ones and are not in ``used``. The shapes are the same ones ``meta_shapes.parameter_value_shapes`` builds,
    validated here only for the shapes in ``used``."""
    from starlayer.shacl.engine.api import validate
    from starlayer.shacl.engine.components.core_value import is_expression_value
    from starlayer.shacl.engine.naming import describe
    from starlayer.shacl.engine.terms import text
    from starlayer.shacl.meta_shapes import parameter_value_shapes

    graph = plan.shapes_graph
    comps = set().union(*used.values())
    owner: dict = {}  # parameter node -> (component, predicate)
    for comp in comps:
        for param in graph.objects(comp, SH.parameter):
            for path in graph.objects(param, SH.path):
                if isinstance(path, URIRef):
                    owner[param] = (comp, path)
    if not any(p not in _NOT_A_CONSTRAINT for param in owner for p in graph.predicates(param)):
        return
    outcome = validate(graph, parameter_value_shapes(graph), focus_filter=frozenset(used), rules=False, meta_shacl=False, entailment=StarEntailment(ignore_imports=True))
    for r in outcome.results:
        found = owner.get(r.shape)
        if found is None or r.focus not in used or found[0] not in used[r.focus]:
            continue
        if r.has_value and is_expression_value(graph, r.value):
            continue
        comp, pred = found
        detail = "; ".join(text(m) for m in r.messages) or "breaks sh:" + text(r.component).rsplit("#", 1)[-1].removesuffix("ConstraintComponent").lower()
        shown = f" {text(r.value)}" if r.has_value else ""
        error = ShapeError(f"{describe(graph, r.focus)}: the value{shown} of {describe(graph, pred)} breaks the constraint declared for that parameter of {describe(graph, comp)} ({detail})", kind="compile")
        error.located = True  # type: ignore[attr-defined]
        raise error
