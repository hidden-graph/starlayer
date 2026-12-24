"""``StarPrefixSet``: a checked prefix map that abbreviates, expands and writes ``PREFIX`` lines."""

import copy
import pickle

import pyoxigraph as ox
import pytest

from starlayer import StarDataset, StarGraph, StarPrefixSet
from starlayer.errors import ExecutionError, FormatError
from starlayer.sparql import StarQuery
from starlayer.graph import DEFAULT_PREFIX_SET, Namespace

EX = "http://example.org/"


def test_a_namespace_may_be_text_a_namespace_or_a_named_node():
    p = StarPrefixSet()
    p.bind("a", EX + "a/")
    p.bind("b", Namespace(EX + "b/"))
    p["c"] = ox.NamedNode(EX + "c/")
    assert dict(p) == {"a": EX + "a/", "b": EX + "b/", "c": EX + "c/"}


@pytest.mark.parametrize("prefix", ["1x", "a b", "a:"])
def test_a_bad_prefix_is_rejected_on_every_write(prefix):
    p = StarPrefixSet()
    with pytest.raises(ValueError):
        p[prefix] = EX
    with pytest.raises(ValueError):
        p.bind(prefix, EX)
    with pytest.raises(ValueError):
        StarPrefixSet({prefix: EX})


def test_a_bad_namespace_is_rejected():
    with pytest.raises(ValueError):
        StarPrefixSet()["a"] = "not an iri"


def test_bind_without_override_keeps_the_old_binding():
    p = StarPrefixSet({"a": EX})
    p.bind("a", "http://other/", override=False)
    assert p["a"] == EX


def test_names_are_abbreviated_and_expanded_and_the_map_is_never_changed_by_reading():
    p = StarPrefixSet({"ex": EX})
    assert p.qname(EX + "alice") == "ex:alice"
    assert p.expand_curie("ex:alice") == ox.NamedNode(EX + "alice")
    assert p.qname_term(ox.NamedNode("http://elsewhere/x")) == "<http://elsewhere/x>"
    with pytest.raises(KeyError):
        p.qname("http://elsewhere/x")
    assert dict(p) == {"ex": EX}
    assert p.compute_qname("http://elsewhere/x")[0] == "ns1"
    assert "ns1" in p


def test_header_writes_the_prefix_lines():
    assert StarPrefixSet({"a": EX, "": "http://d/"}).header() == f"PREFIX a: <{EX}>\nPREFIX : <http://d/>\n"
    assert StarPrefixSet().header() == ""


def test_merged_lets_the_later_map_win_and_leaves_the_first_alone():
    first = StarPrefixSet({"a": "http://1/", "b": "http://b/"})
    both = first.merged({"a": "http://2/"}, None)
    assert dict(both) == {"a": "http://2/", "b": "http://b/"} and first["a"] == "http://1/"


def test_of_graphs_takes_the_first_graph_that_binds_a_prefix():
    one, two = StarGraph(prefixes={"a": "http://1/"}), StarGraph(prefixes={"a": "http://2/", "b": "http://b/"})
    assert dict(StarPrefixSet.of_graphs(one, None, two)) == {"a": "http://1/", "b": "http://b/"}


def test_copy_and_pickle_are_independent():
    p = StarPrefixSet({"a": EX})
    q, r = copy.copy(p), pickle.loads(pickle.dumps(p))
    q["b"] = EX
    assert dict(r) == {"a": EX} and "b" not in p


def test_equals_a_plain_mapping():
    assert StarPrefixSet({"a": EX}) == {"a": EX}


def test_a_graph_holds_one_and_a_dataset_shares_it_with_its_graphs():
    g = StarGraph(prefixes={"a": EX})
    assert isinstance(g.prefixes, StarPrefixSet) and g.prefixes == {"a": EX}
    d = StarDataset()
    assert d.graph(ox.NamedNode(EX + "g")).prefixes is d.prefixes


def test_graph_qname_does_not_bind_but_compute_qname_does():
    g = StarGraph()
    with pytest.raises(KeyError):
        g.qname(EX + "x")
    assert len(g.prefixes) == 0
    g.compute_qname(EX + "x")
    assert len(g.prefixes) == 1


def test_a_direct_write_to_a_graphs_prefixes_is_checked():
    with pytest.raises(ValueError):
        StarGraph().prefixes["1x"] = EX


def test_prefix_header_writes_lines_for_any_map_or_pairs_and_checks_nothing():
    from starlayer.graph.prefixes import prefix_header

    assert prefix_header({"b": EX + "b/", "a": ox.NamedNode(EX + "a/")}) == f"PREFIX b: <{EX}b/>\nPREFIX a: <{EX}a/>\n"
    assert prefix_header([("b", EX), ("a", EX)], separator=" ", sort=True) == f"PREFIX a: <{EX}> PREFIX b: <{EX}> "
    assert prefix_header(None) == "" and prefix_header({}) == ""
    assert prefix_header({"1x": EX}) == f"PREFIX 1x: <{EX}>\n"  # a checked map is StarPrefixSet; this writes what it is given


def test_a_custom_prefix_example_in_help_runs():
    assert StarPrefixSet.header.help().summary


def test_to_table_of_an_empty_map_is_the_header_only():
    assert StarPrefixSet().to_table() == "prefix  namespace\n------  ---------"
    assert StarPrefixSet().to_csv() == "prefix,namespace\n"


def test_to_table_has_a_line_for_each_prefix_in_order_with_whole_namespaces():
    p = StarPrefixSet({"ex": EX, "foaf": "http://xmlns.com/foaf/0.1/"})
    assert p.to_table().splitlines() == [
        "prefix  namespace",
        "------  --------------------------",
        "ex      http://example.org/",
        "foaf    http://xmlns.com/foaf/0.1/",
    ]


def test_to_csv_has_the_cells_of_the_table():
    p = StarPrefixSet({"ex": EX, "foaf": "http://xmlns.com/foaf/0.1/"})
    assert p.to_csv() == "prefix,namespace\nex,http://example.org/\nfoaf,http://xmlns.com/foaf/0.1/\n"




# ---- the name, the default set ------------------------------------------------------------------------------------


def test_the_old_name_is_gone_and_the_new_one_is_exported():
    import starlayer
    import starlayer.graph

    assert starlayer.StarPrefixSet is starlayer.graph.StarPrefixSet is StarPrefixSet
    assert not hasattr(starlayer, "StarPrefixes") and not hasattr(starlayer.graph, "StarPrefixes")
    with pytest.raises(ImportError):
        exec("from starlayer.graph.prefixes import StarPrefixes")


@pytest.fixture
def defaults():
    """The default prefixes with ``ex`` bound, emptied again afterwards (they are edited in place, never rebound)."""
    from starlayer.graph import DEFAULT_PREFIX_SET

    DEFAULT_PREFIX_SET.bind("ex", EX)
    yield DEFAULT_PREFIX_SET
    DEFAULT_PREFIX_SET.clear()


def test_default_prefixes_is_an_empty_star_prefix_set_edited_in_place():
    from starlayer.graph import DEFAULT_PREFIX_SET, config

    assert isinstance(DEFAULT_PREFIX_SET, StarPrefixSet) and not DEFAULT_PREFIX_SET and not DEFAULT_PREFIX_SET.readonly
    assert config.DEFAULT_PREFIX_SET is DEFAULT_PREFIX_SET
    try:
        DEFAULT_PREFIX_SET.bind("ex", EX)
        DEFAULT_PREFIX_SET["a"] = EX + "a/"
        assert DEFAULT_PREFIX_SET.unbind("a")
        assert config.DEFAULT_PREFIX_SET is DEFAULT_PREFIX_SET and dict(DEFAULT_PREFIX_SET) == {"ex": EX}
    finally:
        DEFAULT_PREFIX_SET.clear()
    assert not DEFAULT_PREFIX_SET


def test_set_default_prefixes_and_new_prefix_dict_are_gone():
    import starlayer.graph
    from starlayer.graph import config

    for name in ("set_default_prefixes", "new_prefix_dict"):
        assert not hasattr(config, name) and not hasattr(starlayer.graph, name)
        with pytest.raises(ImportError):
            exec(f"from starlayer.graph import {name}")


# ---- the defaults resolve text and are never bound or written ---------------------------------------------------------

TURTLE = "ex:a ex:p ex:b ."
TRIG = "GRAPH ex:g { ex:a ex:p ex:b }"
A, P, B = (ox.NamedNode(EX + x) for x in "apb")


def test_turtle_with_an_undeclared_prefix_uses_the_defaults_and_binds_nothing(defaults):
    g = StarGraph().parse(data=TURTLE, format="turtle")
    assert list(g) == [(A, P, B)] and dict(g.prefixes) == {}
    g = StarGraph().parse(data=TURTLE.encode(), format="turtle")
    assert list(g) == [(A, P, B)]


def test_turtle_from_a_path_and_a_file_object_uses_the_defaults(defaults, tmp_path):
    path = tmp_path / "d.ttl"
    path.write_text(TURTLE)
    assert list(StarGraph().parse(path)) == [(A, P, B)]
    assert list(StarGraph().parse(str(path))) == [(A, P, B)]
    with open(path, "rb") as handle:
        assert list(StarGraph().parse(file=handle, format="turtle")) == [(A, P, B)]
    assert list(StarGraph().parse(file=__import__("io").StringIO(TURTLE), format="turtle")) == [(A, P, B)]


def test_trig_with_an_undeclared_prefix_uses_the_defaults_in_a_dataset(defaults):
    d = StarDataset(default_union=False).parse(data=TRIG, format="trig")
    assert list(d.graph(ox.NamedNode(EX + "g"))) == [(A, P, B)] and dict(d.prefixes) == {}


def test_a_prefix_the_document_declares_beats_the_default_and_is_bound_when_internal(defaults):
    g = StarGraph().parse(data="@prefix ex: <http://other.example/> . ex:a ex:p ex:b .", format="turtle")
    assert (ox.NamedNode("http://other.example/a"), ox.NamedNode("http://other.example/p"), ox.NamedNode("http://other.example/b")) in g
    assert dict(g.prefixes) == {"ex": "http://other.example/"}


def test_a_document_that_declares_one_prefix_and_uses_a_default_for_another_binds_only_its_own(defaults):
    from starlayer.graph import DEFAULT_PREFIX_SET

    DEFAULT_PREFIX_SET.bind("ey", EX + "y/")
    g = StarGraph().parse(data="@prefix z: <http://z/> . z:a ex:p ey:b .", format="turtle")
    assert (ox.NamedNode("http://z/a"), P, ox.NamedNode(EX + "y/b")) in g and dict(g.prefixes) == {"z": "http://z/"}


def test_a_prefix_the_defaults_lack_is_still_the_same_error(defaults):
    from starlayer.errors import FormatError

    with pytest.raises(FormatError) as caught:
        StarGraph().parse(data="ex:a nope:p ex:b .", format="turtle")
    assert caught.value.kind == "rdf" and "nope" in str(caught.value) and caught.value.line == 1
    with pytest.raises(FormatError, match="has not been declared"):
        StarGraph().parse(data="ex:a ex:p nope:b .", format="turtle")
    with pytest.raises(FormatError):
        StarGraph().parse(data="ex:a ex:p ex:b . ex:c ex:p", format="turtle")


def test_an_undeclared_prefix_is_an_error_when_the_defaults_are_empty():
    from starlayer.errors import FormatError

    with pytest.raises(FormatError):
        StarGraph().parse(data=TURTLE, format="turtle")


def test_n_triples_is_untouched_by_the_defaults(defaults):
    g = StarGraph().parse(data=f"<{EX}a> <{EX}p> <{EX}b> .", format="nt")
    assert list(g) == [(A, P, B)]


def test_a_query_and_a_rule_set_resolve_undeclared_prefixes_from_the_defaults_without_binding(defaults):
    from starlayer.sparql import StarQuery, StarRuleSet

    g = StarGraph().parse(data=f"<{EX}a> <{EX}p> <{EX}b> .", format="nt")
    q = StarQuery("SELECT ?s WHERE { ?s ex:p ex:b }", data_graph=g)
    assert q.found_prefixes == {"ex": EX} and [r.s for r in q.query()] == [A]
    assert dict(g.prefixes) == {}
    rules = StarRuleSet("RULE { ?x ex:q ex:b } WHERE { ?x ex:p ex:b }", data_graph=g)
    assert rules.found_prefixes == {"ex": EX} and dict(g.prefixes) == {}


def test_the_defaults_are_a_fallback_for_writing_and_for_the_graphs_naming_methods(defaults):
    g = StarGraph()
    g.add((A, P, B))
    assert g.serialize(format="turtle") == f"@prefix ex: <{EX}> .\n\nex:a ex:p ex:b .\n"
    # the graph's naming methods fall back on the defaults and bind nothing
    assert g.qname(A) == "ex:a" and g.qname_term(A) == "ex:a"
    assert g.expand_curie("ex:a") == A and g.compute_qname(A) == ("ex", EX, "a")
    assert dict(g.prefixes) == {}
    # the methods of a StarPrefixSet are the same: its bindings, then the defaults
    assert g.prefixes.qname_term(A) == "ex:a" and g.prefixes.qname(A) == "ex:a" and g.prefixes.expand_curie("ex:a") == A
    assert StarPrefixSet({"dc": EX + "dc/"}).qname(A) == "ex:a" and dict(g.prefixes) == {}
    assert g.used_prefixes() == [("ex", EX)]  # what serialize() declares: the defaults the output uses, bound to nothing
    rows = g.query("SELECT ?s WHERE { ?s ?p ?o }")
    assert "ex:a" in rows.to_table() and "ex:a" in rows.to_json()
    assert dict(g.prefixes) == {}
    # a prefix the graph binds under the same name hides the default, and a name that fits nothing generates a prefix on the graph
    g.bind("ex", "http://elsewhere.example/")
    with pytest.raises(KeyError):
        g.qname(A)
    assert g.compute_qname("http://new.example/ns#x")[0] == "ns1" and "ns1" in g.prefixes


# ---- internal and shared sets --------------------------------------------------------------------------------------


def test_a_dict_gives_the_graph_its_own_internal_set_that_parse_fills():
    g = StarGraph(prefixes={"a": EX})
    assert isinstance(g.prefixes, StarPrefixSet) and not g.prefixes.readonly
    assert g.prefixes is g.prefixes  # a stable identity
    g.parse(data=f"@prefix n: <{EX}n/> . n:x n:p n:y .", format="turtle")
    assert dict(g.prefixes) == {"a": EX, "n": EX + "n/"}
    g.bind("b", EX + "b/")
    g.prefixes["c"] = EX + "c/"
    g.prefixes.update({"d": EX + "d/"})
    assert g.unbind("b") and g.prefixes.pop("c") == EX + "c/"
    del g.prefixes["d"]
    g.prefixes.setdefault("s", EX + "s/")
    g.prefixes.popitem()
    g.prefixes.clear()
    assert dict(g.prefixes) == {}


def test_a_shared_set_is_held_by_the_graph_and_a_parse_records_none_and_raises_nothing():
    mine = StarPrefixSet({"a": EX})
    g = StarGraph(prefixes=mine)
    g.parse(data=f"@prefix n: <{EX}n/> . n:x n:p n:y .", format="turtle")
    assert len(g) == 1 and dict(mine) == {"a": EX} and dict(g.prefixes) == {"a": EX}


def test_many_objects_hold_one_shared_set_and_a_change_to_it_shows_in_all():
    mine = StarPrefixSet({"a": EX})
    d = StarDataset(prefixes=mine)
    first, second = StarGraph(prefixes=mine), StarGraph()
    second.prefixes = mine
    objects = [first, second, d, d.graph(ox.NamedNode(EX + "g")), d.default_graph]
    for obj in objects:
        assert obj.prefixes.readonly and obj.prefixes is not mine and obj.prefixes == mine
    mine["b"] = EX + "b/"  # the set the caller holds is not guarded
    mine.bind("c", EX + "c/")
    mine.unbind("a")
    for obj in objects:
        assert dict(obj.prefixes) == dict(mine) == {"b": EX + "b/", "c": EX + "c/"}
    mine.clear()
    assert all(not obj.prefixes for obj in objects)


def test_two_graphs_share_a_set_the_way_one_holds_it():
    mine = StarPrefixSet({"a": EX})
    first, second = StarGraph(prefixes=mine), StarGraph(prefixes=mine)
    first.prefixes = {"own": EX + "own/"}  # a dict gives the graph its own set again
    assert not first.prefixes.readonly and second.prefixes.readonly
    mine["m"] = EX + "m/"
    assert "m" in second.prefixes and "m" not in first.prefixes


def _view_writes():
    """(name, call) for every way of writing through a shared graph's prefixes."""
    return [
        ("setitem", lambda g: g.prefixes.__setitem__("n", EX + "n/")),
        ("setitem existing", lambda g: g.prefixes.__setitem__("a", EX + "n/")),
        ("delitem", lambda g: g.prefixes.__delitem__("a")),
        ("bind", lambda g: g.prefixes.bind("n", EX + "n/")),
        ("bind no override", lambda g: g.prefixes.bind("a", EX + "n/", override=False)),
        ("unbind", lambda g: g.prefixes.unbind("a")),
        ("update", lambda g: g.prefixes.update({"n": EX + "n/"})),
        ("update empty", lambda g: g.prefixes.update({})),
        ("clear", lambda g: g.prefixes.clear()),
        ("pop", lambda g: g.prefixes.pop("a")),
        ("pop default", lambda g: g.prefixes.pop("absent", None)),
        ("popitem", lambda g: g.prefixes.popitem()),
        ("setdefault", lambda g: g.prefixes.setdefault("n", EX + "n/")),
        ("setdefault existing", lambda g: g.prefixes.setdefault("a", EX + "n/")),
        ("compute_qname generating", lambda g: g.prefixes.compute_qname("http://new.example/ns#x", generate=True)),
        ("graph.compute_qname generating", lambda g: g.compute_qname("http://new.example/ns#x")),
        ("graph.bind", lambda g: g.bind("n", EX + "n/")),
        ("graph.unbind", lambda g: g.unbind("a")),
    ]


@pytest.mark.parametrize("name,write", _view_writes(), ids=[n for n, _ in _view_writes()])
def test_every_write_path_of_a_shared_graphs_prefixes_raises_and_changes_nothing(name, write):
    from starlayer.errors import ExecutionError

    mine = StarPrefixSet({"a": EX})
    for held in (StarGraph(prefixes=mine), StarDataset(prefixes=mine), StarDataset(prefixes=mine).graph(ox.NamedNode(EX + "g"))):
        with pytest.raises(ExecutionError) as caught:
            write(held)
        assert caught.value.kind == "shared"
        message = str(caught.value)
        assert "shared" in message and "StarPrefixSet" in message and "graph.prefixes = {...}" in message
        assert dict(mine) == {"a": EX} and dict(held.prefixes) == {"a": EX}


def test_an_invalid_write_through_the_view_is_refused_as_shared_too():
    from starlayer.errors import ExecutionError

    g = StarGraph(prefixes=StarPrefixSet({"a": EX}))
    with pytest.raises(ExecutionError):
        g.prefixes["1x"] = "not an iri"


def test_reads_through_the_view_work_and_follow_the_set_live():
    mine = StarPrefixSet({"a": EX})
    g = StarGraph(prefixes=mine)
    view = g.prefixes
    g.add((ox.NamedNode(EX + "x"), P, B))
    assert view["a"] == EX and "a" in view and len(view) == 1 and list(view) == ["a"] and view.get("zz") is None
    assert dict(view.items()) == {"a": EX} and list(view.namespaces()) == [("a", EX)]
    assert view == mine and view == {"a": EX} and not (view != mine)
    assert view.qname(ox.NamedNode(EX + "x")) == g.qname(ox.NamedNode(EX + "x")) == "a:x"
    assert view.qname_term(ox.NamedNode(EX + "x")) == "a:x" and view.expand_curie("a:x") == ox.NamedNode(EX + "x")
    assert view.compute_qname(EX + "x", generate=False) == ("a", EX, "x")
    assert view.compute_qname(EX + "x", generate=True) == ("a", EX, "x")  # a prefix that fits needs no new binding
    with pytest.raises(KeyError):
        view.compute_qname("http://new.example/ns#x", generate=False)
    assert view.header() == mine.header() and view.to_dict() == dict(mine) and view.to_json() == mine.to_json()
    assert view.to_table() == mine.to_table() and view.to_csv() == mine.to_csv()
    mine["live"] = EX + "live/"
    assert view["live"] == EX + "live/" and view.header() == mine.header() and "a:x" in g.serialize(format="turtle")
    assert isinstance(view.copy(), StarPrefixSet) and not view.copy().readonly and view.merged({"z": EX}).get("z") == EX
    assert StarGraph().query(StarQuery("SELECT * WHERE {}", prefixes=view)) is not None  # a view is a Mapping, so it works as initNs


def test_readonly_is_false_on_a_set_and_true_on_the_view():
    mine = StarPrefixSet({"a": EX})
    assert mine.readonly is False and StarGraph(prefixes=mine).prefixes.readonly is True
    assert StarGraph(prefixes={"a": EX}).prefixes.readonly is False and StarGraph().prefixes.readonly is False
    assert StarDataset().prefixes.readonly is False and StarDataset(prefixes=mine).prefixes.readonly is True


def test_the_view_is_not_the_callers_set_but_equals_it():
    mine = StarPrefixSet({"a": EX})
    g = StarGraph(prefixes=mine)
    assert g.prefixes is not mine and g.prefixes == mine and mine == g.prefixes and isinstance(g.prefixes, StarPrefixSet)


def test_assigning_a_set_shares_it_a_dict_makes_an_internal_set_and_a_view_is_unwrapped():
    mine = StarPrefixSet({"a": EX})
    g1, g2 = StarGraph(), StarGraph()
    g1.prefixes = mine
    assert g1.prefixes.readonly and g1.prefixes == mine
    g2.prefixes = g1.prefixes  # a view is unwrapped to the set it reads
    assert g2.prefixes.readonly
    mine["m"] = EX + "m/"
    assert "m" in g1.prefixes and "m" in g2.prefixes
    given = {"x": "http://x/"}
    g1.prefixes = given
    assert not g1.prefixes.readonly and dict(g1.prefixes) == given
    given["y"] = "http://y/"
    assert "y" not in g1.prefixes  # the graph copied the dict
    g1.prefixes = [("p", EX)]  # pairs
    assert dict(g1.prefixes) == {"p": EX}
    g1.prefixes = None
    assert dict(g1.prefixes) == {} and not g1.prefixes.readonly
    assert dict(mine) == {"a": EX, "m": EX + "m/"}  # nothing the graph did changed the caller's set


def test_a_bad_assignment_is_refused_before_anything_changes():
    mine = StarPrefixSet({"a": EX})
    g = StarGraph(prefixes=mine)
    held = g.prefixes
    with pytest.raises(ValueError):
        g.prefixes = {"ok": EX, "1x": EX}
    with pytest.raises(ValueError):
        g.prefixes = {"ok": "not an iri"}
    with pytest.raises(TypeError):
        g.prefixes = 5
    with pytest.raises(TypeError):
        g.prefixes = "text"
    assert g.prefixes is held and g.prefixes.readonly and dict(g.prefixes) == {"a": EX}
    with pytest.raises(ValueError):
        StarGraph(prefixes={"1x": EX})
    with pytest.raises(TypeError):
        StarDataset(prefixes=5)


def test_a_dataset_and_its_views_share_one_set_and_a_view_refuses_assignment():
    d = StarDataset(prefixes={"a": EX})
    view = d.graph(ox.NamedNode(EX + "g"))
    assert view.prefixes is d.prefixes and d.default_graph.prefixes is d.prefixes and not d.prefixes.readonly
    with pytest.raises(AttributeError, match="taken from a dataset.*assign them on the dataset"):
        view.prefixes = StarPrefixSet({"c": EX})
    mine = StarPrefixSet({"b": EX + "b/"})
    d.prefixes = mine
    assert d.prefixes.readonly and view.prefixes is d.prefixes and view.prefixes.readonly
    with pytest.raises(AttributeError):
        view.prefixes = {"c": EX}
    assert dict(view.prefixes) == {"b": EX + "b/"}
    view.parse(data=f"@prefix n: <{EX}n/> . n:x n:p n:y .", format="turtle")  # a shared set records nothing, and no error
    assert len(view) == 1 and dict(mine) == {"b": EX + "b/"}
    mine["live"] = EX
    assert "live" in view.prefixes


def test_a_view_of_an_internal_dataset_writes_the_datasets_set():
    d = StarDataset()
    view = d.graph(ox.NamedNode(EX + "g"))
    d.prefixes["b"] = EX + "b/"
    view.prefixes.bind("c", EX + "c/")
    view.bind("f", EX + "f/")
    view.prefixes.update({"e": EX + "e/"})
    assert {"b", "c", "e", "f"} == set(d.prefixes)
    del d.prefixes["b"]
    view.parse(data=f"@prefix n: <{EX}n/> . n:x n:p n:y .", format="turtle")
    assert "b" not in view.prefixes and "n" in d.prefixes
    d.prefixes.clear()
    assert not view.prefixes


# ---- copy and pickle ------------------------------------------------------------------------------------------------


def test_a_copy_of_a_graph_or_dataset_with_a_shared_set_holds_the_same_set():
    mine = StarPrefixSet({"a": EX})
    for given in (StarGraph(prefixes=mine), StarDataset(prefixes=mine)):
        for duplicate in (given.copy(), copy.copy(given), copy.deepcopy(given)):
            assert duplicate.prefixes.readonly and duplicate.prefixes == mine
            mine["late"] = EX + "late/"
            assert "late" in duplicate.prefixes
            del mine["late"]
            duplicate.prefixes  # noqa: B018


def test_a_copy_with_an_internal_set_gets_its_own_bindings():
    for given in (StarGraph(prefixes={"a": EX}), StarDataset(prefixes={"a": EX})):
        for duplicate in (given.copy(), copy.copy(given), copy.deepcopy(given)):
            assert not duplicate.prefixes.readonly and duplicate.prefixes is not given.prefixes and dict(duplicate.prefixes) == {"a": EX}
            duplicate.bind("b", EX + "b/")
            assert "b" not in given.prefixes
            given.bind("c", EX + "c/")
            assert "c" not in duplicate.prefixes
            given.unbind("c")


def test_a_copy_of_a_dataset_view_follows_its_dataset():
    mine = StarPrefixSet({"a": EX})
    shared_copy = StarDataset(prefixes=mine).graph(ox.NamedNode(EX + "g")).copy()
    assert shared_copy.prefixes.readonly and shared_copy.prefixes == mine
    plain = StarDataset(prefixes={"a": EX})
    internal_copy = plain.graph(ox.NamedNode(EX + "g")).copy()
    assert not internal_copy.prefixes.readonly and internal_copy.prefixes is not plain.prefixes and dict(internal_copy.prefixes) == {"a": EX}
    assert plain.default_graph.copy().prefixes is not plain.prefixes


def test_pickle_writes_plain_bindings_and_an_unpickled_object_is_internal():
    mine = StarPrefixSet({"a": EX})
    for given in (StarGraph(prefixes=mine), StarDataset(prefixes=mine), StarGraph(prefixes={"a": EX})):
        loaded = pickle.loads(pickle.dumps(given))
        assert not loaded.prefixes.readonly and dict(loaded.prefixes) == {"a": EX}
        mine["later"] = EX
        assert "later" not in loaded.prefixes
        del mine["later"]
    for given in (mine, StarGraph(prefixes=mine).prefixes):
        again = pickle.loads(pickle.dumps(given))
        assert type(again) is StarPrefixSet and not again.readonly and again == mine
        assert copy.copy(given) == mine and not copy.copy(given).readonly and not copy.deepcopy(given).readonly


def test_a_prefix_set_works_as_init_ns_and_a_dict_is_still_accepted_when_the_graph_is_made():
    g = StarGraph()
    g.add((A, P, B))
    assert len(list(g.query(StarQuery("SELECT ?s WHERE { ?s ex:p ex:b }", prefixes=StarPrefixSet({"ex": EX}))))) == 1
    assert isinstance(StarGraph(prefixes={"a": EX}).prefixes, StarPrefixSet)
    assert isinstance(StarDataset(prefixes={"a": EX}).prefixes, StarPrefixSet)


def test_set_prefixes_makes_the_set_hold_exactly_the_new_bindings():
    shared = StarPrefixSet({"a": EX})
    holder = StarGraph(prefixes=shared)
    shared.set_prefixes({"b": EX + "b/"})
    assert dict(shared) == {"b": EX + "b/"}  # the old binding is gone, and in place
    assert dict(holder.prefixes) == {"b": EX + "b/"}  # an object that shares the set sees it
    shared.set_prefixes(StarPrefixSet({"c": EX + "c/"}))
    shared.set_prefixes([("d", EX + "d/")])
    assert dict(shared) == {"d": EX + "d/"}
    shared.set_prefixes({})
    assert not shared


def test_a_refused_set_prefixes_changes_nothing_and_a_view_refuses_it():
    shared = StarPrefixSet({"a": EX})
    with pytest.raises(ValueError):
        shared.set_prefixes({"ok": EX, "1x": EX})
    assert dict(shared) == {"a": EX}
    with pytest.raises(ExecutionError):
        StarGraph(prefixes=shared).prefixes.set_prefixes({})
    assert dict(shared) == {"a": EX}


def test_the_default_set_is_given_a_whole_mapping_with_set_prefixes():
    earlier = dict(DEFAULT_PREFIX_SET)
    try:
        DEFAULT_PREFIX_SET.set_prefixes({"x": EX})
        assert dict(DEFAULT_PREFIX_SET) == {"x": EX}
    finally:
        DEFAULT_PREFIX_SET.set_prefixes(earlier)


def test_a_turtle_document_reads_an_undeclared_prefix_from_the_graph_and_then_the_defaults(defaults):
    own = StarGraph(prefixes={"mine": EX + "m/"})
    own.parse(data="mine:a mine:p mine:b .", format="turtle")  # the graph's own prefix, no declaration
    assert len(own) == 1 and dict(own.prefixes) == {"mine": EX + "m/"}
    shared = StarGraph()
    shared.prefixes = StarPrefixSet({"mine": EX + "m/"})
    shared.parse(data="mine:a mine:p ex:b .", format="turtle")  # the shared set, then the defaults
    assert len(shared) == 1 and dict(shared.prefixes) == {"mine": EX + "m/"}
    d = StarDataset(prefixes={"mine": EX + "m/"})
    d.parse(data="GRAPH mine:g { mine:a mine:p mine:b }", format="trig")
    assert len(d) == 1
    with pytest.raises(FormatError):
        StarGraph().parse(data="nope:a nope:p nope:b .", format="turtle")
    # the document's own declaration wins over the graph's prefix of the same name
    own.parse(data=f"@prefix mine: <{EX}other/> . mine:a mine:p mine:b .", format="turtle")
    assert any(str(s).endswith("other/a>") for s, _p, _o in own.triples())
