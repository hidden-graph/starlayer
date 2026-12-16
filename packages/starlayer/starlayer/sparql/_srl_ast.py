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

from dataclasses import dataclass, field
from typing import Any

import pyoxigraph as ox

from starlayer.graph.show import showable

from .parse_sparql import Node
from .triple_term import TripleTermNode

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


def goal_from_text(text: str, prefixes: dict[str, str]) -> TriplePattern:
    """The triple pattern written in ``text`` (SPARQL syntax, without the ``.``), with ``prefixes`` (prefix to namespace) declared.

    Raises:
        FormatError: (kind "srl") If the text is not exactly one triple pattern, or uses an undeclared prefix.
    """
    from starlayer.errors import FormatError

    from .parse_srl import parse_srl

    header = "".join(f"PREFIX {prefix}: <{namespace}>\n" for prefix, namespace in prefixes.items())
    # the text is parsed as the body of a rule, so it gets the parser, the prefixes and the term syntax of a rule body
    body = parse_srl(f"{header}RULE {{ {text} }} WHERE {{ {text} }}").rules[0].body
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
    holding one is run-once too; without it the rule produced a new triple every pass and ``infer()`` never ended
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

    def to_csv(self, prefixes: Any = False) -> str:
        """The cells of ``to_table()`` as CSV text; the ``depends on`` cell holds the rules and their edge labels, as in the table."""
        from starlayer.graph.show import csv_text

        return csv_text(*self._table_rows(prefixes, "a CSV"))

    def to_table(self, prefixes: Any = False) -> str:
        """The plan as aligned text for reading: one line for each rule, in the order they run: its stratum, whether it runs ``once`` or is ``repeat``ed to a fixpoint,
        the rule (its IRI, else ``R1``, ``R2``, ... by position) and the rules it depends on, each with its edge label (``open`` or ``closed``). IRIs are written with
        the prefixes of the rule set's text; ``prefixes="full"`` writes them whole."""
        from starlayer.graph.show import table_text

        return table_text(*self._table_rows(prefixes, "a table"))

    def _table_rows(self, prefixes: Any, what: str) -> tuple[list[str], list[list[str]]]:
        from starlayer.graph.qnames import JsonTerms
        from starlayer.graph.show import tabular_full

        terms = JsonTerms(self._prefixes or None, full=tabular_full(prefixes, what))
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


# Sentinel for "no override given on this call": ``None`` is a real value for ``entailment=`` (it switches a bound regime off), so
# an omitted keyword needs a marker of its own.
_BOUND = object()
#: the standard entailment options (``graph/entailment/closure.py``): bound on a rule set, each overridable per call
_STANDARD_OPTIONS = ("entailment", "ont_graph", "engine", "timeout", "cache", "imports_loader", "ignore_imports")


@showable
@dataclass(init=False)
class StarRuleSet:
    """§4.1 "Rule set" - ``rules`` + ``data`` blocks + ``imports`` (IRIs of
    other rule sets to inline, §4.5 "Processing Imports"), made from SRL text and bound with the options that
    :meth:`infer`, :meth:`query`, :meth:`materialize` and :meth:`plan` otherwise take on every call. A "resolved rule
    set" (§4.5) is one whose ``imports`` list is empty because every import
    has already been recursively inlined - not modeled as a separate type
    here, just a ``StarRuleSet`` with ``imports == []``.

    ``text`` gives the rules back as SRL text and, assigned, replaces them all at once (see the property); a rejected text changes nothing.

    The options are held beside the syntax tree and take no part in equality or in the RDF encoding of the tree
    (``_ruleset_to_tree()``/``_tree_to_ruleset()``, ``srl.py``), so a rule set decoded from RDF carries none.

    Attributes:
        rules: The rule set's rules.
        data: The rule set's DATA blocks.
        imports: IRIs of other rule sets to inline.
    """

    rules: list[_Rule]
    data: list[_Data]
    imports: list[ox.NamedNode]
    prefixes: dict[str, str] = field(compare=False, repr=False)
    """The ``PREFIX`` declarations of the text this rule set was parsed from (prefix -> namespace), empty for one built by hand.
    Informative only: names in the rules are already absolute IRIs, and it takes no part in equality. ``infer()`` on an
    Oxigraph graph gives these prefixes to the result."""

    def __init__(
        self,
        text: str,
        base: str | None = None,
        *,
        entailment: Any | None = None,
        ont_graph: Any | None = None,
        engine: str = "hermit",
        timeout: Any | None = None,
        cache: str = "auto",
        imports_loader: Any | None = None,
        ignore_imports: bool | None = None,
        graph: Any | None = None,
    ) -> None:
        """Parse ``text`` as SRL and bind the options every run would otherwise be given.

        Any text the grammar accepts gives a rule set, so a rule set with a problem can still be loaded and fixed. Nothing else
        is checked here: not the §4.2 well-formedness conditions (an unbound head, filter or assignment variable, a ``SET(...)``
        reusing a bound variable), not the ``sqe:`` shapes, not that the rules can be ordered. :func:`~starlayer.sparql.validate_sparql_tree`
        reports all three for the rule set's tree; running (``infer()``, ``query()``, ``materialize()``) a rule set that breaks a §4.2
        condition raises a ``FormatError`` (kind ``"srl"``), and one that cannot be ordered an ``ExecutionError`` (kind ``"rule"``),
        so it never evaluates to a wrong answer.

        With ``imports_loader`` (as for :func:`~starlayer.sparql.srl.resolve_imports`) the ``IMPORTS`` are resolved here, while
        the text is read, and the rule set is the resolved one (``is_resolved`` is true); ``base`` is then also the IRI the text
        was read from, so a document that imports itself is not read again. The loader stays bound as the default for the runs.

        Args:
            text: The SRL rule-set text.
            base: Base IRI for resolving relative IRIs, if any.
            entailment: An entailment regime IRI (or iterable of them) applied to the graph before each run, as for :meth:`infer`.
            ont_graph: An ontology kept apart from the data, read by the reasoner only, as for :meth:`infer`.
            engine: The OWL-Direct reasoner, as for :meth:`infer`.
            timeout: The OWL-Direct time limit in seconds (``None``: the default), as for :meth:`infer`.
            cache: When the closed copy of the graph is made again (``"auto"``, ``"no-refresh"``, ``"drop"``), as for :meth:`infer`.
            imports_loader: The one ``imports_loader`` (called with a ``NamedNode`` and, when it declares ``kind``, ``kind="rules"``; it returns
                rule-set text or a ``StarRuleSet``), as for :func:`~starlayer.sparql.srl.resolve_imports`.
                Without one, a rule set with ``IMPORTS`` is kept with them unresolved (reading text is not resolving it: running
                it raises, and ``validate_sparql_tree`` reports them); with one, every import must be resolved or this raises.
            ignore_imports: Resolve nothing here, even with a loader, and load or check no import in a run (``None``: the run's own default,
                which for the graph's ``owl:imports`` is the graph's own setting).
            graph: A graph to run against when a call is given none. Held by reference, never copied, so the same rule set
                run again sees whatever the graph holds at each run.

        Raises:
            FormatError: (kind "srl") For text outside the SRL grammar, an undeclared prefix or a property path SRL does not allow.
            ExecutionError: (kind ``"import"``) and FormatError (kind ``"srl"``): With ``imports_loader``, as for ``resolve_imports()``.
        """
        parsed = self._read(text, base, imports_loader, ignore_imports)
        self.base = base
        self.rules = parsed.rules
        self.data = parsed.data
        self.imports = parsed.imports
        self.prefixes = parsed.prefixes
        self.entailment = entailment
        self.ont_graph = ont_graph
        self.engine = engine
        self.timeout = timeout
        self.cache = cache
        self.imports_loader = imports_loader
        self.ignore_imports = ignore_imports
        self.graph = graph

    @staticmethod
    def _read(text: Any, base: str | None, imports_loader: Any, ignore_imports: bool) -> StarRuleSet:
        """Parse ``text`` and resolve its ``IMPORTS`` as the constructor does, touching no rule set: what the constructor and the ``text`` setter share."""
        from .parse_srl import parse_srl

        parsed = parse_srl(text, base)
        if imports_loader is not None and parsed.imports:
            from . import srl

            parsed = srl._resolve_imports(parsed, imports_loader, location=base, check=False, ignore_imports=ignore_imports)
        return parsed

    @property
    def text(self) -> str:
        """The rules as SRL text, with this rule set's ``PREFIX`` declarations and prefixed names, that ``StarRuleSet(text)`` reads back as an equal rule set.

        Only what the parsed pieces hold is written: no ``BASE`` (names are already absolute), no comments or layout, and the ``IMPORTS`` already
        inlined by a bound loader appear as the rules they brought. Assigning text replaces the rules, DATA blocks, imports and prefixes together, read
        with the ``base``, ``imports_loader`` and ``ignore_imports`` this rule set was made with; if the text is rejected (``FormatError`` kind
        ``"srl"``, or ``ExecutionError`` kind ``"import"`` from the loader) the old rules stay as they were. The bound options and graph are untouched.
        """
        from . import srl

        body = srl.ruleset_to_text(self, self.prefixes)
        header = "\n".join(f"PREFIX {name}: <{namespace}>" for name, namespace in self.prefixes.items())
        return f"{header}\n{body}" if header else body

    @text.setter
    def text(self, value: str) -> None:
        if not isinstance(value, str):
            raise TypeError(f"StarRuleSet.text must be a str, not {type(value).__name__!r}")
        parsed = self._read(value, self.base, self.imports_loader, self.ignore_imports)  # nothing is changed until this has succeeded
        self.rules, self.data, self.imports, self.prefixes = parsed.rules, parsed.data, parsed.imports, parsed.prefixes

    @classmethod
    def _of(cls, rules: Any = (), data: Any = (), imports: Any = (), prefixes: Any = None) -> StarRuleSet:
        """A rule set from its parts, with no option bound: what the parser, the decoder of the RDF tree and import resolution make."""
        made = object.__new__(cls)
        made.rules = list(rules)
        made.data = list(data)
        made.imports = list(imports)
        made.prefixes = dict(prefixes or {})
        made.base = None
        made.entailment = None
        made.ont_graph = None
        made.engine = "hermit"
        made.timeout = None
        made.cache = "auto"
        made.imports_loader = None
        made.ignore_imports = None
        made.graph = None
        return made

    def _copy(self, **changes: Any) -> StarRuleSet:
        """A copy with the given parts replaced and the bound options kept."""
        made = object.__new__(type(self))
        made.__dict__.update(self.__dict__)
        for name, value in changes.items():
            setattr(made, name, value)
        return made

    def _show_prefixes(self) -> Any:
        return self.prefixes or None

    def _show(self, terms: Any) -> dict[str, Any]:
        """What ``to_dict()`` and ``to_json()`` write: the IRIs it imports, each rule as its position, IRI and SRL text, the triples of its DATA blocks and
        the options as bound (``None`` when unset; a bound graph by its size, never its content)."""
        from . import srl

        def iri_text(value: Any) -> str:
            return str(getattr(value, "value", value))

        def regime(bound: Any) -> Any:
            if bound is None:
                return None
            if isinstance(bound, str) or hasattr(bound, "value"):
                return iri_text(bound)
            return sorted(iri_text(r) for r in bound)

        def graph_size(bound: Any) -> Any:
            if bound is None:
                return None
            kind = type(bound).__name__
            if not hasattr(bound, "__len__"):
                return {"type": kind}
            return {"type": kind, "quads" if "Dataset" in kind else "triples": len(bound)}

        return {
            "imports": [terms(i) for i in self.imports],
            "rules": [
                {"index": index, "id": None if rule.id is None else terms(rule.id), "text": srl._rule_text(rule, {})} for index, rule in enumerate(self.rules)
            ],
            "data": [[[terms(t.subject), terms(t.predicate), terms(t.object)] for t in block.triples] for block in self.data],
            "entailment": regime(self.entailment),
            "ont_graph": graph_size(self.ont_graph),
            "engine": self.engine,
            "timeout": self.timeout,
            "cache": self.cache,
            "imports_loader": None if self.imports_loader is None else getattr(self.imports_loader, "__qualname__", type(self.imports_loader).__name__),
            "ignore_imports": self.ignore_imports,
            "graph": graph_size(self.graph),
        }

    def _bound(self, given: Any, bound: Any) -> Any:
        """The option for one call: what the call gave, else the bound value."""
        return bound if given is _BOUND else given

    def _graph_for(self, graph: Any, method: str) -> Any:
        """The graph a call runs on: the one it was given, else the bound one; ``TypeError`` when there is neither."""
        graph = self.graph if graph is None else graph
        if graph is None:
            raise TypeError(f"StarRuleSet.{method}() needs a graph: pass one, or bind graph= at construction")
        return graph

    @property
    def is_resolved(self) -> bool:
        """True when no ``IMPORTS`` are left to resolve (``imports`` is empty). A rule set with imports is incomplete: the checks made when
        it was parsed covered only the rules in its own text, until :func:`~starlayer.sparql.srl.resolve_imports` resolves it."""
        return not self.imports

    def _with_imports_resolved(self, imports_loader, ignore_imports: bool | None = False, *, collect: Any = None) -> StarRuleSet:
        """This rule set with its ``IMPORTS`` resolved by ``imports_loader`` (every one resolved or ``ExecutionError`` kind ``"import"``);
        with ``ignore_imports`` a copy without them (the rules of the document alone, nothing loaded or checked); ``self`` when there
        are none. Without a loader the imports cannot be resolved and the call raises the same error, so a run never starts on a rule set
        that has imports left (§4.5). With ``collect`` (a ``starlayer.graph.imports.ImportProblems``) an unresolved import is gathered there and the
        rule set as far as it was resolved is returned, so a run raises once for every kind of import."""
        if not self.imports:
            return self
        if ignore_imports:
            return self._copy(imports=[])
        from . import srl

        if collect is not None:
            return srl._resolve_imports(self, imports_loader, location=None, check=False, collect=collect)
        if imports_loader is None:
            raise srl.unresolved_imports_error(tuple(self.imports), "no imports_loader was given")
        return srl.resolve_imports(self, imports_loader)

    def plan(self, *, imports_loader: Any = _BOUND, ignore_imports: Any = _BOUND) -> RulePlan:
        """Shows how this rule set would be evaluated, without running it:
        the strata in evaluation order and the rule dependency graph they
        were computed from (§4.3.2 and §4.4.2 of the spec). Rules are
        identified by their position in ``self.rules``.

        Useful for seeing why a rule fires in a later stratum than another,
        which matters with negation, and for checking that a rule set
        stratifies before running it. ``IMPORTS`` are resolved first or the call raises, as for :meth:`infer`.

        Args:
            imports_loader: Resolves ``IMPORTS`` first, as for :meth:`infer`; the plan
                then covers the imported rules too. Omitted, the bound one is used.
            ignore_imports: As for :meth:`infer`: plan the rules of the document alone. Omitted, the bound value is used.

        Returns:
            The :class:`RulePlan`.

        Raises:
            ExecutionError: (kind ``"rule"``) If a recursive dependency involves a
                negation, so no valid evaluation order exists (§4.4.1).
            ExecutionError: (kind ``"import"``) If ``IMPORTS`` are not resolved (no loader, none that produces them, or a loader that
                raises) and ``ignore_imports`` is false.
        """
        from . import srl, srl_eval

        self = self._with_imports_resolved(self._bound(imports_loader, self.imports_loader), self._bound(ignore_imports, self.ignore_imports))

        edges = srl_eval._build_dependency_graph(self)
        layers = srl_eval._stratify(self)
        index = {id(rule): i for i, rule in enumerate(self.rules)}

        def plan_rule(rule: _Rule) -> PlanRule:
            return PlanRule(index[id(rule)], rule.id, srl._rule_text(rule, {}))

        return RulePlan(
            strata=[
                PlanStratum(number, [plan_rule(r) for r in once], [plan_rule(r) for r in general])
                for number, (once, general) in enumerate(layers)
            ],
            edges=[PlanEdge(index[id(e.source)], index[id(e.target)], e.label) for e in edges],
            _prefixes=self.prefixes or None,
        )

    def _effective(self, given: dict[str, Any]) -> dict[str, Any]:
        """The seven standard options for one call: each the call's value, else the bound one (``_bound``)."""
        return {name: self._bound(given.get(name, _BOUND), getattr(self, name)) for name in _STANDARD_OPTIONS}

    def _prepare(self, graph: Any, options: dict[str, Any]) -> tuple[StarRuleSet, Any]:
        """``(rules, base)`` for a run: this rule set with its ``IMPORTS`` resolved and the graph the rules are evaluated on, which is the graph's
        closed read-only view (``closure.closed_view``, the copy kept per ``cache``) when ``options`` name a regime, else the graph as it is.

        Every import is gathered first and one ``ExecutionError`` kind ``"import"`` lists the unresolved ones of all kinds before any reasoning:
        the ``IMPORTS`` of this rule set, the ``owl:imports`` of ``graph`` and of ``ont_graph``. The loader is the call's, else this rule set's, else
        the graph's; ``ignore_imports`` (``None``: the graph's own setting for its imports, false for the ``IMPORTS``) skips them all. What a
        graph's imports load is read by the reasoner only, never part of the data the rules run on."""
        from dataclasses import replace

        from starlayer.graph.entailment.closure import closed_view, normalise, ontology_for
        from starlayer.graph.imports import ImportProblems, graph_imports, ontology_imports

        from . import srl_eval

        entailment, ont_graph = options["entailment"], options["ont_graph"]
        checked = normalise(
            entailment, ont_graph=ont_graph, engine=options["engine"], timeout=options["timeout"], cache=options["cache"], caller="shacl"
        )
        loader = options["imports_loader"] or getattr(graph, "imports_loader", None)
        ignore = options["ignore_imports"]
        if ignore is None:
            ignore = getattr(graph, "ignore_imports", False)
        base = srl_eval.flatten_dataset(graph)
        problems = ImportProblems()
        rules = self._with_imports_resolved(loader, ignore, collect=problems)
        data_imported = graph_imports(base, loader, ignore, collect=problems)
        ont_imported = ontology_imports(ont_graph, loader, ignore, data_graph=graph, collect=problems)
        problems.raise_if_any()
        if checked.entailment:
            base = closed_view(base, replace(checked, ont_graph=ontology_for(ont_graph, data_imported | ont_imported)))
        return rules, base

    def infer(
        self,
        graph: Any = None,
        *,
        entailment: Any = _BOUND,
        ont_graph: Any = _BOUND,
        engine: Any = _BOUND,
        timeout: Any = _BOUND,
        cache: Any = _BOUND,
        imports_loader: Any = _BOUND,
        ignore_imports: Any = _BOUND,
        schema: Any | None = None,
    ):
        """Runs this rule set against ``graph`` to a fixpoint and
        returns the inferred-triples-only graph (§4.1's ``Infer``) - the
        one real way to run a rule set; ``srl_eval._srl_infer`` is private
        plumbing underneath this, not a second public path. Imported
        locally since ``srl_eval.py`` itself imports this module, so a
        top-level import here would be circular.

        ``schema`` is per-call only: it is not bound with the other options, because a bound shapes graph
        would make a plain ``infer()`` return a validated result without the call asking for one. Every other keyword
        defaults to the value bound at construction, and one given here replaces it for this call only. See
        ``docs/design/sparql_srl_object_model_design.md`` for the full design discussion.

        The data the rules run on is the closed view of ``graph`` that ``query()`` and SHACL validation also use: with a regime
        the copy kept per store (``graph/entailment/closure.py``), so a second run on an unchanged graph does not close it again.

        Imports are all or nothing and are read before anything runs: this rule set's ``IMPORTS``, the ``owl:imports`` of ``graph``
        and of ``ont_graph`` (always, with or without a regime; the imported triples are for the reasoner and are not in the result) are
        resolved by one ``imports_loader`` (the call's, else this rule set's, else the graph's), or one ``ExecutionError`` of kind
        ``"import"`` lists every unresolved IRI.

        Args:
            graph: The graph to run the rule set against; omitted, the graph bound at construction (a ``TypeError`` when there
                is neither).
            entailment: An entailment regime IRI (or iterable of them, the same ``ENTAILMENT.*`` vocabulary
                ``StarShaclProcessor``/``StarLayerGraph`` already use), applied to ``graph`` before the rule set runs against it - the
                same "entailment feeds inference" relationship SHACL's own ``sh:entailment``-before-rules already has. ``None`` runs
                against ``graph`` unchanged. Omitted, the regime bound at construction is used, so ``None`` also switches a bound
                regime off for one call.
            ont_graph: An ontology kept apart from the data (a graph or an iterable of triples) that the reasoner reads and the rules do
                not, as for ``StarLayerGraph.query()``. Its own ``owl:imports`` are resolved too.
            engine: ``"hermit"`` or ``"rustdl"``, for OWL-Direct only (a ``ValueError`` otherwise), as for ``query()``.
            timeout: Seconds, for OWL-Direct only; ``None`` is the default (120).
            cache: When the closed copy is made again, as for ``query()``: ``"auto"`` after a write, ``"no-refresh"`` only when none is
                kept, ``"drop"`` keeps none. Only a run with a regime has a copy.
            imports_loader: The one ``imports_loader`` (a ``NamedNode``, and ``kind="rules"`` when it declares ``kind``; it returns rule-set
                text or a ``StarRuleSet`` for an ``IMPORTS``, a graph for an ``owl:imports``; see
                :func:`starlayer.sparql.srl.resolve_imports`); ones already resolved when the rule set was made need none. There is no default
                loader, because reading a document has security implications; without
                one, a rule set that has imports is rejected with
                an ``ExecutionError`` of kind ``"import"``, as is one whose loader returns ``None`` for an import (``error.unresolved``
                lists the IRIs) or raises (wrapped).
            ignore_imports: Load nothing, check nothing: run the rules of this document alone, its ``IMPORTS`` left out and the
                graph's ``owl:imports`` not read.
            schema: A ``starlayer.shacl.StarShaclProcessor`` instance, or a
                bare SHACL shapes graph, to validate the inferred result
                against. A bare shapes graph is wrapped in a throwaway
                ``StarShaclProcessor(shacl_graph=schema)`` first; an already-
                constructed ``StarShaclProcessor`` is used as-is, so its own
                bound ``ont_graph``/``entailment`` are honored too.
                ``None`` (default) skips validation entirely.

        Returns:
            The inferred-triples-only graph (a plain graph object), when
            ``schema`` is omitted - the unchanged, pre-existing return
            shape. When ``schema`` is given, a
            a ``starlayer.shacl.results.CheckedInferenceResult`` instead: a
            ``RulesResult`` (``inferred_graph``) that also has ``validation``,
            the report of the base data together with the inferred triples
            against ``schema`` (``apply_rules()`` itself validates nothing).
        """
        from . import srl_eval

        original_graph = self._graph_for(graph, "infer")
        options = self._effective(dict(entailment=entailment, ont_graph=ont_graph, engine=engine, timeout=timeout, cache=cache,
                                       imports_loader=imports_loader, ignore_imports=ignore_imports))
        rules, base_graph = self._prepare(original_graph, options)

        inferred = srl_eval._srl_infer(base_graph, rules)

        if schema is None:
            return self._with_own_prefixes(self._with_prefixes_of(inferred, original_graph))

        from starlayer.shacl import StarShaclProcessor
        from starlayer.shacl.results import CheckedInferenceResult

        resolved_schema = schema if isinstance(schema, StarShaclProcessor) else StarShaclProcessor(shacl_graph=schema)
        # the evaluation graph (base plus inferred): validating the inferred
        # triples alone reported violations for constraints the base graph satisfies (GitHub issue #96)
        # (an StarLayerGraph with no prefixes of its own, so the report does not carry an old graph's 29 default prefixes)
        from starlayer.shacl.engine.graphs import new_graph

        evaluation = new_graph()
        evaluation.extend(srl_eval._default_quads(base_graph))
        evaluation.extend(srl_eval._default_quads(inferred))
        validation = resolved_schema.validate(data_graph=evaluation)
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
        """Bind this rule set's own ``PREFIX`` declarations on an ``StarLayerGraph`` result (the input graph's prefixes are already
        there); a prefix the input graph binds differently is left as the input has it."""
        for prefix, namespace in self.prefixes.items():
            graph.bind(prefix, str(namespace), override=False)
        return graph

    def _goal_pattern(self, goal: Any, graph: Any) -> TriplePattern:
        """``goal`` (SPARQL text, or a ``TriplePattern``) as a checked ``TriplePattern``; a prefix in text is the graph's, else this
        rule set's."""
        if isinstance(goal, str):
            goal = goal_from_text(goal, self._goal_prefixes(graph))
        return check_goal_pattern(goal)

    def _goal_prefixes(self, graph: Any) -> dict[str, str]:
        """The prefixes a goal is resolved with, and its answer is printed with: this rule set's, then the graph's over them."""
        return {**{str(k): str(v) for k, v in self.prefixes.items()}, **{str(k): str(v) for k, v in dict(getattr(graph, "prefixes", {})).items()}}

    def materialize(
        self,
        graph: Any = None,
        *,
        entailment: Any = _BOUND,
        ont_graph: Any = _BOUND,
        engine: Any = _BOUND,
        timeout: Any = _BOUND,
        cache: Any = _BOUND,
        imports_loader: Any = _BOUND,
        ignore_imports: Any = _BOUND,
    ):
        """Runs this rule set on ``graph`` once and keeps what it derives, as a :class:`~starlayer.sparql.srl.Materialization`.

        Where ``query()`` runs the rules each time, a materialization answers any number of goals from the kept triples
        (``materialization.query(goal)``), and ``materialization.inferred`` is the derived graph, the same as ``infer()``. It does
        not follow changes to ``graph`` or to ``ont_graph``: ``stale`` tells you it has gone out of date and ``refresh()`` runs the rules
        again, on the same closed view of the graph that ``infer()`` uses.

        Args:
            graph: The graph to run the rule set against; omitted, the bound graph (a ``TypeError`` when there is neither).
            entailment, ont_graph, engine, timeout, cache, imports_loader, ignore_imports: As for :meth:`infer`.
        """
        from . import srl_eval

        options = self._effective(dict(entailment=entailment, ont_graph=ont_graph, engine=engine, timeout=timeout, cache=cache,
                                       imports_loader=imports_loader, ignore_imports=ignore_imports))
        return srl_eval.Materialization(self, self._graph_for(graph, "materialize"), **options)

    def query(
        self,
        goal: str,
        graph: Any = None,
        *,
        entailment: Any = _BOUND,
        ont_graph: Any = _BOUND,
        engine: Any = _BOUND,
        timeout: Any = _BOUND,
        cache: Any = _BOUND,
        imports_loader: Any = _BOUND,
        ignore_imports: Any = _BOUND,
    ) -> Any:
        """Runs :meth:`infer` then returns every match of
        ``goal`` against ``graph`` union the inferred triples
        (§4.1's ``Query``).

        Args:
            goal: One triple pattern in SPARQL syntax, such as ``"?who ex:ancestorOf ex:carol"``, to match against the union
                of ``graph`` and the inferred triples. A prefix is the graph's own, else this rule set's. (A ``TriplePattern``
                is accepted too.)
            graph: The graph to run the rule set against; omitted, the bound graph (a ``TypeError`` when there is neither).
            entailment, ont_graph, engine, timeout, cache, imports_loader, ignore_imports: Same meaning as for :meth:`infer`; omitted, the
                bound one. There is no ``schema=`` here - this method returns rows, not a graph, so there is nothing to validate.

        Returns:
            The same kind of ``Result`` as ``StarLayerGraph.query()``. A goal with variables gives a SELECT result: one row per
            distinct match, the columns the goal's variables in order of first appearance, the rows sorted by the N-Triples text of
            their terms (rules derive sets, so this is the one reproducible order). A goal with no variable gives an ASK result,
            true when the triple holds. Terms print with the prefixes the goal was resolved with.

        Raises:
            FormatError: (kind "srl") If ``goal`` text is not exactly one triple pattern, or uses an undeclared prefix.
            TypeError: If a position of a ``TriplePattern`` goal is not an RDF term or variable (nothing is silently matched).
        """
        from . import srl_eval

        source = self._graph_for(graph, "query")
        goal_pattern = self._goal_pattern(goal, source)
        prefixes = self._goal_prefixes(source)
        options = self._effective(dict(entailment=entailment, ont_graph=ont_graph, engine=engine, timeout=timeout, cache=cache,
                                       imports_loader=imports_loader, ignore_imports=ignore_imports))
        rules, base_graph = self._prepare(source, options)

        return srl_eval._srl_query(base_graph, rules, goal_pattern, prefixes)
