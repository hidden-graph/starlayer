"""``profile(graph)``: what a graph's data says about itself, in one pass.

Each class with its number of instances (the subjects of ``rdf:type`` triples whose object is an IRI), each property with its number of
triples, and for any set of nodes the properties they use: how many of the nodes have the property, the most values one node has, the
datatypes of its literal values and the kinds of value it has (``"iri"``, ``"blank"``, ``"literal"``, ``"triple"``). A profile is a snapshot:
it is not updated when the graph changes, so build another (the caller decides when; there is no cache here). A dataset is profiled as the union of
all its graphs (a triple that several graphs hold counts once), whatever ``default_union`` is, and ``profile.graphs`` has the profile of each graph.

``graph.profile()`` is the same. Terms are pyoxigraph terms.

``to_dict()`` / ``to_json()`` write all of it, so a profile can be read or sent without the graph: ``classes``, ``properties``, ``subjects``,
then ``instances`` (class -> its nodes), ``types`` (typed node -> its classes) and ``class_properties`` (class -> its ``PropertyUse`` records), and
for a dataset ``graphs`` (graph name -> the same keys). Every list and key order is sorted, because the profile's own order depends on how the store
iterates. The profile keeps a copy of the prefixes of the graph it was made from (a snapshot, like the counts) and shares that graph's blank-node labels.
"""

from __future__ import annotations

from starlayer.help import documented, has_help

from typing import Any, NamedTuple

import pyoxigraph as ox

from starlayer.graph.show import showable
from starlayer.graph.terms import RDF_TYPE, term_kind


@has_help
@showable
class PropertyUse(NamedTuple):
    """How a set of nodes uses one property."""

    property: Any  # the property's IRI
    nodes: int  # how many of the nodes have it
    max_values: int  # the most values one node has
    datatypes: frozenset  # the datatypes of the literal values (``rdf:langString`` for a language-tagged one)
    kinds: frozenset  # a subset of "iri", "blank", "literal", "triple"


@has_help
@showable
class GraphProfile:
    """The profile of a graph: ``classes``, ``properties``, ``subjects``, ``instances(cls)``, ``types_of(node)``, ``class_properties(cls)``,
    ``properties_of(nodes)`` and ``graphs``."""

    def __init__(self, by_node: dict, types: dict, predicates: dict, graphs: dict | None = None, prefixes: dict | None = None, blanks: Any = None) -> None:
        """Built by ``profile()``; ``by_node`` maps node -> {property: [triples, datatypes, kinds]}."""
        self._prefixes = prefixes
        self._blanks = blanks
        self._graphs = graphs if graphs is not None else {}
        self._by_node = by_node
        self._types = types
        self._predicates = predicates
        instances: dict = {}
        for node, kinds in types.items():
            for cls in kinds:
                instances.setdefault(cls, []).append(node)
        self._instances = instances

    def _show_prefixes(self) -> Any:
        return self._prefixes

    def _show_blanks(self) -> Any:
        return self._blanks

    def _show(self, terms: Any) -> dict[str, Any]:
        from starlayer.graph.show import plain

        def order(nodes: Any) -> list:
            return sorted(nodes, key=_sort_key)

        out = {
            "classes": {plain(c, terms): n for c, n in ((c, self.classes[c]) for c in order(self.classes))},
            "properties": {plain(p, terms): n for p, n in ((p, self._predicates[p]) for p in order(self._predicates))},
            "subjects": [plain(s, terms) for s in order(self.subjects)],
            "instances": {plain(c, terms): [plain(n, terms) for n in order(self._instances[c])] for c in order(self._instances)},
            "types": {plain(n, terms): [plain(c, terms) for c in order(self._types[n])] for n in order(self._types) if self._types[n]},
            "class_properties": {plain(c, terms): [plain(use, terms) for use in self.class_properties(c)] for c in order(self._instances)},
        }
        others = {name: each for name, each in self._graphs.items() if each is not self}  # a graph's own profile lists itself
        if others:
            out["graphs"] = {str(plain(name, terms)): plain(each, terms) for name, each in sorted(others.items(), key=lambda kv: _sort_key(kv[0]))}
        return out

    @property
    def graphs(self) -> dict[Any, GraphProfile]:
        """``{graph name: the profile of that graph}`` for every graph of a dataset, the default graph (``DefaultGraph``) and empty named graphs
        included. For a graph, its own name and this profile."""
        return dict(self._graphs)

    @property
    def classes(self) -> dict[Any, int]:
        """``{class: number of instances}`` for the classes the graph has instances of (exactly that class, not its subclasses)."""
        return {cls: len(nodes) for cls, nodes in self._instances.items()}

    @property
    def properties(self) -> dict[Any, int]:
        """``{property: number of triples}`` for every predicate of the graph."""
        return dict(self._predicates)

    @property
    def subjects(self) -> frozenset:
        """Every subject of the graph (typed or not)."""
        return frozenset(self._by_node)

    def instances(self, cls: Any) -> list[Any]:
        """The nodes typed exactly ``cls``."""
        return list(self._instances.get(cls, ()))

    def types_of(self, node: Any) -> frozenset:
        """The IRIs ``node`` is typed with."""
        return frozenset(self._types.get(node, ()))

    def properties_of(self, nodes: Any) -> list[PropertyUse]:
        """The properties ``nodes`` use, most used first (then by IRI text)."""
        found: dict = {}
        for node in nodes:
            for p, (count, datatypes, kinds) in self._by_node.get(node, {}).items():
                use = found.setdefault(p, [0, 0, set(), set()])
                use[0] += 1
                use[1] = max(use[1], count)
                use[2] |= datatypes
                use[3] |= kinds
        return sorted((PropertyUse(p, n, m, frozenset(d), frozenset(k)) for p, (n, m, d, k) in found.items()), key=lambda u: (-u.nodes, u.property.value))

    def class_properties(self, cls: Any) -> list[PropertyUse]:
        """The properties the instances of ``cls`` use (see ``properties_of``)."""
        return self.properties_of(self._instances.get(cls, ()))


def _sort_key(term: Any) -> str:
    return str(term)


def _union(dataset: Any) -> Any:
    seen: set = set()
    for q in dataset.quads():
        key = q[:3]
        if key not in seen:
            seen.add(key)
            yield key


@documented(see="02.04")
def profile(graph: Any) -> GraphProfile:
    """Profile ``graph`` (a ``StarGraph`` or ``StarDataset``) in one pass over its triples; a dataset's graphs are profiled one by one as well."""
    from starlayer.graph.core import StarDataset

    types: dict = {}
    by_node: dict = {}
    predicates: dict = {}
    for s, p, o in (_union(graph) if isinstance(graph, StarDataset) else graph.triples()):
        predicates[p] = predicates.get(p, 0) + 1
        if p == RDF_TYPE and isinstance(o, ox.NamedNode):
            types.setdefault(s, set()).add(o)
        use = by_node.setdefault(s, {}).setdefault(p, [0, set(), set()])
        use[0] += 1
        kind = term_kind(o)
        use[2].add(kind)
        if kind == "literal":
            use[1].add(o.datatype)
    from starlayer.graph.qnames import graph_blank_labels

    result = GraphProfile(by_node, types, predicates, prefixes=dict(getattr(graph, "prefixes", None) or {}), blanks=graph_blank_labels(graph))
    if isinstance(graph, StarDataset):
        names = [ox.DefaultGraph(), *sorted(graph.ox.named_graphs(), key=str)]
        result._graphs = {name: profile(graph.graph(name)) for name in names}
    else:
        result._graphs = {graph.identifier: result}
    return result
