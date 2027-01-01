"""Entailment regimes for the SHACL engine: ``run_settings``, ``entailed_view`` and ``resolve_data_view``.

The closure is the project's own (``StarGraph.infer``: the RDFS closure native on pyoxigraph, the OWL 2 RL fragment by ``owl:rl``
for ``OWL-RDF-Based``, OWL 2 DL by HermiT or ``rustdl`` for ``OWL-Direct``), computed over the data graph plus the settings' ``ont_graph``.
The settings are one ``StarEntailment`` (``graph/entailment/star_entailment.py``) and the result is the entailed copy that object keeps for
the data's store: every class given the same object (``query()``, a processor, a ``StarRules``) finds the copy another made. The copy
holds the data, the ontology graph's triples (with what its imports load), the data graph's imports when the data graph's own ``follow_imports`` is true, and the entailed triples. The
caller's graphs are never mutated and nothing may write to the copy (rules write to an overlay on top of it, ``rules.new_overlay``).
Class targets and ``sh:class`` read ``rdf:type`` / ``rdfs:subClassOf`` straight from the copy, so the domain/range-inferred types and
the subclass closure are seen like any other triple.

The copy is kept until the store is written through this package (the write count of the store, ``union.version_of``; a write on a raw
store reference needs ``union.touch()``), or until the object is cleared; the object's ``cache`` says when it is made again. RDF and RDFS
are a copy here too: SHACL reads the data through triple lookups, not SPARQL text, so the query rewrite that answers them for ``query()``
cannot serve it (``docs/working`` notes the measurement).

``sh:entailment`` on the shapes graph (SHACL 1.2 Core 1.4) names regimes that apply to that run ON TOP of the object's: the run uses a
derived read-only object (``StarEntailment.with_extra_regimes``) that holds its copy in the user's object under its own key, and the user's
object is never changed. ``sh:RulesEntailment`` and rule-set IRIs are left to ``rules.entailment_selection``. Several regimes combine into
one entry, ``OWL-Direct`` too: the entailments of every regime in the set, the others also seeing what OWL-Direct inferred
(``infer._delta_for``; not a fixpoint over all of them).
"""

from __future__ import annotations

import threading
import weakref
from collections import OrderedDict
from collections.abc import Iterable
from typing import Any

import pyoxigraph as ox

from starlayer.graph.entailment import regime_name, star_entailment, unsupported_regimes
from starlayer.graph.entailment.infer import OWL_DIRECT_REGIME
from starlayer.shacl.engine.terms import (
    RDF,
    SH,
    engine_view,
    text,
    to_engine,
)
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


def normalise_regimes(regime: Any) -> frozenset:
    """The entailment regime IRIs of ``regime``: ``None`` (no entailment), a regime IRI (the W3C entailment regime
    IRIs ``sh:entailment`` uses, e.g. ``ENTAILMENT.RDFS``), or an iterable of them. A plain string must itself be such an IRI;
    names such as ``'rdfs'`` or ``'owlrl'`` are not registered regimes. Any text or IRI is accepted as a name, and one that is not
    a registered regime raises ``ExecutionError`` of kind ``"unsupported"`` (the message lists the regimes and the closest name);
    a value that is neither text nor an IRI is a ``TypeError``. The IRIs come back as pyoxigraph ``NamedNode``s."""
    if regime is None:
        return frozenset()
    items: Iterable = [regime] if isinstance(regime, str) or not hasattr(regime, "__iter__") else regime
    out = {regime_name(item) for item in items}  # text or an IRI; any other type is a TypeError
    error = unsupported_regimes(out)
    if error is not None:
        raise error
    return frozenset(ox.NamedNode(name) for name in out)


def _ontology_view(ont_graph: Any) -> Any:
    """``ont_graph`` as the engine reads it: a graph as an Oxigraph-backed graph whose every named graph counts (its axioms count wherever
    they sit; an rdflib graph is a ``TypeError``), an iterable of triples as engine-term triples, ``None`` as it is."""
    if ont_graph is None:
        return None
    if isinstance(ont_graph, ox.Store) or hasattr(ont_graph, "triples"):
        from starlayer.shacl.normalization import normalize_to_starlayer_graph

        return normalize_to_starlayer_graph(ont_graph, name="ontology graph", force_default_union=True)
    return [tuple(to_engine(x) for x in t) for t in ont_graph]


def run_settings(entailment: Any = None, shacl_graph: Any = None) -> Any:
    """The ``StarEntailment`` one run applies: ``entailment`` as it is (an object) or as its shared default (a regime or an iterable of
    them, ``None`` for none), made into a derived read-only snapshot only when the run needs it: the regimes the shapes graph declares with
    ``sh:entailment`` are added (for this run alone: the user's object never changes), and an ``ont_graph`` the engine reads in another form
    (an rdflib graph is refused, a dataset is its union) is replaced by that form. The derived object keeps its copies in the user's, so a
    second run finds them."""
    settings = star_entailment.resolve(entailment)
    changes: dict[str, Any] = {}
    ont = settings.ont_graph
    if ont is not None:
        viewed = _ontology_view(ont)
        if viewed is not ont:
            changes["ont_graph"] = viewed
    declared = declared_regimes(shacl_graph) if shacl_graph is not None else frozenset()
    extra = {text(r) for r in declared} - settings.regimes
    if not changes and not extra:
        return settings
    return settings._derive(extra=extra, **changes)


def ontology_graph(settings: Any) -> Any:
    """The settings' ontology graph when it is a graph (for the ``owl:imports`` resolution of a run), else ``None``: triples carry their own
    imports, which the closure reads."""
    ont = settings.ont_graph
    return ont if ont is not None and hasattr(ont, "triples") else None


def resolve_run_imports(data_graph: Any, shacl_graph: Any, settings: Any, *, imports_loader: StarLoader | None = None, follow_imports: bool | None = None) -> Any:
    """The ``owl:imports`` of the data, shapes and ontology graphs of a run, resolved or raising once (``imports.resolve_inputs``). The shapes
    graph's (or, with no shapes graph, the data graph's, read as shapes) are the processor's: ``follow_imports`` (``None``: true) and its own
    ``imports_loader``. The ontology graph's are the settings' (``StarEntailment.follow_imports`` / ``imports_loader``); the data graph's own are
    its own. Returns the shapes graph with its imports (``None``: the data graph is its own shapes graph and imports nothing the shapes would
    need). The ontology graph's and the data graph's imports are read again by the closure (``StarEntailment.view``), from the same kept result."""
    from starlayer.shacl.engine.imports import resolve_inputs

    shapes, _ontology = resolve_inputs(
        data_graph, shacl_graph, ontology_graph(settings), imports_loader=imports_loader, follow_imports=True if follow_imports is None else follow_imports,
        ontology_loader=settings.imports_loader, ontology_follow=settings.follow_imports,
    )
    return shapes


def entailed_view(data_graph: Any, entailment: Any = None) -> Any:
    """``data_graph`` closed under the regimes of ``entailment`` (a ``StarEntailment``, or a regime or iterable of them), as the kept
    copy of its store that object makes; with no regime, ``data_graph`` itself. Never mutates ``data_graph`` or the ontology graph, and nothing
    may write to the result.

    The copy is returned again until the store of ``data_graph`` (or of the ontology graph) is written to through this package, so validating
    unchanged data again, or running the same object's regime in a SPARQL query, does not run the closure again; the object's ``cache``
    says when it is made again. A regime named by the shapes graph is not seen here (``run_settings`` adds it).

    The result is the base of every action (``StarEntailment.view``): the data, the ontology graph and what its imports load, and (only when
    the data graph's own ``follow_imports`` is true) what the data graph's imports load, plus what the regimes entail. With no regime, no ontology graph and no
    followed import the result is ``data_graph`` itself."""
    data_graph = engine_view(data_graph, data=True)
    settings = star_entailment.resolve(entailment)
    # validation keeps what it did before: OWL-Direct raised on inconsistent data, OWL-RL never did (its error triples are data)
    report = OWL_DIRECT_REGIME not in settings.regimes
    return settings.view(data_graph, _report_inconsistent=report)


# --- the rules step -------------------------------------------------------------------------------------------------------------
#
# ``sh:entailment`` names regimes AND rules; the regimes close the data (``resolve_data_view``) and the rules then add what they infer.
# Every method that reads the data as ``validate()`` does takes this one step, so the ``rules`` setting means the same in each.

_RULES_KEPT = 8  # results kept per data view's store
_rules_lock = threading.RLock()
_rules_holders: weakref.WeakSet = weakref.WeakSet()  # the store versions that hold results, for ``clear_rules_cache``


def check_rules(rules: Any) -> Any:
    """``rules`` if it is ``True``, ``False`` or ``"auto"`` (the shapes graph decides: the rules run only when it declares ``sh:entailment``), else a ``TypeError``."""
    if isinstance(rules, bool) or (isinstance(rules, str) and rules == "auto"):
        return rules
    raise TypeError(f"rules must be True, False or \"auto\", not {rules!r}")


def rules_step(
    data_view: Any, shapes: Any, rules: bool | str, *, subclass_of_in_shapes_graph: bool = False, rule_limits: dict[str, Any] | None = None
) -> Any:
    """The ``RuleResult`` of the rules of ``shapes`` over ``data_view`` (its ``view`` is the data view plus what the rules inferred), or ``None``
    when they do not run: ``rules=False`` never runs them, ``"auto"`` runs them only when the shapes graph declares ``sh:entailment``
    (``rules.entailment_selection``), ``True`` always. ``data_view`` is what ``resolve_data_view`` returned: the rules read the entailed data.

    The result is kept with the store of ``data_view`` and returned again while neither it nor the shapes graph's store has been written to
    through this package (the stamp ``StarEntailment.view`` uses), for the same rule sets and ``subclass_of_in_shapes_graph``, so a second call
    on unchanged data does not run the rules again. A view that has no store is not kept. A failed run raises and is not kept.

    ``rule_limits`` holds ``max_iterations`` and ``max_triples`` when the caller sets them (else the engine's defaults); exceeding one is an
    ``ExecutionError`` of kind ``"limit"``, as in ``apply_shacl_rules()``."""
    limits = dict(rule_limits or {})
    rules = check_rules(rules)
    if rules is False:
        return None
    from starlayer.shacl.engine import rules as engine_rules

    active, sets = engine_rules.entailment_selection(shapes) if rules == "auto" else (True, None)
    if not active:
        return None
    sets = tuple(sets or ())
    data_store, shapes_store = getattr(data_view, "store", None), getattr(shapes, "store", None)
    if data_store is None or shapes_store is None:
        return engine_rules.apply_rules(data_view, shapes, rule_sets=sets or None, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, **limits)
    from starlayer.graph.execution import union

    data_version, shapes_version = union.version_of(data_store), union.version_of(shapes_store)
    key = (
        getattr(data_view, "default_union", None), getattr(data_view, "identifier", None),
        getattr(shapes, "default_union", None), getattr(shapes, "identifier", None), id(shapes_version), sets, subclass_of_in_shapes_graph,
    )
    stamps = (data_version.stamp(), shapes_version.stamp())  # taken before the rules run: a write that lands during them leaves the result stale
    with _rules_lock:
        entries = data_version.rules
        hit = entries.get(key) if entries is not None else None
        if hit is not None and hit[0] == stamps and hit[1]() is shapes_version:
            entries.move_to_end(key)
            return hit[2]
    result = engine_rules.apply_rules(data_view, shapes, rule_sets=list(sets) or None, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph, **limits)
    with _rules_lock:
        if data_version.rules is None:
            data_version.rules = OrderedDict()
            _rules_holders.add(data_version)
        data_version.rules[key] = (stamps, weakref.ref(shapes_version), result)
        data_version.rules.move_to_end(key)
        while len(data_version.rules) > _RULES_KEPT:
            data_version.rules.popitem(last=False)
    return result


def clear_rules_cache() -> None:
    """Drop every kept result of ``rules_step`` (they are made again by the next call)."""
    with _rules_lock:
        for version in list(_rules_holders):
            version.rules = None
        _rules_holders.clear()


def declared_regimes(shapes: Any) -> frozenset:
    """The entailment regime IRIs named by ``sh:entailment`` in ``shapes`` (rules entailment and rule sets excluded). An IRI
    that is neither a regime nor ``sh:RulesEntailment`` nor a ``sh:RuleSet`` raises ``ExecutionError`` of kind ``"unsupported"``
    (context ``"entailment regime"``, the message of ``unsupported_regimes``), as does a known but unsupported regime (D-entailment)
    and as ``infer()`` does for a name that is not registered."""
    out = set()
    shapes = engine_view(shapes)
    for _s, _p, o in shapes.triples((None, SH.entailment, None)):
        if o == SH.RulesEntailment or (o, RDF.type, SH.RuleSet) in shapes:
            continue
        error = unsupported_regimes([text(o)])
        if error is not None:
            raise error
        out.add(o)
    return frozenset(out)


def resolve_data_view(data_graph: Any, shacl_graph: Any = None, *, entailment: Any = None) -> Any:
    """The data view ``validate`` should run on: ``data_graph`` closed under the regimes of ``entailment`` (a ``StarEntailment``, or a regime
    IRI or an iterable of them; names such as ``'rdfs'`` are not accepted) plus those the shapes graph declares with ``sh:entailment``.
    ``data_graph`` itself when there is no regime, no ontology graph and no followed import. The set of regimes is part of the cache key
    (``StarEntailment.view``); the ontology graph is part of the base, as for ``entailed_view``."""
    data_graph = engine_view(data_graph, data=True)
    shapes = engine_view(shacl_graph) if shacl_graph is not None else data_graph
    return entailed_view(data_graph, run_settings(entailment, shapes))


def read_data(
    data_graph: Any, shacl_graph: Any, *, entailment: Any = None, rules: bool | str = "auto", subclass_of_in_shapes_graph: bool = False,
    imports_loader: StarLoader | None = None, follow_imports: bool | None = None,
) -> tuple[Any, Any]:
    """``(data, shapes)``: the data graph as ``validate`` reads it (imports resolved, closed under the regimes, plus what the rules infer) and the
    shapes graph with its imports. ``shacl_graph=None`` reads the shapes from the data graph. Nothing is written to either graph."""
    from starlayer.graph.entailment import star_entailment

    data_graph = engine_view(data_graph, "data graph", data=True)
    settings = star_entailment.resolve(entailment)
    shapes = resolve_run_imports(data_graph, shacl_graph, settings, imports_loader=imports_loader, follow_imports=follow_imports)
    shapes = shapes if shapes is not None else data_graph
    data = resolve_data_view(data_graph, shapes, entailment=settings)
    ruled = rules_step(data, shapes, rules, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
    return (data if ruled is None else ruled.view), shapes


__all__ = [
    "clear_rules_cache", "declared_regimes", "entailed_view", "normalise_regimes", "ontology_graph", "read_data", "resolve_data_view", "resolve_run_imports", "rules_step", "run_settings",
]
