"""``StarForm.save()`` and ``changes()``: what the front end changed in ``star_form.data``, checked and written back (SHACL UI guide 05.07.3.4).

The front end edits the data of one node (``StarFormDataField.add_value`` and friends, or it hands back the JSON of the data to ``save(data=...)``). Nothing
reaches the data graph until ``save()``, which does these steps and stops at the first that fails:

1. **Works out the change**: the values of each field now, against the stored values ``load_data`` read, give the triples to delete and to insert, for the node and for the
   nodes of its nested forms. A value that is not editable, and a field that is not, cannot be changed (``ValueError``). Removing a value that is a blank node takes the node's
   own triples with it; removing an IRI value takes only the link.
2. **Checks the change** as ``check`` says, on a ``PendingView`` of what the form reads: the stored data plus the inferred triples the form was built with (as ``load_data`` and
   ``search`` read them, so a value valid only through entailment or a rule passes). The view is the data as it would be, never copied or written, and nothing inferred is ever written: ``"node"`` validates the focus node and the nodes of its
   nested forms against every shape that targets them and the form's own shape; ``"graph"`` validates the whole graph; ``"none"`` checks nothing. The change is refused only for
   a result it adds, one that the same check of the data as it is did not have and that blocks conformance (``conformance_disallows`` of the processor).
3. **Checks that nothing moved**: every triple to delete is still in the data (``ExecutionError`` kind ``"conflict"``).
4. **Writes** the deletes and the inserts, in the write graph (the call's ``write_graph``, else the default graph), taking each deleted triple out of the editable graph that holds
   it, never out of a read-only graph. A failure puts back what was already done.
5. **Updates the form**: ``data`` now shows what was saved and counts as unchanged, and the kept search results are dropped.
"""

from __future__ import annotations

from starlayer.help import has_help

import json
from dataclasses import dataclass
from typing import Any

import pyoxigraph as ox

from starlayer.errors import ExecutionError
from starlayer.graph.qnames import JsonTerms, graph_blank_labels, iris_option
from starlayer.shacl.engine.paths import canonical_path_text, parse_path
from starlayer.shacl.engine.pending import PendingView, stored_form
from starlayer.shacl.engine.plan import SH
from starlayer.shacl.engine.terms import text

CHECKS = ("node", "graph", "none")
Triple = tuple[Any, Any, Any]


@has_help
@dataclass(frozen=True)
class SaveResult:
    """What ``StarForm.save()`` (and ``changes()``, which writes nothing) did: ``saved`` (the change was written), ``ok`` (the check allowed it), ``report`` (the validation report
    of the check, None for ``check="none"``), and the triples ``deleted`` and ``inserted``, as ``(subject, predicate, object)`` terms."""

    saved: bool
    ok: bool
    report: Any
    deleted: tuple[Triple, ...]
    inserted: tuple[Triple, ...]
    check: str = "node"

    def to_dict(self) -> dict[str, Any]:
        """Everything above as plain Python values: whole IRIs and typed literals, the triples as ``[subject, predicate, object]`` and the
        ``report`` as ``ValidationReport.to_dict`` writes it (``None`` for ``check="none"``). ``to_json(typed=True, iris="full")`` writes the same."""
        return self._dict("full", False, True)

    def _dict(self, iris: str, prefix_map: bool, typed: bool) -> dict[str, Any]:
        full, with_map = iris_option(iris, prefix_map)
        graph = getattr(self.report, "report_graph", None)
        terms = JsonTerms(getattr(graph, "prefixes", None), typed, full, graph_blank_labels(graph))
        out: dict[str, Any] = {
            "saved": self.saved,
            "ok": self.ok,
            "check": self.check,
            "deleted": [[terms(t) for t in triple] for triple in self.deleted],
            "inserted": [[terms(t) for t in triple] for triple in self.inserted],
            "report": None if self.report is None else self.report._dict("full" if full else "short", False, typed),
        }
        return {"prefixes": terms.mapping(), **out} if with_map else out

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The result as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefix_map=True`` adds the prefix
        map, and ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns."""
        return json.dumps(self._dict(iris, prefix_map, typed), indent=indent, ensure_ascii=False)


# ---------------------------------------------------------------------------------------------------------------------
# step 1: the change


@dataclass
class _Plan:
    inserted: list[Triple]
    deleted: list[Triple]
    nodes: list[tuple[Any, Any]]  # (focus node, the node shape of its form) for the node and each nested form


def gather(form: Any) -> _Plan:
    """The triples to delete and to insert for every difference between the data and what ``load_data`` read, and the nodes involved."""
    if form.data is None:
        raise ValueError("there is no data to save: call load_data() first")
    plan = _Plan([], [], [])
    _gather(form, form.data, plan)
    seen: set = set()
    plan.inserted = [t for t in plan.inserted if not (t in seen or seen.add(t))]
    seen = set()
    plan.deleted = [t for t in plan.deleted if not (t in seen or seen.add(t))]
    return plan


def _gather(form: Any, data: Any, plan: _Plan) -> None:
    from starlayer.shacl.form import StarFormData, _simple_predicate

    setup = form._setup
    plan.nodes.append((data.focus_node, data.shape))
    base = setup.data
    for entry in data.fields:
        loaded = entry._loaded
        current = {v.term: v for v in entry.values if v.source == "stored"}
        added = [t for t in current if t not in loaded]
        removed = [t for t in loaded if t not in current]
        if added or removed:
            name = entry.path
            if entry.read_only or entry._field is None or not entry._field.editable:
                raise ValueError(f"the field {name} cannot be edited: its values were changed")
            simple = _simple_predicate(parse_path(setup.shapes, entry.path_term))
            if simple is None:
                raise ValueError(f"the field {name} has a path that cannot be edited")
            predicate, inverse = simple
            for term in removed:
                if not loaded[term].editable:
                    raise ValueError(f"the value {text(term)} of {name} cannot be changed ({loaded[term].reason})")
                plan.deleted.append(_triple(data.focus_node, predicate, inverse, term))
                if isinstance(term, ox.BlankNode):
                    plan.deleted.extend(_blank_closure(base, term))
            for term in added:
                plan.inserted.append(_triple(data.focus_node, predicate, inverse, stored_form(term)))
        for value in entry.values:
            if isinstance(value.form_data, StarFormData):
                _gather(form, value.form_data, plan)


def _triple(focus: Any, predicate: Any, inverse: bool, value: Any) -> Triple:
    if inverse:
        if isinstance(value, ox.Literal):
            raise ValueError("a literal cannot be the value of an inverse path: it would be the subject of the triple")
        return (value, predicate, focus)
    return (focus, predicate, value)


def _blank_closure(base: Any, node: Any) -> list[Triple]:
    """The triples whose subject is the blank node, and those of the blank nodes they reach: a blank node value belongs to its parent and goes with it."""
    out: list[Triple] = []
    queue, seen = [node], {node}
    while queue:
        current = queue.pop()
        for triple in base.triples((current, None, None)):
            out.append(triple)
            if isinstance(triple[2], ox.BlankNode) and triple[2] not in seen:
                seen.add(triple[2])
                queue.append(triple[2])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# step 2: the check


def _key(result: Any) -> tuple:
    return (result.focus, canonical_path_text(result.path) if result.path is not None else None, result.value if result.has_value else None, result.component, result.shape, result.severity)


def read_data(form: Any) -> Any:
    """The data the check reads as it is: the stored data with the form's inferred triples laid over it (an overlay, not a copy), so the check agrees with what ``load_data``,
    ``search`` and ``StarFormDataField.validate`` accept; the stored data alone when the form has no inferred triples."""
    from starlayer.shacl.engine.rules import InferredView

    setup = form._setup
    if setup.inferred is None:
        return setup.data
    view = InferredView(setup.data)
    for triple in setup.inferred.triples((None, None, None)):
        view.add(triple)
    return view if view.inferred_count() else setup.data


def _node_results(form: Any, view: Any, nodes: list[tuple[Any, Any]]) -> list:
    """The results of the focus nodes of the change against every shape that targets them and the node shape of their form, in ``view``."""
    from starlayer.shacl.engine import api
    from starlayer.shacl.engine.executor import Context, validate_shape_at
    from starlayer.shacl.engine.plan import Plan

    setup = form._setup
    plan = Plan(shacl_graph=setup.shapes)
    ctx = Context(data=view, plan=plan, subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph)
    results: list = []
    for node, shape in nodes:
        targeting = api.target_shapes(view, setup.shapes, node, subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph)
        for shape_node in dict.fromkeys([*targeting, shape]):
            results.extend(validate_shape_at(ctx, plan.shape(shape_node), node))
    return list({_key(r): r for r in results}.values())


def _graph_results(form: Any, view: Any) -> list:
    from starlayer.shacl.engine import api

    setup = form._setup
    return list(api.validate(view, setup.shapes, conformance_disallows=setup.floor, subclass_of_in_shapes_graph=setup.subclass_of_in_shapes_graph).results)


def run_check(form: Any, level: str, plan: _Plan) -> tuple[bool, Any]:
    """``(ok, report)`` of the change at ``level``: ok when it adds no result that blocks conformance."""
    if level == "none":
        return True, None
    from starlayer.shacl.engine.report import build_report, conforms
    from starlayer.shacl.engine.text import result_messages
    from starlayer.shacl.results import ValidationReport

    setup = form._setup
    current = read_data(form)
    view = PendingView(current, plan.inserted, plan.deleted)
    if level == "node":
        before, after = _node_results(form, current, plan.nodes), _node_results(form, view, plan.nodes)
    else:
        before, after = _graph_results(form, current), _graph_results(form, view)
    known = {_key(r) for r in before}
    added = [r for r in after if _key(r) not in known]
    ok = conforms(added, setup.floor)
    graph = build_report(after, setup.shapes, view, setup.floor, messages_for=lambda r: result_messages(r, setup.shapes, view))
    report = ValidationReport(conforms(after, setup.floor), graph, lambda: "\n".join(text(m) for r in after for m in r.messages))
    return ok, report


# ---------------------------------------------------------------------------------------------------------------------
# steps 3 and 4: nothing moved, and the write


def check_unmoved(form: Any, plan: _Plan) -> None:
    base = form._setup.data
    gone = [t for t in plan.deleted if t not in base]
    if gone:
        names = ", ".join(" ".join(text(x) for x in t) for t in gone[:3])
        raise ExecutionError(f"the data changed since the form was loaded: {len(gone)} triple(s) to delete are gone ({names})", kind="conflict", context="StarForm.save")


def write(form: Any, plan: _Plan) -> None:
    """Take the deleted triples out and put the inserted ones in; a failure puts back what was done."""
    from starlayer.graph import StarDataset

    setup = form._setup
    data = setup.data
    read_only = set(form._assembly.read_only_graphs)
    if isinstance(data, StarDataset):
        graphs = [(None, data.default_graph)] + [(name, data.graph(name)) for name in data.graph_names()]
        target = data.graph(setup.write_graph) if setup.write_graph is not None else data.default_graph
    else:
        graphs = [(None, data)]
        target = data
    removed: list[tuple[Any, Triple]] = []
    added: list[tuple[Any, Triple]] = []
    try:
        for triple in plan.deleted:
            holders = [(name, graph) for name, graph in graphs if name not in read_only and next(iter(graph.triples(triple)), None) is not None]
            if not holders:
                raise ExecutionError("a triple to delete is held only by a read-only graph or is gone: " + " ".join(text(x) for x in triple), kind="conflict", context="StarForm.save")
            for name, graph in holders:
                graph.remove(triple)
                removed.append((graph, triple))
        for triple in plan.inserted:
            if next(iter(target.triples(triple)), None) is None:
                target.add(triple)
                added.append((target, triple))
    except BaseException:
        for graph, triple in reversed(added):
            graph.remove(triple)
        for graph, triple in reversed(removed):
            graph.add(triple)
        raise


# ---------------------------------------------------------------------------------------------------------------------
# the front end's side: terms from Python values and from the JSON of the data


def coerce(entry: Any, value: Any, language: str | None = None) -> Any:
    """A term for ``value`` in the field ``entry``: a term as it is; a Python number, boolean or text as a literal of the field's ``sh:datatype`` (else of its own type, text as a plain string);
    text as an IRI when the field only takes nodes (``sh:nodeKind`` of IRIs, ``sh:class`` or ``sh:node`` and no datatype), a prefixed name expanded with the prefixes of the graphs."""
    from starlayer.shacl.form import _as_term

    if isinstance(value, (ox.NamedNode, ox.BlankNode, ox.Literal)):
        return value
    field = entry._field
    context = field._context
    shapes = context.shapes
    props = list(field.property_shapes)
    datatypes = [d for p in props for d in shapes.objects(p, SH.datatype) if isinstance(d, ox.NamedNode)]
    kinds = {k.value.rsplit("#", 1)[-1] for p in props for k in shapes.objects(p, SH.nodeKind) if isinstance(k, ox.NamedNode)}
    nodes_only = (kinds and kinds <= {"IRI", "BlankNode", "BlankNodeOrIRI"}) or (not datatypes and not kinds and any(True for p in props for _ in (*shapes.objects(p, SH["class"]), *shapes.objects(p, SH.node))))
    xsd = "http://www.w3.org/2001/XMLSchema#"
    if isinstance(value, bool):
        return ox.Literal("true" if value else "false", datatype=ox.NamedNode(xsd + "boolean"))
    if isinstance(value, int):
        return ox.Literal(str(value), datatype=ox.NamedNode(xsd + "integer"))
    if isinstance(value, float):
        return ox.Literal(repr(value), datatype=ox.NamedNode(xsd + "double"))
    if not isinstance(value, str):
        raise ValueError(f"cannot make a value of {value!r}: give a term, a number, a boolean or text")
    if language:
        return ox.Literal(value, language=language)
    if nodes_only:
        return _as_term(value, shapes, context.data)
    if datatypes and datatypes[0].value != xsd + "langString":
        return ox.Literal(value, datatype=datatypes[0])
    return ox.Literal(value)


def apply_json(form: Any, given: Any) -> None:
    """Make ``form.data`` what the JSON of the data (``StarFormData.to_json()``, edited by the front end) says: each field takes the values listed, a value whose text is unchanged keeps
    its term, a new one is made with :func:`coerce` (the entry's ``language`` makes a language-tagged literal)."""
    obj = json.loads(given) if isinstance(given, (str, bytes)) else given
    if not isinstance(obj, dict) or "fields" not in obj:
        raise ValueError("the data must be the JSON object of StarFormData, with a \"fields\" list")
    if form.data is None:
        raise ValueError("there is no data to change: call load_data() first")
    _apply(form, form.data, obj)


def _apply(form: Any, data: Any, obj: dict) -> None:
    from starlayer.shacl.form import StarFormData, _term_text

    words = data._words
    for item in obj.get("fields", ()):
        entry = data.field(item["path"])
        if entry is None:
            raise ValueError("the data names a field the form does not have for this node: " + repr(item.get("path")))
        by_text = {_term_text(words, v.term): v for v in entry.values}
        new: list = []
        for given in item.get("values", ()):
            shown = given["value"]
            same = by_text.get(shown)
            if same is not None and (given.get("language") or None) == (getattr(same.term, "language", None) or None):
                new.append(same.term)
            else:
                new.append(coerce(entry, shown, given.get("language")))
            nested = given.get("form_data")
            if isinstance(nested, dict) and same is not None and isinstance(same.form_data, StarFormData):
                _apply(form, same.form_data, nested)
        if [v.term for v in entry.values if v.source == "stored"] != new:
            entry.set_values(new)
