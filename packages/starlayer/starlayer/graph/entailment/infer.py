"""``infer()``: RDF and RDFS closure natively; OWL-RL and OWL-DL through the ``starlayer-reasoning`` package.

The RDF and RDFS regimes are computed on pyoxigraph terms (``rdfs_closure.py``). The OWL-RL and combined regimes (``owlrl``) and
OWL-DL (HermiT, rustdl) work on rdflib graphs, so they live in ``starlayer-reasoning``, which this module calls only for those
regimes and which must be installed for them.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

import pyoxigraph as ox

from starlayer.graph import terms
from starlayer.graph.entailment import (
    ENTAILMENT,
    KNOWN_REGIMES,  # noqa: F401  (re-exported)
    OWL_DIRECT_REGIME,
    OWL_RL_REGIME,
    RDF_REGIME,
    RDFS_REGIME,
    regime_name,
)
from starlayer.graph.entailment.rdfs_closure import rdfs_delta

VALID_INFER_RETURN_MODES = frozenset({"full", "delta", "in-place"})
#: where owlrl's error nodes live, and the one ``OWL-Direct`` adds in its place when it reports an inconsistency
ERR_NS = "http://www.daml.org/2002/03/agents/agent-ont#"
_ERR_MESSAGE = ox.NamedNode(ERR_NS + "ErrorMessage")
_ERR_ERROR = ox.NamedNode(ERR_NS + "error")
DIRECT_INCONSISTENT_MESSAGE = "The graph is inconsistent under OWL 2 DL semantics."
#: the default ``timeout=`` of ``infer()`` for OWL-DL (seconds); the same value as ``starlayer_reasoning``'s own default
DEFAULT_TIMEOUT = 120.0

#: rdf:_n for a positive decimal integer without leading zeros (RDF Semantics, container membership properties); ASCII digits only
_CONTAINER_MEMBERSHIP = re.compile(re.escape(terms.RDF) + r"_[1-9][0-9]*")
_RDF = terms.RDF
_RDF_AXIOMATIC = tuple(ox.NamedNode(_RDF + n) for n in ("type", "subject", "predicate", "object", "reifies", "first", "rest", "value"))


def _regime_iri(x: Any) -> str:
    return regime_name(x)


def inconsistency_messages(delta: Iterable[tuple[Any, Any, Any]]) -> list[str]:
    """The ``err:error`` texts of the ``err:ErrorMessage`` nodes in ``delta`` (sorted); empty when the closure found no inconsistency."""
    triples = list(delta)
    nodes = {s for s, p, o in triples if p == terms.RDF_TYPE and o == _ERR_MESSAGE}
    return sorted({o.value for s, p, o in triples if p == _ERR_ERROR and s in nodes and isinstance(o, ox.Literal)})


def raise_inconsistent(messages: list[str], regimes: frozenset[str], engine: str) -> None:
    """``ExecutionError`` of kind ``"inconsistent"`` for an inconsistent closure, whichever regime found it; the reasoner's texts are in the message."""
    from starlayer.errors import ExecutionError

    named = "OWL-Direct" if OWL_DIRECT_REGIME in regimes else "OWL-RDF-Based"
    via = f", engine={engine!r}" if OWL_DIRECT_REGIME in regimes else ""
    raise ExecutionError(f"The entailment regime {named}{via} found the graph's data inconsistent: {' | '.join(messages)}", kind="inconsistent")


def _reasoning() -> Any:
    """The ``starlayer_reasoning`` package, or an ``ImportError`` that says how to install it."""
    try:
        import starlayer_reasoning
    except ImportError as exc:
        raise ImportError(
            "infer() with the OWL-RL or OWL-DL regimes needs the starlayer-reasoning package: `pip install starlayer-reasoning`"
        ) from exc
    return starlayer_reasoning


def _rdf_delta(g: Any) -> set[tuple[Any, Any, Any]]:
    """RDF entailment natively: rdfD2 (each predicate used is an ``rdf:Property``) and the RDF axiomatic triples for terms present.
    rdfD1/rdfD1a (datatype well-typing) are a deliberate scope reduction, as in the old code."""
    delta: set = set()
    existing = set(g.triples())
    all_terms: set = set()
    seen_predicates: set = set()
    fresh: list = []
    rdf_type, rdf_property = terms.RDF_TYPE, ox.NamedNode(_RDF + "Property")

    def add(candidate: tuple) -> None:
        if candidate not in existing and candidate not in delta:
            delta.add(candidate)
            fresh.append(candidate)

    def consider(triples: Iterable[tuple]) -> None:
        new_terms = []
        for s, p, o in triples:
            for t in (s, p, o):
                if t not in all_terms:
                    all_terms.add(t)
                    new_terms.append(t)
            if p not in seen_predicates:
                seen_predicates.add(p)
                add((p, rdf_type, rdf_property))
        for t in new_terms:
            if t in _RDF_AXIOMATIC:
                add((t, rdf_type, rdf_property))
            elif t == terms.RDF_NIL:
                add((t, rdf_type, ox.NamedNode(_RDF + "List")))
            elif isinstance(t, ox.NamedNode) and _CONTAINER_MEMBERSHIP.fullmatch(t.value):
                add((t, rdf_type, rdf_property))

    consider(list(existing))
    while fresh:
        batch, fresh[:] = list(fresh), []
        consider(batch)
    return delta


def _owl_direct_delta(g: Any, engine: str, timeout: Any) -> set[tuple[Any, Any, Any]]:
    if engine not in ("hermit", "rustdl"):
        raise ValueError(f"Unsupported engine {engine!r}; expected one of ['hermit', 'rustdl']")
    from starlayer.errors import ExecutionError

    try:
        return _reasoning().owl_direct_delta(g.triples(), engine=engine, timeout=timeout)
    except ExecutionError as error:
        if error.kind != "inconsistent":
            raise
        # nothing follows from a contradiction that the reasoner can tell us: the delta is the error node alone
        node = ox.BlankNode()
        return {(node, terms.RDF_TYPE, _ERR_MESSAGE), (node, _ERR_ERROR, ox.Literal(DIRECT_INCONSISTENT_MESSAGE))}


def _delta_for(g: Any, regimes: frozenset[str], engine: str, timeout: Any) -> set[tuple[Any, Any, Any]]:
    """The triples ``regimes`` entail that ``g`` does not hold: no input triple, no duplicate.

    A set with ``OWL-Direct`` and other regimes is the Direct delta (``engine``, ``timeout``) first, then the delta of the remaining
    regimes over ``g`` plus the Direct delta, so RDFS / OWL-RL rules see the subclass and type triples the DL reasoner found; the result is
    the union of the two. It is the entailments of every regime in the set with the others also seeing what OWL-Direct inferred, not a
    fixpoint over all the regimes (what RDFS or OWL-RL derive is not given back to the DL reasoner). Direct runs first because it is the
    one run that is slow and is given the data as it is, without the RDFS axiomatic triples; the cheap rule closures then run on its
    output. The SHACL engine uses this; ``infer()`` itself rejects the combination (``infer`` below).

    An inconsistency never raises here: OWL-RL's error nodes are in the delta as owlrl made them, and an inconsistent OWL-Direct run
    gives the one error node alone (and the rest's delta then reads over data plus that node). The callers decide, by
    ``inconsistency_messages``, whether it is an error."""
    if OWL_DIRECT_REGIME in regimes:
        rest = regimes - {OWL_DIRECT_REGIME}
        if not rest:
            return _owl_direct_delta(g, engine, timeout)
        # the input may already be closed under RDFS (data that holds an earlier closure, or a view of an entailed copy): the closure's
        # vocabulary triples (rdfs:Class subClassOf rdfs:Resource, every node typed rdfs:Resource, ...) make owlready2 fail with an
        # inheritance cycle and say nothing about the ontology, so the DL reasoner is not given them
        direct = _owl_direct_delta(_without_rdf_vocabulary(g), engine, timeout)
        from starlayer.graph import core

        seen = core.StarGraph()
        seen.extend(list(g.triples()) + list(direct))
        # the data's own triples are never in a delta, and the rest's delta is read over data + direct, so subtract direct too
        return direct | (_rules_delta(seen, rest) - direct)
    return _rules_delta(g, regimes)


_RDFS_NS = "http://www.w3.org/2000/01/rdf-schema#"
_RESOURCE = ox.NamedNode(_RDFS_NS + "Resource")


class _without_rdf_vocabulary:
    """``g`` without the triples about the RDF and RDFS vocabulary itself and without ``x rdf:type rdfs:Resource``."""

    def __init__(self, g: Any) -> None:
        self._g = g

    def triples(self) -> Iterable[tuple[Any, Any, Any]]:
        for t in self._g.triples():
            s, p, o = t
            if isinstance(s, ox.NamedNode) and s.value.startswith((_RDF, _RDFS_NS)):
                continue
            if p == terms.RDF_TYPE and o == _RESOURCE:
                continue
            yield t


def _rules_delta(g: Any, regimes: frozenset[str]) -> set[tuple[Any, Any, Any]]:
    """The delta of the RDF, RDFS and OWL-RL regimes in ``regimes`` (none of them OWL-Direct)."""
    delta: set = set()
    if RDF_REGIME in regimes:
        delta |= _rdf_delta(g)
    rest = regimes - {RDF_REGIME}
    if rest == {RDFS_REGIME}:
        delta |= rdfs_delta(g.triples())
    elif rest:
        delta |= _reasoning().owl_rl_delta(g.triples(), rdfs=RDFS_REGIME in rest, owl_rl=OWL_RL_REGIME in rest)
    return delta


def _ontology_triples(ont_graph: Any) -> list:
    """The triples of ``ont_graph``: a ``StarGraph`` (a dataset reads as its default graph) or any iterable of triples."""
    if ont_graph is None:
        return []
    if hasattr(ont_graph, "triples"):
        return list(ont_graph.triples())
    try:
        triples = list(ont_graph)
    except TypeError:
        raise TypeError(f"ont_graph must be a StarGraph or an iterable of triples, not {type(ont_graph).__name__}.") from None
    for triple in triples:
        if not (isinstance(triple, tuple) and len(triple) == 3):
            raise TypeError(f"ont_graph must hold (subject, predicate, object) triples, got {triple!r}.")
    return triples


def _reasoned(g: Any, ont_graph: Any, ont_imported: Any) -> Any:
    """``g`` as the reasoner reads it (the base: ``g`` itself, or its resolved copy when it follows its imports) plus ``ont_graph`` and the
    triples its imports load; ``g`` itself when there is nothing to add."""
    if ont_graph is None and not ont_imported:
        return g
    from starlayer.graph import core

    combined = core.StarGraph()
    combined.extend(list(g.triples()) + _ontology_triples(ont_graph) + list(ont_imported))
    return combined


def _check_delta(delta: Iterable[tuple[Any, Any, Any]], regimes: frozenset[str], engine: str) -> None:
    messages = inconsistency_messages(delta)
    if messages:
        raise_inconsistent(messages, regimes, engine)


def _new_result(g: Any) -> Any:
    """The empty graph a result is written into: ``g``'s kind, prefixes and import settings, and no entailment, since what it holds is already closed."""
    result = g.empty_like()
    result._set_held_entailment(None)
    return result


def infer(g: Any, entailment: Any = None, *, mode: str = "full", target_graph: Any = None) -> Any:
    """Materialize an RDFS / RDF / OWL-RL / OWL-DL entailment closure. See ``StarGraph.infer`` for the contract.

    ``mode`` "full" returns a new graph with the originals plus the entailed triples, "delta" one with only the new triples,
    "in-place" adds the new triples to ``g`` and returns it. ``entailment=None`` (the default) names no regime, so
    nothing is entailed: "full" returns a new graph equal to ``g``, "delta" an empty graph, "in-place" returns ``g`` unchanged (no import
    is read). ``entailment`` is otherwise a ``StarEntailment`` or the shorthand for one with no other
    setting, a regime IRI (``NamedNode`` or ``str``) or an iterable of them (``star_entailment.resolve``). ``target_graph`` must be an
    ``StarGraph`` / ``StarDataset``.

    Every other setting is the object's. The base graph is ``g`` as it reads itself: with ``g.follow_imports`` true, ``g`` plus the triples its
    ``owl:imports`` closure loads (loaded with ``g``'s own ``imports_loader``; every import must be resolved or the call raises ``ExecutionError``
    kind ``"import"`` before any reasoning, with every unresolved IRI on ``error.unresolved``); with it false no import of ``g`` is read, with or
    without a regime, and no loader is needed. The object cannot change this. The ``owl:imports`` of the object's ``ont_graph`` are followed when
    the object's ``follow_imports`` is true, with its ``imports_loader`` (``follow_imports=False`` loads nothing). The ``ont_graph`` is
    an ontology kept apart from the data that every regime reads with ``g`` and that is never part of the result (the other
    actions read it as part of the base graph; ``infer()`` returns only triples that are not in it); neither are the imported triples.

    ``engine`` and ``timeout`` (``None``: 120 seconds for OWL-Direct) apply to OWL-Direct only. ``cache`` has no effect here: ``infer()``
    returns a new graph, never keeps a closed copy, and does not read the one ``query()`` and SHACL keep (``"in-place"`` writes to ``g``,
    which would invalidate it). A set of regimes is accepted except OWL-Direct with another (the SHACL engine combines those), and at
    least one is needed.

    An OWL regime that finds the data inconsistent raises ``ExecutionError`` of kind ``"inconsistent"``, its message holding the reasoner's
    texts (owlrl's ``err:error`` literals); nothing is returned or added to ``g``. RDF and RDFS never find an inconsistency.
    """
    if mode not in VALID_INFER_RETURN_MODES:
        raise ValueError(f"mode must be one of {sorted(VALID_INFER_RETURN_MODES)}, got {mode!r}")
    if entailment is None:
        if target_graph is not None and mode == "in-place":
            raise ValueError("target_graph is meaningless with mode='in-place' - it mutates self directly.")
        if mode == "in-place":
            return g
        if target_graph is None:
            target_graph = _new_result(g)
        elif not hasattr(target_graph, "extend") or not hasattr(target_graph, "store"):
            raise TypeError(f"infer() target_graph must be a StarGraph or StarDataset, not {type(target_graph).__name__}.")
        if mode == "full":
            target_graph.extend(list(g.triples()))
        return target_graph
    from starlayer.graph.entailment import star_entailment

    settings = star_entailment.resolve(entailment)
    regimes = settings.regimes
    if not regimes:
        raise ValueError("entailment must name at least one entailment regime IRI.")
    if OWL_DIRECT_REGIME in regimes and len(regimes) > 1:
        raise ValueError(
            f"Unsupported entailment regime combination {sorted(regimes)!r}: OWL-Direct cannot be combined with another regime in infer() (the SHACL engine combines them)."
        )
    engine, ont_graph = settings.engine, settings.ont_graph
    timeout = DEFAULT_TIMEOUT if settings.timeout is None and OWL_DIRECT_REGIME in regimes else settings.timeout

    from starlayer.graph.followed import base_and_ontology

    base, ont_imported = base_and_ontology(g, ont_graph, settings.imports_loader, settings.follow_imports)  # every import, before any reasoning
    reasoned = _reasoned(base, ont_graph, ont_imported)
    if mode == "in-place":
        if target_graph is not None:
            raise ValueError("target_graph is meaningless with mode='in-place' - it mutates self directly.")
        delta = _delta_for(reasoned, regimes, engine, timeout)
        _check_delta(delta, regimes, engine)
        g.extend(delta)
        return g
    if target_graph is None:
        target_graph = _new_result(g)
    elif not hasattr(target_graph, "extend") or not hasattr(target_graph, "store"):
        raise TypeError(f"infer() target_graph must be a StarGraph or StarDataset, not {type(target_graph).__name__}.")
    delta = _delta_for(reasoned, regimes, engine, timeout)
    _check_delta(delta, regimes, engine)
    target_graph.extend(list(g.triples()) + list(delta) if mode == "full" else delta)
    return target_graph


def apply_rules(g: Any, rules: Any, *, mode: str = "full", target_graph: Any = None) -> Any:
    """What ``rules.apply_rules(data_graph=g)`` derives, returned as ``infer()`` returns a closure
    (``mode`` and ``target_graph`` as there). The rule set's own ``entailment`` is what it ran on and is in no result; the rules run on what ``g``'s held entailment makes of ``g``."""
    from starlayer.sparql import StarRuleSet

    if not isinstance(rules, StarRuleSet):
        raise TypeError(f"apply_rules() takes a StarRuleSet, not {type(rules).__name__}.")
    if mode not in VALID_INFER_RETURN_MODES:
        raise ValueError(f"mode must be one of {sorted(VALID_INFER_RETURN_MODES)}, got {mode!r}")
    if mode == "in-place" and target_graph is not None:
        raise ValueError("target_graph is meaningless with mode='in-place' - it mutates self directly.")
    if target_graph is not None and not (hasattr(target_graph, "extend") and hasattr(target_graph, "store")):
        raise TypeError(f"infer() target_graph must be a StarGraph or StarDataset, not {type(target_graph).__name__}.")
    derived = list(rules.apply_rules(data_graph=g).triples())
    if mode == "in-place":
        g.extend(derived)
        return g
    if target_graph is None:
        target_graph = _new_result(g)
    target_graph.extend(list(g.triples()) + derived if mode == "full" else derived)
    return target_graph
