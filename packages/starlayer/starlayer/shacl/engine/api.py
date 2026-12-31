"""``validate()``: data graph + shapes graph -> ``Outcome``."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

import pyoxigraph as ox

from starlayer._callsite import warn_at_caller
from starlayer.graph.entailment import OWL_DIRECT_REGIME
from starlayer.shacl.engine import (
    components,  # noqa: F401  (registers the constraint components)
)
from starlayer.shacl.engine import report as _report_module  # the clock of the activity's times is ``_report_module._now`` (a test replaces it)
from starlayer.shacl.engine.executor import Context, Result, run
from starlayer.shacl.engine.fidelity import check_lexical_fidelity
from starlayer.shacl.engine.plan import Plan
from starlayer.shacl.engine.report import (
    identity_term,
    collect_report,
    conforms,
    write_report,
)
from starlayer.shacl.engine.terms import (
    StarLayerFidelityWarning,
    engine_view,
    to_engine,
)
from starlayer.shacl.engine.text import MessageMemo
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


DEFAULT_MAX_VALIDATION_DEPTH = 500  # the removed pySHACL-era validator's default


class _Pending:
    """A report graph that is not written yet: ``build`` writes it (and nothing before it needs the shapes or the data graph)."""

    __slots__ = ("build",)

    def __init__(self, build: Any) -> None:
        self.build = build


@dataclass(init=False)
class Outcome:
    """The value returned by ``validate()`` and ``validate_each()``.

    ``report_graph`` is written when it is first read (``validate(build="graph")`` writes it at once): what a caller does with the results
    does not wait for a graph it never reads. The graph is the same either way, and it is written once, so edits to it stay."""

    conforms: bool
    results: list[Result]
    rule_result: Any = None
    data_graph: Any = None  # the caller's data graph with the inferred triples added, when ``inplace=True``
    recursion_revisits: int = 0  # recursive (shape, node) re-entries during the run (diagnostics)
    warnings: tuple[str, ...] = ()  # diagnostics of this run, e.g. the lexical-fidelity warning (``fidelity.py``)
    _report_graph: Any = field(default=None, repr=False)  # the graph, or a ``_Pending`` that writes it
    _graph_hooks: list = field(default_factory=list, repr=False, compare=False)  # what to do to the graph when it is written
    _text_inputs: Any = field(default=None, repr=False, compare=False)  # (shapes, data view, data_graph_iri) for report_text
    _report_text: str | None = field(default=None, repr=False, compare=False)
    provenance: Any = field(default=None, repr=False, compare=False)  # what the activity-centric results graph is written from (names, options, times)

    def __init__(
        self,
        conforms: bool,
        report_graph: Any,
        results: list[Result],
        rule_result: Any = None,
        data_graph: Any = None,
        recursion_revisits: int = 0,
        warnings: tuple[str, ...] = (),
        _text_inputs: Any = None,
        _report_text: str | None = None,
    ) -> None:
        self.conforms = conforms
        self.results = results
        self.rule_result = rule_result
        self.data_graph = data_graph
        self.recursion_revisits = recursion_revisits
        self.warnings = warnings
        self._report_graph = report_graph
        self._graph_hooks = []
        self._text_inputs = _text_inputs
        self._report_text = _report_text
        self.provenance = None

    def write_graph(self) -> Any:
        """Write the report graph now if it is not written yet; the graph."""
        graph = self._report_graph
        if isinstance(graph, _Pending):
            graph = graph.build()
            self._report_graph = graph
            hooks, self._graph_hooks = self._graph_hooks, []
            for hook in hooks:
                hook(graph)
        return graph

    @property
    def report_graph(self) -> Any:
        """The ``sh:ValidationReport`` as a graph, written on first read."""
        return self.write_graph()

    def after_report_graph(self, hook: Any) -> None:
        """``hook(graph)`` once the report graph is written: now, if it already is."""
        if isinstance(self._report_graph, _Pending):
            self._graph_hooks.append(hook)
        else:
            hook(self._report_graph)

    def write_text(self) -> str:
        """Build the report text now if it is not built yet; the text."""
        if self._report_text is None:
            from starlayer.shacl.engine.text import report_text

            shapes, data, data_iri, shapes_iri = self._text_inputs if self._text_inputs is not None else (None, None, None, None)
            self._report_text = report_text(self.results, self.conforms, shapes, data, data_iri, shapes_iri)
        return self._report_text

    @property
    def report_text(self) -> str:
        """The human-readable report (the old ``ValidationReport.report_text`` layout; see ``text.py``), built on first use."""
        return self.write_text()

    @property
    def diagnostics(self) -> Any:
        """``ExecutionDiagnostics`` for this run. The engine never encodes triple terms, so the encode/decode counters are 0;
        ``report_triples`` is the size of the report graph. ``recursion_revisits`` counts recursive re-entries."""
        from starlayer.shacl.results import ExecutionDiagnostics

        return ExecutionDiagnostics(report_triples=len(self.report_graph), recursion_revisits=self.recursion_revisits, inplace_data_triples=len(self.data_graph) if self.data_graph is not None else 0)


def _identity_of(graph: Any) -> Any:
    """A graph's own IRI (``graph.identifier``) when it has a real one."""
    ident = getattr(graph, "identifier", None)
    return ident if isinstance(ident, ox.NamedNode) else None


def _owl_direct_options(settings: Any) -> dict[str, Any]:
    """The OWL-Direct settings (``engine``, ``timeout``) of the run's object when that regime is in effect: they change what is
    derived, and do nothing for any other regime."""
    if OWL_DIRECT_REGIME not in settings.regimes:
        return {}
    return {"engine": settings.engine, "timeout": settings.timeout}


def _iri_or_none(value: Any) -> Any:
    """A graph identity the caller passed (a term of either term model, or an IRI as a ``str``) as an engine term."""
    if value is None or isinstance(value, (ox.NamedNode, ox.Literal)):
        return value
    from starlayer.shacl.engine.report import identity_term

    return identity_term(value)


def _same_graph(a: Any, b: Any) -> bool:
    """Whether two engine views read the same triples: the same object, or two views of one store."""
    if a is b:
        return True
    store = getattr(a, "store", None)
    if store is None or store is not getattr(b, "store", None) or type(a) is not type(b):
        return False
    return all(getattr(a, name, None) == getattr(b, name, None) for name in ("default_union", "identifier"))


def _write_back(view: Any, original: Any) -> None:
    """``inplace=True``: add the triples of ``view`` (the data plus the inferred and entailed triples) that ``original`` lacks."""
    triples = list(view.triples((None, None, None)))
    original = engine_view(original) if isinstance(original, ox.Store) else original
    original.extend([t for t in triples if t not in original])


def validate(
    data_graph: Any,
    shapes_graph: Any = None,
    *,
    conformance_disallows: Any = None,
    rules: bool | None = None,
    entailment: Any = None,
    data_graph_iri: Any = None,
    shapes_graph_iri: Any = None,
    shapes_graph_resource: Any = None,
    specification_graph: Any = None,
    abort_on_first: bool = False,
    max_validation_depth: int | None = DEFAULT_MAX_VALIDATION_DEPTH,
    inplace: bool = False,
    meta_shacl: Any = None,
    imports_resolved: bool = False,
    meta_shapes_extra: Any = (),
    plan: Plan | None = None,
    plan_cache: dict | None = None,
    prebuilt_plan: Plan | None = None,
    subclass_of_in_shapes_graph: bool = False,
    configuration_extra: dict[str, Any] | None = None,
    focus_filter: Any = None,
    build: str | None = None,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> Outcome:
    """Validate ``data_graph`` against ``shapes_graph`` (default: the data graph itself).

    ``rules`` is the one setting every method that reads a data graph follows (``target_nodes``, ``target_shapes``, ``evaluate``,
    ``extract_subgraph``, ``build_form``, ``select_widgets``), so they all see the data this call checks: ``None`` runs the inference rules
    first when the shapes graph declares ``sh:entailment`` (the draft's default); ``True`` always; ``False`` never. Rules never modify
    ``data_graph``; the run is on data plus inferred triples, and the ``RuleResult`` is on ``Outcome.rule_result``. The result is kept
    for the data view and shapes graph as they are (the way the entailed copy is), so a second call does not run the rules again.

    ``entailment`` (a ``StarEntailment``, or a W3C entailment regime IRI such as ``ENTAILMENT.RDFS`` or an iterable of them, which stands for the
    shared default object of that regime set; not a name like ``"rdfs"``) and ``sh:entailment`` declared in the shapes
    graph run the entailment closure first (see ``entailment.py``). Every other setting (the ontology graph, ``engine``, ``timeout``, ``cache``,
    the imports loader and flag) is the object's. The entailed copy is the one the object keeps for the store (shared with every class given
    the same object). An ``ExecutionError`` of kind ``"inconsistent"``, ``"timeout"`` or ``"inference"`` from the reasoner propagates. Neither modifies ``data_graph`` unless ``inplace=True``, which then adds the inferred and entailed triples to it
    (returned as ``Outcome.data_graph``).

    Names and provenance: ``data_graph_iri`` / ``shapes_graph_iri`` name the graphs (each falls back to the graph's own ``identifier`` when that is an IRI).
    ``shapes_graph_resource`` names a ``sh:ShapesGraph`` module of ``shapes_graph`` to validate against; an IRI that is not a module of it is a ``ValueError``,
    so a typo cannot validate against everything. The module's IRI is the shapes graph's name; ``shapes_graph_iri`` is used only when no resource is given. It needs an explicit ``shapes_graph``. The report graph holds the Core ``sh:ValidationReport`` only. The names, the options of
    the run and its start and end times are on ``Outcome.provenance``, from which ``starlayer.shacl.provenance`` writes the activity-centric results graph of the
    Profiling draft (``specification_graph`` lets its ``dcterms:conformsTo`` rule fire as well).

    ``abort_on_first``: stop at the first constraint component that produces a result. ``max_validation_depth``: bound on
    shape nesting; exceeding it raises ``ShapeError`` (the old validator raises too; its default is 500). ``None``
    removes the bound. Recursive shapes: see ``Context.conforms``.

    ``meta_shacl`` and ``meta_shapes_extra`` are the seam for ``shacl.engine.meta`` (see the wiring comment in the body). Three kinds of
    ``owl:imports`` are read, each by its owner (#226): the shapes graph's (the data graph's, when it is its own shapes graph) with ``imports_loader`` when
    ``follow_imports`` is true (``None``: true; with false none is read and nothing is raised), the ontology graph's with the ``entailment`` object's
    ``imports_loader`` and ``follow_imports``, and the data graph's own by the graph (its ``follow_imports`` and ``imports_loader``). No loader
    stands in for another. ``imports_resolved=True`` says the shapes and ontology graphs were resolved
    already (``validate_each``): only the data graph's imports are read.

    ``plan``: a ``Plan`` already built over ``shapes_graph`` (used by ``validate_each`` to parse the shapes once); it
    must belong to the shapes graph actually validated against.

    ``plan_cache``: a dict a caller keeps across calls (the adapter's ``validate_each``); the Plan built over an explicit
    ``shapes_graph`` is stored under ``(id(shapes_graph), shapes_graph_resource)`` and reused by later calls with the same
    shapes graph object (the caller must keep that object alive and unchanged).

    ``prebuilt_plan``: a (compiled) ``Plan`` the caller built over its own shapes graph, before imports and module selection. Unlike
    ``plan`` it is checked: it is used only when the shapes graph validated against is that graph (the same graph or a view of the
    same store), so a loader that adds triples, or ``shapes_graph_resource``, makes the run build its own Plan.

    ``subclass_of_in_shapes_graph`` (SHACL 1.2 Core, "Graph for rdfs:subClassOf Triples"): wherever a node is decided to be a SHACL
    instance of a class (``sh:class``, ``sh:targetClass``, implicit class targets, ``sh:rootClass``, ``shnex:instancesOf``, and the
    rules' targets), ``rdfs:subClassOf`` is read from the shapes graph as well as the data graph; ``rdf:type`` only from the data
    graph. No graph is built or changed: ``Context.superclasses_of`` / ``subclasses_of`` ask both.

    ``focus_filter``: a set of nodes; only results whose shape was reached at one of them are produced (the scoped meta check;
    see ``run``). Targets are resolved over the whole graph first.

    ``build``: what to write in this call. ``None`` (the default) writes nothing but the results: the report graph is written when
    ``Outcome.report_graph`` is first read, and the text when ``report_text`` is. ``"graph"`` writes the report graph now, ``"text"``
    the graph and the text (the text's provenance lines come from the graph). A caller that knows it will read the graph asks for it
    here; the graph is the same either way. What the report holds (the triples, the messages, the closures of the nodes it names, the
    prefixes) is collected in this call whichever is asked for, so a graph written later does not read the shapes or the data graph.

    Not offered: the old validator's ``decode_report`` (it undoes the triple-term encoding it applies for pySHACL; this
    engine handles triple terms natively and never encodes, so there is nothing to decode) and ``iterate_rules``.
    """
    if build not in (None, "graph", "text"):
        raise ValueError(f"build must be None, 'graph' or 'text', not {build!r}")
    from starlayer.graph.entailment import star_entailment
    from starlayer.graph.followed import follows
    from starlayer.shacl.engine.entailment import (
        resolve_data_view,
        resolve_run_imports,
        rules_step,
    )

    cache_key = (id(shapes_graph), shapes_graph_resource) if plan_cache is not None and shapes_graph is not None else None
    if plan is None and cache_key is not None:
        plan = plan_cache.get(cache_key)
    # the term-model boundary: the inputs are StarGraphs (an rdflib graph is a TypeError); engine terms inside
    original_data = data_graph
    data_graph = engine_view(data_graph, "data graph", data=True)
    shapes = engine_view(shapes_graph, "shapes graph")
    settings = star_entailment.resolve(entailment)  # the regimes, the ontology graph, the engine and the imports settings of this run
    # ``owl:imports`` of the data graph, the shapes graph (the data graph when there is no shapes graph) and the ontology graph are read
    # from their owners (``imports.resolve_inputs``, the rule of ``starlayer.graph.imports``) or the call raises; an owner with ``follow_imports``
    # false contributes none. ``meta_shacl`` truthy runs the SHACL-SHACL preflight on the shapes graph.
    shapes_identity = _identity_of(shapes) if shapes is not None else None  # before imports make it a new anonymous graph
    shapes_follow = True if follow_imports is None else bool(follow_imports)

    if not imports_resolved:  # else the shapes, ontology and data graph's imports were resolved by the caller
        shapes = resolve_run_imports(data_graph, shapes, settings, imports_loader=imports_loader, follow_imports=shapes_follow)
    if meta_shacl:
        try:
            from starlayer.shacl.engine.meta import meta_validate
        except ImportError:
            pass
        else:
            meta_validate(
                shapes if shapes is not None else data_graph, meta_shacl=meta_shacl, meta_shapes_extra=meta_shapes_extra,
                imports_loader=imports_loader, follow_imports=shapes_follow,
            ).raise_if_invalid()

    data_graph_iri, shapes_graph_iri = _iri_or_none(data_graph_iri), _iri_or_none(shapes_graph_iri)
    started_at = _report_module._now()  # (when validate began; written only if an activity is)
    if data_graph_iri is None:
        data_graph_iri = _identity_of(data_graph)
    if shapes_graph_resource is not None:
        from starlayer.shacl.engine.modules import resolve_shapes_resource

        shapes, shapes_graph_iri = resolve_shapes_resource(shapes, shapes_graph_resource)  # the module's IRI names the shapes graph
    elif shapes_graph_iri is None:
        shapes_graph_iri = shapes_identity
    if shapes is None:
        shapes = data_graph
    conformance_disallows = to_engine(conformance_disallows)
    data_graph = resolve_data_view(data_graph, shapes, entailment=settings)
    rule_result = rules_step(data_graph, shapes, rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    if rule_result is not None:
        data_graph = rule_result.view
    stats: dict = {}
    if plan is None and prebuilt_plan is not None and _same_graph(prebuilt_plan.shapes_graph, shapes):
        plan = prebuilt_plan
    if plan is None:
        plan = Plan(shapes_graph=shapes)
        if cache_key is not None:
            plan_cache[cache_key] = plan
    plan.check_declared_parameters()  # (once per plan: an ill-formed parameter value of a declared component is a ShapeError, issue 194)
    results = run(
        plan,
        data_graph,
        abort_on_first=abort_on_first,
        max_validation_depth=max_validation_depth,
        stats=stats,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        focus_filter=focus_filter,
    )
    run_warnings: list[str] = []
    fidelity = check_lexical_fidelity(plan, data_graph)
    if fidelity is not None:
        run_warnings.append(fidelity)
        warn_at_caller(fidelity, StarLayerFidelityWarning)
    messages = MessageMemo()
    content = collect_report(results, shapes, data_graph, conformance_disallows, messages_for=lambda r: messages(r, shapes, data_graph))
    provenance = {
        "data_graph_iri": identity_term(data_graph_iri) if data_graph_iri is not None else None,
        "shapes_graph_iri": identity_term(shapes_graph_iri) if shapes_graph_iri is not None else None,
        "started_at": started_at,
        "ended_at": _report_module._now(),
        "configuration": {
            "abortOnFirst": abort_on_first,
            "maxValidationDepth": max_validation_depth,
            "rules": rules,
            "entailment": [ox.NamedNode(r) for r in sorted(settings.regimes)] or None,
            "conformanceDisallows": conformance_disallows,
            "inplace": inplace,
            "subclassOfInShapesGraph": subclass_of_in_shapes_graph,
            "followImports": shapes_follow,
            **({"followDataImports": True} if follows(original_data) else {}),
            "metaShacl": bool(meta_shacl),
            **_owl_direct_options(settings),
            **(configuration_extra or {}),
        },
        "specification_graph": specification_graph,
    }

    def write_graph() -> Any:
        return write_report(content)

    if inplace and data_graph is not original_data:
        _write_back(data_graph, original_data)
    outcome = Outcome(
        conforms=conforms(results, conformance_disallows),
        report_graph=_Pending(write_graph),
        results=results,
        rule_result=rule_result,
        warnings=tuple(run_warnings),
        data_graph=original_data if inplace else None,
        recursion_revisits=stats.get("recursion_revisits", 0),
        _text_inputs=(shapes, data_graph, data_graph_iri, shapes_graph_iri),
    )
    outcome.provenance = provenance
    if build is not None:  # what the caller said it will read is written now
        outcome.write_graph()
        if build == "text":
            outcome.write_text()
    return outcome


def validate_each(
    data_graphs: Iterable[Any],
    shapes_graph: Any = None,
    **kwargs: Any,
) -> dict[int, Outcome]:
    """Validate each of ``data_graphs`` independently against the same shapes graph; returns ``{index: Outcome}``.

    ``kwargs`` are those of :func:`validate`. With an explicit ``shapes_graph`` the imports, the meta-SHACL preflight, the
    ``shapes_graph_resource`` selection and the shape parsing happen once and are shared by every graph. Without one, each
    data graph doubles as its own shapes graph, as in :func:`validate`.
    """
    graphs = list(data_graphs)
    if shapes_graph is None or not graphs:
        return {i: validate(g, None, **kwargs) for i, g in enumerate(graphs)}
    from starlayer.graph.entailment import star_entailment

    shapes = engine_view(shapes_graph, "shapes graph")  # converted once for the whole batch
    settings = star_entailment.resolve(kwargs.get("entailment"))
    shapes_iri = kwargs.pop("shapes_graph_iri", None)
    shapes_identity = _identity_of(shapes)
    meta_shacl, extra = kwargs.pop("meta_shacl", None), kwargs.pop("meta_shapes_extra", ())
    resource = kwargs.pop("shapes_graph_resource", None)
    from starlayer.graph.imports import ImportProblems
    from starlayer.graph.imports import ontology_imports
    from starlayer.shacl.engine.entailment import ontology_graph
    from starlayer.shacl.engine.imports import resolve_imports

    shapes_loader, shapes_follow = kwargs.get("imports_loader"), kwargs.get("follow_imports")
    shapes_follow = True if shapes_follow is None else bool(shapes_follow)
    problems = ImportProblems()  # the shapes graph's and the ontology graph's imports: resolved or raising once, for the batch
    shapes = resolve_imports(shapes, shapes_loader, shapes_follow, collect=problems)
    ont_graph = ontology_graph(settings)
    if ont_graph is not None:
        ontology_imports(engine_view(ont_graph, "ontology graph"), settings.imports_loader, follow=settings.follow_imports, collect=problems)
    problems.raise_if_any()
    kwargs["imports_resolved"] = True  # the shapes and ontology graphs are resolved here, not again per item (each data graph reads its own)
    if meta_shacl:
        from starlayer.shacl.engine.meta import meta_validate

        meta_validate(shapes, meta_shacl=meta_shacl, meta_shapes_extra=extra, imports_loader=shapes_loader, follow_imports=shapes_follow).raise_if_invalid()
    if resource is not None:
        from starlayer.shacl.engine.modules import resolve_shapes_resource

        shapes, resolved = resolve_shapes_resource(shapes, resource)
        shapes_iri = resolved
    elif shapes_iri is None:
        shapes_iri = shapes_identity
    shared = Plan(shapes_graph=shapes)
    return {
        i: validate(g, shapes, shapes_graph_iri=shapes_iri, plan=shared, **kwargs)
        for i, g in enumerate(graphs)
    }


def target_nodes(
    data_graph: Any,
    shapes_graph: Any,
    shape: Any,
    *,
    entailment: Any = None,
    rules: bool | None = None,
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> list:
    """The focus nodes ``shape`` targets in ``data_graph`` (the nodes ``validate`` reports on for that shape), in target
    order and without duplicates, as engine (pyoxigraph) terms. ``shapes_graph=None`` reads the shapes from ``data_graph``. The entailment of ``entailment`` (a
    ``StarEntailment``, or a regime or iterable of them) and of the shapes graph's own ``sh:entailment`` is applied first, over the data and the
    object's ontology graph, without changing either; ``rules`` is the setting of :func:`validate`, so the nodes are those it reports on.
    ``subclass_of_in_shapes_graph`` reads ``rdfs:subClassOf`` for ``sh:targetClass`` (and implicit class targets) from the shapes graph too.
    The ``owl:imports`` of the data, shapes and ontology graphs are resolved as for :func:`validate` (``imports_loader`` and ``follow_imports``
    are those of the shapes graph's imports)."""
    from starlayer.graph.entailment import star_entailment
    from starlayer.shacl.engine.entailment import resolve_data_view, resolve_run_imports, rules_step

    data_graph = engine_view(data_graph, "data graph", data=True)
    settings = star_entailment.resolve(entailment)
    shapes = resolve_run_imports(data_graph, shapes_graph, settings, imports_loader=imports_loader, follow_imports=follow_imports)
    shapes = shapes if shapes is not None else data_graph
    data = resolve_data_view(data_graph, shapes, entailment=settings)
    ruled = rules_step(data, shapes, rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    data = data if ruled is None else ruled.view
    plan = Plan(shapes_graph=shapes)
    context = Context(data=data, plan=plan, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    return list(context.shape_focus(plan.shape(to_engine(shape))))


def target_shapes(
    data_graph: Any,
    shapes_graph: Any,
    node: Any,
    *,
    entailment: Any = None,
    rules: bool | None = None,
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> list:
    """The shapes that target ``node`` in ``data_graph``: the shapes ``validate`` checks the node against, the reverse of
    :func:`target_nodes`. A deactivated shape is left out. In shapes graph order (the order of ``Plan.all_shape_nodes``), as engine
    (pyoxigraph) terms. ``shapes_graph=None`` reads the shapes from ``data_graph``; the options are those of :func:`target_nodes`."""
    from starlayer.graph.entailment import star_entailment
    from starlayer.shacl.engine.entailment import resolve_data_view, resolve_run_imports, rules_step

    data_graph = engine_view(data_graph, "data graph", data=True)
    settings = star_entailment.resolve(entailment)
    shapes = resolve_run_imports(data_graph, shapes_graph, settings, imports_loader=imports_loader, follow_imports=follow_imports)
    shapes = shapes if shapes is not None else data_graph
    data = resolve_data_view(data_graph, shapes, entailment=settings)
    ruled = rules_step(data, shapes, rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    data = data if ruled is None else ruled.view
    plan = Plan(shapes_graph=shapes)
    context = Context(data=data, plan=plan, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    wanted = to_engine(node)
    found = []
    for shape_node in plan.all_shape_nodes():
        shape = plan.shape(shape_node)
        if not shape.deactivated and wanted in context.shape_focus(shape):
            found.append(shape_node)
    return found
