"""``StarQuery.standard_query()`` and ``StarRuleSet.standard_ruleset()``: the text in standard form, alone, resolved as the object resolves it."""

import pytest

from starlayer.graph import DEFAULT_PREFIX_SET, StarGraph
from starlayer.graph.compare import isomorphic
from starlayer.sparql import StarQuery, sparql_to_tree
from starlayer.sparql.srl import StarRuleSet

EX = "http://example.org/"
OTHER = "http://other.example/"
FOAF = "http://xmlns.com/foaf/0.1/"


@pytest.fixture
def restore_defaults():
    saved = dict(DEFAULT_PREFIX_SET)
    try:
        yield
    finally:
        DEFAULT_PREFIX_SET.set_prefixes(saved)


def _tree_of(text):
    return sparql_to_tree(text)[0]


QUERY = "SELECT * WHERE { ?s ex:p ?o . ?o foaf:name ?n . ?n dflt:z ?m }"
UPDATE = "INSERT DATA { ex:a foaf:name 'a' } ; DELETE DATA { ex:a dflt:p 1 }"


def _query_object(text, restore=None):
    DEFAULT_PREFIX_SET.set_prefixes({"dflt": OTHER})
    data = StarGraph(prefixes={"foaf": FOAF})
    return StarQuery(text, prefixes={"ex": EX, "foaf": FOAF}), data


@pytest.mark.parametrize("text", [QUERY, UPDATE])
def test_standard_query_stands_alone_and_means_what_the_object_means(text, restore_defaults):
    query, _ = _query_object(text)
    standard = query.standard_query()
    for line in (f"PREFIX ex: <{EX}>", f"PREFIX foaf: <{FOAF}>", f"PREFIX dflt: <{OTHER}>"):
        assert line in standard
    assert StarQuery(standard).found_prefixes == {}  # it needs nothing from anywhere
    expected = sparql_to_tree(text, prefixes={"ex": EX, "foaf": FOAF, "dflt": OTHER})[0]
    assert isomorphic(_tree_of(standard), expected)


@pytest.mark.parametrize("text", [QUERY, UPDATE])
def test_standard_query_is_idempotent(text, restore_defaults):
    query, _ = _query_object(text)
    standard = query.standard_query()
    assert StarQuery(standard).standard_query() == standard


def test_the_texts_own_prefix_line_comes_first(restore_defaults):
    DEFAULT_PREFIX_SET.set_prefixes({"ex": OTHER})
    query = StarQuery(f"PREFIX ex: <{EX}> SELECT * {{ ?s ex:p ?o }}", prefixes={"ex": "http://nope.example/"})
    standard = query.standard_query()
    assert f"PREFIX ex: <{EX}>" in standard and "nope" not in standard and OTHER not in standard


def test_declared_but_unused_prefixes_are_left_out():
    query = StarQuery(f"PREFIX unused: <{OTHER}> PREFIX ex: <{EX}> SELECT * WHERE {{ ?s ex:p ?o }}")
    standard = query.standard_query()
    assert "unused" not in standard and f"PREFIX ex: <{EX}>" in standard
    update = StarQuery(f"PREFIX unused: <{OTHER}> PREFIX ex: <{EX}> INSERT DATA {{ ex:a ex:p ex:b }}")
    assert "unused" not in update.standard_query()
    rules = StarRuleSet(f"PREFIX unused: <{OTHER}>\nPREFIX ex: <{EX}>\nRULE {{ ?c ex:child ?p }} WHERE {{ ?p ex:parent ?c }}")
    standard = rules.standard_ruleset()
    assert "unused" not in standard and f"PREFIX ex: <{EX}>" in standard


def test_standard_query_changes_nothing(restore_defaults):
    query, data = _query_object(QUERY)
    before = (dict(query.prefixes), dict(data.prefixes), dict(DEFAULT_PREFIX_SET), len(data), query.source, dict(query.prefixes))
    query.standard_query()
    after = (dict(query.prefixes), dict(data.prefixes), dict(DEFAULT_PREFIX_SET), len(data), query.source, dict(query.prefixes))
    assert before == after


RULES = "RULE ex:r { ?s ex:q ?o } WHERE { ?s ex:p ?o . ?o foaf:name ?n . ?n dflt:z ?m }"


def _ruleset_object(restore=None):
    DEFAULT_PREFIX_SET.set_prefixes({"dflt": OTHER})
    data = StarGraph(prefixes={"foaf": FOAF})
    return StarRuleSet(RULES, prefixes={"ex": EX, "foaf": FOAF}), data


def test_standard_ruleset_stands_alone_and_reads_as_the_same_rules(restore_defaults):
    rules, _ = _ruleset_object()
    standard = rules.standard_ruleset()
    for line in (f"PREFIX ex: <{EX}>", f"PREFIX foaf: <{FOAF}>", f"PREFIX dflt: <{OTHER}>"):
        assert line in standard
    again = StarRuleSet(standard)
    assert again.rules == rules.rules and again.data == rules.data
    assert set(again.prefixes) == {"ex", "foaf", "dflt"}


def test_standard_ruleset_is_idempotent(restore_defaults):
    rules, _ = _ruleset_object()
    standard = rules.standard_ruleset()
    assert StarRuleSet(standard).standard_ruleset() == standard


def test_standard_ruleset_changes_nothing(restore_defaults):
    rules, data = _ruleset_object()
    before = (dict(rules.prefixes), dict(data.prefixes), dict(DEFAULT_PREFIX_SET), len(data), rules.source)
    rules.standard_ruleset()
    assert before == (dict(rules.prefixes), dict(data.prefixes), dict(DEFAULT_PREFIX_SET), len(data), rules.source)


def test_standard_ruleset_leaves_out_prefixes_the_object_holds_but_the_text_never_names(restore_defaults):
    rules, _ = _ruleset_object()
    copied = rules.copy(source=f"PREFIX ex: <{EX}> RULE ex:r {{ ?s ex:q ?o }} WHERE {{ ?s ex:p ?o }}")
    standard = copied.standard_ruleset()
    assert "foaf" not in standard and "dflt" not in standard
    assert StarRuleSet(standard).rules == copied.rules


def test_a_shared_prefix_set_is_read_not_written(restore_defaults):
    from starlayer.graph import StarPrefixSet

    shared = StarPrefixSet({"ex": EX})
    query = StarQuery("SELECT * { ?s ex:p ?o }", prefixes=shared)
    rules = StarRuleSet("RULE ex:r { ?s ex:q ?o } WHERE { ?s ex:p ?o }", prefixes=shared)
    assert f"PREFIX ex: <{EX}>" in query.standard_query() and f"PREFIX ex: <{EX}>" in rules.standard_ruleset()
    assert shared.to_dict() == {"ex": EX}


def test_the_methods_are_in_help():
    assert "standard_query" in {m.name.split(".")[-1] for m in StarQuery.help().members}
    assert "standard_ruleset" in {m.name.split(".")[-1] for m in StarRuleSet.help().members}
