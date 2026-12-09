"""``StarForm.search()``: the nodes that could be added as a value of one field, a page at a time (SHACL UI guide 05.07.2.13).

A field's candidates are the nodes that satisfy the value constraints of every property shape of its path. They are found in two groups of work, so
that a list too long to be useful costs little:

1. **The quick group.** The starting list (the members of ``sh:in``, the instances of ``sh:class``, the nodes that ``sh:hasValue`` names, else every IRI and
   literal of the data graph; blank nodes are never offered), the tests that read only the node (``sh:datatype``, ``sh:nodeKind``) and the search text,
   which keeps the nodes whose label contains it. The result is then counted: more than ``max_candidates`` is ``too_many``, with no values and no more work.
2. **The slow group,** only for a list that fits: every other constraint of the field's property shapes (``sh:node``, ``sh:pattern``, ``sh:sparql``, ...), tried
   with ``check_value`` on each node. It is skipped when the shapes have no such constraint.

The result is ordered by label (case-insensitive, then exactly), then by the node, so a page always starts where the last one ended. The checked list is kept for a
short time, longer for a longer list, so the pages of one search come from one result; it is dropped when another node is loaded, on ``refresh()``, when the
store is written through the library, or with ``fresh=True``. The text, the language, the field and the focus node are part of the key.

A literal in the results carries its language tag. Without ``language`` the form's languages decide: of the literals found, those in the first language of the
list that any literal has (an untagged literal counts as ``""``); ``"fr"`` keeps only that tag, ``""`` only the untagged and ``"*"`` every language. An IRI has no
language and is never dropped by it.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

import pyoxigraph as ox

from starlayer.errors import ShapeError
from starlayer.shacl.engine.components.core_value import rdf_list
from starlayer.shacl.engine.paths import canonical_path_text, parse_path
from starlayer.shacl.engine.plan import SH
from starlayer.shacl.engine.terms import Literal, NamedNode, text
from starlayer.shacl.ui.field_info import term_key
from starlayer.shacl.ui.labels import Labels, _matches

DEFAULT_LIMIT = 100
DEFAULT_MAX_CANDIDATES = 10000

# what a property shape may say that the starting list and the quick tests already settle, or that is about no value at all
_QUIET = frozenset(
    SH[name]
    for name in (
        "path", "name", "description", "order", "group", "minCount", "maxCount", "defaultValue", "deactivated", "message", "severity",
        "datatype", "nodeKind", "class", "in", "hasValue", "rootClass",
    )
)
_QUIET_NAMESPACES = ("http://www.w3.org/ns/shacl-ui/", "https://github.com/hidden-graph/starlayer/ns/shacl#")
_RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")


@dataclass(frozen=True)
class SearchValue:
    """One node a search returns: its ``term``, its ``label`` (one literal, chosen by the form's label and language rules) and, for a literal that has one, its ``language`` tag."""

    term: Any
    label: Any
    language: str | None = None


@dataclass(frozen=True)
class SearchResult:
    """One page of a search: ``values`` (the nodes of this page), ``more`` (another page follows), ``offset`` and ``limit`` (the page; the next one starts at ``offset + limit``),
    ``total`` (how many nodes match, None when that cannot be counted), ``too_many`` (more than ``max_candidates`` were left after the search text: no values, ask the user to narrow the
    search) and ``too_short`` (False for now: the guard of a remote search is not built). ``search`` and ``language`` are what the result answers, so a front end can drop an answer that no
    longer matches what the user typed."""

    values: tuple[SearchValue, ...]
    more: bool
    offset: int
    limit: int
    total: int | None
    too_many: bool = False
    too_short: bool = False
    search: str = ""
    language: str | None = None
    _words: Any = None

    def to_dict(self) -> dict[str, Any]:
        """The result as plain Python values: what ``to_json`` writes. ``too_many`` and ``too_short`` are there only when true."""
        out: dict[str, Any] = {
            "values": [_value_dict(self._words, v) for v in self.values],
            "more": self.more,
            "offset": self.offset,
            "limit": self.limit,
            "total": self.total,
        }
        if self.too_many:
            out["too_many"] = True
        if self.too_short:
            out["too_short"] = True
        return out

    def to_json(self, indent: int | None = None) -> str:
        """The result as JSON text."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


def _value_dict(words: Any, value: SearchValue) -> dict[str, Any]:
    term = value.term
    shown = term.value if isinstance(term, Literal) else words.data(term)
    out: dict[str, Any] = {"value": shown, "label": value.label.value if hasattr(value.label, "value") else text(value.label)}
    if value.language:
        out["language"] = value.language
    return out


class SearchCache:
    """The checked lists of recent searches, each kept for a time that grows with its length (a long list costs more to build)."""

    def __init__(self) -> None:
        self._kept: dict[Any, tuple[float, list]] = {}

    @staticmethod
    def lifetime(length: int) -> float:
        """Seconds a list of ``length`` nodes is kept: 10, and one more for every fifty nodes, at most ten minutes."""
        return min(600.0, 10.0 + length / 50.0)

    def get(self, key: Any) -> list | None:
        kept = self._kept.get(key)
        if kept is None:
            return None
        if kept[0] < time.monotonic():
            del self._kept[key]
            return None
        return kept[1]

    def put(self, key: Any, items: list) -> None:
        now = time.monotonic()
        self._kept = {k: v for k, v in self._kept.items() if v[0] >= now}
        self._kept[key] = (now + self.lifetime(len(items)), items)

    def clear(self) -> None:
        self._kept.clear()


def check_arguments(path: Any, search: Any, limit: Any, offset: Any, fresh: Any, max_candidates: Any, language: Any) -> None:
    """The arguments of a call are checked (a ``ValueError``)."""
    if not isinstance(path, (str, ox.NamedNode, ox.BlankNode)):
        raise ValueError("path must be a field's path: its text in the template (``ex:customer``), or its IRI; got " + repr(path))
    if not isinstance(search, str):
        raise ValueError("search must be text, got " + repr(search))
    for name, value, least in (("limit", limit, 1), ("offset", offset, 0)):
        if isinstance(value, bool) or not isinstance(value, int) or value < least:
            raise ValueError(f"{name} must be a whole number of at least {least}, got {value!r}")
    if max_candidates is not None and (isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or max_candidates < 1):
        raise ValueError("max_candidates must be a whole number of at least 1, got " + repr(max_candidates))
    if language is not None and not isinstance(language, str):
        raise ValueError("language must be a tag, an empty string, \"*\" or None, got " + repr(language))
    if not isinstance(fresh, bool):
        raise ValueError("fresh must be True or False, got " + repr(fresh))


def run(form: Any, path: Any, search: str, *, limit: int, offset: int, fresh: bool, max_candidates: int | None, language: str | None, nested_form: Any, nested_node: Any) -> SearchResult:
    """``StarForm.search``: see the module docstring."""
    from starlayer.shacl.form import _as_term, _data_view  # noqa: F401  (the form's own helpers)

    check_arguments(path, search, limit, offset, fresh, max_candidates, language)
    setup = form._setup
    if setup.data is None:
        raise ValueError("search needs a data graph: give data_graph= to build_form")
    shapes, data = setup.shapes, setup.data
    ceiling = max_candidates if max_candidates is not None else form.max_candidates

    shape = _as_term(nested_form, shapes, data) if nested_form is not None else None
    template = form._template_of(shape)
    field = form._find(template, path)
    if field is None:
        where = "the form " + text(setup.node_shape) if template is form._assembly else "the nested form " + text(shape)
        raise ValueError(f"{path!r} is not a field of {where}")
    focus = _as_term(nested_node, shapes, data) if nested_node is not None else (form.data.focus_node if form.data is not None and shape is None else None)

    store = getattr(data, "store", None)
    version = None
    if store is not None:
        from starlayer.graph.execution import union

        version = union.version_of(store).stamp()
    key = (canonical_path_text(parse_path(shapes, field.path_term)), shape, focus, search.casefold(), language, ceiling, version)
    words = form._words()
    items = None if fresh else form._cache.get(key)
    if items is None:
        found = _candidates(form, field, focus, search, language, ceiling)
        if found is None:
            return SearchResult(values=(), more=False, offset=offset, limit=limit, total=None, too_many=True, search=search, language=language, _words=words)
        items = found
        form._cache.put(key, items)
    page = items[offset : offset + limit]
    return SearchResult(values=tuple(page), more=offset + limit < len(items), offset=offset, limit=limit, total=len(items), search=search, language=language, _words=words)


def _candidates(form: Any, field: Any, focus: Any, search: str, language: str | None, ceiling: int) -> list[SearchValue] | None:
    """The checked, ordered list for one search; None when the quick group leaves more than ``ceiling`` nodes."""
    from starlayer.shacl import _adapter

    setup = form._setup
    shapes, data = setup.shapes, setup.data
    props = list(field.property_shapes)
    labels = Labels(shapes, data, setup.languages, setup.label_preference)

    # --- the quick group: the starting list, the tests that read only the node, the search text
    start = _starting_list(setup, props, focus)
    start = [t for t in start if _quick_ok(shapes, props, t)]
    applicable = sorted({o for p in props for o in shapes.objects(p, SH.node) if not isinstance(o, Literal)}, key=term_key)
    labelled = [(t, labels.value_label(t, applicable)) for t in start]
    needle = search.casefold()
    if needle:
        labelled = [(t, lab) for t, lab in labelled if needle in lab.value.casefold()]
    labelled = _by_language(labelled, language, labels)
    if len(labelled) > ceiling:
        return None

    # --- the slow group: the other constraints of each property shape, only for a list that fits
    if _needs_check(shapes, props):
        from starlayer.shacl.form import _COUNT_COMPONENTS, _simple_predicate
        from starlayer.shacl.engine.plan import Plan

        plan = Plan(shapes_graph=shapes)
        scratch = focus if focus is not None else ox.BlankNode()
        kept = []
        for term, lab in labelled:
            ok = True
            for prop in props:
                if _simple_predicate(plan.shape(prop).path) is None:
                    continue
                try:
                    outcome = _adapter.check_value(
                        data_graph=data, shacl_graph=shapes, property_shape=prop, focus=scratch, value=term,
                        subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph, conformance_disallows=setup.floor,
                    )
                except ValueError:
                    continue
                if any(r.component not in _COUNT_COMPONENTS for r in outcome.results):
                    ok = False
                    break
            if ok:
                kept.append((term, lab))
        labelled = kept

    labelled.sort(key=lambda pair: (pair[1].value.casefold(), pair[1].value, term_key(pair[0])))
    return [SearchValue(term, lab, (term.language or None) if isinstance(term, Literal) else None) for term, lab in labelled]


def _starting_list(setup: Any, props: list[Any], focus: Any) -> list[Any]:
    """Where the search starts: what ``sh:in``, ``sh:hasValue`` or ``sh:class`` name (every shape that names values must agree: the lists intersect), else every IRI and literal of the data graph."""
    from starlayer.shacl import _adapter

    named: set | None = None
    for prop in props:
        try:
            found = _adapter.candidate_values(
                data_graph=setup.data, shacl_graph=setup.shapes, property_shape=prop, focus=focus, only_valid=False,
                subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph, conformance_disallows=setup.floor,
            )
        except ShapeError as error:
            if "sh:in needs an rdf:list" not in str(error):
                raise
            continue  # sh:in as a node expression names no list: the slow group tests it on each node of the other lists
        if found.kind != "open":
            named = set(found.values) if named is None else named & set(found.values)
    if named is None:
        seen: set = set()
        for s, _p, o in setup.data.triples((None, None, None)):
            for term in (s, o):
                if isinstance(term, (ox.NamedNode, ox.Literal)):
                    seen.add(term)
        named = seen
    return [t for t in named if isinstance(t, (ox.NamedNode, ox.Literal))]  # never a blank node


def _quick_ok(shapes: Any, props: list[Any], term: Any) -> bool:
    """The tests that read only the node: ``sh:datatype`` and ``sh:nodeKind`` of every property shape."""
    for prop in props:
        for datatype in shapes.objects(prop, SH.datatype):
            if not (isinstance(term, Literal) and term.datatype == datatype):
                return False
        for kind in shapes.objects(prop, SH.nodeKind):
            name = kind.value.rsplit("#", 1)[-1] if isinstance(kind, NamedNode) else ""
            is_iri, is_lit = isinstance(term, ox.NamedNode), isinstance(term, ox.Literal)
            if not {"IRI": is_iri, "Literal": is_lit, "BlankNodeOrIRI": is_iri, "IRIOrLiteral": is_iri or is_lit, "BlankNodeOrLiteral": is_lit, "BlankNode": False}.get(name, True):
                return False
    return True


def _needs_check(shapes: Any, props: list[Any]) -> bool:
    """Whether a property shape says anything that the starting list and the quick tests have not settled: any predicate other than the quiet ones."""
    for prop in props:
        for predicate in {p for p in shapes.predicates(prop)} if hasattr(shapes, "predicates") else {p for _s, p, _o in shapes.triples((prop, None, None))}:
            if predicate == SH["in"] and any(rdf_list(shapes, o) is None for o in shapes.objects(prop, predicate)):
                return True  # sh:in as a node expression (not a list) is not settled by the starting list
            if predicate == _RDF_TYPE or predicate in _QUIET or predicate.value.startswith(_QUIET_NAMESPACES):
                continue
            return True
    return False


def _by_language(labelled: list, language: str | None, labels: Labels) -> list:
    """The literals kept by the ``language`` argument, or by the form's languages when it is None; IRIs are always kept."""
    literals = [(t, lab) for t, lab in labelled if isinstance(t, Literal)]
    others = [(t, lab) for t, lab in labelled if not isinstance(t, Literal)]
    if not literals or language == "*":
        return labelled
    tag = lambda term: (term.language or "").lower()  # noqa: E731
    if language is not None:
        wanted = language.lower()
        kept = [(t, lab) for t, lab in literals if _matches(tag(t), wanted)]
    else:
        kept = []
        for wanted in labels.languages:
            kept = [(t, lab) for t, lab in literals if _matches(tag(t), wanted)]
            if kept:
                break
        else:
            smallest = min(tag(t) for t, _ in literals)  # no language of the list is there: the smallest tag, the same everywhere
            kept = [(t, lab) for t, lab in literals if tag(t) == smallest]
    return others + kept
