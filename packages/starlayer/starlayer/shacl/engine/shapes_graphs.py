"""``extract_shapes_graph`` and ``close_shape`` on the native engine (no pyshacl, no old validator).

``extract_shapes_graph(shapes, iri, include_referenced=False)``: one ``sh:ShapesGraph`` module of a graph that bundles
several, as a standalone graph (SHACL 1.2 Profiling section 2: members by ``rdfs:member``, ``rdfs:isDefinedBy`` and the
members of locally present ``owl:imports`` modules). The result holds the concise bounded description of every involved
module node and every member; references to named shapes are left dangling unless ``include_referenced`` copies them
(the project's choice, see the old ``StarShacl.extract_shapes_graph``; Profiling 2.7 "calculating dependencies" is a
TODO in the draft). Unlike ``modules.extract_module`` (used by ``validate(shapes_graph_resource=)``) it does not strip
``sh:property`` links to non-member named shapes, and an unresolvable ``owl:imports`` raises ``ShapeError``.

``close_shape(shapes, shape)``: ``shape`` and what it needs to run on its own (``referenced_shapes`` and ``rule_dependencies``), as a new graph in which ``shape`` and every shape it reaches in a way that
describes a value node's complete property set (``sh:node``, ``sh:qualifiedValueShape``, members of ``sh:and`` /
``sh:or`` / ``sh:xone``) is ``sh:closed true`` with its ``sh:ignoredProperties`` removed, except that ``rdf:type``
(class targets, ``sh:class``) and the predicates of ``sh:targetSubjectsOf`` stay allowed, because ``extract_subgraph``
includes those triples. It turns a production shape into the strict form a fragment can be checked against. This is a
project extension; SHACL has no such operation.
"""

from __future__ import annotations

from typing import Any

from starlayer.errors import ShapeError
from starlayer.shacl.engine.graphs import add_list, copy_cbd, list_items, new_graph
from starlayer.shacl.engine.terms import (
    OWL,
    RDF,
    RDFS,
    SH,
    BlankNode,
    Literal,
    NamedNode,
    engine_view,
    n3,
    text,
    to_engine,
)
from starlayer.shacl.engine.terms import boolean as _boolean_literal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


_GRAPH_TYPES = (SH.Graph, SH.ShapesGraph, SH.DataGraph, SH.RulesGraph)
_SHAPE_REFERENCES = (
    "node",
    "property",
    "not",
    "qualifiedValueShape",
    "reifierShape",
    "someValue",
    "memberShape",
    "targetWhere",
    "condition",
    "sparql",
    "rule",
    "target",
)
_SHAPE_LIST_REFERENCES = ("and", "or", "xone")
_NODE_EXPRESSION_SHAPE_REFERENCES = tuple(
    NamedNode("http://www.w3.org/ns/shacl-node-expr#" + name) for name in ("filterShape", "findFirst", "matchAll", "nodesMatching")
)


def _items(graph: Any, head: Any) -> list:
    return list_items(graph, head)


def _graph_types(graph: Any) -> set:
    types = set(_GRAPH_TYPES)
    pending = list(types)
    while pending:
        for sub in graph.subjects(RDFS.subClassOf, pending.pop()):
            if sub not in types:
                types.add(sub)
                pending.append(sub)
    return types


def _is_graph_node(graph: Any, node: Any) -> bool:
    types = _graph_types(graph)
    return any(t in types for t in graph.objects(node, RDF.type))


def module_nodes(graph: Any, shacl_graph: Any) -> set:
    """``shacl_graph`` and every ``sh:Graph`` it imports, transitively, among the nodes of ``graph``. ``ShapeError`` when an
    ``owl:imports`` target is not a ``sh:Graph`` in ``graph``."""
    nodes = {shacl_graph}
    pending = [shacl_graph]
    while pending:
        current = pending.pop()
        for imported in graph.objects(current, OWL.imports):
            if imported in nodes:
                continue
            if not _is_graph_node(graph, imported):
                raise ShapeError(
                    f"{text(current)} declares owl:imports {text(imported)}, but {text(imported)} is not typed `a sh:Graph` (or "
                    "sh:ShapesGraph, sh:DataGraph, sh:RulesGraph) in this graph: it has no triples describing it, or is not a "
                    "packaging module (resolve the import first).", kind="compile"
                )
            nodes.add(imported)
            pending.append(imported)
    return nodes


def shapes_graph_members(graph: Any, shacl_graph: Any) -> frozenset | None:
    """Elements of ``shacl_graph`` by ``rdfs:member``, ``rdfs:isDefinedBy`` or ``owl:imports``; ``None`` if it is not a
    ``sh:Graph`` (or role) in ``graph``."""
    if not _is_graph_node(graph, shacl_graph):
        return None
    members: set = set()
    for node in module_nodes(graph, shacl_graph):
        members.update(graph.objects(node, RDFS.member))
        members.update(graph.subjects(RDFS.isDefinedBy, node))
    return frozenset(members)


def referenced_shapes(graph: Any, starting_points: Any) -> set:
    """Named shapes (and named SPARQL, rule and target nodes) the starting points refer to, directly or through further shapes:
    ``sh:node``, ``sh:property``, ``sh:not``, ``sh:qualifiedValueShape``, ``sh:reifierShape``, ``sh:someValue``,
    ``sh:memberShape``, ``sh:targetWhere``, a rule's ``sh:condition``, the lists of ``sh:and`` / ``sh:or`` / ``sh:xone``, and
    the shape-taking node expressions (``shnex:filterShape``, ``findFirst``, ``matchAll``, ``nodesMatching``) anywhere in the
    blank-node description of a shape. Blank nodes are walked but not returned; starting points are not part of the
    result; cycles are fine."""
    reference_predicates = {SH[name] for name in _SHAPE_REFERENCES} | set(_NODE_EXPRESSION_SHAPE_REFERENCES)
    list_predicates = {SH[name] for name in _SHAPE_LIST_REFERENCES}
    seen: set = set(starting_points)
    result: set = set()
    stack = list(starting_points)
    while stack:
        shape = stack.pop()
        targets: list = []
        described: set = set()
        queue = [shape]
        while queue:  # the shape and the blank nodes it is described through (property shapes, node expressions, lists)
            node = queue.pop()
            if node in described:
                continue
            described.add(node)
            for predicate, obj in graph.predicate_objects(node):
                if predicate in reference_predicates:
                    targets.append(obj)
                elif predicate in list_predicates:
                    targets.extend(_items(graph, obj))
                if isinstance(obj, BlankNode):
                    queue.append(obj)
        for target in targets:
            if target in seen or isinstance(target, Literal):
                continue
            seen.add(target)
            if not isinstance(target, BlankNode):
                result.add(target)
            stack.append(target)
    return result


def rule_dependencies(graph: Any, starting_points: Any) -> set:
    """Everything ``starting_points`` and their rules need in order to run: what ``referenced_shapes`` returns (a rule's ``sh:condition``
    included), plus the prefix declarations their SPARQL uses (``sh:prefixes`` and ``sh:declare`` values, and the ``owl:imports`` of those, transitively),
    and, for an instance of a rule template, the template (its class) and the classes it specialises. Each of those nodes' own
    references are followed too. Named nodes only, starting points not included, a blank node comes with the description of the node that holds it."""
    start = set(starting_points)
    found: set = set()
    pending = list(start | referenced_shapes(graph, start))
    seen: set = set(pending)
    found |= set(pending) - start

    def take(node: Any) -> None:
        if isinstance(node, (BlankNode, Literal)) or node in seen:
            return
        seen.add(node)
        found.add(node)
        pending.append(node)
        for extra in referenced_shapes(graph, [node]):
            if extra not in seen:
                seen.add(extra)
                found.add(extra)
                pending.append(extra)

    def description(node: Any) -> list:
        """The node and the blank nodes it is described through (an inline rule, its lists), each once."""
        described: list = []
        done: set = set()
        queue = [node]
        while queue:
            current = queue.pop()
            if current in done:
                continue
            done.add(current)
            described.append(current)
            queue.extend(obj for obj in graph.objects(current, None) if isinstance(obj, BlankNode))
        return described

    while pending:
        for node in description(pending.pop()):
            for condition in graph.objects(node, SH.condition):
                if (condition, RDF.first, None) in graph or condition == RDF.nil:
                    for member in _items(graph, condition):
                        take(member)
            for predicate in (SH.prefixes, SH.declare, OWL.imports):
                for value in graph.objects(node, predicate):
                    take(value)
            for kind in graph.objects(node, RDF.type):
                if isinstance(kind, NamedNode) and not kind.value.startswith(str(SH)):
                    take(kind)
            if (node, RDF.type, SH.SPARQLRuleTemplate) in graph:
                for parent in graph.objects(node, RDFS.subClassOf):
                    take(parent)
    return found - start


def extract_shapes_graph(shacl_graph: Any, shapes_graph_iri: Any, *, include_referenced: bool = False) -> Any | None:
    """The ``sh:ShapesGraph`` module ``shapes_graph_iri`` of ``shacl_graph`` as a new standalone graph; ``None`` when the
    IRI is not typed ``sh:ShapesGraph`` there. ``include_referenced=True`` also copies the named shapes the members refer
    to, transitively, so the result validates on its own. ``ShapeError`` for an unresolvable ``owl:imports``; ``ValueError`` when
    ``shacl_graph`` is ``None``. The input is never changed."""
    if shacl_graph is None:
        raise ValueError("extract_shapes_graph() needs a shapes graph")
    shacl_graph = engine_view(shacl_graph, "shapes graph")
    shapes_graph_iri = to_engine(shapes_graph_iri)
    members = shapes_graph_members(shacl_graph, shapes_graph_iri)
    if members is None:
        return None
    result = new_graph(shacl_graph)
    seen: set = set()
    for node in module_nodes(shacl_graph, shapes_graph_iri):
        copy_cbd(shacl_graph, result, node, seen)
    for member in members:
        copy_cbd(shacl_graph, result, member, seen)
    if include_referenced:
        for shape in referenced_shapes(shacl_graph, members) - set(members):
            copy_cbd(shacl_graph, result, shape, seen)
    return result


def _remove_rdf_list(graph: Any, list_node: Any) -> None:
    while list_node is not None and list_node != RDF.nil:
        next_node = next(iter(graph.objects(list_node, RDF.rest)), None)
        for p, o in list(graph.predicate_objects(list_node)):
            graph.remove((list_node, p, o))
        list_node = next_node


def _path_iris(graph: Any, path: Any, seen: set | None = None) -> set:
    """Every IRI a property path mentions (an over-approximation: forward and inverse alike)."""
    seen = set() if seen is None else seen
    if path in seen:
        return set()
    seen.add(path)
    if isinstance(path, NamedNode):
        return {path}
    found: set = set()
    for pred in (SH.inversePath, SH.zeroOrMorePath, SH.oneOrMorePath, SH.zeroOrOnePath):
        for inner in graph.objects(path, pred):
            found |= _path_iris(graph, inner, seen)
    for head in graph.objects(path, SH.alternativePath):
        for member in _items(graph, head):
            found |= _path_iris(graph, member, seen)
    if (path, RDF.first, None) in graph:
        for member in _items(graph, path):
            found |= _path_iris(graph, member, seen)
    return found


def _property_shape_predicates(graph: Any, prop: Any) -> set:
    found: set = set()
    for path in graph.objects(prop, SH.path):
        found |= _path_iris(graph, path)
    for pred in (SH.equals, SH.disjoint, SH.lessThan, SH.lessThanOrEquals):
        found |= {o for o in graph.objects(prop, pred) if isinstance(o, NamedNode)}
    return found


def close_shape(shacl_graph: Any, shape: Any, *, imports_loader: StarLoader | None = None, follow_imports: bool | None = None) -> Any:
    """``shape`` and what it needs to run on its own (the shapes it reaches, and what their rules and queries need: ``referenced_shapes`` and ``rule_dependencies``) as a new graph, read from
    ``shacl_graph`` (with its ``owl:imports`` resolved with ``imports_loader`` when ``follow_imports`` is true, ``None`` meaning true, and not read with false), in which ``shape`` and the
    shapes it reaches through ``sh:node``, ``sh:qualifiedValueShape`` and the members of ``sh:and`` / ``sh:or`` / ``sh:xone`` are ``sh:closed true`` with no
    ``sh:ignoredProperties`` of their own, except what ``extract_subgraph`` adds: ``rdf:type`` where a class target,
    ``sh:class`` or class-typed shape is involved, and the predicates of ``sh:targetSubjectsOf``. Shapes reached only
    through ``sh:property`` are walked but not closed (they do not describe their value nodes' complete property set).
    Within an ``sh:and`` / ``sh:or`` / ``sh:xone`` group the members' property paths are let through the siblings. The
    other shapes of ``shacl_graph`` are not in the result, so validating a fragment against it runs this shape alone. The
    input is never changed. ``ValueError`` when ``shacl_graph`` is ``None``."""
    if shacl_graph is None:
        raise ValueError("close_shape() needs a bound shapes graph")
    from starlayer.shacl.engine.imports import resolve_imports

    shacl_graph = resolve_imports(engine_view(shacl_graph, "shapes graph"), imports_loader, True if follow_imports is None else follow_imports)
    shape = to_engine(shape)
    result = new_graph(shacl_graph)
    result.imports_loader = getattr(shacl_graph, "imports_loader", None)
    result.extend(list(shacl_graph.triples((None, None, None))))

    to_close: set = set()
    visited: set = set()
    # a shape closed together with its and/or/xone members describes ONE node's property set: each such group shares the
    # predicates its closed forms must let through
    # (a shape reached in several roles, say sh:node and an sh:or member, belongs to every such group)
    group_of: dict[Any, list[set]] = {}

    def walk(node: Any, should_close: bool, group: set, is_property_shape: bool = False) -> None:
        if should_close:
            to_close.add(node)
            groups = group_of.setdefault(node, [])
            if not any(group is known for known in groups):
                groups.append(group)
        if node in visited:
            return
        visited.add(node)
        for nested in result.objects(node, SH.node):
            walk(nested, True, set())
        for prop in result.objects(node, SH.property):
            if not is_property_shape:
                group |= _property_shape_predicates(result, prop)
            walk(prop, False, set(), True)
        for q in result.objects(node, SH.qualifiedValueShape):
            walk(q, True, set())
        member_group = set() if is_property_shape else group
        for pred in (SH["and"], SH["or"], SH.xone):
            for head in result.objects(node, pred):
                for member in _items(result, head):
                    walk(member, True, member_group)

    walk(shape, True, set())

    for node in visited:
        for head in list(result.objects(node, SH.ignoredProperties)):
            result.remove((node, SH.ignoredProperties, head))
            _remove_rdf_list(result, head)

    allowed: set = set()
    for node in visited:
        if (
            list(result.objects(node, SH.targetClass))
            or list(result.objects(node, SH["class"]))
            or any(t in (RDFS.Class, SH.ShapeClass) for t in result.objects(node, RDF.type))
        ):
            allowed.add(RDF.type)
        allowed |= set(result.objects(node, SH.targetSubjectsOf))

    for node in to_close:
        result.remove((node, SH.closed, None))
        result.add((node, SH.closed, _boolean_literal(True)))
        own = {
            path
            for prop in result.objects(node, SH.property)
            for path in result.objects(prop, SH.path)
            if isinstance(path, NamedNode)
        }
        node_allowed = allowed | (set().union(*group_of[node]) - own)
        if node_allowed:
            result.add((node, SH.ignoredProperties, add_list(result, sorted(node_allowed, key=n3))))
    wanted = {shape} | rule_dependencies(result, {shape})  # what the shape needs to run on its own: the shapes it reaches, and what their rules and queries need (prefix declarations, rule templates)
    slice_ = new_graph(result)
    seen_nodes: set = set()
    for node in sorted(wanted, key=n3):
        copy_cbd(result, slice_, node, seen_nodes)
    return slice_


__all__ = ["close_shape", "extract_shapes_graph", "module_nodes", "referenced_shapes", "shapes_graph_members"]
