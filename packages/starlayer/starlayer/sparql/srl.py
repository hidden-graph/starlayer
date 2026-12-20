"""starlayer.sparql.srl

SRL (SPARQL Rules; spec `WD-sparql12-rl-20260919 <https://www.w3.org/TR/sparql12-rl/>`_)
- a Datalog-style rules language built on SPARQL triple patterns and filter
expressions. This module provides SRL text, its tree-RDF encoding (``sqe:RuleSet``; the ordered children of a node, such as a rule's body
or a rule set's rules, are written with the shared ``tree:`` vocabulary: ``tree:ord`` on each child, ``tree:Item`` for a variable or
an IRI, no ``rdf:List``; the argument lists inside an expression are ordinals too, written by the shared ``spexpr:`` encoder),
and SHACL validation of that encoding: parsing SRL text to a ``StarRuleSet``
syntax tree and back, encoding/decoding that syntax tree to/from RDF, and
validating an ``sqe:RuleSet``-encoded ruleset against SHACL shapes.

**Where this sits, and why it's not in ``starontology`` like ``manch:``
is**: SRL rule sets aren't documents describing a vocabulary (what
Manchester's tree edits) - they're inference rules built directly out of
SPARQL triple patterns/filter expressions, run *against* a graph. That's a
SPARQL-adjacent artifact, and it can't cleanly separate from
``starlayer.sparql``'s shared internals the way Manchester's syntax-tree
module could: the term and expression encoder of ``parse_sparql`` is reused
directly below, not reimplemented - moving this module out of
``starlayer.sparql`` would mean forking that machinery.

An expression (``sqe:expr``, the ``SET`` and ``FILTER`` operand) is written by the ``spexpr:`` encoder it shares with ``sqe:``
(``parse_sparql._Encoder``), so the argument and operand lists of an expression (``spexpr:args``, ``other``, ``op``) are ordinals too.

Two public entry points on the ``StarRuleSet`` object (text<->StarRuleSet); the tree is reached as text, through ``starlayer.sparql.sparql_to_tree``
and ``tree_to_sparql``, and to run a rule set from a tree, render the tree to text and parse the text (the tree functions below are
private steps of those two, not an API):

- ``StarRuleSet(text, *, base=None, prefixes=None, entailment=None, data_graph=None)`` - SRL text
  straight to a real ``StarRuleSet`` object, skipping RDF entirely in the result, with the ``entailment`` object of a run bound once
  (any text the grammar accepts gives a rule set; ``StarRuleSet.check()`` reports its problems). It is the only way into the
  rule set from text and stays apart from ``sparql_to_tree`` (which reads SRL text as a tree) because ``StarRuleSet`` is independently useful - ``apply_rules()``/
  ``.query()`` run it directly, with no RDF involved at all. This is
  the one real asymmetry with Manchester: ``manch:``'s ``Document`` object
  never existed before its own syntax-tree-as-RDF module invented it purely
  as a decode artifact; SRL's ``StarRuleSet`` already existed independently.
- ``ruleset_to_text(ruleset, namespace_manager=None) -> str`` - the
  inverse of constructing a ``StarRuleSet``, working on the syntax tree directly.
- Private: ``_ruleset_to_tree(ruleset, graph=None, *, root=None) -> (graph, root)`` writes a ``StarRuleSet`` as ``sqe:RuleSet`` tree-RDF (what
  ``sparql_to_tree`` calls), and ``_tree_to_ruleset(graph, root) -> StarRuleSet`` decodes one (what ``tree_to_sparql`` calls to write the text, and
  what the ordering check of ``validate_sparql_tree`` reads).

The functions that read SRL text as a tree, write a tree as text and validate it are the ones that cover SPARQL and Update too
(``starlayer.sparql``: ``sparql_to_tree``, ``tree_to_sparql``, ``validate_sparql_tree``); this module holds the SRL halves
(the shapes that check a rule-set tree are the ``sqe:`` ones in ``sqe_shapes.ttl``, run by ``validate_sparql_tree``; the ordering check
that shapes cannot say lives here as ``_rule_set_problems``: the decode, the text round trip and the ordering). There is no public ``ontology_graph()``/``shapes_graph()`` here (same
decision ``starontology.manchester`` makes for ``manch:``): the raw graphs are ``starontology.get_ontology_graph("sqe_owl")`` /
``get_ontology_graph("sqe_shacl")``, one pair for queries, updates and rule sets.

Deliberately outside this module's scope, unchanged, living in their own
sibling files:

- ``_srl_ast.py`` (private) - the
  ``StarRuleSet``/``_Rule``/``_Data``/``TriplePattern``/``_FilterElement``/
  ``_AssignmentElement``/``_NegationElement`` dataclasses themselves. Stays
  a separate *file* (not folded in here) because it's already a clean,
  independently-useful module consumed by ``srl_eval.py``/
  ``srl_semantic_checks.py`` too, neither of which needs anything else
  this module provides - but it's no longer directly importable from
  outside the package. Only ``StarRuleSet``/``TriplePattern`` are re-exported
  from here (``srl.StarRuleSet``, etc.) - one real path to those two, not two -
  same "no two paths to the same graphs" reasoning ``validate_sparql_tree()``'s
  own docstring note above already applies to ``ontology_graph()``/
  ``shapes_graph()``. The rest (``_Rule``/``_Data``/``_FilterElement``/
  ``_AssignmentElement``/``_NegationElement``) are private: no public
  function or method requires any of them directly (``TriplePattern`` is
  still re-exported, but ``StarRuleSet.query()`` takes its goal as SPARQL text, so a caller does not need it) - the only way a caller would touch one is by walking
  ``StarRuleSet.rules``/``Rule.head``/``Rule.body``, an inspection/editing
  concern this API doesn't cover yet.
- ``srl_eval.py`` (``StarRuleSet.apply_rules()``/``.query()``, implemented as thin
  delegates to this module's private ``_srl_infer``/``_srl_query``) -
  *running* a ``StarRuleSet`` against a base graph is a separate concern from
  the tree pipeline above, not a missing or oddly-shaped seventh step:
  unlike Manchester's `tree_to_owl()` (a pure function of the
  tree alone, translating between two independently-meaningful RDF forms),
  SRL has only one RDF form (`sqe:RuleSet`) - decoding already produces the
  runnable `StarRuleSet`, and running it inherently needs a second input (the
  base graph) that has nothing to do with this module's own encode/decode/
  validation concerns.
- ``srl_semantic_checks.py`` - the §4.2 well-formedness checks (an unbound head/filter/assignment variable, a ``SET(...)``
  reusing an already-bound variable) as a plain-Python function over the decoded rule set. Running a rule set calls it. The same
  conditions are SHACL shapes in ``sqe_shapes.ttl``, and ``validate_sparql_tree()`` reports those (a result per offending element); the
  two are kept equal by a test, because a SPARQL constraint per element is too slow to run on every ``apply_rules()``.
"""

from __future__ import annotations

from starlayer.graph.prefixes import StarPrefixSet

from typing import TYPE_CHECKING, Any

import pyoxigraph as ox

from starlayer.errors import ExecutionError, FormatError, reraise_unless
from starlayer.graph import ordinals
from starlayer.graph.imports import ImportProblems, call_loader, check_loaded

from . import _oxterms as _T
from . import _srl_ast as srl_ast
from ._oxterms import RDF
from ._srl_ast import (  # noqa: F401 - re-exported, see module docstring
    PlanEdge,
    PlanRule,
    PlanStratum,
    RulePlan,
    StarRuleSet,
    TriplePattern,
)
from .parse_sparql import Node, _Encoder, _Sink
from .sqe import vocab as _V
from .triple_term import TripleTermNode
from .vocab import PY_STR_DATATYPE, SPEXPR, VARIABLE_DATATYPE

if TYPE_CHECKING:
    from starlayer.shacl.results import ValidationReport

# ---------------------------------------------------------------------------
# The rule-set part of the ``sqe:`` vocabulary (``sqe/vocab.py``): the names are the spec's own §4.1 "Component Notation" table where the
# component has one; a triple pattern, FILTER, SET and aggregation are the ``sqe:`` classes of the same constructs in a query.
# ---------------------------------------------------------------------------

_RULE_SET = _V.RULE_SET
_RULE = _V.RULE
_DATA_BLOCK = _V.DATA_BLOCK
_TRIPLE_PATTERN = _V.TRIPLE_PATTERN
_FILTER_ELEMENT = _V.FILTER
_NEGATION_ELEMENT = _V.NEGATION_ELEMENT
_ASSIGNMENT_ELEMENT = _V.BIND
_GROUP_ELEMENT = _V.GROUP_ELEMENT
_AGGREGATION = _V.ALIAS  # ?n := COUNT|MIN|MAX|SUM(...): an sqe:Alias holding the aggregate, as in a SELECT projection

_TRIPLE_SUBJECT = _V.TRIPLE_PATTERN_SUBJECT
_TRIPLE_PREDICATE = _V.TRIPLE_PATTERN_PREDICATE
_TRIPLE_OBJECT = _V.TRIPLE_PATTERN_OBJECT

_RULES = _V.RULES
_DATA = _V.RULE_DATA
_IMPORTS = _V.IMPORTS
_HEAD = _V.HEAD
_BODY = _V.BODY
_INNER = _V.INNER
_TRIPLES = _V.DATA_TRIPLES
_RULE_EVALGROUND_FLAG = _V.RULE_EVALGROUND
_RULE_ID = _V.RULE_ID
_EXPR = _V.EXPR
_VAR = _V.BIND_VAR
_NEGATION_EVALGROUND_FLAG = _V.NEGATION_EVALGROUND
_GROUP_KEYS = _V.GROUP_KEYS
_GROUP_PATTERN = _V.GROUP_PATTERN
_GROUP_AGGREGATIONS = _V.GROUP_AGGREGATIONS
_AGGREGATE_FUNCTIONS = ("COUNT", "MIN", "MAX", "SUM")


def _check_stratification(ruleset: srl_ast.StarRuleSet) -> None:
    """Raise an ``ExecutionError`` (kind ``"rule"``) if the rules of ``ruleset`` cannot be ordered."""
    from .srl_eval import _stratify

    _stratify(ruleset)


# ---------------------------------------------------------------------------
# StarRuleSet -> sqe:RuleSet tree-RDF. Every term/expression leaf is written as the sqe: / spexpr: encoder writes it
# (``parse_sparql._Encoder``); this only has bespoke logic for the rule-set container shapes.
# ---------------------------------------------------------------------------


def _ruleset_to_tree(ruleset: srl_ast.StarRuleSet, graph: Any = None, *, root: Any = None) -> tuple[Any, Any]:
    """Encode ``ruleset`` as ``sqe:RuleSet`` tree-RDF.

    Useful on its own (not just inside ``sparql_to_tree``) for a ``StarRuleSet`` built or edited programmatically - rules
    combined, a filter rewritten - that now needs to go back into RDF, e.g. for storage or SHACL validation, without
    round-tripping through text.

    Args:
        ruleset: The StarRuleSet to encode.
        graph: The ``StarGraph`` to add the encoding to; a fresh one if not given.
        root: The node to use as the rule set's root (an IRI or blank node), a fresh blank node when not given.

    Returns:
        A ``(graph, root)`` tuple, ``root`` the ``sqe:RuleSet``-typed node .
    """
    sink = _Sink()
    root = _Writer(sink).ruleset(ruleset, root)
    if graph is None:
        from starlayer.graph.core import StarGraph

        graph = StarGraph(prefixes={})
    graph.extend(list(sink))
    return graph, root


class _Writer:
    """The ``sqe:`` tree of a rule set, as triples of pyoxigraph terms."""

    def __init__(self, sink: _Sink) -> None:
        self.g = sink
        self.enc = _Encoder(sink)

    def node(self, value):
        """One leaf of the tree: a term, a triple term, an expression, or a flag."""
        if isinstance(value, bool):
            return _T.boolean(value)
        return self.enc.term(value)

    def ruleset(self, ruleset: srl_ast.StarRuleSet, root=None):
        g = self.g
        root = ox.BlankNode() if root is None else root
        g.add((root, RDF.type, _RULE_SET))
        self.sequence(root, _RULES, [self.rule(r) for r in ruleset.rules])
        self.sequence(root, _DATA, [self.data(d) for d in ruleset.data])
        self.sequence(root, _IMPORTS, list(ruleset.imports))
        self.enc.prologue(root, ruleset._prologue)
        return root

    def sequence(self, parent, prop, members) -> None:
        """The ordered children of ``parent`` for ``prop``: each fresh blank node carries ``tree:ord`` itself, an IRI or a variable sits in a
        ``tree:Item``."""
        ordinals.write_ordered(self.g, parent, prop, members)

    def triple(self, triple: srl_ast.TriplePattern):
        g, node = self.g, ox.BlankNode()
        g.add((node, RDF.type, _TRIPLE_PATTERN))
        g.add((node, _TRIPLE_SUBJECT, self.node(triple.subject)))
        g.add((node, _TRIPLE_PREDICATE, self.node(triple.predicate)))
        g.add((node, _TRIPLE_OBJECT, self.node(triple.object)))
        return node

    def body_element(self, element: srl_ast.BodyElement):
        g = self.g
        if isinstance(element, srl_ast.TriplePattern):
            return self.triple(element)
        node = ox.BlankNode()
        if isinstance(element, srl_ast._FilterElement):
            g.add((node, RDF.type, _FILTER_ELEMENT))
            g.add((node, _EXPR, self.node(element.expr)))
        elif isinstance(element, srl_ast._AssignmentElement):
            g.add((node, RDF.type, _ASSIGNMENT_ELEMENT))
            g.add((node, _VAR, self.node(element.var)))
            g.add((node, _EXPR, self.node(element.expr)))
        elif isinstance(element, srl_ast._NegationElement):
            g.add((node, RDF.type, _NEGATION_ELEMENT))
            self.sequence(node, _INNER, [self.body_element(e) for e in element.inner])
            g.add((node, _NEGATION_EVALGROUND_FLAG, self.node(element.evalground)))
        elif isinstance(element, srl_ast._GroupElement):
            g.add((node, RDF.type, _GROUP_ELEMENT))
            self.sequence(node, _GROUP_KEYS, [self.node(k) for k in element.keys])
            self.sequence(node, _GROUP_PATTERN, [self.body_element(e) for e in element.pattern])
            self.sequence(node, _GROUP_AGGREGATIONS, [self.aggregation(a) for a in element.aggregations])
        else:  # pragma: no cover
            raise FormatError(f"not a rule body element: {element!r}", kind="srl", context="rule body element")
        return node

    def aggregation(self, agg: srl_ast._Aggregation):
        """``?n := COUNT|MIN|MAX|SUM(...)`` as an ``sqe:Alias`` whose expression is the ``spexpr:`` aggregate (COUNT(*) holds the string ``*``)."""
        fields: dict[str, Any] = {"expr": "*" if agg.argument is None else agg.argument}
        if agg.distinct:
            fields["distinct"] = True
        return self.enc.alias(Node(agg.function, **fields), agg.var)

    def rule(self, rule: srl_ast._Rule):
        g, node = self.g, ox.BlankNode()
        g.add((node, RDF.type, _RULE))
        self.sequence(node, _HEAD, [self.triple(t) for t in rule.head])
        self.sequence(node, _BODY, [self.body_element(e) for e in rule.body])
        g.add((node, _RULE_EVALGROUND_FLAG, self.node(rule.evalground)))
        if rule.id is not None:
            g.add((node, _RULE_ID, rule.id))
        return node

    def data(self, data: srl_ast._Data):
        g, node = self.g, ox.BlankNode()
        g.add((node, RDF.type, _DATA_BLOCK))
        self.sequence(node, _TRIPLES, [self.triple(t) for t in data.triples])
        return node


# ---------------------------------------------------------------------------
# sqe:RuleSet tree-RDF -> StarRuleSet - the inverse, same "bespoke containers, delegate leaves" split.
# ---------------------------------------------------------------------------

def _tree_error(message: str) -> FormatError:
    """The error for a rule-set tree that is not a usable rule set (a missing part, an unknown element, a loop)."""
    return FormatError(message, kind="srl", why=message, context="srl: tree")


def _children(graph, node, prop) -> list:
    """The ordered children of ``node`` for ``prop`` (``graph/ordinals.py``); none is an empty list. A tie, a missing or non-integer
    ordinal is a ``FormatError`` (kind ``"rdf"``) and is not turned into kind ``"srl"``: the tree has no order to decode."""
    return ordinals.ordered_items(graph, node, prop)


def _decode_expr(node, graph):
    """An expression leaf: a term as it is, an ``spexpr:`` node as the parser's tree of the text the node renders to."""
    from .parse_sparql import _Parser, _syntax_error
    from .parse_srl import _convert
    from .sqe.expr_text import expr_text

    if node is None:
        return None
    if isinstance(node, ox.BlankNode) and (node, RDF.type, None) in graph:
        text = expr_text(node, graph, {})
        try:
            parser = _Parser(text, None)
            expr = parser.expression()
            if parser.peek().kind != "EOF":
                raise _syntax_error("trailing text after the expression")
        except FormatError as exc:
            raise _tree_error(f"srl: cannot read the expression {text!r}: {exc}") from exc
        return _convert(expr)
    return _decode_term(node, graph)


def _decode_term(node, graph):
    from .sqe.vocab import (
        TRIPLE_PATTERN_OBJECT,
        TRIPLE_PATTERN_PREDICATE,
        TRIPLE_PATTERN_SUBJECT,
        TRIPLE_TERM,
    )

    if node is None:
        return None
    if isinstance(node, ox.Literal):
        if node.datatype == VARIABLE_DATATYPE:
            return ox.Variable(node.value)
        if node.datatype == PY_STR_DATATYPE:
            return node.value
        return node
    if isinstance(node, ox.BlankNode) and (node, RDF.type, TRIPLE_TERM) in graph:
        parts = {
            name: _decode_term(graph.value(node, predicate), graph)
            for name, predicate in (
                ("subject", TRIPLE_PATTERN_SUBJECT),
                ("predicate", TRIPLE_PATTERN_PREDICATE),
                ("object", TRIPLE_PATTERN_OBJECT),
            )
        }
        return TripleTermNode("TripleTerm", **parts).validate()
    return node


def _decode_triple(node, graph) -> srl_ast.TriplePattern:
    return srl_ast.TriplePattern(
        subject=_decode_term(graph.value(node, _TRIPLE_SUBJECT), graph),
        predicate=_decode_term(graph.value(node, _TRIPLE_PREDICATE), graph),
        object=_decode_term(graph.value(node, _TRIPLE_OBJECT), graph),
    )


def _is_true(node) -> bool:
    return isinstance(node, ox.Literal) and node.value in ("true", "1")


def _decode_body_element(node, graph, path: tuple = ()) -> srl_ast.BodyElement:
    """``path`` is the elements being decoded above ``node``: an element that holds itself (a loop through the ordered children) cannot be decoded."""
    if node in path:
        raise _tree_error(f"srl: the rule body element {node!r} contains itself")
    path = (*path, node)
    t = graph.value(node, RDF.type)
    if t == _TRIPLE_PATTERN:
        return _decode_triple(node, graph)
    if t == _FILTER_ELEMENT:
        return srl_ast._FilterElement(expr=_decode_expr(graph.value(node, _EXPR), graph))
    if t == _ASSIGNMENT_ELEMENT:
        return srl_ast._AssignmentElement(
            var=_decode_term(graph.value(node, _VAR), graph),
            expr=_decode_expr(graph.value(node, _EXPR), graph),
        )
    if t == _NEGATION_ELEMENT:
        inner = [_decode_body_element(n, graph, path) for n in _children(graph, node, _INNER)]
        return srl_ast._NegationElement(inner=inner, evalground=_is_true(graph.value(node, _NEGATION_EVALGROUND_FLAG)))
    if t == _GROUP_ELEMENT:
        return srl_ast._GroupElement(
            keys=[_decode_term(n, graph) for n in _children(graph, node, _GROUP_KEYS)],
            pattern=[_decode_body_element(n, graph, path) for n in _children(graph, node, _GROUP_PATTERN)],
            aggregations=[_decode_aggregation(n, graph) for n in _children(graph, node, _GROUP_AGGREGATIONS)],
        )
    raise _tree_error(f"unrecognized rule body element node {node!r} (rdf:type {t!r})")


def _decode_aggregation(node, graph) -> srl_ast._Aggregation:
    aggregate = graph.value(node, _EXPR)
    kind = graph.value(aggregate, RDF.type) if aggregate is not None else None
    namespace = SPEXPR.COUNT.value[: -len("COUNT")]
    function = kind.value[len(namespace):] if isinstance(kind, ox.NamedNode) and kind.value.startswith(namespace) else None
    if function not in _AGGREGATE_FUNCTIONS:
        raise _tree_error(f"aggregation node {node!r} has no aggregation function COUNT, MIN, MAX or SUM")
    operand = graph.value(aggregate, SPEXPR["expr"])
    star = isinstance(operand, ox.Literal) and operand.datatype == PY_STR_DATATYPE and operand.value == "*"
    return srl_ast._Aggregation(
        var=_decode_term(graph.value(node, _VAR), graph),
        function=function,
        argument=None if operand is None or star else _decode_term(operand, graph),
        distinct=_is_true(graph.value(aggregate, SPEXPR["distinct"])),
    )


def _decode_rule(node, graph) -> srl_ast._Rule:
    head = [_decode_triple(n, graph) for n in _children(graph, node, _HEAD)]
    body = [_decode_body_element(n, graph) for n in _children(graph, node, _BODY)]
    evalground = _is_true(graph.value(node, _RULE_EVALGROUND_FLAG))
    return srl_ast._Rule(head=head, body=body, evalground=evalground, id=graph.value(node, _RULE_ID))


def _decode_data(node, graph) -> srl_ast._Data:
    return srl_ast._Data(triples=[_decode_triple(n, graph) for n in _children(graph, node, _TRIPLES)])


def _tree_to_ruleset(graph: Any, root) -> srl_ast.StarRuleSet:
    """Decode the ``sqe:RuleSet`` node ``root`` in ``graph`` (as returned by
    ``sparql_to_tree``/``_ruleset_to_tree``, or an LLM-authored ``sqe:`` rule-set graph
    not yet decoded) back into a real ``srl_ast.StarRuleSet``.

    Raises:
        FormatError: (kind ``"srl"``) A part of the tree is missing or is not what the rule set needs (a damaged or hand-edited tree).
        FormatError: (kind ``"rdf"``) The order of some children is not defined: two children of one parent and property with the same
            ``tree:ord``, or a child with a missing, repeated, negative or non-integer ordinal.
    """
    from .sqe._memtree import as_engine_graph

    graph, root = as_engine_graph(graph, root)
    try:
        rules = [_decode_rule(n, graph) for n in _children(graph, root, _RULES)]
        data = [_decode_data(n, graph) for n in _children(graph, root, _DATA)]
        imports = _children(graph, root, _IMPORTS)
        prologue = _decode_prologue(graph, root)
    except FormatError as exc:
        if exc.kind == "rdf" and exc.context == "triple term":  # a triple term the tree holds in a position it cannot have: a damaged tree
            raise _tree_error(f"srl: the tree cannot be read as a rule set: {exc}") from exc
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        # a damaged tree (a missing part, a triple term that is not one) is the one error
        # a caller reading hand-edited trees catches
        raise _tree_error(f"srl: the tree cannot be read as a rule set: {exc}") from exc
    declared = {label: namespace for kind, label, namespace in prologue if kind == "prefix"}
    return srl_ast.StarRuleSet._of(rules, data, imports, prefixes=declared, prologue=prologue)


def _decode_prologue(graph, root) -> tuple:
    """The ``PREFIX`` declarations (sorted by label, as the tree holds them with no order) and the ``BASE`` of a rule-set node, as the parser's prologue entries."""
    entries = []
    for node in graph.objects(root, _V.PROLOGUE_PREFIX):
        entries.append(("prefix", graph.value(node, _V.PREFIX_LABEL).value, _T.iri_text(graph.value(node, _V.PREFIX_NAMESPACE))))
    entries.sort(key=lambda entry: (entry[1], entry[2]))
    base = graph.value(root, _V.PROLOGUE_BASE)
    if base is not None:
        entries.append(("base", _T.iri_text(base), _T.iri_text(base)))
    return tuple(entries)


# ---------------------------------------------------------------------------
# StarRuleSet -> SRL text - the inverse of StarRuleSet, working directly on the dataclass tree, no RDF involved.
# ---------------------------------------------------------------------------

def ruleset_to_text(ruleset: srl_ast.StarRuleSet, namespace_manager: Any = None) -> str:
    """Render ``ruleset`` back into SRL text: the ``PREFIX`` and ``BASE`` declarations it holds, then ``IMPORTS``/``DATA`` blocks, then each
    ``RULE``, in the order they appear on the dataclass tree. Names are written as prefixed names wherever one of the rule set's declarations matches.

    A rule set keeps the declarations of the text it was parsed from (and those ``sparql_to_tree(prefixes=)`` or the default prefixes supplied for
    prefixes the text used), also through its ``sqe:RuleSet`` tree; one with none is written with full IRIs and no header.

    Args:
        ruleset: The StarRuleSet to render.
        namespace_manager: If given (a prefix -> namespace ``dict`` or a ``StarGraph`` (its ``prefixes``)), its prefixes are added to the rule set's
            own and win a name both bind. A prefix of it that the rules use also gets a ``PREFIX`` line, so the text parses alone.

    Returns:
        The rendered SRL text.
    """
    own = {label: namespace for kind, label, namespace in ruleset._prologue if kind == "prefix"}
    extra = _prefixes_of(namespace_manager)
    prefixes = {**own, **extra}
    lines = [f"IMPORTS {_term_text(iri_, prefixes)}" for iri_ in ruleset.imports]
    lines += [_data_text(block, prefixes) for block in ruleset.data]
    lines += [_rule_text(rule, prefixes) for rule in ruleset.rules]
    body = "\n".join(lines)
    if extra:
        from .prefix_resolution import scanned_used_prefixes

        used = scanned_used_prefixes(body)
        declared = {name: prefixes[name] for name in prefixes if name in own or (name in extra and name in used)}
    else:
        declared = {name: prefixes[name] for name in own}
    from starlayer.graph.prefixes import prefix_header

    header = prefix_header(declared, sort=True)
    bases = [entry for entry in ruleset._prologue if entry[0] == "base"]
    if bases:
        header += f"BASE <{bases[-1][2]}>\n"
    return header + body


def _prefixes_of(source) -> dict[str, str]:
    """``source`` as a prefix -> namespace dict: a dict, a ``StarGraph`` (its ``prefixes``) or anything with
    ``namespaces()`` (an rdflib ``NamespaceManager``); ``None`` is no prefixes."""
    return StarPrefixSet.of_graphs(source).to_dict()


def _term_text(term, prefixes: dict) -> str:
    from .sqe.expr_text import expr_text

    if isinstance(term, ox.Variable):
        return "?" + term.value
    if isinstance(term, (ox.NamedNode, ox.Literal)):
        return expr_text(term, None, prefixes)
    if isinstance(term, ox.BlankNode):
        return "_:" + _T.bnode_label(term)
    if isinstance(term, TripleTermNode):
        s, p, o = (_term_text(term.get(part), prefixes) for part in ("subject", "predicate", "object"))
        return f"<<( {s} {p} {o} )>>"
    raise ExecutionError(f"starlayer.sparql.srl: no text rendering for term {term!r}", kind="unsupported", context="srl: text rendering")


def _triple_text(triple: srl_ast.TriplePattern, prefixes: dict) -> str:
    return f"{_term_text(triple.subject, prefixes)} {_term_text(triple.predicate, prefixes)} {_term_text(triple.object, prefixes)} ."


def _block_text(triples: list[srl_ast.TriplePattern], prefixes: dict) -> str:
    return " ".join(_triple_text(t, prefixes) for t in triples)


def _expr_text(expr, prefixes: dict) -> str:
    """An expression as SPARQL text, rendered by ``sqe:``'s renderer from the same tree the encoder builds."""
    from .expr_text import render_expression

    return render_expression(expr, prefixes)


def _body_element_text(element: srl_ast.BodyElement, prefixes: dict) -> str:
    if isinstance(element, srl_ast.TriplePattern):
        return _triple_text(element, prefixes)
    if isinstance(element, srl_ast._FilterElement):
        return f"FILTER({_expr_text(element.expr, prefixes)})"
    if isinstance(element, srl_ast._AssignmentElement):
        return f"SET ({_term_text(element.var, prefixes)} := {_expr_text(element.expr, prefixes)})"
    if isinstance(element, srl_ast._NegationElement):
        inner = " ".join(_body_element_text(e, prefixes) for e in element.inner)
        ground = "" if element.evalground else "GROUND "
        return f"NOT {ground}{{ {inner} }}"
    if isinstance(element, srl_ast._GroupElement):
        keys = "BY " + " ".join(_term_text(k, prefixes) for k in element.keys) + " " if element.keys else ""
        inner = " ".join(_body_element_text(e, prefixes) for e in element.pattern)
        aggregations = ", ".join(_aggregation_text(a, prefixes) for a in element.aggregations)
        return f"GROUP {keys}{{ {inner} }} [ {aggregations} ]" if aggregations else f"GROUP {keys}{{ {inner} }} []"
    raise FormatError(f"not a rule body element: {element!r}", kind="srl", context="rule body element")


def _aggregation_text(agg: srl_ast._Aggregation, prefixes: dict) -> str:
    argument = "*" if agg.argument is None else _term_text(agg.argument, prefixes)
    distinct = "DISTINCT " if agg.distinct else ""
    return f"{_term_text(agg.var, prefixes)} := {agg.function}({distinct}{argument})"


def _data_text(data: srl_ast._Data, prefixes: dict) -> str:
    return f"DATA {{ {_block_text(data.triples, prefixes)} }}"


def _rule_text(rule: srl_ast._Rule, prefixes: dict) -> str:
    rule_id = f"{_term_text(rule.id, prefixes)} " if rule.id is not None else ""
    head = _block_text(rule.head, prefixes)
    body = " ".join(_body_element_text(e, prefixes) for e in rule.body)
    ground = "" if rule.evalground else "GROUND "
    return f"RULE {rule_id}{{ {head} }} WHERE {ground}{{ {body} }}"


# ---------------------------------------------------------------------------
# IMPORTS (§3.7, §4.5, Appendix B)
# ---------------------------------------------------------------------------


def _rename_blank_nodes(term, mapping: dict):
    if isinstance(term, ox.BlankNode):
        return mapping.setdefault(term, ox.BlankNode())
    if isinstance(term, TripleTermNode):
        parts = {k: _rename_blank_nodes(term.get(k), mapping) for k in ("subject", "predicate", "object")}
        return TripleTermNode("TripleTerm", **parts)
    return term


def resolve_imports(ruleset: srl_ast.StarRuleSet, imports_loader=None, *, location: str | None = None, ignore_imports: bool = False) -> srl_ast.StarRuleSet:
    """Return the *resolved* rule set (§4.5): ``ruleset`` with every ``IMPORTS``
    document read, recursively, and its rules and ``DATA`` merged in. The result
    has no imports left. ``ruleset`` itself is not changed.

    Every import must be resolved or the call raises, as for ``owl:imports`` (``starlayer.graph.imports``): an import is satisfied when
    the loader produced a rule set for its IRI. Reading a document from the web has security implications, so nothing is read
    unless the caller supplies ``imports_loader`` - there is no default; with none (or a loader that returns ``None`` for an import) the rule
    set cannot be resolved and the call raises. The loader decides where documents come from: a directory, a verified copy, a dictionary.

    Each document is imported only once (§3.7), so a diamond or a cycle among the
    imports does not repeat or loop. The merge follows Appendix B: the importing rule
    set's rules come first, then each import's, in order; ``DATA`` blocks are
    combined as an RDF merge, so a blank node in an imported document stays distinct
    from a same-labelled blank node in another document.

    Args:
        ruleset: The rule set whose imports are resolved.
        imports_loader: The one ``imports_loader`` of ``starlayer.graph.imports``: called with the import IRI as a ``NamedNode``, and with
            ``kind="rules"`` when it declares a ``kind`` parameter. It returns the document's SRL text (parsed with ``base=iri``) or an
            already parsed ``StarRuleSet``; ``None`` says it has none (the import is then unresolved), anything else is an
            ``ExecutionError`` kind ``"import"``. It may raise to say the document cannot be read (wrapped, see below).
        location: The IRI ``ruleset`` was read from, if any. It counts as already
            imported, so a document that imports itself is not read again.
        ignore_imports: Load nothing and check nothing: ``ruleset`` is returned as it is, imports and all.

    Returns:
        A new ``StarRuleSet`` with ``imports == []`` (``ruleset`` itself with ``ignore_imports=True``).

    Raises:
        ExecutionError: (kind ``"import"``) If an import is not resolved (no loader, or it returned ``None``; the IRIs are
            ``error.unresolved``), or if the loader raises (the exception is ``__cause__``).
        FormatError: (kind ``"srl"``) If the loader returns text that is not a valid rule set.
        ExecutionError: (kind ``"rule"``) If the rules of the combined rule set cannot be ordered.
    """
    return _resolve_imports(ruleset, imports_loader, location=location, check=True, ignore_imports=ignore_imports)


def _resolve_imports(ruleset: srl_ast.StarRuleSet, imports_loader, *, location: str | None, check: bool, ignore_imports: bool = False,
                     collect: ImportProblems | None = None) -> srl_ast.StarRuleSet:
    """``resolve_imports``; ``check=False`` leaves the stratification of the combined rule set unchecked (``StarRuleSet`` does not check it).
    The adapter of the rule set's ``IMPORTS`` on the shared resolver (``starlayer.graph.imports``: its loader contract, its error): with ``collect``
    the unresolved ones are gathered there (the rule set is then returned as far as it was resolved, unchecked) for a caller that raises once for
    every kind of import."""
    if ignore_imports or not ruleset.imports:
        return ruleset
    visited: set[str] = {str(location)} if location else set()
    unresolved: list = []

    def _merge(rs: srl_ast.StarRuleSet, renamed: bool) -> tuple[list, list]:
        rules = list(rs.rules)
        if renamed:
            mapping: dict = {}
            data = [
                srl_ast._Data(
                    triples=[
                        srl_ast.TriplePattern(
                            _rename_blank_nodes(t.subject, mapping),
                            t.predicate,
                            _rename_blank_nodes(t.object, mapping),
                        )
                        for t in block.triples
                    ]
                )
                for block in rs.data
            ]
        else:
            data = list(rs.data)
        for import_iri in rs.imports:
            if _T.iri_text(import_iri) in visited:
                continue
            visited.add(_T.iri_text(import_iri))
            if imports_loader is None:
                unresolved.append(import_iri)
                continue
            try:
                loaded = call_loader(imports_loader, import_iri, "rules")
            except Exception as exc:
                reason = "not found" if isinstance(exc, KeyError) else f"{type(exc).__name__}: {exc}"
                message = f"SRL: cannot read the import <{import_iri.value}>: {reason}"
                raise ExecutionError(message, kind="import", context=f"IMPORTS <{import_iri.value}>", unresolved=(import_iri,)) from exc
            if check_loaded(loaded, import_iri, "rules") is None:
                unresolved.append(import_iri)
                continue
            if isinstance(loaded, str):
                try:
                    # strictly: an imported document knows no graph, so a prefix it does not declare is an error here
                    from .parse_srl import parse_srl

                    loaded = parse_srl(loaded, _T.iri_text(import_iri))
                except FormatError as exc:
                    message = f"SRL: the import <{import_iri.value}> is not a valid rule set: {exc}"
                    raise FormatError(message, kind="srl", why=message, context=f"IMPORTS <{import_iri.value}>") from exc
            sub_rules, sub_data = _merge(loaded, renamed=True)
            rules += sub_rules
            data += sub_data
        return rules, data

    rules, data = _merge(ruleset, renamed=False)
    if unresolved:
        error = unresolved_imports_error(tuple(unresolved), "no imports_loader was given" if imports_loader is None else "imports_loader returned no rule set for it")
        if collect is None:
            raise error
        collect.add(error)
    resolved = ruleset._copy(rules=rules, data=data, imports=[])
    if check and not unresolved:
        _check_stratification(resolved)  # now the whole rule set: an import can add a dependency the text alone does not have
    return resolved


def unresolved_imports_error(iris: tuple, why: str) -> ExecutionError:
    """The ``ExecutionError`` (kind ``"import"``, ``unresolved`` the IRIs) for ``IMPORTS`` of a rule set that are not resolved."""
    names = ", ".join(f"<{i.value}>" for i in iris)
    return ExecutionError(
        f"SRL: IMPORTS {names} {'is' if len(iris) == 1 else 'are'} not resolved: {why}. Pass entailment=StarEntailment(imports_loader=...) "
        "(to StarRuleSet(), apply_rules(), query(), plan() or materialize()) with a loader that returns each document's rule set, "
        "resolve them once with srl.resolve_imports(ruleset, imports_loader=...), or set ignore_imports=True to run the rules of the document alone.",
        kind="import", context=f"IMPORTS {names}", unresolved=iris,
    )


# ---------------------------------------------------------------------------
# What the shapes cannot say about a rule set. The shapes themselves are the ``sqe:`` ones (``sqe/shapes.py``: ``validate_tree``).
# ---------------------------------------------------------------------------

def _rule_set_problems(tree_graph: Any) -> list[tuple[Any, str]]:
    """``(sqe:RuleSet node, message)`` for each rule set of a structurally sound tree that its own text shows to be wrong: it cannot be
    decoded, the text it renders to is not SRL, or its rules cannot be ordered (§4.4). Nothing here is part of the shapes."""
    from .parse_srl import parse_srl
    from .srl_eval import _stratify

    problems: list[tuple[Any, str]] = []
    for root in sorted(tree_graph.subjects(RDF.type, _RULE_SET), key=str):
        try:
            ruleset = _tree_to_ruleset(tree_graph, root)
        except FormatError as error:
            problems.append((root, f"The rule set cannot be read from its tree: {' '.join(str(error).split())}"))
            continue
        try:
            parse_srl(ruleset_to_text(ruleset), None)
        except FormatError as error:
            problems.append((root, f"The rendered text is not SRL: {' '.join(str(error).split())}"))
            continue
        try:
            _stratify(ruleset)
        except ExecutionError as error:
            reraise_unless(error, "rule")
            problems.append((root, str(error)))
    return problems


def __getattr__(name: str) -> Any:
    """``srl.Materialization``, the result of ``StarRuleSet.materialize()``; ``srl_eval`` imports this module, so it is reached lazily."""
    if name == "Materialization":
        from .srl_eval import Materialization

        return Materialization
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
