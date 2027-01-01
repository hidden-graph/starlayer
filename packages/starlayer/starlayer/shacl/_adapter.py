"""The public SHACL entry points (``validate``, ``apply_shacl_rules``, ``evaluate``, ``extract_subgraph``, ...) on the native engine
(``starlayer.shacl.engine``): graph normalisation, option translation and result shaping.

An option the engine has no use for is a ``TypeError`` (an unknown keyword), as is a misspelt one. The engine follows the SHACL 1.2
drafts where the earlier validator differed; see ``docs/working/shacl-engine-differential.md``.
"""

from __future__ import annotations

import contextlib
import contextvars
from collections.abc import Iterator
from typing import Any

import pyoxigraph as ox

from starlayer._callsite import warn_at_caller
from starlayer.shacl.engine.terms import RDF, SH, to_engine
from starlayer.shacl.report_results import TargetNodes, TargetShapes
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


_RDF_REIFIES = RDF.reifies
_STSH = "https://github.com/hidden-graph/starlayer/ns/shacl#"
_STSH_LAYER, _STSH_ORDER, _STSH_PASS = (ox.NamedNode(_STSH + name) for name in ("layer", "order", "pass"))


def _number_literal(value: float) -> ox.Literal:
    """``value`` as an ``xsd:integer`` when it is whole, else an ``xsd:decimal``."""
    if float(value).is_integer():
        return ox.Literal(str(int(value)), datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer"))
    return ox.Literal(str(value), datatype=ox.NamedNode("http://www.w3.org/2001/XMLSchema#decimal"))


# The keywords ``validate()`` takes besides its named parameters. ``rules`` is the engine's own switch (``"auto"``: run rules only when the shapes
# declare ``sh:entailment``; ``True``: always; ``False``: never). ``advanced`` is deprecated (``advanced=False`` meant ``rules=False``,
# ``advanced=True`` nothing); ``debug`` is accepted and ignored.
VALIDATE_OPTIONS = frozenset(
    {
        "advanced",
        "rules",
        "debug",
        "meta_shacl",
        "allow_warnings",
        "allow_infos",
        "abort_on_first",
        "entailment",
        "subclass_of_in_shapes_graph",
        "max_iterations",
        "max_triples",
        "imports_loader",
        "follow_imports",
    }
)

_PLAN_CACHE: contextvars.ContextVar[dict | None] = contextvars.ContextVar("starlayer_shacl_plan_cache", default=None)


@contextlib.contextmanager
def shared_plans(cache: dict | None = None) -> Iterator[dict]:
    """While active, validations over the same explicit shapes graph object share one parsed ``Plan`` (used by the
    ``validate_each`` entry points: the shapes are parsed once for the whole batch, not once per data graph). A caller that owns
    a shapes graph it never changes (the ``sqe:`` shapes) passes a ``cache`` dict it keeps, so the Plan lives as
    long as the dict and is built once per process."""
    cache = {} if cache is None else cache
    token = _PLAN_CACHE.set(cache)
    try:
        yield cache
    finally:
        _PLAN_CACHE.reset(token)


# ---------------------------------------------------------------------------------------------------------------------
# option translation


def conformance_disallows_for(allow_warnings: Any, allow_infos: Any) -> Any:
    """The engine's ``conformance_disallows`` (the lowest severity that blocks conformance) for ``allow_warnings`` /
    ``allow_infos``: allowing warnings also allows infos (only violations block); allowing infos alone lets Info through
    (Warning and Violation block); neither: ``None`` (Info and above block, the draft's default)."""
    if allow_warnings:
        return SH.Violation
    if allow_infos:
        return SH.Warning
    return None


def translate_validate_options(options: dict[str, Any]) -> dict[str, Any]:
    """Map the resolved option dict (the processor's options plus the call's overrides) to ``shacl.engine.validate`` keywords. ``rules`` passes through
    (``"auto"``: run rules only when the shapes graph declares ``sh:entailment``, the draft's default; ``True``: always; ``False``: never). The deprecated ``advanced`` warns; ``advanced=False`` means ``rules=False`` unless
    ``rules`` is also given, which then wins."""
    out: dict[str, Any] = {}
    out["conformance_disallows"] = conformance_disallows_for(options.get("allow_warnings"), options.get("allow_infos"))
    out["abort_on_first"] = bool(options.get("abort_on_first"))
    if options.get("subclass_of_in_shapes_graph"):
        out["subclass_of_in_shapes_graph"] = True
    out.update(shapes_imports_kwargs(options))
    meta = options.get("meta_shacl")
    if meta:
        out["meta_shacl"] = meta
    rules = options.get("rules", "auto")
    if "advanced" in options:
        _warn_advanced_deprecated()
        if options["advanced"] is False and rules == "auto":
            rules = False
    out["rules"] = rules
    limits = {name: options[name] for name in ("max_iterations", "max_triples") if name in options}
    if "max_iterations" in limits:
        check_max_iterations(limits["max_iterations"])
    if "max_triples" in limits:
        check_max_triples(limits["max_triples"])
    if limits:
        out["rule_limits"] = limits
    return out


def shapes_imports_kwargs(options: dict[str, Any]) -> dict[str, Any]:
    """The call's ``imports_loader`` / ``follow_imports`` (the SHAPES graph's imports, #226) among ``options``, for the engine: only the ones that are
    given (a ``None`` says nothing and leaves the processor's or the built-in setting)."""
    out: dict[str, Any] = {}
    loader = options.get("imports_loader")
    if loader is not None:
        if not callable(loader):
            raise TypeError(f"imports_loader must be a callable or None, not {type(loader).__name__}: {loader!r}")
        out["imports_loader"] = loader
    follow = options.get("follow_imports")
    if follow is not None:
        if not isinstance(follow, bool):
            raise TypeError(f"follow_imports must be True, False or None, not {type(follow).__name__}: {follow!r}")
        out["follow_imports"] = follow
    return out


def _warn_advanced_deprecated() -> None:
    """A ``DeprecationWarning`` that points at the first frame outside this package (the caller's line)."""
    warn_at_caller(
        "the validate option advanced= is deprecated: use rules=False instead of advanced=False (no rule execution); "
        "advanced=True is the default and can be left out",
        DeprecationWarning,
    )


# Engine limits that the public functions do not take (decision 2026-11-24): the engine keeps them as parameters
# (``engine.api.validate(max_validation_depth=)``).
_INTERNAL_LIMITS = frozenset({"max_validation_depth"})


def _reject_internal_limits(options: Any) -> None:
    refused = sorted(set(options) & _INTERNAL_LIMITS)
    if refused:
        raise TypeError(f"{', '.join(refused)} is not an option of the public validate(), validate_each() and apply_shacl_rules(): it is an internal engine limit")


def check_max_triples(value: Any) -> None:
    """``TypeError`` unless ``max_triples`` is ``None`` (no cap) or an ``int``; ``ValueError`` for a negative one."""
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"max_triples must be an int or None (no cap), not {value!r}")
    if value < 0:
        raise ValueError(f"max_triples must not be negative, not {value!r}")


def check_max_iterations(value: Any) -> None:
    """``TypeError`` unless ``max_iterations`` is an ``int`` (``None`` is not "unlimited"; the constructor reads it as "use the
    default"); ``ValueError`` for a negative one. Zero is allowed."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"max_iterations must be an int, not {value!r}")
    if value < 0:
        raise ValueError(f"max_iterations must not be negative, not {value!r}")


def reject_unknown_options(kwargs: dict[str, Any]) -> None:
    """``TypeError`` for an option nobody knows (a typo, or a keyword of the validator this one replaced)."""
    _reject_internal_limits(kwargs)
    unknown = sorted(set(kwargs) - VALIDATE_OPTIONS)
    if unknown:
        raise TypeError(
            f"unknown option(s) {', '.join(unknown)}; the options are {', '.join(sorted(VALIDATE_OPTIONS))} "
            "(entailment is an entailment regime IRI such as ENTAILMENT.RDFS, or a StarEntailment: the ontology graph, engine, timeout, cache and "
            "the ontology's imports settings are its; the shapes graph's imports are imports_loader= and follow_imports=)"
        )


def _check_imports(data: Any, shapes: Any, settings: Any, imports: dict[str, Any] | None = None) -> None:
    """The ``owl:imports`` of the shapes graph (the processor's ``imports_loader`` / ``follow_imports``), the ontology graph (the settings') and the data
    graph (its own) are resolved or the call raises one ``ExecutionError`` kind ``"import"`` before the meta preflight runs; ``engine.api.validate`` asks
    again and finds the kept result."""
    from starlayer.shacl.engine.entailment import resolve_run_imports

    resolve_run_imports(data, shapes, settings, **(imports or {}))


def _normalise(data: Any, shapes: Any, ont: Any) -> tuple[Any, Any, Any]:
    """The three graphs as Oxigraph-backed graphs (an rdflib graph is a ``TypeError``)."""
    from starlayer.shacl.normalization import normalize_graph_inputs

    return normalize_graph_inputs(data, shapes, ont)


def _meta_preflight(shapes: Any, meta_shapes_extra: Any, imports_loader: Any = None, follow_imports: bool | None = None) -> None:
    """The ``meta_shacl=True`` preflight on the shapes graph. Strict whatever ``allow_warnings`` / ``allow_infos`` say (those
    describe the data validation, and the shapes-about-shapes warnings are not meant to be ignored: the W3C SHACL-for-SHACL says to
    deactivate the shape instead; pySHACL's meta check is strict too). An Info result is a note and never raises. The defects of the embedded SPARQL text are part of the same error."""
    from starlayer.shacl.engine.meta import meta_validate

    meta_validate(
        shapes,
        meta_shacl=True,
        meta_shapes_extra=meta_shapes_extra,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


class CheckedShapes:
    """What a ``StarShacl`` found out about its shapes graph at construction: the compiled ``Plan`` and the meta-SHACL
    results, so ``validate()`` does not read or check the same shapes again.

    Both are tied to a fingerprint of the shapes graph's triples (``graph.entailment.cache.content_fingerprint``: a count and a hash of the set),
    taken again on each ``validate()``: a shapes graph the caller changed after construction is compiled and checked again, at
    that call (a ``ShapeError`` then comes from ``validate()``)."""

    def __init__(self) -> None:
        self.fingerprint: Any = None
        self.plan: Any = None
        self._meta_ok: set = set()

    @staticmethod
    def _fingerprint(graph: Any) -> Any:
        from starlayer.graph.entailment.cache import content_fingerprint
        from starlayer.shacl.engine.terms import engine_view

        return content_fingerprint(engine_view(graph, "shapes graph").triples((None, None, None)))

    def compile(self, shapes: Any, resolved: Any = None) -> None:
        """Compile the plan over ``resolved`` (the shapes with their imports; default ``shapes``) and remember ``shapes``'
        fingerprint. ``ShapeError`` from reading the shapes leaves the previous state in place."""
        from starlayer.shacl.engine.plan import Plan

        fingerprint = self._fingerprint(shapes)
        plan = Plan(shacl_graph=shapes if resolved is None else resolved).compile()
        self.fingerprint, self.plan = fingerprint, plan

    def plan_for(self, shapes: Any) -> Any:
        """The compiled plan of ``shapes``, compiled again first if its triples changed since; ``None`` when no plan was compiled
        at construction (the engine then builds its own)."""
        if self.plan is None:
            return None
        if self._fingerprint(shapes) != self.fingerprint:
            self.compile(shapes)
        return self.plan

    def check_meta(self, shapes: Any, meta_shapes_extra: Any, imports_loader: Any = None, follow_imports: bool | None = None) -> None:
        """``_meta_preflight`` unless this shapes graph (with these extras and imports settings) already passed it."""
        extras = tuple(meta_shapes_extra)
        key = (self._fingerprint(shapes), tuple((id(x), self._fingerprint(x)) for x in extras), id(imports_loader), follow_imports)
        if key not in self._meta_ok:
            _meta_preflight(shapes, extras, imports_loader, follow_imports)
            self._meta_ok.add(key)  # only a pass is kept: a failing graph raises again on the next call


def _annotate_conformance_disallows(report: Any, floor: Any) -> None:
    """``sh:conformanceDisallows`` as the report states it: always the explicit set of blocking severities (Violation; Warning
    unless warnings are allowed; Info unless warnings or infos are allowed), where the engine writes the property only for a
    non-default floor."""
    node = next(iter(report.subjects(RDF.type, SH.ValidationReport)), None)
    if node is None:
        return
    disallowed = [SH.Violation]
    if floor in (None, SH.Warning, SH.Info):
        disallowed.append(SH.Warning)
    if floor in (None, SH.Info):
        disallowed.append(SH.Info)
    report.remove((node, SH.conformanceDisallows, None))
    for severity in disallowed:
        report.add((node, SH.conformanceDisallows, severity))


# ---------------------------------------------------------------------------------------------------------------------
# validate


def validate(
    *,
    data_graph: Any,
    shacl_graph: Any,
    entailment: Any = None,
    options: dict[str, Any],
    option_defaults: dict[str, Any] | None = None,
    meta_shapes_extra: Any = (),
    data_graph_iri: Any = None,
    shapes_graph_iri: Any = None,
    shapes_graph_resource: Any = None,
    specification_graph: Any = None,
    provenance: bool = False,
    build: str | None = None,  # internal: write the report graph ("graph") or graph and text ("text") in the call; the public calls never pass it
    checked: CheckedShapes | None = None,
    engine_limits: dict[str, Any] | None = None,
) -> Any:
    """``validate()`` on the engine: a ``ValidationReport``. ``options`` is the caller's ``**kwargs`` (option overrides);
    ``entailment`` is the keyword of ``validate()``, or the processor's bound object.
    ``option_defaults`` are a processor's constructor options: below ``options``.
    ``checked`` is a processor's ``CheckedShapes``: its compiled plan and meta-SHACL result are reused for its shapes graph.
    ``engine_limits`` are engine parameters the public functions do not take (``max_validation_depth``), for callers inside
    the package that validate their own shapes (:func:`validate_bounded`)."""
    from starlayer.graph.entailment import star_entailment
    from starlayer.shacl.engine import api
    from starlayer.shacl.results import ValidationReport

    reject_unknown_options(options)
    resolved = {**(option_defaults or {}), **options}
    entailment = resolved.get("entailment", entailment) if "entailment" in options else entailment
    settings = star_entailment.resolve(entailment)
    engine_kwargs = translate_validate_options(resolved)
    engine_kwargs.update(engine_limits or {})

    data, shapes, _ont = _normalise(data_graph, shacl_graph, None)
    cache = _PLAN_CACHE.get()
    if cache is not None and shacl_graph is not None:
        # keep the caller's shapes object alive next to its normalised form, so the (id-keyed) Plan cache stays valid and
        # every item of the batch sees the same shapes object
        shapes = cache.setdefault(("shapes", id(shacl_graph)), (shacl_graph, shapes))[1]
    if shapes_graph_resource is not None and shapes is None:
        raise ValueError(
            "shapes_graph_resource= needs a bound shapes graph to check against - "
            "construct with StarShacl(source=...). (If you only "
            "want to record where the shapes came from, pass shapes_graph_iri=.)"
        )
    _check_imports(data, shapes, settings, shapes_imports_kwargs(engine_kwargs))
    meta_shacl = engine_kwargs.pop("meta_shacl", None)
    if checked is not None and shapes is not None:
        if meta_shacl:
            checked.check_meta(shapes, meta_shapes_extra, engine_kwargs.get("imports_loader"), engine_kwargs.get("follow_imports"))
        prebuilt_plan = checked.plan_for(shapes)
    else:
        prebuilt_plan = None
        if meta_shacl:
            _meta_preflight(shapes if shapes is not None else data, meta_shapes_extra, engine_kwargs.get("imports_loader"), engine_kwargs.get("follow_imports"))
    outcome = api.validate(
        data,
        shapes,
        entailment=settings,
        data_graph_iri=data_graph_iri,
        shapes_graph_iri=shapes_graph_iri,
        shapes_graph_resource=shapes_graph_resource,
        specification_graph=specification_graph,
        build=build,
        meta_shapes_extra=meta_shapes_extra,
        plan_cache=cache,
        prebuilt_plan=prebuilt_plan,
        configuration_extra=_preflight_configuration(meta_shacl, engine_kwargs.get("imports_loader"), meta_shapes_extra),
        **engine_kwargs,
    )
    floor = engine_kwargs.get("conformance_disallows")
    outcome.after_report_graph(lambda graph: _annotate_conformance_disallows(graph, floor))  # (when the graph is written: now if it was asked for)
    info = outcome.provenance
    report = ValidationReport(
        conforms=outcome.conforms,
        report_graph=lambda: outcome.report_graph,
        report_text=lambda: outcome.report_text,
        diagnostics=lambda: outcome.diagnostics,
        data_graph_iri=info["data_graph_iri"],
        shapes_graph_iri=info["shapes_graph_iri"],
    )
    if provenance:
        from starlayer.shacl.provenance import ProvenanceReport

        record = ProvenanceReport(
            report,
            data_graph_iri=info["data_graph_iri"],
            shapes_graph_iri=info["shapes_graph_iri"],
            started=info["started_at"],
            ended=info["ended_at"],
            configuration=info["configuration"],
            specification_graph=info["specification_graph"],
        )
        object.__setattr__(report, "provenance", record)
    return report


def validate_bounded(
    data_graph: Any, shacl_graph: Any, *, entailment: Any = None, max_validation_depth: int, allow_warnings: bool = False
) -> Any:
    """:func:`validate` with an explicit shape-nesting bound, for the package's own checks of its fixed shapes (``sqe:``, SRL,
    Manchester syntax), which the public ``starlayer.shacl.validate()`` no longer lets a caller set. With ``allow_warnings`` a
    result of ``sh:Warning`` severity is reported but does not make the report non-conforming (a note for the reader, not a fault)."""
    return validate(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        entailment=entailment,
        options={"allow_warnings": True} if allow_warnings else {},
        engine_limits={"max_validation_depth": max_validation_depth},
        build="graph",  # (every one of those checks reads or adds to the report graph)
    )


# ---------------------------------------------------------------------------------------------------------------------
# apply_shacl_rules


def _preflight_configuration(meta_shacl: Any, imports_loader: StarLoader | None, meta_shapes_extra: Any) -> dict[str, Any]:
    """The settings of the checks made before the engine runs (the meta-SHACL check and the shapes graph's import loader), for the run's
    configuration record: the engine never sees ``meta_shacl`` here, it is popped for the preflight."""
    extra: dict[str, Any] = {"metaShacl": bool(meta_shacl)}
    if imports_loader is not None:
        extra["shapesGraphLoader"] = True
    count = len(list(meta_shapes_extra or ()))
    if count:
        extra["metaShapesExtra"] = count
    return extra


def _rule_set_iris(rule_set: Any) -> list[Any] | None:
    if rule_set is None:
        return None
    if isinstance(rule_set, (str, ox.NamedNode)) or not hasattr(rule_set, "__iter__"):
        members = [rule_set]
    else:
        members = list(rule_set)
    return [ox.NamedNode(m) if type(m) is str else to_engine(m) for m in members]  # a plain string is an IRI


# The keywords ``apply_shacl_rules()`` takes besides its named parameters: what rule execution still uses. ``advanced`` / ``debug`` /
# are not among them (nothing is validated or written back). ``rules`` is accepted and ignored: the call is what runs the
# rules, so there is nothing for the setting to switch.
RULES_OPTIONS = frozenset(
    {
        "rules",
        "entailment",
        "subclass_of_in_shapes_graph",
        "meta_shacl",
        "meta_shapes_extra",
        "max_iterations",
        "max_triples",
        "imports_loader",
        "follow_imports",
    }
)

# Keywords of ``validate()`` that ``apply_shacl_rules()`` refuses with a message that says so (the closed-set ``TypeError`` otherwise).
_VALIDATE_ONLY = (
    VALIDATE_OPTIONS
    | {"data_graph_iri", "shapes_graph_iri", "shapes_graph_resource", "specification_graph", "provenance"}
) - RULES_OPTIONS


def reject_options_for_rules(options: dict[str, Any]) -> None:
    """``TypeError`` for a keyword ``apply_shacl_rules()`` does not take: one that only ``validate()`` uses says so (the rules are not
    followed by a validation any more), any other is an unknown option."""
    _reject_internal_limits(options)
    refused = sorted(set(options) & _VALIDATE_ONLY)
    if refused:
        raise TypeError(
            f"apply_shacl_rules() does not take {', '.join(refused)}: it only runs the rules and validates nothing, so "
            "the option belongs to validate() (validate(data_graph=data, shacl_graph=shapes, rules=True) runs the rules and then validates, or validate "
            "the data together with the returned graph against the shapes you choose)"
        )
    unknown = sorted(set(options) - RULES_OPTIONS)
    if unknown:
        raise TypeError(
            f"unknown option(s) {', '.join(unknown)}; the options of apply_shacl_rules() are {', '.join(sorted(RULES_OPTIONS))} "
            "(entailment is an entailment regime IRI such as ENTAILMENT.RDFS, or a StarEntailment: the ontology graph, engine, timeout, cache and "
            "the ontology's imports settings are its; the shapes graph's imports are imports_loader= and follow_imports=)"
        )


def apply_shacl_rules(
    *,
    data_graph: Any,
    shacl_graph: Any,
    include_source_rule_provenance: bool,
    rule_set: Any,
    options: dict[str, Any],
) -> Any:
    """``apply_shacl_rules()`` on the engine: the graph of inferred triples."""
    from starlayer.shacl.engine.graphs import new_graph

    result, data = _run_rules(
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        include_source_rule_provenance=include_source_rule_provenance,
        all_source_rules=False,
        rule_set=rule_set,
        options=options,
    )
    inferred = new_graph(data)
    inferred.extend(list(result.inferred))
    # SHACL 1.2 Inference Rules 9: _:r rdf:reifies <<( s p o )>> ; sh:sourceRule <rule>. One reifier for each rule, layer, order and pass,
    # reifying every triple that rule added in that pass; the layer, order and pass are StarLayer's own addition.
    reifiers: dict[tuple, ox.BlankNode] = {}
    for triple, rule_node, layer, order, pass_number in result.source_rules:
        key = (rule_node, layer, order, pass_number)
        if key not in reifiers:
            reifier = reifiers[key] = ox.BlankNode()
            inferred.add((reifier, SH.sourceRule, rule_node))
            inferred.add((reifier, _STSH_LAYER, _number_literal(layer)))
            inferred.add((reifier, _STSH_ORDER, _number_literal(order)))
            inferred.add((reifier, _STSH_PASS, _number_literal(pass_number)))
        inferred.add((reifiers[key], _RDF_REIFIES, ox.Triple(*triple)))
    return inferred


def rules_with_all_sources(*, data_graph: Any, shacl_graph: Any, options: dict[str, Any]) -> Any:
    """The engine's ``RuleResult`` of the rules of ``shacl_graph`` over ``data_graph``, its ``source_rules`` holding EVERY rule whose output
    contains each inferred triple (``apply_shacl_rules()`` records only the rule that added it). Internal: ``shape_types.infer_shacl_types``."""
    result, _data = _run_rules(
        data_graph=data_graph, shacl_graph=shacl_graph, include_source_rule_provenance=False, all_source_rules=True, rule_set=None, options=options
    )
    return result


def _run_rules(
    *,
    data_graph: Any,
    shacl_graph: Any,
    include_source_rule_provenance: bool,
    all_source_rules: bool,
    rule_set: Any,
    options: dict[str, Any],
) -> tuple[Any, Any]:
    """The engine's result and the normalised data graph."""
    from starlayer.graph.entailment import star_entailment
    from starlayer.shacl.engine import rules
    from starlayer.shacl.engine.entailment import resolve_data_view, resolve_run_imports

    reject_options_for_rules(options)
    rule_limits = {name: options[name] for name in ("max_iterations", "max_triples") if name in options}
    if "max_iterations" in rule_limits:
        check_max_iterations(rule_limits["max_iterations"])
    if "max_triples" in rule_limits:
        check_max_triples(rule_limits["max_triples"])
    settings = star_entailment.resolve(options.get("entailment"))
    data, shapes, _ont = _normalise(data_graph, shacl_graph if shacl_graph is not None else data_graph, None)
    if options.get("meta_shacl"):  # the same preflight as validate(), on the shapes graph as given
        _meta_preflight(shapes, options.get("meta_shapes_extra") or (), options.get("imports_loader"), options.get("follow_imports"))
    # the rules of an imported module run too: imports first, as validate() does (the shapes graph's by the call's imports_loader / follow_imports)
    shapes = resolve_run_imports(data, shapes, settings, **shapes_imports_kwargs(options))
    # the rules see the entailed graph (kept as an overlay; entailed triples are not inferred)
    base = resolve_data_view(data, shapes, entailment=settings)
    result = rules.apply_rules(
        base,
        shapes,
        rule_sets=_rule_set_iris(rule_set),
        source_rules=bool(include_source_rule_provenance),
        all_source_rules=all_source_rules,
        subclass_of_in_shapes_graph=bool(options.get("subclass_of_in_shapes_graph")),
        **rule_limits,
    )
    return result, data


# ---------------------------------------------------------------------------------------------------------------------
# evaluate / extract_subgraph / target_nodes / shapes-graph helpers


def evaluate(
    data_graph: Any,
    shacl_graph: Any,
    *,
    entailment: Any,
    focus_nodes: Any,
    properties: Any,
    rules: bool | str,
    validate: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> Any:
    """``evaluate()`` on the engine (a plain graph)."""
    from starlayer.shacl.engine.evaluate import evaluate as engine_evaluate

    data, shapes, _ont = _normalise(data_graph, shacl_graph if shacl_graph is not None else data_graph, None)
    return engine_evaluate(
        data,
        shapes,
        entailment=entailment,
        focus_nodes=focus_nodes,
        properties=properties,
        rules=rules,
        validate=validate,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
    )


def extract_subgraph(
    data_graph: Any,
    shacl_graph: Any,
    *,
    shape: Any,
    focus_node: Any,
    entailment: Any,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
    rules: bool | str = "auto",
) -> Any:
    """``extract_subgraph()`` on the engine (an ``StarGraph``)."""
    from starlayer.shacl.engine.subgraph import extract_subgraph as engine_extract

    return engine_extract(
        data_graph,
        shacl_graph,
        shape=shape,
        focus_node=focus_node,
        entailment=entailment,
        imports_loader=imports_loader,
        follow_imports=follow_imports,
        rules=rules,
    )


def _prefixes_of(graph: Any) -> dict[str, str] | None:
    """The prefixes a result found in ``graph`` is written with (``None`` for a graph that has none)."""
    found = getattr(graph, "prefixes", None)
    return dict(found) if found else None


def target_nodes(
    *,
    data_graph: Any,
    shacl_graph: Any,
    shape: Any,
    entailment: Any,
    rules: bool | str = "auto",
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> TargetNodes:
    """The nodes ``shape`` targets in ``data_graph``, as ``validate()`` resolves them."""
    from starlayer.shacl.engine import api

    data, shapes, _ont = _normalise(data_graph, shacl_graph if shacl_graph is not None else data_graph, None)
    return TargetNodes(prefixes=_prefixes_of(data_graph), items=api.target_nodes(data, shapes, shape, entailment=entailment, rules=rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, imports_loader=imports_loader, follow_imports=follow_imports))


def target_shapes(
    *,
    data_graph: Any,
    shacl_graph: Any,
    node: Any,
    entailment: Any,
    rules: bool | str = "auto",
    subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
) -> TargetShapes:
    """The shapes that target ``node`` in ``data_graph``, as ``validate()`` resolves them."""
    from starlayer.shacl.engine import api

    data, shapes, _ont = _normalise(data_graph, shacl_graph if shacl_graph is not None else data_graph, None)
    return TargetShapes(prefixes=_prefixes_of(data_graph), items=api.target_shapes(data, shapes, node, entailment=entailment, rules=rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, imports_loader=imports_loader, follow_imports=follow_imports))


def candidate_values(
    *,
    data_graph: Any,
    shacl_graph: Any,
    property_shape: Any,
    focus: Any,
    checked: bool,
    subclass_of_in_shapes_graph: bool,
    conformance_disallows: Any = None,
    entailment: Any = None,
    rules: bool | str = "auto",
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
    as_given: bool = False,
) -> Any:
    """``candidate_values()`` on the engine: a ``Candidates``; ``checked`` says whether each is tried on ``focus`` (the public calls pass ``focus is not None``).
    ``as_given`` is for a form, whose data already holds the entailed and inferred triples: it is read as it is."""
    from starlayer.shacl.candidates import Candidates
    from starlayer.shacl.engine import candidates
    from starlayer.shacl.engine.entailment import read_data

    data, shapes, _ont = _normalise(data_graph, shacl_graph if shacl_graph is not None else data_graph, None)
    if not as_given:
        data, shapes = read_data(data, shapes, entailment=entailment, rules=rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, imports_loader=imports_loader, follow_imports=follow_imports)
    kind, values, closed, entry = candidates.candidates(
        data,
        shapes,
        property_shape,
        focus=focus,
        checked=checked,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        conformance_disallows=conformance_disallows,
    )
    return Candidates(kind=kind, values=values, closed=closed, entry=entry, checked=checked)


def value_structure(*, shacl_graph: Any, property_shape: Any) -> str:
    """How the value of the path of ``property_shape`` is held (``"single"``, ``"list"`` or ``"single-or-list"``), on the engine; internal."""
    from starlayer.shacl.engine import value_structure as engine_value_structure

    _data, shapes, _ont = _normalise(shacl_graph, shacl_graph, None)
    return engine_value_structure.value_structure(shapes, property_shape)


def validate_value(
    *,
    data_graph: Any,
    shacl_graph: Any,
    property_shape: Any,
    focus: Any,
    value: Any,
    subclass_of_in_shapes_graph: bool = False,
    conformance_disallows: Any = None,
    entailment: Any = None,
    rules: bool | str = "auto",
    imports_loader: StarLoader | None = None,
    follow_imports: bool | None = None,
    as_given: bool = False,
) -> Any:
    """``validate_value()`` on the engine: a ``ValueValidation``. ``as_given`` is as for :func:`candidate_values`."""
    from starlayer.shacl.engine import value_validation
    from starlayer.shacl.engine.entailment import read_data
    from starlayer.shacl.report_results import report_results
    from starlayer.shacl.value_validation import ValueValidation

    data, shapes, _ont = _normalise(data_graph, shacl_graph if shacl_graph is not None else data_graph, None)
    if not as_given:
        data, shapes = read_data(data, shapes, entailment=entailment, rules=rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, imports_loader=imports_loader, follow_imports=follow_imports)
    conforming, report = value_validation.validate_value(
        data,
        shapes,
        property_shape,
        focus,
        value,
        subclass_of_in_shapes_graph=subclass_of_in_shapes_graph,
        conformance_disallows=conformance_disallows,
    )
    return ValueValidation(conforms=conforming, results=report_results(report))


def build_form(**options: Any) -> Any:
    """``build_form()`` on the engine: a ``StarForm`` (the options are those of ``starlayer.shacl.build_form`` plus the processor's)."""
    from starlayer.shacl.form import build_form as build

    return build(**options)


def extract_shapes_graph(shacl_graph: Any, shapes_graph_iri: Any, *, include_referenced: bool) -> Any:
    """``StarShacl.extract_shapes_graph`` on the engine."""
    from starlayer.shacl.engine.shapes_graphs import (
        extract_shapes_graph as engine_extract,
    )

    return engine_extract(shacl_graph, shapes_graph_iri, include_referenced=include_referenced)


def close_shape(shacl_graph: Any, shape: Any, *, imports_loader: StarLoader | None = None, follow_imports: bool | None = None) -> Any:
    """``StarShacl.close_shape`` on the engine: the shapes graph's imports settings only (no regime applies to a shapes graph read as it is)."""
    from starlayer.shacl.engine.shapes_graphs import close_shape as engine_close

    return engine_close(shacl_graph, shape, imports_loader=imports_loader, follow_imports=follow_imports)
