"""The public SHACL API: ``validate``, ``validate_each``, ``apply_shacl_rules``, ``evaluate`` and ``StarShacl``.

Each call normalises its graphs and hands them to the native SHACL 1.2 engine (``starlayer.shacl.engine``) through
``starlayer.shacl._adapter``. ``StarShacl`` binds a shapes graph (and optionally an ontology, a data graph, a scoring
graph and an entailment regime) once and offers the same operations as methods.
"""

from __future__ import annotations

from starlayer import help_examples as _examples
from starlayer.help import documented, has_help

import sys
from collections.abc import Callable, Iterable, Mapping
from typing import Any

import pyoxigraph as ox

from starlayer import last_operation as _lo
from starlayer.errors import ExecutionError, ShapeError, reraise_unless
from starlayer.graph.entailment import star_entailment
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.graph.show import plain, showable
from starlayer.shacl import _adapter
from starlayer.shacl.candidates import Candidates
from starlayer.shacl.engine.rules import DEFAULT_MAX_ITERATIONS, DEFAULT_MAX_TRIPLES
from starlayer.shacl.engine.terms import RDF, SH, BlankNode, n3
from starlayer.shacl.form import StarForm
from starlayer.shacl.normalization import normalize_to_starlayer_graph
from starlayer.shacl.report_results import TargetNodes, TargetShapes
from starlayer.shacl.results import ValidationReport
from starlayer.shacl.ui.widget_selection import EVERY_WIDGET, WidgetSelection
from starlayer.shacl.value_check import ValueCheck
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader
    from starlayer.sparql.check import Check



@documented(see="05.01")
def validate(
    *,
    data_graph: Any,
    shacl_graph: Any | None = None,
    meta_shapes_extra: Iterable[Any] = (),
    data_graph_iri: Any | None = None,
    shapes_graph_resource: Any | None = None,
    shapes_graph_iri: Any | None = None,
    specification_graph: Any | None = None,
    provenance: bool = False,
    **kwargs: Any,
) -> ValidationReport:
    """Validates ``data_graph`` against ``shacl_graph`` per SHACL 1.2 and returns a ``ValidationReport``. Every argument is a keyword, so the data graph and the shapes graph
    cannot be swapped or passed by position: ``validate(data_graph=data, shacl_graph=shapes)``; a positional argument is a ``TypeError``.

    Args:
        data_graph: The RDF data to validate: a ``StarGraph`` / ``StarDataset`` (used as it is) or a
            ``pyoxigraph.Store``. It is never changed. A dataset is read as ONE graph, the way it says: by its ``default_union`` (the union
            of all its graphs, the default, or its default graph only); a dataset given as ``shacl_graph`` or ``ont_graph`` is still its union.
        shacl_graph: The shapes graph. ``None`` reads the shapes from ``data_graph`` itself.
        meta_shapes_extra: Extra graphs for the shapes-about-shapes check when ``meta_shacl=True``.
        data_graph_iri, shapes_graph_iri: Recorded as ``sh:usedDataGraph`` / ``sh:usedShapesGraph`` on the ``sh:ShaclActivity`` that generated the report; each defaults
            to the graph's own identifier when that is an IRI; ``shapes_graph_iri`` is ignored when ``shapes_graph_resource`` is given.
        shapes_graph_resource: Validate against a named ``sh:ShapesGraph`` module of ``shacl_graph``; an IRI that is not
            a module of it is a ``ValueError``, so a typo cannot validate against everything. The module's IRI names the shapes graph (``sh:usedShapesGraph``),
            ahead of ``shapes_graph_iri``.
        specification_graph: Lets Profiling derive ``dcterms:conformsTo`` from the derived ``sh:conformsToShapesGraph``.
        provenance: ``True`` also records what this validation did, apart from the report: ``report.provenance`` is then a ``ProvenanceReport`` (the graphs it used, the agent, the
            options in effect, the start and end times, and the activity-centric results graph of the Profiling draft). The report graph is the Core ``sh:ValidationReport`` either way.
        **kwargs: Option overrides (a ``StarShacl``'s ``allow_warnings`` / ``allow_infos`` can also be bound at construction and
            are overridden by the same keyword here): ``entailment``, ``meta_shacl``, ``rules`` (None: run rules when the shapes
            declare ``sh:entailment``; True: always; False: never; ``advanced`` is deprecated for it), ``allow_warnings``, ``allow_infos``,
            ``abort_on_first`` and ``subclass_of_in_shapes_graph`` (default ``False``: SHACL 1.2 Core's
            optional parameter; ``True`` reads ``rdfs:subClassOf`` for ``sh:class``, ``sh:targetClass``, implicit class targets,
            ``sh:rootClass`` and ``shnex:instancesOf`` from the shapes graph as well as the data graph, ``rdf:type`` from the data graph
            only), ``imports_loader`` and ``follow_imports`` (the shapes graph's ``owl:imports``, below). An unknown option is a ``TypeError``; ``engine``, ``timeout`` and ``ont_graph``
            are unknown here, since they are settings of the ``entailment`` object.

            ``entailment`` is a ``starlayer.graph.StarEntailment``, or a regime IRI such as ``ENTAILMENT.RDFS`` or an iterable of them (the shared
            default object of that regime set). The object holds the regimes, the ontology graph (its triples, and those of the ontologies it imports, are part of the
            graph validated, as if merged into ``data_graph`` by hand: a constraint a triple only the ontology holds satisfies passes, and an
            ontology node can be targeted and validated; ``data_graph`` itself is not changed), the ``engine`` (``"hermit"`` or ``"rustdl"``) and
            ``timeout`` of the ``OWL-Direct`` regime and the ``imports_loader`` and
            ``follow_imports`` (``True`` by default) that govern the ``owl:imports`` of the ONTOLOGY graph only (see ``StarEntailment``).

            There are three owners of imports, each with its own switch and its own loader (the loader is called with the IRI as a ``NamedNode`` and,
            when it declares ``kind``, ``kind="graph"``), and no loader stands in for another. The SHAPES graph's imports (the data graph's, when
            ``shacl_graph`` is ``None``) are followed when the ``follow_imports`` keyword of this call is true (``None``: true; SHACL asks a processor to
            follow them) with its ``imports_loader`` keyword, and not read, with nothing raised, when it is false; the same pair reads the imports of the
            ``meta_shapes_extra`` graphs of the call. The ontology graph's are the
            ``entailment`` object's. The DATA graph's imports are its own: they are part of the graph validated when ``data_graph.follow_imports``
            is true (read with the data graph's own ``imports_loader``) and are not read, with or without a regime, otherwise.
            Every import read is resolved before the run starts, and every one must end up a subject of the
            graph, or the call raises one error that lists them all: ``ExecutionError`` kind ``"import"`` (``error.unresolved`` lists the IRIs):
            no loader, a loader that returns ``None`` or a graph without the IRI, and a loader that raises (wrapped) are all that error. An import
            of an ontology StarLayer has built in (``sh:``, SHACL UI, SHACL-SHACL, SKOS) needs no loader; an ``owl:imports`` object that is not an IRI is a
            ``ShapeError``. The shapes graph and ontology graph are extended with what they import. The entailed copy is the one the object keeps for the store, shared with every
            call and class given that object. The ``sh:entailment`` of the shapes graph adds its regimes for the run alone and never changes the object.

    Returns:
        A ``ValidationReport``: ``conforms``, ``report_graph`` (an ``StarGraph``), ``report_text`` and ``diagnostics``. The report graph and the
        text are written when first read.
    """
    return _adapter.validate(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        entailment=kwargs.get("entailment"),
        options=kwargs,
        meta_shapes_extra=meta_shapes_extra,
        data_graph_iri=data_graph_iri,
        shapes_graph_iri=shapes_graph_iri,
        shapes_graph_resource=shapes_graph_resource,
        specification_graph=specification_graph,
        provenance=provenance,
    )


def _each_items(dataset: Any) -> list[tuple[Any, Any]]:
    """The ``(key, graph)`` pairs ``validate_each`` validates: the dataset's graphs, ``None`` for a default graph that holds triples,
    then the named graphs by name. Only a dataset (a ``pyoxigraph.Store`` is wrapped as one) is taken: a list or mapping of graphs
    has no one place to say what the graphs are called, so it is a ``TypeError`` that shows how to build the dataset."""
    from starlayer.graph import StarDataset
    from starlayer.graph.inputs import as_oxigraph

    if not isinstance(dataset, StarDataset):
        if isinstance(dataset, ox.Store):
            dataset = StarDataset(store=dataset)
        else:
            rdflib = sys.modules.get("rdflib")
            if rdflib is not None and isinstance(dataset, rdflib.Graph):
                as_oxigraph(dataset, "dataset of validate_each()")  # raises the TypeError that names from_rdflib
            raise TypeError(
                f"validate_each() takes a dataset (a StarDataset or pyoxigraph Store), not {type(dataset).__name__}: "
                "validate a single graph with validate(data_graph=graph, shacl_graph=...); to validate several graphs one by one, add them to "
                "a StarDataset, one graph per name, for example ds = StarDataset(); ds.graph('urn:g:1').extend(graph_1) "
                "(from a mapping: for name, g in graphs.items(): ds.graph(name).extend(g)), then validate_each(dataset=ds, shacl_graph=...)"
            )
    default = dataset.default_graph
    return ([(None, default)] if len(default) else []) + [
        (name, dataset.graph(name)) for name in sorted(dataset.graph_names(), key=str)
    ]


@documented(see="05.01")
def validate_each(
    *,
    dataset: Any,
    shacl_graph: Any | None = None,
    **kwargs: Any,
) -> dict[Any, ValidationReport]:
    """Validates each graph of ``dataset`` on its own against the same ``shacl_graph``; the shapes are parsed once
    for the whole batch. ``kwargs`` are those of :func:`validate`.

    The result is keyed by graph name, plus ``None`` for the default graph when it holds any triples. Only a ``StarDataset``
    (or a ``pyoxigraph.Store``) is taken, so every graph has a name to be reported under; validating the dataset *as a whole* is
    :func:`validate`, which reads the dataset as one graph the way it says (its ``default_union``)."""
    items = _each_items(dataset)
    with _adapter.shared_plans():
        return {key: validate(data_graph=data_graph, shacl_graph=shacl_graph, **kwargs) for key, data_graph in items}


@documented(see="05.13")
def evaluate(
    *,
    data_graph: Any,
    shacl_graph: Any | None = None,
    entailment: Any | None = None,
    focus_nodes: Any | None = None,
    properties: Any | None = None,
    rules: bool | None = None,
    validate: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> Any:
    """Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of ``shacl_graph`` and returns a shape-driven subgraph.

    The returned graph holds, for each property shape with a simple ``sh:path``, its stored values for the shape's own focus nodes
    with the computed values unioned in (``sh:defaultValue`` only when there is no stored value), never the whole of
    ``data_graph``. ``data_graph`` is not changed, and the result is not meant to be persisted: virtual values are computed on
    demand.

    Args:
        data_graph: The RDF data to evaluate over.
        shacl_graph: The shapes graph; ``None`` reads the shapes from ``data_graph``.
        entailment: As for :func:`validate`: a ``StarEntailment`` (regimes, ontology graph, ``OWL-Direct`` engine and timeout, imports
            settings), or a regime IRI or an iterable of them. Applied together with the shapes graph's own ``sh:entailment`` before evaluating.
        focus_nodes: Restrict evaluation to these focus nodes (``None``: every node the shapes target).
        properties: Restrict evaluation to property shapes with one of these ``sh:path`` IRIs (``None``: all).
        rules: As for :func:`validate`: whether the rules run first (``None``: when the shapes graph declares ``sh:entailment``).
        validate: Make the evaluation conformance-gated, like ``extract_subgraph()``: the values for a focus node are computed only
            when the node conforms to the shape that targets it, checked as ``validate()`` does (computed ``sh:values`` values
            included; a deactivated shape is skipped). A node that does not conform contributes nothing; a node several shapes
            target contributes the values of the shapes it conforms to, a value computed twice once. Off by default: evaluation
            is then a lens that needs no conformance and costs no validation. To see why a node was left out, run ``validate()``;
            its report is the explanation.

    The ``owl:imports`` of the shapes graph are followed when ``follow_imports`` is true (``None``: true) with ``imports_loader`` (or ``ExecutionError``
    kind ``"import"``; false reads none and raises nothing), those of the ontology graph by the ``entailment`` object's ``follow_imports`` and
    ``imports_loader``, and those of the data graph by the data graph's own. The object's ``ont_graph`` with what its imports load is part of the graph
    evaluated (as it is for every action), and so are the triples the data graph's imports load when its own ``follow_imports`` is true: targets,
    conformance gates and ``sh:values`` expressions all read that one graph, so an expression can reach into the ontology and an ontology node can
    become a focus node (as when the graphs are merged by hand).
    """
    return _adapter.evaluate(
        data_graph,
        shacl_graph,
        entailment=entailment,
        focus_nodes=focus_nodes,
        properties=properties,
        rules=rules,
        validate=validate,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.08")
def apply_shacl_rules(
    *,
    data_graph: Any,
    shacl_graph: Any | None = None,
    include_source_rule_provenance: bool = False,
    rule_set: Any | None = None,
    **kwargs: Any,
) -> Any:
    """Executes the SHACL rules of ``shacl_graph`` over ``data_graph`` until nothing new is inferred, and returns what they inferred.

    The rules run on an overlay over the data, so a rule sees what another inferred and ``data_graph`` is not copied or changed.
    Nothing is validated: to check the outcome, call ``validate(data_graph=..., shacl_graph=..., rules=True)`` (the rules, then a
    validation of the data with what they inferred, against the same shapes), or validate the data together with
    the returned graph against any shapes you choose (they need not be the shapes that hold the rules).

    Covers ``sh:TripleRule`` and ``sh:SPARQLRule`` (shape-attached, in rule sets, or global) and ``sh:sourceRule`` provenance.

    Args:
        data_graph: The data the rules run over: an Oxigraph-backed graph.
        shacl_graph: The shapes graph holding the rules; ``None`` reads them from ``data_graph``.
        include_source_rule_provenance: Record, for every inferred triple, a reifier ``_:r rdf:reifies <<( s p o )>>`` with
            ``_:r sh:sourceRule <rule>`` (Inference Rules section 9).
        rule_set: Run only the rules of this ``sh:RuleSet`` (an IRI, or an iterable of IRIs).
        **kwargs: Only the options of :func:`validate` that rule execution uses: ``entailment`` (as for :func:`validate`: the regimes the
            rules match over, together with the shapes graph's own ``sh:entailment``, and, in the same object, the ontology graph, the reasoner's
            ``engine`` and ``timeout`` and the ``imports_loader`` / ``follow_imports`` of the ontology's imports), ``imports_loader`` and
            ``follow_imports`` (the shapes graph's ``owl:imports``, as for :func:`validate`),
            ``subclass_of_in_shapes_graph`` (also for the rules' class targets), ``meta_shacl`` and the named ``meta_shapes_extra``, and the rule limits
            ``max_iterations`` (default 1000: more iterations than that without reaching a fixpoint raise an ``ExecutionError`` of kind ``"limit"``)
            and ``max_triples`` (default 5,000,000: more inferred triples than that raise an ``ExecutionError`` of kind ``"limit"``;
            an inferred triple costs about 1.3-1.9 KB, so a million is about 1.3 GB; ``None`` removes the cap; a non-int or negative value is refused).
            An option that only describes a validation (``allow_warnings``, ``allow_infos``, ``abort_on_first``,
            ``provenance``, ...) is a ``TypeError`` naming ``validate()``. ``rules`` is accepted and ignored: this call is what runs the rules, so
            there is nothing for the setting to switch (it is the processor setting the other methods use to decide whether to run them).
            On a ``StarShacl`` the constructor's values of the options above are the defaults, and a keyword here
            overrides them; its validation defaults are not applied.

    Returns:
        The graph of inferred triples: only what the rules produced (and the ``sh:sourceRule`` reifiers), no base triples.
    """
    return _adapter.apply_shacl_rules(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        include_source_rule_provenance=include_source_rule_provenance,
        rule_set=rule_set,
        options=kwargs,
    )


@documented(see="05.03")
def target_nodes(
    *,
    data_graph: Any,
    shacl_graph: Any | None = None,
    shape: Any,
    entailment: Any | None = None,
    rules: bool | None = None,
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> TargetNodes:
    """The nodes ``shape`` targets in ``data_graph``, as a ``TargetNodes`` (a tuple that also writes itself as a table, CSV or JSON), in declaration order and without duplicates: the nodes ``validate()``
    reports on for that shape (``sh:targetNode``, including a node expression, ``sh:targetClass`` with subclasses,
    ``sh:targetSubjectsOf``, ``sh:targetObjectsOf``, ``sh:targetWhere``, data-graph ``sh:shape`` and implicit class targets).

    ``shacl_graph=None`` reads the shapes from ``data_graph``. The shapes graph's own ``sh:entailment`` and ``entailment`` (as for
    :func:`validate`: a ``StarEntailment``, or a regime IRI or an iterable of them) are applied first, over the data graph and the object's ontology
    graph, without changing either. ``rules`` is the setting of :func:`validate` (the rules' inferred triples are read), so these are the nodes it reports on. ``imports_loader`` and ``follow_imports`` are those of the shapes graph's ``owl:imports`` as for :func:`validate`
    (``None``: followed, with the given loader); the object's are the ontology's. ``subclass_of_in_shapes_graph=True``
    reads the ``rdfs:subClassOf`` triples of ``sh:targetClass`` and implicit class targets from the shapes graph too, as the option of that name
    does in :func:`validate`."""
    return _adapter.target_nodes(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        shape=shape,
        entailment=entailment,
        rules=rules,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.03")
def target_shapes(
    *,
    data_graph: Any,
    shacl_graph: Any | None = None,
    node: Any,
    entailment: Any | None = None,
    rules: bool | None = None,
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> TargetShapes:
    """The shapes that target ``node`` in ``data_graph``, as a ``TargetShapes`` (a tuple that also writes itself as a table, CSV or JSON): the shapes ``validate()`` checks it against, so the reverse of
    :func:`target_nodes` (``node in target_nodes(shape=s)`` exactly when ``s in target_shapes(node=node)``). A deactivated shape is not
    included. ``shacl_graph=None`` reads the shapes from ``data_graph``, and the other options are those of :func:`target_nodes`. A
    form-building application uses this to pick the shapes of a node."""
    return _adapter.target_shapes(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        node=node,
        entailment=entailment,
        rules=rules,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.09")
def candidate_values(
    property_shape: Any,
    *,
    shacl_graph: Any,
    data_graph: Any,
    focus: Any | None = None,
    entailment: Any | None = None,
    rules: bool | None = None,
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> Candidates:
    """The values a property shape allows for its path: the values its constraints name (``sh:in``, ``sh:hasValue``) or the
    nodes of its ``sh:class`` / ``sh:rootClass``, subclasses included, as a ``Candidates``. A form uses it to fill ``FormField.candidates``
    and ``StarForm.search()`` to narrow them; any application can call it without a form. Constraints that name values intersect;
    ``sh:or`` unites its alternatives; ``subclass_of_in_shapes_graph`` is as for :func:`validate`. ``data_graph`` is read as :func:`target_nodes`
    reads it (``entailment``, the shapes graph's ``sh:entailment``, ``rules``, ``imports_loader`` and ``follow_imports``), so the instances of a class include the entailed and inferred ones.

    With a ``focus`` the candidates are tried on that node (``Candidates.checked``): a value that makes ``property_shape`` fail there is left out, so
    the path must be a predicate or an inverse predicate. Without one they come from the shape's own constraints. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shacl_graph``."""
    return _adapter.candidate_values(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        property_shape=property_shape,
        focus=focus,
        checked=focus is not None,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        entailment=entailment,
        rules=rules,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.09")
def value_form(property_shape: Any, *, shacl_graph: Any) -> str:
    """How the value of the path of ``property_shape`` is held: ``"single"`` (one term), ``"list"`` (the value must be an RDF list) or
    ``"single-or-list"`` (the shape allows either), read from the shape's own constraints: ``sh:node`` / ``sh:and`` to a shape that
    describes a list (``shsh:ListShape``, ``sh:class rdf:List``, the SHACL 1.2 list constraints), ``sh:or`` / ``sh:xone`` with both kinds
    of alternative. A form uses it for ``FormField.value_form`` to choose between a single value and a list editor; any application can ask it
    without a form. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shacl_graph``."""
    return _adapter.value_form(shacl_graph=shacl_graph, property_shape=property_shape)


@documented(see="05.09")
def check_value(
    property_shape: Any,
    focus: Any,
    value: Any,
    *,
    shacl_graph: Any,
    data_graph: Any,
    entailment: Any | None = None,
    rules: bool | None = None,
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> ValueCheck:
    """Whether ``value`` would be accepted by ``property_shape`` for ``focus``, as a ``ValueCheck``. A form's ``StarFormDataField.check()`` uses it;
    any application can validate one value this way without a form.

    On a scratch copy of ``data_graph`` ``value`` replaces the current values of the property of ``focus``, and ``focus`` is validated
    against ``property_shape`` only (as ``candidate_values()`` does with a ``focus``); ``data_graph`` is read as :func:`candidate_values` reads it, and is not changed. ``value`` is one
    pyoxigraph term (a list is a term the caller built). The property's path must be a predicate or an inverse predicate, else a
    ``ValueError``; so it is for a ``property_shape`` that is not a property shape of ``shacl_graph``."""
    return _adapter.check_value(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        property_shape=property_shape,
        focus=focus,
        value=value,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        entailment=entailment,
        rules=rules,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.09")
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
    languages: Any | None = None,
    read_only_graphs: Any | None = None,
    label_preference: Any | None = None,
    default_order: Any | None = None,
    default_namespace: str | None = None,
    time_zone: str | None = None,
    max_candidates: int = 10000,
    write_graph: Any | None = None,
    entailment: Any = None,
    rules: bool | None = None,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> StarForm:
    """The ``StarForm`` of ``node_shape``: its fields with widgets (the template), and, once ``load_data(node)`` has run, the values of a node and where each value comes from (``form.data``).

    ``node_shape``'s own ``sh:property`` values are the fields (property shapes with one path are one field), as for ``select_widgets``; the
    application chooses the node shape. The template has every field in order and sections, with ``default_widget`` and
    ``value_dependence`` (whether the values of a node can change the widget), and no values. ``form.load_data(focus_node)`` reads a node of ``data_graph`` (given here, or to ``load_data``) into ``form.data``: values with their source and editability, the widget of
    each value where they can differ and, with ``report=``, the ``errors``. A join of answers StarLayer already gives, with no
    vocabulary of its own. The data graph may suggest (stored values, candidates) but never decides validity: ``errors`` come only from a
    ``report`` you pass (a ``ValidationReport`` or a report graph), and nothing is validated here; ``StarFormDataField.check(value)`` validates one
    value on demand once data is loaded.

    ``role``: ``"editor"`` or ``"viewer"`` (SHACL UI). ``languages`` is a language tag or an ordered list of them for the labels, descriptions and alerts of the form (label and
    language resolution, SHACL UI): else the ``shui:languagePreference`` of the ``shui:Configuration`` in the shapes graph; ``en`` and then the untagged literal (``""``)
    are added at the end when the list lacks them, a tag matches as ``en`` matches ``en-US``, and when no literal matches the one with the smallest tag is
    used. A field's label is found through ``shui:labelPreference`` (a list of property IRIs, default ``sh:name``) in the first property shape that has one, then
    from its path; ``FormField.name``, ``description`` and ``alerts``, ``FormGroup.label`` and ``description`` and ``StarForm.label`` and ``alerts`` are one literal each. A value's label (``FormValue.label``, ``FormField.candidate_labels``, ``StarFormData.label``) is its own text for a
    literal; for a node, the values of the ``shui:LabelRole`` property shape of the node shapes that apply to it, else its ``rdfs:label`` (or ``shui:labelPreference``) in the
    data graph and then the shapes graph, else its local name.
    ``write_graph`` is the IRI of the graph of the data that ``StarForm.save`` writes new triples to (None: the default graph).
    ``max_candidates`` (default 10,000) is the most candidates ``StarForm.search`` considers once the search text has narrowed the list (more is ``too_many``).
    The configuration settings of the guide (05.07.2.1) are each the call's value, else the ``shui:Configuration`` of the shapes graph, else unset: ``languages`` (above), ``label_preference``
    (a property IRI or a list of them: ``shui:labelPreference``), ``default_order`` (a number: ``shui:defaultOrder``), ``default_namespace`` (an absolute IRI: ``shui:defaultNamespace``) and ``time_zone``
    (an IANA time zone such as ``Europe/Vienna``: ``shui:timeZone``). A bad value in a call is a ``ValueError``; a bad one in the shapes graph is ignored and noted. The form reports the effective
    values (``StarForm.label_preference``, ``default_order``, ``default_namespace``, ``time_zone``, ``read_only_graphs``, ``languages``).
    ``read_only_graphs`` is the IRIs of the graphs of the data whose triples cannot be edited (a list, or one IRI), else the ``shui:readOnlyGraph`` of the ``shui:Configuration`` in
    the shapes graph: a stored value that only these graphs hold is not editable (reason ``"graph"``). ``shui:hidden`` and ``shui:readOnly`` of a property shape or group are read
    as SHACL UI says: a hidden field is not in the form, a read-only one is, with ``read_only`` set and its values not editable (reason ``"read_only"``); a node expression is
    settled when a node is loaded.
    ``scoring_graph`` (a layer added to the W3C widget scores, as for ``select_widgets``; ``None``: ``shacl_ui_baseline``) and ``implemented`` (the widget IRIs the app can draw) are those of ``select_widgets``. ``suggestions=True`` fills
    ``FormField.candidates`` with ``candidate_values`` (never by default: it costs). Offering a value that would make the node fail is never wanted, so once a node is loaded every candidate has been
    tried on it and ``Candidates.checked`` is True; in the blank form, and for a field whose path is not a predicate or an inverse predicate, the candidates come from the field's own constraints alone and ``checked`` is False.
    ``search()`` tries the nodes of the page it returns. ``shui:suggestedValues`` are always in ``suggested``. ``inferred_graph`` is a graph of derived triples
    (what ``apply_shacl_rules()`` returns): a value found only there has source ``"inferred"``; stored values come from ``data_graph`` alone.
    ``entailment`` (a regime IRI such as ``ENTAILMENT.RDFS``, an iterable of them, a ``StarEntailment``, or None for none) lets the form view the entailed graph: the closure of ``data_graph``
    (with the regimes its shapes graph declares with ``sh:entailment``) is computed once, here, and the triples it adds that ``data_graph`` does not store are handed to the form exactly as ``inferred_graph`` is
    (merged with it when both are given): they select fields by class (an entailed ``rdf:type``, so ``rdfs:subClassOf`` is reasoned over), their values are shown with source ``"inferred"`` and are not editable, and ``sh:values`` /
    ``sh:defaultValue`` are computed over the data, the closure, the object's ``ont_graph`` (and what its imports load) and, when the data graph's own ``follow_imports`` is true, its imports, the way ``evaluate()`` computes them, so an expression can reach into the ontology; those triples are read as inferred ones (a value found only there is ``"inferred"``). Stored values stay ``"stored"`` and editable; editing writes the stored data only, never an entailed triple. The closure is the kept copy of the
    ``StarEntailment`` (shared with ``validate()`` and ``query()`` given the same object), and its ``owl:imports`` rules apply: an unresolved import raises ``ExecutionError`` of kind ``"import"`` from ``build_form()``.
    ``rules`` is the setting of :func:`validate`: the rules the shapes graph selects run over the data and the closure, and the triples they infer are handed to the form as the closure's are (source ``"inferred"``, not editable, read by ``sh:values`` and the widgets).
    ``imports_loader`` and ``follow_imports`` are those of the shapes graph's ``owl:imports`` when the closure is computed (``None``: followed, with the given loader; read only
    when the data graph is entailed, as the closure is), as for :func:`validate`.
    The form keeps no entailment: ``load_data()`` and ``search()`` read as they do for ``inferred_graph``, and a ``data_graph`` given to ``load_data()`` that differs from the one the form was built on is read as it is, with the inferred triples the form was built with.
    With no ``entailment`` and no ``sh:entailment`` in the shapes graph, the form is what it was before this option.
    The order is the Core rule: ungrouped fields first by their ``sh:order``, then
    groups by the group's ``sh:order`` (``shui:defaultOrder`` when it has none, then last), then fields by their own order, ties by ``sh:name``
    text then path text.

    ``sh:values`` outputs and, for a field with no other value, ``sh:defaultValue`` outputs are evaluated at the node over the data graph (the node
    need not be a target of the shape). With an ``inferred_graph`` or an ``entailment`` everything is read from the data and the inferred triples together (values, computed values, the widgets, candidates, ``check()``); a value is ``stored`` when the data graph has it and ``inferred`` when only the inferred triples do. ``stsh:formHeldBy`` / ``stsh:formOnlyFor`` on a property shape are applied by ``populate_form`` (the blank form has every field). rdflib
    graphs or terms are a ``TypeError`` naming ``StarGraph.from_rdflib``."""
    return _adapter.build_form(
        node_shape=node_shape,
        shacl_graph=shacl_graph,
        data_graph=data_graph,
        scoring_graph=scoring_graph,
        role=role,
        implemented=implemented,
        suggestions=suggestions,
        inferred_graph=inferred_graph,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        languages=languages,
        read_only_graphs=read_only_graphs,
        label_preference=label_preference,
        default_order=default_order,
        default_namespace=default_namespace,
        time_zone=time_zone,
        max_candidates=max_candidates,
        write_graph=write_graph,
        entailment=entailment,
        rules=rules,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


def _drop_nonmember_property_shape_refs(module_graph: Any) -> Any:
    """Remove ``sh:property`` links from an extracted shapes-graph module to a named property shape that is not itself a member.

    ``extract_shapes_graph()`` deliberately leaves such a reference dangling (the module is exactly its members), and a property
    shape without ``sh:path`` is an ill-formed shapes graph. A non-member's constraints are not part of the module, so the link is
    dropped for validation only (GitHub issue #94)."""
    for s, o in list(module_graph.subject_objects(SH.property)):
        if not isinstance(o, BlankNode) and not any(True for _ in module_graph.triples((o, SH.path, None))):
            module_graph.remove((s, SH.property, o))
    return module_graph


def _find_genuine_report_node(report_graph: Any) -> Any | None:
    """The top-level ``sh:ValidationReport`` node of ``report_graph``, told apart from any incidental ``sh:ValidationReport``-typed
    node copied in as some result's ``sh:value`` / ``sh:focusNode`` (a data file can carry its own expected-result report).

    The genuine report is a fresh node that nothing in the graph refers to;
    among several candidates the one with the most ``sh:result`` wins, ties broken by identifier, so the answer never depends on
    iteration order. ``None`` when there is no report node at all."""
    candidates = sorted({s for s, _, _ in report_graph.triples((None, RDF.type, SH.ValidationReport))}, key=n3)  # str-ok: a tie-break
    if len(candidates) <= 1:
        return candidates[0] if candidates else None

    def only_linked_to(node: Any) -> bool:
        return not any(True for _ in report_graph.triples((None, None, node)))

    roots = [n for n in candidates if only_linked_to(n)]
    if len(roots) == 1:
        return roots[0]
    pool = roots or candidates
    return max(pool, key=lambda n: (len(list(report_graph.objects(n, SH.result))), n3(n)))


# What a StarShacl can bind at construction, as defaults of the calls that use them (stored as same-named attributes;
# an option never given holds its effective default). Three groups, by where they apply:
# - validation options (``validate()`` and the other calls that check or target against the shapes): keys of the call's ``**kwargs``;
# - the named parameter of ``validate()`` and ``apply_shacl_rules()`` that says how the shapes graph is read;
# - the limit of rule execution (``apply_shacl_rules()`` only).
# ``apply_shacl_rules()`` takes the ``_RULES_DEFAULTS`` among them: the options that only describe a validation stay out.
# Precedence, lowest first: built-in default, constructor, keyword on the call.
# The regimes, the ontology graph, the reasoner's engine and timeout and the imports settings are not among them: they are
# the settings of the one ``StarEntailment`` the processor holds (``entailment``), which is the processor's alone: a call cannot replace it.
#: every option of a processor that is not one of its graphs, its entailment or its shapes graph's imports: name -> the value it reads back when not given (the
#: effective default; ``None`` where ``None`` is the value, such as ``rules``, and for ``max_triples`` the explicit ``None``: no cap). Each is a constructor argument, a property and a change of ``copy()``.
_OPTION_DEFAULTS: dict[str, Any] = {
    "rules": None, "abort_on_first": None,
    "allow_warnings": False, "allow_infos": False, "meta_shacl": None, "meta_shapes_extra": None, "subclass_of_in_shapes_graph": None,
    "data_graph_iri": None, "shapes_graph_iri": None, "shapes_graph_resource": None, "specification_graph": None,
    "provenance": False,
    "include_source_rule_provenance": False, "rule_set": None, "max_iterations": DEFAULT_MAX_ITERATIONS, "max_triples": DEFAULT_MAX_TRIPLES,
    "suggestions": False, "languages": None, "read_only_graphs": None, "label_preference": None,
    "default_order": None, "default_namespace": None, "time_zone": None, "max_candidates": 10000, "write_graph": None,
}
_FLAGS = frozenset({"rules", "abort_on_first", "allow_warnings", "allow_infos", "meta_shacl", "subclass_of_in_shapes_graph",
                    "provenance", "include_source_rule_provenance", "suggestions"})
#: the options ``validate()`` hands the engine as overrides when they are set, and those ``apply_shacl_rules()`` does
_VALIDATE_OVERRIDES = ("rules", "abort_on_first", "allow_warnings", "allow_infos", "meta_shacl", "subclass_of_in_shapes_graph")
_RULES_OVERRIDES = ("meta_shacl", "subclass_of_in_shapes_graph", "meta_shapes_extra", "max_iterations", "max_triples")


def _check_option(name: str, value: Any) -> Any:
    """The option ``name`` checked and returned in its stored form: the one function the constructor and an assignment both run."""
    if name in _FLAGS:
        if value is not None and not isinstance(value, bool):
            raise TypeError(f"{name} must be True, False or None, not {type(value).__name__}: {value!r}")
        if value is None and name in ("allow_warnings", "allow_infos"):
            value = False  # a yes/no setting: None reads as its default
    elif name == "max_iterations":
        if value is None:  # None: use the default
            value = DEFAULT_MAX_ITERATIONS
        _adapter.check_max_iterations(value)
    elif name == "max_triples":
        _adapter.check_max_triples(value)  # None is a real value here: no cap
    elif name == "meta_shapes_extra":
        value = None if value is None else tuple(value)
    elif name == "max_candidates":
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"max_candidates must be a non-negative int, not {value!r}")
    return value


# The processor options that ``validate(provenance=True)`` also records, under these ``slopt:`` names, and the fields of the
# processor's ``StarEntailment`` that it records. A test checks every name here against what a run records, so the two views cannot drift
# apart. The rest of the recorded names are per call (abortOnFirst, maxValidationDepth, rules, conformanceDisallows); the rest of
# the settings below are not recorded. ``entailment`` is recorded under the same name; ``engine`` and ``timeout`` only when OWL-Direct is
# in effect (they do nothing for another regime). The processor's own imports settings are the shapes graph's: ``follow_imports`` as ``followImports`` and
# ``imports_loader`` as ``shapesGraphLoader`` (recorded when one was set, not which).
SLOPT_NAMES = {
    "entailment": "entailment",
    "meta_shacl": "metaShacl",
    "subclass_of_in_shapes_graph": "subclassOfInShapesGraph",
    "meta_shapes_extra": "metaShapesExtra",
    "follow_imports": "followImports",
    "imports_loader": "shapesGraphLoader",
}
ENTAILMENT_SLOPT_NAMES = {
    "regimes": "entailment",
    "engine": "engine",
    "timeout": "timeout",
}

def _require_source(value: Any) -> None:
    """The shapes graph is what a processor is for: ``None`` is a ``TypeError``, as for any other required argument."""
    if value is None:
        raise TypeError("StarShacl needs a shapes graph: source must be a StarGraph (or a StarDataset), not None")


def _rebuild_shacl(shapes: Any, values: dict[str, Any]) -> StarShacl:
    """What unpickling a ``StarShacl`` calls: the constructor, with the settings it was pickled with."""
    return StarShacl(shapes, **values)


@has_help(groups=("Validate and infer", "Build forms and widgets", "Find and extract", "Check and describe shapes", "Imports", "Settings", "As data"), default_groups={"refresh_imports": "Imports", "copy": "Settings"})
@showable
class StarShacl:
    """A shapes graph (and optionally a scoring graph and an entailment regime), bound once, to validate, run rules against, or evaluate node
    expressions over any number of data graphs.

    Construct one per shapes set (``person_processor = StarShacl(person_shapes)``), then call ``validate`` / ``apply_shacl_rules`` /
    ``evaluate`` with the data graph you are checking. The processor holds no data graph: every call that reads data takes it as an argument.
    ``select_widgets`` needs no data graph unless a node or value is given. Shape-driven subgraph extraction is also the plain function
    ``starlayer.shacl.extract_subgraph()``.

    ``SETTINGS`` names the settings: the constructor arguments, which are also what ``copy()`` accepts. ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()``
    wrote; the shapes graph, the scoring graph and any other setting that is not plain data are given back as keywords named as the setting (``StarShacl.from_dict(d, source=shapes)``).

    ``check()`` says whether the shapes graph holds together (its imports resolve, the meta-SHACL check passes when ``meta_shacl`` is set, the shapes compile) and returns the
    problems as a ``Check``, as ``StarQuery.check()`` does for a query, without validating any data.

    Two processors are equal when they hold the same shapes graph object and equal settings (unhashable).

    A processor pickles by its settings (the shapes graph and every option, rebuilt through the constructor on load); a callable that Python cannot pickle, such as a
    lambda or local function in a setting, makes it unpicklable.

    **Everything that says HOW the processor works is the processor's own** and is not repeated on a call. That is the ``entailment``
    (a ``starlayer.graph.StarEntailment``, or a regime IRI or an iterable of them: the regimes, the ontology graph, the OWL-Direct ``engine`` and
    ``timeout`` and the ``imports_loader`` / ``follow_imports`` that resolve the ``owl:imports`` of the ONTOLOGY graph and nothing else), the
    shapes graph's own ``imports_loader`` and ``follow_imports``, the ``scoring_graph`` and ``implemented`` widgets, and every option
    listed below. Each is a constructor argument, a property that can be assigned (checked by the same function as the constructor, and read
    at the next call) and a change of :meth:`copy`; a call takes only what it is ABOUT (the data graph, a node, a shape, a focus, a role, a
    goal). A keyword a call does not take is a ``TypeError``. To run with other settings, assign the property or make a ``copy(...)``.
    Precedence is simply: the built-in default, then the value of the constructor or the property.

    **Imports of the processor's graphs (#226).** ``follow_imports`` (a bool, ``True`` by default: SHACL asks a processor to follow the ``owl:imports``
    closure of the shapes graph) and ``imports_loader`` are separate from the entailment object's (the ontology) and from the data
    graph's (its own ``follow_imports`` and loader). They govern every graph the processor holds that can import: the shapes graph, the ``scoring_graph``
    and the ``meta_shapes_extra`` graphs, so one loader serves the whole configuration and the graphs' own loaders are not read. With ``follow_imports=True``
    every ``owl:imports`` of those graphs is loaded by ``imports_loader`` and merged in, or the call raises ``ExecutionError`` kind ``"import"`` with the IRIs
    on ``unresolved``; the built-in ontologies (``sh:``, SHACL UI, SHACL-SHACL, SKOS) need no loader. With ``follow_imports=False`` the imports are not read and nothing
    is raised. The shapes graph's own ``sh:entailment`` applies in every case (SHACL 1.2 Core), on top of whatever regime the object selects, for
    that run alone: it never changes the object. The entailed copy of the data is kept by the object per store and per set of regimes, so every
    class and call given the same object (``query()``, ``StarRules``, another processor) shares it, and it stays until the data is written to.

    **A bad shapes graph is refused when the processor is built.** With a ``source``, the constructor reads and compiles the
    shapes (every ``ShapeError`` that reading them can raise, constraint parameters included) and, with ``meta_shacl=True``, runs the
    meta-SHACL check (``ShapeError`` of kind ``"meta"``); ``validate()`` reuses the compiled plan and the check's result. See ``__init__`` for what
    is still found only at evaluation time, for ``owl:imports``, and for a shapes graph that changes afterwards. This applies to every use of the processor; the module-level ``validate()`` and ``apply_shacl_rules()`` check per call.

    The options (the defaults are in the signature of ``__init__``, and each option reads back its effective value: ``allow_warnings`` and ``allow_infos`` ``False``, ``max_iterations`` 1000, ``max_triples`` 5,000,000; ``None`` is a value only where it is said to be one: ``rules`` and ``max_triples``, where it means no cap):

    - validation, ``validate()`` and ``validate_each()``: ``rules`` (``None``: run rules when the shapes declare ``sh:entailment``; ``True``: always; ``False``: never), ``abort_on_first``,
      ``allow_warnings``, ``allow_infos``, ``meta_shacl``, ``meta_shapes_extra``, ``subclass_of_in_shapes_graph``,
      ``data_graph_iri``, ``shapes_graph_iri``, ``shapes_graph_resource`` (a named ``sh:ShapesGraph`` module of the shapes graph, also read by the
      other calls that read the shapes), ``specification_graph``, ``provenance``.
      ``subclass_of_in_shapes_graph=True`` (built-in: ``False``) is the SHACL 1.2 Core parameter of that name: ``rdfs:subClassOf`` triples for
      ``sh:class``, ``sh:targetClass``, implicit class targets and ``sh:rootClass`` are read from the shapes graph as well as the data graph.
    - rules, ``apply_shacl_rules()``: ``include_source_rule_provenance``, ``rule_set`` (only the rules of this ``sh:RuleSet``), ``max_iterations`` (built-in:
      1000; an ``int``, not negative, zero allowed; ``None`` is the default), ``max_triples`` (built-in: 5,000,000 inferred triples; ``None`` removes
      the cap), and ``meta_shacl``, ``meta_shapes_extra`` and ``subclass_of_in_shapes_graph`` as above. ``allow_warnings`` and the other
      options that only describe a validation do not apply to it.
    - ``rules`` is read by every method that reads a data graph (``validate()``, ``validate_each()``, ``evaluate()``, ``target_nodes()``, ``target_shapes()``, ``extract_subgraph()``, ``build_form()``, ``select_widgets()`` and ``explain_widgets()`` with a node or value, ``candidate_values()``, ``check_value()``), so they all see the same data: the data plus what the rules infer. ``apply_shacl_rules()`` ignores it, since that call is what runs the rules.
    - forms and widgets: ``implemented`` (the widget IRIs the application draws; not given: every widget; ``None`` or empty: none), ``scoring_graph``,
      ``suggestions``, ``languages``, ``read_only_graphs``,
      ``label_preference``, ``default_order``, ``default_namespace``, ``time_zone``, ``max_candidates`` and ``write_graph``.
    """

    #: what the last basic method did, when ``starlayer.RECORD_LAST_OPERATION`` is on (``None`` otherwise)
    last_operation: Any = None
    #: the names of this object's settings (the constructor arguments that are settings), in the order ``to_dict()`` lists them
    SETTINGS = ("source", "scoring_graph", "implemented", "entailment", "imports_loader", "follow_imports", *_OPTION_DEFAULTS)

    def __init__(
        self,
        source: Any,
        *,
        scoring_graph: Any | None = None,
        implemented: Iterable[Any] | None = EVERY_WIDGET,
        entailment: Any | None = None,
        imports_loader: StarLoader | None = None,
        follow_imports: bool = True,
        rules: bool | None = None,
        abort_on_first: bool | None = None,
        allow_warnings: bool = False,
        allow_infos: bool = False,
        meta_shacl: bool | None = None,
        meta_shapes_extra: Iterable[Any] | None = None,
        subclass_of_in_shapes_graph: bool | None = None,
        data_graph_iri: Any | None = None,
        shapes_graph_iri: Any | None = None,
        shapes_graph_resource: Any | None = None,
        specification_graph: Any | None = None,
        provenance: bool = False,
        include_source_rule_provenance: bool = False,
        rule_set: Any | None = None,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
        max_triples: int | None = DEFAULT_MAX_TRIPLES,
        suggestions: bool = False,
        languages: Any | None = None,
        read_only_graphs: Any | None = None,
        label_preference: Any | None = None,
        default_order: Any | None = None,
        default_namespace: str | None = None,
        time_zone: str | None = None,
        max_candidates: int = 10000,
        write_graph: Any | None = None,
    ) -> None:
        """Bind the shapes graph (``source``, required), and the scoring graph, the entailment and every option, for the calls of this processor.

        Every keyword after ``source`` is a setting of the processor (see the class docstring for which call uses which). An option not given reads back its effective default; ``None`` is a value only where the option is optional (``rules``, ``meta_shacl`` and the like) and means no cap for ``max_triples``. ``entailment`` is a ``StarEntailment`` or the shorthand for one (a regime IRI or an iterable of them); the
        ontology graph, the ``OWL-Direct`` ``engine`` and ``timeout`` and the ontology's ``imports_loader`` / ``follow_imports`` are its settings, so
        two classes that should share one entailed copy are given the one object. A bad regime is refused here. ``imports_loader`` and
        ``follow_imports`` are the processor's own, for the ``owl:imports`` of the shapes graph, the scoring graph and ``meta_shapes_extra``; ``follow_imports`` must be a bool and
        ``imports_loader`` callable or ``None``. ``meta_shapes_extra`` is read once, so a generator works. ``implemented`` (the widget IRIs the
        application draws) is the default of the widget calls: not giving it means every widget, ``None`` or an empty collection none; it is read once.

        The shapes graph is required (``None`` is a ``TypeError``); the scoring graph is optional. A foreign graph is converted to an Oxigraph-backed one, and the conversion is run once here so
        that a graph that cannot be bound fails at construction.

        **A bad shapes graph fails here, not at the first ``validate()``.** With a ``source``, the shapes are read and
        compiled once at construction (the compiled plan is kept and ``validate()`` reuses it): every ``ShapeError`` from reading
        the shapes is raised by the constructor (a node shape with ``sh:path``, a ``sh:property`` value without ``sh:path``, a
        removed SHACL-AF construct, a malformed list, regex or flag, a constraint parameter of the wrong kind such as
        ``sh:minCount "many"``, whether or not any data has a focus node for it). With ``meta_shacl=True`` the meta-SHACL check
        also runs here (``ShapeError`` of kind ``"meta"``), once; ``validate()`` does not repeat it. The processor's ``imports_loader`` /
        ``follow_imports`` are used: ``owl:imports`` the shapes graph declares that are not in it, with no loader given, do
        not raise here (a loader assigned later is used), the shapes are then read at the first ``validate()``.
        What is still found only when a focus node reaches it: node expressions (``sh:values``, ``sh:expression``, target
        expressions), the text of SPARQL queries, the validators of SPARQL-based components, and anything that depends on the
        data. ``source`` set later is checked at the assignment; a shapes graph the caller edits in place is read again
        at the next ``validate()`` (so an error it introduces comes from there). 
        """
        _require_source(source)
        self._sources: dict[str, Any] = {
            "source": source,
            "scoring_graph": scoring_graph,
        }
        for bound_name in self._sources:  # fail at construction, not at first use, for a graph that cannot be bound
            self._bound(bound_name)
        self._checked = _adapter.CheckedShapes()
        self.implemented = implemented
        self.entailment = entailment  # (the property: kept as the StarEntailment it stands for)
        self._imports_loader = None
        self._follow_imports = True
        self.imports_loader = imports_loader
        self.follow_imports = follow_imports
        self._options: dict[str, Any] = dict(_OPTION_DEFAULTS)
        given = dict(
            rules=rules, abort_on_first=abort_on_first, allow_warnings=allow_warnings,
            allow_infos=allow_infos, meta_shacl=meta_shacl, meta_shapes_extra=meta_shapes_extra, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
            data_graph_iri=data_graph_iri, shapes_graph_iri=shapes_graph_iri, shapes_graph_resource=shapes_graph_resource,
            specification_graph=specification_graph, provenance=provenance,
            include_source_rule_provenance=include_source_rule_provenance, rule_set=rule_set, max_iterations=max_iterations, max_triples=max_triples,
            suggestions=suggestions,
            languages=languages, read_only_graphs=read_only_graphs, label_preference=label_preference, default_order=default_order,
            default_namespace=default_namespace, time_zone=time_zone, max_candidates=max_candidates, write_graph=write_graph,
        )
        for name, value in given.items():
            setattr(self, name, value)
        self._check_shapes_graph()
        self._built = True

    @property
    @documented(group="Settings")
    def implemented(self) -> Any:
        """The widget IRIs the application draws (``EVERY_WIDGET``: every widget; ``None`` or empty: none); the default of the widget calls."""
        return self._implemented

    @implemented.setter
    def implemented(self, value: Any) -> None:
        self._implemented = value if value is EVERY_WIDGET or value is None else tuple(value)

    def copy(self, **changes: Any) -> StarShacl:
        """A new processor with the same shapes graph, scoring graph, entailment, imports settings and options, and ``changes`` applied. The graphs and the
        entailment object are shared by reference, as they are held by reference anyway; the other settings are copied. A name that is not a setting is a
        ``TypeError``. The new processor reads and checks its shapes as a processor does when it is made."""
        names = self.SETTINGS
        unknown = sorted(set(changes) - set(names))
        if unknown:
            raise TypeError(f"StarShacl has no setting {unknown[0]!r}; the settings are {list(names)!r}")
        values: dict[str, Any] = {
            "source": self._sources["source"],
            "scoring_graph": self._sources["scoring_graph"],
            "implemented": self._implemented,
            "entailment": self._entailment,
            "imports_loader": self._imports_loader,
            "follow_imports": self._follow_imports,
            **self._options,
        }
        values.update(changes)
        shapes = values.pop("source")
        return StarShacl(shapes, **values)

    __copy__ = copy

    def __eq__(self, other: object) -> bool:
        """Equal when it holds the SAME shapes graph and scoring graph objects (graphs compare by identity) and equal settings: every option, ``entailment`` (equal
        objects), ``implemented``, ``imports_loader`` (equal loaders) and ``follow_imports``. ``copy()`` is equal to the original, which it shares the graphs with; a
        pickled processor, which loads its own copy of the graphs, is not. Unhashable, since the settings can be assigned."""
        if not isinstance(other, StarShacl):
            return NotImplemented
        return (self._sources["source"] is other._sources["source"] and self._sources["scoring_graph"] is other._sources["scoring_graph"]
                and self._implemented == other._implemented and self._entailment == other._entailment and self._imports_loader == other._imports_loader
                and self._follow_imports == other._follow_imports and self._options == other._options)

    __hash__ = None  # type: ignore[assignment]

    def __reduce__(self) -> Any:
        """Pickled by its settings: the shapes graph, the scoring graph and every option, rebuilt through the constructor on load, so the compiled plan and the
        shapes check are made again (a bad pickle cannot give a processor with a bad plan). Python cannot pickle a callable such as a lambda in ``custom_functions``
        or a locally defined loader subclass; a processor that holds one is unpicklable."""
        values = {"scoring_graph": self._sources["scoring_graph"], "implemented": self._implemented, "entailment": self._entailment,
                  "imports_loader": self._imports_loader, "follow_imports": self._follow_imports, **self._options}
        return (_rebuild_shacl, (self._sources["source"], values))

    def _show(self, terms: Any) -> dict[str, Any]:
        """The settings that ``to_dict()`` and ``to_json()`` write: how many triples each bound graph has (None for one not bound), the entailment object
        (always its own description: regimes, ontology graph, engine, timeout, the ontology's imports settings), the shapes graph's imports settings
        (``follow_imports``, ``imports_loader``), the widgets the application implements, and each option with its effective value (``max_triples`` ``"no cap"`` for ``None``). The graphs themselves are shown with ``serialize()``."""
        from starlayer.graph.from_data import settings_terms
        from starlayer.graph.star_loader import StarLoader

        terms = settings_terms(terms)  # whole IRIs in to_json too, so from_json reads what it writes
        graphs = {name: None if self._sources[name] is None else len(self._bound(name)) for name in self._sources}
        loader = self._imports_loader
        out: dict[str, Any] = {
            "graphs": graphs,
            "entailment": self.entailment._show(terms),
            "implemented": "every widget" if self.implemented is EVERY_WIDGET else plain(self.implemented, terms),
            "follow_imports": self._follow_imports,
            "imports_loader": loader.to_dict() if type(loader) is StarLoader else None if loader is None else getattr(loader, "__qualname__", type(loader).__name__),
        }
        for name in _OPTION_DEFAULTS:
            value = self._options[name]
            if name == "max_triples":
                out[name] = "no cap" if value is None else value
            elif name == "meta_shapes_extra":
                out[name] = None if value is None else len(value)
            elif name in ("specification_graph", "write_graph", "rule_set", "read_only_graphs", "data_graph_iri", "shapes_graph_iri", "shapes_graph_resource", "languages"):
                out[name] = None if value is None else (len(value) if name in ("specification_graph", "write_graph") and hasattr(value, "__len__") else plain(value, terms))
            else:
                out[name] = plain(value, terms)
        return out

    #: the options a dict can hold: plain data, read as given (IRIs as IRIs)
    _IRI_OPTIONS = ("data_graph_iri", "shapes_graph_iri", "shapes_graph_resource", "rule_set", "read_only_graphs", "label_preference")
    #: the options that are objects: ``to_dict()`` shows a size or a name, and ``from_dict`` needs the object as a keyword when it was set
    _OBJECT_OPTIONS = ("meta_shapes_extra", "specification_graph", "write_graph")

    @classmethod
    def from_dict(cls, data: Any, **objects: Any) -> StarShacl:
        """The processor ``to_dict()`` described. The shapes graph and the scoring graph (``to_dict()`` shows their sizes), ``meta_shapes_extra``, ``specification_graph``,
        ``write_graph`` (shown by size or name), an ``entailment`` that holds an ``ont_graph`` or a loader that is not a plain ``StarLoader`` and an
        ``imports_loader`` that is not a plain ``StarLoader`` are not plain data: when the dict says one was set, pass it as the keyword named as the setting
        (``source=shapes``), else ``FormatError`` kind ``"settings"`` names it. An unknown key is the same error; a value of the wrong type is the constructor's
        error. The processor reads and checks its shapes as a constructor does."""
        from starlayer.graph import from_data
        from starlayer.graph.entailment.star_entailment import StarEntailment
        from starlayer.graph.star_loader import StarLoader

        data = from_data.mapping(cls, data)
        from_data.keys(cls, data, ("graphs", "entailment", "implemented", "follow_imports", "imports_loader", *_OPTION_DEFAULTS))
        from_data.keywords(cls, objects)
        values: dict[str, Any] = {}
        graphs = data.get("graphs") or {}
        if "source" not in objects:  # the shapes graph is required, and a dict never holds it
            size = graphs.get("source")
            raise from_data.needs_object(cls, "source", "the shapes graph" if size is None else f"a graph of {size} triples")
        if graphs.get("scoring_graph") is not None and "scoring_graph" not in objects:
            raise from_data.needs_object(cls, "scoring_graph", f"a graph of {graphs['scoring_graph']} triples")
        if data.get("entailment") is not None and "entailment" not in objects:
            values["entailment"] = StarEntailment._read(data["entailment"], {}, "entailment")
        if "implemented" in data and data["implemented"] != "every widget":
            values["implemented"] = from_data.iris(data["implemented"])
        if "follow_imports" in data:
            values["follow_imports"] = data["follow_imports"]
        loader = data.get("imports_loader")
        if isinstance(loader, Mapping) and "imports_loader" not in objects:
            if loader.get("type", "StarLoader") != "StarLoader":
                raise from_data.needs_object(cls, "imports_loader", f"a {loader['type']}")
            values["imports_loader"] = StarLoader.from_dict(loader)
        elif loader is not None and "imports_loader" not in objects:
            raise from_data.needs_object(cls, "imports_loader", f"a loader named {loader}")
        for name in _OPTION_DEFAULTS:
            if name not in data or data[name] is None:
                continue
            value = data[name]
            if name in cls._OBJECT_OPTIONS:
                if name not in objects and not (name == "meta_shapes_extra" and value == 0):
                    raise from_data.needs_object(cls, name, f"{value} shown by size or name")
                continue
            if name == "max_triples":
                value = None if value == "no cap" else value
            elif name in cls._IRI_OPTIONS:
                value = from_data.iris(value)
            values[name] = value
        shapes = objects.pop("source", None)
        return cls(shapes, **{**values, **objects})

    @classmethod
    def from_json(cls, text: str, **objects: Any) -> StarShacl:
        """The processor ``to_json()`` wrote (see :meth:`from_dict`)."""
        from starlayer.graph import from_data

        return cls.from_dict(from_data.parse_json(cls, text), **objects)

    def __repr__(self) -> str:
        changed = [name for name, value in self._options.items() if value is not _OPTION_DEFAULTS[name] and value != _OPTION_DEFAULTS[name]]
        shown = ["source"] if self._sources["source"] is not None else []
        shown += ["scoring_graph"] if self._sources["scoring_graph"] is not None else []
        if self._entailment.regimes or self._entailment.ont_graph is not None:
            shown.append("entailment")
        return f"StarShacl({', '.join([*shown, *changed])})"

    @property
    @documented(group="Settings")
    def entailment(self) -> StarEntailment:
        """The ``StarEntailment`` every call uses unless it is given its own: what was given at construction or assigned, or the shared default
        object of the regime set it named (``None``: no regime)."""
        return self._entailment

    @entailment.setter
    def entailment(self, value: Any) -> None:
        self._entailment = star_entailment.resolve(value)

    @property
    @documented(group="Imports")
    def imports_loader(self) -> StarLoader | None:
        """The loader of the shapes graph's ``owl:imports`` (the processor's own: not the ``entailment`` object's, which serves the ontology graph, and not the
        data graph's). Called with the IRI as a ``NamedNode`` (and ``kind="graph"`` when it declares ``kind``); returns a graph or ``None``. A new value is read at
        the next call."""
        return self._imports_loader

    @imports_loader.setter
    def imports_loader(self, value: StarLoader | None) -> None:
        from starlayer.graph.imports import check_imports_loader

        check_imports_loader(value)
        self._imports_loader = value
        self._checked = _adapter.CheckedShapes()  # the plan was compiled over the shapes as they were resolved

    @property
    @documented(group="Imports")
    def follow_imports(self) -> bool:
        """Whether the shapes graph's ``owl:imports`` closure is followed (``True``, the default: every import must be resolved by ``imports_loader`` or be a built-in
        ontology, else ``ExecutionError`` kind ``"import"``) or not read at all (``False``: nothing is loaded and nothing is raised). A new value is read at the next call."""
        return self._follow_imports

    @follow_imports.setter
    def follow_imports(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError(f"follow_imports must be True or False, not {type(value).__name__}: {value!r}")
        self._follow_imports = value
        self._checked = _adapter.CheckedShapes()

    def refresh_imports(self) -> StarShacl:
        """Load the imports of the shapes graph, the scoring graph and the ``meta_shapes_extra`` graphs again. They are fetched once and kept: a change to the shapes graph merges what was fetched again and asks the
        loader only for an import that is new. Call this when you know the imported documents themselves have changed. It drops the compiled plan too (made again by
        the next call); that is all ``clear_cache()`` does as well. Returns this object."""
        return self.clear_cache()

    @documented(group="Imports")
    def clear_cache(self) -> StarShacl:
        """Drop what this processor keeps: the compiled plan, the shapes check, the kept results of the rules and what widget selection keeps for the shapes graphs (made again by the next call, which also raises a fault the shapes have acquired) and the
        documents the ``imports_loader`` kept for the closure of the imports of the shapes graph, the scoring graph and ``meta_shapes_extra`` (the loader is asked again; its other documents stay). Its settings are never changed. The entailed copies belong to the ``StarEntailment`` object, shared
        with whatever else holds it: ``entailment.clear_cache()`` drops them. Returns this object."""
        from starlayer.graph.imports import clear_cached_imports

        from starlayer.shacl.engine.entailment import clear_rules_cache

        clear_rules_cache()  # the kept results of the rules (``rules_step``)
        from starlayer.shacl.ui.widget_selection import clear_widget_cache

        clear_widget_cache()  # what widget selection keeps for the shapes graphs
        clear_cached_imports(self.source, self._imports_loader)
        for held in (self.scoring_graph, *(g for g in (self.meta_shapes_extra or ()) if hasattr(g, "_version"))):  # the other graphs the loader serves
            if held is not None and hasattr(held, "triples"):
                clear_cached_imports(held, self._imports_loader)
        self._checked = _adapter.CheckedShapes()  # the plan was compiled over the shapes as they were resolved
        return self

    def _check_shapes_graph(self) -> None:
        """Read and compile the bound shapes graph (``ShapeError``), and run the meta-SHACL check when ``meta_shacl`` is bound
        (``ShapeError`` of kind ``"meta"``, before the compile), so a bad shapes graph is refused when it is bound; ``validate()`` reuses both results.

        The processor's ``imports_loader`` / ``follow_imports`` decide the imports. Unsatisfied ``owl:imports`` with no loader skip the check (a call may still
        bring a loader): the shapes are read at the first ``validate()``."""
        shapes = self.source
        self._checked = _adapter.CheckedShapes()
        from starlayer.shacl.engine.imports import resolve_imports

        loader = self._imports_loader
        try:
            resolved = resolve_imports(shapes, loader, self._follow_imports)
        except ExecutionError as error:  # unresolved owl:imports and no loader to resolve them with: a call may bring one
            if loader is not None:
                raise
            reraise_unless(error, "import")
            return
        checked = _adapter.CheckedShapes()
        if self.meta_shacl:  # first, as in validate(): a malformed shapes graph gets the meta-shapes' report, not a bare ``ShapeError`` of kind ``"compile"``
            try:
                checked.check_meta(shapes, self.meta_shapes_extra or (), loader, self._follow_imports)
            except ExecutionError as error:  # the extra meta-shapes' imports, as for the shapes graph's: no loader, a call may bring one
                if loader is not None:
                    raise
                reraise_unless(error, "import")
                return
        checked.compile(shapes, resolved)
        self._checked = checked

    @documented(group="Validate and infer", example=_examples.CHECK)
    def check(self, data_graph: Any = None) -> Check:
        """Says whether the shapes graph holds together, without validating any data, as ``StarQuery.check()`` does for a query: it reads the shapes graph, resolves its
        ``owl:imports`` and those of the scoring graph (as ``follow_imports`` and ``imports_loader`` say), runs the meta-SHACL check when ``meta_shacl`` is set and compiles the shapes, and RETURNS what
        it finds instead of raising ``ShapeError`` or ``ExecutionError``. A processor already refused a malformed shapes graph at construction, so this finds what
        happened since (the shapes graph edited in place, an import that cannot be loaded) and what construction leaves for the first ``validate()`` (an
        unresolved ``owl:imports`` with no loader).

        ``data_graph`` is accepted only so that ``check()`` has the same signature on ``StarQuery``, ``StarRules`` and ``StarShacl``; it is not used.

        Returns:
            A ``Check`` (the result class of the other two checks; ``form`` is ``"SHAPES"``). Each ``Problem`` has a
            ``kind``: ``"imports"`` (an ``owl:imports`` of the shapes graph, the scoring graph or ``meta_shapes_extra`` that is not resolved; an error, as ``validate()`` and ``select_widgets()`` raise it), ``"meta"`` (one problem for each result of the meta-SHACL
            check, found with ``meta_shacl``) or ``"compile"`` (a malformed or unsupported shape, path, constraint parameter, query or rule). The severity is ``"error"``.
            ``ok`` is true exactly when constructing a processor on these shapes and calling ``validate()`` would not raise for the shapes graph.
        """
        from starlayer.shacl.engine.imports import resolve_imports
        from starlayer.sparql.check import Check, Problem

        shapes = self.source
        try:
            resolved = resolve_imports(shapes, self._imports_loader, self._follow_imports)
        except ExecutionError as error:
            reraise_unless(error, "import")
            return Check("SHAPES", (Problem("imports", "error", str(error)),))
        checked = _adapter.CheckedShapes()
        try:
            if self.meta_shacl:
                checked.check_meta(shapes, self.meta_shapes_extra or (), self._imports_loader, self._follow_imports)
            checked.compile(shapes, resolved)
        except ExecutionError as error:
            reraise_unless(error, "import")
            return Check("SHAPES", (Problem("imports", "error", str(error)),))
        except ShapeError as error:
            if error.kind == "meta" and error.problems:
                return Check("SHAPES", tuple(Problem("meta", "error", line) for line in error.problems))
            return Check("SHAPES", (Problem(error.kind, "error", str(error)),))
        scoring = self.scoring_graph  # its owl:imports are read with the processor's loader, as select_widgets() reads them
        if scoring is not None and self._follow_imports:
            from starlayer.graph.imports import ImportProblems

            unresolved = ImportProblems()
            resolve_imports(scoring, self._imports_loader, True, collect=unresolved)
            try:
                unresolved.raise_if_any()
            except ExecutionError as error:
                reraise_unless(error, "import")
                return Check("SHAPES", (Problem("imports", "error", str(error)),))
        return Check("SHAPES", ())

    def _set_options(self, names: Iterable[str]) -> dict[str, Any]:
        """The options among ``names`` that have a value (``None`` is none, except for ``max_triples``, where it means no cap)."""
        values = {name: self._options[name] for name in names}
        return {name: value for name, value in values.items() if value is not None or name == "max_triples"}

    def _rules_setting(self) -> bool | None:
        """The ``rules`` option, which every method that reads a data graph passes on, so they all see the same data."""
        return self._options["rules"]

    def _conformance_disallows(self) -> Any:
        return _adapter.conformance_disallows_for(self._options["allow_warnings"], self._options["allow_infos"])

    def _bound(self, name: str) -> Any | None:
        source = self._sources[name]
        if source is None:
            return None
        batch = _adapter._PLAN_CACHE.get()
        if batch is not None:  # inside a batch: one conversion of a foreign graph, so the shapes are parsed once for the whole batch
            key = ("bound", name, id(source))
            if key not in batch:
                batch[key] = (source, normalize_to_starlayer_graph(source, name=name))
            return batch[key][1]
        return normalize_to_starlayer_graph(source, name=name)

    @property
    @documented(group="Settings")
    def source(self) -> Any:
        """The shapes graph, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``)."""
        return self._bound("source")

    @source.setter
    def source(self, value: Any) -> None:
        """Rebind the shapes graph, checked as at construction; a graph that fails leaves the processor as it was. ``None`` is a ``TypeError``."""
        _require_source(value)
        previous, previous_checked = self._sources["source"], self._checked
        self._sources["source"] = value
        try:
            self._check_shapes_graph()
        except Exception:
            self._sources["source"], self._checked = previous, previous_checked
            raise

    @property
    @documented(group="Settings")
    def scoring_graph(self) -> Any | None:
        """The scoring graph of ``shui:WidgetScore`` entries, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``)."""
        return self._bound("scoring_graph")

    @scoring_graph.setter
    def scoring_graph(self, value: Any | None) -> None:
        """Rebind the scoring graph; conversion, and any failure, is deferred to the next read."""
        self._sources["scoring_graph"] = value

    def _resolve_shacl_graph(self, use_resource: bool = True) -> Any | None:
        """The bound shapes graph, or the module of it named by the ``shapes_graph_resource`` option (a ``sh:ShapesGraph`` node)."""
        shapes_graph_resource = self._options["shapes_graph_resource"] if use_resource else None
        if shapes_graph_resource is None:
            return self.source
        extracted = self.extract_shapes_graph(shapes_graph_resource)
        if extracted is None:
            raise ValueError(
                f"{shapes_graph_resource!r} is not typed `a sh:ShapesGraph` in this processor's own bound source - "
                "extract_shapes_graph() returned None."
            )
        return _drop_nonmember_property_shape_refs(extracted)

    @documented(group="Find and extract")
    def target_nodes(self, *, data_graph: Any, shape: Any) -> TargetNodes:
        """The nodes ``shape`` targets in ``data_graph``, as ``validate()`` resolves them. The processor's ``entailment``, shapes-graph imports settings and
        ``subclass_of_in_shapes_graph`` option are used; the shapes graph's ``sh:entailment`` applies in addition, and so does the processor's ``rules`` (see the class)."""
        return _adapter.target_nodes(
            data_graph=data_graph,
            shacl_graph=self._resolve_shacl_graph(),
            shape=shape,
            entailment=self._entailment,
            rules=self._rules_setting(),
            subclass_of_in_shapes_graph=bool(self._options["subclass_of_in_shapes_graph"]),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Find and extract")
    def target_shapes(self, *, node: Any, data_graph: Any) -> TargetShapes:
        """The shapes of the bound shapes graph that target ``node`` in ``data_graph``; see :func:`target_shapes`. The settings are the processor's, as for
        :meth:`target_nodes`."""
        return _adapter.target_shapes(
            data_graph=data_graph,
            shacl_graph=self._resolve_shacl_graph(),
            node=node,
            entailment=self._entailment,
            rules=self._rules_setting(),
            subclass_of_in_shapes_graph=bool(self._options["subclass_of_in_shapes_graph"]),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Build forms and widgets")
    def candidate_values(self, property_shape: Any, *, data_graph: Any, focus: Any | None = None) -> Candidates:
        """The values ``property_shape`` of the bound shapes graph allows for its path, in ``data_graph``; see :func:`candidate_values`. The
        processor's ``entailment``, ``rules`` and imports settings (see the class) and ``subclass_of_in_shapes_graph`` option are used, and its ``allow_warnings`` / ``allow_infos`` decide what is valid. An explicit call asks for candidates, so the processor's ``suggestions`` (whether a form fills them) is not read."""
        return _adapter.candidate_values(
            data_graph=data_graph,
            shacl_graph=self._resolve_shacl_graph(False),
            property_shape=property_shape,
            focus=focus,
            checked=focus is not None,
            subclass_of_in_shapes_graph=bool(self._options["subclass_of_in_shapes_graph"]),
            conformance_disallows=self._conformance_disallows(),
            entailment=self._entailment,
            rules=self._rules_setting(),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Build forms and widgets")
    def value_form(self, property_shape: Any) -> str:
        """How the value of the path of ``property_shape`` of the bound shapes graph is held; see :func:`value_form`."""
        return _adapter.value_form(shacl_graph=self._resolve_shacl_graph(False), property_shape=property_shape)

    @documented(group="Build forms and widgets")
    def check_value(self, property_shape: Any, focus: Any, value: Any, *, data_graph: Any) -> ValueCheck:
        """Whether ``value`` would be accepted by ``property_shape`` of the bound shapes graph, for ``focus`` in
        ``data_graph``; see :func:`check_value`. The processor's ``allow_warnings`` / ``allow_infos``, ``subclass_of_in_shapes_graph``, ``entailment``, ``rules`` and imports settings apply."""
        return _adapter.check_value(
            data_graph=data_graph,
            shacl_graph=self._resolve_shacl_graph(False),
            property_shape=property_shape,
            focus=focus,
            value=value,
            subclass_of_in_shapes_graph=bool(self._options["subclass_of_in_shapes_graph"]),
            conformance_disallows=self._conformance_disallows(),
            entailment=self._entailment,
            rules=self._rules_setting(),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Build forms and widgets", see="05.09", example=_examples.BUILD_FORM)
    def build_form(self, node_shape: Any, *, role: str = "editor", data_graph: Any | None = None, inferred_graph: Any | None = None) -> StarForm:
        """The ``StarForm`` of ``node_shape`` by the bound shapes graph, with ``data_graph`` (optional) for ``load_data`` and ``inferred_graph`` (triples read as
        inferred); see :func:`build_form`. Everything else is the processor's: ``scoring_graph``, ``implemented``, ``suggestions``,
        ``languages``, ``read_only_graphs``, ``label_preference``, ``default_order``, ``default_namespace``, ``time_zone``,
        ``max_candidates``, ``write_graph``, ``subclass_of_in_shapes_graph``, and ``allow_warnings`` / ``allow_infos`` for ``StarFormDataField.check``. The processor's ``entailment`` and ``rules`` are used (the shapes graph's ``sh:entailment`` applies in addition; what the rules infer is read as inferred), and the closure of the data graph is
        computed here, once, and read as ``inferred_graph`` is (``sh:values`` values are computed over the data, the closure, the ``ont_graph`` and the followed
        imports, as for :meth:`evaluate`; an unresolved ``owl:imports`` raises ``ExecutionError`` of kind ``"import"`` from ``build_form``)."""
        o = self._options
        return _adapter.build_form(
            node_shape=node_shape,
            shacl_graph=self._resolve_shacl_graph(False),
            data_graph=data_graph,
            role=role,
            scoring_graph=self.scoring_graph,
            implemented=self._implemented,
            suggestions=o["suggestions"],
            inferred_graph=inferred_graph,
            subclass_of_in_shapes_graph=bool(o["subclass_of_in_shapes_graph"]),
            languages=o["languages"],
            read_only_graphs=o["read_only_graphs"],
            label_preference=o["label_preference"],
            default_order=o["default_order"],
            default_namespace=o["default_namespace"],
            time_zone=o["time_zone"],
            max_candidates=o["max_candidates"],
            write_graph=o["write_graph"],
            entailment=self._entailment,
            rules=self._rules_setting(),
            conformance_disallows=self._conformance_disallows(),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Validate and infer", see="05.01", example=_examples.VALIDATE)
    def validate(self, data_graph: Any) -> ValidationReport:
        """Validates ``data_graph`` against the bound shapes graph; see :func:`validate`. A ``StarDataset`` is read as one graph the way it says: its ``default_union``
        (the union of all its graphs, the default, or its default graph only); ``validate_each()`` validates each graph on its own.

        Every option is the processor's (``rules``, ``abort_on_first``, ``allow_warnings``, ``allow_infos``,
        ``meta_shacl``, ``meta_shapes_extra``, ``subclass_of_in_shapes_graph``, ``data_graph_iri``, ``shapes_graph_iri``, ``shapes_graph_resource``,
        ``specification_graph``, ``provenance``), and so are the ``entailment`` and the shapes graph's imports settings; the shapes
        graph's ``sh:entailment`` applies in addition. A keyword here is a ``TypeError``: assign the property or make a ``copy()``."""
        if _lo.enabled():
            _lo.record(self, "validate", data_graph)
        o = self._options
        return _adapter.validate(
            data_graph=data_graph,
            shacl_graph=self.source,
            entailment=self._entailment,
            options={**self._set_options(_VALIDATE_OVERRIDES), "imports_loader": self._imports_loader, "follow_imports": self._follow_imports},
            meta_shapes_extra=o["meta_shapes_extra"] or (),
            data_graph_iri=o["data_graph_iri"],
            shapes_graph_iri=o["shapes_graph_iri"],
            shapes_graph_resource=o["shapes_graph_resource"],
            specification_graph=o["specification_graph"],
            provenance=o["provenance"],
            checked=self._checked,
        )

    @documented(group="Validate and infer", see="05.01")
    def validate_each(self, dataset: Any) -> dict[Any, ValidationReport]:
        """Validates each graph of ``dataset`` (a dataset) with :meth:`validate`; the shapes are parsed once for the whole batch. ``dataset`` and the
        result's keys are as for the module function :func:`validate_each`; every option is the processor's."""
        with _adapter.shared_plans():
            return {key: self.validate(data_graph) for key, data_graph in _each_items(dataset)}

    @documented(group="Validate and infer", see="05.08")
    def apply_shacl_rules(self, data_graph: Any) -> Any:
        """Runs the rules of the bound shapes graph over ``data_graph``; see :func:`apply_shacl_rules`. The processor's ``include_source_rule_provenance``,
        ``rule_set``, ``shapes_graph_resource``, ``meta_shacl``, ``meta_shapes_extra``, ``subclass_of_in_shapes_graph``, ``max_iterations`` and ``max_triples``
        are used (``allow_warnings`` and the other options that only describe a validation do not apply), and its ``entailment`` is the one the rules match
        over; the shapes graph's ``sh:entailment`` applies too. The rules run on the data, the object's ``ont_graph`` (with what its imports load) and, when
        the data graph's own ``follow_imports`` is true, its resolved imports, and select their targets from that merged graph (an ontology node can become a
        focus node, as when the graphs are merged by hand); the result holds only triples not in that base."""
        if _lo.enabled():
            _lo.record(self, "apply_shacl_rules", data_graph)
        o = self._options
        return apply_shacl_rules(
            data_graph=data_graph,
            shacl_graph=self._resolve_shacl_graph(),
            include_source_rule_provenance=o["include_source_rule_provenance"],
            rule_set=o["rule_set"],
            entailment=self._entailment,
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
            **self._set_options(_RULES_OVERRIDES),
        )

    @documented(group="Validate and infer", see="05.13")
    def evaluate(self, data_graph: Any, *, focus_nodes: Any | None = None, properties: Any | None = None, validate: bool = False) -> Any:
        """Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of the bound shapes graph over ``data_graph``; see :func:`evaluate`.
        ``focus_nodes`` and ``properties`` say which nodes and properties; ``validate`` gates the values on validation. The processor's ``entailment``,
        ``rules`` and ``shapes_graph_resource`` are used; the shapes graph's ``sh:entailment`` applies in addition. The graph evaluated holds the data,
        the object's ``ont_graph`` (with what its imports load) and, when the data graph's own ``follow_imports`` is true, its imports, so a ``sh:values``
        expression can reach into the ontology."""
        return _adapter.evaluate(
            data_graph,
            self._resolve_shacl_graph(),
            entailment=self._entailment,
            focus_nodes=focus_nodes,
            properties=properties,
            rules=self._rules_setting(),
            validate=validate,
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Build forms and widgets", see="05.09", example=_examples.SELECT_WIDGETS)
    def select_widgets(
        self,
        *,
        node_shape: Any | None = None,
        property_shape: Any | None = None,
        path: Any | None = None,
        focus_node: Any | None = None,
        value_node: Any | None = None,
        role: str,
        data_graph: Any | None = None,
    ) -> WidgetSelection:
        """Chooses a SHACL 1.2 UI widget for each property of the node shape ``node_shape``, or for the one field of it named by ``path`` and/or
        ``property_shape``, using the bound shapes graph.

        Delegates to :func:`starlayer.shacl.select_widgets`; this method supplies the processor's ``scoring_graph`` (a layer added to the W3C widget scores; with
        none bound ``shacl_ui_baseline``), ``implemented`` (the widgets the application draws; default every widget) and ``shapes_graph_resource``. What does not depend on the node is kept
        between calls (``clear_cache()`` drops it), so asking for many nodes of one shape is fast.

        Args:
            node_shape: A ``sh:NodeShape`` of the shapes graph; its ``sh:property`` values are walked.
            property_shape, path: With ``node_shape``, one field of it: a property shape of the node shape, a path (a result key, a field's ``path``
                text, the same path in SPARQL, a ``sh:path`` term or a predicate IRI), or both when they agree. A property shape without a node shape is an error.
            focus_node: Optional node whose properties are shown (``ex:alice``). With it, the values it has at the end of each property's path
                are found in ``data_graph``, and a matcher's ``shui:dataGraphShape`` is checked against each value.
            value_node: With a ``property_shape``, one value to answer for (it need not be in the data). Not with ``focus_node``.
            role: ``"editor"`` or ``"viewer"``.
            data_graph: The graph holding ``focus_node`` or ``value_node``; required when one of them is given.

        The processor's ``entailment`` is the object the values are read under (the shapes graph's ``sh:entailment`` applies in addition); its regimes
        and reasoner settings, and the processor's ``rules``, matter only when a ``focus_node`` or ``value_node`` is given: the data graph is then the entailed one, with what the rules infer, so inferred values are
        values. The processor's ``imports_loader`` and ``follow_imports`` govern the shapes graph's (and the scoring graph's) ``owl:imports``.

        Returns:
            A ``WidgetSelection``, ``{path text: WidgetField}`` in form order Each ``WidgetField`` has the
            ``path`` (as the shapes graph writes it), the ``property_shapes`` with it, ``multi`` (True when ``focus_node`` has more than one
            value for it, None without a ``focus_node``), ``default_widget`` (the widget that does not depend on a value: the one for a new value,
            ``None`` for a property that has no widget), ``value_widgets`` (``{value: widget}`` for every value when some value gets another widget) and ``value_dependence`` (``"none"``, ``"same"``, ``"differs"`` or ``"unchecked"``). ``.unimplemented`` and
            ``.unimplemented_pinned`` list the widgets that matched or were pinned and are not implemented.

        Raises:
            ValueError: a ``focus_node`` or ``value_node`` is given with no data graph, or the
                ``node_shape`` / ``property_shape`` / ``value_node`` combination is not allowed.
        """
        from starlayer.shacl.ui.widget_selection import select_widgets

        shacl_graph = self._resolve_shacl_graph()
        if (focus_node is not None or value_node is not None) and data_graph is None:
            raise ValueError("select_widgets() needs a data_graph when a focus_node or a value_node is given.")
        return select_widgets(
            node_shape=node_shape,
            property_shape=property_shape,
            path=path,
            focus_node=focus_node,
            value_node=value_node,
            data_graph=data_graph,
            shacl_graph=shacl_graph,
            scoring_graph=self.scoring_graph,
            role=role,  # type: ignore[arg-type]
            implemented=self._implemented,
            entailment=self._entailment,
            rules=self._rules_setting(),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Find and extract", see="05.11")
    def extract_subgraph(self, data_graph: Any, *, shape: Any | None = None, focus_node: Any | None = None) -> Any:
        """The subgraph of ``data_graph`` that ``shape`` and ``focus_node`` cover, using the bound shapes graph and the
        processor's ontology graph; see :func:`starlayer.shacl.extract_subgraph`. The processor's ``entailment``, ``rules``, ``imports_loader``, ``follow_imports``
        and ``shapes_graph_resource`` are used."""
        from starlayer.shacl.subgraph_extraction import extract_subgraph

        return extract_subgraph(
            data_graph=data_graph,
            shacl_graph=self._resolve_shacl_graph(),
            shape=shape,
            focus_node=focus_node,
            entailment=self._entailment,
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
            rules=self._rules_setting(),
        )

    @documented(group="Build forms and widgets", see="05.09")
    def explain_widgets(
        self,
        *,
        property_shape: Any | None = None,
        node_shape: Any | None = None,
        path: Any | None = None,
        role: str,
        value_node: Any | None = None,
        data_graph: Any | None = None,
        widget: Any | None = None,
    ) -> Any:
        """How :meth:`select_widgets` reaches its answer for one field, a ``property_shape`` or a ``path`` of a ``node_shape`` (every property shape with that
        path): the widgets that matched, in the order selection tries them, and what happened to each, using the bound shapes graph; see
        :func:`starlayer.shacl.explain_widgets`. The processor's ``scoring_graph``, ``implemented``, ``entailment`` and ``rules`` (as for :meth:`select_widgets`) are used; ``data_graph`` is required when a
        ``value_node`` is given, and ``widget`` names the one to explain.

        Raises:
            ValueError: a ``value_node`` is given with no data graph.
        """
        from starlayer.shacl.ui.widget_selection import explain_widgets

        shacl_graph = self._resolve_shacl_graph()
        if value_node is not None and data_graph is None:
            raise ValueError("explain_widgets() needs a data_graph when a value_node is given.")
        return explain_widgets(
            property_shape=property_shape,
            node_shape=node_shape,
            path=path,
            shacl_graph=shacl_graph,
            scoring_graph=self.scoring_graph,
            role=role,  # type: ignore[arg-type]
            value_node=value_node,
            data_graph=data_graph,
            implemented=self._implemented,
            widget=widget,
            entailment=self._entailment,
            rules=self._rules_setting(),
            imports_loader=self._imports_loader,
            follow_imports=self._follow_imports,
        )

    @documented(group="Find and extract")
    def close_shape(self, shape: Any) -> Any:
        """A copy of the whole bound shapes graph (or its ``shapes_graph_resource``) in which ``shape`` and the shapes it reaches as a value node's complete
        description (``sh:node``, ``sh:qualifiedValueShape``, the members of ``sh:and`` / ``sh:or`` / ``sh:xone``) are
        ``sh:closed true``: the strict form an ``extract_subgraph`` fragment is checked against. Shapes that are not reached stay as
        they are; nothing is removed. See ``shacl.engine.shapes_graphs.close_shape`` for the exact rules. The shapes graph's ``owl:imports`` are
        resolved first, by the processor's ``imports_loader`` / ``follow_imports``; no regime is applied, since
        the shapes graph is read as it is, so there is no ``entailment`` involved."""
        shacl_graph_input = self._resolve_shacl_graph()
        return _adapter.close_shape(shacl_graph_input, shape, imports_loader=self._imports_loader, follow_imports=self._follow_imports)

    @documented(group="Find and extract")
    def extract_shapes_graph(self, shapes_graph_iri: Any, *, include_referenced: bool = False) -> Any | None:
        """Extracts the ``sh:ShapesGraph`` named ``shapes_graph_iri`` as a standalone graph (its members, with their blank-node
        closures and the declared prefixes), or ``None`` when the bound shapes graph has no such resource.

        With ``include_referenced=True`` the extract also holds every shape the members reference, so it can be validated on its
        own; without it, the extract is exactly the module's members, and a ``sh:property`` link to a property shape left behind is
        dangling."""
        return _adapter.extract_shapes_graph(self.source, shapes_graph_iri, include_referenced=include_referenced)

    @documented(group="Check and describe shapes", see="05.04")
    def meta_validate(self, *, add: Iterable[Any] = (), remove: Iterable[Any] = (), full: bool = False) -> ValidationReport:
        """Checks the bound shapes graph against SHACL's own shapes, or a proposed edit to it (``add``, ``remove``, ``full``) before it is made; see
        :func:`meta_validate`. The processor's ``meta_shapes_extra``, ``imports_loader`` and ``follow_imports`` are used. Raises ``ShapeError`` kind ``"meta"``
        when the shapes do not conform."""
        from starlayer.shacl.meta_shapes import meta_validate as _meta_validate

        return _meta_validate(shacl_graph=self.source, add=add, remove=remove, full=full, meta_shapes_extra=self.meta_shapes_extra or (),
                              imports_loader=self._imports_loader, follow_imports=self._follow_imports)

    @documented(group="Check and describe shapes", see="05.04")
    def meta_scope(self, *, add: Iterable[Any] = (), remove: Iterable[Any] = (), full: bool = False) -> Any:
        """What :meth:`meta_validate` with the same arguments covers and why; see :func:`meta_scope`."""
        from starlayer.shacl.meta_shapes import meta_scope as _meta_scope

        return _meta_scope(shacl_graph=self.source, add=add, remove=remove, full=full)

    @documented(group="Check and describe shapes", see="05.12")
    def infer_shacl_types(self) -> Any:
        """The ``rdf:type`` triples the bound shapes graph entails but does not state, as a graph; see :func:`infer_shacl_types`."""
        from starlayer.shacl.shape_types import infer_shacl_types as _infer_types

        return _infer_types(shacl_graph=self.source)

    @documented(group="Check and describe shapes", see="05.12")
    def explain_types(self) -> Any:
        """The triples :meth:`infer_shacl_types` gives, with the reasons for each; see :func:`explain_types`."""
        from starlayer.shacl.shape_types import explain_types as _explain_types

        return _explain_types(shacl_graph=self.source)

    @documented(group="Find and extract", see="05.12")
    def shapes_graph_members(self, shapes_graph_iri: Any) -> Any:
        """The shapes and other elements that belong to the ``sh:ShapesGraph`` named ``shapes_graph_iri`` in the bound shapes graph; see :func:`shapes_graph_members`."""
        from starlayer.shacl.shapes_graphs import shapes_graph_members as _members

        return _members(shapes_graph_iri, shacl_graph=self.source)

    @documented(group="Find and extract", see="05.10")
    def referenced_shapes(self, starting_points: Any) -> set[Any]:
        """The named shapes that ``starting_points`` (one shape or an iterable of them) of the bound shapes graph refer to; see :func:`referenced_shapes`."""
        from starlayer.shacl.shapes_graphs import referenced_shapes as _referenced

        return _referenced(starting_points, shacl_graph=self.source)

    @documented(group="Find and extract", see="05.10")
    def rule_dependencies(self, starting_points: Any) -> set[Any]:
        """Everything ``starting_points`` (one shape or an iterable of them) and their rules need to be copied and still run; see :func:`rule_dependencies`."""
        from starlayer.shacl.shapes_graphs import rule_dependencies as _dependencies

        return _dependencies(starting_points, shacl_graph=self.source)

    @documented(group="Find and extract", see="05.12")
    def path_values(self, focus: Any, path: Any, *, data_graph: Any) -> frozenset[Any]:
        """The value nodes at the end of ``path`` (a predicate IRI or a path written in the bound shapes graph), followed from ``focus`` through ``data_graph``; see
        :func:`path_values`. The data graph is read as :meth:`validate` reads it: the processor's ``entailment``, ``rules`` and imports settings apply, and so does the shapes graph's ``sh:entailment``."""
        from starlayer.shacl.paths import path_values as _path_values

        return _path_values(focus, path, data_graph=data_graph, shacl_graph=self.source, entailment=self._entailment, rules=self._rules_setting(),
                            imports_loader=self._imports_loader, follow_imports=self._follow_imports)

    @documented(group="Build forms and widgets", see="05.12")
    def evaluate_expression(self, expression: Any, focus: Any = None, *, data_graph: Any, scope: Mapping[Any, Any] | None = None) -> list:
        """The nodes ``expression`` of the bound shapes graph gives for ``focus`` over ``data_graph``, in order; see :func:`evaluate_expression`. The data graph is read as given: no
        entailment or rules are applied."""
        from starlayer.shacl.node_expression_api import evaluate_expression as _evaluate

        return _evaluate(expression, focus, shacl_graph=self.source, data_graph=data_graph, scope=scope)

    @documented(group="Build forms and widgets", see="05.09")
    def node_labels(self, nodes: Any, *, data_graph: Any | None = None) -> dict[Any, Any]:
        """The label of each of ``nodes`` as the forms label a value; see :func:`node_labels`. The processor's ``languages``, ``label_preference`` and
        ``subclass_of_in_shapes_graph`` are used."""
        from starlayer.shacl.form import node_labels as _node_labels

        o = self._options
        return _node_labels(nodes, shacl_graph=self.source, data_graph=data_graph, languages=o["languages"], label_preference=o["label_preference"],
                            subclass_of_in_shapes_graph=bool(o["subclass_of_in_shapes_graph"]))

    @documented(group="Build forms and widgets", see="05.09")
    def node_label(self, node: Any, *, data_graph: Any | None = None) -> Any:
        """The label of one node; see :func:`node_label` and :meth:`node_labels`."""
        return self.node_labels([node], data_graph=data_graph)[node]


def _install_option_properties() -> None:
    """One property per option: the getter reads it, the setter runs ``_check_option`` (the check the constructor runs), a value is read at the next call."""
    for name in _OPTION_DEFAULTS:
        def getter(self: StarShacl, _name: str = name) -> Any:
            return self._options[_name]

        def setter(self: StarShacl, value: Any, _name: str = name) -> None:
            before = self._options[_name]
            self._options[_name] = _check_option(_name, value)
            if _name in ("meta_shacl", "meta_shapes_extra") and getattr(self, "_built", False) and self.source is not None and self._options[_name] != before:
                try:
                    self._check_shapes_graph()  # the meta check and the compiled plan follow the setting
                except Exception:
                    self._options[_name] = before  # a value that fails leaves the processor as it was
                    raise

        getter.__name__ = name
        getter.__doc__ = f"The ``{name}`` option of this processor (see the class docstring); assign to change it, a value is read at the next call."
        setattr(StarShacl, name, property(documented(group="Settings")(getter), setter, doc=getter.__doc__))


_install_option_properties()


def __getattr__(name: str) -> Any:
    """``StarShaclSchema``, the old name of ``StarShacl``: the same class, with a DeprecationWarning."""
    if name == "StarShaclSchema":
        import warnings

        warnings.warn(
            "StarShaclSchema is renamed StarShacl; the old name will be removed",
            DeprecationWarning,
            stacklevel=2,
        )
        return StarShacl
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
