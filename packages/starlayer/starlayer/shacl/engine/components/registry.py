"""Constraint component registry. A component module registers one function per SHACL constraint component:

    @component(SH.MinCountConstraintComponent, SH.minCount)
    def min_count(ctx, shape, params, focus, values):
        ...yield Violation(value=..., message=...)

``params`` maps every parameter predicate the shape has (from this component's declared ``*predicates``) to its tuple
of values. The function is called once per (shape, focus node) when the shape has at least one of the declared
predicates; it yields ``Violation`` records. The executor adds focus node, severity, path, source shape and component.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from starlayer.shacl.engine.plan import Term
from starlayer.shacl.engine.terms import NamedNode as URIRef
from starlayer.shacl.engine.terms import to_engine


@dataclass(frozen=True)
class Violation:
    """What a component function yields for one failed check; the executor fills in the rest of the validation result."""

    value: Term = None  # sh:value; None means no sh:value is reported
    message: str | None = None
    path: Any = None  # a Path overriding the shape's own (used e.g. by closed, which reports the offending predicate)
    component: URIRef | None = None  # override when one function serves several components
    value_set: bool = True  # False: report no sh:value even if value is None-like
    source_constraint: Term = None  # sh:sourceConstraint (SPARQL-based constraints: the sh:sparql node)
    severity: Term = None  # overrides the shape's severity for this result (sh:severity on a sh:sparql node)
    messages: tuple[Any, ...] = ()  # RDF literals; take precedence over the shape's sh:message
    annotations: tuple[tuple[Any, Any], ...] = ()  # (property, value) pairs added to the result (sh:resultAnnotation)
    details: tuple[Any, ...] = ()  # nested ``executor.Result`` records, reported as sh:detail of this result


@dataclass(frozen=True)
class ComponentSpec:
    """A constraint component: its IRI, the parameter predicates that trigger it and the function that checks it."""

    iri: URIRef
    predicates: tuple[URIRef, ...]
    fn: Callable[..., Iterable[Violation]]
    required: tuple[URIRef, ...] = ()  # when set, the component applies only if the shape has all of these (SPARQL-based
    # components: the non-optional parameters)
    queries: Callable[..., list] | None = None  # SPARQL-based components: (ctx, shape, present, focus, values) -> the
    # (query text, pre-bound variables) pairs ``fn`` runs, for extract_subgraph to find the triples they depend on
    prefetch: Callable[..., None] | None = None  # (ctx, shape, present, focus nodes): called with every focus node of a shape before they are
    # checked one by one, so a component that can work on many at once (a SPARQL query) does it once. It only gets ready; ``fn`` still answers each node.
    check: Callable[..., Iterable[Term] | None] | None = None  # (shapes graph, shape, present parameters) -> shape nodes the
    # parameters refer to (or None). Reads the parameters with the helpers ``fn`` uses, so a malformed one raises the same
    # ShapeError when the plan is compiled (``Plan.compile``), not only when a focus node reaches the constraint.


REGISTRY: dict[URIRef, ComponentSpec] = {}


_WORDS = ("words",)  # ``ctx.cache`` key


def words(ctx: Any):
    """The ``text.Words`` of this run (data and shapes terms worded for a message); imported late, ``text`` needs the executor."""
    found = ctx.cache.get(_WORDS)
    if found is None:
        from starlayer.shacl.engine.text import Words

        found = ctx.cache[_WORDS] = Words(ctx.data, ctx.shapes, full=True)  # (it holds only the two graphs: one for the run)
    return found


def component(
    iri: URIRef,
    *predicates: URIRef,
    check: Callable[..., Iterable[Term] | None] | None = None,
    prefetch: Callable[..., None] | None = None,
):
    """Register ``fn`` under a component IRI. ``fn`` receives engine (pyoxigraph) terms. ``check`` is the optional
    ``ComponentSpec.check`` parameter check, ``prefetch`` the optional ``ComponentSpec.prefetch``."""

    def deco(fn):
        iri_ = to_engine(iri)
        REGISTRY[iri_] = ComponentSpec(iri_, tuple(to_engine(p) for p in predicates), fn, check=check, prefetch=prefetch)
        return fn

    return deco


def static_specs() -> list[ComponentSpec]:
    """The built-in components. A plan adds the SPARQL-based ones declared in its shapes graph (``Plan.components``)."""
    return list(REGISTRY.values())


def all_param_predicates() -> set[URIRef]:
    """The parameter predicates of the built-in components; ``build_shape`` adds those of declared SPARQL-based components."""
    return {p for spec in REGISTRY.values() for p in spec.predicates}
