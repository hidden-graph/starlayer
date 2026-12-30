"""The plan: shapes read once from a shapes graph into plain data, built lazily per shape node.

``Shape`` and ``Path`` are plain frozen data (dataclasses of terms and tuples) so a plan can be serialized for a Rust
executor later. ``Plan.shape(node)`` builds a shape on first use, so shapes referenced from ``sh:node``, ``sh:not``,
``sh:and`` etc. need no pre-pass.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

from starlayer.errors import ShapeError
from starlayer.shacl.engine.naming import add_where
from starlayer.shacl.engine.terms import RDF, RDFS, SH, NamedNode, engine_view, text

URIRef = NamedNode  # type alias kept for the annotations below
Term = Any


def reject_removed_constructs(graph: Any) -> None:
    """SHACL 1.2 SPARQL-Related Features, Appendix F: "SPARQL-based targets (``sh:target`` with ``sh:SPARQLTarget`` and
    ``sh:SPARQLTargetType``) are no longer defined", and ``sh:SPARQLFunction`` (SHACL Advanced Features) is replaced by functions
    declared on node expressions. The W3C vocabulary file still lists the terms, so the vocabulary cannot tell them from live
    ones; a shapes graph that uses them would otherwise validate with those parts silently doing nothing, so it is refused."""
    found = [(f"sh:target on {text(s)}") for s, _p, _o in graph.triples((None, SH.target, None))]
    for cls, name in ((SH.SPARQLTarget, "sh:SPARQLTarget"), (SH.SPARQLTargetType, "sh:SPARQLTargetType"), (SH.SPARQLFunction, "sh:SPARQLFunction")):
        found += [f"{text(s)} is a {name}" for s in graph.subjects(RDF.type, cls)]
    if found:
        shown = "; ".join(found[:5]) + (f"; and {len(found) - 5} more" if len(found) > 5 else "")
        raise ShapeError(
            "the shapes graph uses SHACL Advanced Features constructs that SHACL 1.2 no longer defines (SHACL SPARQL-Related Features, "
            f"Appendix F): {shown}. Use sh:targetNode with a node expression, for example sh:targetNode [ sh:select \"...\" ] (section 6.1), "
            "and sh:ListParameterExpressionFunction for a function (section 7)", kind="compile"
        )


_SEVERITY_RANK = {SH.Violation: 2, SH.Warning: 1, SH.Info: 0}


def most_severe(severities: Any) -> Term:
    """The most severe of the given severities (``None`` entries ignored; ``None`` if there are none). Violation, Warning,
    Info; any other severity IRI ranks below Info. A tie keeps the first."""
    best = None
    for s in severities:
        if s is not None and (best is None or _SEVERITY_RANK.get(s, -1) > _SEVERITY_RANK.get(best, -1)):
            best = s
    return best


@dataclass(frozen=True)
class Path:
    """A SHACL property path. ``kind`` is one of: pred, inverse, seq, alt, zero_or_more, one_or_more, zero_or_one.
    ``pred`` carries ``iri``; the others carry ``args`` (one sub-path, or several for seq/alt). ``node`` is the path's
    term in the shapes graph (reported as ``sh:resultPath``)."""

    kind: str
    iri: Term = None
    args: tuple[Path, ...] = ()
    node: Term = None


@dataclass(frozen=True)
class Shape:
    """One SHACL shape read from the shapes graph into a frozen record of terms and tuples."""

    node: Term
    is_property: bool
    path: Path | None
    targets: tuple[tuple[URIRef, Term], ...]  # (target predicate, target value)
    params: dict[URIRef, tuple[Term, ...]]  # every sh: parameter predicate present -> its values, in graph order
    property_shapes: tuple[Term, ...]
    severity: Term
    deactivated: bool
    messages: tuple[Term, ...]
    values: tuple[Term, ...] = ()  # sh:values node expressions (extra value nodes of a property shape)
    default_values: tuple[Term, ...] = ()  # sh:defaultValue node expressions (used only if there are no other value nodes)
    # (parameter predicate, value) -> {'deactivated': bool, 'severity': Term|None, 'messages': tuple, 'exprs': tuple}, read from RDF 1.2 reifiers of the
    # shape's own triples (`sh:datatype xsd:boolean {| sh:deactivated true |}`); sh:property uses the same key shape.
    annotations: dict[tuple[Term, Term], dict[str, Any]] = field(default_factory=dict)
    deactivated_exprs: tuple[Term, ...] = ()  # sh:deactivated values that are node expressions, evaluated per focus node
    conditions: tuple[Term, ...] = ()  # sh:condition values: shapes the focus node must conform to before the shape applies (Core 3.1.7)


@dataclass
class Plan:
    """A shapes graph plus its lazily built ``Shape`` objects and constraint components."""

    shapes_graph: Any
    _cache: dict[Term, Shape] = field(default_factory=dict)
    _components: list | None = None
    _parameters_checked: bool = False  # ``check_declared_parameters`` has run
    sparql_cache: dict = field(default_factory=dict)  # prefix declarations and checked queries, keyed by their inputs

    def __post_init__(self) -> None:
        """Normalise the shapes graph to an engine-term view and refuse one using unsupported constructs.

        The refused constructs are sh:target, sh:SPARQLTarget, sh:SPARQLTargetType and sh:SPARQLFunction."""
        self.shapes_graph = engine_view(self.shapes_graph, "shapes graph")  # the seam: rdflib / StarLayer graphs get an engine-term view
        reject_removed_constructs(self.shapes_graph)

    def components(self) -> list:
        """Built-in components plus the SPARQL-based constraint components declared in the shapes graph (built once)."""
        if self._components is None:
            from starlayer.shacl.engine.components.registry import static_specs
            from starlayer.shacl.engine.components.sparql_components import (
                declared_components,
            )

            self._components = static_specs() + declared_components(self)
        return self._components

    def shape(self, node: Term) -> Shape:
        """The ``Shape`` for a node, built on first request and cached."""
        if node not in self._cache:
            from starlayer.shacl.engine.builder import build_shape

            extra = {p for spec in self.components() for p in spec.predicates}
            try:
                self._cache[node] = build_shape(self.shapes_graph, node, extra)
            except ShapeError as error:
                raise add_where(error, self.shapes_graph, node) from None
        return self._cache[node]

    def compile(self) -> Plan:
        """Read every shape the shapes graph declares, and every shape they refer to, and check each constraint's parameters, so
        a malformed shapes graph raises ``ShapeError`` here rather than when a focus node first reaches the constraint.

        Builds what ``run()`` builds (all declared shapes) plus the shapes reached through ``sh:property`` and through the
        parameters of the components that name shapes (``ComponentSpec.check`` returns them). A shape deactivated by the literal
        ``true``, and a constraint or ``sh:property`` link deactivated that way, are not checked or followed, as validation
        never reaches them. What stays evaluation-time: node expressions, SPARQL text, target expressions, and parameter
        errors of components that have no ``check`` (SPARQL-based components' validators). Returns ``self``."""
        from starlayer.shacl.engine.dynamic import Dynamic
        from starlayer.shacl.engine.executor import constraints_of

        queue = list(self.all_shape_nodes())
        seen: set = set()
        used: dict = {}  # shape node -> the declared components it gives parameters of
        declared = self._declared_iris()
        while queue:
            node = queue.pop()
            if node in seen:
                continue
            seen.add(node)
            shape = self.shape(node)
            if shape.deactivated:
                continue
            for ps in shape.property_shapes:
                link = shape.annotations.get((SH.property, ps))
                if not (link and link["deactivated"]):
                    queue.append(ps)
            for spec, present, _sev, _msgs, _exprs in constraints_of(self, shape):
                if spec.iri in declared:
                    used.setdefault(node, set()).add(spec.iri)
                if spec.check is not None and type(present) is not Dynamic:  # (a computed parameter is checked when it is computed)
                    try:
                        queue.extend(spec.check(self.shapes_graph, shape, present) or ())
                    except ShapeError as error:
                        raise add_where(error, self.shapes_graph, node) from None
        self.check_declared_parameters(used)
        return self

    def _declared_iris(self) -> frozenset:
        """The IRIs of the SPARQL-based components the shapes graph declares (the built-in ones are not)."""
        from starlayer.shacl.engine.components.registry import REGISTRY

        return frozenset(spec.iri for spec in self.components() if spec.iri not in REGISTRY)

    def check_declared_parameters(self, used: dict | None = None) -> None:
        """Once per plan: refuse a shape whose parameter values break the constraints a declared component states for them (``ShapeError`` kind
        ``"compile"``, SPARQL Extensions 4.2.1, issue 194; ``sparql_components.check_parameter_values``), and one with several values for a parameter of a component
        that declares more than one parameter (Core 2.1.1, issue 174; ``check_parameter_counts``). ``compile`` passes the shapes it found using
        a declared component; a plan that is run without it (the module functions) looks through the declared shapes and their ``sh:property`` shapes. Costs
        nothing when the shapes graph declares no component."""
        if self._parameters_checked:
            return
        declared = self._declared_iris()
        if not declared:
            self._parameters_checked = True
            return
        if used is None:
            from starlayer.shacl.engine.executor import constraints_of

            used, queue, seen = {}, list(self.all_shape_nodes()), set()
            while queue:
                node = queue.pop()
                if node in seen:
                    continue
                seen.add(node)
                shape = self.shape(node)
                if shape.deactivated:
                    continue
                queue.extend(shape.property_shapes)
                for spec, *_rest in constraints_of(self, shape):
                    if spec.iri in declared:
                        used.setdefault(node, set()).add(spec.iri)
        if used:
            from starlayer.shacl.engine.components.sparql_components import (
                check_parameter_counts,
                check_parameter_values,
            )

            check_parameter_counts(self, used)
            check_parameter_values(self, used)
        self._parameters_checked = True

    def all_shape_nodes(self) -> list[Term]:
        """The shape nodes the shapes graph declares, by shape type or by having a target, without duplicates."""
        from starlayer.shacl.engine.builder import declared_shape_nodes

        return declared_shape_nodes(self.shapes_graph)


def is_shape_type(graph: Any, node: Term) -> bool:
    """Whether the node is explicitly typed sh:NodeShape, sh:PropertyShape or sh:Shape (subclasses not followed)."""
    return any(t in (SH.NodeShape, SH.PropertyShape, SH.Shape) for t in graph.objects(node, RDF.type))


def closure(graph: Any, start: Iterable[Term], step: Callable[[Term], Iterable[Term]]) -> list[Term]:
    """The nodes reachable from ``start`` by ``step`` (``start`` included), each once."""
    seen: dict = {}
    queue = list(start)
    while queue:
        n = queue.pop()
        if n in seen:
            continue
        seen[n] = None
        queue.extend(step(n))
    return list(seen)


def is_node_shape_class(graph: Any, node: Term) -> bool:
    """A SHACL instance of both ``sh:NodeShape`` and ``rdfs:Class``: by its types and their ``rdfs:subClassOf`` closure, and
    ``sh:ShapeClass`` is a subclass of both (SHACL vocabulary), whether or not the shapes graph says so."""
    types = set(closure(graph, graph.objects(node, RDF.type), lambda c: graph.objects(c, RDFS.subClassOf)))
    if SH.ShapeClass in types:
        types |= {SH.NodeShape, RDFS.Class}
    return SH.NodeShape in types and RDFS.Class in types


def condition_shapes(graph: Any, conditions: Iterable[Term], deactivated: Callable[[Term], bool]) -> list[Term]:
    """The shapes a focus node must conform to for ``conditions`` (SHACL 1.2 Core 3.1.7), shared by shapes and rules.

    A condition that is a node-shape class brings its node-shape-class superclasses, as an implicit class target does, so a
    narrower condition cannot be met without the broader one. The superclasses are read from the shapes graph, where the
    shapes are declared. A deactivated shape is left out, with nothing taken from it."""
    out: list[Term] = []
    for cond in conditions:
        if deactivated(cond):
            continue
        out.append(cond)
        if is_node_shape_class(graph, cond):
            for sup in closure(graph, graph.objects(cond, RDFS.subClassOf), lambda c: graph.objects(c, RDFS.subClassOf)):
                if sup != cond and is_node_shape_class(graph, sup) and not deactivated(sup):
                    out.append(sup)
    return list(dict.fromkeys(out))
