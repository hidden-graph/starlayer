"""``StarPrefixes``: a checked prefix map that abbreviates, expands and writes ``PREFIX`` lines."""

import copy
import pickle

import pyoxigraph as ox
import pytest

from starlayer import StarDataset, StarGraph, StarPrefixes
from starlayer.graph import Namespace

EX = "http://example.org/"


def test_a_namespace_may_be_text_a_namespace_or_a_named_node():
    p = StarPrefixes()
    p.bind("a", EX + "a/")
    p.bind("b", Namespace(EX + "b/"))
    p["c"] = ox.NamedNode(EX + "c/")
    assert dict(p) == {"a": EX + "a/", "b": EX + "b/", "c": EX + "c/"}


@pytest.mark.parametrize("prefix", ["1x", "a b", "a:"])
def test_a_bad_prefix_is_rejected_on_every_write(prefix):
    p = StarPrefixes()
    with pytest.raises(ValueError):
        p[prefix] = EX
    with pytest.raises(ValueError):
        p.bind(prefix, EX)
    with pytest.raises(ValueError):
        StarPrefixes({prefix: EX})


def test_a_bad_namespace_is_rejected():
    with pytest.raises(ValueError):
        StarPrefixes()["a"] = "not an iri"


def test_bind_without_override_keeps_the_old_binding():
    p = StarPrefixes({"a": EX})
    p.bind("a", "http://other/", override=False)
    assert p["a"] == EX


def test_names_are_abbreviated_and_expanded_and_the_map_is_never_changed_by_reading():
    p = StarPrefixes({"ex": EX})
    assert p.qname(EX + "alice") == "ex:alice"
    assert p.expand_curie("ex:alice") == ox.NamedNode(EX + "alice")
    assert p.qname_term(ox.NamedNode("http://elsewhere/x")) == "<http://elsewhere/x>"
    with pytest.raises(KeyError):
        p.qname("http://elsewhere/x")
    assert dict(p) == {"ex": EX}
    assert p.compute_qname("http://elsewhere/x")[0] == "ns1"
    assert "ns1" in p


def test_header_writes_the_prefix_lines():
    assert StarPrefixes({"a": EX, "": "http://d/"}).header() == f"PREFIX a: <{EX}>\nPREFIX : <http://d/>\n"
    assert StarPrefixes().header() == ""


def test_merged_lets_the_later_map_win_and_leaves_the_first_alone():
    first = StarPrefixes({"a": "http://1/", "b": "http://b/"})
    both = first.merged({"a": "http://2/"}, None)
    assert dict(both) == {"a": "http://2/", "b": "http://b/"} and first["a"] == "http://1/"


def test_of_graphs_takes_the_first_graph_that_binds_a_prefix():
    one, two = StarGraph(prefixes={"a": "http://1/"}), StarGraph(prefixes={"a": "http://2/", "b": "http://b/"})
    assert dict(StarPrefixes.of_graphs(one, None, two)) == {"a": "http://1/", "b": "http://b/"}


def test_copy_and_pickle_are_independent():
    p = StarPrefixes({"a": EX})
    q, r = copy.copy(p), pickle.loads(pickle.dumps(p))
    q["b"] = EX
    assert dict(r) == {"a": EX} and "b" not in p


def test_equals_a_plain_mapping():
    assert StarPrefixes({"a": EX}) == {"a": EX}


def test_a_graph_holds_one_and_a_dataset_shares_it_with_its_graphs():
    g = StarGraph(prefixes={"a": EX})
    assert isinstance(g.prefixes, StarPrefixes) and g.prefixes == {"a": EX}
    d = StarDataset()
    assert d.graph(ox.NamedNode(EX + "g")).prefixes is d.prefixes


def test_a_new_graph_has_no_prefixes_even_when_defaults_are_set():
    from starlayer.graph import set_default_prefixes

    set_default_prefixes({"ex": EX})
    try:
        assert dict(StarGraph().prefixes) == {}
    finally:
        set_default_prefixes(None)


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
    assert prefix_header({"1x": EX}) == f"PREFIX 1x: <{EX}>\n"  # a checked map is StarPrefixes; this writes what it is given


def test_a_custom_prefix_example_in_help_runs():
    assert StarPrefixes.header.help().summary


def test_to_table_of_an_empty_map_is_the_header_only():
    assert StarPrefixes().to_table() == "prefix  namespace\n------  ---------"
    assert StarPrefixes().to_csv() == "prefix,namespace\n"


def test_to_table_has_a_line_for_each_prefix_in_order_with_whole_namespaces():
    p = StarPrefixes({"ex": EX, "foaf": "http://xmlns.com/foaf/0.1/"})
    assert p.to_table().splitlines() == [
        "prefix  namespace",
        "------  --------------------------",
        "ex      http://example.org/",
        "foaf    http://xmlns.com/foaf/0.1/",
    ]


def test_to_csv_has_the_cells_of_the_table():
    p = StarPrefixes({"ex": EX, "foaf": "http://xmlns.com/foaf/0.1/"})
    assert p.to_csv() == "prefix,namespace\nex,http://example.org/\nfoaf,http://xmlns.com/foaf/0.1/\n"


def _graphs():
    d = StarDataset(prefixes={"a": EX})
    return [StarGraph(prefixes={"a": EX}), d, d.graph(ox.NamedNode(EX + "g")), d.default_graph]


def test_a_graph_given_a_star_prefixes_follows_it_live():
    mine = StarPrefixes({"a": EX})
    first, second = StarGraph(prefixes=mine), StarGraph()
    second.prefixes = mine
    for g in (first, second):
        assert g.prefixes is not mine and g.prefixes.external is mine
        assert g.prefixes is g.prefixes  # a stable identity
    mine["b"] = EX + "b/"          # an edit by the owner shows in every graph that follows
    assert dict(first.prefixes) == dict(second.prefixes) == dict(mine) == {"a": EX, "b": EX + "b/"}
    assert first.prefixes == mine and len(first.prefixes) == 2 and "b" in second.prefixes
    other = StarPrefixes({"z": EX})
    held = first.prefixes
    first.prefixes = other         # swapping one map for another leaves the first map and the other graph as they were
    assert first.prefixes.external is other and first.prefixes is not held and "z" not in second.prefixes


def _edits():
    """(name, edit) for each way of changing a graph's prefixes."""
    return [
        ("bind", lambda g: g.bind("n", EX + "n/")),
        ("setitem", lambda g: g.prefixes.__setitem__("n", EX + "n/")),
        ("del", lambda g: g.prefixes.__delitem__("a")),
        ("unbind", lambda g: g.unbind("a")),
        ("update", lambda g: g.prefixes.update({"n": EX + "n/"})),
        ("clear", lambda g: g.prefixes.clear()),
        ("pop", lambda g: g.prefixes.pop("a")),
        ("parse", lambda g: g.parse(data=f"@prefix n: <{EX}n/> . n:x n:p n:y .", format="turtle")),
    ]


@pytest.mark.parametrize("name,edit", _edits(), ids=[n for n, _ in _edits()])
def test_the_first_edit_through_the_graph_detaches_it_and_leaves_the_callers_map_alone(name, edit):
    mine = StarPrefixes({"a": EX})
    g = StarGraph(prefixes=mine)
    edit(g)
    assert g.prefixes.external is None
    assert dict(mine) == {"a": EX}
    after = dict(g.prefixes)
    mine["late"] = EX + "late/"
    assert dict(g.prefixes) == after and "late" not in g.prefixes


def test_a_refused_write_does_not_detach():
    mine = StarPrefixes({"a": EX})
    g = StarGraph(prefixes=mine)
    with pytest.raises(ValueError):
        g.bind("1x", EX)
    with pytest.raises(ValueError):
        g.prefixes["ok"] = "not an iri"
    with pytest.raises(ValueError):
        g.prefixes.update({"fine": EX, "1x": EX})
    with pytest.raises(KeyError):
        del g.prefixes["absent"]
    assert g.prefixes.external is mine and dict(g.prefixes) == {"a": EX}
    g.bind("a", EX + "other/", override=False)  # nothing is written
    assert g.unbind("absent") is False and g.prefixes.external is mine


def test_two_graphs_given_the_same_map_follow_it_independently():
    mine = StarPrefixes({"a": EX})
    first, second = StarGraph(prefixes=mine), StarGraph(prefixes=mine)
    first.bind("n", EX + "n/")
    assert first.prefixes.external is None and second.prefixes.external is mine
    mine["m"] = EX + "m/"
    assert "m" in second.prefixes and "m" not in first.prefixes and "n" not in second.prefixes


def test_a_map_can_follow_a_map_that_follows_a_map():
    root = StarPrefixes({"a": EX})
    middle = StarPrefixes._following(root)
    leaf = StarPrefixes._following(middle)
    assert leaf.external is middle and middle.external is root and dict(leaf) == {"a": EX}
    root["b"] = EX + "b/"
    assert dict(leaf) == dict(middle) == {"a": EX, "b": EX + "b/"}
    leaf["c"] = EX + "c/"
    assert leaf.external is None and middle.external is root and "c" not in middle
    middle["d"] = EX + "d/"
    assert middle.external is None and "d" not in root and "d" not in leaf


def test_a_dict_assigned_to_prefixes_becomes_a_new_internal_star_prefixes():
    mine = StarPrefixes({"a": EX})
    g = StarGraph(prefixes=mine)
    given = {"x": "http://x/"}
    g.prefixes = given
    assert isinstance(g.prefixes, StarPrefixes) and dict(g.prefixes) == given and g.prefixes.external is None
    given["y"] = "http://y/"
    assert "y" not in g.prefixes


def test_a_dataset_and_its_views_share_the_datasets_map_and_a_view_refuses_assignment():
    d = StarDataset(prefixes={"a": EX})
    view = d.graph(ox.NamedNode(EX + "g"))
    mine = StarPrefixes({"b": EX + "b/"})
    d.prefixes = mine
    assert d.prefixes.external is mine and view.prefixes is d.prefixes and d.default_graph.prefixes is d.prefixes
    with pytest.raises(AttributeError, match="taken from a dataset.*assign them on the dataset"):
        view.prefixes = StarPrefixes({"c": EX})
    held = d.prefixes
    with pytest.raises(ValueError):
        d.prefixes = {"ok": EX, "1x": EX}
    assert d.prefixes is held and dict(view.prefixes) == {"b": EX + "b/"}
    with pytest.raises(TypeError):
        d.prefixes = 5


def test_an_edit_through_a_view_detaches_the_datasets_map_and_not_the_callers():
    mine = StarPrefixes({"a": EX})
    d = StarDataset(prefixes=mine)
    view = d.graph(ox.NamedNode(EX + "g"))
    other = d.default_graph
    assert d.prefixes.external is mine
    mine["m"] = EX + "m/"
    assert "m" in view.prefixes
    view.bind("n", EX + "n/")
    assert d.prefixes.external is None and view.prefixes is d.prefixes and other.prefixes is d.prefixes
    assert "n" in d.prefixes and "n" in other.prefixes and "m" in d.prefixes
    assert dict(mine) == {"a": EX, "m": EX + "m/"}
    mine["late"] = EX
    assert "late" not in d.prefixes


def test_copy_follows_the_same_external_map_or_copies_the_bindings():
    mine = StarPrefixes({"a": EX})
    for given in (StarGraph(prefixes=mine), StarDataset(prefixes=mine)):
        for duplicate in (given.copy(), copy.copy(given), copy.deepcopy(given)):
            assert duplicate.prefixes is not given.prefixes and duplicate.prefixes.external is mine
    mine["b"] = EX + "b/"
    assert "b" in StarGraph(prefixes=mine).copy().prefixes
    own = StarGraph(prefixes={"a": EX})  # a dict: internal, so the copy gets its own bindings
    duplicate = own.copy()
    assert duplicate.prefixes is not own.prefixes and duplicate.prefixes.external is None and dict(duplicate.prefixes) == {"a": EX}
    duplicate.bind("b", EX + "b/")
    assert "b" not in own.prefixes
    detached = StarGraph(prefixes=mine)
    detached.bind("n", EX + "n/")
    twin = detached.copy()
    assert twin.prefixes.external is None and dict(twin.prefixes) == dict(detached.prefixes)
    assigned = StarGraph()
    assigned.prefixes = mine
    assert assigned.copy().prefixes.external is mine and copy.copy(assigned).prefixes.external is mine
    d = StarDataset(prefixes=mine)
    assert d.graph(ox.NamedNode(EX + "g")).copy().prefixes.external is mine  # a view copy follows what the dataset follows
    plain = StarDataset(prefixes={"a": EX})
    view_copy = plain.graph(ox.NamedNode(EX + "g")).copy()
    assert view_copy.prefixes is not plain.prefixes and view_copy.prefixes.external is None


def test_pickle_writes_plain_bindings_and_a_loaded_graph_is_internal():
    import pickle

    mine = StarPrefixes({"a": EX})
    g = StarGraph(prefixes=mine)
    loaded = pickle.loads(pickle.dumps(g))
    assert loaded.prefixes.external is None and dict(loaded.prefixes) == {"a": EX}
    assert pickle.loads(pickle.dumps(g.prefixes)).external is None


def test_reads_of_a_following_graph_show_the_callers_live_bindings():
    mine = StarPrefixes({"a": EX})
    g = StarGraph(prefixes=mine)
    g.add((ox.NamedNode(EX + "x"), ox.NamedNode(EX + "p"), ox.NamedNode(EX + "y")))
    assert g.prefixes.qname(ox.NamedNode(EX + "x")) == "a:x"
    mine.bind("a", "http://elsewhere/")
    mine.bind("e", EX)
    assert g.qname(ox.NamedNode(EX + "x")) == "e:x" and g.prefixes.header() == mine.header()
    assert g.prefixes.to_table() == mine.to_table() and g.prefixes.to_csv() == mine.to_csv() and g.prefixes.to_json() == mine.to_json()
    assert f"PREFIX e: <{EX}>" in g.serialize(format="turtle") or "e:x" in g.serialize(format="turtle")
    assert g.prefixes.external is mine


def test_prefixes_are_edited_through_the_star_prefixes_and_a_view_sees_it():
    d = StarDataset()
    view = d.graph(ox.NamedNode(EX + "g"))
    assert view.prefixes is d.prefixes
    d.prefixes["b"] = EX + "b/"
    view.prefixes.bind("c", EX + "c/")
    view.prefixes.update({"e": EX + "e/"})
    assert {"b", "c", "e"} <= set(d.prefixes)
    del d.prefixes["b"]
    view.bind("f", EX + "f/")
    assert "b" not in view.prefixes and "f" in d.prefixes
    d.prefixes.clear()
    assert not view.prefixes


def test_a_dict_is_accepted_when_the_graph_is_made():
    assert isinstance(StarGraph(prefixes={"a": EX}).prefixes, StarPrefixes)
    assert isinstance(StarDataset(prefixes={"a": EX}).prefixes, StarPrefixes)
    g = pickle.loads(pickle.dumps(StarGraph(prefixes={"a": EX})))
    assert g.prefixes["a"] == EX and copy.copy(g).prefixes is not g.prefixes
