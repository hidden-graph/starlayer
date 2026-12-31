"""SHACL 1.2 User Interfaces' widget *selection* algorithm
(``shui:WidgetScore``/``shui:WidgetAcceptMatcher``,
https://www.w3.org/TR/shacl12-ui/ Scoring System and Widget Selection) - not a
pySHACL patch, new additive public surface built entirely on the existing
public ``starlayer.shacl.validate()``. The spec's own Matcher Function is
"two ordinary SHACL validations" (the shape node against a scoring-graph
shape, the focus node against a data-graph shape), confirmed via a direct
spec fetch - see ``docs/shacl/implementation-plan.md`` item 3 for the full
design history this module executes.

``shui:editor``/``shui:viewer`` annotations (compatibility, not selection)
are a separate, already-shipped concern - see
``starlayer.starontology``'s ``stsh:ShuiPredicateShapes`` and
``docs/guides/05.07-shacl-ui.ipynb``.

**Deliberately tolerant of `shui:WidgetAcceptMatcher`'s own cardinality**:
as of the 2026-10-16 spec re-check, `shui:WidgetAcceptMatcher` has no
formal upstream shape at all (unlike `shui:WidgetScore`, which does - see
`starontology`'s own `stsh:WidgetScoreShape`), and is actively contested
upstream (w3c/data-shapes#1249, open/unmerged, proposing to change its
`shui:widget` cardinality from "exactly one" to "at least one"). This
module reads whatever `shui:widget`/`shui:dataGraphShape`/
`shui:shapesGraphShape` triples are actually present on a matcher node
directly, assuming no particular cardinality, so it tolerates either
reading without needing to change if/when that PR lands.
"""

from __future__ import annotations

from starlayer.help import documented, has_help

import threading
import weakref
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from typing import Any, Literal, NamedTuple

import pyoxigraph as ox

from starlayer.graph.core import StarDataset, StarGraph

# The terms are pyoxigraph terms. The graphs are read as they are (``StarGraph`` / ``StarDataset`` / ``pyoxigraph.Store``), with
# no copy; an rdflib graph or term is a ``TypeError``.
from starlayer.graph.namespaces import SHUI  # noqa: E402,F401
from starlayer.graph.show import showable
from starlayer.shacl.engine.terms import RDF, SH, n3
from starlayer.shacl.ui.field_info import (
    default_order,
    first_number,
    names_of,
    path_forms,
    path_from_text,
    path_key,
    path_of,
    prefixed_path,
    sort_key,
    term_key,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader

Role = Literal["editor", "viewer"]


class _EveryWidget:
    """The type of ``EVERY_WIDGET``, the default of ``implemented=``."""

    def __repr__(self) -> str:
        return "<every widget>"

    def __reduce__(self) -> Any:
        return "EVERY_WIDGET"  # the one object, by its module-level name


EVERY_WIDGET: Any = _EveryWidget()
"""The default of ``implemented=``: the application implements every widget. ``None`` and an empty collection both mean it implements none."""


class _Namer:
    """How a result writes its terms when it prints itself: the prefixes of the shapes graph for IRIs and literals (``text``), ``None``
    as such, and blank nodes numbered ``_:b1``, ``_:b2`` in order of appearance, since their labels are generated and differ from run to run. It is a
    way to read a result, not a format: the keys and values are the terms themselves."""

    def __init__(self, text: Any = None) -> None:
        self.text, self.blanks = text, {}

    def __call__(self, term: Any) -> str:
        if term is None:
            return "None"
        if isinstance(term, ox.BlankNode):
            return self.blanks.setdefault(term.value, f"_:b{len(self.blanks) + 1}")
        return self.text(term) if self.text is not None else n3(term)


def _terms_of(shapes_graph: Any) -> Any:
    """A function that writes a term as the shapes graph writes it, with that graph's prefixes."""
    from starlayer.shacl.engine.text import Words, plain_term

    view = Words(shapes_graph, shapes_graph).shapes_graph
    return lambda term: plain_term(view, term)


def _field_text(field: Any, name: Any, indent: str) -> str:
    """One field as it prints: its attributes in the order the guide lists them, the value widgets one to a line. Terms are named in the order they are
    written, so blank nodes are numbered in reading order."""
    pad = indent + "    "
    shapes = ", ".join(name(shape) for shape in field.property_shapes) + ("," if len(field.property_shapes) == 1 else "")
    lines = [f"{name(value)}: {name(widget)}" for value, widget in field.value_widgets.items()]
    body = (",\n" + pad + "                ").join(lines)
    return (
        f"WidgetField(\n{pad}path={field.path},\n{pad}property_shapes=({shapes}),\n{pad}multi={field.multi},\n"
        f"{pad}default_widget={name(field.default_widget)},\n{pad}value_dependence=\"{field.value_dependence}\",\n{pad}value_widgets={{{body}}})"
    )


@has_help
@showable
class WidgetAnswer(NamedTuple):
    """What :meth:`WidgetField.widget_for` returns: the ``widget`` and whether the value was ``listed`` in ``value_widgets`` (else it is the default)."""

    widget: Any
    listed: bool


@has_help
@showable
@dataclass(repr=False)
class WidgetField:
    """One field of the result of :func:`select_widgets`, the draft's property UI component, and what links it to the shapes it came from. The labels and
    layout of a field (``sh:name``, ``sh:order``, ``sh:group``) are in the shapes graph and in ``build_form()``, which has everything a form needs; the
    field does not repeat them.

    A field is one ``sh:path``. ``property_shapes`` are the property shapes of the node shape that have that path, in order (``sh:order``, none last,
    then IRI text); one property shape is the usual case. ``path`` is the text of the path as the shapes graph writes it, with that graph's prefixes
    in Turtle (``ex:email``, ``( ex:address ex:city )``, ``[ sh:inversePath ex:knows ]``; ``<iri>`` for an IRI with no prefix): the full-IRI key read back to what the
    shapes graph shows, so a complex path is not a blank node. The ``sh:path`` term is not kept: ``property_shapes`` lead to it. ``multi`` is a fact about the data:
    True when the focus node has more than one value at the end of the path, False for one or none, None when no focus node and data graph were given,
    so it is not known. It holds whatever the widget is and whether or not a data condition was consulted.

    ``default_widget`` is the widget selected when no value is consulted: for a value that is not there yet, and for every value that has no entry in
    ``value_widgets``. ``None`` when no widget matches. It is not ``sh:defaultValue``. ``value_dependence`` says whether the values can change it:
    ``"none"`` when no data condition applies to the field, so ``default_widget`` is final for every value; ``"same"`` when data conditions apply and the
    values of the focus node (or the one ``value_node``) were checked and every one gets ``default_widget``; ``"differs"`` when some value gets another
    widget, and then ``value_widgets`` is ``{value: widget}`` for every value checked; ``"unchecked"`` when data conditions apply and no value was given
    to check. ``value_widgets`` is empty except for ``"differs"``. In ``"same"``, ``"differs"`` and ``"unchecked"`` ``default_widget`` is provisional for a
    value that was not checked: it may be another widget once the value is known, which a ``value_node=`` call answers. :meth:`widget_for` reads one
    value."""

    property_shapes: tuple = ()
    path: str = ""
    multi: bool | None = None
    default_widget: Any = None
    value_dependence: str = "unchecked"
    value_widgets: dict = field(default_factory=dict)
    _text: Any = field(default=None, init=False, repr=False, compare=False)  # how this result writes terms when it prints itself

    def widget_for(self, value: Any) -> WidgetAnswer:
        """The widget for ``value`` and whether it was listed: ``WidgetAnswer(widget, listed)`` where ``listed`` is True when ``value_widgets`` has an entry
        for it, and False when ``default_widget`` is returned for it. With ``listed`` False, ``value_dependence`` says whether that is final (``"none"``) or
        provisional (anything else: ask again with ``value_node=``)."""
        if value in self.value_widgets:
            return WidgetAnswer(self.value_widgets[value], True)
        return WidgetAnswer(self.default_widget, False)

    def __repr__(self) -> str:
        """The field as it reads: ``path`` written as the shapes graph writes it, other terms with its prefixes, blank nodes numbered. A way to read it,
        not a format."""
        return _field_text(self, _Namer(self._text), "")


# The built-in widgets of SHACL 1.2 UI (Built-in Widgets: editors and viewers). The draft does not publish the
# vocabulary in machine-readable form, so the lists are kept here; a test compares them with the 26 widgets the
# shipped shapes graph documents.
_BUILTIN_EDITORS = frozenset(
    SHUI[name]
    for name in (
        "AutoCompleteEditor", "BlankNodeEditor", "BooleanEditor", "DatePickerEditor", "DateTimePickerEditor",
        "DetailsEditor", "EnumSelectEditor", "InstancesSelectEditor", "IRIEditor", "NumberFieldEditor",
        "RichTextEditor", "SubClassEditor", "TextAreaEditor", "TextAreaWithLangEditor", "TextFieldEditor",
        "TextFieldWithLangEditor",
    )
)
_BUILTIN_VIEWERS = frozenset(
    SHUI[name]
    for name in (
        "BlankNodeViewer", "DetailsViewer", "HTMLViewer", "HyperlinkViewer", "ImageViewer", "IRIViewer",
        "LabelViewer", "LangStringViewer", "LiteralViewer", "ValueTableViewer",
    )
)
_EDITOR_CLASSES = (SHUI.Editor, SHUI.SingleEditor, SHUI.MultiEditor)
_VIEWER_CLASSES = (SHUI.Viewer, SHUI.SingleViewer, SHUI.MultiViewer)


def _widget_roles(widget: Any, *graphs: Any) -> set[str]:
    """The roles ``widget`` is known to have: ``"editor"``, ``"viewer"``, both, or none (a widget nothing says
    anything about, for example a custom one). Known from the draft's built-in lists and from any ``rdf:type``
    (``shui:Editor``/``shui:SingleEditor``/``shui:MultiEditor`` or the viewer equivalents) in the given graphs."""
    roles: set[str] = set()
    if widget in _BUILTIN_EDITORS:
        roles.add("editor")
    if widget in _BUILTIN_VIEWERS:
        roles.add("viewer")
    for graph in graphs:
        if graph is None:
            continue
        types = set(graph.objects(widget, RDF.type))  # one lookup, not one per class
        if types.intersection(_EDITOR_CLASSES):
            roles.add("editor")
        if types.intersection(_VIEWER_CLASSES):
            roles.add("viewer")
    return roles


# Declarations that make a shape validate some nodes by itself. A probe copy of a shapes graph drops them: whether a
# node conforms *to* a shape (sh:node) does not depend on what the shape targets, and a targeted shape elsewhere in the
# graph is none of the probe's business (GitHub issue #130).
_TARGET_PREDICATES = (
    SH.targetNode, SH.targetClass, SH.targetSubjectsOf, SH.targetObjectsOf, SH.target, SH.targetWhere,
)
_OWL_IMPORTS = ox.NamedNode("http://www.w3.org/2002/07/owl#imports")
_OX_TERMS = (ox.NamedNode, ox.BlankNode, ox.Literal, ox.Triple)


# ---- the boundary ------------------------------------------------------------------------------------------------------


def _as_ox_graph(value: Any) -> Any:
    """``value`` as something this module reads: ``StarGraph`` / ``StarDataset`` as they are, a ``pyoxigraph.Store`` as a
    dataset, ``None`` as an empty graph. An rdflib graph is a ``TypeError``."""
    if value is None:
        return StarGraph()
    if isinstance(value, (StarGraph, StarDataset)) or getattr(value, "engine_terms", False):  # (an engine view: what ``rules_step`` returns)
        return value
    if isinstance(value, ox.Store):
        return StarDataset(store=value)
    from starlayer.graph.inputs import as_oxigraph

    return as_oxigraph(value)  # raises the TypeError that points to from_rdflib


def _iri_or_none(text: str) -> Any:
    """``text`` as an IRI, or None when it is not one (a prefixed name or a path text)."""
    try:
        return ox.NamedNode(text)
    except ValueError:
        return None


def _term_in(term: Any) -> Any:
    """A caller's node, which must be a pyoxigraph term (``None`` stays)."""
    if term is None or isinstance(term, _OX_TERMS):
        return term
    raise TypeError(f"a node must be a pyoxigraph term (NamedNode, BlankNode, Literal or Triple), not {type(term).__name__}")


class _Boundary:
    """What the public functions do with their arguments: nodes and graphs are pyoxigraph / StarLayer objects, and the answer is in pyoxigraph terms."""

    def __init__(self, shape: Any, focus_node: Any, shapes_graph: Any, scoring_graph: Any) -> None:
        self.shape = _term_in(shape)
        self.focus_node = _term_in(focus_node)
        self.shapes_graph = _as_ox_graph(shapes_graph)
        # None stays None: the catalog is composed (``_catalog``) after the caller's graph has had its imports resolved
        # a group (list or tuple) stays a tuple of graphs
        one = lambda g: self.shapes_graph if g is shapes_graph else _as_ox_graph(g)  # noqa: E731
        self.scoring_graph = None if scoring_graph is None else tuple(one(g) for g in scoring_graph) if isinstance(scoring_graph, (list, tuple)) else one(scoring_graph)

    @staticmethod
    def out(term: Any) -> Any:
        return term


_CATALOGS: dict[str, Any] = {}
_GROUPS: list = []  # (key, the graphs, their merge), the last few groups


def _registered(name: str) -> Any:
    """The registered graph ``name``, loaded once and never changed (the catalogs below are read, not written)."""
    if name not in _CATALOGS:
        from starlayer import starontology

        _CATALOGS[name] = starontology.get_ontology_graph(name)
    return _CATALOGS[name]


def _resolve_imports(b: Any, imports_loader: StarLoader | None, follow_imports: bool | None) -> tuple[Any, Any, Any]:
    """The shapes graph and the scoring graph(s) of a call with their ``owl:imports`` merged in, all read with the one ``imports_loader`` / ``follow_imports`` (the
    processor's: no loader of the graphs themselves stands in), and the ``ImportProblems`` the unresolved ones were gathered in, for the caller to raise once."""
    from starlayer.graph.imports import ImportProblems
    from starlayer.shacl.engine.imports import resolve_imports

    follow = True if follow_imports is None else follow_imports
    problems = ImportProblems()
    shapes = resolve_imports(b.shapes_graph, imports_loader, follow, collect=problems)
    if b.scoring_graph is None:
        return shapes, None, problems
    group = b.scoring_graph if isinstance(b.scoring_graph, tuple) else (b.scoring_graph,)
    extra = tuple(shapes if g is b.shapes_graph else resolve_imports(g, imports_loader, follow, collect=problems) for g in group)
    return shapes, extra, problems


def _catalog(layers: Any | None) -> Any:
    """The ONE merged scoring graph a call scores with: the only place the layers are merged (decided 2026-12-16). ``layers`` is a graph, a
    list or tuple of graphs, or ``None``. The W3C widgets and scores (``shacl_ui_widgets``) come first and are ALWAYS there, because an
    application that scores assumes they exist; the given graphs follow in the order given. ``None`` is ``[shacl_ui_baseline]``, the layer
    for any SHACL editor that only changes W3C scores. An empty graph or group adds no layer: the W3C scores still apply. Only the
    default is kept for good (two registered graphs that nothing changes). The merge of a group is kept for the last few groups, keyed by each
    graph's identity and its write count (``_version.stamp()``, which every write made through the package changes), and the key holds the graphs so
    an identity is not reused: a graph the caller changed through the package is merged again. A write made on a raw store reference is not seen
    (the rule of ``graph/execution/union.py``)."""
    if layers is None:
        if "default" not in _CATALOGS:
            _CATALOGS["default"] = _union(_registered("shacl_ui_widgets"), _registered("shacl_ui_baseline"))
        return _CATALOGS["default"]
    group = tuple(layers) if isinstance(layers, (list, tuple)) else (layers,)
    versions = [getattr(getattr(g, "_version", None), "stamp", None) for g in group]
    if not all(versions):
        return _union(_registered("shacl_ui_widgets"), *group)  # a graph with no write count is not kept
    key = tuple((id(g), stamp()) for g, stamp in zip(group, versions))
    for kept_key, kept_group, merged in _GROUPS:
        if kept_key == key:
            return merged
    merged = _union(_registered("shacl_ui_widgets"), *group)
    _GROUPS.append((key, group, merged))  # (the group is held so that its ids are not reused)
    del _GROUPS[:-8]
    return merged


def _union(*graphs: Any) -> Any:
    """A new graph with the triples and prefixes of ``graphs`` (a dataset contributes the triples of all its graphs)."""
    union = StarGraph()
    union._composed_catalog = True  # (read-only from here: ``_ranked_scores`` keeps its list on it)
    for graph in graphs:
        if isinstance(graph, StarDataset):
            union.extend({(q.subject, q.predicate, q.object) for q in graph.quads()})
        else:
            union.extend(list(graph.triples()))
        union.prefixes.update({k: v for k, v in graph.prefixes.items() if k not in union.prefixes})
    return union


def _conformance_context(base_graph: Any, shapes_graph: Any) -> Any:
    """What answers "does this node conform to this shape?" directly: the shapes graph's plan (a shape is built the first time it is asked about) over ``base_graph``."""
    from starlayer.shacl.engine.executor import Context
    from starlayer.shacl.engine.plan import Plan

    return Context(data=base_graph, plan=Plan(shapes_graph=shapes_graph))


def _conforming_nodes(nodes: Any, shape: Any, *, base_graph: Any, shapes_graph: Any, context: Any = None) -> frozenset:
    """The members of ``nodes`` (resources in ``base_graph``) that conform to ``shape`` (defined in ``shapes_graph``).

    Only ``shape`` and what it reaches are looked at: no other shape of ``shapes_graph`` is built or validated, no report
    is made, and no ``owl:imports`` are read here (the caller resolved them). Asked of the engine's own conformance check, not of ``validate()``: a
    full validation copied the shapes graph, rebuilt its plan and built a report for what is one yes/no answer.
    """
    context = context or _conformance_context(base_graph, shapes_graph)
    return frozenset(n for n in tuple(nodes) if context.conforms(shape, n))


def _node_conforms(node: Any, shape: Any, *, base_graph: Any, shapes_graph: Any) -> bool:
    """True iff ``node`` (a resource in ``base_graph``) conforms to ``shape`` (a shape already defined somewhere in
    ``shapes_graph``). The same answer :class:`_ConformanceBatch` gives for it, see :func:`_conforming_nodes`."""
    return node in _conforming_nodes((node,), shape, base_graph=base_graph, shapes_graph=shapes_graph)


class _ConformanceBatch:
    """Answers "does ``node`` conform to ``shape``?" for the nodes of one ``select_widgets`` call.

    ``select_widgets`` asks the same matcher shapes about every property shape of a node shape. One plan over the
    shapes graph (the catalog) and one conformance context over the base graph serve all the questions, so a matcher
    shape is built once and a (shape, node) answer is remembered (GitHub issue #14). The answer for a node is the same as
    :func:`_node_conforms` gives for it alone.
    """

    def __init__(self, nodes: Any, *, base_graph: Any, shapes_graph: Any) -> None:
        self._nodes = tuple(nodes)
        self._base_graph = base_graph
        self._shapes_graph = shapes_graph
        self._context = _conformance_context(base_graph, shapes_graph)
        self._conforming: dict[Any, frozenset] = {}

    def conforms(self, node: Any, shape: Any) -> bool:
        if node not in self._nodes:
            return _node_conforms(node, shape, base_graph=self._base_graph, shapes_graph=self._shapes_graph)
        if shape not in self._conforming:
            self._conforming[shape] = _conforming_nodes(
                self._nodes, shape, base_graph=self._base_graph, shapes_graph=self._shapes_graph, context=self._context
            )
        return node in self._conforming[shape]


# ---- what depends on the shapes and the scoring graph alone ---------------------------------------------------------------
#
# Choosing widgets for one node repeats, for every node of a shape, the checks that do not read the node: whether a property shape meets a score's or a
# matcher's ``shui:shapesGraphShape`` (a validation each), which widgets are candidates and in which order, which are not implemented. That part is kept
# with the shapes graph's store (``StoreVersion.widgets``, as ``rules_step`` keeps the rules' results) and read again by every call and every
# node, so a UI that asks for many nodes of a shape pays for it once. Only the conditions that read a node's data are checked for each node.

_WIDGETS_KEPT = 8  # entries kept per shapes store: one for each scoring graph (and shapes graph view) it was asked with
_FIELDS_KEPT = 512  # field answers kept in one entry, for every role and ``implemented`` set
_widgets_lock = threading.RLock()
_widgets_holders: weakref.WeakSet = weakref.WeakSet()  # the store versions that hold entries, for ``clear_widget_cache``


@dataclass(frozen=True)
class _FieldPlan:
    """The answer for one field (the property shapes of one path) that does not depend on a node: the widget with no value, the candidates
    (:class:`WidgetChoice`), and the widgets that matched and are not implemented."""

    default_widget: Any
    choice: WidgetChoice
    unimplemented: tuple[tuple[Any, tuple], ...]  # (widget, data checks) of each candidate whose widget ``implemented`` lacks
    pinned: tuple[Any, ...]  # the pin that ``implemented`` lacks


class _ShapeSide:
    """The kept part of widget selection for one shapes graph and one scoring graph (``_shape_side``). Valid while the write counts it was made at hold:
    the entry is replaced when either graph is written to through the package; the scoring graph is the catalog ``_catalog`` composed, which is never
    changed after it is made, and is held here so that its ``id`` is not reused."""

    __slots__ = ("batches", "fields", "scoring", "stamps")

    def __init__(self, stamps: Any, scoring: Any) -> None:
        self.stamps = stamps
        self.scoring = scoring
        self.batches: dict[Any, _ConformanceBatch] = {}
        self.fields: dict[Any, _FieldPlan] = {}

    def batch(self, shapes: Any, node_shape: Any) -> _ConformanceBatch:
        """The conformance answers for the property shapes of ``node_shape``: one plan over the scoring graph and each (condition shape, property shape) answer once."""
        batch = self.batches.get(node_shape)
        if batch is None:
            batch = self.batches[node_shape] = _ConformanceBatch(list(shapes.objects(node_shape, SH.property)), base_graph=shapes, shapes_graph=self.scoring)
        return batch

    def field(self, props: tuple, shapes: Any, role: str, available: frozenset | None, batch: _ConformanceBatch) -> _FieldPlan:
        key = (role, available, props)
        plan = self.fields.get(key)
        if plan is None:
            plan = _build_field_plan(props, shapes, self.scoring, role, available, batch)
            if len(self.fields) >= _FIELDS_KEPT:
                self.fields.clear()
            self.fields[key] = plan
        return plan


def _shape_side(shapes: Any, scoring: Any) -> _ShapeSide:
    """The kept :class:`_ShapeSide` of ``shapes`` and ``scoring``. The key is the shapes graph (the graph or dataset view and its name) and the identity of the scoring
    catalog; the entry lives with the shapes graph's store and is dropped when the write count of that store or of the scoring graph differs
    (a write on a raw store reference is not seen: the rule of ``graph/execution/union.py``). A graph with no store is not kept."""
    store = getattr(shapes, "store", None)
    if store is None:
        return _ShapeSide(None, scoring)
    from starlayer.graph.execution import union

    version = union.version_of(store)
    scoring_version = getattr(scoring, "_version", None)
    stamps = (version.stamp(), None if scoring_version is None else scoring_version.stamp())
    key = (getattr(shapes, "default_union", None), getattr(shapes, "identifier", None), id(scoring))
    with _widgets_lock:
        entries = version.widgets
        hit = entries.get(key) if entries is not None else None
        if hit is not None and hit.scoring is scoring and hit.stamps == stamps:
            entries.move_to_end(key)
            return hit
        side = _ShapeSide(stamps, scoring)
        if entries is None:
            version.widgets = entries = OrderedDict()
            _widgets_holders.add(version)
        entries[key] = side
        entries.move_to_end(key)
        while len(entries) > _WIDGETS_KEPT:
            entries.popitem(last=False)
    return side


def clear_widget_cache() -> None:
    """Drop everything ``_shape_side`` keeps (made again by the next call)."""
    with _widgets_lock:
        for version in list(_widgets_holders):
            version.widgets = None
        _widgets_holders.clear()


def _find_matcher(widget: Any, scoring_graph: Any) -> Any | None:
    """The ``shui:WidgetAcceptMatcher`` naming ``widget`` via its own
    ``shui:widget`` value(s), or ``None`` if ``widget`` has none - no
    cardinality assumed on either side (see module docstring)."""
    for matcher in scoring_graph.subjects(SHUI.widget, widget):
        if (matcher, RDF.type, SHUI.WidgetAcceptMatcher) in scoring_graph:
            return matcher
    return None


def _condition_shapes(scoring_graph: Any, node: Any, predicate: Any) -> list:
    """Every value of ``shui:shapesGraphShape`` / ``shui:dataGraphShape`` on ``node`` (a score or a matcher), in a fixed order: a node that names
    several shapes has all of them to satisfy (the Working Group's iriEditorScore20 names two)."""
    return sorted(scoring_graph.objects(node, predicate), key=str)


def _shape_condition_holds(
    node: Any, *, property_shape: Any, shapes_graph: Any, scoring_graph: Any, batch: _ConformanceBatch | None = None
) -> bool:
    """The ``shui:shapesGraphShape`` of ``node`` (a score or a matcher): the shape node is validated in the *shapes
    graph* against it, its definition read from the *scoring graph*. True if ``node`` has none. Independent of the
    focus node, so the answer is the same for every node of the same shape."""
    for shapes_graph_shape in _condition_shapes(scoring_graph, node, SHUI.shapesGraphShape):
        if batch is not None:
            holds = batch.conforms(property_shape, shapes_graph_shape)
        else:
            holds = _node_conforms(property_shape, shapes_graph_shape, base_graph=shapes_graph, shapes_graph=scoring_graph)
        if not holds:
            return False
    return True


def _data_condition_holds(node: Any, *, value_node: Any, data_graph: Any, scoring_graph: Any) -> bool:
    """The ``shui:dataGraphShape`` of ``node``: the focus node is validated in the *data graph* against it, its definition read from
    the *scoring graph* only (Matcher Function, step 5: the scoring graph is the shapes graph of that validation). True if ``node``
    has none."""
    return all(
        _node_conforms(value_node, data_graph_shape, base_graph=data_graph, shapes_graph=scoring_graph)
        for data_graph_shape in _condition_shapes(scoring_graph, node, SHUI.dataGraphShape)
    )


def _matcher_accepts(
    matcher: Any,
    *,
    property_shape: Any,
    value_node: Any | None,
    data_graph: Any | None,
    shapes_graph: Any,
    scoring_graph: Any,
    batch: _ConformanceBatch | None = None,
) -> bool:
    """Section 4.4 Matcher Function, step for step:

    1. No focus node, a ``shui:dataGraphShape`` present and no
       ``shui:shapesGraphShape``: reject - the only condition cannot be checked.
    2. The shape node is validated in the *shapes graph* against the
       matcher's ``shui:shapesGraphShape``. Reject on failure.
    3. No focus node: accept.
    4. The focus node is validated in the *data graph* against the
       matcher's ``shui:dataGraphShape``.
    """
    has_shape_condition = next(scoring_graph.objects(matcher, SHUI.shapesGraphShape), None) is not None
    has_data_condition = next(scoring_graph.objects(matcher, SHUI.dataGraphShape), None) is not None

    if value_node is None and has_data_condition and not has_shape_condition:
        return False
    if not _shape_condition_holds(
        matcher, property_shape=property_shape, shapes_graph=shapes_graph, scoring_graph=scoring_graph, batch=batch
    ):
        return False
    if value_node is None:
        return True
    return _data_condition_holds(matcher, value_node=value_node, data_graph=data_graph, scoring_graph=scoring_graph)


def _ranked_scores(shapes_graph: Any, scoring_graph: Any, role: str) -> list[tuple[float, Any, Any]]:
    """Every ``shui:WidgetScore`` with a widget and a score whose widget can have this role, as ``(score, widget,
    score node)``, highest score first and then by widget IRI codepoints (Score Function). The scores of a catalog this module composed
    (``_catalog``: never changed after it is made) are read once and kept on it; the role filter is applied each time, because the shapes graph can type a widget."""
    base = getattr(scoring_graph, "_scores_by_rank", None)
    if base is None:
        base = []
        for score_node in scoring_graph.subjects(RDF.type, SHUI.WidgetScore):
            widget = next(scoring_graph.objects(score_node, SHUI.widget), None)
            score_value = next(scoring_graph.objects(score_node, SHUI.score), None)
            if widget is None or score_value is None:
                continue
            try:
                score = _as_float(score_value)
            except (TypeError, ValueError):
                continue  # a score that is not a number is skipped, like a score node with no widget or no value
            base.append((score, widget, score_node))
        base.sort(key=lambda entry: (-entry[0], entry[1].value))
        if getattr(scoring_graph, "_composed_catalog", False):
            scoring_graph._scores_by_rank = base
    roles_of: dict = {}
    ranked = []
    for entry in base:
        widget = entry[1]
        if widget not in roles_of:
            roles_of[widget] = _widget_roles(widget, scoring_graph, shapes_graph)
        roles = roles_of[widget]
        if roles and role not in roles:
            continue  # a widget known only as the other role is not a candidate (draft, Scoring System and Widget Selection)
        ranked.append(entry)
    return ranked


def _as_float(term: Any) -> float:
    """``float`` of a literal by its lexical form (``ValueError`` for text that is not a number, an IRI included)."""
    return float(term.value)


def _pinned(property_shape: Any, shapes_graph: Any, role: str) -> list[Any]:
    """The widgets ``property_shape`` pins with ``shui:editor`` / ``shui:viewer`` (SHACL UI, Widget Selection). The draft allows one value; a shapes
    graph with more is read leniently, in IRI order, and the first that stands is used."""
    predicate = SHUI.editor if role == "editor" else SHUI.viewer
    return sorted((w for w in shapes_graph.objects(property_shape, predicate) if isinstance(w, ox.NamedNode)), key=lambda w: w.value)


def _accepts(
    widget: Any,
    *,
    property_shape: Any,
    value_node: Any | None,
    data_graph: Any | None,
    shapes_graph: Any,
    scoring_graph: Any,
    batch: _ConformanceBatch | None = None,
) -> bool:
    """The draft's Accept Function (4.6): a widget with no ``shui:WidgetAcceptMatcher`` is accepted; without a focus node a matcher that has no
    ``shui:shapesGraphShape`` accepts (only its shape condition can be checked then, so a data condition alone does not reject); otherwise the
    matcher function decides."""
    matcher = _find_matcher(widget, scoring_graph)
    if matcher is None:
        return True
    if value_node is None and next(scoring_graph.objects(matcher, SHUI.shapesGraphShape), None) is None:
        return True
    return _matcher_accepts(
        matcher, property_shape=property_shape, value_node=value_node, data_graph=data_graph,
        shapes_graph=shapes_graph, scoring_graph=scoring_graph, batch=batch,
    )


def _implemented_in(implemented: Any) -> frozenset | None:
    """``None`` (``implemented`` was not given: every widget is implemented) or the set of widget IRIs as pyoxigraph terms (``None`` or an
    empty collection give the empty set: none is implemented); a ``str`` is an IRI."""
    if implemented is EVERY_WIDGET:
        return None
    if implemented is None:
        return frozenset()
    return frozenset(ox.NamedNode(w) if isinstance(w, str) else _term_in(w) for w in implemented)


def _shape_order(shapes_graph: Any, prop: Any) -> tuple:
    """The order of the property shapes of one path: ``sh:order`` (none last), then IRI text, as ``build_form`` orders them."""
    number = first_number(shapes_graph, prop, SH.order)
    return (number is None, number or 0.0, term_key(prop))


def _by_path(shapes_graph: Any, properties: Any) -> list[tuple[str | Any, tuple]]:
    """``[(key, (property shape, ...))]``: the property shapes grouped by the canonical text of their ``sh:path`` (so two shapes whose paths are
    equal share a key even when their blank nodes differ), the shapes of a path in :func:`_shape_order`. A property shape with no ``sh:path`` is a group of
    its own, keyed by the shape."""
    groups: dict[Any, list] = {}
    for prop in properties:
        groups.setdefault(path_key(shapes_graph, prop) or prop, []).append(prop)
    return [(key, tuple(sorted(props, key=lambda p: _shape_order(shapes_graph, p)))) for key, props in groups.items()]


def _field_details(shapes_graph: Any, props: tuple, default: float | None) -> tuple[Any, tuple, float | None]:
    """``(path, names, order)`` of a field: the path, then the ``sh:name`` literals and the ``sh:order`` of the first property shape that has them."""
    names = next((found for found in (names_of(shapes_graph, p) for p in props) if found), ())
    order = next((n for n in (first_number(shapes_graph, p, SH.order) for p in props) if n is not None), default)
    return path_of(shapes_graph, props[0]), names, order


def _select(property_shapes: tuple, value_node: Any, data_graph: Any, shapes_graph: Any, scoring_graph: Any, role: str,
            batch: _ConformanceBatch | None, implemented: frozenset | None = None) -> Any | None:
    """The widget for one value of the field the ``property_shapes`` (one path) make up. The first widget a shape pins is the pin; the others are
    dropped. Without a usable pin every shape's scores are pooled and the highest that its accept matcher accepts and the application implements wins."""

    def common(shape: Any) -> dict:
        return {
            "property_shape": shape, "value_node": value_node, "data_graph": data_graph, "shapes_graph": shapes_graph,
            "scoring_graph": scoring_graph, "batch": batch,
        }

    pins = [(shape, widget) for shape in property_shapes for widget in _pinned(shape, shapes_graph, role)]
    if pins:
        shape, widget = pins[0]
        if _accepts(widget, **common(shape)) and (implemented is None or widget in implemented):
            return widget

    ranked = _ranked_scores(shapes_graph, scoring_graph, role)
    if len(property_shapes) == 1:
        c = common(property_shapes[0])
        for _score, widget, score_node in ranked:
            # A condition written on the score itself (shui:shapesGraphShape / shui:dataGraphShape) applies to that score only.
            if not _matcher_accepts(score_node, **c) or not _accepts(widget, **c):
                continue
            if implemented is not None and widget not in implemented:
                continue  # never select a widget the application does not implement; the next-ranked one may do
            return widget
        return None
    entries = []
    for index, shape in enumerate(property_shapes):
        c = common(shape)
        entries += [(score, widget, index) for score, widget, score_node in ranked if _matcher_accepts(score_node, **c)]
    entries.sort(key=lambda e: (-e[0], e[1].value, e[2]))
    for _score, widget, index in entries:
        if not _accepts(widget, **common(property_shapes[index])):
            continue
        if implemented is not None and widget not in implemented:
            continue
        return widget
    return None


@dataclass(frozen=True)
class WidgetCandidate:
    """A widget that could be chosen for a property shape, found without looking at any node's data.

    ``score`` is the score the widget ranks with, ``None`` for a widget the shape pins (no score ranks above it). ``data_checks`` lists the conditions
    that still need a focus node: ``(node, decidable_without_focus)`` for each score or matcher that carries a
    ``shui:dataGraphShape``; without a focus node a ``shui:WidgetAcceptMatcher`` accepts, and a score accepts only when it also has a
    ``shui:shapesGraphShape``. A candidate with none applies to every node."""

    widget: ox.NamedNode
    score: float | None
    data_checks: tuple[tuple[Any, bool], ...] = ()
    implemented: bool = True  # False: the application does not implement the widget, so it is never chosen

    @property
    def needs_data(self) -> bool:
        """Whether choosing this widget for a node depends on that node's data."""
        return bool(self.data_checks)


@dataclass(frozen=True)
class WidgetChoice:
    """The answer for one field (one ``sh:path``, the ``property_shapes`` that share it), computed once (``_FieldPlan``) and good for every node and value of that field.

    ``candidates`` are in rank order and end at the first one that needs no data (nothing below it can win), so the
    list is short. The shape conditions (``shui:shapesGraphShape``) are already settled, which is the expensive part;
    finishing the choice for one value node (:func:`check_data_matchers`) validates only the conditions that read data.

    ``needs_data`` False means the answer is the same for every value: keep ``widget_without_data`` and never look at
    a value again. ``widget_without_data`` is also the widget for a value that is not there yet."""

    property_shapes: tuple
    candidates: tuple[WidgetCandidate, ...]
    _scoring_graph: Any = field(default=None, repr=False, compare=False)

    @property
    def needs_data(self) -> bool:
        """Whether the widget can differ between nodes of this shape, so each node must be checked."""
        return any(candidate.needs_data for candidate in self.candidates)

    @property
    def widget_without_data(self) -> ox.NamedNode | None:
        """What :func:`select_widgets` gives as ``default_widget`` (Matcher Function, Accept Function): a data condition on a
        ``shui:WidgetAcceptMatcher`` is not checked, one on a score is rejected unless the score also has a shape condition."""
        for candidate in self.candidates:
            if candidate.implemented and all(decidable for _node, decidable in candidate.data_checks):
                return candidate.widget
        return None

    def resolve(self, value_node: Any, data_graph: Any) -> ox.NamedNode | None:
        """The widget for one value node: see :func:`check_data_matchers`."""
        return check_data_matchers(self, value_node=value_node, data_graph=data_graph)


def _set_value_widgets(field: WidgetField, found: dict) -> None:
    """Record the widgets of the checked values of ``field``: ``"differs"`` with all of them when one is not ``field.default_widget``, else ``"same"``."""
    differs = any(widget != field.default_widget for widget in found.values())
    field.value_dependence = "differs" if differs else "same"
    if differs:
        field.value_widgets = found


def check_data_matchers(choice: WidgetChoice, *, value_node: Any, data_graph: Any) -> ox.NamedNode | None:
    """Finish a choice for one value node: the first candidate whose data conditions hold for ``value_node`` in
    ``data_graph``. Only the conditions that read data are validated (GitHub issue #14)."""
    value_node = _term_in(value_node)
    for candidate in choice.candidates:
        if all(
            _data_condition_holds(
                _term_in(node),
                value_node=value_node,
                data_graph=data_graph,
                scoring_graph=choice._scoring_graph,
            )
            for node, _has_shape_condition in candidate.data_checks
        ):
            if not candidate.implemented:
                continue
            return candidate.widget
    return None


def _candidate(widget: Any, score: float | None, score_node: Any, matcher: Any, *, property_shape: Any, shapes_graph: Any,
               scoring_graph: Any, batch: _ConformanceBatch | None) -> WidgetCandidate | None:
    """``None`` if a shape condition of the score or the matcher fails; otherwise the candidate with its data conditions left."""
    checks = []
    for node in (score_node, matcher):
        if node is None:
            continue
        if not _shape_condition_holds(
            node, property_shape=property_shape, shapes_graph=shapes_graph, scoring_graph=scoring_graph, batch=batch
        ):
            return None
        if next(scoring_graph.objects(node, SHUI.dataGraphShape), None) is not None:
            has_shape_condition = next(scoring_graph.objects(node, SHUI.shapesGraphShape), None) is not None
            checks.append((node, node is matcher or has_shape_condition))
    return WidgetCandidate(widget=widget, score=score, data_checks=tuple(checks))


def _choice_for_path(
    property_shapes: tuple, *, shapes_graph: Any, scoring_graph: Any, role: str, batch: _ConformanceBatch | None,
    implemented: frozenset | None = None,
) -> WidgetChoice:
    """The :class:`WidgetChoice` of the field the ``property_shapes`` (one path) make up: the first pin, then the scores of every shape pooled."""

    def candidate_for(widget: Any, score: float | None, score_node: Any, shape: Any) -> WidgetCandidate | None:
        return _candidate(
            widget, score, score_node, _find_matcher(widget, scoring_graph),
            property_shape=shape, shapes_graph=shapes_graph, scoring_graph=scoring_graph, batch=batch,
        )

    def entries() -> Any:
        pins = [(shape, widget) for shape in property_shapes for widget in _pinned(shape, shapes_graph, role)]
        if pins:  # the first pin is the pin; a pinned widget ranks above every score
            yield candidate_for(pins[0][1], None, None, pins[0][0])
        ranked = _ranked_scores(shapes_graph, scoring_graph, role)
        if len(property_shapes) == 1:
            for score, widget, score_node in ranked:
                yield candidate_for(widget, score, score_node, property_shapes[0])
            return
        found = []
        for index, shape in enumerate(property_shapes):
            for score, widget, score_node in ranked:
                candidate = candidate_for(widget, score, score_node, shape)
                if candidate is not None:
                    found.append((score, widget.value, index, candidate))
        found.sort(key=lambda e: (-e[0], e[1], e[2]))
        for _score, _widget, _index, candidate in found:
            yield candidate

    candidates: list[WidgetCandidate] = []
    for candidate in entries():
        if candidate is None:
            continue
        if implemented is not None and candidate.widget not in implemented:
            if not candidate.needs_data:  # it matches every node and is never chosen
                continue
            candidate = replace(candidate, implemented=False)  # whether it matches depends on the node: decided in resolve()
        candidates.append(candidate)
        if not candidate.needs_data:
            break
    return WidgetChoice(
        property_shapes=property_shapes,
        candidates=tuple(candidates),
        _scoring_graph=scoring_graph,
    )


def _values_of(property_shapes: tuple, focus_node: Any, data_graph: Any, shapes_graph: Any) -> list[Any]:
    """The value nodes of a field: those of each of its property shapes, each once, in the order found."""
    values: list[Any] = []
    for shape in property_shapes:
        values += [v for v in _value_nodes(shape, focus_node, data_graph, shapes_graph) if v not in values]
    return values


def _prefixed(shapes_graph: Any, prop: Any, data: Any | None = None) -> str:
    """``prop``'s path as the shapes graph writes it, with the data graph's prefixes for a namespace it has none for (``""`` for a shape with no ``sh:path``)."""
    node = path_of(shapes_graph, prop)
    return "" if node is None else prefixed_path(shapes_graph, node, data)


def _value_nodes(property_shape: Any, focus_node: Any, data_graph: Any, shapes_graph: Any) -> list[Any]:
    """The nodes at the end of ``property_shape``'s path from ``focus_node`` in ``data_graph``, as validation sees them (a path value, or a
    ``sh:values`` / ``sh:defaultValue`` output), in a stable order and each once."""
    context = _conformance_context(_as_ox_graph(data_graph), shapes_graph)
    shape = context.plan.shape(property_shape)
    return list(context.value_nodes(shape, focus_node))


@has_help
@showable
class WidgetSelection(dict):
    """What :func:`select_widgets` returns: ``{path text: WidgetField}`` in form order (``sh:order``,
    none last, then the first ``sh:name``, then the path), one entry for each ``sh:path`` of the node shape, and what the application is told.
    The key is the canonical text of the path, the Turtle of the shapes graph with full IRIs: ``<http://example.org/name>``,
    ``( <http://example.org/address> <http://example.org/city> )`` or ``[ sh:inversePath <http://example.org/knows> ]``, so paths that are equal give one key, however their blank nodes
    are labelled. ``result[x]`` also finds the entry for a property shape of it, whichever you hold.

    ``unimplemented`` is a tuple of widgets, in IRI order: the widgets whose score conditions match some property shape of the result and that are not
    in ``implemented``. A widget counts when its score's ``shui:shapesGraphShape`` holds and, if the call knows the value nodes (a ``focus_node`` or a
    ``value_node``), its ``shui:dataGraphShape`` holds for at least one of them; without value nodes a data condition is not checked, so the widget may
    match some value. The Accept Function is not run, so a widget its ``shui:WidgetAcceptMatcher`` would have refused can be listed, and so can one ranked
    below the winner. ``unimplemented_pinned`` is the widgets a shape pins with ``shui:editor`` / ``shui:viewer`` that are not implemented. Both are empty
    when every widget is implemented.

    When the property shapes of one path pin more than one widget, the first (in the order of ``property_shapes``) is the pin and the others are dropped;
    which pins were dropped, which property shape a widget matched for, and where in the decision it was passed over, is :func:`explain_widgets`.

    This is the draft's "the implementation MUST report this to the application" for a widget that matches and is not implemented. A property for
    which no implemented widget matches has ``None`` as its ``default_widget``; with ``unimplemented`` empty too, no widget matched it at all."""

    unimplemented: tuple[Any, ...]
    unimplemented_pinned: tuple[Any, ...]

    def __init__(self, items: Any = (), *, unimplemented: Any = (), unimplemented_pinned: Any = ()) -> None:
        super().__init__(items)
        self.unimplemented = tuple(unimplemented)
        self.unimplemented_pinned = tuple(unimplemented_pinned)
        self._by_shape: dict[Any, Any] = {}
        self._text: Any = None  # how the result writes terms when it prints itself (the shapes graph's prefixes)

    def to_csv(self, iris: str = "short") -> str:
        """The cells of ``to_table()`` as CSV text (``(any value)`` is the marker for the widget that does not depend on a value, not a value; ``to_json()`` keeps
        ``default_widget`` and ``value_widgets`` apart)."""
        from starlayer.graph.show import csv_text

        return csv_text(*self._table_rows(iris, "a CSV"))

    def to_table(self, iris: str = "short") -> str:
        """The widgets as aligned text for reading: one line for each field and value, ``(any value)`` for the widget that does not depend on a value
        and a line for each value that has a widget of its own. IRIs are written with the prefixes of the shapes graph; ``iris="full"`` writes them whole."""
        from starlayer.graph.show import table_text

        return table_text(*self._table_rows(iris, "a table"))

    def _table_rows(self, iris: str, what: str) -> tuple[list[str], list[list[str]]]:
        from starlayer.graph.show import tabular_full
        from starlayer.shacl.shown import whole

        full = tabular_full(iris, what)
        name = (lambda term: "None" if term is None else whole(term)) if full else _Namer(self._text)

        def shown(term: Any) -> str:
            return term.value if isinstance(term, ox.Literal) else name(term)

        rows: list[list[str]] = []
        for entry in self.values():
            if entry.value_dependence != "differs":
                rows.append([entry.path, "(any value)", name(entry.default_widget)])
            rows += [[entry.path, shown(value), name(widget)] for value, widget in entry.value_widgets.items()]
        return ["path", "value", "widget"], rows

    def _index(self) -> dict[Any, Any]:
        """``{property shape or path term: key}`` for every field, to find a field by a shape or a path term as well as by its key."""
        if not self._by_shape:
            for key, row in self.items():
                path = getattr(row, "path", None)
                if path is not None:
                    self._by_shape.setdefault(path, key)
                for shape in getattr(row, "property_shapes", ()):
                    self._by_shape.setdefault(shape, key)
        return self._by_shape

    def __missing__(self, key: Any) -> Any:
        found = self._index().get(key)
        if found is None:
            raise KeyError(key)
        return dict.__getitem__(self, found)

    def get(self, key: Any, default: Any = None) -> Any:
        """The value for ``key``, or ``default`` when there is none."""
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key: Any) -> bool:
        return dict.__contains__(self, key) or key in self._index()

    def __repr__(self) -> str:
        """The result as it reads: each key is the canonical path text (full IRIs) and each field's ``path`` is written as the shapes graph writes it,
        with that graph's prefixes; other terms use the same prefixes, blank nodes are numbered ``_:b1``, ``_:b2``, and a field lists every attribute
        it holds. A way to read a result, not a format."""
        name = _Namer(self._text)
        entries = []
        for key, row in self.items():
            body = _field_text(row, name, "        ")
            entries.append(f"        {key}: {body}")

        def many(widgets: tuple) -> str:
            return "(" + ", ".join(name(w) for w in widgets) + ("," if len(widgets) == 1 else "") + ")"

        return (
            "WidgetSelection(\n    {\n" + ",\n".join(entries) + "\n    },\n"
            f"    unimplemented={many(self.unimplemented)},\n    unimplemented_pinned={many(self.unimplemented_pinned)})"
        )


def _unimplemented_candidates(
    property_shapes: tuple, *, shapes_graph: Any, scoring_graph: Any, role: str, batch: _ConformanceBatch | None, implemented: frozenset | None,
) -> tuple[tuple[tuple[Any, tuple], ...], tuple[Any, ...]]:
    """``(scored, pinned)``: ``(widget, data checks)`` of each candidate of one of the ``property_shapes`` whose widget ``implemented`` lacks, and the pin of the
    path when it lacks that too. Nothing here reads a node; ``_unimplemented_widgets`` applies the data checks."""
    if implemented is None:
        return (), ()
    pins = [widget for shape in property_shapes for widget in _pinned(shape, shapes_graph, role)]
    pinned = tuple(widget for widget in pins[:1] if widget not in implemented)
    found: dict[tuple, None] = {}
    ranked = _ranked_scores(shapes_graph, scoring_graph, role)
    for shape in property_shapes:
        for score, widget, score_node in ranked:
            if widget in implemented:
                continue
            candidate = _candidate(
                widget, score, score_node, None, property_shape=shape, shapes_graph=shapes_graph, scoring_graph=scoring_graph, batch=batch
            )
            if candidate is not None:
                found[(widget, candidate.data_checks)] = None
    return tuple(found), pinned


def _unimplemented_widgets(plan: _FieldPlan, *, scoring_graph: Any, value_nodes: Any = (), data_graph: Any = None) -> tuple[Any, ...]:
    """The widgets that match a score of one of the field's property shapes and that ``implemented`` lacks, in IRI order. ``value_nodes`` (when there are any) decide a score's
    data condition: it holds for some value."""
    scored: set[Any] = set()
    for widget, checks in plan.unimplemented:
        if widget in scored:
            continue
        if checks and value_nodes and not any(
            all(
                _data_condition_holds(_term_in(node), value_node=value, data_graph=data_graph, scoring_graph=scoring_graph)
                for node, _decidable in checks
            )
            for value in value_nodes
        ):
            continue
        scored.add(widget)
    return tuple(sorted(scored, key=lambda w: w.value))


def _build_field_plan(
    props: tuple, shapes: Any, scoring: Any, role: str, available: frozenset | None, batch: _ConformanceBatch
) -> _FieldPlan:
    """The part of the answer for the field ``props`` that no node changes (the expensive part, kept by :class:`_ShapeSide`)."""
    scored, pinned = _unimplemented_candidates(props, shapes_graph=shapes, scoring_graph=scoring, role=role, batch=batch, implemented=available)
    return _FieldPlan(
        default_widget=_select(props, None, None, shapes, scoring, role, batch, available),
        choice=_choice_for_path(props, shapes_graph=shapes, scoring_graph=scoring, role=role, batch=batch, implemented=available),
        unimplemented=scored,
        pinned=pinned,
    )


def _has_path(shapes: Any, shape: Any, path: Any, data: Any | None = None) -> bool:
    """Whether ``shape``'s ``sh:path`` is ``path``: a result key (canonical text), a field's ``path`` text, a ``sh:path`` term, or a predicate IRI."""
    if isinstance(path, str):
        node = path_of(shapes, shape)
        if node is None:
            return False
        return path in path_forms(shapes, node, data) or node == _iri_or_none(path) or path_key(shapes, shape) == path_from_text(shapes, path)
    return path_of(shapes, shape) == _term_in(path)


def _fields_scope(shapes: Any, node_shape: Any, property_shape: Any | None, path: Any | None, data: Any | None = None) -> list[Any]:
    """The property shapes of ``node_shape`` a call is about: all of them, or the ones of one path named by ``path`` and/or ``property_shape``. A
    ``property_shape`` that is not a ``sh:property`` of the node shape, a ``path`` that is not its path, and a ``path`` no shape has are ``ValueError``."""
    properties = list(shapes.objects(node_shape, SH.property))
    if property_shape is not None:
        shape = _term_in(property_shape)
        if shape not in properties:
            raise ValueError(f"property_shape {shape!r} is not a sh:property of node_shape {node_shape!r}")
        if path is not None and not _has_path(shapes, shape, path, data):
            raise ValueError(f"path {path!r} is not the sh:path of property_shape {shape!r}")
        key = path_key(shapes, shape)
        return [p for p in properties if path_key(shapes, p) == key]
    if path is not None:
        found = [p for p in properties if _has_path(shapes, p, path, data)]
        if not found:
            raise ValueError(f"node_shape {node_shape!r} has no property shape with the path {path!r}")
        return found
    return properties


@documented(see="05.09")
def select_widgets(
    *,
    node_shape: Any | None = None,
    property_shape: Any | None = None,
    path: Any | None = None,
    focus_node: Any | None = None,
    value_node: Any | None = None,
    data_graph: Any | None = None,
    shapes_graph: Any,
    scoring_graph: Any | None = None,
    role: Role,
    implemented: Any = EVERY_WIDGET,
    entailment: Any = None,
    rules: bool | None = None,
    imports_loader: StarLoader | None = None,
    follow_imports: bool = True,
) -> WidgetSelection:
    """Select the ``shui:editor`` / ``shui:viewer`` widget for each field of ``node_shape`` (its own ``sh:property`` list), or for one field of it, for
    the given ``role`` (``"editor"`` or ``"viewer"``). ``node_shape`` is required. One field is named by ``path=`` (a result key, a field's ``path``
    text, the same path in SPARQL, a ``sh:path`` term or a predicate IRI) or by ``property_shape=`` (one of the node shape's own ``sh:property`` values, which stands for its
    path), or both when they agree; a ``property_shape`` that is not on the node shape, or a ``path`` that is not its path, is a ``ValueError``. The
    result has the same form either way, with one key for one field.

    **A field is a path.** The draft's property UI component is "a combination of constraints across multiple property shapes that share the same focus
    node and property path", so the property shapes of ``node_shape`` that have the same ``sh:path`` are one field, whichever of them names it. A
    property shape has no widget of its own without a node shape, so there is no call for one shape alone.

    **The result** is a :class:`WidgetSelection`, ``{path text: WidgetField}`` in form order, each :class:`WidgetField` with the
    field's ``property_shapes``, ``path`` and ``multi``, the ``default_widget`` (the one that does not depend on a value: the widget for entering a new
    value and, when the values do not change the answer, the widget of every value), ``value_widgets`` and ``value_dependence``. A property for which no widget
    matches has ``None`` as its ``default_widget``, so the dict always lists every path. ``result.unimplemented`` and ``result.unimplemented_pinned`` list the widgets that matched or were pinned
    and are not in ``implemented``. Pins that lost to another pin of the same path are in :func:`explain_widgets` (see :class:`WidgetSelection`).

    **Values.** ``focus_node`` is the node whose properties are shown (``ex:alice``) and ``data_graph`` the graph that holds it. With both, each
    value node of the focus node at the end of a property's path is checked when its widget can depend on the value (a ``shui:dataGraphShape`` is
    consulted); ``value_widgets`` is, when some value gets a widget other than ``default_widget``, ``{Literal("Alice"): w1, ...}`` for
    every value, and otherwise it is empty and ``default_widget`` serves every value. The value node is the draft's
    "focus node" for a data condition: for ``ex:alice ex:name "Alice"`` the literal ``"Alice"``, not ``ex:alice``. ``result[path].multi``
    is True when the focus node has more than one value for the property, False for one or none, and None without a ``focus_node``.
    A field's values are found as validation sees them (the path values, plus ``sh:values`` outputs, plus ``sh:defaultValue`` outputs when there are none). The
    data graph is entailed first when a ``focus_node`` or ``value_node`` is given and ``entailment`` names a regime (the shapes graph's own ``sh:entailment`` applies too, and ``rules`` is the setting of ``validate()``), so inferred values are values; otherwise it is read as given.
    ``value_node`` (with a ``path`` or ``property_shape`` and a ``data_graph``, and no ``focus_node``) asks about one value that need not be in the
    data, for example one being typed; the answer is definite for that value: ``value_dependence`` is ``"differs"`` and ``value_widgets`` has it when its
    widget is not ``default_widget``, ``"same"`` when it is, ``"none"`` when no data condition applies. ``focus_node`` or ``value_node`` without a ``data_graph`` raises
    ``ValueError``; ``data_graph`` alone is not used.

    **How a widget is chosen** (SHACL UI draft, Widget Selection and Scoring System):

    1. The first widget a property shape of the field pins with ``shui:editor`` / ``shui:viewer`` (in the order of ``property_shapes``) is the pin; the
       draft does not say what to do when shapes of one path pin different widgets, so StarLayer takes the first and drops the others (they show
       in :func:`explain_widgets` as ``"dropped"``). The pin is selected when the application implements it and the Accept Function accepts it (no ``shui:WidgetAcceptMatcher``
       for it, or one that holds), and no score ranks above it. A pin that is not implemented, or not accepted, is not used and selection goes on as
       if the shape pinned nothing.
    2. Otherwise the scoring system: every ``shui:WidgetScore`` in ``scoring_graph`` with both a ``shui:widget`` and a ``shui:score``, ranked
       highest-score-first and then by widget IRI. Each property shape of the field is scored on its own and the candidates of all of them are
       pooled, so a widget a score makes a candidate for any of the shapes competes with its score.
    3. The first entry whose conditions hold is chosen (for the shape it is a candidate for): the ``shui:shapesGraphShape`` / ``shui:dataGraphShape`` written on the score itself
       (none means it applies to everything), and then the Accept Function for its widget. Conditions on a score are local to it, so a catalog
       layered on top can add a score for a widget another layer conditioned without having to remove anything; a per-widget matcher is shared by
       every layer.

    With no value a ``shui:WidgetAcceptMatcher`` is decided by its ``shui:shapesGraphShape`` alone, and accepts when it has none (Accept Function);
    a ``shui:WidgetScore`` with only a data condition still rejects its widget (Matcher Function). ``data_graph``, ``shapes_graph`` and
    ``scoring_graph`` may be the same object: the draft asks for separate *roles*, not separate graphs. ``scoring_graph`` is optional: a graph or a list / tuple of graphs, merged in that order
    as layers on top of the W3C scores: the W3C widgets and scores (``shacl_ui_widgets``) are always in the catalog, with no ``scoring_graph`` the layer is
    ``shacl_ui_baseline``, and an empty graph adds nothing (it does not turn scoring off; a ``shui:editor`` / ``shui:viewer`` a shape pins still wins).

    **``role`` limits the candidates in the scoring catalog to that role.** The draft's Score Function lists every ``shui:WidgetScore`` without a
    type, but an editor is chosen for ``shui:editor`` and a viewer for ``shui:viewer``. A widget counts as an editor if it is one of the draft's
    built-in editors or the catalog or shapes graph types it ``shui:Editor`` (or ``shui:SingleEditor`` / ``shui:MultiEditor``), and as a viewer
    likewise. A widget with no known role, such as a custom one, is a candidate for both. A widget the shape names itself is not checked. So a
    property with only viewers in the catalog gets ``None`` for ``role="editor"`` (GitHub issue #9).

    **``implemented``** is the widgets the application can render (an iterable of widget IRIs). "An implementation MUST NOT select or offer a
    widget that it does not implement": a widget outside it is never chosen, and the walk goes on to the next-ranked one. Not giving it means
    every widget is implemented; ``None`` or an empty collection means none is.

    **Speed.** What does not depend on the node (the ``shui:shapesGraphShape`` conditions, the order of the candidates, the widgets that are not implemented) is kept with
    the shapes graph's store for the scoring graph, the role and ``implemented`` it was made for, and used again by the next call, so a UI that asks for
    many nodes of one shape pays for it once; a write to the shapes graph or the scoring graph made through the package drops it (``StarShacl.clear_cache()`` does too).
    Only the conditions that read the node's data are checked for each node.

    **Imports.** The ``owl:imports`` of the shapes graph and of the scoring graph are followed when ``follow_imports`` is true (the default), with
    the one ``imports_loader`` for both (a processor's, so its whole configuration is read with one loader; the graphs' own loaders are not read; the imported triples count as part of each graph), and not read,
    with nothing raised, when it is false. Those of ``data_graph`` are its own (checked when its own ``follow_imports`` is true, with its own
    loader), and those of the ``entailment`` object's ontology graph its own (``StarEntailment.follow_imports`` / ``imports_loader``); an import
    that is not resolved raises ``ExecutionError`` kind ``"import"``.
    """
    if role not in ("editor", "viewer"):
        raise ValueError(f"role must be 'editor' or 'viewer', got {role!r}")
    if node_shape is None:
        raise ValueError("give a node_shape: a property shape or path names a field of a node shape, not a field by itself")
    if value_node is not None and property_shape is None and path is None:
        raise ValueError("value_node needs a path or property_shape: the value belongs to one property")
    if value_node is not None and focus_node is not None:
        raise ValueError("give a focus_node (the values are found in the data) or a value_node (one value), not both")
    if (focus_node is not None or value_node is not None) and data_graph is None:
        raise ValueError("focus_node and value_node need a data_graph to find or check values against their shui:dataGraphShape")
    b = _Boundary(node_shape, focus_node, shapes_graph, scoring_graph)
    from starlayer.graph.entailment import star_entailment
    from starlayer.graph.followed import followed

    settings = star_entailment.resolve(entailment)
    shapes, extra, problems = _resolve_imports(b, imports_loader, follow_imports)  # the shapes graph's, the scoring graph's and the data graph's imports: one error for all
    if data_graph is not None:
        followed(_as_ox_graph(data_graph), collect=problems)  # the graph's own imports, when it follows them: checked here, read by the data view below
    problems.raise_if_any()
    scoring = _catalog(extra)
    if (b.shape, None, None) not in shapes:
        raise ValueError(f"node_shape {b.shape!r} is not a subject in the shapes graph")
    if data_graph is not None and (focus_node is not None or value_node is not None):
        from starlayer.shacl.engine.entailment import resolve_data_view, rules_step

        data_graph = resolve_data_view(_as_ox_graph(data_graph), shapes, entailment=settings)
        ruled = rules_step(data_graph, shapes, rules)
        data_graph = data_graph if ruled is None else ruled.view
    data_view = _as_ox_graph(data_graph) if data_graph is not None else None  # (its prefixes name the paths the shapes graph has none for)
    properties = _fields_scope(shapes, b.shape, property_shape, path, data_view)
    side = _shape_side(shapes, scoring)
    batch = side.batch(shapes, b.shape)
    available = _implemented_in(implemented)
    value = _term_in(value_node)
    default = default_order(shapes)
    fields = []
    for key, props in _by_path(shapes, properties):
        path, names, order = _field_details(shapes, props, default)
        fields.append((sort_key(order, names, key, props[0]), key, props, path))
    fields.sort(key=lambda f: f[0])
    scored_all: set[Any] = set()
    pinned_all: set[Any] = set()
    result = WidgetSelection()
    text = _terms_of(shapes)
    result._text = text

    for _sort, key, props, path in fields:
        nodes: list[Any] = []
        plan = side.field(props, shapes, role, available, batch)
        widgets = WidgetField(
            property_shapes=tuple(b.out(p) for p in props), path=_prefixed(shapes, props[0], data_view), default_widget=b.out(plan.default_widget),
        )
        choice = plan.choice
        if not choice.needs_data:
            widgets.value_dependence = "none"  # no data condition applies: the default is final for every value
        if b.focus_node is not None:
            nodes = _values_of(props, b.focus_node, data_graph, shapes)
            widgets.multi = len(nodes) > 1
            if choice.needs_data:
                _set_value_widgets(widgets, {b.out(found): b.out(choice.resolve(found, data_graph)) for found in nodes})
        elif value is not None:
            nodes = [value]
            if choice.needs_data:
                _set_value_widgets(widgets, {b.out(value): b.out(choice.resolve(value, data_graph))})
        widgets._text = text
        result[b.out(key)] = widgets
        scored_all.update(_unimplemented_widgets(plan, scoring_graph=scoring, value_nodes=nodes, data_graph=data_graph))
        pinned_all.update(plan.pinned)
    result.unimplemented = tuple(sorted(scored_all, key=lambda w: w.value))
    result.unimplemented_pinned = tuple(sorted(pinned_all, key=lambda w: w.value))
    return result


@has_help
@showable
@dataclass(frozen=True)
class WidgetCondition:
    """One test a candidate meets in selection. ``rule_type`` is ``shui:WidgetScore`` for the score's own conditions (the draft's Matcher Function) or
    ``shui:WidgetAcceptMatcher`` for the widget's accept matcher (the Accept Function), as the terms (``SHUI.WidgetScore``, ``SHUI.WidgetAcceptMatcher``);
    ``node`` is the score or the matcher.

    ``shape`` is the node's ``shui:shapesGraphShape`` and ``shape_holds`` whether the property shape conforms to it (``None`` without one).
    ``data_shape`` is its ``shui:dataGraphShape`` and ``data_holds`` whether the traced value conforms to it (``None`` without a data shape or
    without a value). ``holds`` is the result of the test as selection decides it (with no value, an accept matcher with no shape condition
    holds, and a score whose only condition is a data shape does not)."""

    rule_type: Any  # SHUI.WidgetScore or SHUI.WidgetAcceptMatcher
    node: Any
    shape: Any | None
    shape_holds: bool | None
    data_shape: Any | None
    data_holds: bool | None
    holds: bool


@has_help
@showable
@dataclass(frozen=True)
class WidgetTraceCandidate:
    """A widget that matched, in the order selection tries it. A widget the shape pins comes first (``pinned`` True, ``score`` ``None``: no score
    ranks above it); the scored widgets follow, highest score first. A scored widget matches when its score's own conditions hold (the draft's
    Matcher Function); a widget that does not match is not listed.

    ``outcome``: ``"selected"`` (the winner: the first matched widget the accept matcher accepts and the application implements),
    ``"rejected"`` (its accept matcher does not accept it), ``"unimplemented"`` (the application's ``implemented=`` list lacks it) or
    ``"matched"`` (it matched, but a higher candidate was selected first, so its accept matcher and the implemented list were never tried).
    ``stopped_at`` is ``"accept"`` or ``"implemented"`` for the two failures, else ``None``; ``"matcher"`` and ``outcome`` ``"not matched"`` appear
    only when ``widget=`` asks about a widget that did not match. ``conditions`` are the tests that were run.

    ``property_shape`` is the property shape the candidate comes from: the one that pins the widget, or the one whose score matched. When the property
    shapes of a path pin more than one widget the first is the pin and the others are listed with ``outcome`` ``"dropped"``: another pin came first, so
    nothing else was tried for them."""

    widget: Any
    score: float | None
    pinned: bool
    outcome: Literal["selected", "rejected", "unimplemented", "matched", "dropped", "not matched"]
    stopped_at: Literal["matcher", "accept", "implemented"] | None
    conditions: tuple[WidgetCondition, ...]
    property_shape: Any | None = None


@has_help
@showable
@dataclass(frozen=True)
class WidgetTrace:
    """What selection did for one field: ``property_shapes`` are the property shapes of the path it traces (one, or every shape of the node shape with
    that path), ``named`` the widgets they pin, ``value_node`` the value traced (``None``: the answer that does not depend on a value) and ``candidates``
    the widgets that matched, in the order selection tries them. ``selected`` is the widget :func:`select_widgets` chooses for that value, ``None`` when
    no candidate is selected."""

    property_shapes: tuple
    role: str
    value_node: Any | None
    named: tuple[Any, ...]
    candidates: tuple[WidgetTraceCandidate, ...]
    _text: Any = field(default=None, repr=False, compare=False)  # how the trace writes terms in a table (the shapes graph's prefixes)

    @property
    def selected(self) -> Any | None:
        """The widget the selection chose, or ``None`` when no candidate was selected."""
        return next((c.widget for c in self.candidates if c.outcome == "selected"), None)

    def to_csv(self, iris: str = "short") -> str:
        """The cells of ``to_table()`` as CSV text."""
        from starlayer.graph.show import csv_text

        return csv_text(*self._table_rows(iris, "a CSV"))

    def to_table(self, iris: str = "short") -> str:
        """The candidates as aligned text for reading, in the order selection tried them: the widget, its score (``pinned`` for a pin) and what happened to it.
        IRIs are written with the prefixes of the shapes graph; ``iris="full"`` writes them whole."""
        from starlayer.graph.show import table_text

        return table_text(*self._table_rows(iris, "a table"))

    def _table_rows(self, iris: str, what: str) -> tuple[list[str], list[list[str]]]:
        from starlayer.graph.show import tabular_full
        from starlayer.shacl.shown import whole

        name = whole if tabular_full(iris, what) else _Namer(self._text)
        rows = [[name(c.widget), "pinned" if c.pinned else "" if c.score is None else f"{c.score:g}", c.outcome] for c in self.candidates]
        return ["widget", "score", "outcome"], rows


@documented(see="05.09")
def explain_widgets(
    *, property_shape: Any | None = None, node_shape: Any | None = None, path: Any | None = None, shapes_graph: Any,
    scoring_graph: Any | None = None, role: Role, value_node: Any | None = None, data_graph: Any | None = None,
    implemented: Any = EVERY_WIDGET, widget: Any | None = None, entailment: Any = None, rules: bool | None = None,
    imports_loader: StarLoader | None = None, follow_imports: bool = True,
) -> WidgetTrace:
    """How :func:`select_widgets` reaches its answer for one field in ``role``: the widgets that matched, in the order selection tries them, with what
    happened to each, for a report or a debugging session. The field is a path of a node shape, named as for :func:`select_widgets`: ``node_shape=``
    with ``path=`` (a result key, a field's ``path`` text, a ``sh:path`` term or a predicate IRI) or ``property_shape=`` (one of its ``sh:property``
    values), or both when they agree; every property shape of the node shape with that ``sh:path`` is in the trace. ``value_node``,
    ``data_graph``, ``entailment``, ``rules`` and ``implemented`` mean what they mean for :func:`select_widgets` for that field and value (the data graph is read entailed, with what the rules infer), and ``WidgetTrace.selected`` is its answer.

    Selection runs in three steps: a score's own conditions decide whether a widget *matches* (for each property shape of the field, and a widget that
    matches more than one is listed once for each); a matched widget goes through its accept matcher (``"rejected"`` if not) and then the ``implemented``
    list (``"unimplemented"`` if not); the first that passes both is ``"selected"``. A widget that matched but ranks below the selected one is
    ``"matched"``: its accept matcher and the implemented list were never tried. A widget that does not match is not listed. A pin comes first; when
    the shapes of the path pin several widgets, only the first is the pin and the others are ``"dropped"``. ``widget=`` (an IRI) shows only the entries
    for that widget, and, when none matched, one ``"not matched"`` entry with the conditions that failed, to answer "why not this one?". A widget known
    only as the other role is not a candidate. The ``owl:imports`` of the shapes graph and the scoring graph are read as for :func:`select_widgets` (``imports_loader`` and ``follow_imports``; an import that is not
    resolved is an ``ExecutionError`` kind ``"import"``). ``ValueError`` for a role that is not ``"editor"`` or ``"viewer"``, for a shape that is not in the shapes
    graph, for a ``path`` no property shape of the ``node_shape`` has, for a ``property_shape`` that is not on the ``node_shape`` or whose path is not
    ``path``, for a call without a ``node_shape`` and a ``path`` or ``property_shape``, and for a ``value_node`` with no ``data_graph``."""
    if role not in ("editor", "viewer"):
        raise ValueError(f"role must be 'editor' or 'viewer', got {role!r}")
    if value_node is not None and data_graph is None:
        raise ValueError("value_node needs a data_graph to check its shui:dataGraphShape against")
    if node_shape is None or (property_shape is None and path is None):
        raise ValueError("give a node_shape and a path or property_shape: a field is a path of a node shape")
    b = _Boundary(node_shape, value_node, shapes_graph, scoring_graph)
    from starlayer.graph.entailment import star_entailment
    from starlayer.graph.followed import followed

    settings = star_entailment.resolve(entailment)
    shapes, extra, problems = _resolve_imports(b, imports_loader, follow_imports)
    if data_graph is not None and value_node is not None:
        followed(_as_ox_graph(data_graph), collect=problems)  # as select_widgets: the data graph's own imports, checked here
    problems.raise_if_any()
    scoring = _catalog(extra)
    if (b.shape, None, None) not in shapes:
        raise ValueError(f"node_shape {b.shape!r} is not a subject in the shapes graph")
    if data_graph is not None and value_node is not None:
        from starlayer.shacl.engine.entailment import resolve_data_view, rules_step

        data_graph = resolve_data_view(_as_ox_graph(data_graph), shapes, entailment=settings)
        ruled = rules_step(data_graph, shapes, rules)
        data_graph = data_graph if ruled is None else ruled.view
    shape_list = tuple(sorted(_fields_scope(shapes, b.shape, property_shape, path, _as_ox_graph(data_graph) if data_graph is not None else None), key=lambda p: _shape_order(shapes, p)))
    available = _implemented_in(implemented)
    only = None if widget is None else (ox.NamedNode(widget) if isinstance(widget, str) else _term_in(widget))

    batch = _shape_side(shapes, scoring).batch(shapes, b.shape)  # the shape conditions are answered once, as for select_widgets

    def common(shape: Any) -> dict:
        return {"property_shape": shape, "value_node": b.focus_node, "data_graph": data_graph, "shapes_graph": shapes, "scoring_graph": scoring, "batch": batch}

    def condition(rule_type: Any, node: Any, holds: bool, shape: Any) -> WidgetCondition:
        shape_condition = next(iter(_condition_shapes(scoring, node, SHUI.shapesGraphShape)), None)  # several: the first in a fixed order is shown, ``shape_holds`` is for all
        data_condition = next(iter(_condition_shapes(scoring, node, SHUI.dataGraphShape)), None)
        shape_holds = _shape_condition_holds(node, property_shape=shape, shapes_graph=shapes, scoring_graph=scoring, batch=batch) if shape_condition is not None else None
        data_holds = None
        if data_condition is not None and b.focus_node is not None:
            data_holds = _data_condition_holds(node, value_node=b.focus_node, data_graph=data_graph, scoring_graph=scoring)
        return WidgetCondition(rule_type, node, shape_condition, shape_holds, data_condition, data_holds, holds)  # type: ignore[arg-type]

    pins = [(shape, w) for shape in shape_list for w in _pinned(shape, shapes, role)]
    ranked = _ranked_scores(shapes, scoring, role)
    candidates: list[WidgetTraceCandidate] = []
    unmatched: list[WidgetTraceCandidate] = []
    chosen = False

    def decide(shape: Any, wdg: Any, score: Any, score_node: Any, conditions: list) -> None:
        nonlocal chosen
        if chosen:
            candidates.append(WidgetTraceCandidate(wdg, score, score_node is None, "matched", None, tuple(conditions), shape))
            return
        outcome, stopped = "selected", None
        matcher = _find_matcher(wdg, scoring)
        if matcher is not None:
            holds = _accepts(wdg, **common(shape))
            conditions.append(condition(SHUI.WidgetAcceptMatcher, matcher, holds, shape))
            if not holds:
                outcome, stopped = "rejected", "accept"
        if stopped is None and available is not None and wdg not in available:
            outcome, stopped = "unimplemented", "implemented"
        chosen = chosen or outcome == "selected"
        candidates.append(WidgetTraceCandidate(wdg, score, score_node is None, outcome, stopped, tuple(conditions), shape))  # type: ignore[arg-type]

    if pins:
        decide(pins[0][0], pins[0][1], None, None, [])
        for shape, wdg in pins[1:]:
            candidates.append(WidgetTraceCandidate(wdg, None, True, "dropped", None, (), shape))
    entries = []
    for index, shape in enumerate(shape_list):
        for score, wdg, score_node in ranked:
            holds = _matcher_accepts(score_node, **common(shape))
            if holds:
                entries.append((score, wdg, score_node, index, condition(SHUI.WidgetScore, score_node, True, shape)))
            elif only is not None and wdg == only:
                unmatched.append(
                    WidgetTraceCandidate(wdg, score, False, "not matched", "matcher", (condition(SHUI.WidgetScore, score_node, False, shape),), shape)
                )
    entries.sort(key=lambda e: (-e[0], e[1].value, e[3]))
    for score, wdg, score_node, index, score_condition in entries:
        decide(shape_list[index], wdg, score, score_node, [score_condition])
    if only is not None:
        shown = [c for c in candidates if c.widget == only]
        candidates = shown or unmatched[:1]
    return WidgetTrace(tuple(b.out(p) for p in shape_list), role, b.focus_node, tuple(w for _shape, w in pins), tuple(candidates), _terms_of(shapes))
