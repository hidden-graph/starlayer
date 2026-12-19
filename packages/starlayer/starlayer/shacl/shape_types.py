"""``infer_types()`` - the types a shapes graph's structure entails (GitHub issues #24, #27, #28).

SHACL 1.2 Core leaves much of a shape's typing to the engine: a shape need not say ``rdf:type sh:NodeShape`` (3.2) or
``sh:PropertyShape`` (3.3), and 3.1 makes a node a shape through its targets, its constraint parameters, being the value of
a shape-valued parameter, or being on the list that is the value of ``sh:and``/``sh:or``/``sh:xone``. A tool that lists the
entities of a shapes file by type needs those triples.

Two sources, both from the registry:

1. **The SHACL vocabulary** (``shacl_vocabulary``): RDFS entailment over the shapes graph plus the vocabulary's
   ``rdfs:domain``/``rdfs:range`` types things that are not shapes (the value of ``sh:group`` is a ``sh:PropertyGroup``, the
   subject of ``sh:validator`` a ``sh:ConstraintComponent``). The vocabulary's domain for ``sh:name`` and ``sh:description``
   is ``sh:Shape``, but a property group has them too, so those two are left out of the entailment.
2. **The rules** (``shacl_shacl_rules``): SHACL rules for what RDFS cannot say (a list walk, an absent ``sh:path``), and the node
   expressions under ``sh:values``/``sh:defaultValue``/``sh:expression`` (typed ``sh:NodeExpression``, at any nesting depth, with the cells
   of their argument lists typed ``rdf:List``) so that every node there has a shape that targets it (GitHub issue #22).

The result holds only new ``rdf:type`` triples, in the ``sh:`` namespace; it never contains what the shapes graph already
says, and the shapes graph is not changed.
"""

from __future__ import annotations

from starlayer.help import documented, has_help

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

import pyoxigraph as ox

from starlayer.graph.entailment.infer import ENTAILMENT
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.graph.show import Showable, plain
from starlayer.shacl.engine.graphs import new_graph
from starlayer.shacl.engine.terms import RDF, RDFS, SH, engine_view

_SH_NS = str(SH)
#: the closure of the shapes graph read on its own: whatever it imports is not part of the shape types
_RDFS_NO_IMPORTS = StarEntailment(ENTAILMENT.RDFS, ignore_imports=True)
#: the rules run on the shapes graph as it is, whatever it imports
_NO_IMPORTS = StarEntailment(ignore_imports=True)

# Left out of the vocabulary: their domain is sh:Shape, which would make a property group a shape.
_PREDICATES_WITHOUT_VOCABULARY_DOMAIN = (SH.name, SH.description, SH.order)

__all__ = ["TypeReason", "TypesExplanation", "explain_types", "infer_types"]


def _is_vocabulary_term(node: Any) -> bool:
    return isinstance(node, ox.NamedNode) and node.value.startswith(_SH_NS)


def _copy(graph: Any) -> Any:
    result = new_graph(graph)
    result.extend(list(graph.triples((None, None, None))))
    return result


@documented(see="05.12")
def infer_types(shapes_graph: Any) -> Any:
    """The ``rdf:type`` triples ``shapes_graph``'s structure entails and it does not already state, as an ``StarGraph``.

    ``shapes_graph`` is read as data and left unchanged. Its ``owl:imports`` are not resolved, whatever the graph's own import settings: the types
    of the file's own nodes do not depend on what it imports, and a file that names an import it cannot resolve is still typed.
    ``explain_types()`` gives the same triples with the reasons.
    """
    return _pipeline(shapes_graph, explain=False)[0]


def _pipeline(shapes_graph: Any, *, explain: bool) -> tuple[Any, Any, Any, tuple, Any]:
    """``(result, data, combined, source_rules, rules)``: the new types, the shapes graph read as data, that graph with the vocabulary (its domains and
    ranges as ``infer_types`` uses them) and, with ``explain``, every ``(triple, rule node, ...)`` a rule produced (else ``()``)."""
    from starlayer import starontology
    from starlayer.shacl.validator import apply_rules

    data = _copy(engine_view(shapes_graph, "shapes graph"))

    # 1. RDFS entailment over the shapes graph and the SHACL vocabulary; keep the new sh: types of nodes in the shapes graph.
    vocabulary = _copy(starontology.get_ontology_graph("shacl_vocabulary"))
    for predicate in _PREDICATES_WITHOUT_VOCABULARY_DOMAIN:
        for axiom in (RDFS.domain, RDFS.range):
            for value in list(vocabulary.objects(predicate, axiom)):
                vocabulary.remove((predicate, axiom, value))
    combined = _copy(data)
    combined.extend(list(vocabulary.triples((None, None, None))))
    # Not the vocabulary's own terms: an object such as sh:NodeShape (from an earlier pass's output) is a class, not a shape.
    nodes = {n for n in set(data.subjects()) | set(data.objects()) if not _is_vocabulary_term(n)}
    entailed = new_graph()
    entailed.extend(
        [
            (s, p, o)
            for s, p, o in combined.infer(_RDFS_NO_IMPORTS, mode="delta").triples((None, None, None))
            if p == RDF.type and s in nodes and isinstance(o, ox.NamedNode) and o.value.startswith(_SH_NS)
        ]
    )

    # 2. The rules, over the shapes graph with those types added (a value of sh:property is already a sh:PropertyShape).
    working = _copy(data)
    working.extend(list(entailed.triples((None, None, None))))
    rules = _copy(starontology.get_ontology_graph("shacl_shacl_rules"))
    sources: tuple = ()
    if explain:
        from starlayer.shacl import _adapter

        found = _adapter.rules_with_all_sources(data_graph=working, shacl_graph=rules, options={"entailment": _NO_IMPORTS})
        ruled = list(found.inferred)
        sources = found.source_rules
    else:
        ruled = list(apply_rules(working, shacl_graph=rules, entailment=_NO_IMPORTS).inferred_graph.triples((None, None, None)))

    result = new_graph(data)
    for triples in (entailed.triples((None, None, None)), ruled):
        result.extend([(s, p, o) for s, p, o in triples if p == RDF.type and not _is_vocabulary_term(s) and (s, p, o) not in data])
    return result, data, combined, sources, rules


_KIND_ORDER = {"rule": 0, "domain": 1, "range": 2, "subclass": 3}


_PREFIXES = {"sh": _SH_NS, "rdfs": str(RDFS), "rdf": str(RDF), "stsh": "https://github.com/hidden-graph/starlayer/ns/shacl#"}


def _term_text(term: Any) -> str:
    from starlayer.graph.qnames import JsonTerms

    return str(JsonTerms(_PREFIXES, defaults=False)(term))


@has_help
@dataclass(frozen=True)
class TypeReason(Showable):
    """One reason a type is inferred. ``kind`` is one of:

    - ``"rule"``: ``rule`` (an IRI or blank node of ``shacl_shacl_rules``) produces the triple; ``rule_shape`` is the shape that has it as a
      ``sh:rule`` (a rule is mostly a blank node, so this names it), ``None`` for a rule that belongs to no shape;
    - ``"domain"``: ``triple`` ``(n, p, o)`` is in the shapes graph and ``axiom`` ``(q, rdfs:domain, D)`` types its subject, where ``q`` is ``predicate`` or
      a super-property of it; ``via_class`` is ``D`` when ``D`` is a proper subclass of the inferred class (``None`` when it is the class itself);
    - ``"range"``: the same for ``axiom`` ``(q, rdfs:range, D)`` and the object of ``triple``;
    - ``"subclass"``: the node already has the type ``via_class`` (stated, or inferred as another entry of the result) and that class is a proper
      subclass of the inferred one.

    The sub-property and sub-class steps are named by ``axiom`` and ``via_class``, not listed as a chain."""

    kind: str
    rule: Any = None
    rule_shape: Any = None
    predicate: Any = None
    axiom: tuple | None = None
    via_class: Any = None
    triple: tuple | None = None

    @property
    def text(self) -> str:
        """A readable one-line form of the reason."""
        t = _term_text
        if self.kind == "rule":
            return f"rule of {t(self.rule_shape)}" if self.rule_shape is not None else f"rule {t(self.rule)}"
        if self.kind == "subclass":
            return f"the node has the type {t(self.via_class)}, a subclass of it"
        axiom = f"{t(self.axiom[0])} {t(self.axiom[1])} {t(self.axiom[2])}" if self.axiom else ""
        used = " ".join(t(x) for x in self.triple) if self.triple else ""
        via = f", then a subclass of {t(self.via_class)}" if self.via_class is not None else ""
        return f"{self.kind}: {axiom} applied to {used}{via}"

    def _show_prefixes(self) -> Mapping[str, str]:
        return _PREFIXES

    def _sort_key(self) -> tuple:
        parts = [self.rule_shape, self.rule, self.predicate, *(self.axiom or ()), self.via_class, *(self.triple or ())]
        return (_KIND_ORDER[self.kind], tuple("" if x is None else str(x) for x in parts))

    def _show(self, terms: Any) -> dict[str, Any]:
        out: dict[str, Any] = {"kind": self.kind}
        for name in ("rule", "rule_shape", "predicate", "axiom", "via_class", "triple"):
            value = getattr(self, name)
            if value is not None:
                out[name] = plain(value, terms)
        out["text"] = self.text
        return out


@has_help
@dataclass(frozen=True)
class TypesExplanation(Showable):
    """The result of ``explain_types()``: ``graph`` holds exactly the triples ``infer_types()`` returns, and ``reasons`` maps each of them, as a
    ``(node, rdf:type, class)`` tuple, to a list of ``TypeReason`` (all of them, in a fixed order: rules first, then domain, range and subclass reasons,
    each by their terms). ``to_json()`` lists the types sorted, each with its reasons; the graph is shown with ``graph.serialize()``."""

    graph: Any = field(repr=False)
    reasons: Mapping[tuple, list[TypeReason]]

    def _show_prefixes(self) -> Mapping[str, str]:
        return _PREFIXES

    def _show(self, terms: Any) -> dict[str, Any]:
        ordered = sorted(self.reasons, key=lambda t: tuple(str(x) for x in t))
        return {
            "types": [
                {"node": terms(s), "type": terms(o), "reasons": [r._show(terms) for r in self.reasons[(s, p, o)]]} for s, p, o in ordered
            ]
        }


def _closure(graph: Any, start: Any, predicate: Any) -> set:
    """``start`` and everything reached from it by ``predicate`` (``rdfs:subPropertyOf*`` upwards)."""
    seen = {start}
    todo = [start]
    while todo:
        for found in graph.objects(todo.pop(), predicate):
            if found not in seen:
                seen.add(found)
                todo.append(found)
    return seen


def _rdfs_reasons(node: Any, cls: Any, combined: Any, types_of_node: Iterable[Any]) -> list[TypeReason]:
    reasons: list[TypeReason] = []
    for axiom_predicate, kind, incoming in ((RDFS.domain, "domain", False), (RDFS.range, "range", True)):
        used = combined.triples((None, None, node)) if incoming else combined.triples((node, None, None))
        for s, p, o in used:
            for q in _closure(combined, p, RDFS.subPropertyOf):
                for d in combined.objects(q, axiom_predicate):
                    if d == cls or cls in _closure(combined, d, RDFS.subClassOf):
                        reasons.append(
                            TypeReason(kind, predicate=p, axiom=(q, axiom_predicate, d), triple=(s, p, o), via_class=None if d == cls else d)
                        )
    for t in types_of_node:
        if t != cls and cls in _closure(combined, t, RDFS.subClassOf):
            reasons.append(TypeReason("subclass", via_class=t))
    return reasons


@documented(see="05.12")
def explain_types(shapes_graph: Any) -> TypesExplanation:
    """``infer_types()`` with the reasons: the new ``rdf:type`` triples of ``shapes_graph`` as ``.graph`` (the same triples, whatever the graph says)
    and, in ``.reasons``, for each of them every ``TypeReason`` found, never one picked among several.

    - **Rules**: every rule of ``shacl_shacl_rules`` whose output, in the run that reached the fixpoint, contains the triple is a ``"rule"`` reason,
      also a rule that produced it after another had added it, and a rule that produced a type the RDFS step had already entailed. A rule that did
      not run again because nothing it reads changed did not derive anything new; its earlier output counts.
    - **The vocabulary** (and any axiom in the file), found afterwards for each inferred type ``(n, rdf:type, C)``: a triple about ``n`` in the file (or, for a node the vocabulary also describes, in the vocabulary)
      whose predicate, or a super-property of it, has an ``rdfs:domain`` (``n`` the subject) or ``rdfs:range`` (``n`` the object) that is ``C`` or a
      subclass of ``C`` (``"domain"``, ``"range"``); and a type ``n`` already has, stated or inferred, that is a subclass of ``C`` (``"subclass"``).
      The domains of ``sh:name``, ``sh:description`` and ``sh:order`` are left out, as in ``infer_types()``.

    A triple with no reason would be a gap in this explanation, not in the types: it stays in ``.graph`` with an empty list. The engine and the
    types are the ones ``infer_types()`` uses; ``shapes_graph`` is left unchanged."""
    result, data, combined, sources, rules = _pipeline(shapes_graph, explain=True)
    rule_shape = {rule: shape for shape, _p, rule in rules.triples((None, SH.rule, None))}
    by_rule: dict[tuple, list[TypeReason]] = {}
    for triple, rule_node, *_rest in sources:
        by_rule.setdefault(triple, [])
        if all(r.rule != rule_node for r in by_rule[triple]):
            by_rule[triple].append(TypeReason("rule", rule=rule_node, rule_shape=rule_shape.get(rule_node)))
    types_of: dict[Any, set] = {}
    for s, _p, o in data.triples((None, RDF.type, None)):
        types_of.setdefault(s, set()).add(o)
    for s, _p, o in result.triples((None, RDF.type, None)):
        types_of.setdefault(s, set()).add(o)
    reasons: dict[tuple, list[TypeReason]] = {}
    for s, p, o in result.triples((None, None, None)):
        found = list(by_rule.get((s, p, o), ())) + _rdfs_reasons(s, o, combined, types_of.get(s, ()))
        reasons[(s, p, o)] = sorted(dict.fromkeys(found), key=TypeReason._sort_key)
    return TypesExplanation(graph=result, reasons=reasons)
