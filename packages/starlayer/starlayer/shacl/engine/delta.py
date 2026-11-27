"""Semi-naive evaluation of a monotone SPARQL rule: what a rule gives from the triples added since it last ran.

A rule that is run again after other triples were inferred gives, besides what it gave, only solutions that use at least one of the new triples, when its
query is monotone (patterns, ``UNION``, ``FILTER``, ``BIND`` and ``VALUES``, none of ``OPTIONAL``, ``MINUS``, ``EXISTS`` and ``NOT EXISTS``, an aggregate, a
sub-select or a function of the shapes graph: adding a triple can never take a solution away, so every solution of the new data that was not one of the old
data uses a new triple). ``delta_plan`` finds, in the ``WHERE`` part, the triple patterns whose predicate is a name (not a path, not a variable); for each of
them it writes a variant of the query in which that pattern is replaced by ``VALUES`` of the new triples, and the ``UNION`` branches that do not hold it are
left out (they gave all they could the last time). Running the variants for the patterns whose predicate changed gives the new solutions, and some old
ones; the triples they infer that were not inferred are the triples the whole query would add, so the fixpoint, the iterations and the records are those of
running the whole query (``rules._Run``; ``tests/shacl/engine/test_rule_delta.py`` compares the two).

Nothing here is used unless the query is known to be monotone and every changed predicate it reads is read by a pattern it can take the new triples for.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import pyoxigraph as ox

from starlayer.sparql.parse_sparql import Node, ast_to_triples, parse_sparql
from starlayer.sparql.sqe._memtree import TreeIndex
from starlayer.sparql.sqe.to_text import render_sqe_tree

# What makes a query non-monotone, or reads the data in a way a variant cannot be made for.
_REFUSED = frozenset(
    {
        "Optional", "Minus", "Graph", "Service", "SubSelect", "Exists", "NotExists", "FunctionCall", "TripleTerm",
        "COUNT", "SUM", "MIN", "MAX", "AVG", "SAMPLE", "GROUP_CONCAT",
        "BNODE", "RAND", "UUID", "STRUUID",
    }
)  # fmt: skip
_MARK = "urn:starlayer:delta"


@dataclass(frozen=True)
class DeltaPattern:
    """A triple pattern of the rule's ``WHERE`` that a variant can take the new triples for, and the variant."""

    predicate: ox.NamedNode
    subject: Any  # a pyoxigraph Variable or a constant
    object: Any
    columns: tuple[str, ...]  # the variables of the pattern, in the order of the VALUES of the variant
    marker: str  # the text in the variant to be replaced by the rows of new triples
    text: str  # the variant
    bare: bool  # one variable: SPARQL writes its VALUES with bare terms, ``VALUES ?x { <a> <b> }``, not ``VALUES (?x) { (<a>) (<b>) }``


@dataclass(frozen=True)
class DeltaPlan:
    """The variants of one rule query. ``patterns`` for the predicates a variant can be made for; ``other`` the predicates read in any other way (a path),
    for which a change means the whole query has to be run."""

    patterns: tuple[DeltaPattern, ...]
    other: frozenset

    def predicates(self) -> frozenset:
        return frozenset(p.predicate for p in self.patterns)


def _clone(item: Any) -> Any:
    if isinstance(item, Node):
        copy = Node(item.kind, **{k: _clone(v) for k, v in item.f.items()})
        copy.pos = item.pos
        return copy
    if isinstance(item, list):
        return [_clone(i) for i in item]
    if isinstance(item, tuple):
        return tuple(_clone(i) for i in item)
    return item


def _contains(item: Any, target: Node) -> bool:
    if item is target:
        return True
    if isinstance(item, Node):
        return any(_contains(v, target) for v in item.f.values())
    if isinstance(item, (list, tuple)):
        return any(_contains(i, target) for i in item)
    return False


def _rewrite(item: Any, target: Node, replacement: Node) -> Any:
    """``item`` with ``target`` replaced, and every ``UNION`` that holds it cut down to the branch that does."""
    if item is target:
        return replacement
    if isinstance(item, list):
        return [_rewrite(i, target, replacement) for i in item]
    if isinstance(item, tuple):
        return tuple(_rewrite(i, target, replacement) for i in item)
    if isinstance(item, Node):
        if item.kind == "Union":
            for alt in item.f["alts"]:
                if _contains(alt, target):
                    return Node("Union", alts=[_rewrite(alt, target, replacement)])
        for key, value in list(item.f.items()):
            item.f[key] = _rewrite(value, target, replacement)
    return item


@lru_cache(maxsize=256)
def delta_plan(text: str) -> DeltaPlan | None:
    """The variants of the CONSTRUCT ``text`` for the triples a rule has not seen, or ``None`` when its query is not one they can be made for (it can
    give a solution less when a triple is added, it reads in a way this does not follow, or it has no template of its own)."""
    try:
        ast = parse_sparql(text)
    except Exception:  # noqa: BLE001  (the run says what is wrong with it)
        return None
    if ast.kind != "ConstructQuery" or not ast.f.get("template") or ast.f.get("limit") or ast.f.get("offset"):
        return None
    where = ast.f.get("where")
    found: list[Node] = []
    other: set = set()
    refused = False

    def path(item: Any) -> None:
        nonlocal refused
        if isinstance(item, ox.NamedNode):
            other.add(item)
        elif isinstance(item, Node) and item.kind in ("PathInverse", "PathSequence", "PathAlternative"):
            for value in item.f.values():
                for part in value if isinstance(value, (list, tuple)) else (value,):
                    path(part)
        elif isinstance(item, Node) and item.kind == "PathElt":
            path(item.f.get("path"))
        else:
            refused = True

    def walk(item: Any) -> None:
        nonlocal refused
        if isinstance(item, Node):
            if item.kind in _REFUSED:
                refused = True
            elif item.kind == "TriplePattern":
                predicate = item.f.get("p")
                if isinstance(predicate, ox.NamedNode):
                    found.append(item)
                elif isinstance(predicate, ox.Variable):
                    refused = True
                else:
                    path(predicate)
            for value in item.f.values():
                walk(value)
        elif isinstance(item, (list, tuple)):
            for value in item:
                walk(value)

    walk(where)
    for key in ("group_by", "having"):
        if ast.f.get(key):
            refused = True
    if refused or not found:
        return None
    patterns: list[DeltaPattern] = []
    for index, pattern in enumerate(found):
        subject, obj = pattern.f["s"], pattern.f["o"]
        if any(isinstance(t, ox.BlankNode) for t in (subject, obj)):
            return None
        columns: list[ox.Variable] = []
        for term in (subject, obj):
            if isinstance(term, ox.Variable) and term not in columns:
                columns.append(term)
        if not columns:
            return None
        marker_terms = [ox.NamedNode(f"{_MARK}:{index}:{i}") for i in range(len(columns))]
        variant = _clone(ast)
        clones = _walk_patterns(variant.f["where"], [])
        target = clones[index]
        replacement = Node("Values", vars=list(columns), rows=[list(marker_terms)])
        variant.f["where"] = _rewrite(variant.f["where"], target, replacement)
        triples, root = ast_to_triples(variant)
        rendered = render_sqe_tree(TreeIndex(triples), root)
        bare = len(columns) == 1
        marker = f"<{marker_terms[0].value}>" if bare else "(" + " ".join(f"<{t.value}>" for t in marker_terms) + ")"
        if rendered.count(marker) != 1:
            return None
        patterns.append(DeltaPattern(pattern.f["p"], subject, obj, tuple(c.value for c in columns), marker, rendered, bare))
    return DeltaPlan(tuple(patterns), frozenset(other))


def _walk_patterns(item: Any, out: list[Node]) -> list[Node]:
    if isinstance(item, Node):
        if item.kind == "TriplePattern" and isinstance(item.f.get("p"), ox.NamedNode):
            out.append(item)
        for value in item.f.values():
            _walk_patterns(value, out)
    elif isinstance(item, (list, tuple)):
        for value in item:
            _walk_patterns(value, out)
    return out


def rows_for(pattern: DeltaPattern, triples: list[tuple[Any, Any, Any]]) -> list[tuple[Any, ...]]:
    """The rows of ``VALUES`` for ``pattern`` from the new triples of its predicate: those the pattern's constants allow, as the values of its variables."""
    rows: list[tuple[Any, ...]] = []
    for s, _p, o in triples:
        if not isinstance(pattern.subject, ox.Variable) and pattern.subject != s:
            continue
        if not isinstance(pattern.object, ox.Variable) and pattern.object != o:
            continue
        bound: dict[str, Any] = {}
        if isinstance(pattern.subject, ox.Variable):
            bound[pattern.subject.value] = s
        if isinstance(pattern.object, ox.Variable):
            if bound.get(pattern.object.value, o) != o:  # the same variable twice: both must be the same term
                continue
            bound[pattern.object.value] = o
        rows.append(tuple(bound[c] for c in pattern.columns))
    return rows


def variant_text(pattern: DeltaPattern, rows: list[tuple[Any, ...]]) -> str:
    """The variant of ``pattern`` for these rows (``rows_for``)."""
    from starlayer.graph.execution.run import _sparql_term

    if pattern.bare:
        filled = " ".join(_sparql_term(r[0]) for r in rows)
    else:
        filled = " ".join("(" + " ".join(_sparql_term(t) for t in r) + ")" for r in rows)
    return pattern.text.replace(pattern.marker, filled)
