"""``build_form()``: the form of one node shape, as one join of answers StarLayer already gives.

A form editor asks for the fields of a node shape: in what order and sections, with which widget, and, for a node, which values and where
each value comes from. ``build_form`` answers for the node shape alone (the template, which an application can draw for a new node), and
``StarForm.load_data(focus_node)`` answers for a node of the data graph. The answer is assembled from the property shapes' own
``sh:name``, ``sh:description``, ``sh:order``, ``sh:group`` and ``sh:defaultValue`` (SHACL Core), ``select_widgets`` and
``shui:suggestedValues`` (SHACL UI), ``value_structure``, the ``sh:values`` and ``sh:defaultValue`` expressions (computed and default values), ``candidate_values``, ``validate_value`` and a
report the caller passes. No vocabulary of its own is read except StarLayer's ``stsh:formHeldBy`` / ``stsh:formOnlyFor`` / ``stsh:secondary``
of the ``shacl_shacl_ui`` form shapes.

Rules that hold throughout:

- **The node shape defines the form** (decided 2026-12-04): its own ``sh:property`` values are the fields, as for ``select_widgets``. Which
  node shape to use is the application's choice; no shape is found from the node.
- **The data graph may suggest, never decide.** Stored values and candidates come from the data; whether something is valid comes only
  from a report the caller passes in. The form never validates; ``FormField.validate()`` validates one value when asked.
- **Property shapes of one node shape with one path are one field** (equal paths by their canonical text, so equal paths merge whatever
  their blank nodes are), with every contributing property shape kept in ``property_shapes`` (none is a witness for the others). Where one
  value is needed (name, description, order, group, suggested values, the shape ``value_structure`` and ``candidates`` read) the first
  contributing shape that has one gives it, shapes being ordered by their own ``sh:order`` (none last), then by IRI text. ``min_count`` is
  the largest ``sh:minCount`` and ``max_count`` the smallest ``sh:maxCount`` (the only constraints a form carries: how many boxes and whether the
  field is required; the rest stay in the shapes, reachable through ``property_shapes``), ``required`` is ``min_count`` above 0.
- **Reproducible**: no randomness; every ordering is stable and said where it is made.
"""

from __future__ import annotations

from starlayer.graph.prefixes import StarPrefixSet

from starlayer.help import documented, has_help

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any, get_args

import pyoxigraph as ox

from starlayer.graph.show import showable
from starlayer.shacl import save as _save
from starlayer.shacl import search as _search
from starlayer.shacl.candidates import Candidates
from starlayer.shacl.engine.candidates import ordered
from starlayer.shacl.engine.components.core_value import is_expression_value, rdf_list
from starlayer.shacl.engine.deactivation import deactivated_at
from starlayer.shacl.engine.executor import Context, _deactivated
from starlayer.shacl.engine.paths import canonical_path_text, eval_path, parse_path
from starlayer.shacl.engine.plan import SH, Plan
from starlayer.shacl.engine.terms import (
    NS,
    RDF,
    Literal,
    engine_view,
    text,
    to_engine,
)
from starlayer.shacl.engine.text import Words, _prefixes
from starlayer.shacl.report_results import ReportResult, report_results
from starlayer.shacl.save import SaveResult
from starlayer.shacl.search import DEFAULT_LIMIT, SearchCache, SearchResult
from starlayer.shacl.shown import Shown, dump
from starlayer.shacl.ui.field_info import default_order as _default_order
from starlayer.shacl.ui.field_info import first_number as _first_number
from starlayer.shacl.ui.field_info import path_forms, path_sort_key, prefixed_path
from starlayer.shacl.ui.field_info import term_key as _key
from starlayer.shacl.ui.labels import Labels
from starlayer.shacl.ui.widget_selection import (
    EVERY_WIDGET,
    SHUI,
    Role,
    WidgetField,
    select_widgets,
)
from starlayer.shacl.value_validation import ValueValidation
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


STSH = NS("https://github.com/hidden-graph/starlayer/ns/shacl#")

_ROLES = get_args(Role)
DEPTH_LIMIT = "depth_limit"  # FormValue.form_data of a value whose nested form was not loaded, because load_data reached max_depth
DEFAULT_MAX_DEPTH = 3
SOURCES = ("stored", "inferred", "computed", "default")
REASONS = ("inferred", "computed", "default", "path", "role", "read_only", "graph")


@has_help
@showable
@dataclass(frozen=True)
class FormValue:
    """One value of a field.

    ``source`` is ``"stored"`` (the data graph), ``"inferred"`` (found only in ``inferred_graph`` or in the closure ``build_form(entailment=)`` computed: an entailed value), ``"computed"`` (``sh:values``) or
    ``"default"`` (``sh:defaultValue``, only when the field has no stored value: a suggestion, never a stored value). ``editable`` is
    True only for a stored value of an editable field. ``reason`` is None when editable, else the first that holds of ``"role"``
    (the form is a viewer's), ``"path"`` (the field's path is not a predicate or an inverse predicate), or the value's own ``source`` for an inferred, computed or default value.

    ``members`` is for a field whose ``value_structure`` is ``"list"`` or ``"single-or-list"``: when ``term`` heads a well-formed RDF list
    (``rdf:nil`` is the empty list) they are its members in the list's own order, else None. ``term`` stays the list head, one value. ``errors`` are the
    results of a report passed to ``load_data`` that are about this value of the field (``sh:value`` is the term). ``label`` is the label to show for the value, one
    literal (Value Node Labels, ``starlayer.shacl.ui.labels``): a literal is its own text, an IRI or a blank node is labelled from the data as the draft says.

    ``form_data`` is set when the value is a node the field shows as a nested form (``FormField.nested_form``): the :class:`StarFormData` of that node; the node itself (a term) when its data is
    already in the form above (a loop, or the same node twice); ``DEPTH_LIMIT`` when ``load_data`` stopped at ``max_depth``. None for a value that is not shown nested."""

    term: Any
    source: str
    editable: bool
    reason: str | None
    members: tuple[Any, ...] | None = None
    errors: tuple[ReportResult, ...] = ()
    label: Any | None = None
    form_data: Any = None


@has_help
@showable
@dataclass(frozen=True)
class FormChoice:
    """One value a field offers: ``term`` and its ``label`` (one literal, chosen as the value labels of ``starlayer.shacl.ui.labels`` say). A field's ``choices`` are the members of
    its ``sh:in`` (the field is limited to them) and its ``suggested`` the ``shui:suggestedValues`` (offered, not limiting); a member that the field's constraints would refuse is left out."""

    term: Any
    label: Any


@has_help
@showable
@dataclass(frozen=True)
class FormAlert:
    """An alert a shape declares with ``shui:alert`` (SHACL UI, Declaring Alerts): ``text`` is one literal of the alert's values, chosen as ``Form.languages``
    says, ``severity`` its ``shui:alertSeverity`` (``sh:Info`` without one) and ``shape`` the shape that declares it. A field has the alerts of each of its
    property shapes, and the form those of its node shape; an alert has no condition, it is shown whenever its field or form is."""

    text: Any
    severity: Any
    shape: Any


@dataclass(frozen=True)
class _CheckContext:
    data: Any
    shapes: Any
    node: Any
    subclass_of_in_shapes_graph: bool
    floor: Any


@has_help
@dataclass
class FormField(WidgetField):
    """One field of a form: a :class:`WidgetField` (``path``, ``property_shapes``, ``multi``, ``default_widget``, ``value_dependence``,
    ``value_widgets`` and ``widget_for``, as ``select_widgets`` gives them) with what a form needs besides.

    ``path`` is the text of the path as the shapes graph writes it, in Turtle (``ex:name``, ``( ex:address ex:city )``), and ``path_term`` the
    ``sh:path`` term (a blank node for a complex path; ``editable`` is False then, see below). ``property_shapes`` are all the contributing
    property shapes in the order described in the module docstring. ``name`` is the label of the
    field and ``description`` its description, each one literal chosen as ``Form.languages`` says (label and language resolution: ``starlayer.shacl.ui.labels``); a
    field always has a name, from its path when no shape names it. ``order`` is the
    first shape's ``sh:order`` (else ``shui:defaultOrder``, else None) as a float; ``group`` and ``group_order`` are its ``sh:group`` and that
    group's ``sh:order`` (else ``shui:defaultOrder``). ``default_widget`` and ``value_widgets`` are the widget for the form's role
    (``select_widgets``): in a blank form (``build_form``) ``value_dependence`` says whether the values will matter (``"none"``: the default
    is final; ``"unchecked"``: some value may get another widget), in a populated one the values were checked. ``multi`` is None in a blank
    form, else True when the field has more than one value. ``values`` are in the order stored, inferred, computed, default; inside one
    source IRIs by text, then blank nodes, then literals by lexical form and datatype, then triple terms; none in a blank form.

    ``value_structure`` is ``"single"``, ``"list"`` or ``"single-or-list"`` (the engine's reading of the first shape). ``editable`` is true for
    the role ``"editor"`` when the path is a predicate or an inverse predicate; a complex path (sequence, alternative, repeat, inverse
    of one) is read through ``path_values`` and its field is included, with every value not editable and the reason ``"path"``, so an
    app that cannot edit it filters on ``editable``. ``candidates`` is None unless the form was built with ``suggestions=True``, and then ``candidate_labels`` is ``{candidate: label}``; in the template (no node) they come from the field's own constraints and ``Candidates.checked`` is False;
    ``nested_form`` is the node shape of the nested form the field shows its values in (``sh:node``, when the field's widget is ``shui:DetailsEditor`` or ``shui:DetailsViewer``), else None, and
    ``multi_widget`` the widget that takes every value of the field at once (a multi widget such as ``shui:ValueTableViewer``: it is also the ``default_widget``), else None.
    ``choices`` are the members of the field's ``sh:in`` (None when it has none) and ``suggested`` the ``shui:suggestedValues`` of the shape, each a :class:`FormChoice` in list order with its label; a member that
    the field's constraints would refuse is left out of both (a count such as ``sh:minCount 2`` is not about one value and is not held against it), and they are not candidates. ``errors`` are the report's
    results for this node and path, None of them when no report was passed. ``secondary``: a property shape says ``stsh:secondary
    true``."""

    path_term: Any = None
    name: Any | None = None
    description: Any | None = None
    alerts: tuple[FormAlert, ...] = ()
    order: float | None = None
    values: tuple[FormValue, ...] = ()
    value_structure: str = "single"
    required: bool = False
    min_count: int | None = None
    max_count: int | None = None
    computed: tuple[str, ...] = ()
    editable: bool = False
    candidates: Candidates | None = None
    candidate_labels: dict = field(default_factory=dict)
    suggested: tuple[FormChoice, ...] = ()
    choices: tuple[FormChoice, ...] | None = None
    errors: tuple[ReportResult, ...] = ()
    secondary: bool = False
    group: Any | None = None
    group_order: float | None = None
    read_only: bool | None = None
    data_conditions: bool = False
    nested_form: Any | None = None
    multi_widget: Any | None = None
    _context: Any = field(default=None, repr=False, compare=False)

    def validate(self, value: Any) -> ValueValidation:
        """Whether ``value`` would be accepted for this field of the node: ``validate_value()`` on the first contributing property shape,
        on demand (nothing is computed up front). A ``ValueError`` for a field with no property shape (one made by hand), and a
        form with no focus node (``load_data`` first)."""
        context: _CheckContext | None = self._context
        if context is None or not self.property_shapes:
            raise ValueError("this field has no property shape, so there is nothing to check a value against")
        if context.node is None:
            raise ValueError("this form has no focus node: call load_data(focus_node) first, a value is checked for a node")
        from starlayer.shacl import _adapter

        return _adapter.validate_value(
            data_graph=context.data,
            shacl_graph=context.shapes,
            property_shape=self.property_shapes[0],
            focus=context.node,
            value=value,
            subclass_of_in_shapes_graph=context.subclass_of_in_shapes_graph,
            conformance_disallows=context.floor,
            as_given=True,
        )


@has_help
@showable
@dataclass(frozen=True)
class FormGroup:
    """A group of the form (SHACL UI, Grouping, Ordering, and Layout Hints): ``group`` is the ``sh:PropertyGroup`` (None for the collapsed group of secondary
    fields); ``label`` and ``description`` are one literal each, chosen as ``Form.languages`` says; ``order`` its ``sh:order`` (else ``shui:defaultOrder``);
    ``items`` its fields and the groups nested in it with ``shui:parentGroup``, in one sequence by order, then label. ``collapsed`` is True for the one
    group that holds the ``stsh:secondary`` fields of the form, last, with no group and no label."""

    group: Any | None
    label: Any | None
    order: float | None
    items: tuple[FormField | FormGroup, ...]
    description: Any | None = None
    collapsed: bool = False

    @property
    def fields(self) -> tuple[FormField, ...]:
        """The fields of the group and of the groups nested in it, in order."""
        return _fields_of(self.items)


def _fields_of(items: tuple) -> tuple[FormField, ...]:
    return tuple(f for item in items for f in ((item,) if isinstance(item, FormField) else item.fields))


@dataclass(frozen=True)
class _Setup:
    """What ``build_form`` was given, kept so ``StarForm.load_data`` builds the same form for a node."""

    shapes: Any
    data: Any | None
    node_shape: Any
    role: str
    scoring_graph: Any | None
    implemented: Any
    suggestions: bool
    inferred: Any | None
    subclass_of_in_shapes_graph: bool
    floor: Any
    languages: Any = None
    read_only_graphs: Any = None
    label_preference: Any = None
    default_order: float | None = None
    default_namespace: str | None = None
    time_zone: str | None = None
    max_candidates: int = 10000
    write_graph: Any = None
    imports_loader: StarLoader | None = None
    follow_imports: bool = True


@has_help
@showable
@dataclass(frozen=True)
class FormTemplate:
    """The form of one node shape as ``_assemble`` builds it (the template of a :class:`StarForm`, and each entry of its ``nested_forms``): ``items`` the fields its ``sh:property`` values describe and the groups they are in,
    in one sequence by order (SHACL UI: groups and the fields that are in no group are ordered together, those with no order last, ties by label).
    ``label`` is the node shape's label, ``alerts`` its ``shui:alert`` values, ``node_label`` the label of the focus node and ``languages`` the language
    list labels were chosen by. ``focus_node`` is None for the template (every field, no values, ``multi`` None) and the node for an assembly read for
    ``StarForm.load_data``. Predicates of the node that no property shape covers are not part of the form (the shapes decide what the form shows; a
    ``sh:closed`` violation is a ``node_errors`` result). ``notes`` say what was left out or ignored. The results of a report are on the field and the value
    they are about; ``node_errors`` are those about the node that no field takes (no ``sh:resultPath``, or a path no field has) and ``form_errors`` those
    about any other focus node."""

    node_shape: Any
    role: str
    focus_node: Any | None
    items: tuple[FormField | FormGroup, ...]
    notes: tuple[str, ...]
    node_errors: tuple[ReportResult, ...]
    label: Any | None = None
    alerts: tuple[FormAlert, ...] = ()
    languages: tuple[str, ...] = ()
    form_errors: tuple[ReportResult, ...] = ()
    node_label: Any | None = None
    read_only_graphs: tuple[Any, ...] = ()
    settings: dict = field(default_factory=dict)
    roles: dict = field(default_factory=dict)  # role (a term such as shui:LabelRole) -> the FormField that plays it
    hidden_paths: tuple = ()  # the path terms of the fields a shape hides: not fields, but not "other" properties either

    @property
    def fields(self) -> tuple[FormField, ...]:
        """The fields of the form in order, those in groups too."""
        return _fields_of(self.items)

    @property
    def groups(self) -> tuple[FormGroup, ...]:
        """Every group of the form, the nested ones too, in order."""
        out: list[FormGroup] = []

        def walk(items: tuple) -> None:
            for item in items:
                if isinstance(item, FormGroup):
                    out.append(item)
                    walk(item.items)

        walk(self.items)
        return tuple(out)


def _find_field(fields: tuple, shapes: Any, path: Any, data: Any | None = None) -> Any | None:
    """The field for ``path`` among ``fields``: a ``sh:path`` term or predicate IRI, a field's ``path`` text, its canonical key, or the same path in SPARQL."""
    if isinstance(path, str):
        return next((f for f in fields if path == f.path or (shapes is not None and f.path_term is not None and path in path_forms(shapes, f.path_term, data))), None)
    path = to_engine(path)
    return next((f for f in fields if f.path_term == path), None)


# ---------------------------------------------------------------------------------------------------------------------
# reading the shapes


def _ints(shape: Any, predicate: Any) -> list[int]:
    found = []
    for value in shape.params.get(predicate, ()):
        if not isinstance(value, Literal):
            continue  # (a node expression computes it: FormBuilder.computed_ints)
        try:
            found.append(int(value.value))
        except (AttributeError, ValueError):
            continue
    return found


def _counts(props: list[Any], plan: Plan) -> tuple[int | None, int | None]:
    """The pooled ``(min_count, max_count)`` of a field's property shapes: every shape must hold, so the largest minimum and the smallest
    maximum; ``None`` when no shape says."""
    shape_of = [plan.shape(p) for p in props]
    mins = [n for s in shape_of for n in _ints(s, SH.minCount)]
    maxs = [n for s in shape_of for n in _ints(s, SH.maxCount)]
    return (max(mins) if mins else None), (min(maxs) if maxs else None)


def _is_true(term: Any) -> bool:
    return isinstance(term, Literal) and term.value in ("true", "1")


def _check_namespace(value: str) -> str | None:
    """None when ``value`` can start an IRI (a scheme and a colon), else what is wrong with it."""
    return None if re.match(r"^[A-Za-z][A-Za-z0-9+.\-]*:", value) else "it is not an absolute IRI"


def _check_time_zone(value: str) -> str | None:
    """None when ``value`` is a time zone of the IANA database (``Europe/Vienna``) or ``UTC``, else what is wrong with it."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return "it is not a time zone of the IANA database"
    return None


_MULTI_WIDGETS = frozenset({SHUI.ValueTableViewer})  # the built-in widgets that take all the values of a field
_COUNT_COMPONENTS = frozenset({SH.MinCountConstraintComponent, SH.QualifiedMinCountConstraintComponent})  # about how many values, not about one value


def _flag(term: Any) -> str:
    """What a ``shui:hidden`` / ``shui:readOnly`` value says: ``"true"`` or ``"false"`` for a boolean literal, ``"expr"`` for anything else (a node expression, settled at the node)."""
    if isinstance(term, Literal) and term.datatype.value == "http://www.w3.org/2001/XMLSchema#boolean":
        return "true" if term.value in ("true", "1") else "false"
    return "expr"


def _simple_predicate(path: Any) -> tuple[Any, bool] | None:
    """``(predicate, inverse)`` for a predicate or an inverse predicate, else None (a complex path)."""
    if path.kind == "pred":
        return path.iri, False
    if path.kind == "inverse" and path.args[0].kind == "pred":
        return path.args[0].iri, True
    return None


class _Builder:
    def __init__(self, shapes: Any, data: Any, node: Any, *, role: str, subclass_of_in_shapes_graph: bool, inferred: Any, floor: Any, languages: Any = None, read_only_graphs: Any = None, label_preference: Any = None, default_order: float | None = None, default_namespace: str | None = None, time_zone: str | None = None) -> None:
        self.shapes, self.base, self.node, self.role = shapes, data, node, role
        self.inferred = inferred
        # with inferred triples everything is read from one graph, the data and the inferred triples together; ``base`` is the data alone, which
        # says what is stored
        self.data = data
        if node is not None and inferred is not None and any(True for _ in inferred.triples((None, None, None))):
            from starlayer.graph import StarGraph

            self.data = StarGraph()
            self.data.extend(list(data.triples((None, None, None))) + list(inferred.triples((None, None, None))))
        data = self.data
        self.labels = Labels(shapes, self.data, languages, label_preference)
        self.labels.compute = self.compute_values
        self.plan = Plan(shacl_graph=shapes)
        self.ctx = Context(data=data, plan=self.plan, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
        self.check_context = _CheckContext(data, shapes, node, subclass_of_in_shapes_graph, floor)
        self.notes: list[str] = []
        self.default_order = default_order if default_order is not None else _default_order(shapes)
        self.default_namespace = default_namespace if default_namespace is not None else self._configured_text(SHUI.defaultNamespace, _check_namespace)
        self.time_zone = time_zone if time_zone is not None else self._configured_text(SHUI.timeZone, _check_time_zone)
        self.canonical: dict[Any, str] = {}  # path term -> canonical text, for the paths of the shapes used
        self.read_only_graphs = self._read_only_graphs(read_only_graphs)
        self.have_data = False  # set by _assemble: whether the build was given a data graph (what a value check reads)
        self._chains: dict[Any, list] = {}


    # ---- nested forms and multi widgets

    def nested_shape(self, props: list[Any], widget: Any) -> Any | None:
        """The node shape of the nested form of a field: the ``sh:node`` of its first property shape that has one, when the field's widget is ``shui:DetailsEditor`` or ``shui:DetailsViewer``; else None."""
        if widget not in (SHUI.DetailsEditor, SHUI.DetailsViewer):
            return None
        for prop in props:
            for shape in sorted(self.shapes.objects(prop, SH.node), key=_key):
                if not isinstance(shape, Literal):
                    return shape
        return None

    def is_multi_widget(self, widget: Any) -> bool:
        """Whether a widget takes every value of a field at once: ``shui:ValueTableViewer``, or a widget the shapes graph types ``shui:MultiEditor`` or ``shui:MultiViewer``."""
        if widget is None:
            return False
        return widget in _MULTI_WIDGETS or any((widget, RDF.type, kind) in self.shapes for kind in (SHUI.MultiEditor, SHUI.MultiViewer))

    # ---- configuration (SHACL UI, global configuration)

    def _configured_text(self, predicate: Any, check: Callable[[str], str | None]) -> str | None:
        """The first literal value of ``predicate`` in the shapes graph (nodes in IRI order) that ``check`` accepts; a value it refuses is ignored and noted."""
        for _node, value in sorted(self.shapes.subject_objects(predicate), key=lambda pair: (_key(pair[0]), _key(pair[1]))):
            if not isinstance(value, Literal):
                continue
            problem = check(value.value)
            if problem is None:
                return value.value
            self.notes.append(text(predicate) + " " + repr(value.value) + " was ignored: " + problem)
        return None

    def settings(self) -> dict[str, Any]:
        """The effective configuration of the form: the call's value, else the ``shui:Configuration`` of the shapes graph, else none (``None``)."""
        return {
            "languages": self.labels.languages,
            "label_preference": self.labels.label_properties,
            "default_order": self.default_order,
            "default_namespace": self.default_namespace,
            "time_zone": self.time_zone,
            "read_only_graphs": self.read_only_graphs,
        }

    def compute_values(self, prop: Any, node: Any) -> list:
        """The outputs of the ``sh:values`` expressions of a property shape at ``node`` (a computed label); an expression that cannot be evaluated gives none."""
        from starlayer.errors import ExecutionError, reraise_unless
        from starlayer.shacl.engine import expressions

        found: list = []
        for expr in self.plan.shape(prop).values:
            try:
                found.extend(expressions.evaluate_expression(self.ctx, expr, node, {}))
            except ExecutionError as error:
                reraise_unless(error, "expression")
        return found

    # ---- hidden and read-only (SHACL UI, Hidden Fields and Read-Only Fields)

    def _read_only_graphs(self, given: Any) -> tuple:
        """The graphs whose triples cannot be edited: the ones the call gave, else the ``shui:readOnlyGraph`` values (a list, or one value each) of the ``shui:Configuration`` in the shapes graph."""
        if given is not None:
            return tuple(dict.fromkeys(given))
        found: list = []
        for config in sorted(self.shapes.subjects(RDF.type, SHUI.Configuration), key=_key):
            for head in sorted(self.shapes.objects(config, SHUI.readOnlyGraph), key=_key):
                members = rdf_list(self.shapes, head) if not isinstance(head, Literal) else None
                found.extend(members if members is not None else [head])
        return tuple(dict.fromkeys(g for g in found if not isinstance(g, Literal)))

    def group_chain(self, prop: Any) -> list:
        """The group of a property shape and the groups above it (``shui:parentGroup``), the nearest first; none for a shape in no group."""
        group = self.first_term([prop], SH.group)
        if group is None:
            return []
        if group not in self._chains:
            universe, frontier = {group}, {group}
            while frontier:
                frontier = {q for g in frontier for q in self.shapes.objects(g, SHUI.parentGroup) if not isinstance(q, Literal)} - universe
                universe |= frontier
            parents = self.parent_groups(universe)
            chain = [group]
            while chain[-1] in parents and parents[chain[-1]] not in chain:
                chain.append(parents[chain[-1]])
            self._chains[group] = chain
        return self._chains[group]

    def setting(self, prop: Any, predicate: Any) -> tuple[str, Any] | None:
        """What ``predicate`` (``shui:hidden`` or ``shui:readOnly``) says for a property shape: its own value, else its group's, else the group above, and so on.
        ``(kind, term)`` with the kind of :func:`_flag`; None when nothing sets it."""
        for holder in [prop, *self.group_chain(prop)]:
            terms = sorted(self.shapes.objects(holder, predicate), key=_key)
            if terms:
                return _flag(terms[0]), terms[0]
        return None

    def is_set(self, setting: tuple[str, Any] | None) -> bool | None:
        """A setting at the node: True or False; for a node expression, evaluated at the node (an expression that cannot be evaluated is not set), and None
        in the template, where there is no node."""
        if setting is None:
            return False
        kind, term = setting
        if kind != "expr":
            return kind == "true"
        if self.node is None:
            return None
        from starlayer.errors import ExecutionError, reraise_unless
        from starlayer.shacl.engine import expressions

        try:
            return any(_is_true(t) for t in expressions.evaluate_expression(self.ctx, term, self.node, {}))
        except ExecutionError as error:
            reraise_unless(error, "expression")
            return False

    def field_hidden(self, props: list[Any]) -> bool | None:
        """Whether a field is hidden: when every one of its property shapes is (a shape in a hidden group is, unless it says ``shui:hidden false``). None when that
        depends on the data and there is no node."""
        states = [self.is_set(self.setting(p, SHUI.hidden)) for p in props]
        if any(state is False for state in states):
            return False
        return True if all(state is True for state in states) else None

    def field_read_only(self, props: list[Any]) -> bool | None:
        """Whether a field is read-only: when any of its property shapes is. At a node True or False. In the template True when a shape is read-only for sure,
        None when nothing sets it or it depends on the data, and False when a shape says ``shui:readOnly false`` (so a group's setting does not reach it)."""
        settings = [self.setting(p, SHUI.readOnly) for p in props]
        states = [self.is_set(s) for s in settings]
        if any(state is True for state in states):
            return True
        if self.node is not None:
            return False
        if any(state is None for state in states):
            return None
        return False if any(s is not None for s in settings) else None

    def depends_on_data(self, props: list[Any]) -> bool:
        """Whether ``shui:hidden`` or ``shui:readOnly`` of a field is a node expression, so that only the data can settle it."""
        return any((s := self.setting(p, predicate)) is not None and s[0] == "expr" for p in props for predicate in (SHUI.hidden, SHUI.readOnly))

    def group_hidden(self, group: Any) -> bool:
        """Whether a property group is hidden: its own ``shui:hidden``, else that of the group above. A node expression on a group is not evaluated (noted)."""
        chain = [group]
        for holder in chain:
            terms = sorted(self.shapes.objects(holder, SHUI.hidden), key=_key)
            if terms:
                kind = _flag(terms[0])
                if kind == "expr":
                    self.notes.append("shui:hidden of the group " + text(holder) + " is a node expression, which is not evaluated for a group: the group is shown")
                return kind == "true"
            parent = self.parent_groups({holder, *self.shapes.objects(holder, SHUI.parentGroup)}).get(holder)
            if parent is not None and parent not in chain:
                chain.append(parent)
        return False

    def locked_terms(self, path: Any, stored: set) -> set:
        """The stored values that only a read-only graph holds (``shui:readOnlyGraph``): a triple held by a graph that can be edited too is not locked."""
        if not self.read_only_graphs or self.node is None or not stored:
            return set()
        simple = _simple_predicate(path)
        store = getattr(self.base, "store", None)
        if simple is None or store is None:
            return set()
        predicate, inverse = simple
        read_only = {ox.NamedNode(g.value) if hasattr(g, "value") else g for g in self.read_only_graphs}
        locked = set()
        for term in stored:
            pattern = (term, predicate, self.node) if inverse else (self.node, predicate, term)
            names = {q.graph_name for q in store.quads_for_pattern(*pattern, None)}
            if names and all(name in read_only for name in names):
                locked.add(term)
        return locked

    # ---- which shapes and property shapes apply

    def types_of(self, term: Any) -> set:
        found = set(self.data.objects(term, RDF.type))
        if self.inferred is not None:
            found |= set(self.inferred.objects(term, RDF.type))
        return found

    def holds(self, prop: Any) -> bool:
        if self.node is None:
            return True  # a blank form has every field; load_data marks the ones that are not for the node hidden
        """``stsh:formHeldBy`` / ``stsh:formOnlyFor`` of a property shape (the ``shacl_shacl_ui`` form shapes). ``formHeldBy``: the field is
        for a node that is a value of ``sh:parameter`` of a node of one of these classes, and for a node nothing holds yet. ``formOnlyFor``:
        the field is for a node of one of these classes. Types are the ``rdf:type`` triples of the data graph and of the inferred triples
        (``inferred_graph`` and the closure of ``build_form(entailment=)``, whose ``rdfs:subClassOf`` reasoning gives an entailed type); with no entailment there is no subclass reasoning: pass the types a rule set infers (``infer_shacl_types``) in ``inferred_graph`` for a node that does not state its type."""
        held_by = list(self.shapes.objects(prop, STSH.formHeldBy))
        if held_by:
            graphs = [self.data] + ([self.inferred] if self.inferred is not None else [])
            holders = {h for g in graphs for h in g.subjects(SH.parameter, self.node) if not isinstance(h, Literal)}
            if holders and not any(kind in self.types_of(h) for h in holders for kind in held_by):
                return False
        only_for = list(self.shapes.objects(prop, STSH.formOnlyFor))
        return not only_for or any(kind in self.types_of(self.node) for kind in only_for)

    def contributions(self, node_shapes: tuple) -> dict[Any, list[Any]]:
        """``{path term: property shapes}``, the shapes of one path in the order of the module docstring, the paths in the order of
        their first shape. The ``sh:property`` values of the node shapes given (here one)."""
        props: list[Any] = []
        for node_shape in node_shapes:
            host = self.plan.shape(node_shape)
            for prop in dict.fromkeys(self.shapes.objects(node_shape, SH.property)):
                shape = self.plan.shape(prop)
                if shape.path is None or shape.deactivated or (self.node is not None and deactivated_at(self.ctx, shape, self.node)) or _deactivated(host, SH.property, prop):
                    continue
                if prop not in props and self.holds(prop):
                    props.append(prop)
        props.sort(key=lambda p: (_first_number(self.shapes, p, SH.order) is None, _first_number(self.shapes, p, SH.order) or 0.0, _key(p)))
        by_text: dict[str, list[Any]] = {}
        for prop in props:
            by_text.setdefault(canonical_path_text(self.plan.shape(prop).path), []).append(prop)
        by_path: dict[Any, list[Any]] = {}
        for text_of_path, shapes_of_path in by_text.items():
            node = self.plan.shape(shapes_of_path[0]).path.node  # the path term of the first shape stands for them all
            self.canonical[node] = text_of_path
            by_path[node] = shapes_of_path
        return by_path

    # ---- what the first contributing shape says

    def first_term(self, props: list[Any], predicate: Any) -> Any | None:
        for prop in props:
            found = sorted((o for o in self.shapes.objects(prop, predicate) if not isinstance(o, Literal)), key=_key)
            if found:
                return found[0]
        return None

    def order_of(self, props: list[Any]) -> float | None:
        for prop in props:
            number = _first_number(self.shapes, prop, SH.order)
            if number is not None:
                return number
        return self.default_order

    def group_order(self, group: Any) -> float | None:
        order = _first_number(self.shapes, group, SH.order)
        return self.default_order if order is None else order

    def parent_groups(self, groups: set) -> dict[Any, Any]:
        """``{group: its parent}`` for the ``shui:parentGroup`` values that count: at most one value, a ``sh:PropertyGroup`` other than the group itself,
        and not part of a cycle (the parents of every group of a cycle are ignored, SHACL UI)."""
        parents: dict[Any, Any] = {}
        for group in sorted(groups, key=_key):
            values = sorted(self.shapes.objects(group, SHUI.parentGroup), key=_key)
            if not values:
                continue
            if len(values) > 1:
                self.notes.append("the group " + text(group) + " has more than one shui:parentGroup: they were ignored")
                continue
            parent = values[0]
            if parent == group or (parent, RDF.type, SH.PropertyGroup) not in self.shapes:
                self.notes.append("the shui:parentGroup of " + text(group) + " is not a different sh:PropertyGroup: it was ignored")
                continue
            parents[group] = parent
        cyclic: set = set()
        for start in parents:
            seen = [start]
            node = parents.get(start)
            while node is not None and node not in seen:
                seen.append(node)
                node = parents.get(node)
            if node is not None:  # the chain came back to a group it had: that group and those after it are the cycle
                cyclic |= set(seen[seen.index(node):])
        if cyclic:
            self.notes.append("shui:parentGroup forms a cycle: its values were ignored for " + ", ".join(sorted(text(g) for g in cyclic)))
        return {g: p for g, p in parents.items() if g not in cyclic}

    def alerts(self, shapes_of: list[Any]) -> tuple[FormAlert, ...]:
        """The alerts of ``shapes_of``: one for each shape that has ``shui:alert`` values, its text one of them in the chosen language."""
        out = []
        for shape in shapes_of:
            text_of = self.labels.choose(self.labels.literals(self.shapes, shape, SHUI.alert))
            if text_of is None:
                continue
            severity = next(iter(sorted((o for o in self.shapes.objects(shape, SHUI.alertSeverity) if not isinstance(o, Literal)), key=_key)), SH.Info)
            out.append(FormAlert(text=text_of, severity=severity, shape=shape))
        return tuple(out)

    def suggested(self, props: list[Any]) -> tuple:
        """The members of the ``shui:suggestedValues`` list of the first property shape that has one, in list order (not yet checked)."""
        for prop in props:
            heads = sorted(self.shapes.objects(prop, SHUI.suggestedValues), key=_key)
            for head in heads:
                members = rdf_list(self.shapes, head) if not isinstance(head, Literal) else None
                return tuple(members or ())
        return ()

    def in_members(self, props: list[Any]) -> tuple | None:
        """The members of the ``sh:in`` list of the first property shape that has one, in list order (not yet checked); None when no shape has a list.
        An ``sh:in`` that is a node expression (Dynamic SHACL) gives its output nodes at the node, and None in the template, where there is no node."""
        for prop in props:
            for head in sorted(self.shapes.objects(prop, SH["in"]), key=_key):
                if is_expression_value(self.shapes, head):
                    computed = self._evaluated(head)
                    if computed is not None:
                        return tuple(computed)
                    continue
                members = rdf_list(self.shapes, head) if not isinstance(head, Literal) else None
                if members is not None:
                    return tuple(members)
        return None

    def _evaluated(self, expression: Any) -> list | None:
        """The output nodes of a node expression at the node; None in the template, or when it cannot be evaluated (the field then does not know the value)."""
        if self.node is None:
            return None
        from starlayer.errors import ExecutionError, reraise_unless
        from starlayer.shacl.engine import expressions

        try:
            return list(expressions.evaluate_expression(self.ctx, expression, self.node, {}))
        except ExecutionError as error:
            reraise_unless(error, "expression")
            return None

    def computed_parameters(self, props: list[Any]) -> tuple[str, ...]:
        """The parameters of a field's shapes that a node expression computes (Dynamic SHACL), as prefixed names, sorted: what the field cannot tell without a node
        (``min_count`` is None for ``sh:minCount`` then) or when the expression cannot be evaluated."""
        found = {
            prefixed_path(self.shapes, predicate)
            for prop in props
            for predicate in (SH.minCount, SH.maxCount, SH["in"])
            for value in self.shapes.objects(prop, predicate)
            if is_expression_value(self.shapes, value)
        }
        return tuple(sorted(found))

    def computed_ints(self, props: list[Any], predicate: Any) -> list[int]:
        """The non-negative integers the expressions of ``predicate`` (``sh:minCount`` or ``sh:maxCount``) compute at the node; none in the template, and
        an expression that gives anything but one integer is left out."""
        found: list[int] = []
        for prop in props:
            for value in sorted(self.shapes.objects(prop, predicate), key=_key):
                if not is_expression_value(self.shapes, value):
                    continue
                nodes = self._evaluated(value)
                if nodes is not None and len(nodes) == 1 and isinstance(nodes[0], Literal):
                    try:
                        count = int(nodes[0].value)
                    except ValueError:
                        continue
                    if count >= 0:
                        found.append(count)
        return found

    def passes(self, props: list[Any], value: Any) -> bool:
        """Whether ``value`` would be accepted for the field by the value constraints of each of its property shapes (``validate_value``, with a count such as ``sh:minCount 2`` not held
        against one value). True when that cannot be told: no data graph was given (a ``sh:class`` needs the types of the value), or the path is not a predicate or an inverse predicate."""
        if not self.have_data:
            return True
        from starlayer.shacl import _adapter

        focus = self.node if self.node is not None else ox.BlankNode()
        for prop in props:
            if _simple_predicate(self.plan.shape(prop).path) is None:
                continue
            try:
                outcome = _adapter.validate_value(
                    data_graph=self.check_context.data,
                    shacl_graph=self.shapes,
                    property_shape=prop,
                    focus=focus,
                    value=value,
                    subclass_of_in_shapes_graph=self.check_context.subclass_of_in_shapes_graph,
                    conformance_disallows=self.check_context.floor,
                    as_given=True,
                )
            except ValueError:
                continue
            if any(r.component not in _COUNT_COMPONENTS for r in outcome.results):
                return False
        return True

    # ---- values

    def read(self, graph: Any, path: Any) -> set:
        return set(eval_path(graph, path, self.node)) if graph is not None and self.node is not None else set()

    def read_predicate(self, graph: Any, predicate: Any) -> set:
        return set(graph.objects(self.node, predicate)) if graph is not None else set()

    def inferred_only(self, path: Any) -> set:
        """The values of ``path`` at the node that only the inferred triples give (everything read from the data and the inferred triples together)."""
        return self.read(self.data, path) - self.read(self.base, path) if self.data is not self.base else set()

    def members(self, form: str, term: Any) -> tuple | None:
        if form == "single" or isinstance(term, Literal):
            return None
        for graph in (self.data, self.inferred):
            if graph is not None:
                found = rdf_list(graph, term)
                if found is not None:
                    return tuple(found)
        return None

    def values(self, path: Any, form: str, editable: bool, stored: set, computed: set, default: set, inferred: set, read_only: bool = False) -> tuple[FormValue, ...]:
        simple = _simple_predicate(path) is not None if path is not None else True
        locked = self.locked_terms(path, stored) if path is not None else set()

        def build(term: Any, source: str) -> FormValue:
            if self.role == "viewer":
                reason: str | None = "role"
            elif not simple:
                reason = "path"
            elif read_only:
                reason = "read_only"
            elif source == "stored" and term in locked:
                reason = "graph"
            elif source == "stored":
                reason = None
            else:
                reason = source
            return FormValue(term, source, source == "stored" and editable and reason is None, reason, self.members(form, term))

        rows = [(ordered(stored), "stored"), (ordered(inferred - stored - computed - default), "inferred"), (ordered(computed), "computed"), (ordered(default), "default")]
        return tuple(build(term, source) for terms, source in rows for term in terms)

    def computed_values(self, fields: dict[Any, list[Any]], stored_of: dict) -> tuple[dict, dict]:
        """``{path: computed values}`` and ``{path: default values}`` for the node: the outputs of ``sh:values`` that are not stored, and, only
        for a field with no stored and no computed value, the outputs of ``sh:defaultValue`` (the value-node rule of Core, as ``select_widgets``
        reads it). The expressions are evaluated at the node over the data graph, so the node need not be a target of the shape; the data graph
        is not entailed for it."""
        computed: dict = {}
        default: dict = {}
        if self.node is None:
            return computed, default
        for path, props in fields.items():
            stored = stored_of[path]
            new = self.expression_values(props, "values") - stored
            if new:
                computed[path] = new
            if not stored and not new:
                fallback = self.expression_values(props, "default_values")
                if fallback:
                    default[path] = fallback
        return computed, default

    def expression_values(self, props: list[Any], kind: str = "values") -> set:
        """The outputs of the ``sh:values`` (or ``sh:defaultValue``) expressions of ``props`` at the node; an expression that cannot be evaluated gives none."""
        from starlayer.errors import ExecutionError, reraise_unless
        from starlayer.shacl.engine import expressions

        found: set = set()
        for prop in props:
            for expr in getattr(self.plan.shape(prop), kind):
                try:
                    found |= set(expressions.evaluate_expression(self.ctx, expr, self.node, {}))
                except ExecutionError as error:
                    reraise_unless(error, "expression")
                    continue
        return found


def _results(report: Any) -> tuple[tuple[ReportResult, ...], Any]:
    """The results of a report (a ``ValidationReport`` or a report graph) and a view of the report graph, which a result's path is read in."""
    if report is None:
        return (), None
    graph = getattr(report, "report_graph", report)
    view = engine_view(graph, "report graph")
    if hasattr(report, "results") and hasattr(report, "report_graph"):
        return tuple(report.results), view
    return report_results(graph), view


def _data_view(data_graph: Any, shapes: Any) -> Any:
    from starlayer.shacl import _adapter

    data, _shapes, _ont = _adapter._normalise(data_graph, shapes, None)
    return engine_view(data, "data graph", data=True)


def _with_entailed(
    data: Any, shapes: Any, inferred: Any, entailment: Any, imports_loader: StarLoader | None = None, follow_imports: bool | None = None,
    rules: bool | None = False, subclass_of_in_shapes_graph: bool = False,
) -> Any:
    """``inferred`` (the caller's inferred triples, or None) together with the triples the closure of ``data`` under ``entailment`` (plus the regimes
    the shapes graph declares with ``sh:entailment``) adds to it, and those the shapes graph's rules infer over that closure when ``rules`` says they run
    (``rules_step``: the triples the data graph does not store). Those include the ``ont_graph`` with what its
    imports load, and the data graph's imports when the data graph's own ``follow_imports`` is true, so a ``sh:values`` expression is computed as ``evaluate()``
    computes it. With no regime, no ``ont_graph``, no followed import and no rules to run the caller's ``inferred`` is returned as it is. The shapes graph's imports are read
    (as ``validate()`` reads them) unless ``rules`` is false and no regime applies.
    Unresolved ``owl:imports`` raise ``ExecutionError`` of kind ``"import"`` here, in ``build_form``."""
    from starlayer.graph import StarGraph
    from starlayer.shacl.engine.entailment import (
        entailed_view,
        resolve_run_imports,
        rules_step,
        run_settings,
    )

    settings = run_settings(entailment, shapes)
    adds = settings.adds_to(data)
    if not adds and rules is False:
        return inferred
    resolved = resolve_run_imports(data, shapes, settings, imports_loader=imports_loader, follow_imports=follow_imports)
    shapes_read = resolved if resolved is not None else shapes
    closed = entailed_view(data, run_settings(entailment, shapes_read)) if adds else data
    extra = set(closed.triples((None, None, None))) - set(data.triples((None, None, None))) if closed is not data else set()
    ruled = rules_step(closed, shapes_read, rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    if ruled is not None:
        extra |= set(ruled.inferred)
    if not extra:
        return inferred
    out = StarGraph()
    out.extend(sorted(extra, key=str))
    if inferred is not None:
        out.extend(list(inferred.triples((None, None, None))))
    return engine_view(out, "inferred graph")


def build_form(
    *,
    node_shape: Any,
    shacl_graph: Any,
    data_graph: Any | None = None,
    scoring_graph: Any | None = None,
    role: str = "editor",
    implemented: Any = EVERY_WIDGET,
    suggestions: bool = False,
    inferred_graph: Any | None = None,
    subclass_of_in_shapes_graph: bool = False,
    conformance_disallows: Any = None,
    languages: Any = None,
    read_only_graphs: Any = None,
    label_preference: Any = None,
    default_order: Any = None,
    default_namespace: str | None = None,
    time_zone: str | None = None,
    max_candidates: int = 10000,
    write_graph: Any = None,
    entailment: Any = None,
    rules: bool | None = None,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> StarForm:
    """The ``StarForm`` of ``node_shape`` (no data loaded); the public call is ``starlayer.shacl.build_form`` (its docstring has the options)."""
    from starlayer.shacl import _adapter

    if role not in _ROLES:
        raise ValueError("role must be 'editor' or 'viewer', got " + repr(role))
    _validate_settings(default_order, default_namespace, time_zone)
    if isinstance(max_candidates, bool) or not isinstance(max_candidates, int) or max_candidates < 1:
        raise ValueError("max_candidates must be a whole number of at least 1, got " + repr(max_candidates))
    _data, shapes_g, _ont = _adapter._normalise(data_graph if data_graph is not None else shacl_graph, shacl_graph, None)
    shapes_g = engine_view(shapes_g, "shapes graph")
    node_shape = _as_term(node_shape, shapes_g)
    if not any(True for _ in shapes_g.triples((node_shape, None, None))):
        raise ValueError("node_shape " + text(node_shape) + " is not a node of the shapes graph")
    data_view = engine_view(_data, "data graph", data=True) if data_graph is not None else None
    inferred = engine_view(inferred_graph, "inferred graph") if inferred_graph is not None else None
    if data_view is not None:
        inferred = _with_entailed(data_view, shapes_g, inferred, entailment, imports_loader, follow_imports, rules, subclass_of_in_shapes_graph)
    setup = _Setup(
        shapes=shapes_g,
        data=data_view,
        node_shape=node_shape,
        role=role,
        scoring_graph=scoring_graph,
        implemented=implemented,
        suggestions=suggestions,
        inferred=inferred,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        floor=conformance_disallows,
        languages=languages,
        label_preference=label_preference,
        default_order=None if default_order is None else float(default_order),
        default_namespace=default_namespace,
        time_zone=time_zone,
        max_candidates=max_candidates,
        write_graph=_as_term(write_graph, shapes_g) if write_graph is not None else None,
        imports_loader=imports_loader,
        follow_imports=True if follow_imports is None else follow_imports,
        read_only_graphs=None if read_only_graphs is None else tuple(_as_term(g) for g in (read_only_graphs if isinstance(read_only_graphs, (list, tuple, set, frozenset)) else [read_only_graphs])),
    )
    return StarForm(setup)


# ---------------------------------------------------------------------------------------------------------------------
# StarForm: the template, and the data of one node


def _validate_settings(default_order: Any, default_namespace: Any, time_zone: Any) -> None:
    """The settings a call gives are checked (a ``ValueError``); the ones in the shapes graph are ignored and noted instead."""
    if default_order is not None and (isinstance(default_order, bool) or not isinstance(default_order, (int, float)) and not hasattr(default_order, "as_tuple")):
        raise ValueError("default_order must be a number, got " + repr(default_order))
    for name, value, check in (("default_namespace", default_namespace, _check_namespace), ("time_zone", time_zone, _check_time_zone)):
        if value is None:
            continue
        problem = check(value) if isinstance(value, str) else "it is not text"
        if problem is not None:
            raise ValueError(f"{name} {value!r}: {problem}")


@documented(see="05.09")
def node_labels(
    nodes: Any,
    *,
    shacl_graph: Any,
    data_graph: Any | None = None,
    languages: Any = None,
    label_preference: Any = None,
    subclass_of_in_shapes_graph: bool = False,
    entailment: Any = None,
    rules: bool | None = None,
    imports_loader: Any = None,
    follow_imports: bool | None = None,
) -> dict[Any, Any]:
    """The label of each of ``nodes`` as ``{node: Literal}``, by the SHACL UI Value Node Label rules the forms use for the value of a field: a literal is itself;
    else the values of the path of a ``shui:LabelRole`` property shape of a node shape that targets the node (a computed ``sh:values`` too); else the label properties
    (``rdfs:label``, or ``shui:labelPreference``) of the node in ``data_graph``, then in ``shacl_graph``; else the local name of an IRI; a blank node is its contents as
    Turtle writes them. ONE literal each, in the language chosen as ``build_form`` chooses it (``languages=`` and ``label_preference=`` mean what they mean there, and
    the ``shui:Configuration`` of the shapes graph is read the same way). It is for the nodes a list, a tree or a picker names with no form open for them;
    the node a form is about and the values of its fields are labelled by the form (``StarFormData.label``, ``FormValue.label``). A node may be given as an
    engine term or as text (a full IRI, ``<iri>`` or a prefixed name the graphs bind). Nothing is validated and nothing is written. The data graph is read as ``validate()`` reads it: under ``entailment`` and the
    shapes graph's ``sh:entailment``, with what the shapes' rules infer when ``rules`` says so and the ``owl:imports`` resolved (``imports_loader``, ``follow_imports``); with none of them it is read as it stands."""
    from starlayer.graph import StarGraph
    from starlayer.shacl import _adapter

    _data, shapes_g, _ont = _adapter._normalise(data_graph if data_graph is not None else shacl_graph, shacl_graph, None)
    shapes_g = engine_view(shapes_g, "shapes graph")
    data = engine_view(_data, "data graph", data=True) if data_graph is not None else None
    if data is not None:
        from starlayer.shacl.engine.entailment import read_data

        data, shapes_g = read_data(data, shapes_g, entailment=entailment, rules=rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, imports_loader=imports_loader, follow_imports=follow_imports)
    labels = Labels(shapes_g, data, languages, label_preference)
    lazy: dict[str, Any] = {}

    def context() -> Context:
        if "ctx" not in lazy:
            lazy["plan"] = Plan(shacl_graph=shapes_g)
            lazy["ctx"] = Context(data=data if data is not None else StarGraph(), plan=lazy["plan"], subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
        return lazy["ctx"]

    def compute(prop: Any, node: Any) -> list:
        from starlayer.errors import ExecutionError, reraise_unless
        from starlayer.shacl.engine import expressions

        found: list = []
        ctx = context()
        for expr in lazy["plan"].shape(prop).values:
            try:
                found.extend(expressions.evaluate_expression(ctx, expr, node, {}))
            except ExecutionError as error:
                reraise_unless(error, "expression")
        return found

    labels.compute = compute
    out: dict[Any, Any] = {}
    for given in nodes:
        term = _as_term(given, shapes_g, data)
        if isinstance(term, Literal) or not labels.roles_used:
            out[given] = labels.value_label(term)
            continue
        try:
            from starlayer.shacl.engine import api

            applicable = sorted(
                set(api.target_shapes(data if data is not None else shapes_g, shapes_g, term, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)), key=_key
            )
        except Exception:  # noqa: BLE001  (shapes that cannot be found for a node only cost it a label from a role)
            applicable = []
        out[given] = labels.value_label(term, applicable)
    return out


@documented(see="05.09")
def node_label(node: Any, *, shacl_graph: Any, data_graph: Any | None = None, **options: Any) -> Any:
    """The label of one node: ``node_labels([node], shacl_graph=..., data_graph=..., **options)[node]``. Many nodes are cheaper through ``node_labels``."""
    return node_labels([node], shacl_graph=shacl_graph, data_graph=data_graph, **options)[node]


def _as_term(value: Any, *graphs: Any) -> Any:
    """A node as an engine term. An IRI given as text becomes a ``NamedNode``: ``"http://example.com/ns#ada"``, ``"<http://example.com/ns#ada>"`` or a prefixed name
    such as ``ex:ada``, which the prefixes of ``graphs`` (the shapes graph, then the data graph) expand; any other value goes through ``to_engine``."""
    if type(value) is not str:
        return to_engine(value)
    if value.startswith("<") and value.endswith(">"):
        return ox.NamedNode(value[1:-1])
    prefix, colon, local = value.partition(":")
    if colon:
        for graph in graphs:
            bound = StarPrefixSet.of_graphs(graph).to_dict()  # a graph that binds no prefixes expands nothing
            if prefix in bound:
                return ox.NamedNode(str(bound[prefix]) + local)
    return ox.NamedNode(value)


def _local_name(term: Any) -> str:
    from starlayer.shacl.ui.labels import local_name

    return local_name(term) if isinstance(term, ox.NamedNode) else "(blank node)"


def _literal_text(term: Any) -> str | None:
    """One literal as its text (a label, a name); None stays None."""
    if term is None:
        return None
    return term.value if isinstance(term, Literal) else text(term)


def _number(value: float | None) -> float | int | None:
    return int(value) if value is not None and float(value).is_integer() else value


@has_help(groups=("Read", "Change", "As data"))
@showable
@dataclass
class StarFormDataField:
    """What one node gives one field of a ``StarForm``: ``values`` (each a :class:`FormValue`, with its label, source, ``editable``, ``reason`` and ``errors``),
    ``multi`` (more than one value), ``errors`` (the report's results about this field), ``hidden`` (always False: a field that is not for the node is left out of the data; the key is there for the format of guide 05.07.1.4) and ``read_only`` (``shui:readOnly`` of the field's shapes or group, settled for this node). Everything that does not depend
    on the node (name, description, order, group, counts, alerts, the default widget) stays in the template. ``widget_for(value)`` is the widget of one value
    (the answer says whether it was listed or is the field's default) and ``check(value)`` whether a value would be accepted for this node, as
    :meth:`FormField.validate` says. ``candidates`` (with ``suggestions=True``) have each been tried on the node, so none of them would produce a validation result (``Candidates.checked``; a value that replaces
    the one already stored at ``sh:maxCount`` is valid and stays); a field whose path is not a predicate or an inverse predicate cannot be tried and is unchecked."""

    path: str
    path_term: Any
    multi: bool
    hidden: bool
    read_only: bool
    values: tuple[FormValue, ...]
    errors: tuple[ReportResult, ...] = ()
    candidates: Candidates | None = None
    candidate_labels: dict = field(default_factory=dict)
    _field: FormField | None = field(default=None, repr=False, compare=False)
    _loaded: dict = field(default_factory=dict, repr=False, compare=False)  # the stored values load_data read, by term: what a save compares the values to

    @property
    @documented(group="Read")
    def name(self) -> Any | None:
        """The label of the field, as in the template."""
        return self._field.name if self._field is not None else None

    @property
    @documented(group="Read")
    def default_widget(self) -> Any | None:
        """The widget of the field when no value is consulted, as in the template."""
        return self._field.default_widget if self._field is not None else None

    @property
    @documented(group="Read")
    def value_dependence(self) -> str | None:
        """``WidgetField.value_dependence`` once the values were checked (``"same"`` or ``"differs"``); None for a hidden field."""
        return self._field.value_dependence if self._field is not None else None

    @property
    @documented(group="Read")
    def value_widgets(self) -> dict:
        """``WidgetField.value_widgets``: the widget of each value that differs from the field's default (empty when none does)."""
        return dict(self._field.value_widgets) if self._field is not None else {}

    @property
    @documented(group="Read")
    def min_count(self) -> int | None:
        """``FormField.min_count`` at this node: a ``sh:minCount`` that a node expression computes (Dynamic SHACL) is evaluated here."""
        return self._field.min_count if self._field is not None else None

    @property
    @documented(group="Read")
    def max_count(self) -> int | None:
        """``FormField.max_count`` at this node (a computed ``sh:maxCount`` is evaluated here)."""
        return self._field.max_count if self._field is not None else None

    @property
    @documented(group="Read")
    def required(self) -> bool:
        """``FormField.required`` at this node: ``min_count`` above 0."""
        return self._field.required if self._field is not None else False

    @property
    @documented(group="Read")
    def choices(self) -> tuple[FormChoice, ...] | None:
        """``FormField.choices`` at this node: the members of ``sh:in``, an ``sh:in`` that is a node expression (Dynamic SHACL) evaluated here; None when there are none."""
        return self._field.choices if self._field is not None else None

    @property
    @documented(group="Read")
    def computed(self) -> tuple[str, ...]:
        """The parameters (``sh:minCount``, ``sh:maxCount``, ``sh:in``) that a node expression computes for this field, as prefixed names."""
        return self._field.computed if self._field is not None else ()

    # -- editing (the front end changes the working copy; nothing reaches the data graph until ``StarForm.save()``)
    def _check_editable(self) -> None:
        if self.read_only or self._field is None or not self._field.editable:
            raise ValueError(f"the field {self.path} cannot be edited")

    def _make(self, value: Any, language: str | None = None) -> FormValue:
        from starlayer.shacl import save

        term = save.coerce(self, value, language)
        shown = Literal(term.value) if isinstance(term, ox.Literal) else Literal(_local_name(term))
        return FormValue(term, "stored", True, None, None, (), shown)

    @documented(group="Change")
    def add_value(self, value: Any, *, language: str | None = None) -> FormValue:
        """Add a value to the field and return it: a term, or a number, a boolean or text made into a term for this field (``language`` makes a language-tagged literal). A value the field already has is not added again."""
        self._check_editable()
        made = self._make(value, language)
        for existing in self.values:
            if existing.term == made.term and existing.source == "stored":
                return existing
        self.values = (*self.values, made)
        return made

    def _find(self, value: Any) -> FormValue:
        term = value.term if isinstance(value, FormValue) else value
        for existing in self.values:
            if existing.term == term or (isinstance(value, str) and existing.term.value == value) or (not isinstance(value, (FormValue, str)) and self._equal(existing.term, value)):
                return existing
        raise ValueError(f"the field {self.path} has no value {value!r}")

    def _equal(self, term: Any, value: Any) -> bool:
        try:
            return term == self._make(value).term
        except ValueError:
            return False

    @documented(group="Change")
    def remove_value(self, value: Any) -> None:
        """Take a value away (a ``FormValue``, its term, or the text or number it was made from). A value that is not editable cannot be taken away."""
        self._check_editable()
        found = self._find(value)
        if not found.editable:
            raise ValueError(f"the value {found.term.value} of {self.path} cannot be changed ({found.reason})")
        self.values = tuple(v for v in self.values if v is not found)

    @documented(group="Change")
    def replace_value(self, old: Any, new: Any, *, language: str | None = None) -> FormValue:
        """Replace one value by another, in the same place, and return the new one."""
        self._check_editable()
        found = self._find(old)
        if not found.editable:
            raise ValueError(f"the value {found.term.value} of {self.path} cannot be changed ({found.reason})")
        made = self._make(new, language)
        self.values = tuple(made if v is found else v for v in self.values)
        return made

    @documented(group="Change")
    def set_values(self, values: Any) -> None:
        """Make the stored values of the field exactly ``values`` (terms, or numbers, booleans and text): a value that stays keeps its entry; the inferred, computed and default values are left as they are."""
        self._check_editable()
        wanted = [self._make(v) if not isinstance(v, FormValue) else v for v in values]
        kept = {v.term: v for v in self.values if v.source == "stored"}
        stored = tuple(kept.get(m.term, m) for m in wanted)
        self.values = (*stored, *(v for v in self.values if v.source != "stored"))

    @documented(group="Read")
    def widget_for(self, value: Any) -> Any:
        """``WidgetField.widget_for`` of the field this data came from."""
        if self._field is None:
            raise ValueError("this field is hidden for the node, so it has no widgets")
        return self._field.widget_for(value)

    @documented(group="Read")
    def validate(self, value: Any) -> ValueValidation:
        """Whether ``value`` would be accepted for this field of the node (``FormField.validate``)."""
        if self._field is None:
            raise ValueError("this field is hidden for the node, so there is nothing to check a value against")
        return self._field.validate(value)


@has_help
@dataclass(frozen=True)
class StarFormData:
    """The data of one node for a ``StarForm``: ``focus_node``, its ``label``, the ``shape``, one :class:`StarFormDataField` per field of the template (in the template's
    order), ``node_errors`` (results about the node that no field takes), ``form_errors`` (results about any other focus node) and ``notes``. A later
    ``load_data`` does not change a data object already held: the StarForm replaces its ``data`` with a new one."""

    focus_node: Any
    label: Any | None
    shape: Any
    fields: tuple[StarFormDataField, ...]
    node_errors: tuple[ReportResult, ...] = ()
    form_errors: tuple[ReportResult, ...] = ()
    notes: tuple[str, ...] = ()
    _words: Any = field(default=None, repr=False, compare=False)
    _shapes: Any = field(default=None, repr=False, compare=False)

    def field(self, path: Any) -> StarFormDataField | None:
        """The data of the field for ``path`` (see :meth:`StarForm.field`); None when there is none."""
        return _find_field(self.fields, self._shapes, path)

    def to_dict(self) -> dict[str, Any]:
        """The data as plain Python values, with whole IRIs and typed literals. ``to_json(typed=True, iris="full")`` writes the same."""
        return self._dict(Shown(None, True))

    def _dict(self, words: Any) -> dict[str, Any]:
        return {
            "focus_node": _term_text(words, self.focus_node),
            "label": _literal_text(self.label),
            "shape": words.shape(self.shape),
            "node_errors": [_result_dict(words, r) for r in self.node_errors],
            "form_errors": [_result_dict(words, r) for r in self.form_errors],
            "fields": [
                {
                    "path": f.path,
                    "multi": f.multi,
                    "hidden": f.hidden,
                    "read_only": f.read_only,
                    "errors": [_result_dict(words, r) for r in f.errors],
                    "values": [_value_dict(words, f, v) for v in f.values],
                }
                for f in self.fields
            ],
        }

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The data as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefix_map=True`` adds the prefixes used; ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns."""
        return dump(self._dict, self._words, lambda: _graph_prefixes(self._words), indent, iris, prefix_map, typed)


def _graph_prefixes(words: Any) -> dict[str, str]:
    """The prefixes of the data graph and the shapes graph of ``words`` (the data graph's first)."""
    return {**_prefixes(words.shacl_graph.primary), **_prefixes(words.data_graph.primary)}


def _term_text(words: Any, term: Any) -> Any:
    """A data term as text for JSON: a literal is its lexical form (or with ``typed`` a dict with its datatype or language), a blank node ``_:label``, an IRI prefixed with the prefixes of the graphs."""
    if isinstance(term, Literal):
        return words.literal(term) if getattr(words, "typed", False) else term.value
    if isinstance(term, ox.BlankNode):
        return "_:" + term.value
    return words.data(term)


def _result_dict(words: Any, result: ReportResult) -> dict[str, Any]:
    return {
        "severity": words.shape(result.severity),
        "message": _literal_text(result.messages[0]) if result.messages else None,
        "path": words.shape(result.path) if result.path is not None else None,
        "value": _term_text(words, result.value) if result.has_value else None,
        "source_shape": words.shape(result.source_shape) if result.source_shape is not None else None,
    }


def _value_dict(words: Any, data_field: StarFormDataField, value: FormValue) -> dict[str, Any]:
    widget = None
    if data_field._field is not None:
        answer = data_field._field.widget_for(value.term)
        widget = words.shape(answer.widget) if answer.listed and answer.widget is not None else None
    out: dict[str, Any] = {"value": _term_text(words, value.term), "label": _literal_text(value.label), "editable": value.editable}
    if value.reason is not None:
        out["reason"] = value.reason
    out["widget"] = widget
    out["errors"] = [_result_dict(words, r) for r in value.errors]
    if value.form_data is not None:
        data = value.form_data
        out["form_data"] = data._dict(words.rebased(data._words)) if isinstance(data, StarFormData) else (data if data == DEPTH_LIMIT else _term_text(words, data))
    return out


@has_help(groups=("Read", "Load, search and save", "Settings", "As data"))
class StarForm:
    """The form of one node shape: the template (fields, groups, labels, alerts, widgets) and, once ``load_data`` has run, the data of one node.

    ``processor.build_form(node_shape, role=...)`` makes one. The template does not depend on a node and relies on the shapes graph not changing;
    ``refresh()`` builds it again after the shapes graph or the scoring graph changed. ``data`` is None until ``load_data(id)`` reads one node of the data
    graph, and a later ``load_data`` replaces ``data`` (a :class:`StarFormData` already held is unchanged). The template is also read through ``node_shape``,
    ``role``, ``label``, ``alerts``, ``languages``, ``notes``, ``items`` (fields and groups in one sequence), ``fields``, ``groups`` and ``field(path)``; its
    fields hold no values. The form keeps no entailment object: ``build_form(entailment=)`` computed the closure of its data graph once and the form holds the triples it adds
    as inferred triples, as for ``inferred_graph``; a ``data_graph`` given to ``load_data`` that differs from the one the form was built on is read as it is, with the inferred triples the form was built with. ``to_json()`` is the whole form (template and data) as JSON text. With ``suggestions=True`` the candidates of a field are never a value the loaded node would refuse, so they are tried when ``load_data`` runs and, in ``search()``, for the page returned; the template and a search with no node load only know the field's own constraints."""

    def __init__(self, setup: _Setup) -> None:
        self._setup = setup
        self._assembly = _assemble(setup, None, None)
        self._nested = _nested_templates(setup, self._assembly)
        self._last: tuple[Any, ...] | None = None
        self._cache = SearchCache()
        self.data: StarFormData | None = None

    # -- the template
    @property
    @documented(group="Read")
    def node_shape(self) -> Any:
        """The node shape the form is built for."""
        return self._assembly.node_shape

    @property
    @documented(group="Read")
    def role(self) -> str:
        """The role of the form: ``"editor"`` or ``"viewer"``."""
        return self._assembly.role

    @property
    @documented(group="Read")
    def label(self) -> Any | None:
        """The label of the node shape."""
        return self._assembly.label

    @property
    @documented(group="Read")
    def alerts(self) -> tuple[FormAlert, ...]:
        """The alerts the node shape declares with ``shui:alert``."""
        return self._assembly.alerts

    @property
    @documented(group="Read")
    def languages(self) -> tuple[str, ...]:
        """The languages labels and texts are chosen in, in order of preference."""
        return self._assembly.languages

    @property
    @documented(group="Read")
    def notes(self) -> tuple[str, ...]:
        """What was left out or ignored while the form was built (a note for each)."""
        return self._assembly.notes

    @property
    @documented(group="Read")
    def nested_forms(self) -> dict[Any, FormTemplate]:
        """The templates of the nested forms of the fields, each once, keyed by node shape: a ``sh:node`` that several fields share is one entry, a nested template can name further shapes
        in the same map, and the form's own shape needs no entry (its template is this one)."""
        return dict(self._nested)

    @property
    @documented(group="Settings")
    def max_candidates(self) -> int:
        """The most candidates a search considers once its text has narrowed the list; more is ``too_many``. The call's value of ``build_form``, default 10,000; ``search(max_candidates=)`` overrides it for one search."""
        return self._setup.max_candidates

    @property
    @documented(group="Read")
    def roles(self) -> dict[Any, FormField]:
        """Which field plays each role of ``shui:propertyRole``: ``{role: field}`` (``shui:LabelRole`` and the other four of the draft, or a role of your own). A form with no roles has ``{}``; two fields that claim one role: the first in field order."""
        return dict(self._assembly.roles)

    @property
    @documented(group="Read")
    def label_preference(self) -> tuple[Any, ...] | None:
        """The properties that label a field, a group or a value, in order of preference: the call's, else the ``shui:labelPreference`` of the configuration; None when neither says."""
        return self._assembly.settings["label_preference"]

    @property
    @documented(group="Settings")
    def default_order(self) -> float | None:
        """The order of the fields and groups that have no ``sh:order``: the call's, else the configuration's ``shui:defaultOrder``; None when neither says."""
        return self._assembly.settings["default_order"]

    @property
    @documented(group="Settings")
    def default_namespace(self) -> str | None:
        """The namespace for the IRIs of new nodes, for a front end to use: the call's, else the configuration's ``shui:defaultNamespace``."""
        return self._assembly.settings["default_namespace"]

    @property
    @documented(group="Settings")
    def time_zone(self) -> str | None:
        """The time zone for new ``xsd:dateTime`` values: the call's, else the configuration's ``shui:timeZone``."""
        return self._assembly.settings["time_zone"]

    @property
    @documented(group="Settings")
    def read_only_graphs(self) -> tuple[Any, ...]:
        """The graphs whose triples cannot be edited: the call's, else the configuration's ``shui:readOnlyGraph``."""
        return self._assembly.read_only_graphs

    @property
    @documented(group="Read")
    def items(self) -> tuple[FormField | FormGroup, ...]:
        """The top level of the form in order: its fields and groups, the groups holding the rest."""
        return self._assembly.items

    @property
    @documented(group="Read")
    def fields(self) -> tuple[FormField, ...]:
        """The fields of the template in order, those in groups too."""
        return self._assembly.fields

    @property
    @documented(group="Read")
    def groups(self) -> tuple[FormGroup, ...]:
        """Every group of the template, the nested ones too, in order."""
        return self._assembly.groups

    @documented(group="Read")
    def field(self, path: Any) -> FormField | None:
        """The field for ``path``: a ``sh:path`` term or predicate IRI, a field's ``path`` text (Turtle), its canonical key, or the same path in SPARQL; None when there is none."""
        return _find_field(self.fields, self._setup.shapes, path)

    # -- the data
    @documented(group="Load, search and save")
    def load_data(self, focus_node: Any, *, data_graph: Any | None = None, report: Any | None = None, max_depth: int = DEFAULT_MAX_DEPTH) -> StarFormData:
        """Read ``focus_node`` from the data graph (the processor's, or ``data_graph``) into ``data``, replacing the data held, and return it.

        The node shape works as if it targeted the node, so the form is the same whether or not the node conforms to it. ``report`` (a ``ValidationReport``
        or a report graph; nothing is validated) puts its results on the node, a field or a value. A field of the template has an entry, in the template's order,
        unless it is not for the node (a node expression of ``shui:hidden``, ``stsh:formHeldBy`` or ``stsh:formOnlyFor`` hides it): then it is left out.

        A value that is a node shown as a nested form (``FormField.nested_form``) carries that node's data in ``FormValue.form_data``, down to ``max_depth`` forms (the top form is 1, the
        default is 3): below it ``form_data`` is ``DEPTH_LIMIT``, and a node whose data is already in the form (a loop, or the same node twice) is just the node. Inside a read-only field
        the whole nested form is read-only.

        ``other_properties=True`` adds a field, after the template's, for each predicate the node has that no field of the template covers (the shapes
        still decide what the form is; this shows the rest of the node). Each is a field with no constraints, the default widget of the scoring, its values editable
        as for any simple path, ``other`` True, and a ``name`` and ``default_widget`` of its own, since the template has no field to carry them. They are in the form of the top node only,
        not of nested forms, in the order of the predicates' IRIs.

        ``inbound=True`` adds the same for the other direction: a field, after the others, for each predicate that has the node as a value and that no field of the template covers with an
        inverse path (``sh:inversePath``). Its values are the subjects. It is an ``other`` field with ``inbound`` True, its path an inverse path, and it is read only: a triple that points at
        the node belongs to its subject. It is in the form of the top node only. Together, ``other_properties`` and ``inbound`` show every triple the node is in."""
        if isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1:
            raise ValueError("max_depth must be a whole number of at least 1, got " + repr(max_depth))
        setup = self._setup
        if data_graph is not None:
            setup = replace(setup, data=_data_view(data_graph, setup.shapes))
        if setup.data is None:
            raise ValueError("load_data needs a data graph: give data_graph= to build_form or to load_data")
        node = _as_term(focus_node, setup.shapes, setup.data)
        self._cache.clear()  # the checked lists are for the node that was loaded
        words = Words(setup.data, setup.shapes)
        self.data = self._load(setup, self._assembly, node, report, 1, max_depth, {node}, False, words)
        self._last = (focus_node, report, data_graph, max_depth)
        return self.data

    @documented(group="Load, search and save")
    def other_shape(self, focus_node: Any, *, data_graph: Any | None = None, inbound: bool = False) -> Any:
        """The shape that gives ``focus_node``'s other properties their fields: a new ``StarGraph`` (the shapes graph's prefixes plus ``sh``) of triples that add, to this form's node shape,
        one ``sh:property`` for each predicate the node has that no field of the form covers (a hidden field's predicate counts as covered). Each property shape holds only its ``sh:path`` and an
        ``sh:order`` after the form's own fields, so it has no constraints and takes the scoring's default widget. The graph is not applied: add its triples to the shapes graph (or a copy) and build the form
        again, and the properties are ordinary fields. Nothing in the shapes graph or the form changes.
        ``inbound=True`` gives the predicates that have the node as a value instead, each as a read-only (``shui:readOnly``) property shape with an inverse path (``sh:inversePath``), unless the form
        already covers it with one. Their values are the subjects, and a triple that points at the node belongs to its subject. Add both graphs to show every triple the node is in.
        ``data_graph`` is the data graph of ``build_form`` unless given."""
        setup = self._setup
        data = _data_view(data_graph, setup.shapes) if data_graph is not None else setup.data
        if data is None:
            raise ValueError("other_shape needs a data graph: give data_graph= to build_form or to other_shape")
        node = _as_term(focus_node, setup.shapes, data)
        covered = {f.path_term for f in self._assembly.fields} | set(self._assembly.hidden_paths)
        if inbound:
            inverse_of = lambda path: next((o for _s, _p, o in setup.shapes.triples((path, SH.inversePath, None))), None)  # noqa: E731
            covered = {inverse_of(c) for c in covered if isinstance(c, ox.BlankNode)} - {None}
            paths = sorted({p for _s, p, _o in data.triples((None, None, node)) if isinstance(p, ox.NamedNode)} - covered, key=_key)
        else:
            paths = sorted({p for _s, p, _o in data.triples((node, None, None)) if isinstance(p, ox.NamedNode)} - covered, key=_key)
        from starlayer.graph.core import StarGraph

        out = StarGraph(prefixes=dict(setup.shapes.prefixes))
        out.prefixes.setdefault("sh", "http://www.w3.org/ns/shacl#")
        integer = ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")
        for number, path in enumerate(paths):
            prop = ox.BlankNode()
            out.add((self.node_shape, SH.property, prop))
            if inbound:
                wrapper = ox.BlankNode()
                out.add((wrapper, SH.inversePath, path))
                out.add((prop, SH.path, wrapper))
                out.add((prop, SHUI.readOnly, ox.Literal("true", datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#boolean"))))
            else:
                out.add((prop, SH.path, path))
            out.add((prop, SH.order, ox.Literal(str(1000000 + number), datatype=integer)))
        return out

    def _load(self, setup: _Setup, template: FormTemplate, node: Any, report: Any, depth: int, max_depth: int, seen: set, locked: bool, words: Any) -> StarFormData:
        """The data of ``node`` for ``template`` (the template of ``setup.node_shape``), and the data of the nested forms of its values."""
        assembled = _assemble(setup, node, report, locked)
        by_path = {f.path_term: f for f in assembled.fields}
        fields = []
        for field_template in template.fields:
            populated = by_path.get(field_template.path_term)
            if populated is None:
                continue  # not for this node (shui:hidden, stsh:formHeldBy, stsh:formOnlyFor): left out of the data
            values = populated.values
            if populated.nested_form is not None:
                values = tuple(self._nested_value(setup, populated, v, report, depth, max_depth, seen, locked or bool(populated.read_only), words) for v in values)
            fields.append(
                StarFormDataField(
                    path=populated.path,
                    path_term=populated.path_term,
                    multi=bool(populated.multi),
                    hidden=False,
                    read_only=bool(populated.read_only),
                    values=values,
                    errors=populated.errors,
                    candidates=populated.candidates,
                    candidate_labels=populated.candidate_labels,
                    _field=populated,
                    _loaded={v.term: v for v in populated.values if v.source == "stored"},
                )
            )
        return StarFormData(
            focus_node=node,
            label=assembled.node_label,
            shape=assembled.node_shape,
            fields=tuple(fields),
            node_errors=assembled.node_errors,
            form_errors=assembled.form_errors,
            notes=assembled.notes,
            _words=words,
            _shapes=setup.shapes,
        )

    def _nested_value(self, setup: _Setup, field_: FormField, value: FormValue, report: Any, depth: int, max_depth: int, seen: set, locked: bool, words: Any) -> FormValue:
        """``value`` with the data of its nested form: the data, the node (already in the form above) or ``DEPTH_LIMIT``; a literal has none."""
        term = value.term
        if isinstance(term, Literal) or isinstance(term, ox.Triple):
            return value
        if term in seen:
            return replace(value, form_data=term)
        if depth + 1 > max_depth:
            return replace(value, form_data=DEPTH_LIMIT)
        seen.add(term)
        shape = field_.nested_form
        template = self._assembly if shape == self._setup.node_shape else self._nested.get(shape)
        if template is None:
            return value
        return replace(value, form_data=self._load(replace(setup, node_shape=shape), template, term, report, depth + 1, max_depth, seen, locked, words))

    @documented(group="Load, search and save")
    def refresh(self) -> None:
        """Build the template again, widgets included, after the shapes graph or the scoring graph changed. The data held is read again for its node."""
        self._assembly = _assemble(self._setup, None, None)
        self._nested = _nested_templates(self._setup, self._assembly)
        self._cache.clear()
        if self._last is not None:
            node, report, data_graph, max_depth = self._last
            self.load_data(node, data_graph=data_graph, report=report, max_depth=max_depth)

    @property
    @documented(group="Settings")
    def write_graph(self) -> Any | None:
        """The graph a save writes new triples to: the call's ``write_graph`` of ``build_form``; None is the default graph."""
        return self._setup.write_graph

    # -- saving
    @documented(group="Load, search and save")
    def changes(self, data: Any | None = None, *, check: str = "node") -> SaveResult:
        """What ``save()`` would do, and whether the check allows it, without writing anything: the triples to delete and to insert, worked out from ``data`` (the working copy, or the JSON of it that
        the front end hands back) against what ``load_data`` read, and the check at the level ``check`` says (``"node"``, ``"graph"`` or ``"none"``). ``saved`` is always False."""
        plan = self._plan(data, check)
        ok, report = _save.run_check(self, check, plan)
        return SaveResult(False, ok, report, tuple(plan.deleted), tuple(plan.inserted), check)

    @documented(group="Load, search and save")
    def save(self, data: Any | None = None, *, check: str = "node") -> SaveResult:
        """Check the changes of ``data`` and write them to the data graph; see ``starlayer.shacl.save`` for the steps. ``saved`` is False, with the report, when the check refuses the change (it adds a
        result that blocks conformance); the check reads the stored data with the form's inferred triples, so a value valid only through entailment or a rule is accepted, and is then written as a stored triple like any other (only the data graph is ever written); a triple to delete that has gone since ``load_data`` is an ``ExecutionError`` of kind ``"conflict"``. Nothing is written for a refusal or a failure."""
        plan = self._plan(data, check)
        ok, report = _save.run_check(self, check, plan)
        if not ok:
            return SaveResult(False, False, report, tuple(plan.deleted), tuple(plan.inserted), check)
        _save.check_unmoved(self, plan)
        if plan.deleted or plan.inserted:
            _save.write(self, plan)
        self._saved(self.data)
        self._cache.clear()
        return SaveResult(True, True, report, tuple(plan.deleted), tuple(plan.inserted), check)

    def _plan(self, data: Any | None, check: str) -> Any:
        if check not in _save.CHECKS:
            raise ValueError("check must be one of " + ", ".join(repr(c) for c in _save.CHECKS) + ", got " + repr(check))
        if data is not None:
            _save.apply_json(self, data)
        return _save.gather(self)

    def _saved(self, data: StarFormData) -> None:
        """What was saved is now what the form loaded: the baseline of every field, nested forms too."""
        for entry in data.fields:
            entry._loaded = {v.term: v for v in entry.values if v.source == "stored"}
            for value in entry.values:
                if isinstance(value.form_data, StarFormData):
                    self._saved(value.form_data)

    # -- search
    @documented(group="Load, search and save")
    def search(
        self,
        path: Any,
        search: str = "",
        *,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
        fresh: bool = False,
        max_candidates: int | None = None,
        language: str | None = None,
        nested_form: Any | None = None,
        nested_node: Any | None = None,
    ) -> SearchResult:
        """The nodes that could be added as a value of the field ``path`` (its text in the template, or its IRI) on the loaded node, a page of ``limit`` from ``offset``, in label order.

        ``search`` keeps the nodes whose label contains the text (any case). ``fresh=True`` ignores a kept result. ``max_candidates`` replaces the form's for this search: with more candidates
        than that left after the text, the result is ``too_many`` with no values. ``language`` limits literals to a tag (``"fr"``), to the untagged (``""``) or to none of that (``"*"``,
        every language); without it the form's languages decide. ``nested_form`` (a shape named in ``nested_forms``) and ``nested_node`` (the focus node of that nested form) say which form the
        field is in. A path that is not a field of the form is a ``ValueError``. See ``starlayer.shacl.search`` for how the list is built."""
        return _search.run(self, path, search, limit=limit, offset=offset, fresh=fresh, max_candidates=max_candidates, language=language, nested_form=nested_form, nested_node=nested_node)

    def _template_of(self, shape: Any | None) -> FormTemplate:
        """The template of the form (``shape`` None or the form's own) or of a nested form named in ``nested_forms``."""
        if shape is None or shape == self._setup.node_shape:
            return self._assembly
        if shape not in self._nested:
            raise ValueError("nested_form " + text(shape) + " is not one of the nested forms of this form: " + ", ".join(text(s) for s in self._nested))
        return self._nested[shape]

    def _find(self, template: FormTemplate, path: Any) -> FormField | None:
        return _find_field(template.fields, self._setup.shapes, path)

    def _words(self) -> Any:
        return Words(self._setup.data, self._setup.shapes)

    # -- JSON
    def to_dict(self) -> dict[str, Any]:
        """The whole form (template and data) as plain Python values, with whole IRIs and typed literals. ``to_json(typed=True, iris="full")`` writes the same."""
        return self._dict(Shown(None, True))

    def _dict(self, words: Any) -> dict[str, Any]:
        return {
            "shape": words.shape(self.node_shape),
            "label": _literal_text(self.label),
            "role": self.role,
            "languages": list(self.languages),
            "label_preference": [words.shape(p) for p in self.label_preference] if self.label_preference is not None else None,
            "default_order": _number(self.default_order),
            "default_namespace": self.default_namespace,
            "time_zone": self.time_zone,
            "read_only_graphs": [words.shape(g) for g in self._assembly.read_only_graphs],
            "alerts": [_alert_dict(words, a) for a in self.alerts],
            "data": self.data._dict(words.rebased(self.data._words)) if self.data is not None else None,
            "groups": _group_dicts(words, self.items),
            "roles": _roles_dict(words, self._assembly.roles),
            "fields": [_field_dict(words, f) for f in self.fields],
            "nested_forms": {words.shape(shape): _nested_dict(words, t) for shape, t in self._nested.items()},
            "unimplemented_widgets": [],
        }

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The whole form (template and data) as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefix_map=True`` adds the prefixes used; ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns."""
        words = Words(self._setup.shapes, self._setup.shapes)
        return dump(self._dict, words, lambda: {**_prefixes(self._setup.shapes), **_prefixes(self._setup.data)}, indent, iris, prefix_map, typed)


def _nested_templates(setup: _Setup, template: FormTemplate) -> dict[Any, FormTemplate]:
    """The templates of the nested forms of ``template``'s fields and of theirs, each node shape once (the shape of ``setup`` is the top and needs none)."""
    found: dict[Any, FormTemplate] = {}
    queue = [template]
    while queue:
        for f in queue.pop(0).fields:
            shape = f.nested_form
            if shape is None or shape == setup.node_shape or shape in found:
                continue
            found[shape] = _assemble(replace(setup, node_shape=shape), None, None)
            queue.append(found[shape])
    return found


def _roles_of(shapes: Any, fields: tuple) -> dict:
    """The roles the fields play (SHACL UI, Property Roles): ``shui:propertyRole`` on a property shape, written directly (``shui:propertyRole shui:LabelRole``) or qualified
    (``shui:propertyRole [ shui:propertyRole shui:LabelRole ; sh:order 0 ]``), any role IRI, built-in or not. A role played by several fields belongs to the first in field order. A hidden
    field is not a field of the form, so it plays no role in the map (it still labels the node: labels read the shapes graph)."""
    found: dict = {}
    for entry in fields:
        for prop in entry.property_shapes:
            for annotation in sorted(shapes.objects(prop, SHUI.propertyRole), key=_key):
                names = [annotation] if isinstance(annotation, ox.NamedNode) else sorted(shapes.objects(annotation, SHUI.propertyRole), key=_key) if isinstance(annotation, ox.BlankNode) else []
                for role in names:
                    if isinstance(role, ox.NamedNode):
                        found.setdefault(role, entry)
    return found


def _roles_dict(words: Any, roles: dict) -> dict[str, str]:
    return {words.shape(role): entry.path for role, entry in roles.items()}


def _nested_dict(words: Any, template: FormTemplate) -> dict[str, Any]:
    return {
        "label": _literal_text(template.label),
        "alerts": [_alert_dict(words, a) for a in template.alerts],
        "groups": _group_dicts(words, template.items),
        "roles": _roles_dict(words, template.roles),
        "fields": [_field_dict(words, f) for f in template.fields],
    }


def _alert_dict(words: Any, alert: FormAlert) -> dict[str, Any]:
    return {"text": _literal_text(alert.text), "severity": words.shape(alert.severity)}


def _field_dict(words: Any, f: FormField) -> dict[str, Any]:
    return {
        "path": f.path,
        "name": _literal_text(f.name),
        "description": _literal_text(f.description),
        "order": _number(f.order),
        "group": words.shape(f.group) if f.group is not None else None,
        "min_count": f.min_count,
        "max_count": f.max_count,
        "computed": list(f.computed),
        "alerts": [_alert_dict(words, a) for a in f.alerts],
        "read_only": f.read_only,
        "choices": [{"value": _term_text(words, c.term), "label": _literal_text(c.label)} for c in f.choices] if f.choices is not None else None,
        "suggested": [{"value": _term_text(words, c.term), "label": _literal_text(c.label)} for c in f.suggested],
        "data_conditions": f.data_conditions,
        "default_widget": words.shape(f.default_widget) if f.default_widget is not None else None,
        "multi_widget": words.shape(f.multi_widget) if f.multi_widget is not None else None,
        **({"nested_form": words.shape(f.nested_form)} if f.nested_form is not None else {}),
        "property_shapes": [_term_text(words, p) if isinstance(p, ox.BlankNode) else words.shape(p) for p in f.property_shapes],
    }


def _group_dicts(words: Any, items: tuple, parent: Any = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, FormGroup):
            continue
        out.append(
            {
                "group": words.shape(item.group) if item.group is not None else None,
                "label": _literal_text(item.label),
                "description": _literal_text(item.description),
                "order": _number(item.order),
                "parent": parent,
                "collapsed": item.collapsed,
                "fields": [f.path for f in item.items if isinstance(f, FormField)],
            }
        )
        out.extend(_group_dicts(words, item.items, words.shape(item.group) if item.group is not None else None))
    return out


def _assemble(setup: _Setup, node: Any | None, report: Any | None, locked: bool = False) -> FormTemplate:
    """The form of ``setup.node_shape``: the template when ``node`` is None, else the form read for that node of the data graph."""
    from starlayer.graph import StarGraph
    from starlayer.shacl import _adapter

    shapes_g, role, host = setup.shapes, setup.role, setup.node_shape
    data = setup.data if setup.data is not None else StarGraph()
    inferred = setup.inferred
    builder = _Builder(shapes_g, data, node, role=role, subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph, inferred=inferred, floor=setup.floor, languages=setup.languages, read_only_graphs=setup.read_only_graphs, label_preference=setup.label_preference, default_order=setup.default_order, default_namespace=setup.default_namespace, time_zone=setup.time_zone)
    builder.have_data = setup.data is not None
    plan = builder.plan
    labels = builder.labels

    used: tuple = (host,)
    if plan.shape(host).deactivated or (node is not None and deactivated_at(builder.ctx, plan.shape(host), node)):
        builder.notes.append("the shape " + text(host) + " is deactivated and was left out")
        used = ()
    contributing = builder.contributions(used)

    # widgets: select_widgets for the node shape, with the node when there is one (the values then decide where a data condition reads them)
    selection = {}
    if contributing:
        selection = select_widgets(
            node_shape=host, shacl_graph=shapes_g, scoring_graph=setup.scoring_graph, role=role, implemented=setup.implemented,
            focus_node=node, data_graph=builder.data if node is not None else None,
            imports_loader=setup.imports_loader, follow_imports=setup.follow_imports,  # the shapes graph's imports, as the form was built with
            rules=False,  # the form's data already holds what the rules inferred (``_with_entailed``)
        )

    # values of the fields
    stored_of = {path: builder.read(builder.base, plan.shape(props[0]).path) for path, props in contributing.items()}
    computed_of, default_of = builder.computed_values(contributing, stored_of)

    results, report_view = _results(report)
    path_keys: dict = {}

    def path_key(term: Any) -> Any:
        """The path of a result as canonical text, so a path the report holds as its own copy (a blank node of the report graph) is the path of the field it equals."""
        if term is None:
            return None
        if term not in path_keys:
            try:
                path_keys[term] = canonical_path_text(parse_path(report_view, term))
            except Exception:  # noqa: BLE001  (a path that cannot be read stays itself: it is no field's path, so the result goes to the node)
                path_keys[term] = term
        return path_keys[term]

    at_node = [r for r in results if node is not None and r.focus == node]

    def errors_for(path: Any) -> tuple[ReportResult, ...]:
        return tuple(r for r in at_node if path_key(r.path) == builder.canonical[path])

    def label_of(term: Any, props: list[Any], nested: Any | None = None) -> Any:
        """The label of a value of a field: the node shapes that apply to it are the ``sh:node`` shapes of the field and the shapes that target it."""
        if isinstance(term, ox.BlankNode) and nested is not None:
            return Literal("(" + _literal_text(labels.resource_label(nested) or Literal("form")) + ")")  # a nested form's blank node: the label of its shape in brackets
        if isinstance(term, Literal) or not labels.roles_used:
            return labels.value_label(term)
        applicable = sorted({o for p in props for o in shapes_g.objects(p, SH.node) if not isinstance(o, Literal)}, key=_key)
        try:
            from starlayer.shacl.engine import api

            applicable += sorted(
                set(api.target_shapes(builder.data, shapes_g, term, subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph)) - set(applicable), key=_key
            )
        except Exception:  # noqa: BLE001  (shapes that cannot be found for a value only cost it a label from a role)
            pass
        return labels.value_label(term, applicable)

    fields: list[FormField] = []
    hidden_paths: list = []
    for path, props in contributing.items():
        if builder.field_hidden(props) is True:
            hidden_paths.append(path)
            continue  # hidden: in the template only when a node expression settles it, and then left out of the data of a node it hides the field for
        shape = plan.shape(props[0])
        simple = _simple_predicate(shape.path) is not None
        form = _adapter_value_structure(plan, props[0])
        min_count, max_count = _counts(props, plan)
        computed_mins, computed_maxs = builder.computed_ints(props, SH.minCount), builder.computed_ints(props, SH.maxCount)
        if computed_mins:
            min_count = max([*computed_mins, *([] if min_count is None else [min_count])])
        if computed_maxs:
            max_count = min([*computed_maxs, *([] if max_count is None else [max_count])])
        group = builder.first_term(props, SH.group)
        if group is not None and builder.group_hidden(group):
            group = None  # a hidden group is not in the form: a field of it that says shui:hidden false is shown, with no group
        read_only = builder.field_read_only(props) if role == "editor" else (None if node is None else False)
        if locked and role == "editor":
            read_only = True  # inside a read-only field the whole nested form is read-only, whatever its own shapes say
        editable = role == "editor" and simple and read_only is not True
        candidates = None
        if setup.suggestions:
            candidates = _adapter.candidate_values(
                data_graph=builder.data,
                shacl_graph=shapes_g,
                property_shape=props[0],
                focus=node,
                checked=node is not None and simple,  # offering a value the node would refuse is never wanted
                subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph,
                conformance_disallows=setup.floor,
                as_given=True,
            )
        chosen = selection.get(builder.canonical[path])
        nested_shape = builder.nested_shape(props, chosen.default_widget if chosen is not None else None)
        field_errors = errors_for(path)
        field_values = tuple(
            replace(v, errors=tuple(r for r in field_errors if r.has_value and r.value == v.term), label=label_of(v.term, props, nested_shape))
            for v in builder.values(
                shape.path,
                form,
                editable,
                stored_of[path],
                computed_of.get(path, set()),
                default_of.get(path, set()),
                builder.inferred_only(shape.path),
                read_only is True,
            )
        )
        fields.append(
            FormField(
                property_shapes=tuple(props),
                path=prefixed_path(shapes_g, path, builder.data),
                multi=None if node is None else len(field_values) > 1,
                default_widget=chosen.default_widget if chosen is not None else None,
                value_dependence=chosen.value_dependence if chosen is not None else "none",
                value_widgets=dict(chosen.value_widgets) if chosen is not None else {},
                path_term=path,
                name=labels.field_label(list(props), shape.path),
                description=labels.description(list(props)),
                alerts=builder.alerts(list(props)),
                order=builder.order_of(props),
                values=field_values,
                value_structure=form,
                required=bool(min_count),
                min_count=min_count,
                max_count=max_count,
                computed=builder.computed_parameters(props),
                editable=editable,
                candidates=candidates,
                candidate_labels={term: label_of(term, props) for term in candidates.values} if candidates is not None else {},
                suggested=tuple(FormChoice(t, label_of(t, props)) for t in builder.suggested(props) if builder.passes(props, t)),
                choices=(tuple(FormChoice(t, label_of(t, props)) for t in members if builder.passes(props, t)) if (members := builder.in_members(props)) is not None else None),
                errors=field_errors,
                secondary=any(_is_true(o) for p in props for o in shapes_g.objects(p, STSH.secondary)),
                group=group,
                group_order=builder.group_order(group) if group is not None else None,
                read_only=read_only,
                nested_form=nested_shape,
                multi_widget=chosen.default_widget if (chosen is not None and builder.is_multi_widget(chosen.default_widget)) else None,
                data_conditions=(chosen.value_dependence != "none" if chosen is not None else False) or builder.depends_on_data(props),
                _context=builder.check_context,
            )
        )

    shown = fields
    items = _layout(builder, shown)
    roles = _roles_of(shapes_g, _fields_of(items))

    # the results no field takes: about the node itself, or about a node the form does not show
    taken = {builder.canonical[f.path_term] for f in shown}
    node_errors = tuple(r for r in at_node if path_key(r.path) not in taken)
    form_errors = tuple(r for r in results if node is None or r.focus != node)
    return FormTemplate(
        node_shape=host,
        role=role,
        focus_node=node,
        items=items,
        notes=tuple(dict.fromkeys([*builder.notes, *labels.notes])),
        node_errors=node_errors,
        label=labels.resource_label(host),
        alerts=builder.alerts([host]),
        languages=labels.languages,
        form_errors=form_errors,
        node_label=labels.value_label(node, [host]) if node is not None else None,
        read_only_graphs=builder.read_only_graphs,
        settings=builder.settings(),
        roles=roles,
        hidden_paths=tuple(hidden_paths),
    )


def _layout(builder: _Builder, shown: list[FormField]) -> tuple:
    """The fields in groups and sequence (SHACL UI, Grouping, Ordering, and Layout Hints): the fields in no group and the top groups are one sequence, each
    group's fields and nested groups another, each by effective order (none last), then by label, then by path or group IRI; a group with no field is left
    out. The secondary fields (``stsh:secondary``) are one collapsed group, last."""
    labels = builder.labels
    primary = [f for f in shown if not f.secondary]
    secondary = [f for f in shown if f.secondary]

    def core(item: Any) -> tuple:
        if isinstance(item, FormField):
            name = text(item.name) if item.name is not None else ""
            return (item.order is None, item.order or 0.0, name.casefold(), name, path_sort_key(builder.canonical.get(item.path_term, item.path_term)))
        label = text(item.label) if item.label is not None else ""
        return (item.order is None, item.order or 0.0, label.casefold(), label, path_sort_key(text(item.group)))

    # the groups that count, and each one's parent
    groups = {f.group for f in primary if f.group is not None}
    universe = set(groups)
    frontier = set(groups)
    while frontier:
        frontier = {p for g in frontier for p in builder.shapes.objects(g, SHUI.parentGroup) if not isinstance(p, Literal)} - universe
        universe |= frontier
    parents = builder.parent_groups(universe)
    children: dict[Any, list[Any]] = {}
    for group, parent in parents.items():
        children.setdefault(parent, []).append(group)

    def build(group: Any) -> FormGroup | None:
        members: list[Any] = [f for f in primary if f.group == group]
        members += [g for g in (build(child) for child in sorted(children.get(group, ()), key=_key)) if g is not None]
        if not members:
            return None
        return FormGroup(
            group=group,
            label=labels.resource_label(group),
            order=builder.group_order(group),
            items=tuple(sorted(members, key=core)),
            description=labels.description([group]),
        )

    top: list[Any] = [f for f in primary if f.group is None]
    top += [g for g in (build(group) for group in sorted(universe, key=_key) if group not in parents) if g is not None]
    items = sorted(top, key=core)
    if secondary:
        items.append(FormGroup(group=None, label=None, order=None, items=tuple(sorted(secondary, key=core)), collapsed=True))
    return tuple(items)


def _adapter_value_structure(plan: Plan, property_shape: Any) -> str:
    from starlayer.shacl.engine.value_structure import value_structure_in

    return value_structure_in(plan, property_shape)
