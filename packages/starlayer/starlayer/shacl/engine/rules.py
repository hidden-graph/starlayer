"""SHACL 1.2 Inference Rules (editor's draft ``shacl12-inference-rules``), native engine.

``apply_rules(data_graph, shapes_graph, ...)`` runs the rules of the shapes graph over the data graph and returns a
``RuleResult``: the inferred triples and an ``InferredView`` (the data graph plus the inferred triples as an overlay).
The caller's data graph is never modified.

Supported (SHACL 1.2 forms only; no SHACL-AF 2017 behaviour, no JS rules, no pySHACL classes):

* ``sh:SPARQLRule`` (``sh:construct``, ``sh:prefixes``, ``$this`` pre-bound for shape rules, no binding for global
  rules) and instances of ``sh:SPARQLRuleTemplate`` (parameters pre-bound by local name);
* ``sh:TripleRule`` (``sh:subject`` / ``sh:predicate`` / ``sh:object`` node expressions, evaluated by
  ``starlayer.shacl.engine.expressions.evaluate_expression``, imported lazily);
* ``sh:rule`` (shape rules), rules with no shape (global rules), ``sh:condition`` (with the ``NodeShape`` + ``rdfs:Class``
  superclass extension), ``sh:deactivated``, ``sh:layer``, ``sh:order`` (order groups), ``sh:runOnce`` (once per focus
  node), ``sh:expectedPredicate`` (derived ``sh:defaultValue`` / ``sh:values`` triples, removed at layer end),
  ``sh:tempTriple`` (removed at the end), ``sh:RuleSet`` / ``sh:hasRule`` / ``sh:includesRuleSet``, ``sh:entailment``
  (``sh:RulesEntailment`` or rule-set IRIs), ``sh:ruleProcessor`` (any value: an unsupported processor is a failure).

The algorithm is the draft's pseudocode: layers ascending; per layer one pass over run-once rules (by order group), then
the iterating rules (by order group) repeated until nothing new is inferred.

Performance note: SPARQL runs on a materialised ``StarLayerGraph`` (base copy plus inferred), built once per
``InferredView`` and kept in step incrementally. A native overlay query (union dataset, or the backend's own
``sparql_query``) is the follow-up.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from starlayer.errors import ExecutionError, ShapeError
from starlayer.shacl.engine import xsd_values as xv
from starlayer.shacl.engine.executor import Context
from starlayer.shacl.engine.interface import Solutions, Term
from starlayer.shacl.engine.naming import locate
from starlayer.shacl.engine.plan import SH, Plan
from starlayer.shacl.engine import sparql_support as _sparql_support
from starlayer.shacl.engine.delta import delta_plan, rows_for, variant_text
from starlayer.shacl.engine.sparql_support import (
    batch_blocker,
    check_query,
    is_true,
    query_reads,
    with_prefixes,
)
from starlayer.shacl.engine.terms import (
    RDF,
    RDFS,
    Literal,
    engine_view,
    text,
    to_engine,
)
from starlayer.shacl.engine.terms import BlankNode as BNode
from starlayer.shacl.engine.terms import NamedNode as URIRef

Triple = tuple[Term, Term, Term]
_REIFIES = RDF.reifies
_SHNEX_VAR = URIRef("http://www.w3.org/ns/shacl-node-expr#var")
_THIS_VARIABLE = re.compile(r"[?$]this\b")  # the pre-bound focus node of a SPARQL query


# --------------------------------------------------------------------------------------------------------------------
# The overlay view


class InferredView:
    """A data graph plus inferred triples, as a ``GraphView`` (and ``SparqlCapable``). ``base`` is never modified. Engine
    terms in and out; ``base`` must be an engine-term view."""

    engine_terms = True

    @property
    def preserves_lexical_forms(self) -> bool:
        """The base's: inferred triples are held as terms, so the view is as faithful as its data."""
        return getattr(self.base, "preserves_lexical_forms", True)

    def __init__(self, base: Any) -> None:
        """Overlay inferred triples on ``base`` without modifying it."""
        self.base = base
        self._inferred: set[Triple] = set()
        self._index: tuple[dict, dict, dict] = ({}, {}, {})
        self._mat: Any = None

    # -- writes (inferred triples only)
    def add(self, triple: Triple) -> bool:
        """Add an inferred triple; True if it is new to the view (absent from base and from the inferred set)."""
        if triple in self._inferred or triple in self.base:
            return False
        self._inferred.add(triple)
        for idx, term in zip(self._index, triple, strict=True):
            idx.setdefault(term, set()).add(triple)
        if self._mat is not None:
            self._mat.add(triple)
        return True

    def remove(self, triple: Triple) -> None:
        """Remove an inferred triple (a triple of the base cannot be removed)."""
        if triple not in self._inferred:
            return
        self._inferred.discard(triple)
        for idx, term in zip(self._index, triple, strict=True):
            idx[term].discard(triple)
        self._mat = None  # rebuilt lazily on the next query

    @property
    def inferred(self) -> frozenset[Triple]:
        """A snapshot of the inferred triples, without those of the base."""
        return frozenset(self._inferred)

    def inferred_count(self) -> int:
        """How many triples have been inferred (``len(inferred)``, without making the snapshot)."""
        return len(self._inferred)

    # -- GraphView
    def _inferred_matching(self, s: Term | None, p: Term | None, o: Term | None) -> Iterator[Triple]:
        bound = [(idx, t) for idx, t in zip(self._index, (s, p, o), strict=True) if t is not None]
        if not bound:
            yield from list(self._inferred)
            return
        candidates = min((idx.get(t, set()) for idx, t in bound), key=len)
        for tr in list(candidates):
            if (s is None or tr[0] == s) and (p is None or tr[1] == p) and (o is None or tr[2] == o):
                yield tr

    def triples(self, pattern: tuple[Term | None, Term | None, Term | None]) -> Iterator[Triple]:
        """The base's matches for ``pattern``, then the inferred ones; ``None`` is a wildcard."""
        s, p, o = pattern
        yield from self.base.triples((s, p, o))
        yield from self._inferred_matching(s, p, o)  # inferred triples are never in base (see add)

    def objects(self, subject: Term | None = None, predicate: Term | None = None) -> Iterator[Term]:
        """The distinct objects of the matching triples, base and inferred."""
        seen: set = set()
        for _s, _p, o in self.triples((subject, predicate, None)):
            if o not in seen:
                seen.add(o)
                yield o

    def predicates(self, subject: Term | None = None, object: Term | None = None) -> Iterator[Term]:  # noqa: A002
        """The distinct predicates of the matching triples, base and inferred."""
        seen: set = set()
        for _s, p, _o in self.triples((subject, None, object)):
            if p not in seen:
                seen.add(p)
                yield p

    def subjects(self, predicate: Term | None = None, object: Term | None = None) -> Iterator[Term]:  # noqa: A002
        """The distinct subjects of the matching triples, base and inferred."""
        seen: set = set()
        for s, _p, _o in self.triples((None, predicate, object)):
            if s not in seen:
                seen.add(s)
                yield s

    def namespaces(self) -> Iterator[tuple[str, str]]:
        """The base graph's prefixes (report text and report graphs print prefixed names)."""
        return iter(self.base.namespaces())

    def items(self, head: Term) -> Iterator[Term]:
        """The members of the RDF list at ``head``."""
        seen: set = set()
        while head is not None and head != RDF.nil and head not in seen:
            seen.add(head)
            first = next(self.objects(head, RDF.first), None)
            if first is None:
                return
            yield first
            head = next(self.objects(head, RDF.rest), None)

    def predicate_objects(self, subject: Term | None = None) -> Iterator[tuple[Term, Term]]:
        """The ``(predicate, object)`` pairs of the matching triples, base and inferred, not de-duplicated."""
        for _s, p, o in self.triples((subject, None, None)):
            yield p, o

    def __contains__(self, triple: Triple) -> bool:
        """True if ``triple`` is in the base or among the inferred triples."""
        return triple in self._inferred or triple in self.base

    # -- SPARQL: through the materialised union
    def materialised(self) -> Any:
        """An ``StarLayerGraph`` holding the base and the inferred triples (built once, then kept in step by ``add`` / ``remove``)."""
        if self._mat is None and not self._inferred:
            from starlayer.graph.core import StarLayerGraph

            if isinstance(self.base, StarLayerGraph):
                return self.base  # nothing inferred yet: the base itself (the shared entailed copy). Not kept in ``_mat``: ``add`` writes there
        if self._mat is None:
            from starlayer.shacl.engine.graphs import new_graph

            mat = new_graph()
            mat.extend(list(self.base.triples((None, None, None))))
            mat.extend(list(self._inferred))
            self._mat = mat
        return self._mat

    def sparql_query(
        self, text: str, init_bindings: Mapping[str, Term] | None = None, custom_functions: Any = None
    ) -> Solutions:
        """Run a SPARQL query over the base plus the inferred triples, through ``materialised``."""
        return self.materialised().sparql_query(text, init_bindings, custom_functions)

    def sparql_query_batch(self, text: str, name: str, nodes: list, init_bindings: Mapping[str, Term] | None = None, custom_functions: Any = None) -> Any:
        """``SparqlBatchCapable.sparql_query_batch`` over the base plus the inferred triples, through ``materialised``."""
        return self.materialised().sparql_query_batch(text, name, nodes, init_bindings, custom_functions)

    def construct_batch(self, text: str, name: str, nodes: list, init_bindings: Mapping[str, Term] | None = None, custom_functions: Any = None) -> list[Triple] | None:
        """``construct`` for many values of the pre-bound variable ``name`` at once: the triples of all of them (``OxigraphGraph.sparql_construct_batch``)."""
        return self.materialised().engine_view().sparql_construct_batch(text, name, nodes, init_bindings, custom_functions)

    def construct(self, text: str, init_bindings: Mapping[str, Term] | None) -> list[Triple]:
        """Run a CONSTRUCT query over the base plus the inferred triples and return the triples."""
        import pyoxigraph as ox

        raw = self.materialised().engine_view()._run(text, dict(init_bindings or {}), None, None)
        if not isinstance(raw, ox.QueryTriples):
            raise ShapeError("sh:construct must be a CONSTRUCT query", kind="compile")
        return [(t.subject, t.predicate, t.object) for t in raw]


_OXIGRAPH_OVERLAY = os.environ.get("STARLAYER_SHACL_OVERLAY", "").strip().lower() == "oxigraph"


def use_oxigraph_overlay(enabled: bool = True) -> None:
    """Opt in (or out) of the Oxigraph-backed overlay (``overlay_oxigraph.OxigraphOverlay``) for inferred triples. The
    default is the Python ``InferredView``; the environment variable ``STARLAYER_SHACL_OVERLAY=oxigraph`` selects the
    Oxigraph one at import time. Experimental: see docs/working/archive/shacl-engine-overlay-oxigraph.md."""
    global _OXIGRAPH_OVERLAY
    _OXIGRAPH_OVERLAY = bool(enabled)


def new_overlay(base: Any) -> InferredView:
    """A fresh overlay over ``base`` (the selected implementation)."""
    if _OXIGRAPH_OVERLAY:
        from starlayer.shacl.engine.overlay_oxigraph import OxigraphOverlay

        return OxigraphOverlay(base)
    return InferredView(base)


# --------------------------------------------------------------------------------------------------------------------
# Rules read from the shapes graph


@dataclass
class Rule:
    """A rule read from the shapes graph, with its scheduling (layer, order, run_once) and its shapes and conditions."""

    node: Term
    types: tuple[Term, ...]
    layer: float
    order: float
    run_once: bool
    shapes: tuple[Term, ...]  # shapes that link the rule with sh:rule (empty: a global rule)
    conditions: tuple[Term, ...]
    expected_predicates: tuple[Term, ...]
    deactivated_exprs: tuple[Term, ...] = ()  # sh:deactivated values that are node expressions: evaluated per focus node (once for a global rule), see ``_active_runs``


@dataclass
class RuleResult:
    """``inferred``: the inferred triples that remain (temporary triples removed). ``view``: data graph + ``inferred``.
    ``failures``: the errors of failed rules (``ExecutionError``, with kind and context; empty on success). ``iterations``: iterating passes taken."""

    inferred: frozenset[Triple]
    view: InferredView
    failures: list[Exception] = field(default_factory=list)
    iterations: int = 0
    source_rules: tuple[tuple[Triple, Term, float, float, int], ...] = ()  # ``(inferred triple, rule node, layer, order, pass)`` for the rule(s) that added it, when asked for (``sh:sourceRule``, Rules 9)

    @property
    def ok(self) -> bool:
        """True when no rule failed."""
        return not self.failures


def _number(graph: Any, node: Term, pred: Term, default: float = 0) -> float:
    values = list(graph.objects(node, pred))
    if len(values) > 1:
        raise ShapeError(f"{node!r}: more than one {text(pred)}", kind="compile")
    if not values:
        return default
    v = values[0]
    n = xv.numeric(v)
    if n is None:
        raise ShapeError(f"{node!r}: {text(pred)} must be a numeric literal", kind="compile")
    return float(n)


def _boolean(graph: Any, node: Term, pred: Term) -> bool:
    values = list(graph.objects(node, pred))
    if len(values) > 1:
        raise ShapeError(f"{node!r}: more than one {text(pred)}", kind="compile")
    return bool(values) and is_true(values[0])


def _closure(graph: Any, start: Iterable[Term], step) -> list[Term]:
    seen: dict = {}
    queue = list(start)
    while queue:
        n = queue.pop()
        if n in seen:
            continue
        seen[n] = None
        queue.extend(step(n))
    return list(seen)


def _rule_classes(graph: Any) -> set[Term]:
    """``sh:Rule`` and everything below it by ``rdfs:subClassOf`` (SPARQLRule, TripleRule, templates, ...)."""
    return set(
        _closure(graph, [SH.Rule, SH.SPARQLRule, SH.TripleRule], lambda c: graph.subjects(RDFS.subClassOf, c))
    )


def all_rule_nodes(graph: Any) -> list[Term]:
    """Every rule of the graph (the default rule set): linked by ``sh:rule`` / ``sh:hasRule`` or an instance of a rule
    class; deterministic order of first discovery."""
    classes = _rule_classes(graph)
    found: dict = {}
    for _s, r in ((s, o) for s, _p, o in graph.triples((None, SH.rule, None))):
        found.setdefault(r, None)
    for _s, _p, r in graph.triples((None, SH.hasRule, None)):
        found.setdefault(r, None)
    for c in classes:
        for r in graph.subjects(RDF.type, c):
            found.setdefault(r, None)
    return list(found)


def rule_set_members(graph: Any, rule_sets: Iterable[Term]) -> list[Term]:
    """Rules of the given rule sets and the sets they include (transitively)."""
    sets = _closure(graph, rule_sets, lambda s: graph.objects(s, SH.includesRuleSet))
    members: dict = {}
    for s in sets:
        if (s, SH.ruleProcessor, None) in graph:  # a rule set that names a processor needs it, and none is available
            raise ExecutionError(f"{s!r}: sh:ruleProcessor is declared and no custom rule processor is available", kind="unsupported")
        for r in graph.objects(s, SH.hasRule):
            members.setdefault(r, None)
    return list(members)


def entailment_selection(shapes: Any) -> tuple[bool, list[Term]]:
    """What ``sh:entailment`` on the shapes graph asks of the rules engine: ``(active, rule_sets)``. ``active`` is False
    when no ``sh:RulesEntailment`` nor rule-set IRI is declared. ``sh:RulesEntailment`` means the default rule set (all
    rules); rule-set IRIs select those sets, unless ``sh:RulesEntailment`` is also present (then all run together)."""
    shapes = engine_view(shapes)
    values = [o for _s, _p, o in shapes.triples((None, SH.entailment, None))]
    sets = [v for v in values if (v, RDF.type, SH.RuleSet) in shapes]
    wants_all = SH.RulesEntailment in values
    return bool(wants_all or sets), ([] if wants_all else sets)


def _rule_off(graph: Any, node: Term) -> bool:
    """Whether the rule's ``sh:deactivated`` is the literal ``true`` (the rule then does not run at all). A value that is not a literal is a node
    expression (``_deactivated_exprs``), decided when the rule runs. More than one value is a ``ShapeError``."""
    values = list(graph.objects(node, SH.deactivated))
    if len(values) > 1:
        raise ShapeError(f"{node!r}: more than one {text(SH.deactivated)}", kind="compile")
    return bool(values) and isinstance(values[0], Literal) and is_true(values[0])


def _deactivated_exprs(graph: Any, node: Term) -> tuple[Term, ...]:
    return tuple(v for v in graph.objects(node, SH.deactivated) if not isinstance(v, Literal))


def read_rule(graph: Any, node: Term) -> Rule:
    """Read the rule at ``node`` from the shapes graph.

    Raises ``ShapeError`` if the node has no rule type, or has several values or a non-numeric value for ``sh:layer`` /
    ``sh:order``, or several ``sh:runOnce`` values. Raises ``ExecutionError`` of kind ``unsupported`` if it has a
    ``sh:ruleProcessor`` on it, its types or a rule set containing it: the shapes are correct, and no custom processor exists.
    """
    classes = _rule_classes(graph)
    types = tuple(t for t in graph.objects(node, RDF.type) if t in classes)
    if not types:
        raise ShapeError(f"{node!r}: a rule needs an rdf:type that is a subclass of sh:Rule", kind="compile")
    # "A rules engine that encounters rules or rule sets with a value for sh:ruleProcessor that they are unable to handle MUST report
    # a failure" (SHACL 1.2 Inference Rules): a rule that runs is asked about itself and its types, and about every rule set that
    # contains it and every rule set those include ("the values of sh:ruleProcessor from an included rule set also apply to the
    # including rule set"). A rule that does not run (deactivated, or not selected) is not asked, and nor is a rule set none
    # of whose rules runs.
    containing = _closure(graph, graph.subjects(SH.hasRule, node), lambda rs: graph.objects(rs, SH.includesRuleSet))
    for holder in (node, *types, *containing):
        if (holder, SH.ruleProcessor, None) in graph:
            raise ExecutionError(f"{holder!r}: sh:ruleProcessor is declared and no custom rule processor is available", kind="unsupported")
    return Rule(
        node=node,
        types=types,
        layer=_number(graph, node, SH.layer),
        order=_number(graph, node, SH.order),
        run_once=_boolean(graph, node, SH.runOnce),
        shapes=tuple(dict.fromkeys(graph.subjects(SH.rule, node))),
        conditions=tuple(graph.objects(node, SH.condition)),
        expected_predicates=tuple(graph.objects(node, SH.expectedPredicate)),
        deactivated_exprs=_deactivated_exprs(graph, node),
    )


# --------------------------------------------------------------------------------------------------------------------
# Execution


def _well_formed(t: Triple) -> bool:
    s, p, o = t
    return isinstance(s, (URIRef, BNode)) and isinstance(p, URIRef) and o is not None


_NOW_TOKEN = re.compile(r"""[#"'<]|(?<![\w:?$])NOW\s*\(\s*\)""", re.IGNORECASE)


def _fix_now(text: str, now: str) -> str:
    """``text`` with every ``NOW()`` call (not inside a comment, string or IRI) replaced by the dateTime literal ``now``."""
    from starlayer.graph.execution.run import _IRI_AT, _STRING_AT

    out: list[str] = []
    i = 0
    while (m := _NOW_TOKEN.search(text, i)) is not None:
        c = m.group()
        if c == "#":
            end = text.find("\n", m.start())
            end = len(text) if end < 0 else end
        elif c in "\"'<":
            token = (_IRI_AT if c == "<" else _STRING_AT).match(text, m.start())
            end = token.end() if token else m.end()
        else:
            out.append(text[i : m.start()])
            out.append(now)
            i = m.end()
            continue
        out.append(text[i:end])
        i = end
    out.append(text[i:])
    return "".join(out)


class _Run:
    skip_unchanged = True  # a rule whose inputs did not change since it last ran is not run again (``_unchanged``); False runs every rule every iteration
    semi_naive = True  # a rule that is run again is given only the triples added since it last ran, when its query allows it (``_delta_variants``); False runs the whole query

    def __init__(self, view: InferredView, plan: Plan, max_iterations: int, max_triples: int | None) -> None:
        # Inference Rules 11.1: NOW() returns the same result in all SPARQL rules during the execution of a rule set
        self.now = '"' + datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ") + '"^^<http://www.w3.org/2001/XMLSchema#dateTime>'
        self.view = view
        self.plan = plan
        self.shapes = plan.shapes_graph
        self.max_iterations = max_iterations
        self.max_triples = max_triples
        self.done_once: set = set()  # (rule, focus) of run-once rules already executed
        self._texts: dict[Term, tuple[str, dict[str, Term]]] = {}  # rule -> (its CONSTRUCT text, its template's constants), see ``_sparql_text``
        # What changed, for ``_unchanged``: ``tick`` counts the calls of ``add_inferred`` that added something; ``changes[p]`` is the tick of the last triple with
        # predicate ``p`` added, ``any_change`` of the last triple at all; ``ran_at[rule]`` is the tick at which a rule last ran.
        self.tick = 0
        self.any_change = 0
        self.changes: dict[Term, int] = {}
        self.ran_at: dict[Term, int] = {}
        self._reads: dict[Term, tuple[frozenset | None, bool]] = {}
        self.log: list[Triple] = []  # every triple the rules added to the view, in the order they were added
        self.ran_log: dict[Term, int] = {}  # rule -> the length of ``log`` when it last ran: what it has not seen is ``log[ran_log[rule]:]``
        self._target_reads: dict[Term, frozenset | None] = {}
        self._triple_cache: dict[Term, tuple] = {}
        self._foci_cache: dict[Term, tuple[int, list]] = {}
        self.derived: set[Triple] = set()  # sh:defaultValue / sh:values triples of the current layer
        self.iterations = 0
        self.source_rules: list[tuple[Triple, Term, float, float, int]] | None = None  # set to a list to record which rule added each triple
        self.all_source_rules = False  # with ``source_rules``: record every rule that produces a triple, not only the one that added it
        self.added: set[Triple] = set()  # the triples the last ``add_inferred`` added

    def run_group(self, ctx: Context, group: list[Rule]) -> list[tuple[Rule, list[Triple]]]:
        """What each rule of ``group`` produces over ``ctx`` (every rule of a group reads the same graph)."""
        out: list[tuple[Rule, list[Triple]]] = []
        for rule in group:
            if self._unchanged(rule):
                continue
            since = self.ran_log.get(rule.node)
            self.ran_at[rule.node] = self.tick
            self.ran_log[rule.node] = len(self.log)
            out.append((rule, self.execute(ctx, rule, since)))
        return out

    def run_and_add(self, ctx: Context, group: list[Rule], layer: float, pass_number: int) -> bool:
        """Run ``group`` and add what it produced; True if that added a triple. A rule is recorded (``sh:sourceRule``) only for the
        triples this group added: a triple already in the data or the inference graph gets no record, whoever produces it again."""
        produced = self.run_group(ctx, group)
        changed = self.add_inferred([t for _rule, triples in produced for t in triples])
        if self.source_rules is not None:
            if self.all_source_rules:  # every rule whose output contains the triple, even one already in the data or added by another rule
                self.source_rules.extend((t, rule.node, layer, rule.order, pass_number) for rule, triples in produced for t in triples)
            else:
                self.source_rules.extend((t, rule.node, layer, rule.order, pass_number) for rule, triples in produced for t in triples if t in self.added)
        return changed

    # -- skipping a rule whose inputs did not change
    def _reads_of(self, rule: Rule) -> tuple[frozenset | None, bool]:
        """What a rule's result depends on, as ``(predicates, volatile)`` (``sparql_support.query_reads``): the predicates its query reads and those its focus
        nodes are found by, or ``None`` when that cannot be told (a condition, a target other than a node, a class, subjects or objects of a predicate, or a
        query that can read anything); and whether it gives other answers to the same data. A rule that is not a SPARQL rule is volatile: it is always run."""
        found = self._reads.get(rule.node)
        if found is None:
            found = self._reads[rule.node] = self._with_deactivation_reads(rule, self._compute_reads(rule))
        return found

    def _with_deactivation_reads(self, rule: Rule, found: tuple[frozenset | None, bool]) -> tuple[frozenset | None, bool]:
        """``found`` plus what the rule's ``sh:deactivated`` expressions read; volatile when that cannot be told (the rule is then always run)."""
        if not rule.deactivated_exprs:
            return found
        from starlayer.shacl.engine.expressions import expression_reads

        reads, volatile = found
        try:
            extra = [expression_reads(self.shapes, expr) for expr in rule.deactivated_exprs]
        except Exception:  # noqa: BLE001  (an expression that is wrong is run, and fails, as it would)
            return None, True
        if volatile or any(e is None for e in extra):
            return None, True
        return (None if reads is None else frozenset(reads.union(*extra))), False

    def _compute_reads(self, rule: Rule) -> tuple[frozenset | None, bool]:
        if SH.TripleRule in rule.types:
            return self._triple_reads(rule)
        try:
            text, _constants = self._sparql_text(rule)
            reads, volatile = query_reads(text)
        except Exception:  # noqa: BLE001  (a rule that is wrong is run, and fails, as it always did)
            return None, True
        if volatile:
            return None, True
        targets = self._target_reads_of(rule)
        if reads is None or targets is None:
            return None, False
        return frozenset(reads | targets), False

    def _triple_reads(self, rule: Rule) -> tuple[frozenset | None, bool]:
        """What a ``sh:TripleRule`` reads: the predicates its subject, predicate and object expressions read (``expressions.expression_reads``) and what its focus nodes
        are found by. When that cannot be told for any of them the rule is volatile (always run), as it was before."""
        from starlayer.shacl.engine.expressions import expression_reads

        try:
            reads: set = set()
            for _pred, expr in self._triple_expressions(rule):
                found = frozenset() if expr is None else expression_reads(self.shapes, expr)
                if found is None:
                    return None, True
                reads |= found
        except Exception:  # noqa: BLE001  (a rule that is wrong is run, and fails, as it always did)
            return None, True
        targets = self._target_reads_of(rule)
        if targets is None:
            return None, True
        return frozenset(reads | targets), False

    def _target_reads_of(self, rule: Rule) -> frozenset | None:
        """What the focus nodes of a rule are found by: ``rdf:type`` and ``rdfs:subClassOf`` for a class target, the predicate of subjects-of and objects-of,
        ``sh:shape``; nothing for a node. ``None`` when that cannot be told (a condition, ``sh:targetWhere``, a node expression, anything else)."""
        if rule.node in self._target_reads:
            return self._target_reads[rule.node]
        found: frozenset | None
        if rule.conditions:
            found = None
        else:
            reads: set = set()
            found = frozenset()
            for shape_node in rule.shapes:
                for predicate, value in self.plan.shape(shape_node).targets:
                    if predicate == SH.targetClass:
                        reads.update((RDF.type, RDFS.subClassOf))
                    elif predicate in (SH.targetSubjectsOf, SH.targetObjectsOf) and isinstance(value, URIRef):
                        reads.add(value)
                    elif predicate == SH.shape:
                        reads.add(SH.shape)  # (the nodes that say ``sh:shape`` of it)
                    elif predicate == SH.targetNode and not isinstance(value, BNode):
                        continue  # (a node: its own focus node, whatever the data says)
                    else:  # sh:targetWhere, a node expression, anything else
                        found = None
                        break
                if found is None:
                    break
            if found is not None:
                found = frozenset(reads)
        self._target_reads[rule.node] = found
        return found

    def _foci(self, ctx: Context, rule: Rule) -> list[Term]:
        """``focus_nodes``, kept while nothing the focus nodes are found by has changed (a rule is run in many iterations, and finding its focus nodes costs
        a pass over the nodes of its targets each time, whatever its query costs)."""
        targets = self._target_reads_of(rule) if self.semi_naive else None
        cached = self._foci_cache.get(rule.node)
        if targets is not None and cached is not None and all(self.changes.get(p, 0) <= cached[0] for p in targets):
            return cached[1]
        found = self.focus_nodes(ctx, rule)
        if targets is not None:
            self._foci_cache[rule.node] = (self.tick, found)
        return found

    def _delta_variants(self, rule: Rule, since: int | None) -> list[tuple[str, frozenset | None]] | None:
        """For a SPARQL rule that ran before, the queries that give what it gives from the triples added since (``delta.py``) with, for each, the focus nodes it
        is about when that can be told (``None``: all of them), or ``None`` when it has to run whole: it has not run, its query is not monotone, a predicate
        it reads changed in a way a variant cannot take (a path, a pattern it has none for, the focus nodes' own inputs, a blank node), or this is switched off."""
        if not self.semi_naive or not self.skip_unchanged or since is None or rule.run_once or SH.TripleRule in rule.types or rule.deactivated_exprs:
            return None  # (a rule with a deactivation expression runs whole: what it reads for that is not in the query's patterns)
        reads, volatile = self._reads_of(rule)
        targets = self._target_reads_of(rule)
        if volatile or reads is None or targets is None:
            return None
        try:
            text, _constants = self._sparql_text(rule)
        except Exception:  # noqa: BLE001  (the run says what is wrong with it)
            return None
        plan = delta_plan(text)
        if plan is None:
            return None
        changed: dict[Term, list[Triple]] = {}
        for t in self.log[since:]:
            if t[1] in reads:
                changed.setdefault(t[1], []).append(t)
        if any(p in targets or p in plan.other or p not in plan.predicates() for p in changed):
            return None
        from starlayer.graph.execution.run import _has_blank

        variants: list[tuple[str, frozenset | None]] = []
        for pattern in plan.patterns:
            triples = changed.get(pattern.predicate)
            if not triples:
                continue
            if any(_has_blank(t[0]) or _has_blank(t[2]) for t in triples):
                return None
            rows = rows_for(pattern, triples)
            if rows:
                column = pattern.columns.index("this") if "this" in pattern.columns else None
                variants.append((variant_text(pattern, rows), None if column is None else frozenset(r[column] for r in rows)))
        return variants

    def _unchanged(self, rule: Rule) -> bool:
        """Whether running ``rule`` again would give what it gave: it has run, and no triple it can read has been added since (``query_reads``; with
        nothing known about what it reads, no triple at all). Its answer is then the triples it already added, so there is nothing to do; the fixpoint, the
        iterations and the records of which rule gave which triple are those of running it. Never for a run-once rule, a volatile one, or when switched off."""
        since = self.ran_at.get(rule.node)
        if not self.skip_unchanged or since is None or rule.run_once:
            return False
        reads, volatile = self._reads_of(rule)
        if volatile:
            return False
        if reads is None:
            return self.any_change <= since
        return all(self.changes.get(p, 0) <= since for p in reads)

    # -- focus nodes
    def _conditions(self, rule: Rule) -> list[Term]:
        out: list[Term] = []
        for cond in rule.conditions:
            if self._deactivated(cond):
                continue
            out.append(cond)
            if self._is_node_shape_class(cond):
                for sup in _closure(
                    self.shapes, self.shapes.objects(cond, RDFS.subClassOf), lambda c: self.shapes.objects(c, RDFS.subClassOf)
                ):
                    if sup != cond and self._is_node_shape_class(sup) and not self._deactivated(sup):
                        out.append(sup)
        return list(dict.fromkeys(out))

    def _deactivated(self, node: Term) -> bool:
        return _boolean(self.shapes, node, SH.deactivated)

    def _is_node_shape_class(self, node: Term) -> bool:
        """A SHACL instance of both ``sh:NodeShape`` and ``rdfs:Class``: by its types and their ``rdfs:subClassOf`` closure, and
        ``sh:ShapeClass`` is a subclass of both (SHACL vocabulary), whether or not the shapes graph says so."""
        g = self.shapes
        types = set(_closure(g, g.objects(node, RDF.type), lambda c: g.objects(c, RDFS.subClassOf)))
        if SH.ShapeClass in types:
            types |= {SH.NodeShape, RDFS.Class}
        return SH.NodeShape in types and RDFS.Class in types

    def focus_nodes(self, ctx: Context, rule: Rule) -> list[Term]:
        if not rule.shapes:
            return []
        out: dict = {}
        conditions = self._conditions(rule)
        for shape_node in rule.shapes:
            if self._deactivated(shape_node):
                continue
            for n in ctx.shape_focus(ctx.shape(shape_node)):
                if n in out:
                    continue
                try:
                    if all(ctx.conforms(c, n) for c in conditions):
                        out[n] = None
                except (ShapeError, ExecutionError) as exc:
                    raise _prefixed(exc, f"{rule.node!r}: sh:condition check failed: ", _rule_context(rule))
        return list(out)

    # -- executing one rule: returns the triples it infers (not yet filtered against the view)
    def execute(self, ctx: Context, rule: Rule, since: int | None = None) -> list[Triple]:
        focus = self._foci(ctx, rule)
        if rule.deactivated_exprs:
            if rule.shapes:
                focus = [f for f in focus if not self._off_at(ctx, rule, f)]
            elif self._off_at(ctx, rule, None):
                return []
        if rule.run_once:
            if rule.shapes:
                focus = [f for f in focus if (rule.node, f) not in self.done_once]
                self.done_once.update((rule.node, f) for f in focus)
            else:
                if (rule.node, None) in self.done_once:
                    return []
                self.done_once.add((rule.node, None))
        runs: list[Term | None] = focus if rule.shapes else [None]
        out: list[Triple] = []
        if SH.TripleRule in rule.types:
            for f in runs:
                out.extend(self._triple_rule(ctx, rule, f))
        else:
            variants = self._delta_variants(rule, since)
            if variants is None:
                out.extend(self._run_sparql(rule, runs, None))
            else:
                for text, nodes in variants:  # (what the triples added since give, for the focus nodes they are about)
                    out.extend(self._run_sparql(rule, runs if nodes is None else [f for f in runs if f in nodes], text))
        return [t for t in out if _well_formed(t)]

    def _off_at(self, ctx: Context, rule: Rule, focus: Term | None) -> bool:
        """Whether the rule is deactivated at ``focus`` (``None`` for a global rule): one of its ``sh:deactivated`` expressions outputs exactly the node
        ``true``, as for a shape. An expression that cannot be evaluated fails the rule (``ExecutionError`` kind ``"expression"``)."""
        from starlayer.shacl.engine.terms import TRUE

        evaluate = _evaluator()
        for expr in rule.deactivated_exprs:
            try:
                if list(evaluate(ctx, expr, focus, None)) == [TRUE]:
                    return True
            except (ShapeError, ExecutionError) as exc:
                raise _prefixed(exc, f"{rule.node!r}: sh:deactivated expression failed: ", _rule_context(rule))
        return False

    def _run_sparql(self, rule: Rule, runs: list[Term | None], text: str | None) -> list[Triple]:
        """The triples of a SPARQL rule's query ``text`` (its own when ``None``) for these focus nodes: the IRI ones in one run, the rest one by one."""
        out: list[Triple] = []
        if rule.shapes and len(runs) > 1:
            batched, runs = self._construct_batch(rule, runs, text)
            out.extend(batched)
        for f in runs:
            out.extend(self._sparql_rule(rule, f, text))
        return out

    def _sparql_text(self, rule: Rule) -> tuple[str, dict[str, Term]]:
        """The CONSTRUCT text of a SPARQL rule, with its prefixes and ``NOW()`` filled in, and the values of its template's parameters (pre-bound
        in every run of it): read once per rule per run. Raises ``ShapeError`` for a rule that is not well formed, every time it is asked."""
        key = rule.node
        found = self._texts.get(key)
        if found is not None:
            return found
        g = self.shapes
        template = self._template_of(rule)
        holder = rule.node
        constants: dict[str, Term] = {}
        constructs = list(g.objects(rule.node, SH.construct))
        if template is not None and (template, SH.construct, None) in g:
            holder = template
            constructs = list(g.objects(template, SH.construct))
            constants.update(self._template_bindings(rule, template))
        if SH.SPARQLRule not in rule.types and template is None:
            raise ExecutionError(f"{rule.node!r}: unsupported rule type {sorted(text(t) for t in rule.types)}", kind="unsupported")
        if len(constructs) != 1 or not isinstance(constructs[0], Literal):
            raise ShapeError(f"{rule.node!r}: exactly one string sh:construct is required", kind="compile")
        prefix_holder = holder if (holder, SH.prefixes, None) in g else rule.node
        found = self._texts[key] = (_fix_now(with_prefixes(self.plan, prefix_holder, constructs[0].value), self.now), constants)
        return found

    def _sparql_rule(self, rule: Rule, focus: Term | None, run_text: str | None = None) -> list[Triple]:
        text, constants = self._sparql_text(rule)
        bindings: dict[str, Term] = {**({} if focus is None else {"this": focus}), **constants}
        # the same forbidden constructs as for sh:select and sh:ask (SHACL 1.2 SPARQL Extensions, "Pre-binding of Variables"):
        # MINUS, SERVICE (which would send a request from the shapes graph), VALUES / assignment of a pre-bound variable;
        # a global rule has no pre-binding, so only SERVICE applies to it
        try:
            check_query(self.plan, text, bindings, construct=True, pre_binding=focus is not None)
            return self.view.construct(text if run_text is None else run_text, bindings)
        except (ShapeError, ExecutionError) as exc:  # the query does not parse or uses something the engine refuses; or a function of it failed
            raise _prefixed(exc, f"{rule.node!r}: SPARQL rule failed: ", _rule_context(rule))  # the cause keeps its class and kind
        except Exception as exc:  # noqa: BLE001  (a foreign exception: the query does not evaluate, which fails the rule)
            raise ExecutionError(f"{rule.node!r}: SPARQL rule failed: {exc}", kind="rule", context=_rule_context(rule)) from exc

    def _construct_batch(self, rule: Rule, foci: list[Term | None], run_text: str | None = None) -> tuple[list[Triple], list[Term | None]]:
        """The triples of a SPARQL rule for its IRI focus nodes, from one run of its query (``construct_batch``), and the focus nodes still to be run one
        by one. The triples of a CONSTRUCT are a set, so the one run gives what the runs for the nodes give together, when the query's rows for a node
        depend on that node alone (``sparql_support.batch_blocker``). Nothing is batched, and every node is left to the one-by-one run (which says what is
        wrong with a rule that is wrong), when the graph cannot do it, the query is not one it may, there are fewer than two nodes, or anything fails."""
        todo = [f for f in foci if isinstance(f, URIRef)]
        if len(todo) < 2 or not hasattr(self.view, "construct_batch"):
            return [], foci
        try:
            text, constants = self._sparql_text(rule)
            if batch_blocker(text, construct=True) is not None:
                return [], foci
            check_query(self.plan, text, ("this", *constants), construct=True, pre_binding=True)
            triples: list[Triple] = []
            size = _sparql_support._BATCH_SIZE
            for start in range(0, len(todo), size):
                found = self.view.construct_batch(text if run_text is None else run_text, "this", todo[start : start + size], constants)
                if found is None:
                    return [], foci
                triples.extend(found)
        except Exception:  # noqa: BLE001  (the one-by-one run raises it, for the node it belongs to, in the words it always did)
            return [], foci
        return list(dict.fromkeys(triples)), [f for f in foci if not isinstance(f, URIRef)]

    def _template_of(self, rule: Rule) -> Term | None:
        """The rule template ``rule`` instantiates: its type, or the nearest superclass of that type (``rdfs:subClassOf``)
        that carries the ``sh:construct``; the first type that is not a built-in rule class when none does."""
        g = self.shapes
        custom = [t for t in rule.types if t not in (SH.SPARQLRule, SH.TripleRule, SH.Rule)]
        for t in custom:
            for c in _closure(g, [t], lambda c: g.objects(c, RDFS.subClassOf)):
                if (c, SH.construct, None) in g:
                    return c
        return custom[0] if custom else None

    def _template_bindings(self, rule: Rule, template: Term) -> dict[str, Term]:
        from starlayer.shacl.engine.components.sparql_components import _parameters

        out: dict[str, Term] = {}
        for pred, name, optional in _parameters(self.shapes, template, allow_all_optional=True):
            values = list(self.shapes.objects(rule.node, pred))
            if len(values) > 1:
                raise ShapeError(f"{rule.node!r}: more than one value for template parameter {text(pred)}", kind="compile")
            if values:
                out[name] = values[0]
            elif not optional:
                raise ShapeError(f"{rule.node!r}: missing value for template parameter {text(pred)}", kind="compile")
        return out

    def _uses_focus_node(self, ctx: Context, rule: Rule) -> str | None:
        """What in the node expressions of the rule's ``sh:subject`` / ``sh:predicate`` / ``sh:object``, at any depth, reads the focus node,
        or ``None``: ``shnex:var "focusNode"``; a form whose input is the focus node when it gives none (``shnex:pathValues`` without a
        ``shnex:focusNode``, ``shnex:flatMap`` / ``shnex:findFirst`` / ``shnex:matchAll`` without ``shnex:nodes``); a ``sh:select`` or
        ``sh:sparqlExpr`` that uses ``$this``. A static walk, because with no focus node these evaluate to an empty result (or to a value
        that is wrong, such as ``shnex:count`` of nothing), the same as an expression that is empty for another reason. The body of a
        ``shnex:flatMap`` runs at each of its nodes, not at the focus node, and a form with an explicit input that gives a constant does
        not read the focus node: neither is flagged. The body of a custom function called in the expressions is walked too."""
        from starlayer.shacl.engine.expressions import SHNEX, _custom_functions

        g = self.shapes
        custom = _custom_functions(ctx)
        seen: set = set()
        stack = [(o, True) for pred in (SH.subject, SH.predicate, SH.object) for o in g.objects(rule.node, pred)]
        while stack:
            node, live = stack.pop()  # live: the focus node of the rule is the focus node of this expression
            if (node, live) in seen or not isinstance(node, BNode):  # an IRI or literal is a constant, not an expression to look into
                continue
            seen.add((node, live))
            if live:
                preds = {p for _s, p, _o in g.triples((node, None, None))}
                for form in ("pathValues", "flatMap", "findFirst", "matchAll"):
                    if URIRef(SHNEX + form) in preds:
                        missing = "focusNode" if form == "pathValues" else "nodes"
                        if URIRef(SHNEX + missing) not in preds:
                            return f"shnex:{form} without a shnex:{missing}"  # str-ok: plain Python names, not terms
                for query, name in ((SH.select, "sh:select"), (SH.sparqlExpr, "sh:sparqlExpr")):
                    for o in g.objects(node, query):
                        if isinstance(o, Literal) and _THIS_VARIABLE.search(str(o.value)):  # str-ok: the lexical form of a literal
                            return f"{name} that uses $this"
            for fn in {custom[p] for _s, p, _o in g.triples((node, None, None)) if p in custom}:
                stack.extend((body, live) for body in g.objects(fn, SH.bodyExpression))
            for _s, p, o in g.triples((node, None, None)):
                if p == _SHNEX_VAR and isinstance(o, Literal) and o.value == "focusNode" and live:
                    return 'shnex:var "focusNode"'
                if p == URIRef(SHNEX + "pathValues"):  # a path, not an expression
                    continue
                stack.append((o, live and p != URIRef(SHNEX + "flatMap")))
        return None

    def _triple_expressions(self, rule: Rule) -> tuple[tuple[Term, Term | None], ...]:
        """``(predicate, node expression or None)`` of the subject, predicate and object of a triple rule, read from the shapes graph once per rule per run
        (it does not change during one). A rule with two of one raises ``ShapeError``, each time it is asked."""
        found = self._triple_cache.get(rule.node)
        if found is None:
            parts = []
            for pred in (SH.subject, SH.predicate, SH.object):
                exprs = list(self.shapes.objects(rule.node, pred))
                if len(exprs) > 1:
                    raise ShapeError(f"{rule.node!r}: more than one {text(pred)}", kind="compile")
                parts.append((pred, exprs[0] if exprs else None))
            found = self._triple_cache[rule.node] = tuple(parts)
        return found

    def _triple_rule(self, ctx: Context, rule: Rule, focus: Term | None) -> list[Triple]:
        if focus is None and (reads := self._uses_focus_node(ctx, rule)):
            raise ShapeError(
                f"{rule.node!r}: a global rule has no focus node, and an expression of it uses {reads}",  # str-ok: the description from _uses_focus_node
                kind="compile",
                context=_rule_context(rule),
            )
        evaluate = _evaluator()
        parts: list[list[Term]] = []
        for pred, expr in self._triple_expressions(rule):
            if expr is not None:
                try:
                    parts.append(list(evaluate(ctx, expr, focus, None)))
                except (ShapeError, ExecutionError) as exc:  # the cause keeps its class and kind; the rule is context
                    raise _prefixed(exc, f"{rule.node!r}: node expression for {text(pred)} failed: ", _rule_context(rule))
                except Exception as exc:  # noqa: BLE001  (the evaluator raises only its own errors: anything else is a bug)
                    raise ExecutionError(
                        f"{rule.node!r}: node expression for {text(pred)} failed: {exc}", kind="internal", context=_rule_context(rule)
                    ) from exc
            else:
                parts.append([] if focus is None else [focus])
        return [(s, p, o) for s in parts[0] for p in parts[1] for o in parts[2]]

    # -- sh:expectedPredicate: derived sh:defaultValue / sh:values triples
    def compute_derived(self, ctx: Context, predicates: set[Term]) -> None:
        g = self.shapes
        evaluate = None
        for ps in dict.fromkeys(s for p in predicates for s in g.subjects(SH.path, p)):
            if self._deactivated(ps):
                continue
            pred = next(g.objects(ps, SH.path))
            if not isinstance(pred, URIRef):
                continue
            shape = ctx.shape(ps)
            parents = [s for s in g.subjects(SH.property, ps) if not self._deactivated(s)]
            focus: dict = {}
            for owner in (*parents, ps):
                if owner != ps or shape.targets:
                    for n in ctx.shape_focus(ctx.shape(owner)):
                        focus.setdefault(n, None)
            exprs = list(g.objects(ps, SH["values"]))
            defaults = list(g.objects(ps, SH.defaultValue))
            for n in focus:
                values: list[Term] = []
                for expr in exprs:
                    if isinstance(expr, BNode):
                        evaluate = evaluate or _evaluator()
                        try:
                            values.extend(evaluate(ctx, expr, n, None))
                        except (ShapeError, ExecutionError) as exc:  # an error is not an empty result (Node Expressions 3.2): same as validate()
                            raise _prefixed(exc, f"{ps!r}: sh:values failed at {n!r}: ", f"sh:values of {ps!r}")
                    else:
                        values.append(expr)
                if not values and not any(True for _ in self.view.objects(n, pred)):
                    # Rules 3.8: sh:defaultValue can be a node expression too (Context.value_nodes evaluates it the same way)
                    values = list(dict.fromkeys(ctx._expression_values(tuple(defaults), n)))
                for v in values:
                    t = (n, pred, v)
                    if self.view.add(t):
                        self.derived.add(t)

    def end_layer(self) -> None:
        for t in self.derived:
            self.view.remove(t)
        self.derived = set()

    def add_inferred(self, triples: Iterable[Triple]) -> bool:
        changed = False
        tick = self.tick + 1
        self.added = set()
        for t in triples:
            if t in self.derived:  # also inferred by a rule: kept (and the rule's own triple counts as new once)
                self.derived.discard(t)
                changed = True
            elif self.view.add(t):
                changed = True
                self.log.append(t)
            else:
                continue
            self.added.add(t)
            self.changes[t[1]] = tick
        if changed:
            self.tick = self.any_change = tick
        if self.max_triples is not None and self.view.inferred_count() > self.max_triples:
            raise ExecutionError(
                f"more than {self.max_triples} triples inferred: raise max_triples= or pass None to remove the cap", kind="limit", context="max_triples"
            )
        return changed

    def delete_temp_triples(self) -> None:
        v = self.view
        reifiers = [s for s, _p, o in v.triples((None, SH.tempTriple, None)) if is_true(o)]
        for r in reifiers:
            for _s, _p, tt in list(v.triples((r, _REIFIES, None))):
                v.remove((tt.subject, tt.predicate, tt.object) if hasattr(tt, "subject") else tt)
            for tr in list(v.triples((r, None, None))):
                v.remove(tr)


def _evaluator():
    try:
        from starlayer.shacl.engine.expressions import evaluate_expression
    except ImportError as exc:
        raise ExecutionError("sh:TripleRule and node-expression values need starlayer.shacl.engine.expressions", kind="internal") from exc
    return evaluate_expression


def _groups(rules: list[Rule]) -> list[list[Rule]]:
    by: dict[float, list[Rule]] = {}
    for r in rules:
        by.setdefault(r.order, []).append(r)
    return [by[o] for o in sorted(by)]


def _renamed(error: Exception, message: str, context: str | None = None) -> Exception:
    """``error`` with ``message`` and, if it has none yet, ``context``: the same object, class and kind, for ``raise``."""
    error.args = (message,)
    if context is not None and getattr(error, "context", None) is None:
        error.context = context  # type: ignore[attr-defined]
    return error


def _prefixed(error: Exception, prefix: str, context: str | None = None) -> Exception:
    """``error`` (same class and kind) with ``prefix`` in front of its message and ``context`` set (unless it has one), so it names the
    rule it is about. Returned for ``raise``."""
    return _renamed(error, prefix + str(error), context)


def _rule_context(rule: Any) -> str:
    return f"sh:rule {rule.node!r}"


# The cap on the triples one rule run may infer (``max_triples``; ``None`` removes it). A triple inferred costs about 1.3-1.9 KB and
# 35 microseconds (measured: a million triples took about 1.3 GB and 35 s), so this default is about 7-9 GB and 3 minutes at the limit.
DEFAULT_MAX_TRIPLES = 5_000_000


def apply_rules(
    data_graph: Any,
    shapes_graph: Any = None,
    *,
    rule_sets: Iterable[Term] | None = None,
    max_iterations: int = 1000,
    max_triples: int | None = DEFAULT_MAX_TRIPLES,
    raise_on_failure: bool = True,
    source_rules: bool = False,
    all_source_rules: bool = False,
    subclass_of_in_shapes_graph: bool = False,
) -> RuleResult:
    """Run the rules of ``shapes_graph`` (default: ``data_graph`` itself) over ``data_graph``.

    ``rule_sets``: IRIs of ``sh:RuleSet`` instances to run (with the sets they include); ``None`` runs the default rule set,
    every rule of the shapes graph. A failing rule fails the whole rule set: the error (``ShapeError`` for a wrong rules graph, an ``ExecutionError`` (kind ``"rule"`` for a failure of the rule itself; ``"limit"`` for ``max_iterations`` or ``max_triples``; an expression that fails inside a rule keeps its own kind ``"expression"`` or ``"limit"`` (depth), with the rule as ``context``) when running failed) is raised, or with
    ``raise_on_failure=False`` returned in ``RuleResult.failures`` (``inferred`` is then what was derived so far)."""
    data_graph = engine_view(data_graph, "data graph")  # the term-model boundary: rdflib / StarLayer graphs in, an StarLayerGraph copy inside
    shapes = engine_view(shapes_graph, "shapes graph") if shapes_graph is not None else data_graph
    rule_sets = None if rule_sets is None else [to_engine(s) for s in rule_sets]
    for chosen in rule_sets or ():  # a name that selects nothing is a mistake, not an empty rule set (a declared set with no rules is fine)
        if (chosen, RDF.type, SH.RuleSet) not in shapes:
            raise ShapeError(
                f"rule_set {text(chosen)}: no sh:RuleSet with this IRI in the shapes graph", kind="compile", context="rule_set"
            )
    view = new_overlay(data_graph)
    plan = Plan(shapes_graph=shapes)
    run = _Run(view, plan, max_iterations, max_triples)
    if source_rules or all_source_rules:
        run.source_rules = []
        run.all_source_rules = all_source_rules
    failures: list[Exception] = []
    try:
        nodes = all_rule_nodes(shapes) if rule_sets is None else rule_set_members(shapes, rule_sets)
        rules = [r for n in nodes if not _rule_off(shapes, n) for r in [read_rule(shapes, n)]]
        for layer in sorted({r.layer for r in rules}):
            in_layer = [r for r in rules if r.layer == layer]
            once = [r for r in in_layer if r.run_once]
            iterating = [r for r in in_layer if not r.run_once]
            expected = {p for r in in_layer for p in r.expected_predicates}
            if expected:
                run.compute_derived(Context(data=view, plan=plan, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph), expected)
            for group in _groups(once):
                ctx = Context(data=view, plan=plan, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
                run.run_and_add(ctx, group, layer, 0)
            changed = bool(iterating)
            passes = 0  # the pass of the iterating rules within this layer; 0 is the run-once pass
            while changed:
                run.iterations += 1
                passes += 1
                if run.iterations > max_iterations:
                    raise ExecutionError(f"rules did not reach a fixpoint within {max_iterations} iterations: raise max_iterations=", kind="limit", context="max_iterations")
                changed = False
                for group in _groups(iterating):
                    ctx = Context(data=view, plan=plan, subclass_of_in_shapes_graph=subclass_of_in_shapes_graph)
                    if run.run_and_add(ctx, group, layer, passes):
                        changed = True
            run.end_layer()
        run.delete_temp_triples()
    except (ShapeError, ExecutionError) as exc:
        message = locate(shapes, str(exc))  # the shape, rule or expression it is about, named, not its blank node label
        context = locate(shapes, exc.context) if getattr(exc, "context", None) else None
        if raise_on_failure:
            raise _renamed(exc, message, context)  # same class and kind: ShapeError for a wrong rules graph, an ExecutionError when running failed
        failures.append(_renamed(exc, message, context))  # the error itself, with its kind and context
    kept = set(view.inferred)  # temporary triples are gone: a rule's record follows its triple
    if all_source_rules:  # a triple a rule produced that the data already holds is recorded too
        recorded = tuple(dict.fromkeys(r for r in (run.source_rules or ()) if r[0] in kept or r[0] in data_graph))
    else:
        recorded = tuple(dict.fromkeys(r for r in (run.source_rules or ()) if r[0] in kept))
    return RuleResult(
        inferred=frozenset(view.inferred),
        view=view,
        failures=failures,
        iterations=run.iterations,
        source_rules=recorded,
    )


def validate_with_rules(data_graph: Any, shapes_graph: Any = None, *, rules: bool | None = None, **options: Any) -> Any:
    """``validate()`` on the evaluation graph (data plus inferred triples). ``rules=None``: run rules when the shapes graph
    declares ``sh:entailment`` (``sh:RulesEntailment`` or rule-set IRIs); ``True`` runs the default rule set; ``False``
    skips. Returns ``(outcome, rule_result_or_None)``; the data graph is not modified."""
    from starlayer.shacl.engine.api import validate

    shapes = shapes_graph if shapes_graph is not None else data_graph
    sets: list[Term] | None = None
    active = bool(rules)
    if rules is None:
        active, sets = entailment_selection(shapes)
        sets = sets or None
    if not active:
        return validate(data_graph, shapes, rules=False), None
    result = apply_rules(data_graph, shapes, rule_sets=sets, **options)
    return validate(result.view, shapes, rules=False), result


__all__ = [
    "InferredView",
    "Rule",
    "RuleResult",
    "all_rule_nodes",
    "apply_rules",
    "new_overlay",
    "entailment_selection",
    "read_rule",
    "rule_set_members",
    "use_oxigraph_overlay",
    "validate_with_rules",
]
