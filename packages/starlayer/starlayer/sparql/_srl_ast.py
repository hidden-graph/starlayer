"""Private module: not directly importable from outside this package.
Only ``StarRuleSet`` and ``TriplePattern`` are re-exported from ``srl.py``
(e.g. ``srl.StarRuleSet``), so there's one real path to those two, not two
paths - everything else here (``_Rule``, ``_Data``, ``_FilterElement``,
``_AssignmentElement``, ``_NegationElement``) is private.

Python dataclasses for the SRL abstract syntax tree, mirroring
`WD-sparql12-rl-20260919 <https://www.w3.org/TR/sparql12-rl/>`_ §4.1
"Elements of the Abstract Syntax" (+ its own "Component Notation" table)
field-for-field - field names here are the spec's own attribute names
(``rule.head``, ``ruleset.data``, ``negation.inner``, ...), not invented.

Terms are pyoxigraph terms (``NamedNode``, ``BlankNode``, ``Literal``, ``Variable``). A triple pattern/template's
subject/object may additionally be a ``starlayer.sparql.triple_term.TripleTermNode`` (RDF 1.2 triple term). Expressions
(filters, assignments) are the parser's own ``Node`` trees (``parse_sparql.Node``), or a bare term. A reified triple or
annotation is expanded at parse time into a reifier plus ``rdf:reifies <<( s p o )>>``.
"""

from __future__ import annotations

from starlayer.graph.prefixes import StarPrefixSet, prefix_header

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import pyoxigraph as ox

from starlayer import last_operation as _lo
from starlayer.graph.entailment import star_entailment
from starlayer.graph.show import showable
from starlayer.help import documented, has_help

from .parse_sparql import Node
from .triple_term import TripleTermNode
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


Variable = ox.Variable

# VarOrRDFTerm (template/pattern position)
Term = ox.Variable | ox.NamedNode | ox.BlankNode | ox.Literal | TripleTermNode

# VarOrIri (predicate position)
PredicateTerm = ox.Variable | ox.NamedNode

Expr = Node | Term


def _is_ox_term(value: Any) -> bool:
    return isinstance(value, (ox.NamedNode, ox.BlankNode, ox.Literal, ox.Triple, ox.Variable))


def _ox_to_srl_term(value: Any) -> Any:
    """A pyoxigraph term as a term of the SRL tree: a ``pyoxigraph.Triple`` becomes a ``TripleTermNode``."""
    if isinstance(value, ox.Triple):
        return TripleTermNode(
            "TripleTerm",
            subject=_ox_to_srl_term(value.subject),
            predicate=_ox_to_srl_term(value.predicate),
            object=_ox_to_srl_term(value.object),
        )
    return value


def _coerce_term(value: Any) -> Any:
    """``value`` as a term of the SRL tree: a pyoxigraph term (a triple becomes a ``TripleTermNode``); anything else comes back unchanged."""
    if isinstance(value, TripleTermNode):
        parts = {k: _coerce_term(v) for k, v in value.f.items()}
        if all(parts[k] is value.f[k] for k in parts):
            return value
        return TripleTermNode("TripleTerm", **parts)
    if _is_ox_term(value):
        return _ox_to_srl_term(value)
    return value


def goal_from_text(text: str, prefixes: dict[str, str], used: dict[str, None] | None = None) -> TriplePattern:
    """The triple pattern written in ``text`` (SPARQL syntax, without the ``.``), with ``prefixes`` (prefix to namespace) declared. When ``used`` is
    given it receives the prefix names the goal uses in prefixed names.

    Raises:
        FormatError: (kind "srl") If the text is not exactly one triple pattern, or uses an undeclared prefix.
    """
    from starlayer.errors import FormatError

    from .parse_srl import parse_srl

    header = prefix_header(prefixes)
    # the text is parsed as the body of a rule, so it gets the parser, the prefixes and the term syntax of a rule body
    parsed = parse_srl(f"{header}RULE {{ {text} }} WHERE {{ {text} }}")
    body = parsed.rules[0].body
    if used is not None:
        used.update(dict.fromkeys(parsed._text_used))
    if len(body) != 1 or not isinstance(body[0], TriplePattern):
        message = f"a goal is one triple pattern, such as '?who ex:ancestorOf ex:carol'; got {text!r}"
        raise FormatError(message, kind="srl", why=message, context="goal")
    return body[0]


def check_goal_pattern(goal_pattern: Any) -> TriplePattern:
    """``goal_pattern`` as a ``TriplePattern`` of pyoxigraph terms, raising instead of letting a wrong-typed term match nothing.

    Accepted in each position: pyoxigraph terms (``NamedNode``, ``BlankNode``, ``Literal``, ``Triple``, ``Variable``). The predicate must be an IRI or a variable.

    Raises:
        TypeError: If ``goal_pattern`` is not a ``TriplePattern``, or a position holds something that is not an RDF term or
            variable (a plain ``str``, ``None``, a number).
        FormatError: (kind ``"srl"``) If the predicate is an RDF term of the right Python type that SRL does not allow there (a
            literal, a blank node or a triple term).
    """
    if not isinstance(goal_pattern, TriplePattern):
        raise TypeError(f"the goal pattern must be a TriplePattern, not {type(goal_pattern).__name__}")
    parts = []
    for name in ("subject", "predicate", "object"):
        value = _coerce_term(getattr(goal_pattern, name))
        if not isinstance(value, (ox.NamedNode, ox.BlankNode, ox.Literal, ox.Variable, TripleTermNode)):
            raise TypeError(f"goal pattern {name} must be an RDF term or variable, not {value!r} ({type(value).__name__})")
        parts.append(value)
    if not isinstance(parts[1], (ox.Variable, ox.NamedNode)):
        from starlayer.errors import FormatError

        message = f"a goal pattern's predicate must be an IRI or a variable, not {parts[1]!r}"
        raise FormatError(message, kind="srl", why=message, context="goal")
    return TriplePattern(*parts)


@showable
@dataclass(frozen=True)
class TriplePattern:
    """§4.1's "Triple template" and "Triple pattern" - the spec defines
    both as the same 3-tuple shape (``subject``/``predicate``/``object``,
    predicate always ``VarOrIri``), so one dataclass covers both a rule's
    head (where the spec calls it a "triple template") and its body/DATA
    block (where it calls it a "triple pattern") - see ``TripleTemplate``
    alias below for call sites that want the spec's own head-position name.

    Attributes:
        subject: The triple's subject term.
        predicate: The triple's predicate term (never a Literal, BNode,
            or triple term - see ``PredicateTerm``).
        object: The triple's object term.
    """

    subject: Term
    predicate: PredicateTerm
    object: Term

    def __post_init__(self) -> None:
        """Converts each position to its pyoxigraph (or ``TripleTermNode``) form."""
        # a pyoxigraph triple is stored as a TripleTermNode
        for name in ("subject", "predicate", "object"):
            value = getattr(self, name)
            converted = _coerce_term(value)
            if converted is not value:
                object.__setattr__(self, name, converted)


# §4.1 calls a rule's own head elements "triple templates" - same shape as
# TriplePattern (see its docstring), reused rather than duplicated.
TripleTemplate = TriplePattern


@dataclass(frozen=True)
class _FilterElement:
    """§4.1 "Filter element" - ``filter.expr``, a boolean-valued SPARQL 1.2
    expression. ``expr`` is the parser's ``Node`` tree (or a bare term), produced by
    ``parse_srl`` on SPARQL's own ``Constraint`` / ``Expression`` productions.

    Private: no public function or method takes or returns one - only
    reachable by walking ``Rule.body``, the same test applied to
    ``_AssignmentElement``/``_NegationElement``/``_Data``/``_Rule`` below."""

    expr: Expr


@dataclass(frozen=True)
class _AssignmentElement:
    """§4.1 "Assignment element" - ``SET (?var := expr)``. Per §4.2's
    well-formedness conditions, ``var`` must be a variable not already
    bound earlier in the same rule body - enforced by
    ``srl_semantic_checks.py``.

    Private - see ``_FilterElement`` above.

    Attributes:
        var: The variable being bound.
        expr: The expression assigned to ``var``.
    """

    var: ox.Variable
    expr: Expr


# §4.1's "Negation element" body (``negation.inner``) is grammatically
# restricted (production 23, BodyBasicNotTriples ::= Filter) to triple
# patterns and filters only - no nested negation or assignment, unlike an
# ordinary rule body. Modeled as its own narrower union rather than reusing
# BodyElement, so a _NegationElement literally cannot hold an illegal member
# by construction.
NegationBodyElement = TriplePattern | _FilterElement


@dataclass(frozen=True)
class _NegationElement:
    """§4.1 "Negation element" - ``NOT GROUND? { ... }``. ``evalground`` is the
    spec's own flag (``negation.evalground``): true (a plain ``NOT { }``) matches
    the negated pattern against the evaluation graph, false (``NOT GROUND { }``)
    against the base graph only, per §6.4's ``evalRuleElements`` pseudocode
    (``if N.evalground: ... G, GD else ... GD, GD``).

    Private - see ``_FilterElement`` above.

    Attributes:
        inner: The negated body elements (triple patterns and filters only
            - see ``NegationBodyElement``).
        evalground: True to match ``inner`` against the evaluation graph (a
            plain ``NOT``); False to match only the base graph (``NOT GROUND``).
    """

    inner: list[NegationBodyElement] = field(default_factory=list)
    evalground: bool = True


@dataclass(frozen=True)
class _Aggregation:
    """§4.1 "Aggregation assignment" - ``?n := COUNT(*)``: ``var`` is the aggregation variable, ``function`` the name of the
    aggregation function (``COUNT``, ``MIN``, ``MAX`` or ``SUM``), ``argument`` the aggregation argument (a variable, or ``None``
    for ``*``, which only ``COUNT`` takes) and ``distinct`` the distinct flag (only ``COUNT`` takes it).

    Private - see ``_FilterElement`` above."""

    var: ox.Variable
    function: str
    argument: ox.Variable | None = None
    distinct: bool = False


# §4.1's group pattern (production [23], GroupPattern ::= triple patterns with Filter | Assignment): like a rule body, without
# negation or a nested group.
GroupBodyElement = TriplePattern | _FilterElement | _AssignmentElement


@dataclass(frozen=True)
class _GroupElement:
    """§4.1 "Group element" - ``GROUP BY ?x { pattern } [ ?n := COUNT(*) ]``. ``keys`` are the group keys (``group.keys``, a set in
    the spec, kept in the order written and without repeats), ``pattern`` the group pattern (``group.pattern``) and
    ``aggregations`` the aggregation assignments (``group.aggregations``, possibly none: ``[]``).

    A rule with a group element is a run-once rule. Private - see ``_FilterElement`` above."""

    keys: list[ox.Variable] = field(default_factory=list)
    pattern: list[GroupBodyElement] = field(default_factory=list)
    aggregations: list[_Aggregation] = field(default_factory=list)


# §4.1's "Rule element" - the union every rule body member belongs to.
BodyElement = TriplePattern | _FilterElement | _NegationElement | _AssignmentElement | _GroupElement


def _triple_term_has_variable(term: Any) -> bool:
    """True if ``term`` is a triple term (at any depth) that contains a variable or a blank node.

    A blank node inside a head triple term is a fresh node per solution, exactly like one in a head triple, so a rule
    holding one is run-once too; without it the rule produced a new triple every pass and ``apply_srl_rules()`` never ended
    (GitHub issue #96).
    """
    if not isinstance(term, TripleTermNode):
        return False
    return any(
        isinstance(part, (ox.Variable, ox.BlankNode)) or _triple_term_has_variable(part)
        for part in (term.get("subject"), term.get("predicate"), term.get("object"))
    )


@dataclass(frozen=True)
class _Rule:
    """§4.1 "Rule" - ``head`` + ``body``, optional ``id`` (an IRI naming the
    rule), and ``evalground`` (the spec's own ``rule.evalground``: true matches the
    body's triple patterns against the evaluation graph; false matches the base
    graph only - the grammar's ``WHERE GROUND { ... }``).

    Private: the test applied project-wide to every SRL AST type is
    whether any public function or method signature requires this type
    directly. No public function or method takes or returns a ``Rule``,
    and it has no public methods of its own (``_is_run_once`` below is
    private too) - the only way a caller would ever touch one is by
    walking ``StarRuleSet.rules``, an inspection/editing concern this API
    doesn't cover yet. ``TriplePattern`` is the one type that passes this
    test (it's ``StarRuleSet.query()``'s own ``goal`` parameter type,
    so a caller must be able to construct one) - nothing requires
    ``_Rule`` publicly."""

    head: list[TripleTemplate] = field(default_factory=list)
    body: list[BodyElement] = field(default_factory=list)
    evalground: bool = True
    id: ox.NamedNode | None = None

    @property
    def _is_run_once(self) -> bool:
        """§4.1/§4.4: a rule is "run-once" (evaluated exactly once per
        stratum, vs. "general": evaluated to a fixpoint) iff it has an
        assignment element anywhere in its body, or a blank node anywhere
        in its head. (Assignment elements can never occur nested inside a
        negation element - the grammar forbids it, see ``_NegationElement``
        - so a top-level scan of ``body`` already covers every assignment
        element that could exist.) Deliberately not stored as a field -
        it is a pure function of ``head``/``body``, not independent state.

        Private: consulted only by ``srl_eval.py``'s own dependency-graph/
        stratification internals (``_build_dependency_graph``/
        ``_stratify``, both private themselves) - no external caller
        needs this classification directly.

        Returns:
            True if this rule is run-once; False if it is general.
        """
        if any(isinstance(e, (_AssignmentElement, _GroupElement)) for e in self.body):
            return True
        return any(
            isinstance(t.subject, ox.BlankNode)
            or isinstance(t.object, ox.BlankNode)
            or _triple_term_has_variable(t.subject)
            or _triple_term_has_variable(t.object)
            for t in self.head
        )


@dataclass(frozen=True)
class _Data:
    """§4.1 "Data block" - ground triples only (the grammar's ``RDFTermData``
    productions admit no variables), giving the DATA graph GD any rule may
    match against instead of, or in addition to, the base graph.

    Private - see ``_FilterElement`` above.

    Attributes:
        triples: The block's ground triples.
    """

    triples: list[TriplePattern] = field(default_factory=list)


@showable
@dataclass(frozen=True)
class PlanRule:
    """One rule as it appears in a :class:`RulePlan`.

    Attributes:
        index: The rule's position in ``StarRuleSet.rules`` (0-based).
        id: The rule's IRI, or ``None`` if it has none.
        text: The rule rendered as SRL text (full IRIs, no prefixes).
    """

    index: int
    id: ox.NamedNode | None
    text: str


@showable
@dataclass(frozen=True)
class PlanStratum:
    """One stratum of a :class:`RulePlan`: the rules evaluated together.

    Attributes:
        number: The stratum's position in evaluation order (0-based).
        run_once: Rules evaluated exactly once in this stratum.
        general: Rules evaluated to a fixpoint in this stratum.
    """

    number: int
    run_once: list[PlanRule]
    general: list[PlanRule]


@showable
@dataclass(frozen=True)
class PlanEdge:
    """A dependency between two rules: ``source``'s body reads what
    ``target``'s head can produce, so ``target`` must be evaluated first (or
    in the same stratum).

    Attributes:
        source: ``PlanRule.index`` of the rule that depends on ``target``.
        target: ``PlanRule.index`` of the rule it depends on.
        label: ``"open"`` (a positive dependency) or ``"closed"`` (a
            negation, or any dependency of a run-once rule), which forces
            ``source`` into a later stratum than ``target``.
    """

    source: int
    target: int
    label: str


@showable
@dataclass(frozen=True)
class RulePlan:
    """How a rule set will be evaluated, from :meth:`StarRuleSet.plan` -
    nothing is run to produce it.

    Attributes:
        strata: The strata in evaluation order.
        edges: The rule dependency graph the strata were computed from.
    """

    strata: list[PlanStratum]
    edges: list[PlanEdge]
    _prefixes: Any = field(default=None, repr=False, compare=False)  # the prefixes of the rule set's text, which ``to_table()`` and ``to_json()`` write names with

    def _show_prefixes(self) -> Any:
        return self._prefixes or None

    def to_csv(self, iris: str = "short") -> str:
        """The cells of ``to_table()`` as CSV text; the ``depends on`` cell holds the rules and their edge labels, as in the table."""
        from starlayer.graph.show import csv_text

        return csv_text(*self._table_rows(iris, "a CSV"))

    def to_table(self, iris: str = "short") -> str:
        """The plan as aligned text for reading: one line for each rule, in the order they run: its stratum, whether it runs ``once`` or is ``repeat``ed to a fixpoint,
        the rule (its IRI, else ``R1``, ``R2``, ... by position) and the rules it depends on, each with its edge label (``open`` or ``closed``). IRIs are written with
        the prefixes of the rule set's text; ``iris="full"`` writes them whole."""
        from starlayer.graph.show import table_text

        return table_text(*self._table_rows(iris, "a table"))

    def _table_rows(self, iris: str, what: str) -> tuple[list[str], list[list[str]]]:
        from starlayer.graph.qnames import JsonTerms
        from starlayer.graph.show import tabular_full

        terms = JsonTerms(self._prefixes or None, full=tabular_full(iris, what))
        every = {r.index: r for stratum in self.strata for r in (*stratum.run_once, *stratum.general)}

        def label(rule: PlanRule) -> str:
            return terms(rule.id) if rule.id is not None else f"R{rule.index + 1}"

        rows = []
        for stratum in self.strata:
            for kind, rules in (("once", stratum.run_once), ("repeat", stratum.general)):
                for rule in rules:
                    needs = ", ".join(f"{label(every[e.target])} ({e.label})" for e in sorted(self.edges, key=lambda e: (e.source, e.target)) if e.source == rule.index)
                    rows.append([str(stratum.number), kind, label(rule), needs])
        return ["stratum", "runs", "rule", "depends on"], rows


# Sentinel for "no override given on this call": ``None`` is a real value for ``base=``, so an omitted keyword needs a marker of its own.
_BOUND = object()


#: the parameters that can be assigned after construction, each checked as the constructor checks it
SETTABLE = ("prefixes", "entailment", "imports_loader", "follow_imports")
_READ_ONLY = ("source", "base", "found_prefixes")


def _check_setting(name: str, value: Any) -> None:
    """The one check of a parameter, run by the constructor and by assignment alike, so an invalid value raises the same error either way."""
    if name == "entailment":
        star_entailment.resolve(value)
    elif name == "prefixes":
        from .prefix_resolution import held_prefixes

        held_prefixes(value, {})
    elif name == "imports_loader":
        from starlayer.graph.imports import check_imports_loader

        check_imports_loader(value)
    elif name == "follow_imports":
        if not isinstance(value, bool):
            raise TypeError(f"follow_imports must be True or False, not {type(value).__name__}: {value!r}")
    elif value is not None:
        from .star_query import _check_mapping

        _check_mapping(name, value)


def _namespaces(*sources: Any) -> dict[str, str]:
    """The prefix -> namespace text of each mapping (or of the ``prefixes`` of a graph), the later ones replacing the earlier."""
    merged: dict[str, str] = {}
    for source in sources:
        merged.update({str(k): v.value if isinstance(v, ox.NamedNode) else str(v) for k, v in (source or {}).items()})
    return merged


@has_help(groups=("Read", "Query and infer", "Imports", "Settings", "As data"),
          default_groups={"source": "Read", "standard_ruleset": "Read", "apply_srl_rules": "Query and infer", "materialize": "Query and infer", "plan": "Query and infer",
                          "query": "Query and infer", "check": "Query and infer", "is_resolved": "Imports", "refresh_imports": "Imports", "found_prefixes": "Settings",
                          "copy": "Settings"})
@showable
@dataclass(init=False, repr=False)
class StarRuleSet:
    """§4.1 "Rule set" - ``rules`` + ``data`` blocks + ``imports`` (IRIs of
    other rule sets to inline, §4.5 "Processing Imports"), made from SRL text and bound with the ``entailment`` object that
    :meth:`apply_srl_rules`, :meth:`query`, :meth:`materialize` and :meth:`plan` otherwise take on every call. A "resolved rule
    set" (§4.5) is one whose ``imports`` list is empty because every import
    has already been recursively inlined - not modeled as a separate type
    here, just a ``StarRuleSet`` with ``imports == []``.

    The text is fixed, as for ``StarQuery``: :attr:`text` and :attr:`base` are read-only, and a different text is a new object, made by
    :meth:`copy`. ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote (an ontology graph or a loader that is not a plain ``StarLoader`` is given back as a keyword). ``SETTINGS`` names the settings (the constructor arguments, which are also what ``copy()`` accepts); those in ``SETTABLE`` can be assigned and are checked on assignment as on construction; any other name is an
    ``AttributeError``, so a misspelt attribute does not pass silently.

    The ``entailment`` object, the graph and the imports settings are held beside the syntax tree and take no part in equality or in the RDF encoding of the tree
    (``_ruleset_to_tree()``/``_tree_to_ruleset()``, ``srl.py``), so a rule set decoded from RDF carries none (it has the shared default object
    of no regime, no loader and ``follow_imports=True``).

    **``IMPORTS`` belong to the rule set (#226).** ``follow_imports`` (``True`` by default) and ``imports_loader`` are the rule set's own, separate from
    the entailment object's (which serves the ontology graph) and from the data graph's. With ``follow_imports=True`` the rule set's ``IMPORTS`` are
    resolved by ``imports_loader`` or the run raises ``ExecutionError`` kind ``"import"`` ("no imports_loader was given" with none); with
    ``follow_imports=False`` the ``IMPORTS`` statements are ignored and the rules written in the document run alone. :meth:`apply_srl_rules`, :meth:`query`,
    :meth:`materialize`, :meth:`plan` and :meth:`check` use them as they are; to run with others, assign the property or make a ``copy(...)`` with the change.

    Attributes:
        rules: The rule set's rules.
        data: The rule set's DATA blocks.
        imports: IRIs of other rule sets to inline.
    """

    #: what the last basic method did, when ``starlayer.RECORD_LAST_OPERATION`` is on (``None`` otherwise)
    last_operation: Any = None
    #: the names of this object's settings (the constructor arguments that are settings), in the order ``to_dict()`` lists them
    SETTINGS = ("base", *SETTABLE)

    rules: list[_Rule]
    data: list[_Data]
    imports: list[ox.NamedNode]
    _text_declared: dict[str, str] = field(compare=False, repr=False)
    """The ``PREFIX`` declarations of the text this rule set was parsed from (prefix -> namespace), those it is made from for one built by
    ``_of``. They are added to an internal ``prefixes`` set (each one it does not bind already) and the text reads its own line before the set and
    before what was found, whether the set is internal or shared. Informative
    only: names in the rules are already absolute IRIs, and it takes no part in equality."""
    _text_used: tuple[str, ...] = field(compare=False, repr=False)
    """The prefix names the text uses in prefixed names (not the ones it only declares), in the order first used: what a run writes into the prefix set of an
    internal-set graph (with ``prefix_resolution.write_used``). Takes no part in equality."""
    _prologue: tuple = field(compare=False, repr=False)
    """The ``PREFIX`` and ``BASE`` declarations the rule set's tree holds (``("prefix", label, namespace)``, ``("base", iri, iri)``), as a query's prologue: the
    text's own, in order, then, after ``sparql_to_tree(..., prefixes=)`` or the defaults resolved a prefix the text used and did not declare, those. Written
    by ``ruleset_to_text`` and as ``sqe:PrefixDecl`` nodes of the tree. Takes no part in equality."""

    def __init__(
        self,
        source: str,
        *,
        base: str | None = None,
        prefixes: StarPrefixSet | Mapping[str, Any] | None = None,
        entailment: Any | None = None,
        imports_loader: StarLoader | None = None,
        follow_imports: bool = True,
        _resolved: Mapping[str, str] | None = None,
    ) -> None:
        """Parse ``text`` as SRL and bind the ``entailment`` object every run would otherwise be given.

        Any text the grammar accepts gives a rule set, so a rule set with a problem can still be loaded and fixed. Nothing else
        is checked here: not the §4.2 well-formedness conditions (an unbound head, filter or assignment variable, a ``SET(...)``
        reusing a bound variable), not the ``sqe:`` shapes, not that the rules can be ordered. :meth:`check`
        reports all three, and :func:`~starlayer.sparql.validate_sparql_tree` does for the rule set's tree; running (``apply_srl_rules()``, ``query()``, ``materialize()``) a rule set that breaks a §4.2
        condition raises a ``FormatError`` (kind ``"srl"``), and one that cannot be ordered an ``ExecutionError`` (kind ``"rule"``),
        so it never evaluates to a wrong answer.

        A prefix the text uses without declaring is looked up as for ``StarQuery``: in ``prefixes``, then in the default prefixes when the rule set is created
        (what is found is kept on the object, ``found_prefixes``), and, for one neither has, in the prefixes of the graph a call is given (the rule set holds
        no graph); a prefix none of them has is a ``FormatError`` when that call runs.

        With an ``imports_loader`` (as for :func:`~starlayer.sparql.srl.resolve_imports`) and ``follow_imports`` true the ``IMPORTS`` are resolved here, while
        the text is read, and the rule set is the resolved one (``is_resolved`` is true); ``base`` is then also the IRI the text
        was read from, so a document that imports itself is not read again. With ``follow_imports=False`` nothing is read: the ``IMPORTS`` stay as written
        and every run ignores them. The object stays bound as the default for the runs.

        Args:
            source: The SRL rule-set text.
            base: Base IRI for resolving relative IRIs, if any.
            prefixes: Namespace bindings for the text, held as a graph holds its prefixes (as for ``StarQuery``). A dict, pairs or ``None`` give the rule set a
                ``StarPrefixSet`` of its own (internal, made from a copy, so the caller's dict is neither held nor changed), to which the text's own ``PREFIX``
                lines are added (a name the set binds already keeps its binding, even when the text declares another namespace for it; the text still reads its own line first); ``prefixes`` is then that set, fully editable. A ``StarPrefixSet``
                is held as it is (shared): ``prefixes`` is then a read-only view of it that sees every change made to it, every edit through the rule set raises
                ``ExecutionError`` kind ``"shared"``, and the text's lines are not added to it. A prefix is taken from the text's own ``PREFIX`` line first,
                then from here, then, for one that neither declares, from the default prefixes and from the graph a call is given.
            entailment: A ``starlayer.graph.StarEntailment``, or a regime IRI or an iterable of them (the shared default object of that regime set),
                applied to the graph before each run, as for :meth:`apply_srl_rules`. The object also holds the ontology graph, the OWL-Direct ``engine`` and
                ``timeout`` and the ``imports_loader`` / ``follow_imports`` of the ONTOLOGY's ``owl:imports`` (never the ``IMPORTS`` of
                the rules). A rule set and a processor given the same object share the entailed copy it keeps.
            imports_loader: The loader of this rule set's ``IMPORTS``: called with the IRI as a ``NamedNode`` (and ``kind="rules"`` when it declares ``kind``),
                returning rule-set text or a ``StarRuleSet``, or ``None``. There is no default loader, and no other loader (the entailment object's, the
                graph's) stands in for it.
            follow_imports: ``True`` (the default) resolves the ``IMPORTS`` with ``imports_loader`` (without one, a run raises ``ExecutionError`` kind
                ``"import"``); ``False`` ignores them and runs the rules of the document alone. Must be a bool.

        Raises:
            FormatError: (kind "srl") For text outside the SRL grammar or a property path SRL does not allow.
            TypeError: For a parameter that is not what it must be (``prefixes`` not a mapping).
            ExecutionError: (kind ``"import"``) and FormatError (kind ``"srl"``): With an ``imports_loader`` on ``entailment``, as for ``resolve_imports()``.
        """
        from .parse_srl import parse_srl
        from .prefix_resolution import held_prefixes, parse_deferring_prefixes, resolve_prefixes

        if base is not None and not isinstance(base, str):
            raise TypeError(f"base must be text or None, not {type(base).__name__}: {base!r}")
        for name, value in dict(prefixes=prefixes, entailment=entailment, imports_loader=imports_loader, follow_imports=follow_imports).items():
            _check_setting(name, value)
        star_entailment.resolve(entailment)
        given = held_prefixes(prefixes, {})
        graph_found: dict[str, str] = {}
        found = resolve_prefixes(parse_srl, source, base, given, carried=_resolved, graph=None, parameter="prefixes", graph_found=graph_found, defer_missing=True)
        # a prefix neither the text, ``prefixes``, ``_resolved`` nor the defaults give is looked up in the graph a run is given: the text is read with a
        # placeholder for it now, so every other error still raises here, and again (``_ready``) when the run's graph is known
        parsed, deferred = parse_deferring_prefixes(lambda t, b, k: self._read(t, b, imports_loader, follow_imports, k), source, base, {**given.to_dict(), **found.to_dict()})
        for name, value in (
            ("rules", parsed.rules),
            ("data", parsed.data),
            ("imports", parsed.imports),
            ("_text_declared", dict(parsed._text_declared)),
            ("_text_used", parsed._text_used),
            ("_prologue", parsed._prologue),
            ("_found", found),
            ("_base", base),
            ("_given_text", source),
            ("_entailment", star_entailment.resolve(entailment)),
            ("_deferred", tuple(sorted(deferred))),
            ("imports_loader", imports_loader),
            ("follow_imports", follow_imports),
        ):
            object.__setattr__(self, name, value)
        object.__setattr__(self, "prefixes", prefixes)  # after ``_text_declared``: the text's PREFIX lines join an internal set

    @property
    def prefixes(self) -> StarPrefixSet:
        """The prefixes of the rule set, as ``StarGraph.prefixes`` are those of a graph. Given a dict, pairs or nothing (``prefixes=`` or by
        assignment here), the rule set has a ``StarPrefixSet`` of its own (INTERNAL) and this is that set, fully editable; the ``PREFIX`` lines of the
        text are added to it when the rule set is made and when it is assigned (a name the set binds already is kept, not replaced). Given a
        ``StarPrefixSet``, the rule set holds that very set (SHARED) and this is a read-only view of it (``readonly``) that sees every change made to
        it; every write through it raises ``ExecutionError`` kind ``"shared"`` and the text's lines are not added. The text is read with its own
        ``PREFIX`` lines first, then this, then ``found_prefixes``. ``copy()`` holds a shared set as it is and copies an internal one."""
        return self._prefixes

    @prefixes.setter
    def prefixes(self, value: Any) -> None:
        from .prefix_resolution import held_prefixes

        object.__setattr__(self, "_prefixes", held_prefixes(value, self._text_declared, "StarRuleSet.prefixes"))

    def _in_force(self, call: Any = _BOUND) -> dict[str, str]:
        """The prefixes the text means (prefix -> namespace): what was found when the rule set was made, the set (the one of ``call`` when it is given) over
        it, and the text's own ``PREFIX`` lines over both."""
        return _namespaces(self._found, self._prefixes if call is _BOUND else call, self._text_declared)

    def __setattr__(self, name: str, value: Any) -> None:
        if name in _READ_ONLY:
            raise AttributeError(f"StarRuleSet.{name} is read-only; for a different {name}, make a new object with copy()")
        if name not in SETTABLE:
            raise AttributeError(f"StarRuleSet has no parameter {name!r}; the parameters that can be assigned are {list(SETTABLE)!r}")
        _check_setting(name, value)
        object.__setattr__(self, name, value)

    @staticmethod
    def _read(text: Any, base: str | None, imports_loader: StarLoader | None, follow_imports: bool, known: dict[str, str]) -> StarRuleSet:
        """``text`` parsed with the ``known`` prefixes in force, its ``IMPORTS`` resolved with ``imports_loader`` when ``follow_imports`` is true (a
        run resolves what is left, or raises), touching no rule set."""
        from .parse_srl import parse_srl

        parsed = parse_srl(text, base, known)
        if follow_imports and imports_loader is not None and parsed.imports:
            from . import srl

            parsed = srl._resolve_imports(parsed, imports_loader, location=base, check=False)
        return parsed

    @property
    def entailment(self) -> Any:
        """The ``StarEntailment`` every run uses unless it is given its own: what was given at construction or assigned, or the shared default
        object of the regime set it named (``None``: no regime)."""
        return self._entailment

    @entailment.setter
    def entailment(self, value: Any) -> None:
        object.__setattr__(self, "_entailment", star_entailment.resolve(value))

    @property
    def base(self) -> str | None:
        """The base IRI as given, or ``None``."""
        return self._base

    @property
    def found_prefixes(self) -> StarPrefixSet:
        """The prefixes looked up when the rule set was made: those the text uses that neither its ``PREFIX`` lines nor ``prefixes`` declare, as
        found in the default prefixes (the graph a call is given is asked when it runs and is not recorded here). The ``prefixes`` given are not in it. A copy: changing it changes nothing."""
        return self._found.copy()

    @property
    def source(self) -> str:
        """The text exactly as it was given to the constructor or to ``copy(source=...)``, as ``StarQuery.source`` is. A rule set not made from text
        (one built by ``StarRuleSet._of``, or decoded from an ``sqe:RuleSet`` tree) has none: the rules are written out from the parsed pieces
        instead, with this rule set's ``PREFIX`` declarations and prefixed names, no ``BASE`` (names are already absolute), no comments or layout,
        and the ``IMPORTS`` a loader already inlined as the rules they brought. That text reads back as an equal rule set."""
        return self._generated_text() if self._given_text is None else self._given_text

    def standard_ruleset(self) -> str:
        """The rules in standard form, to keep or send on its own: a ``PREFIX`` line for every prefix the text uses (one it declares and does not use is left out), each with the namespace
        the rule set resolves it to (the text's own line, then ``prefixes``, then ``found_prefixes``), then the rules as ``ruleset_to_text`` writes
        them, by the route ``StarQuery.standard_query()`` takes. It parses with no prefixes given and reads as the same rules; standard text of standard text is itself. Nothing is
        written to any prefix set. Comments and layout are not kept; ``IMPORTS`` stay as the text writes them."""
        from .syntax_tree import _sparql_to_tree, tree_to_sparql

        return tree_to_sparql(*_sparql_to_tree(self.source, None, None, self._base, self._in_force(), True))

    def _generated_text(self) -> str:
        """The rules written out from the parsed pieces, for a rule set that was not made from text. The declarations it holds, and the prefixes looked up when it was created that its rules use, are written in it."""
        from . import srl

        return srl.ruleset_to_text(self, self._in_force())

    def copy(self, source: str | None = None, **changes: Any) -> StarRuleSet:
        """A new, separately parsed ``StarRuleSet`` with the same parameters but ``source`` and ``changes`` applied: the way to a different text,
        which an object never takes by assignment. ``base``, ``prefixes``, ``entailment``, ``imports_loader`` and ``follow_imports`` can be replaced by name. The ``prefixes``
        mapping is copied shallowly; the entailment object is shared by reference, as it is held by reference anyway.
        The prefixes found for the old text are carried over, so a copy resolves them as the original did; its imports are read again."""
        names = self.SETTINGS
        unknown = sorted(set(changes) - set(names))
        if unknown:
            raise TypeError(f"StarRuleSet has no parameter {unknown[0]!r}; the parameters are {['source', *names]!r}")
        values = {"base": self._base, **{name: getattr(self, name) for name in SETTABLE}, **changes}
        if "prefixes" not in changes and not self._prefixes.readonly:
            values["prefixes"] = self._prefixes.to_dict()  # the copy gets its own set; a shared one is held as it is
        if source is None:
            source = self.source
        return StarRuleSet(source, **values, _resolved=self._in_force())

    __copy__ = copy

    @documented(group="Imports")
    def clear_cache(self) -> StarRuleSet:
        """Drop what this rule set keeps: the resolved copies (its ``IMPORTS`` inlined, and its text read again with the prefixes a graph gave) and the rules its ``IMPORTS``
        gave, which are read again with ``imports_loader`` (as ``refresh_imports()`` does; a rule set that does not follow its imports or has no loader keeps its rules). Its
        settings and its own text are never changed. Returns this object."""
        object.__setattr__(self, "_resolved_for", None)
        object.__setattr__(self, "_ready_for", None)
        return self.refresh_imports()

    def refresh_imports(self) -> StarRuleSet:
        """Read the ``IMPORTS`` of this rule set again. They are read once, when the rule set is made, and kept; call this when you know that the imported
        rule sets have changed. The text is parsed again with this rule set's own ``imports_loader``, and the rules, ``DATA`` and ``imports`` of THIS object
        are replaced; the documents the loader kept for ``IMPORTS`` (all its rule documents: the nested ``IMPORTS`` of a document are not recorded) are dropped first, so the loader is asked again (a copy would be a second object, and whatever holds this one would keep the old rules). A rule set that does not follow its imports,
        or has no loader, is left as it is. A ``Materialization`` that was already made keeps the rules it ran. Returns this object."""
        if not self.follow_imports or self.imports_loader is None or not self.source:
            return self
        self.imports_loader._forget(None, "rules")  # the narrowest cheap: the rule documents this loader kept (the nested IMPORTS of a document are not recorded)
        parsed = self._read(self.source, self._base, self.imports_loader, self.follow_imports, self._in_force())
        for name in ("rules", "data", "imports"):
            object.__setattr__(self, name, getattr(parsed, name))
        object.__setattr__(self, "_resolved_for", None)
        return self

    def __repr__(self) -> str:
        text = " ".join(self.source.split())
        shown = repr(text if len(text) <= 60 else text[:60] + "...")
        count = f"{len(self.rules)} rule{'' if len(self.rules) == 1 else 's'}"
        names = ["base"] if self._base is not None else []
        default = star_entailment.resolve(None)  # the object of no regime is what an unset entailment holds
        names += [name for name in SETTABLE if (self._prefixes != self._text_declared if name == "prefixes" else getattr(self, name) is not (default if name == "entailment" else True if name == "follow_imports" else None))]
        return f"StarRuleSet({', '.join([shown, count, *names])})"

    @classmethod
    def _of(cls, rules: Any = (), data: Any = (), imports: Any = (), prefixes: Any = None, used: Any = (), prologue: Any = ()) -> StarRuleSet:
        """A rule set from its parts, with no option bound: what the parser, the decoder of the RDF tree and import resolution make. ``prefixes``
        are the ``PREFIX`` declarations it was made from, which its own ``prefixes`` set holds."""
        made = object.__new__(cls)
        for name, value in (
            ("rules", list(rules)),
            ("data", list(data)),
            ("imports", list(imports)),
            ("_text_declared", dict(prefixes or {})),
            ("_text_used", tuple(used)),
            ("_prologue", tuple(entry for entry in prologue if entry[0] in ("prefix", "base"))),
            ("_found", StarPrefixSet()),
            ("_base", None),
            ("_given_text", None),
            ("_entailment", star_entailment.resolve(None)),
            ("_deferred", ()),
            ("imports_loader", None),
            ("follow_imports", True),
        ):
            object.__setattr__(made, name, value)
        object.__setattr__(made, "prefixes", None)
        return made

    def _copy(self, **changes: Any) -> StarRuleSet:
        """A copy with the given parts replaced and the bound ``entailment`` object and graph kept."""
        made = object.__new__(type(self))
        made.__dict__.update(self.__dict__)
        for name, value in changes.items():
            object.__setattr__(made, name, value)
        return made

    def _for_run(self, base: Any = _BOUND) -> StarRuleSet:
        """This rule set with its relative IRIs read for the ``base`` of one call: the text is parsed again with the prefixes it already holds.
        ``self`` when the call gives no other base. The last resolution is kept while the base stays the same."""
        base = self._base if base is _BOUND else base
        if base == self._base:
            return self
        last = getattr(self, "_resolved_for", None)
        if last is not None and last[0] == base:
            return last[1]
        parsed = self._read(self.source, base, self.imports_loader, self.follow_imports, self._in_force())
        resolved = self._copy(rules=parsed.rules, data=parsed.data, imports=parsed.imports, _resolved_for=None)
        object.__setattr__(self, "_resolved_for", (base, resolved))
        return resolved

    def _call_options(self, method: str, overrides: dict[str, Any]) -> tuple[Any, Any, Any]:
        """``(entailment object, prefixes, base)`` of one call: always the object's own. A call takes no option of its own (``prefixes``, ``base``,
        ``entailment``, ``imports_loader`` and ``follow_imports`` are the rule set's: assign the property or use ``copy()``), so any name is a ``TypeError``, as for ``StarQuery``."""
        if overrides:
            raise TypeError(f"StarRuleSet.{method}() got unexpected option(s): {', '.join(sorted(overrides))}")
        return self._entailment, self._prefixes, _BOUND

    def _show(self, terms: Any) -> dict[str, Any]:
        """What ``to_dict()`` and ``to_json()`` write, the keys of ``StarQuery.to_dict()`` that a rule set has and in its order: the ``text`` as written, ``base``,
        ``prefixes``, the ``entailment`` object as bound (always its own description: regimes, ontology graph, engine, timeout and the ontology's imports settings),
        and the rule set's own imports settings (``follow_imports``, ``imports_loader``). The rules, imports and DATA blocks are read from ``rules``, ``imports`` and ``data``, not shown."""

        from starlayer.graph.star_loader import StarLoader

        loader = self.imports_loader
        return {
            "source": self.source,
            "base": self._base,
            "prefixes": self._prefixes.to_dict(),
            "entailment": self._entailment._show(terms),
            "follow_imports": self.follow_imports,
            "imports_loader": loader.to_dict() if type(loader) is StarLoader else None if loader is None else getattr(loader, "__qualname__", type(loader).__name__),
        }

    @classmethod
    def from_dict(cls, data: Any, **objects: Any) -> StarRuleSet:
        """The rule set ``to_dict()`` described. An ``entailment`` that holds an ``ont_graph`` or a loader that is not a plain ``StarLoader`` and an ``imports_loader`` that is not a
        plain ``StarLoader`` are shown only by description or name: pass them as the keywords ``entailment=`` and ``imports_loader=`` when the dict says they were set, else
        ``FormatError`` kind ``"settings"`` names the setting. An unknown key is the same error; a value of the wrong type is the constructor's error."""
        from starlayer.graph import from_data
        from starlayer.graph.entailment.star_entailment import StarEntailment
        from starlayer.graph.star_loader import StarLoader

        data = from_data.mapping(cls, data)
        from_data.keys(cls, data, ("source", *cls.SETTINGS))
        from_data.keywords(cls, objects)
        if "source" not in data:
            raise from_data.error(cls, "the dict has no 'source'", "source")
        values: dict[str, Any] = {name: data[name] for name in ("base", "prefixes", "follow_imports") if name in data}
        if data.get("entailment") is not None and "entailment" not in objects:
            values["entailment"] = StarEntailment._read(data["entailment"], {}, "entailment")
        loader = data.get("imports_loader")
        if isinstance(loader, Mapping) and "imports_loader" not in objects:
            if loader.get("type", "StarLoader") != "StarLoader":
                raise from_data.needs_object(cls, "imports_loader", f"a {loader['type']}")
            values["imports_loader"] = StarLoader.from_dict(loader)
        elif loader is not None and "imports_loader" not in objects:
            raise from_data.needs_object(cls, "imports_loader", f"a loader named {loader}")
        return cls(data["source"], **{**values, **objects})

    @classmethod
    def from_json(cls, text: str, **objects: Any) -> StarRuleSet:
        """The rule set ``to_json()`` wrote (see :meth:`from_dict`)."""
        from starlayer.graph import from_data

        return cls.from_dict(from_data.parse_json(cls, text), **objects)

    def _ready(self, data_graph: Any) -> StarRuleSet:
        """This rule set with the prefixes the text uses and neither it, ``prefixes`` nor the defaults gave looked up in the prefixes of ``data_graph`` (the
        graph a call is given: the object holds none), the text read again with them. ``self`` when nothing was deferred. A prefix the graph does not
        bind either raises the parser's ``FormatError``. The last resolution is kept while the graph binds the same namespaces."""
        if not self._deferred:
            return self
        from .parse_srl import parse_srl
        from .prefix_resolution import resolve_prefixes

        found = resolve_prefixes(parse_srl, self.source, self._base, self._in_force(), graph=data_graph, parameter="prefixes")
        key = tuple(sorted(found.to_dict().items()))
        last = getattr(self, "_ready_for", None)
        if last is not None and last[0] == key:
            return last[1]
        known = {**self._in_force(), **found.to_dict()}
        parsed = self._read(self.source, self._base, self.imports_loader, self.follow_imports, known)
        merged = self._found.copy()
        for name, namespace in found.to_dict().items():
            merged[name] = namespace
        ready = self._copy(rules=parsed.rules, data=parsed.data, imports=parsed.imports, _found=merged, _deferred=(), _resolved_for=None, _ready_for=None)
        object.__setattr__(self, "_ready_for", (key, ready))
        return ready

    @property
    def is_resolved(self) -> bool:
        """True when no ``IMPORTS`` are left to resolve (``imports`` is empty). A rule set with imports is incomplete: the checks made when
        it was parsed covered only the rules in its own text, until :func:`~starlayer.sparql.srl.resolve_imports` resolves it."""
        return not self.imports

    def _with_imports_resolved(self, imports_loader, follow_imports: bool = True, *, collect: Any = None) -> StarRuleSet:
        """This rule set with its ``IMPORTS`` resolved by ``imports_loader`` (every one resolved or ``ExecutionError`` kind ``"import"``);
        without ``follow_imports`` a copy without them (the rules of the document alone, nothing loaded or checked); ``self`` when there
        are none. Without a loader the imports cannot be resolved and the call raises the same error, so a run never starts on a rule set
        that has imports left (§4.5). With ``collect`` (a ``starlayer.graph.imports.ImportProblems``) an unresolved import is gathered there and the
        rule set as far as it was resolved is returned, so a run raises once for every kind of import."""
        if not self.imports:
            return self
        if not follow_imports:
            return self._copy(imports=[])
        from . import srl

        if collect is not None:
            return srl._resolve_imports(self, imports_loader, location=None, check=False, collect=collect)
        if imports_loader is None:
            raise srl.unresolved_imports_error(tuple(self.imports), "no imports_loader was given")
        return srl.resolve_imports(self, imports_loader)

    def plan(self, data_graph: Any = None, **overrides: Any) -> RulePlan:
        """Shows how this rule set would be evaluated, without running it:
        the strata in evaluation order and the rule dependency graph they
        were computed from (§4.3.2 and §4.4.2 of the spec). Rules are
        identified by their position in ``self.rules``.

        Useful for seeing why a rule fires in a later stratum than another,
        which matters with negation, and for checking that a rule set
        stratifies before running it. ``IMPORTS`` are resolved first or the call raises, as for :meth:`apply_srl_rules`.

        Args:
            data_graph: A graph whose prefixes declare what the text does not (data for its prefixes, not a setting); optional. Nothing is run on it.
            **overrides: none: every setting (``prefixes``, ``base``, ``entailment``, ``imports_loader``, ``follow_imports``) is the rule set's own, so any keyword raises ``TypeError``; set the property or use ``copy()``.
                The ``entailment`` object is not read (nothing is run, so no regime applies). ``imports_loader`` resolves ``IMPORTS`` first, as for
                :meth:`apply_srl_rules`, and the plan then covers the imported rules too; ``follow_imports=False`` plans the rules of the document alone.
                ``prefixes`` and ``base`` are as for :meth:`apply_srl_rules`.

        Returns:
            The :class:`RulePlan`.

        Raises:
            ExecutionError: (kind ``"rule"``) If a recursive dependency involves a
                negation, so no valid evaluation order exists (§4.4.1).
            ExecutionError: (kind ``"import"``) If ``IMPORTS`` are not resolved (no loader, none that produces them, or a loader that
                raises) and ``follow_imports`` is true.
        """
        from . import srl, srl_eval

        _settings, init_ns, base = self._call_options("plan", overrides)
        loader, follow = self.imports_loader, self.follow_imports
        self = self._ready(data_graph)._for_run(base)
        self = self._with_imports_resolved(loader, follow)

        edges = srl_eval._build_dependency_graph(self)
        layers = srl_eval._stratify(self)
        index = {id(rule): i for i, rule in enumerate(self.rules)}

        def plan_rule(rule: _Rule) -> PlanRule:
            return PlanRule(index[id(rule)], rule.id, srl._rule_text(rule, {}))

        made = RulePlan(
            strata=[
                PlanStratum(number, [plan_rule(r) for r in once], [plan_rule(r) for r in general])
                for number, (once, general) in enumerate(layers)
            ],
            edges=[PlanEdge(index[id(e.source)], index[id(e.target)], e.label) for e in edges],
            _prefixes=self._in_force(init_ns) or None,
        )
        if data_graph is not None:
            self._write_used_prefixes(data_graph, init_ns)
        return made

    def check(self, data_graph: Any = None, **overrides: Any) -> Any:
        """Checks this rule set the way :meth:`StarQuery.check` checks a query, never running its rules on data: the ``sqe:`` shapes, the §4.2
        well-formedness conditions, whether the rules can be ordered (as :meth:`plan` does) and an ``IMPORTS`` that cannot be resolved. A rule set
        loads any text the grammar accepts, so the text may well have problems; this is where they are listed.

        The prefixes are the rule set's own (``prefixes``: its text's, ``prefixes`` and those found when it was made);
        ``data_graph`` (optional, data for its prefixes and not a setting) adds the prefixes it binds, so a prefix looked up in the graph when a run is given one counts as declared. With an ``imports_loader``
        (the rule set's) the ``IMPORTS`` are resolved first, so the checks cover the imported rules too, and one the loader cannot
        provide is a warning, as it is in ``validate_sparql_tree``; ``follow_imports=False`` leaves them out.

        Args:
            **overrides: none: every setting (``prefixes``, ``base``, ``entailment``, ``imports_loader``, ``follow_imports``) is the rule set's own, so any keyword raises ``TypeError``; set the property or use ``copy()``.

        Returns:
            A :class:`~starlayer.sparql.Check`: ``form`` is ``"RULES"``, ``ok`` is false when there is an error, and each
            :class:`~starlayer.sparql.Problem` has a ``kind`` of ``"imports"``, ``"srl"`` (a §4.2 condition), ``"plan"`` (no evaluation
            order) or ``"shape"`` (any other finding of the ``sqe:`` shapes).
        """
        from .check import _check_rules

        _settings, init_ns, base = self._call_options("check", overrides)
        loader, follow = self.imports_loader, self.follow_imports
        prefixes = {**_namespaces(getattr(data_graph, "prefixes", None)), **self._in_force(), **_namespaces(init_ns)}
        return _check_rules(self, prefixes, self._base if base is _BOUND else base, loader, follow)

    def _prepare(self, graph: Any, settings: Any, imports_loader: StarLoader | None = None, follow_imports: bool = True) -> tuple[StarRuleSet, Any]:
        """``(rules, base)`` for a run: this rule set with its ``IMPORTS`` resolved and the graph the rules are evaluated on, which is the graph's
        closed read-only view (``StarEntailment.view``, the copy the object keeps per its ``cache``) when ``settings`` name a regime, else the graph as it is.

        Every import is gathered first and one ``ExecutionError`` kind ``"import"`` lists the unresolved ones of all kinds before any reasoning:
        the ``IMPORTS`` of this rule set (``kind="rules"``, loaded by ``imports_loader``, the rule set's own, when ``follow_imports`` is true; with false they are
        ignored), the ``owl:imports`` of the data graph when ITS ``follow_imports`` is true (loaded by the graph's own loader; none is read otherwise) and
        those of the object's ``ont_graph`` when the object's ``follow_imports`` is true (the object's loader only). No loader stands in for another. The ``ont_graph``'s own triples and what its imports load are part of the data the rules run on (``view()``), with or without a
        regime, and so are the data graph's own imports when it follows them."""
        from starlayer.graph.followed import followed
        from starlayer.graph.imports import ImportProblems, ontology_imports

        from . import srl_eval

        problems = ImportProblems()
        rules = self._with_imports_resolved(imports_loader, follow_imports, collect=problems)
        resolved = followed(graph, collect=problems)
        ontology_imports(settings.ont_graph, settings.imports_loader, follow=settings.follow_imports, collect=problems)
        problems.raise_if_any()
        from starlayer.graph.entailment.star_entailment import held_entailment

        held = held_entailment(graph)  # a graph that holds an entailment is only ever read as what it makes of the graph: the rules run on that
        if held is not None:
            resolved = held.view(graph)
            if held._root() is settings._root():
                return rules, srl_eval.flatten_dataset(resolved)
        return rules, settings.view(srl_eval.flatten_dataset(resolved))

    def apply_srl_rules(
        self,
        data_graph: Any,
        *,
        shapes: Any | None = None,
        **overrides: Any,
    ):
        """Runs this rule set against ``data_graph`` to a fixpoint and
        returns the inferred-triples-only graph (§4.1's ``Infer``) - the
        one real way to run a rule set; ``srl_eval._srl_infer`` is private
        plumbing underneath this, not a second public path. Imported
        locally since ``srl_eval.py`` itself imports this module, so a
        top-level import here would be circular.

        ``shapes`` is per-call only: it is not bound with the other options, because a bound shapes graph
        would make a plain ``apply_srl_rules()`` return a validated result without the call asking for one. ``entailment``
        is the rule set's own. See
        ``docs/design/sparql_srl_object_model_design.md`` for the full design discussion.

        The data the rules run on is the closed view of ``graph`` that ``query()`` and SHACL validation also use: with a regime
        the copy the ``entailment`` object keeps (``StarEntailment.view``), so a second run on an unchanged graph does not close it again, and a
        processor or another rule set given the same object finds the same copy.

        Imports are all or nothing and are read before anything runs, each by its owner: this rule set's ``IMPORTS`` (``imports_loader``, when
        ``follow_imports`` is true), the ``owl:imports`` of ``graph`` (its own ``follow_imports`` and loader) and of the object's ``ont_graph`` (the
        object's ``follow_imports`` and ``imports_loader``; none is in the result), or one ``ExecutionError`` of kind
        ``"import"`` lists every unresolved IRI.

        Args:
            data_graph: The graph to run the rule set against (required; the rule set holds none).
            shapes: A ``starlayer.shacl.StarShacl`` instance, or a
                bare SHACL shapes graph, to validate the inferred result
                against. A bare shapes graph is wrapped in a throwaway
                ``StarShacl(source=shapes)`` first; an already-
                constructed ``StarShacl`` is used as-is, so its own
                bound ``entailment`` object is honored too.
                ``None`` (default) skips validation entirely.
            **overrides: none: every setting (``prefixes``, ``base``, ``entailment``, ``imports_loader``, ``follow_imports``) is the rule set's own, so any keyword raises ``TypeError``; set the property or use ``copy()``.

                The entailment and the imports settings are the object's (``entailment``, ``imports_loader``, ``follow_imports``; set the property or use
                ``copy(...)``), not a call's. The regimes of the ``entailment`` are applied to ``graph`` before the rule set runs against it, and the
                object's ``ont_graph`` (an ontology kept apart from the data; its triples are never in the result; its own ``owl:imports`` are resolved too),
                ``engine``, ``timeout`` and ``cache`` work as for ``StarGraph.query()``. The rule set's ``IMPORTS`` are read with ``imports_loader`` (called with a
                ``NamedNode`` and ``kind="rules"`` when it declares ``kind``, returning rule-set text or a ``StarRuleSet``; see
                :func:`starlayer.sparql.srl.resolve_imports`) when ``follow_imports`` is true. There is no default loader, because reading a document has security
                implications; without one, a rule set that has imports is rejected with an ``ExecutionError`` of kind ``"import"``, as is one whose loader returns
                ``None`` for an import (``error.unresolved`` lists the IRIs) or raises (wrapped).

        Returns:
            The inferred-triples-only graph (a plain graph object), when
            ``shapes`` is omitted - the unchanged, pre-existing return
            shape. When ``shapes`` is given, a
            a ``starlayer.shacl.results.CheckedInferenceResult`` instead: a
            ``RulesResult`` (``inferred_graph``) that also has ``validation``,
            the report of the base data together with the inferred triples
            against ``shapes`` (``apply_srl_rules()`` itself validates nothing).
        """
        from . import srl_eval

        settings, init_ns, base = self._call_options("apply_srl_rules", overrides)
        if _lo.enabled():
            _lo.record(self, "apply_srl_rules", data_graph)
        if self._deferred:
            return _lo.hand_over(self._ready(data_graph).apply_srl_rules, data_graph, shapes=shapes)
        original_graph = data_graph
        loader, follow = self.imports_loader, self.follow_imports
        rules, base_graph = self._for_run(base)._prepare(original_graph, settings, loader, follow)

        inferred = srl_eval._srl_infer(base_graph, rules)
        self._write_used_prefixes(original_graph, init_ns)

        if shapes is None:
            return self._with_own_prefixes(self._with_prefixes_of(inferred, original_graph))

        from starlayer.shacl import StarShacl
        from starlayer.shacl.results import CheckedInferenceResult

        processor = shapes if isinstance(shapes, StarShacl) else StarShacl(source=shapes)
        # the evaluation graph (base plus inferred): validating the inferred
        # triples alone reported violations for constraints the base graph satisfies (GitHub issue #96)
        # (a StarGraph with no prefixes of its own, so the report does not carry an old graph's 29 default prefixes)
        from starlayer.shacl.engine.graphs import new_graph

        evaluation = new_graph()
        evaluation.extend(srl_eval._default_quads(base_graph))
        evaluation.extend(srl_eval._default_quads(inferred))
        validation = processor.validate(data_graph=evaluation)
        result = CheckedInferenceResult(inferred_graph=self._with_prefixes_of(inferred, original_graph), validation=validation)
        self._with_own_prefixes(result.inferred_graph)
        return result

    @staticmethod
    def _with_prefixes_of(inferred: Any, original: Any) -> Any:
        """Bind the prefixes of the Oxigraph graph the rules ran on to the inferred graph (a prefix it already has stays)."""
        for prefix, namespace in dict(getattr(original, "prefixes", {})).items():
            inferred.bind(prefix, namespace, override=False)
        return inferred

    def _with_own_prefixes(self, graph: Any) -> Any:
        """Bind this rule set's own ``PREFIX`` declarations on an ``StarGraph`` result (the input graph's prefixes are already
        there); a prefix the input graph binds differently is left as the input has it."""
        for prefix, namespace in self._in_force().items():
            graph.bind(prefix, str(namespace), override=False)
        return graph

    def _goal_pattern(self, goal: Any, graph: Any, init_ns: Any = _BOUND, used: dict[str, None] | None = None) -> TriplePattern:
        """``goal`` (SPARQL text, or a ``TriplePattern``) as a checked ``TriplePattern``; a prefix in text is resolved as the rules' are. ``used``, when
        given, receives the prefix names the goal text uses."""
        if isinstance(goal, str):
            goal = goal_from_text(goal, self._goal_prefixes(graph, init_ns), used)
        return check_goal_pattern(goal)

    def _write_used_prefixes(self, graph: Any, init_ns: Any = _BOUND, goal_used: Any = ()) -> None:
        """After a run succeeded: add to the INTERNAL prefix set of ``graph`` the prefixes the rules (and a goal text, ``goal_used``) use that this rule set
        resolved from itself (its text's ``PREFIX`` lines, else the ``prefixes`` of the run) and the graph does not bind; see ``prefix_resolution.write_used``."""
        from .prefix_resolution import write_used

        write_used(graph, (*self._text_used, *goal_used), self._text_declared, self._prefixes if init_ns is _BOUND else init_ns)

    def _goal_prefixes(self, graph: Any, init_ns: Any = _BOUND) -> dict[str, str]:
        """The prefixes a goal is resolved with, and its answer is printed with, in the order the rules' are: the graph's, ``init_ns`` over
        them, this rule set's own ``PREFIX`` lines over both."""
        return _namespaces(getattr(graph, "prefixes", None), self._in_force(init_ns))

    def materialize(
        self,
        data_graph: Any,
        **overrides: Any,
    ):
        """Runs this rule set on ``data_graph`` once and keeps what it derives, as a :class:`~starlayer.sparql.srl.Materialization`.

        Where ``query()`` runs the rules each time, a materialization answers any number of goals from the kept triples
        (``materialization.query(goal)``), and ``materialization.inferred`` is the derived graph, the same as ``apply_srl_rules()``. It does
        not follow changes to ``data_graph`` or to ``ont_graph``: ``stale`` tells you it has gone out of date and ``refresh()`` runs the rules
        again, on the same closed view of the graph that ``apply_srl_rules()`` uses.

        Args:
            data_graph: The graph to run the rule set against (required).
            **overrides: none, as for :meth:`apply_srl_rules`; any keyword raises ``TypeError``.
        """
        from . import srl_eval

        settings, init_ns, base = self._call_options("materialize", overrides)
        if self._deferred:
            return self._ready(data_graph).materialize(data_graph)
        loader, follow = self.imports_loader, self.follow_imports
        graph = data_graph
        rules = self._for_run(base)
        if init_ns is not rules._prefixes:  # the materialization answers goals later, with the prefixes of this call
            from .prefix_resolution import held_prefixes

            rules = rules._copy(_prefixes=held_prefixes(init_ns, {}))
        made = srl_eval.Materialization(rules, graph, entailment=settings, imports_loader=loader, follow_imports=follow)
        self._write_used_prefixes(graph, init_ns)
        return made

    def query(
        self,
        goal: str,
        data_graph: Any,
        **overrides: Any,
    ) -> Any:
        """Runs :meth:`apply_srl_rules` then returns every match of
        ``goal`` against ``graph`` union the inferred triples
        (§4.1's ``Query``).

        Args:
            goal: One triple pattern in SPARQL syntax, such as ``"?who ex:ancestorOf ex:carol"``, to match against the union
                of ``graph`` and the inferred triples. A prefix is taken from the rule set's own ``PREFIX`` lines first, then ``prefixes``, then the graph's, as for the rules. (A ``TriplePattern``
                is accepted too.)
            data_graph: The graph to run the rule set against (required).
            **overrides: none, as for :meth:`apply_srl_rules`; any keyword raises ``TypeError``. There is no ``schema=`` here - this method returns rows, not a graph, so there is nothing to validate.

        Returns:
            The same kind of ``Result`` as ``StarGraph.query()``. A goal with variables gives a SELECT result: one row per
            distinct match, the columns the goal's variables in order of first appearance, the rows sorted by the N-Triples text of
            their terms (rules derive sets, so this is the one reproducible order). A goal with no variable gives an ASK result,
            true when the triple holds. Terms print with the prefixes the goal was resolved with.

        Raises:
            FormatError: (kind "srl") If ``goal`` text is not exactly one triple pattern, or uses an undeclared prefix.
            TypeError: If a position of a ``TriplePattern`` goal is not an RDF term or variable (nothing is silently matched).
        """
        from . import srl_eval

        settings, init_ns, base = self._call_options("query", overrides)
        if self._deferred:
            return self._ready(data_graph).query(goal, data_graph)
        loader, follow = self.imports_loader, self.follow_imports
        source = data_graph
        resolved = self._for_run(base)
        goal_used: dict[str, None] = {}
        goal_pattern = self._goal_pattern(goal, source, init_ns, goal_used)
        prefixes = self._goal_prefixes(source, init_ns)
        rules, base_graph = resolved._prepare(source, settings, loader, follow)

        answer = srl_eval._srl_query(base_graph, rules, goal_pattern, prefixes)
        self._write_used_prefixes(source, init_ns, goal_used)
        return answer
