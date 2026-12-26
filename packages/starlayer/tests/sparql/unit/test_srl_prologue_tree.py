"""A rule set keeps its ``PREFIX`` and ``BASE`` declarations, in the AST, in its ``sqe:RuleSet`` tree (``sqe:prefixDecl``, ``sqe:base``) and in its text."""

from tests.support.loaders import as_test_loader
import pytest

from starlayer.graph import DEFAULT_PREFIX_SET, StarGraph
from starlayer.sparql import sparql_to_tree, tree_to_sparql, validate_sparql_tree
from starlayer.sparql import srl
from starlayer.sparql.sqe import vocab as v
from starlayer.sparql.srl import StarRuleSet, _ruleset_to_tree, _tree_to_ruleset, ruleset_to_text

EX = "http://example.org/"
OTHER = "http://other.example/"
TEXT = f"PREFIX ex: <{EX}> PREFIX unused: <{OTHER}> RULE ex:r {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}"
PLAIN = f"RULE <{EX}r> {{ ?s <{EX}q> ?o }} WHERE {{ ?s <{EX}p> ?o }}"


@pytest.fixture
def restore_defaults():
    saved = DEFAULT_PREFIX_SET.to_dict()
    try:
        yield
    finally:
        DEFAULT_PREFIX_SET.set_prefixes(saved)


def _decls(ruleset):
    return sorted(entry for entry in ruleset._prologue if entry[0] == "prefix")


def test_the_rule_set_holds_the_declarations_of_its_text():
    assert _decls(StarRuleSet(TEXT)) == [("prefix", "ex", EX), ("prefix", "unused", OTHER)]


def test_the_tree_holds_a_prefix_declaration_node_for_each():
    tree, root = sparql_to_tree(TEXT)
    nodes = list(tree.objects(root, v.PROLOGUE_PREFIX))
    assert len(nodes) == 2
    assert {tree.value(n, v.PREFIX_LABEL).value for n in nodes} == {"ex", "unused"}
    assert validate_sparql_tree(tree).conforms


def test_text_tree_text_gives_the_same_declarations_and_an_equal_rule_set():
    first = StarRuleSet(TEXT)
    tree, root = _ruleset_to_tree(first)
    written = tree_to_sparql(tree, root)
    assert f"PREFIX ex: <{EX}>" in written and "ex:r " in written and "ex:q" in written
    again = StarRuleSet(written)
    assert again == first and _decls(again) == _decls(first)
    decoded = _tree_to_ruleset(tree, root)
    assert decoded == first and _decls(decoded) == _decls(first)
    assert ruleset_to_text(decoded) == written


def test_a_rule_set_with_no_declarations_gives_the_tree_and_text_it_always_did():
    tree, root = sparql_to_tree(PLAIN)
    assert not list(tree.objects(root, v.PROLOGUE_PREFIX)) and tree.value(root, v.PROLOGUE_BASE) is None
    text = tree_to_sparql(tree, root)
    assert "PREFIX" not in text and "BASE" not in text and f"<{EX}r>" in text
    assert ruleset_to_text(StarRuleSet(PLAIN)) == text


def test_base_is_kept():
    rules = StarRuleSet(f"BASE <{EX}> RULE <r> {{ ?s <q> ?o }} WHERE {{ ?s <p> ?o }}")
    tree, root = _ruleset_to_tree(rules)
    assert str(tree.value(root, v.PROLOGUE_BASE).value) == EX
    written = tree_to_sparql(tree, root)
    assert f"BASE <{EX}>" in written and StarRuleSet(written) == rules


def test_prefixes_given_to_sparql_to_tree_are_declared_after_the_texts_own():
    text = f"PREFIX ex: <{EX}> RULE ex:r {{ ?s foaf:q ?o }} WHERE {{ ?s ex:p ?o . ?o bar:z ?z }}"
    tree, root = sparql_to_tree(text, prefixes={"foaf": "http://xmlns.com/foaf/0.1/", "bar": OTHER, "never": OTHER})
    labels = {tree.value(n, v.PREFIX_LABEL).value for n in tree.objects(root, v.PROLOGUE_PREFIX)}
    assert labels == {"ex", "foaf", "bar"}
    written = tree_to_sparql(tree, root)
    assert StarRuleSet(written) == StarRuleSet(text, prefixes={"foaf": "http://xmlns.com/foaf/0.1/", "bar": OTHER})


def test_the_defaults_are_declared_too(restore_defaults):
    DEFAULT_PREFIX_SET.set_prefixes({"ex": EX})
    tree, root = sparql_to_tree("RULE { ?s ex:q ?o } WHERE { ?s ex:p ?o }")
    assert {tree.value(n, v.PREFIX_LABEL).value for n in tree.objects(root, v.PROLOGUE_PREFIX)} == {"ex"}
    assert StarRuleSet(tree_to_sparql(tree, root)).rules == StarRuleSet(f"PREFIX ex: <{EX}> RULE {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}").rules


def test_the_shapes_check_a_rule_sets_declarations():
    tree, root = sparql_to_tree(TEXT)
    tree.add((root, v.PROLOGUE_PREFIX, v.RULE_SET))  # not a sqe:PrefixDecl node
    assert not validate_sparql_tree(tree).conforms


def test_ruleset_to_text_with_a_namespace_manager_adds_the_prefixes_the_rules_use():
    plain = StarRuleSet(PLAIN)
    shown = ruleset_to_text(plain, StarGraph(prefixes={"zz": EX, "unusedhere": OTHER}))
    assert f"PREFIX zz: <{EX}>" in shown and "unusedhere" not in shown and "zz:q" in shown
    assert StarRuleSet(shown) == plain


def test_a_namespace_manager_wins_a_name_the_rule_set_declares():
    rules = StarRuleSet(f"PREFIX ex: <{EX}> RULE {{ ?s ex:q ?o }} WHERE {{ ?s <{OTHER}p> ?o }}")
    shown = ruleset_to_text(rules, {"ex": OTHER})
    assert f"PREFIX ex: <{OTHER}>" in shown and f"PREFIX ex: <{EX}>" not in shown
    assert StarRuleSet(shown).rules == rules.rules


def test_the_text_of_a_decoded_rule_set_parses_back_to_an_equal_one():
    first = StarRuleSet(TEXT)
    decoded = _tree_to_ruleset(*_ruleset_to_tree(first))
    assert StarRuleSet(decoded.source) == first


def test_an_import_does_not_bring_its_declarations_into_the_importing_rule_set():
    imported = f"PREFIX imp: <{OTHER}> RULE imp:r {{ ?s imp:q ?o }} WHERE {{ ?s imp:p ?o }}"
    own = f"PREFIX ex: <{EX}> IMPORTS <{OTHER}doc> RULE ex:r {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}"
    resolved = srl.resolve_imports(StarRuleSet(own), imports_loader=as_test_loader(lambda iri: imported))
    assert [entry[1] for entry in _decls(resolved)] == ["ex"]
    assert len(resolved.rules) == 2
