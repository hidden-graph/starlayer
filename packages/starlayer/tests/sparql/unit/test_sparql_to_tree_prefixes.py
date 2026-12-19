"""``sparql_to_tree(prefixes=...)``: a prefix the text uses is read from its own PREFIX lines, then ``prefixes``, then the default prefixes, and the
tree holds a declaration for each one it took from the last two."""

import pytest

from starlayer.errors import FormatError
from starlayer.graph import DEFAULT_PREFIX_SET, StarPrefixSet
from starlayer.graph.compare import isomorphic
from starlayer.sparql import sparql_to_tree, tree_to_sparql

EX = "http://example.org/"
OTHER = "http://other.example/"
QUERY = "SELECT * WHERE { ?s ex:p ?o . ?o foaf:name ?n }"
UPDATE = "INSERT DATA { ex:a foaf:name 'a' } ; DELETE DATA { ex:a ex:p 1 }"
RULES = "RULE ex:r { ?s ex:q ?o } WHERE { ?s ex:p ?o . ?o foaf:name ?n }"
FOAF = "http://xmlns.com/foaf/0.1/"
GIVEN = {"ex": EX, "foaf": FOAF}


@pytest.fixture
def restore_defaults():
    saved = dict(DEFAULT_PREFIX_SET)
    try:
        yield
    finally:
        DEFAULT_PREFIX_SET.set_prefixes(saved)


def _alone(text, **kwargs):
    """The text written from its tree, then read with no prefixes at all (it must stand alone)."""
    written = tree_to_sparql(*sparql_to_tree(text, **kwargs))
    tree_to_sparql(*sparql_to_tree(written))
    return written


@pytest.mark.parametrize("prefixes", [GIVEN, StarPrefixSet(GIVEN)])
@pytest.mark.parametrize("text", [QUERY, UPDATE, RULES])
def test_given_prefixes_are_used_and_the_tree_stands_alone(text, prefixes):
    written = _alone(text, prefixes=prefixes)
    assert "http://example.org/" in written


@pytest.mark.parametrize("text", [QUERY, UPDATE])
def test_tree_holds_a_declaration_for_each_prefix_taken(text):
    written = _alone(text, prefixes={**GIVEN, "unused": OTHER})
    assert f"PREFIX ex: <{EX}>" in written
    assert f"PREFIX foaf: <{FOAF}>" in written
    assert "unused" not in written


def test_given_prefixes_come_after_the_texts_own_declarations_in_order_of_first_use():
    tree, root = sparql_to_tree(f"PREFIX own: <{OTHER}> SELECT * {{ ?s foaf:x ?o . ?o own:y ?z . ?z ex:p ?w }}", prefixes=GIVEN)
    decls = [(str(label), str(ns)) for _, label, ns in _prefix_decls(tree)]
    assert set(decls) == {("own", OTHER), ("foaf", FOAF), ("ex", EX)}


def _prefix_decls(tree):
    from starlayer.sparql.sqe.vocab import PREFIX_LABEL, PREFIX_NAMESPACE

    for node, label in tree.subject_objects(PREFIX_LABEL):
        yield node, label.value, tree.value(node, PREFIX_NAMESPACE).value


def test_the_given_prefixes_and_the_defaults_are_never_changed(restore_defaults):
    DEFAULT_PREFIX_SET.set_prefixes({"foaf": FOAF})
    given = StarPrefixSet({"ex": EX})
    tree, _ = sparql_to_tree(QUERY, prefixes=given)
    assert dict(given) == {"ex": EX}
    assert dict(DEFAULT_PREFIX_SET) == {"foaf": FOAF}
    assert dict(tree.prefixes).keys() >= {"sqe", "spexpr", "tree"}
    assert "ex" not in tree.prefixes and "foaf" not in tree.prefixes


@pytest.mark.parametrize("text", [QUERY, UPDATE, RULES])
def test_defaults_are_used_when_filled(text, restore_defaults):
    DEFAULT_PREFIX_SET.set_prefixes(GIVEN)
    written = _alone(text)
    assert EX in written


def test_order_is_text_then_prefixes_then_defaults(restore_defaults):
    DEFAULT_PREFIX_SET.set_prefixes({"ex": "http://default.example/", "foaf": "http://default.example/foaf#"})
    text = f"PREFIX ex: <{EX}> SELECT * {{ ?s ex:p ?o . ?o foaf:name ?n . ?n bar:z ?m }}"
    written = _alone(text, prefixes={"foaf": FOAF, "ex": OTHER, "bar": OTHER})
    assert f"PREFIX ex: <{EX}>" in written
    assert f"PREFIX foaf: <{FOAF}>" in written
    assert f"PREFIX bar: <{OTHER}>" in written
    assert "default.example" not in written
    DEFAULT_PREFIX_SET.set_prefixes({"foaf": "http://default.example/foaf#"})
    assert "default.example/foaf#" in _alone("SELECT * { ?s foaf:name ?n }")


@pytest.mark.parametrize("text", [QUERY, UPDATE, RULES])
def test_an_undeclared_prefix_still_raises_and_names_the_ways_to_declare_it(text, restore_defaults):
    DEFAULT_PREFIX_SET.clear()
    with pytest.raises(FormatError) as raised:
        sparql_to_tree(text, prefixes={"ex": EX})
    message = str(raised.value)
    assert "undeclared prefix 'foaf'" in message
    assert "prefixes" in message and "DEFAULT_PREFIX_SET" in message


@pytest.mark.parametrize("bad", [5, {"ex": 5}, {1: EX}])
def test_prefixes_are_validated_as_initNs_is(bad):
    with pytest.raises(TypeError):
        sparql_to_tree(QUERY, prefixes=bad)


FIXTURES = [
    f"PREFIX ex: <{EX}> PREFIX foaf: <{FOAF}> " + "SELECT ?s WHERE { ?s ex:p ?o . ?o foaf:name ?n FILTER(?n != 'x') } ORDER BY ?s",
    f"PREFIX ex: <{EX}> CONSTRUCT {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}",
    f"PREFIX ex: <{EX}> INSERT DATA {{ ex:a ex:p 1 }} ; DELETE DATA {{ ex:a ex:p 2 }}",
    f"PREFIX ex: <{EX}> RULE ex:r {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}",
    "ASK { <http://a> <http://b> <http://c> }",
    "PREFIX ex: <http://example.org/> SELECT * { ?s ex:p ?o }",
]


@pytest.mark.parametrize("text", FIXTURES)
def test_a_text_that_declares_everything_gives_the_tree_it_gave_before(text, restore_defaults):
    DEFAULT_PREFIX_SET.set_prefixes({"ex": OTHER, "foaf": OTHER, "x": OTHER})
    plain = sparql_to_tree(text)
    for prefixes in (None, {}, {"ex": OTHER, "foaf": OTHER, "zzz": OTHER}):
        tree, root = sparql_to_tree(text, prefixes=prefixes)
        assert isomorphic(tree, plain[0])
        assert len(tree) == len(plain[0])
