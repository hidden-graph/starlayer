"""The public SHACL API: ``validate``, ``validate_each``, ``apply_rules``, ``evaluate`` and ``StarShaclProcessor``.

Each call normalises its graphs and hands them to the native SHACL 1.2 engine (``starlayer.shacl.engine``) through
``starlayer.shacl._adapter``. ``StarShaclProcessor`` binds a shapes graph (and optionally an ontology, a data graph, a scoring
graph and an entailment regime) once and offers the same operations as methods.
"""

from __future__ import annotations

from starlayer import help_examples as _examples
from starlayer.help import documented, has_help

import sys
from collections.abc import Callable, Iterable
from typing import Any

import pyoxigraph as ox

from starlayer.errors import ExecutionError, reraise_unless
from starlayer.graph.entailment import star_entailment
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.graph.show import plain, showable
from starlayer.shacl import _adapter
from starlayer.shacl.candidates import Candidates
from starlayer.shacl.engine.terms import RDF, SH, BlankNode, n3
from starlayer.shacl.form import StarForm
from starlayer.shacl.normalization import normalize_to_starlayer_graph
from starlayer.shacl.results import RulesResult, ValidationReport
from starlayer.shacl.ui.widget_selection import EVERY_WIDGET, WidgetSelection
from starlayer.shacl.validation_modes import ValidationMode
from starlayer.shacl.value_check import ValueCheck
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader



@documented(see="05.01")
def validate(
    data_graph: Any,
    shacl_graph: Any | None = None,
    *,
    mode: str | ValidationMode | None = None,
    meta_shapes_extra: Iterable[Any] = (),
    data_graph_iri: Any | None = None,
    shapes_graph_resource: Any | None = None,
    shapes_graph_iri: Any | None = None,
    specification_graph: Any | None = None,
    include_used_configuration: bool = False,
    build: str | None = None,
    **kwargs: Any,
) -> ValidationReport:
    """Validates ``data_graph`` against ``shacl_graph`` per SHACL 1.2 and returns a ``ValidationReport``.

    Args:
        data_graph: The RDF data to validate: a ``StarGraph`` / ``StarDataset`` (used as it is) or a
            ``pyoxigraph.Store``. It is never changed unless ``inplace=True``.
        shacl_graph: The shapes graph. ``None`` reads the shapes from ``data_graph`` itself.
        mode: A named preset of options (``"validation"``, ``"rules"`` or ``"debug"``); any of its options can be overridden per
            call through ``**kwargs``.
        meta_shapes_extra: Extra graphs for the shapes-about-shapes check when ``meta_shacl=True``.
        data_graph_iri, shapes_graph_iri: Recorded as ``sh:usedDataGraph`` / ``sh:usedShapesGraph`` on the ``sh:ValidationActivity`` that generated the report; each defaults
            to the graph's own identifier when that is an IRI.
        shapes_graph_resource: Validate against a named ``sh:ShapesGraph`` module of ``shacl_graph`` (its IRI becomes
            ``sh:usedShapesGraph``), or, for an IRI that is not a module of it, only tag the report with that IRI.
        specification_graph: Lets Profiling derive ``dcterms:conformsTo`` from the derived ``sh:conformsToShapesGraph``.
        include_used_configuration: Also record the options in effect (``sh:usedConfiguration`` on that activity).
        build: What to write in this call. ``None`` (the default): the results only; the report graph is written when ``report_graph`` is first
            read, and the text when ``report_text`` is. ``"graph"``: write the graph now. ``"text"``: write the graph and the text now (the
            text's provenance lines come from the graph). Ask for what you know you will read; the graph and the text are the same either
            way. What the report holds is collected in this call whichever is asked for, so a graph written later never reads the shapes
            or the data graph again.
        **kwargs: Option overrides (a ``StarShaclProcessor``'s ``allow_warnings`` / ``allow_infos`` can also be bound at construction and
            are overridden by the same keyword here): ``entailment``, ``inplace``, ``meta_shacl``, ``rules`` (None: run rules when the shapes
            declare ``sh:entailment``; True: always; False: never; ``advanced`` is deprecated for it), ``allow_warnings``, ``allow_infos``,
            ``abort_on_first`` and ``subclass_of_in_shapes_graph`` (default ``False``: SHACL 1.2 Core's
            optional parameter; ``True`` reads ``rdfs:subClassOf`` for ``sh:class``, ``sh:targetClass``, implicit class targets,
            ``sh:rootClass`` and ``shnex:instancesOf`` from the shapes graph as well as the data graph, ``rdf:type`` from the data graph
            only), ``imports_loader`` and ``follow_imports`` (the shapes graph's ``owl:imports``, below). An unknown option is a ``TypeError``; ``engine``, ``timeout``, ``cache`` and ``ont_graph``
            are unknown here, since they are settings of the ``entailment`` object.

            ``entailment`` is a ``starlayer.graph.StarEntailment``, or a regime IRI such as ``ENTAILMENT.RDFS`` or an iterable of them (the shared
            default object of that regime set). The object holds the regimes, the ontology graph (its triples, and those of the ontologies it imports, are part of the
            graph validated, as if merged into ``data_graph`` by hand: a constraint a triple only the ontology holds satisfies passes, and an
            ontology node can be targeted and validated; ``data_graph`` itself is not changed), the ``engine`` (``"hermit"`` or ``"rustdl"``) and
            ``timeout`` of the ``OWL-Direct`` regime, ``cache`` (when the entailed copy it keeps is made again) and the ``imports_loader`` and
            ``follow_imports`` (``True`` by default) that govern the ``owl:imports`` of the ONTOLOGY graph only (see ``StarEntailment``).

            There are three owners of imports, each with its own switch and its own loader (the loader is called with the IRI as a ``NamedNode`` and,
            when it declares ``kind``, ``kind="graph"``), and no loader stands in for another. The SHAPES graph's imports (the data graph's, when
            ``shacl_graph`` is ``None``) are followed when the ``follow_imports`` keyword of this call is true (``None``: true; SHACL asks a processor to
            follow them) with its ``imports_loader`` keyword, and not read, with nothing raised, when it is false. The ontology graph's are the
            ``entailment`` object's. The DATA graph's imports are its own: they are part of the graph validated when ``data_graph.follow_imports``
            is true (read with the data graph's own ``imports_loader``) and are not read, with or without a regime, otherwise.
            Every import read is resolved before the run starts, and every one must end up a subject of the
            graph, or the call raises one error that lists them all: ``ExecutionError`` kind ``"import"`` (``error.unresolved`` lists the IRIs):
            no loader, a loader that returns ``None`` or a graph without the IRI, and a loader that raises (wrapped) are all that error. An import
            of an ontology StarLayer has built in (``sh:``, SHACL UI, SHACL-SHACL, SKOS) needs no loader; an ``owl:imports`` object that is not an IRI is a
            ``ShapeError``. The shapes graph and ontology graph are extended with what they import. The entailed copy is the one the object keeps for the store, shared with every
            call and class given that object. The ``sh:entailment`` of the shapes graph adds its regimes for the run alone and never changes the object.

    Returns:
        A ``ValidationReport``: ``conforms``, ``report_graph`` (an ``StarGraph``) and ``report_text``, ``data_graph`` (the caller's graph when
        ``inplace=True``, else ``None``) and ``diagnostics``.
    """
    return _adapter.validate(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        entailment=kwargs.get("entailment"),
        mode=mode,
        options=kwargs,
        meta_shapes_extra=meta_shapes_extra,
        data_graph_iri=data_graph_iri,
        shapes_graph_iri=shapes_graph_iri,
        shapes_graph_resource=shapes_graph_resource,
        specification_graph=specification_graph,
        include_used_configuration=include_used_configuration,
        build=build,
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
                "validate a single graph with validate(graph, shacl_graph); to validate several graphs one by one, add them to "
                "a StarDataset, one graph per name, for example ds = StarDataset(); ds.graph('urn:g:1').extend(graph_1) "
                "(from a mapping: for name, g in graphs.items(): ds.graph(name).extend(g)), then validate_each(ds, shacl_graph)"
            )
    default = dataset.default_graph
    return ([(None, default)] if len(default) else []) + [
        (name, dataset.graph(name)) for name in sorted(dataset.graph_names(), key=str)
    ]


@documented(see="05.01")
def validate_each(
    dataset: Any,
    shacl_graph: Any | None = None,
    **kwargs: Any,
) -> dict[Any, ValidationReport]:
    """Validates each graph of ``dataset`` on its own against the same ``shacl_graph``; the shapes are parsed once
    for the whole batch. ``kwargs`` are those of :func:`validate`.

    The result is keyed by graph name, plus ``None`` for the default graph when it holds any triples. Only a ``StarDataset``
    (or a ``pyoxigraph.Store``) is taken, so every graph has a name to be reported under; validating the dataset *as a whole* is
    :func:`validate`, which sees the union of its graphs."""
    items = _each_items(dataset)
    with _adapter.shared_plans():
        return {key: validate(data_graph, shacl_graph, **kwargs) for key, data_graph in items}


@documented(see="05.13")
def evaluate(
    data_graph: Any,
    shacl_graph: Any | None = None,
    *,
    entailment: Any | None = None,
    focus_nodes: Any | None = None,
    properties: Any | None = None,
    rules_entailment: bool = False,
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
        entailment: As for :func:`validate`: a ``StarEntailment`` (regimes, ontology graph, ``OWL-Direct`` engine and timeout, ``cache``, imports
            settings), or a regime IRI or an iterable of them. Applied together with the shapes graph's own ``sh:entailment`` before evaluating.
        focus_nodes: Restrict evaluation to these focus nodes (``None``: every node the shapes target).
        properties: Restrict evaluation to property shapes with one of these ``sh:path`` IRIs (``None``: all).
        rules_entailment: Also run the rules the shapes graph names in ``sh:entailment`` first.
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
        rules_entailment=rules_entailment,
        validate=validate,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.08")
def apply_rules(
    data_graph: Any,
    shacl_graph: Any | None = None,
    include_source_rule_provenance: bool = False,
    rule_set: Any | None = None,
    **kwargs: Any,
) -> RulesResult:
    """Executes the SHACL rules of ``shacl_graph`` over ``data_graph`` until nothing new is inferred, and returns what they inferred.

    The rules run on an overlay over the data, so a rule sees what another inferred and ``data_graph`` is not copied or changed.
    Nothing is validated: to check the outcome, call ``validate(data_graph, shacl_graph, rules=True)`` (the rules, then a
    validation of the data with what they inferred, against the same shapes), or validate the data together with
    ``result.inferred_graph`` against any shapes you choose (they need not be the shapes that hold the rules).

    Covers ``sh:TripleRule`` and ``sh:SPARQLRule`` (shape-attached, in rule sets, or global) and ``sh:sourceRule`` provenance.

    Args:
        data_graph: The data the rules run over: an Oxigraph-backed graph.
        shacl_graph: The shapes graph holding the rules; ``None`` reads them from ``data_graph``.
        include_source_rule_provenance: Record, for every inferred triple, a reifier ``_:r rdf:reifies <<( s p o )>>`` with
            ``_:r sh:sourceRule <rule>`` (Inference Rules section 9).
        rule_set: Run only the rules of this ``sh:RuleSet`` (an IRI, or an iterable of IRIs).
        **kwargs: Only the options of :func:`validate` that rule execution uses: ``entailment`` (as for :func:`validate`: the regimes the
            rules match over, together with the shapes graph's own ``sh:entailment``, and, in the same object, the ontology graph, the reasoner's
            ``engine``, ``timeout`` and ``cache`` and the ``imports_loader`` / ``follow_imports`` of the ontology's imports), ``imports_loader`` and
            ``follow_imports`` (the shapes graph's ``owl:imports``, as for :func:`validate`),
            ``subclass_of_in_shapes_graph`` (also for the rules' class targets), ``meta_shacl`` and the named ``meta_shapes_extra``, and the rule limits
            ``max_iterations`` (default 1000: more iterations than that without reaching a fixpoint raise an ``ExecutionError`` of kind ``"limit"``)
            and ``max_triples`` (default 5,000,000: more inferred triples than that raise an ``ExecutionError`` of kind ``"limit"``;
            an inferred triple costs about 1.3-1.9 KB, so a million is about 1.3 GB; ``None`` removes the cap; a non-int or negative value is refused).
            An option that only describes a validation (``allow_warnings``, ``allow_infos``, ``abort_on_first``,
            ``include_used_configuration``, ``rules``, ...) is a ``TypeError`` naming ``validate()``.
            On a ``StarShaclProcessor`` the constructor's values of the options above are the defaults, and a keyword here
            overrides them; its validation defaults are not applied.

    Returns:
        A ``RulesResult``: ``inferred_graph`` holds only the triples the rules produced (and the ``sh:sourceRule`` reifiers).
    """
    return _adapter.apply_rules(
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
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> tuple[Any, ...]:
    """The nodes ``shape`` targets in ``data_graph``, in declaration order and without duplicates: the nodes ``validate()``
    reports on for that shape (``sh:targetNode``, including a node expression, ``sh:targetClass`` with subclasses,
    ``sh:targetSubjectsOf``, ``sh:targetObjectsOf``, ``sh:targetWhere``, data-graph ``sh:shape`` and implicit class targets).

    ``shacl_graph=None`` reads the shapes from ``data_graph``. The shapes graph's own ``sh:entailment`` and ``entailment`` (as for
    :func:`validate`: a ``StarEntailment``, or a regime IRI or an iterable of them) are applied first, over the data graph and the object's ontology
    graph, without changing either. ``imports_loader`` and ``follow_imports`` are those of the shapes graph's ``owl:imports`` as for :func:`validate`
    (``None``: followed, with the given loader); the object's are the ontology's. ``subclass_of_in_shapes_graph=True``
    reads the ``rdfs:subClassOf`` triples of ``sh:targetClass`` and implicit class targets from the shapes graph too, as the option of that name
    does in :func:`validate`."""
    return _adapter.target_nodes(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        shape=shape,
        entailment=entailment,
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
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> tuple[Any, ...]:
    """The shapes that target ``node`` in ``data_graph``: the shapes ``validate()`` checks it against, so the reverse of
    :func:`target_nodes` (``node in target_nodes(shape=s)`` exactly when ``s in target_shapes(node=node)``). A deactivated shape is not
    included. ``shacl_graph=None`` reads the shapes from ``data_graph``, and the other options are those of :func:`target_nodes`. A
    form-building application uses this to pick the shapes of a node."""
    return _adapter.target_shapes(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        node=node,
        entailment=entailment,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


@documented(see="05.09")
def candidate_values(
    shapes_graph: Any,
    property_shape: Any,
    data_graph: Any,
    *,
    focus: Any | None = None,
    only_valid: bool = False,
    subclass_of_in_shapes_graph: bool = False,
) -> Candidates:
    """What a form can offer for the field of ``property_shape``: the values its constraints name (``sh:in``, ``sh:hasValue``) or the
    nodes of its ``sh:class`` / ``sh:rootClass``, subclasses included, as a ``Candidates``. Constraints that name values intersect;
    ``sh:or`` unites its alternatives; ``subclass_of_in_shapes_graph`` is as for :func:`validate`.

    With ``only_valid=True`` (it needs ``focus``) each candidate is tried as the only value of the property of ``focus``, on a
    scratch copy of the data, and kept when ``property_shape`` then conforms; the property's path must be a predicate or an inverse
    predicate. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shapes_graph``."""
    return _adapter.candidate_values(
        data_graph=data_graph,
        shacl_graph=shapes_graph,
        property_shape=property_shape,
        focus=focus,
        only_valid=only_valid,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
    )


@documented(see="05.09")
def value_form(shapes_graph: Any, property_shape: Any) -> str:
    """How the value of the field of ``property_shape`` is held: ``"single"`` (one term), ``"list"`` (the value must be an RDF list) or
    ``"single-or-list"`` (the shape allows either), read from the shape's own constraints: ``sh:node`` / ``sh:and`` to a shape that
    describes a list (``shsh:ListShape``, ``sh:class rdf:List``, the SHACL 1.2 list constraints), ``sh:or`` / ``sh:xone`` with both kinds
    of alternative. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shapes_graph``."""
    return _adapter.value_form(shacl_graph=shapes_graph, property_shape=property_shape)


@documented(see="05.09")
def check_value(
    shapes_graph: Any,
    property_shape: Any,
    focus: Any,
    value: Any,
    data_graph: Any,
    *,
    subclass_of_in_shapes_graph: bool = False,
) -> ValueCheck:
    """Whether ``value`` would be accepted for the field of ``property_shape`` of ``focus``, as a ``ValueCheck``.

    On a scratch copy of ``data_graph`` ``value`` replaces the current values of the property of ``focus``, and ``focus`` is validated
    against ``property_shape`` only (as ``candidate_values(only_valid=True)`` does); ``data_graph`` is not changed. ``value`` is one
    pyoxigraph term (a list is a term the caller built). The property's path must be a predicate or an inverse predicate, else a
    ``ValueError``; so it is for a ``property_shape`` that is not a property shape of ``shapes_graph``."""
    return _adapter.check_value(
        data_graph=data_graph,
        shacl_graph=shapes_graph,
        property_shape=property_shape,
        focus=focus,
        value=value,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
    )


@documented(see="05.09")
def build_form(
    *,
    node_shape: Any,
    shapes_graph: Any,
    data_graph: Any | None = None,
    scoring_graph: Any | None = None,
    role: str = "editor",
    implemented: Any = EVERY_WIDGET,
    suggestions: bool = False,
    only_valid: bool = False,
    inferred_graph: Any | None = None,
    placement: Any | None = None,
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
    ``FormField.candidates`` with ``candidate_values`` (never by default: it costs; with ``only_valid=True`` they are tried on the node, so they
    come with ``load_data``); ``shui:suggestedValues`` are always in ``suggested``. ``inferred_graph`` is a graph of derived triples
    (``RulesResult.inferred_graph``): a value found only there has source ``"inferred"``; stored values come from ``data_graph`` alone.
    ``entailment`` (a regime IRI such as ``ENTAILMENT.RDFS``, an iterable of them, a ``StarEntailment``, or None for none) lets the form view the entailed graph: the closure of ``data_graph``
    (with the regimes its shapes graph declares with ``sh:entailment``) is computed once, here, and the triples it adds that ``data_graph`` does not store are handed to the form exactly as ``inferred_graph`` is
    (merged with it when both are given): they select fields by class (an entailed ``rdf:type``, so ``rdfs:subClassOf`` is reasoned over), their values are shown with source ``"inferred"`` and are not editable, and ``sh:values`` /
    ``sh:defaultValue`` are computed over the data, the closure, the object's ``ont_graph`` (and what its imports load) and, when the data graph's own ``follow_imports`` is true, its imports, the way ``evaluate()`` computes them, so an expression can reach into the ontology; those triples are read as inferred ones (a value found only there is ``"inferred"``). Stored values stay ``"stored"`` and editable; editing writes the stored data only, never an entailed triple. The closure is the kept copy of the
    ``StarEntailment`` (shared with ``validate()`` and ``query()`` given the same object), and its ``owl:imports`` rules apply: an unresolved import raises ``ExecutionError`` of kind ``"import"`` from ``build_form()``.
    ``imports_loader`` and ``follow_imports`` are those of the shapes graph's ``owl:imports`` when the closure is computed (``None``: followed, with the given loader; read only
    when the data graph is entailed, as the closure is), as for :func:`validate`.
    The form keeps no entailment: ``load_data()`` and ``search()`` read as they do for ``inferred_graph``, and a ``data_graph`` given to ``load_data()`` that differs from the one the form was built on is read as it is, with the inferred triples the form was built with.
    With no ``entailment`` and no ``sh:entailment`` in the shapes graph, the form is what it was before this option.
    ``placement`` is a callable ``field -> sort key`` that replaces the Core ordering of fields within a section and of the sections (the
    section of the first field in key order comes first); the default is the Core rule: ungrouped fields first by their ``sh:order``, then
    groups by the group's ``sh:order`` (``shui:defaultOrder`` when it has none, then last), then fields by their own order, ties by ``sh:name``
    text then path text.

    ``sh:values`` outputs and, for a field with no other value, ``sh:defaultValue`` outputs are evaluated at the node over the data graph (the node
    need not be a target of the shape). With an ``inferred_graph`` or an ``entailment`` everything is read from the data and the inferred triples together (values, computed values, the widgets, candidates, ``check()``); a value is ``stored`` when the data graph has it and ``inferred`` when only the inferred triples do. ``stsh:formHeldBy`` / ``stsh:formOnlyFor`` on a property shape are applied by ``populate_form`` (the blank form has every field). rdflib
    graphs or terms are a ``TypeError`` naming ``StarGraph.from_rdflib``."""
    return _adapter.build_form(
        node_shape=node_shape,
        shapes_graph=shapes_graph,
        data_graph=data_graph,
        scoring_graph=scoring_graph,
        role=role,
        implemented=implemented,
        suggestions=suggestions,
        only_valid=only_valid,
        inferred_graph=inferred_graph,
        placement=placement,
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


class _Unset:
    """The type of ``_UNSET``: "not given", for a parameter where ``None`` is a real value."""

    def __repr__(self) -> str:
        return "<not set>"


# "Not set" where ``None`` means something: ``entailment=None`` on a call means no regime (and the default imports settings).
# A call that says ``None`` must be able to beat a constructor value.
_UNSET: Any = _Unset()

# What a StarShaclProcessor can bind at construction, as defaults of the calls that use them (stored as same-named attributes;
# ``None`` = not set). Three groups, by where they apply:
# - validation options (``validate()`` and the other calls that check or target against the shapes): keys of the call's ``**kwargs``;
# - the named parameter of ``validate()`` and ``apply_rules()`` that says how the shapes graph is read;
# - the limit of rule execution (``apply_rules()`` only).
# ``apply_rules()`` takes the ``_RULES_DEFAULTS`` among them: the options that only describe a validation stay out.
# Precedence, lowest first: built-in default, constructor, ``mode=`` preset, keyword on the call.
# The regimes, the ontology graph, the reasoner's engine and timeout, the cache mode and the imports settings are not among them: they are
# the settings of the one ``StarEntailment`` the processor holds (``entailment``), which a call replaces as a whole.
_VALIDATION_DEFAULTS = (
    "allow_warnings",
    "allow_infos",
    "meta_shacl",
    "subclass_of_in_shapes_graph",
)
_SHAPES_GRAPH_DEFAULTS = ("meta_shapes_extra",)
_RULE_LIMIT_DEFAULTS = ("max_iterations", "max_triples")
_NONE_IS_A_VALUE = frozenset({"max_triples"})  # constructor options where None is a real value (no cap), unset is _UNSET
_RULES_DEFAULTS = (
    "meta_shacl",
    "subclass_of_in_shapes_graph",
    *_SHAPES_GRAPH_DEFAULTS,
    *_RULE_LIMIT_DEFAULTS,
)
_CONSTRUCTOR_OPTIONS = _VALIDATION_DEFAULTS + _SHAPES_GRAPH_DEFAULTS + _RULE_LIMIT_DEFAULTS


# The processor options that ``validate(include_used_configuration=True)`` also records, under these ``slopt:`` names, and the fields of the
# processor's ``StarEntailment`` that it records. A test checks every name here against what a run records, so the two views cannot drift
# apart. The rest of the recorded names are per call (abortOnFirst, maxValidationDepth, rules, conformanceDisallows, inplace); the rest of
# the settings below are not recorded. ``entailment`` is recorded under the same name; ``engine``, ``timeout`` and ``cache`` only when OWL-Direct is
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
    "cache": "cache",
}

_SETTINGS_OPTIONS = (
    "allow_warnings",
    "allow_infos",
    "meta_shacl",
    "max_iterations",
    "max_triples",
    "subclass_of_in_shapes_graph",
)


@has_help(groups=("Validate and infer", "Build forms and widgets", "Find and extract", "Imports", "Settings", "As data"), default_groups={"refresh_imports": "Imports"})
@showable
class StarShaclProcessor:
    """A shapes graph (and optionally an ontology graph, a default data graph, a scoring graph and an entailment regime), bound once,
    to validate, run rules against, or evaluate node expressions over any number of data graphs.

    Construct one per shapes set (``person_processor = StarShaclProcessor(person_shapes)``), then call ``validate`` / ``apply_rules`` /
    ``evaluate`` with whatever data graph you are checking. ``select_widgets`` needs no data graph: it chooses SHACL 1.2 UI widgets
    from the shapes graph alone. Shape-driven subgraph extraction is the plain function ``starlayer.shacl.extract_subgraph()``.

    ``entailment`` is a ``starlayer.graph.StarEntailment``, or a regime IRI (``ENTAILMENT.RDFS``) or an iterable of them (the shared default
    object of that regime set), and is the default of every call. The object holds everything that shapes the closure: the regimes, the
    ontology graph, the OWL-Direct ``engine`` and ``timeout``, the ``cache`` mode and the ``imports_loader`` / ``follow_imports`` that resolve
    the ``owl:imports`` of the ONTOLOGY graph (and nothing else). ``validate()``, ``validate_each()``,
    ``apply_rules()``, ``evaluate()``, ``target_nodes()`` and the other calls take ``entailment=`` too: a value given on a call REPLACES the
    processor's object as a whole for that call only (nothing is merged, the ontology's imports settings included); ``entailment=None`` means no regime
    and no setting of the call's own, and not giving it means the processor's.

    **Imports of the shapes graph (#226).** ``follow_imports`` (a bool, ``True`` by default: SHACL asks a processor to follow the ``owl:imports``
    closure of the shapes graph) and ``imports_loader`` are the processor's own, separate from the entailment object's (the ontology) and from the data
    graph's (its own ``follow_imports`` and loader). With ``follow_imports=True`` every ``owl:imports`` of the shapes graph (the data graph's, when a call
    gives no shapes graph and it is its own shapes graph) is loaded by ``imports_loader`` and merged into the shapes, or the call raises
    ``ExecutionError`` kind ``"import"`` with the IRIs on ``unresolved``; the built-in ontologies (``sh:``, SHACL UI, SHACL-SHACL, SKOS) need no loader.
    With ``follow_imports=False`` the imports are not read and nothing is raised. Every call that reads the shapes graph takes ``imports_loader=`` and
    ``follow_imports=`` (``None``: the processor's) to replace them for that call only. Both are properties and can be assigned; a new value is read
    at the next call. The shapes graph's own ``sh:entailment`` applies in every case
    (SHACL 1.2 Core), on top of whatever regime the object selects, for that run alone: it never changes the object. The entailed copy of the
    data is kept by the object per store and per set of regimes, so every class and call given the same object (``query()``,
    ``StarRuleSet``, another processor) shares it, and it stays until the data is written to (the object's ``cache`` as for ``query()``).

    **A bad shapes graph is refused when the processor is built.** With a ``shacl_graph``, the constructor reads and compiles the
    shapes (every ``ShapeError`` that reading them can raise, constraint parameters included) and, with ``meta_shacl=True``, runs the
    meta-SHACL check (``ShapeError`` of kind ``"meta"``); ``validate()`` reuses the compiled plan and the check's result. See ``__init__`` for what
    is still found only at evaluation time, for ``owl:imports``, and for a shapes graph that changes afterwards. A processor with no
    shapes graph is not checked. This applies to every use of the processor (``evaluate()``, ``apply_rules()`` and
    ``select_widgets()`` included); the module-level ``validate()`` and ``apply_rules()`` still check per call.

    The options that describe the shapes graph, or are safety limits, are usually the same on every call, so they can be bound at
    construction as defaults (``_CONSTRUCTOR_OPTIONS``); a call passing the same keyword overrides them, including with the value
    that looks like the built-in default (``meta_shacl=False`` beats a constructor ``True``). Precedence, lowest first: built-in
    default, constructor, ``mode=`` preset, call keyword. A preset names only what it changes, so it never undoes a constructor
    value.

    - ``allow_warnings``, ``allow_infos``: ``validate()`` only (``apply_rules()`` validates nothing and
      refuses them). ``meta_shacl``, ``subclass_of_in_shapes_graph``: ``validate()`` and
      ``apply_rules()``. ``subclass_of_in_shapes_graph=True`` (built-in: ``False``) is the SHACL 1.2 Core parameter of that name:
      ``rdfs:subClassOf`` triples for ``sh:class``, ``sh:targetClass``, implicit class targets and ``sh:rootClass`` are read from
      the shapes graph as well as the data graph (``rdf:type`` from the data graph only).
    - ``meta_shapes_extra``: how the shapes graph is checked, for ``validate()`` and ``apply_rules()``.
    - ``max_iterations``: ``apply_rules()`` only (built-in: 1000; an ``int``, not negative, zero allowed; ``None`` in the constructor is the default, ``None`` on a call is a ``TypeError``).
    - ``max_triples``: ``apply_rules()`` only (built-in: 5,000,000 inferred triples; ``None`` removes the cap).

    ``target_nodes()`` takes ``subclass_of_in_shapes_graph`` (its default is the constructor's value, a keyword overrides it), since
    it answers what ``validate()`` targets; ``evaluate()``, ``select_widgets()``, ``close_shape()`` and ``extract_shapes_graph()``
    use none of them: they never took these options. An unset ``None`` default is the unbound state; where ``None`` is a real value the parameter's
    default shows as ``<not set>`` (a call's ``entailment``).
    """

    def __init__(
        self,
        shacl_graph: Any | None = None,
        *,
        data_graph: Any | None = None,
        scoring_graph: Any | None = None,
        implemented: Iterable[Any] | None = EVERY_WIDGET,
        entailment: Any | None = None,
        imports_loader: StarLoader | None = None,
        follow_imports: bool = True,
        allow_warnings: bool | None = None,
        allow_infos: bool | None = None,
        meta_shacl: bool | None = None,
        meta_shapes_extra: Iterable[Any] | None = None,
        max_iterations: int | None = None,
        max_triples: int | None = _UNSET,  # type: ignore[assignment]
        subclass_of_in_shapes_graph: bool | None = None,
    ) -> None:
        """Bind the shapes, default data and scoring graphs for validation.

        The keyword-only options after ``entailment`` are defaults of the calls that use them (see the class docstring for which);
        a call's own keyword overrides them. ``None`` means not set (the built-in default applies).
        ``subclass_of_in_shapes_graph`` (``None``: built-in ``False``) makes ``validate()`` and ``apply_rules()`` read
        ``rdfs:subClassOf`` from the shapes graph too, as in :func:`validate`.
        ``entailment`` is a ``StarEntailment`` or the shorthand for one (a regime IRI or an iterable of them); the ontology graph, the
        ``OWL-Direct`` ``engine`` and ``timeout``, the ``cache`` mode and the ontology's ``imports_loader`` / ``follow_imports`` are its settings, so
        two classes that should share one entailed copy are given the one object. A bad regime is refused here.
        ``imports_loader`` and ``follow_imports`` are the processor's own, for the shapes graph's ``owl:imports`` (see the class docstring);
        ``follow_imports`` must be a bool and ``imports_loader`` callable or ``None``.
        ``meta_shapes_extra`` is read once, so a generator works.
        ``implemented`` (the widget IRIs the application draws) is the default of the widget calls (``select_widgets``,
        ``explain_widgets``, ``build_form``). Not giving
        ``implemented`` means the application implements every widget; ``None`` or an empty collection means it implements none. A call's
        ``implemented=`` replaces the constructor's, and a call that does not give it uses the constructor's. ``implemented`` is read
        once, so a generator works.

        Every graph is optional. A foreign graph is converted to an Oxigraph-backed one, and the conversion is run once here so
        that a graph that cannot be bound fails at construction. ``entailment`` is not a graph: it holds the entailment regimes and their
        settings.

        **A bad shapes graph fails here, not at the first ``validate()``.** With a ``shacl_graph``, the shapes are read and
        compiled once at construction (the compiled plan is kept and ``validate()`` reuses it): every ``ShapeError`` from reading
        the shapes is raised by the constructor (a node shape with ``sh:path``, a ``sh:property`` value without ``sh:path``, a
        removed SHACL-AF construct, a malformed list, regex or flag, a constraint parameter of the wrong kind such as
        ``sh:minCount "many"``, whether or not any data has a focus node for it). With ``meta_shacl=True`` the meta-SHACL check
        also runs here (``ShapeError`` of kind ``"meta"``), once; ``validate()`` does not repeat it. The processor's ``imports_loader`` /
        ``follow_imports`` are used: ``owl:imports`` the shapes graph declares that are not in it, with no loader given, do
        not raise here (a call may still pass a loader), the shapes are then read at the first ``validate()`` as before. A
        call's ``meta_shacl=True`` on a processor built without it runs the check at that call (and is remembered).
        What is still found only when a focus node reaches it: node expressions (``sh:values``, ``sh:expression``, target
        expressions), the text of SPARQL queries, the validators of SPARQL-based components, and anything that depends on the
        data. ``shacl_graph`` set later is checked at the assignment; a shapes graph the caller edits in place is read again
        at the next ``validate()`` (so an error it introduces comes from there). A processor with no ``shacl_graph`` is not
        checked.
        """
        self._sources: dict[str, Any] = {
            "shacl_graph": shacl_graph,
            "data_graph": data_graph,
            "scoring_graph": scoring_graph,
        }
        for bound_name in self._sources:  # fail at construction, not at first use, for a graph that cannot be bound
            self._bound(bound_name)
        self._checked = _adapter.CheckedShapes()
        self.implemented = implemented if implemented is EVERY_WIDGET or implemented is None else tuple(implemented)
        self.entailment = entailment  # (the property: kept as the StarEntailment it stands for)
        self._imports_loader = None
        self._follow_imports = True
        self.imports_loader = imports_loader
        self.follow_imports = follow_imports
        self.allow_warnings = allow_warnings
        self.allow_infos = allow_infos
        self.meta_shacl = meta_shacl
        self.meta_shapes_extra = None if meta_shapes_extra is None else tuple(meta_shapes_extra)
        if max_iterations is not None:  # None: use the default (1000)
            _adapter.check_max_iterations(max_iterations)
        self.max_iterations = max_iterations
        if max_triples is not _UNSET:
            _adapter.check_max_triples(max_triples)
        self.max_triples = max_triples
        self.subclass_of_in_shapes_graph = subclass_of_in_shapes_graph
        self._check_shapes_graph()

    def _show(self, terms: Any) -> dict[str, Any]:
        """The settings that ``to_dict()`` and ``to_json()`` write: how many triples each bound graph has (None for one not bound), the entailment object
        (always its own description: regimes, ontology graph, engine, timeout, cache, the ontology's imports settings), the shapes graph's imports settings
        (``follow_imports``, ``imports_loader``), the widgets the application implements, and each option as bound (None: not set). The graphs themselves are shown with ``serialize()``."""
        graphs = {name: None if self._sources[name] is None else len(self._bound(name)) for name in self._sources}
        options = {name: getattr(self, name) for name in _SETTINGS_OPTIONS}
        loader = self._imports_loader
        options["follow_imports"] = self._follow_imports
        options["imports_loader"] = None if loader is None else getattr(loader, "__qualname__", type(loader).__name__)
        options["max_triples"] = None if self.max_triples is _UNSET else "no cap" if self.max_triples is None else self.max_triples  # unset, or explicitly no cap
        out: dict[str, Any] = {
            "graphs": graphs,
            "entailment": self.entailment._show(terms),
            "implemented": "every widget" if self.implemented is EVERY_WIDGET else plain(self.implemented, terms),
            **{name: plain(value, terms) for name, value in options.items()},
        }
        out["meta_shapes_extra"] = None if self.meta_shapes_extra is None else len(self.meta_shapes_extra)
        return out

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

    def refresh_imports(self) -> StarShaclProcessor:
        """Load the imports of the shapes graph again. They are fetched once and kept: a change to the shapes graph merges what was fetched again and asks the
        loader only for an import that is new. Call this when you know the imported documents themselves have changed. Returns this object."""
        from starlayer.graph.imports import clear_cached_imports

        clear_cached_imports(self.shacl_graph)
        self._checked = _adapter.CheckedShapes()  # the plan was compiled over the shapes as they were resolved
        return self

    def _call_imports(self, imports_loader: StarLoader | None, follow_imports: Any) -> dict[str, Any]:
        """The shapes graph's imports settings of one call: the call's keyword where it is given (``None``: not given), else the processor's."""
        from starlayer.graph.imports import check_imports_loader

        check_imports_loader(imports_loader)
        if follow_imports is not None and not isinstance(follow_imports, bool):
            raise TypeError(f"follow_imports must be True, False or None, not {type(follow_imports).__name__}: {follow_imports!r}")
        return {
            "imports_loader": self._imports_loader if imports_loader is None else imports_loader,
            "follow_imports": self._follow_imports if follow_imports is None else follow_imports,
        }

    def _call_entailment(self, given: Any) -> StarEntailment:
        """The object of one call: the call's (replacing the processor's as a whole; ``None`` is no regime), else the processor's."""
        return self._entailment if given is _UNSET else star_entailment.resolve(given)

    def _check_shapes_graph(self) -> None:
        """Read and compile the bound shapes graph (``ShapeError``), and run the meta-SHACL check when ``meta_shacl`` is bound
        (``ShapeError`` of kind ``"meta"``, before the compile), so a bad shapes graph is refused when it is bound; ``validate()`` reuses both results.

        The processor's ``imports_loader`` / ``follow_imports`` decide the imports. Unsatisfied ``owl:imports`` with no loader skip the check (a call may still
        bring a loader): the shapes are read at the first ``validate()``."""
        shapes = self.shacl_graph
        self._checked = _adapter.CheckedShapes()
        if shapes is None:
            return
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
            checked.check_meta(shapes, self.meta_shapes_extra or ())
        checked.compile(shapes, resolved)
        self._checked = checked

    def _widget_option(self, name: str, value: Any) -> Any:
        """A widget call's ``implemented``: the call's value, else the constructor's. ``None`` in a call is a real value (nothing is
        implemented), so "not given" is ``_UNSET``; ``EVERY_WIDGET`` in a call overrides a bound list."""
        return getattr(self, name) if value is _UNSET else value

    def _option_defaults(self, names: Iterable[str] = _CONSTRUCTOR_OPTIONS) -> dict[str, Any]:
        """The constructor options among ``names`` that are set, to merge under a call's options."""
        values = {name: getattr(self, name) for name in names}
        return {
            name: value
            for name, value in values.items()
            if value is not _UNSET and (value is not None or name in _NONE_IS_A_VALUE)
        }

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
    def shacl_graph(self) -> Any | None:
        """The shapes graph, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``)."""
        return self._bound("shacl_graph")

    @shacl_graph.setter
    def shacl_graph(self, value: Any | None) -> None:
        """Rebind the shapes graph, checked as at construction; a graph that fails leaves the processor as it was."""
        previous, previous_checked = self._sources["shacl_graph"], self._checked
        self._sources["shacl_graph"] = value
        try:
            self._check_shapes_graph()
        except Exception:
            self._sources["shacl_graph"], self._checked = previous, previous_checked
            raise

    @property
    @documented(group="Settings")
    def data_graph(self) -> Any | None:
        """The default data graph, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``)."""
        return self._bound("data_graph")

    @data_graph.setter
    def data_graph(self, value: Any | None) -> None:
        """Rebind the default data graph; conversion, and any failure, is deferred to the next read."""
        self._sources["data_graph"] = value

    @property
    @documented(group="Settings")
    def scoring_graph(self) -> Any | None:
        """The scoring graph of ``shui:WidgetScore`` entries, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``)."""
        return self._bound("scoring_graph")

    @scoring_graph.setter
    def scoring_graph(self, value: Any | None) -> None:
        """Rebind the scoring graph; conversion, and any failure, is deferred to the next read."""
        self._sources["scoring_graph"] = value

    def _resolve_data_graph(self, data_graph: Any | None) -> Any:
        resolved = data_graph if data_graph is not None else self.data_graph
        if resolved is None:
            raise ValueError(
                "No data_graph given, and this processor has no default data_graph bound at construction "
                "(StarShaclProcessor(data_graph=...))."
            )
        return resolved

    def _resolve_shacl_graph(self, shapes_graph_resource: Any | None) -> Any | None:
        """The bound shapes graph, or the module of it named by ``shapes_graph_resource`` (a ``sh:ShapesGraph`` node)."""
        if shapes_graph_resource is None:
            return self.shacl_graph
        if self.shacl_graph is None:
            raise ValueError(
                "shapes_graph_resource= needs a bound shapes graph to extract from - construct with "
                "StarShaclProcessor(shacl_graph=...)."
            )
        extracted = self.extract_shapes_graph(shapes_graph_resource)
        if extracted is None:
            raise ValueError(
                f"{shapes_graph_resource!r} is not typed `a sh:ShapesGraph` in this processor's own bound shacl_graph - "
                "extract_shapes_graph() returned None."
            )
        return _drop_nonmember_property_shape_refs(extracted)

    @documented(group="Find and extract")
    def target_nodes(
        self,
        *,
        data_graph: Any | None = None,
        shape: Any,
        shapes_graph_resource: Any | None = None,
        subclass_of_in_shapes_graph: bool | None = None,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> tuple[Any, ...]:
        """The nodes ``shape`` targets in ``data_graph`` (default: the bound one), as ``validate()`` resolves them.
        ``subclass_of_in_shapes_graph`` defaults to the constructor's value (``None``: that value, else ``False``). ``imports_loader`` and ``follow_imports`` (``None``: the processor's) replace the processor's setting of the shapes graph's imports for this call only.
        ``entailment`` replaces the processor's object as a whole for this call (``None``: no regime and no setting of its own;
        ``<not set>``: the processor's); the shapes graph's ``sh:entailment`` applies either way."""
        if subclass_of_in_shapes_graph is None:
            subclass_of_in_shapes_graph = bool(self.subclass_of_in_shapes_graph)
        return _adapter.target_nodes(
            data_graph=self._resolve_data_graph(data_graph),
            shacl_graph=self._resolve_shacl_graph(shapes_graph_resource),
            shape=shape,
            entailment=self._call_entailment(entailment),
            subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
            **self._call_imports(imports_loader, follow_imports),
        )

    @documented(group="Find and extract")
    def target_shapes(
        self,
        *,
        node: Any,
        data_graph: Any | None = None,
        shapes_graph_resource: Any | None = None,
        subclass_of_in_shapes_graph: bool | None = None,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> tuple[Any, ...]:
        """The shapes of the bound shapes graph that target ``node`` in ``data_graph`` (default: the bound one); see :func:`target_shapes`. The
        options default to the constructor's values, as for :meth:`target_nodes` (``imports_loader`` and ``follow_imports`` included)."""
        if subclass_of_in_shapes_graph is None:
            subclass_of_in_shapes_graph = bool(self.subclass_of_in_shapes_graph)
        return _adapter.target_shapes(
            data_graph=self._resolve_data_graph(data_graph),
            shacl_graph=self._resolve_shacl_graph(shapes_graph_resource),
            node=node,
            entailment=self._call_entailment(entailment),
            subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
            **self._call_imports(imports_loader, follow_imports),
        )

    @documented(group="Build forms and widgets")
    def candidate_values(
        self,
        property_shape: Any,
        *,
        data_graph: Any | None = None,
        focus: Any | None = None,
        only_valid: bool = False,
        subclass_of_in_shapes_graph: bool | None = None,
    ) -> Candidates:
        """What a form can offer for the field of ``property_shape`` of the bound shapes graph, in ``data_graph`` (default: the bound one);
        see :func:`candidate_values`. ``subclass_of_in_shapes_graph`` defaults to the constructor's value, and ``only_valid`` applies the
        constructor's ``allow_warnings`` / ``allow_infos``."""
        if subclass_of_in_shapes_graph is None:
            subclass_of_in_shapes_graph = bool(self.subclass_of_in_shapes_graph)
        defaults = self._option_defaults(_VALIDATION_DEFAULTS)
        return _adapter.candidate_values(
            data_graph=self._resolve_data_graph(data_graph),
            shacl_graph=self._resolve_shacl_graph(None),
            property_shape=property_shape,
            focus=focus,
            only_valid=only_valid,
            subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
            conformance_disallows=_adapter.conformance_disallows_for(defaults.get("allow_warnings"), defaults.get("allow_infos")),
        )

    @documented(group="Build forms and widgets")
    def value_form(self, property_shape: Any) -> str:
        """How the value of the field of ``property_shape`` of the bound shapes graph is held; see :func:`value_form`."""
        return _adapter.value_form(shacl_graph=self._resolve_shacl_graph(None), property_shape=property_shape)

    @documented(group="Build forms and widgets")
    def check_value(
        self,
        property_shape: Any,
        focus: Any,
        value: Any,
        *,
        data_graph: Any | None = None,
        subclass_of_in_shapes_graph: bool | None = None,
    ) -> ValueCheck:
        """Whether ``value`` would be accepted for the field of ``property_shape`` of the bound shapes graph, for ``focus`` in
        ``data_graph`` (default: the bound one); see :func:`check_value`. The constructor's ``allow_warnings`` / ``allow_infos`` and
        ``subclass_of_in_shapes_graph`` apply."""
        if subclass_of_in_shapes_graph is None:
            subclass_of_in_shapes_graph = bool(self.subclass_of_in_shapes_graph)
        defaults = self._option_defaults(_VALIDATION_DEFAULTS)
        return _adapter.check_value(
            data_graph=self._resolve_data_graph(data_graph),
            shacl_graph=self._resolve_shacl_graph(None),
            property_shape=property_shape,
            focus=focus,
            value=value,
            subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
            conformance_disallows=_adapter.conformance_disallows_for(defaults.get("allow_warnings"), defaults.get("allow_infos")),
        )

    @documented(group="Build forms and widgets", see="05.09", example=_examples.BUILD_FORM)
    def build_form(
        self,
        node_shape: Any,
        *,
        role: str = "editor",
        data_graph: Any | None = None,
        scoring_graph: Any | None = None,
        implemented: Any | None = _UNSET,
        suggestions: bool = False,
        only_valid: bool = False,
        inferred_graph: Any | None = None,
        placement: Any | None = None,
        subclass_of_in_shapes_graph: bool | None = None,
        languages: Any | None = None,
        read_only_graphs: Any | None = None,
        label_preference: Any | None = None,
        default_order: Any | None = None,
        default_namespace: str | None = None,
        time_zone: str | None = None,
        max_candidates: int = 10000,
        write_graph: Any | None = None,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> StarForm:
        """The ``StarForm`` of ``node_shape`` by the bound shapes graph, with ``data_graph`` (default: the bound one, if there is one) for
        ``load_data``; see :func:`build_form`. ``scoring_graph`` defaults to the bound one, ``subclass_of_in_shapes_graph`` to the
        constructor's value, and the constructor's ``allow_warnings`` / ``allow_infos`` apply to ``StarFormDataField.check`` and ``only_valid``;
        ``entailment`` is as for the processor's other calls: it replaces the processor's object as a whole for this call (``None``: no regime and none of the object's settings;
        ``<not set>``: the processor's), the shapes graph's ``sh:entailment`` applies either way, and the closure of the data graph is computed here, once, and read as ``inferred_graph`` is
        (``sh:values`` values are computed over the data, the closure, the ``ont_graph`` and the followed imports, as for :meth:`evaluate`; an unresolved ``owl:imports`` raises ``ExecutionError`` of kind ``"import"`` from ``build_form``).
        ``imports_loader`` and ``follow_imports`` (``None``: the processor's) replace the processor's setting of the shapes graph's imports for this call only."""
        if subclass_of_in_shapes_graph is None:
            subclass_of_in_shapes_graph = bool(self.subclass_of_in_shapes_graph)
        if scoring_graph is None:
            scoring_graph = self.scoring_graph
        defaults = self._option_defaults(_VALIDATION_DEFAULTS)
        if data_graph is None:
            data_graph = self.data_graph
        return _adapter.build_form(
            node_shape=node_shape,
            shapes_graph=self._resolve_shacl_graph(None),
            data_graph=data_graph,
            role=role,
            scoring_graph=scoring_graph,
            implemented=self._widget_option("implemented", implemented),
            suggestions=suggestions,
            only_valid=only_valid,
            inferred_graph=inferred_graph,
            placement=placement,
            subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
            languages=languages,
            read_only_graphs=read_only_graphs,
            label_preference=label_preference,
            default_order=default_order,
            default_namespace=default_namespace,
            time_zone=time_zone,
            max_candidates=max_candidates,
            write_graph=write_graph,
            entailment=self._call_entailment(entailment),
            conformance_disallows=_adapter.conformance_disallows_for(defaults.get("allow_warnings"), defaults.get("allow_infos")),
            **self._call_imports(imports_loader, follow_imports),
        )

    @documented(group="Validate and infer", see="05.01", example=_examples.VALIDATE)
    def validate(
        self,
        data_graph: Any | None = None,
        *,
        mode: str | ValidationMode | None = None,
        meta_shapes_extra: Iterable[Any] = _UNSET,
        data_graph_iri: Any | None = None,
        shapes_graph_resource: Any | None = None,
        shapes_graph_iri: Any | None = None,
        specification_graph: Any | None = None,
        include_used_configuration: bool = False,
        build: str | None = None,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
        **kwargs: Any,
    ) -> ValidationReport:
        """Validates ``data_graph`` (default: the bound data graph) against the bound shapes graph; see :func:`validate`.
        ``imports_loader`` and ``follow_imports`` (``None``: the processor's) replace the processor's setting of the shapes graph's imports for this call only.

        ``entailment`` (a ``StarEntailment``, or a regime IRI or an iterable of them) REPLACES the processor's object as a whole for this call:
        ``None`` means no regime and none of the object's other settings, ``<not set>`` the processor's. The shapes graph's ``sh:entailment``
        applies in every case, in addition. ``shapes_graph_resource`` validates against a named ``sh:ShapesGraph`` module of the bound shapes graph.
        ``meta_shapes_extra`` defaults to the constructor's value (``<not set>``: ``()`` when none was bound); any value given here replaces it."""
        entailment = self._call_entailment(entailment)
        data_graph = self._resolve_data_graph(data_graph)
        bound = self._option_defaults(_SHAPES_GRAPH_DEFAULTS)
        if meta_shapes_extra is _UNSET:
            meta_shapes_extra = bound.get("meta_shapes_extra", ())
        return _adapter.validate(
            data_graph=data_graph,
            shacl_graph=self.shacl_graph,
            entailment=entailment,
            mode=mode,
            options={**kwargs, **self._call_imports(imports_loader, follow_imports)},
            option_defaults=self._option_defaults(_VALIDATION_DEFAULTS),
            meta_shapes_extra=meta_shapes_extra,
            data_graph_iri=data_graph_iri,
            shapes_graph_iri=shapes_graph_iri,
            shapes_graph_resource=shapes_graph_resource,
            specification_graph=specification_graph,
            include_used_configuration=include_used_configuration,
            build=build,
            checked=self._checked,
        )

    @documented(group="Validate and infer", see="05.01")
    def validate_each(self, dataset: Any | None = None, **kwargs: Any) -> dict[Any, ValidationReport]:
        """Validates each graph of ``dataset`` (default: the bound data graph, which must then be a dataset) with :meth:`validate`; the
        shapes are parsed once for the whole batch. ``dataset`` and the result's keys are as for the module function
        :func:`validate_each`. The keywords of :meth:`validate`, ``entailment`` included, apply to every graph."""
        if dataset is None:
            dataset = self.data_graph
        with _adapter.shared_plans():
            return {key: self.validate(data_graph, **kwargs) for key, data_graph in _each_items(dataset)}

    @documented(group="Validate and infer", see="05.08")
    def apply_rules(
        self,
        data_graph: Any | None = None,
        include_source_rule_provenance: bool = False,
        rule_set: Any | None = None,
        shapes_graph_resource: Any | None = None,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
        **kwargs: Any,
    ) -> RulesResult:
        """Runs the rules of the bound shapes graph over ``data_graph`` (default: the bound one); see :func:`apply_rules`.
        ``shapes_graph_resource`` selects a named ``sh:ShapesGraph`` module of the bound shapes graph. The constructor's options
        that rule execution uses are the defaults of the keywords of the same name here; ``allow_warnings`` and ``allow_infos``
        stay defaults of ``validate()`` only. ``entailment`` replaces the processor's object as a whole for
        this call (``None``: none of its own; ``<not set>``: the processor's), for the entailment the rules match over; the
        shapes graph's ``sh:entailment`` applies too. The rules run on the data, the object's ``ont_graph``
        (with what its imports load) and, when the data graph's own ``follow_imports`` is true, its resolved imports, and select their targets from that merged graph (an ontology node can become a focus node, as when the graphs
        are merged by hand); the result holds only triples not in that base. ``imports_loader`` and ``follow_imports`` (``None``: the processor's) replace the
        processor's setting of the shapes graph's imports for this call only."""
        entailment = self._call_entailment(entailment)
        data_graph = self._resolve_data_graph(data_graph)
        return apply_rules(
            data_graph,
            self._resolve_shacl_graph(shapes_graph_resource),
            include_source_rule_provenance=include_source_rule_provenance,
            rule_set=rule_set,
            entailment=entailment,
            **self._call_imports(imports_loader, follow_imports),
            **{**self._option_defaults(_RULES_DEFAULTS), **kwargs},  # no mode=, and no validation defaults: constructor values, then the call's
        )

    @documented(group="Validate and infer", see="05.13")
    def evaluate(
        self,
        data_graph: Any | None = None,
        *,
        shapes_graph_resource: Any | None = None,
        focus_nodes: Any | None = None,
        properties: Any | None = None,
        rules_entailment: bool = False,
        validate: bool = False,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> Any:
        """Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of the bound shapes graph over ``data_graph``
        (default: the bound one); see :func:`evaluate`. ``entailment`` replaces the processor's object as a whole for this call
        (``None``: no regime and no setting of its own; ``<not set>``: the processor's); the shapes graph's ``sh:entailment`` applies either
        way. The graph evaluated holds the data, the object's ``ont_graph`` (with what its imports load) and, when the data graph's own ``follow_imports`` is true, its imports, so a
        ``sh:values`` expression can reach into the ontology. The other options of :meth:`validate` (``allow_warnings`` and so on) are not taken.
        ``imports_loader`` and ``follow_imports`` (``None``: the processor's) replace the processor's setting of the shapes graph's imports for this call only."""
        entailment = self._call_entailment(entailment)
        data_graph = self._resolve_data_graph(data_graph)
        return _adapter.evaluate(
            data_graph,
            self._resolve_shacl_graph(shapes_graph_resource),
            entailment=entailment,
            focus_nodes=focus_nodes,
            properties=properties,
            rules_entailment=rules_entailment,
            validate=validate,
            **self._call_imports(imports_loader, follow_imports),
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
        scoring_graph: Any | None = None,
        shapes_graph_resource: Any | None = None,
        per: str = "node",
        implemented: Any | None = _UNSET,
        entailment: Any | None = _UNSET,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> WidgetSelection:
        """Chooses a SHACL 1.2 UI widget for each property of the node shape ``node_shape``, or for the one field of it named by ``path`` and/or
        ``property_shape``, using the bound shapes graph.

        Delegates to :func:`starlayer.shacl.select_widgets`; this method supplies the bound shapes graph, the bound
        ``scoring_graph``, the bound ``implemented`` and (when a ``focus_node`` or ``value_node`` is given) the bound ``data_graph``. Each
        can be overridden per call.

        Args:
            node_shape: A ``sh:NodeShape`` of the shapes graph; its ``sh:property`` values are walked.
            property_shape, path: With ``node_shape``, one field of it: a property shape of the node shape, a path (a result key, a field's ``path``
                text, the same path in SPARQL, a ``sh:path`` term or a predicate IRI), or both when they agree. A property shape without a node shape is an error.
            focus_node: Optional node whose properties are shown (``ex:alice``). With it, the values it has at the end of each property's path
                are found in ``data_graph``, and a matcher's ``shui:dataGraphShape`` is checked against each value.
            value_node: With a ``property_shape``, one value to answer for (it need not be in the data). Not with ``focus_node``.
            role: ``"editor"`` or ``"viewer"``.
            data_graph: The graph holding ``focus_node`` or ``value_node``; the bound one when one of them is given and this is not.
            scoring_graph: Catalog of ``shui:WidgetScore`` / ``shui:WidgetAcceptMatcher`` entries (a layer added to the W3C widget scores; default: the bound
                one, and with none bound ``shacl_ui_baseline``).
            shapes_graph_resource: A named ``sh:ShapesGraph`` module of the bound shapes graph.
            per: ``"node"`` (the default) or ``"shape"``: with ``"shape"`` the answer is once per property shape, a
                ``WidgetChoice`` each, to finish for one node with ``choice.resolve_all(focus_node, data_graph)``.
            implemented: The widgets the application draws (default: the constructor's, else every widget); see
                :func:`starlayer.shacl.select_widgets`.
            entailment: The entailment object the values are read under, as for :meth:`evaluate`: it replaces the processor's for this call
                (``None``: no regime of its own, not given: the processor's), and the shapes graph's ``sh:entailment`` applies either way. The regimes
                and the reasoner settings matter only when a ``focus_node`` or ``value_node`` is given: the data graph is then the entailed one, so
                inferred values are values. Its imports settings resolve the ontology graph's imports only.
            imports_loader, follow_imports: The shapes graph's (and the scoring graph's) ``owl:imports`` for this call; ``None``: the processor's.

        Returns:
            A ``WidgetSelection``, ``{path text: WidgetField}`` in form order (or ``{path text: WidgetChoice}``). Each ``WidgetField`` has the
            ``path`` (as the shapes graph writes it), the ``property_shapes`` with it, ``multi`` (True when ``focus_node`` has more than one
            value for it, None without a ``focus_node``), ``default_widget`` (the widget that does not depend on a value: the one for a new value,
            ``None`` for a property that has no widget), ``value_widgets`` (``{value: widget}`` for every value when some value gets another widget) and ``value_dependence`` (``"none"``, ``"same"``, ``"differs"`` or ``"unchecked"``). ``.unimplemented`` and
            ``.unimplemented_pinned`` list the widgets that matched or were pinned and are not implemented.

        Raises:
            ValueError: no shapes graph is bound, a ``focus_node`` or ``value_node`` is given with no data graph available, or the
                ``node_shape`` / ``property_shape`` / ``value_node`` combination is not allowed.
        """
        from starlayer.shacl.ui.widget_selection import select_widgets

        shapes_graph = self._resolve_shacl_graph(shapes_graph_resource)
        if shapes_graph is None:
            raise ValueError("select_widgets() needs a shapes graph, and this processor has no shacl_graph bound.")
        if focus_node is not None or value_node is not None:
            data_graph = self._resolve_data_graph(data_graph)
        if scoring_graph is None:
            scoring_graph = self.scoring_graph
        return select_widgets(
            node_shape=node_shape,
            property_shape=property_shape,
            path=path,
            focus_node=focus_node,
            value_node=value_node,
            data_graph=data_graph,
            shapes_graph=shapes_graph,
            scoring_graph=scoring_graph,
            role=role,  # type: ignore[arg-type]
            per=per,  # type: ignore[arg-type]
            implemented=self._widget_option("implemented", implemented),
            entailment=self._call_entailment(entailment),
            **self._call_imports(imports_loader, follow_imports),
        )

    @documented(group="Find and extract", see="05.11")
    def extract_subgraph(
        self,
        data_graph: Any | None = None,
        *,
        shape: Any | None = None,
        focus_node: Any | None = None,
        shapes_graph_resource: Any | None = None,
        entailment: Any | None = _UNSET,
        include_targets: bool = True,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> Any:
        """The subgraph of ``data_graph`` (default: the bound one) that ``shape`` and ``focus_node`` cover, using the bound shapes graph and the
        processor's ontology graph; see :func:`starlayer.shacl.extract_subgraph`. ``entailment`` replaces the processor's object as a whole for
        this call (``None``: no regime and no setting of its own; ``<not set>``: the processor's). ``imports_loader`` and ``follow_imports`` (``None``: the
        processor's) replace the processor's setting of the shapes graph's imports for this call only."""
        from starlayer.shacl.subgraph_extraction import extract_subgraph

        return extract_subgraph(
            self._resolve_data_graph(data_graph),
            self._resolve_shacl_graph(shapes_graph_resource),
            shape=shape,
            focus_node=focus_node,
            entailment=self._call_entailment(entailment),
            include_targets=include_targets,
            **self._call_imports(imports_loader, follow_imports),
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
        implemented: Any | None = _UNSET,
        widget: Any | None = None,
        scoring_graph: Any | None = None,
        shapes_graph_resource: Any | None = None,
    ) -> Any:
        """How :meth:`select_widgets` reaches its answer for one field, a ``property_shape`` or a ``path`` of a ``node_shape`` (every property shape with that
        path): the widgets that matched, in the order selection tries them, and what happened to each, using the bound shapes graph; see
        :func:`starlayer.shacl.explain_widgets`. The bound ``scoring_graph`` is used unless
        one is given, and the bound ``data_graph`` when a ``value_node`` is given and no ``data_graph``.

        Raises:
            ValueError: no shapes graph is bound, or a ``value_node`` is given with no data graph available.
        """
        from starlayer.shacl.ui.widget_selection import explain_widgets

        shapes_graph = self._resolve_shacl_graph(shapes_graph_resource)
        if shapes_graph is None:
            raise ValueError("explain_widgets() needs a shapes graph, and this processor has no shacl_graph bound.")
        if value_node is not None:
            data_graph = self._resolve_data_graph(data_graph)
        if scoring_graph is None:
            scoring_graph = self.scoring_graph
        return explain_widgets(
            property_shape=property_shape,
            node_shape=node_shape,
            path=path,
            shapes_graph=shapes_graph,
            scoring_graph=scoring_graph,
            role=role,  # type: ignore[arg-type]
            value_node=value_node,
            data_graph=data_graph,
            implemented=self._widget_option("implemented", implemented),
            widget=widget,
        )

    @documented(group="Find and extract")
    def close_shape(
        self,
        shape: Any,
        *,
        shapes_graph_resource: Any | None = None,
        imports_loader: StarLoader | None = None,
        follow_imports: bool | None = None,
    ) -> Any:
        """A copy of the whole bound shapes graph in which ``shape`` and the shapes it reaches as a value node's complete
        description (``sh:node``, ``sh:qualifiedValueShape``, the members of ``sh:and`` / ``sh:or`` / ``sh:xone``) are
        ``sh:closed true``: the strict form an ``extract_subgraph`` fragment is checked against. Shapes that are not reached stay as
        they are; nothing is removed. See ``shacl.engine.shapes_graphs.close_shape`` for the exact rules. The shapes graph's ``owl:imports`` are
        resolved first, by the processor's ``imports_loader`` / ``follow_imports`` (the call's keywords replace them for this call); no regime is applied, since
        the shapes graph is read as it is, so there is no ``entailment`` argument."""
        shacl_graph_input = self._resolve_shacl_graph(shapes_graph_resource)
        if shacl_graph_input is None:
            raise ValueError(
                "close_shape() needs a bound shapes graph - construct with StarShaclProcessor(shacl_graph=...)."
            )
        return _adapter.close_shape(shacl_graph_input, shape, **self._call_imports(imports_loader, follow_imports))

    @documented(group="Find and extract")
    def extract_shapes_graph(self, shapes_graph_iri: Any, *, include_referenced: bool = False) -> Any | None:
        """Extracts the ``sh:ShapesGraph`` named ``shapes_graph_iri`` as a standalone graph (its members, with their blank-node
        closures and the declared prefixes), or ``None`` when the bound shapes graph has no such resource.

        With ``include_referenced=True`` the extract also holds every shape the members reference, so it can be validated on its
        own; without it, the extract is exactly the module's members, and a ``sh:property`` link to a property shape left behind is
        dangling."""
        if self.shacl_graph is None:
            raise ValueError(
                "extract_shapes_graph() needs a bound shapes graph - construct with StarShaclProcessor(shacl_graph=...)."
            )
        return _adapter.extract_shapes_graph(self.shacl_graph, shapes_graph_iri, include_referenced=include_referenced)


def __getattr__(name: str) -> Any:
    """``StarShaclSchema``, the old name of ``StarShaclProcessor``: the same class, with a DeprecationWarning."""
    if name == "StarShaclSchema":
        import warnings

        warnings.warn(
            "StarShaclSchema is renamed StarShaclProcessor; the old name will be removed",
            DeprecationWarning,
            stacklevel=2,
        )
        return StarShaclProcessor
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
