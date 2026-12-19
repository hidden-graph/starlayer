"""SPARQL, SPARQL Update and SRL as RDF syntax trees: text to tree, tree to text, and validation of a tree.

Three public functions work on any of the three kinds of text, and find the kind themselves:

- :func:`sparql_to_tree` reads a SPARQL query, a SPARQL Update request or an SRL rule set and writes it as a tree: ``sqe:``
  (``sparql/sqe/vocab.py``) for a query or an update, ``srl:`` (``srl.py``) for a rule set.
- :func:`tree_to_sparql` writes a tree back as text, by the class of its root.
- :func:`validate_sparql_tree` checks a tree against the shapes of its vocabulary and the checks the shapes cannot state.

A rule set is also reachable as a ``StarRuleSet`` object (``srl.StarRuleSet``, ``srl.ruleset_to_text``), which running it needs; those stay in ``srl.py``. To run a rule set that
is held as a tree, write the tree as text with :func:`tree_to_sparql` and parse the text with ``srl.StarRuleSet``.
"""

from __future__ import annotations

from starlayer.help import documented

import re
from typing import TYPE_CHECKING, Any

import pyoxigraph as ox

from starlayer.errors import FormatError

if TYPE_CHECKING:
    from starlayer.shacl.results import ValidationReport

_PROLOGUE = (
    r"(?:\s+|#[^\n]*|(?:PREFIX\s+[^\s:]*:\s*<[^>]*>)|(?:BASE\s*<[^>]*>)|(?:VERSION\s+(?:'[^']*'|\"[^\"]*\")))*"
)
_UPDATE_START = re.compile(r"(?is)\A" + _PROLOGUE + r"(INSERT|DELETE|LOAD|CLEAR|DROP|CREATE|ADD|MOVE|COPY|WITH)\b")
_SRL_START = re.compile(r"(?is)\A" + _PROLOGUE + r"(RULE|DATA|IMPORTS)\b")
# text with a prologue and nothing else (PREFIX / BASE / VERSION lines, comments, blanks, or no text at all): an update request with no operation
_PROLOGUE_ONLY = re.compile(r"(?is)\A" + _PROLOGUE + r"\Z")


@documented(see="06.02")
def sparql_to_tree(text: str, tree_graph: Any = None, root: Any = None, *, base: str | None = None, prefixes: Any = None) -> tuple[Any, Any]:
    """Encode SPARQL query text, SPARQL Update text or SRL rule-set text as RDF.

    The kind of text is found by trying the SPARQL query grammar, then the update grammar (when the text starts, after its prologue,
    with an update keyword, or holds only a prologue), then SRL (when it starts with ``RULE``, ``DATA`` or ``IMPORTS``). A query
    gives an ``sqe:`` tree, an update an ``sqe:UpdateRequest`` tree and a rule set an ``sqe:RuleSet`` tree. Text that no grammar
    reads is reported with the error of the grammar that read furthest into it.

    Any text a grammar understands gives a tree, even one that breaks the shapes (an unbound projected variable, an unbound head
    variable): nothing is validated here, so text with problems can still be loaded and fixed. Call :func:`validate_sparql_tree`
    on the tree to report those problems, and again after editing a tree directly.

    A query may hold IRIs that are not absolute (``<s>`` with no ``BASE``) or other text an RDF term cannot be: the tree
    keeps each as an opaque stand-in IRI (``urn:starlayer:invalid-iri:...``) that :func:`tree_to_sparql` turns back into the
    original text. A store rewrites some literal lexical forms (``"007"^^xsd:integer`` becomes ``"7"``).

    Text that holds only a prologue (``PREFIX``, ``BASE``, ``VERSION``, comments) or nothing at all is an update request with no
    operation: it loads as an empty ``sqe:UpdateRequest``, and :func:`tree_to_sparql` writes back its prologue (or an empty
    string), which loads again as the same empty request.

    Args:
        text: The SPARQL query, SPARQL Update or SRL text to encode.
        tree_graph: The graph to add the tree to: a ``StarGraph`` (pyoxigraph terms), or an rdflib graph (filled with rdflib
            terms; rdflib is then needed). Defaults to a fresh ``StarGraph``. A graph may hold several trees; give each its
            own ``root`` to tell them apart.
        root: The node to use as the root of the tree: any ``NamedNode`` or ``BlankNode``. Defaults to a fresh blank node. An IRI
            makes the tree findable by that identity later.
        base: The base IRI for relative IRIs in the text, whichever kind it is.
        prefixes: A ``StarPrefixSet`` or a mapping of prefix to namespace, as ``StarQuery(prefixes=)`` takes. A prefix the text uses is read from its
            own ``PREFIX`` lines first, then from here, then from ``DEFAULT_PREFIX_SET``; neither is changed or bound. A query or update tree holds
            each prefix taken from here or the defaults as an ``sqe:PrefixDecl``, as if the text had declared it, so ``tree_to_sparql`` writes text
            that parses alone. A rule set tree holds no prefixes (it is written with full IRIs).

    The graph the tree is written into gets the prefixes ``sqe``, ``spexpr`` and ``tree`` (one it already binds under those names is left
    as it is), so that the tree prints with short names.

    Returns:
        A ``(tree_graph, root)`` tuple, the tree not checked against the shapes; with no ``tree_graph`` given, a ``StarGraph``
        and a pyoxigraph ``root``.

    Raises:
        FormatError: (kind ``"sparql"``) For text outside every grammar tried, with ``line`` and ``col``; (kind ``"srl"``) when the
            text starts as a rule set and the SRL grammar read furthest into it.
        ExecutionError: (kind ``"limit"``) The text is nested too deeply for Python's stack.
        TypeError: ``root`` is not an IRI or a blank node, or ``prefixes`` is not a mapping of prefixes to namespaces.
    """
    return _sparql_to_tree(text, tree_graph, root, base, prefixes, False)


def _sparql_to_tree(text: str, tree_graph: Any, root: Any, base: str | None, prefixes: Any, only_used: bool) -> tuple[Any, Any]:
    """The work of :func:`sparql_to_tree`; ``only_used`` drops the ``PREFIX`` lines the text declares and does not use (for the standard form)."""
    from .parse_sparql import ast_to_triples, parse_sparql, parse_sparql_update
    from .prefix_resolution import explicit_map, held_prefixes, parse_with_defaults
    from .srl import _ruleset_to_tree

    given = held_prefixes(prefixes, {})  # checked as StarQuery checks its prefixes; a copy or a read-only view, so nothing is written to the caller's set

    if root is not None:
        from starlayer.shacl.engine.terms import to_engine

        root = to_engine(root)
        if not isinstance(root, (ox.NamedNode, ox.BlankNode)):
            raise TypeError(f"root must be an IRI or a blank node, not {type(root).__name__}")

    ast = None
    ruleset_taken: dict[str, str] = {}
    taken: dict[str, str] = {}  # the namespaces of the prefixes read from the defaults
    declared: dict[str, str] = {}
    used: dict[str, None] = {}
    try:
        ast, taken = parse_with_defaults(parse_sparql, text, base, given, declared=declared, used=used)
    except FormatError as query_error:
        failures = [query_error]
        if _UPDATE_START.match(text) or _PROLOGUE_ONLY.match(text):
            try:
                ast, taken = parse_with_defaults(parse_sparql_update, text, base, given, declared=declared, used=used)
            except FormatError as error:
                failures.append(error)
        elif _SRL_START.match(text):
            from .parse_srl import parse_srl

            try:
                ruleset, ruleset_taken = parse_with_defaults(parse_srl, text, base, given)
            except FormatError as error:
                failures.append(error)
            else:
                prologue = list(ruleset._prologue)
                _declare_taken(prologue, {**ruleset_taken, **explicit_map(given)}, ruleset._text_declared, dict.fromkeys(ruleset._text_used))
                if only_used:
                    _drop_unused_declarations(prologue, dict.fromkeys(ruleset._text_used))
                object.__setattr__(ruleset, "_prologue", tuple(prologue))
                tree, root = _ruleset_to_tree(ruleset, tree_graph, root=root)
                _bind_tree_prefixes(tree)
                return tree, root
        if ast is None:
            raise max(failures, key=lambda e: (e.pos or 0, e is failures[0])) from None  # the grammar that read furthest; a tie is the query's
    prologues = [op.f["prologue"] for op in ast.f["operations"]] if ast.kind == "UpdateRequest" else [ast.f["prologue"]]
    _declare_taken(prologues[0] if prologues else [], {**taken, **explicit_map(given)}, declared, used)  # an update's go on its first operation, in force for all
    if only_used:
        for prologue in prologues:
            _drop_unused_declarations(prologue, used)
    triples, root = ast_to_triples(ast, root)
    from starlayer.graph.core import StarGraph

    tree = StarGraph(prefixes={}) if tree_graph is None else tree_graph
    tree.extend(triples)
    _bind_tree_prefixes(tree)
    return tree, root


def _drop_unused_declarations(prologue: list, used: dict[str, None]) -> None:
    """Remove from ``prologue`` (a list of the parser's prologue entries) the ``PREFIX`` declarations whose name the text does not use."""
    prologue[:] = [entry for entry in prologue if entry[0] != "prefix" or entry[1] in used]


def _declare_taken(prologue: list, namespaces: dict[str, str], declared: dict[str, str], used: dict[str, None]) -> None:
    """Add to ``prologue`` a ``PREFIX`` declaration for each prefix the text used and did not declare itself, from ``namespaces`` (what ``prefixes`` and the
    defaults gave), in order of first use, after the declarations it has."""
    prologue.extend(("prefix", name, namespaces[name]) for name in used if name in namespaces and name not in declared)


def _bind_tree_prefixes(tree: Any) -> None:
    """Bind ``sqe:``, ``spexpr:`` and ``tree:`` on the graph a tree was written into, so that it prints with short names. A prefix the
    graph already has stays as it is."""
    from .vocab import SPEXPR, SQE

    for prefix, namespace in (("sqe", SQE), ("spexpr", SPEXPR), ("tree", "https://github.com/hidden-graph/starlayer/ns/tree#")):
        tree.bind(prefix, namespace, override=False)


def _roots(graph: Any) -> list[Any]:
    """The roots of an engine-term graph: each ``sqe:Query``, ``sqe:UpdateRequest`` and ``sqe:RuleSet`` node."""
    from .sqe.vocab import QUERY, RULE_SET, UPDATE_REQUEST

    rdf_type = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    return sorted({s for cls in (QUERY, UPDATE_REQUEST, RULE_SET) for s in graph.subjects(rdf_type, cls)}, key=str)


@documented(see="06.02")
def tree_to_sparql(tree_graph: Any, root: Any = None) -> str:
    """Write a tree made by :func:`sparql_to_tree` back as text: SPARQL query text, SPARQL Update text or SRL rule-set text by the
    class of ``root`` (``sqe:SelectQuery`` and the other query forms, ``sqe:UpdateRequest``, ``sqe:RuleSet``). A query is written
    with the ``PREFIX`` declarations kept on its root wherever one matches. Run the text with ``StarGraph.query()`` or
    ``update()``.

    Args:
        tree_graph: The graph that holds the tree.
        root: The root node to write. It may be left out only when the graph holds exactly one root (one ``sqe:Query``,
            ``sqe:UpdateRequest`` or ``sqe:RuleSet``).

    Returns:
        The text.

    Raises:
        ValueError: ``root`` is left out and the graph holds more than one root.
        ExecutionError: (kind ``"limit"``) the tree nests too deeply to write within the Python stack; (kind ``"unsupported"``) it
            holds a node, term or operation with no text form.
        FormatError: (kind ``"sparql"``, context ``tree root``) the graph holds no root. (kind ``"rdf"``) an ordered child has no ``tree:ord`` or one that is not a non-negative integer, two children of
            one parent and property share an ordinal, or a named node, literal or variable is a child without its ``tree:Item``
            (``graph/ordinals.py``): the tree has no order to write. (kind ``"srl"``) a part of a rule set tree is missing or is
            not what a rule set needs.
    """
    from .sqe._memtree import as_engine_graph
    from .sqe.to_text import render_sqe_tree
    from .sqe.vocab import RULE_SET
    from .srl import _tree_to_ruleset, ruleset_to_text

    graph, root = as_engine_graph(tree_graph, root)
    if root is None:
        found = _roots(graph)
        if not found:
            raise FormatError(
                "the graph holds no root (no sqe:Query, sqe:UpdateRequest or sqe:RuleSet): nothing to write",
                kind="sparql", context="tree root",
            )
        if len(found) != 1:
            raise ValueError(f"the graph holds {len(found)} roots; pass root= to say which one to write")
        root = found[0]
    if (root, ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), RULE_SET) in graph:
        return ruleset_to_text(_tree_to_ruleset(graph, root))
    return render_sqe_tree(graph, root)


@documented(see="06.02")
def validate_sparql_tree(tree_graph: Any) -> ValidationReport:
    """Validate a tree made by :func:`sparql_to_tree`, or an LLM- or UI-authored one not yet decoded, against the shapes of its
    vocabulary, and run the checks the shapes cannot state.

    One set of shapes (``sqe_shapes.ttl``) covers queries, updates and rule sets, and a graph may hold any of them. When the shapes
    conform, each query and update is written out as text (:func:`tree_to_sparql`) and read back with the library's own parser: the
    text must be in the grammar and agree with its ``VERSION``. Nothing is run, so a query that calls an extension function conforms, and
    an update is never applied; ``check_query`` is the check that also asks Oxigraph, and takes ``custom_functions``. A structurally
    broken tree may not write out, so it is left to the shapes.

    For a rule set the shapes cover the structure and the spec's section 4.2 well-formedness conditions (an unbound head, filter or
    assignment variable, a ``SET`` or aggregation variable that is already bound, and so on; each is an ``sh:Violation`` whose focus
    node is the offending element). Two things shapes cannot say are added when the structure is sound: that the rules can be ordered
    (section 4.4) is an ``sh:Violation`` with the ``sqe:RuleSet`` node as its focus node, and an ``IMPORTS`` entry that is not resolved
    is an ``sh:Warning``, which does not make the report non-conforming.

    Goes through ``starlayer.shacl`` (the native SHACL 1.2 engine): a tree may embed genuine RDF 1.2 content (a triple term).

    Args:
        tree_graph: The tree graph (a ``StarGraph``) to validate.

    Returns:
        The ``ValidationReport`` ``starlayer.shacl.validate()`` gives, with the engine and ordering findings added; it is not
        iterable, so read ``conforms``, ``report_text`` and the rest by name.
    """
    from .sqe.shapes import validate_tree

    return validate_tree(tree_graph)
