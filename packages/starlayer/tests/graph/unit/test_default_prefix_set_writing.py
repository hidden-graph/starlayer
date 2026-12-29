"""The writers (``serialize``, ``to_json``, ``to_table``, ``to_csv``) fall back on ``DEFAULT_PREFIX_SET`` and never bind it."""

import json

import pyoxigraph as ox
import pytest

from starlayer import StarDataset, StarGraph, StarPrefixSet
from starlayer.graph import DEFAULT_PREFIX_SET

EX = "http://example.org/"
OTHER = "http://other.example/"
A, P, B = (ox.NamedNode(EX + x) for x in "apb")


@pytest.fixture
def defaults():
    """``ex`` and an unused ``zz`` bound in the defaults; the defaults are restored as they were afterwards."""
    saved = dict(DEFAULT_PREFIX_SET)
    DEFAULT_PREFIX_SET.clear()
    DEFAULT_PREFIX_SET.update({"ex": EX, "zz": "http://unused.example/"})
    try:
        yield DEFAULT_PREFIX_SET
    finally:
        DEFAULT_PREFIX_SET.clear()
        DEFAULT_PREFIX_SET.update(saved)


def _graph() -> StarGraph:
    return StarGraph().parse(data="ex:a ex:p ex:b .", format="turtle")


def test_a_default_prefix_is_written_and_declared_alone(defaults):
    g = _graph()
    assert dict(g.prefixes) == {}
    assert g.serialize(format="turtle") == f"@prefix ex: <{EX}> .\n\nex:a ex:p ex:b .\n"
    assert "zz" not in g.serialize(format="turtle", only_used=True)
    assert dict(g.prefixes) == {}


def test_the_flat_writer_declares_only_the_used_default(defaults):
    out = _graph().serialize(format="flat")
    assert f"@prefix ex: <{EX}> ." in out and "zz:" not in out and "ex:a ex:p ex:b" in out


def test_an_own_prefix_of_the_same_name_wins(defaults):
    g = StarGraph(prefixes={"ex": OTHER})
    g.add((A, P, B))
    out = g.serialize(format="turtle", only_used=False)
    assert f"@prefix ex: <{OTHER}> ." in out and EX in out and "ex:a" not in out  # the default ex is not mixed in
    assert f"<{EX}a>" in out


def test_an_own_prefix_for_the_same_namespace_under_another_name_wins(defaults):
    g = StarGraph(prefixes={"mine": EX})
    g.add((A, P, B))
    for fmt in ("turtle", "flat"):
        out = g.serialize(format=fmt)
        assert "mine:a mine:p mine:b" in out and "ex:" not in out and "@prefix ex:" not in out


def test_an_own_prefix_beats_a_longer_default_namespace(defaults):
    DEFAULT_PREFIX_SET.bind("exa", EX + "a")
    g = StarGraph(prefixes={"mine": EX})
    g.add((A, P, B))
    assert "mine:a" in g.serialize(format="turtle") and "exa:" not in g.serialize(format="turtle")


def test_only_used_declares_the_own_prefixes_that_are_used_and_the_used_defaults(defaults):
    g = StarGraph(prefixes={"unusedown": OTHER})
    g.add((A, P, B))
    assert g.serialize(format="turtle", only_used=False).startswith(f"@prefix unusedown: <{OTHER}> .\n@prefix ex: <{EX}> .\n")  # own first, then the default
    out = g.serialize(format="turtle")  # only_used is the default
    assert "unusedown" not in out and f"@prefix ex: <{EX}> ." in out and out == g.serialize(format="turtle", only_used=True)


def test_trig_for_a_dataset(defaults):
    d = StarDataset()
    d.parse(data="GRAPH ex:g { ex:a ex:p ex:b }", format="trig")
    assert dict(d.prefixes) == {}
    out = d.serialize(format="trig")
    assert f"@prefix ex: <{EX}> ." in out and "GRAPH ex:g" in out and "zz" not in out
    assert "ex:a ex:p ex:b" in d.serialize(format="flat")


def test_a_per_call_override_and_a_default_together(defaults):
    g = StarGraph()
    g.add((A, P, B))
    g.add((A, P, ox.NamedNode(OTHER + "c")))
    out = g.serialize(format="turtle", prefixes={"o": OTHER})
    assert f"@prefix o: <{OTHER}> ." in out and f"@prefix ex: <{EX}> ." in out and "o:c" in out and "ex:b" in out
    assert out.index("@prefix o:") < out.index("@prefix ex:")
    out = g.serialize(format="turtle", prefixes={"ex": OTHER})  # the call's own name wins over the default
    assert f"@prefix ex: <{OTHER}> ." in out and f"<{EX}a>" in out


def test_rdf_xml_declares_only_the_used_default(defaults):
    out = _graph().serialize(format="xml")
    assert f'xmlns:ex="{EX}"' in out and "xmlns:zz" not in out


def test_a_shared_set_graph_behaves_the_same(defaults):
    shared = StarPrefixSet({"mine": OTHER})
    g = StarGraph(prefixes=shared)
    g.add((A, P, B))
    out = g.serialize(format="turtle", only_used=False)
    assert f"@prefix ex: <{EX}> ." in out and "ex:a ex:p ex:b" in out and "mine" in out
    assert g.prefixes.readonly and dict(g.prefixes) == {"mine": OTHER}
    shared["ex"] = OTHER  # the shared set's own ex now wins over the default
    assert f"<{EX}a>" in g.serialize(format="turtle")


def test_query_results_abbreviate_with_the_defaults(defaults):
    g = _graph()
    rows = g.query("SELECT ?s ?o WHERE { ?s ex:p ?o }")
    assert "ex:a" in rows.to_table() and "ex:b" in rows.to_csv()
    assert json.loads(rows.to_json())["rows"][0]["s"] == "ex:a" if "rows" in json.loads(rows.to_json()) else "ex:a" in rows.to_json()
    assert EX not in rows.to_table(iris="full") or "ex:a" not in rows.to_table(iris="full")
    assert "ex:a" not in rows.to_json(iris="full") and "ex:a" not in rows.to_csv(iris="full")
    mapping = json.loads(rows.to_json(prefix_map=True))["prefixes"]
    assert mapping == {"ex": EX}  # zz is unused, so it is not listed
    assert dict(g.prefixes) == {}


def test_a_shacl_report_abbreviates_with_the_defaults(defaults):
    from starlayer.shacl import validate

    shapes = StarGraph().parse(
        data=f"""@prefix sh: <http://www.w3.org/ns/shacl#> .
        <{EX}S> a sh:NodeShape ; sh:targetNode <{EX}a> ; sh:property [ sh:path <{EX}p> ; sh:maxCount 0 ] .""",
        format="turtle",
    )
    report = validate(data_graph=_graph(), shacl_graph=shapes)
    assert "ex:a" in report.to_json() and "ex:p" in report.to_json()
    assert "ex:a" not in report.to_json(iris="full")
    assert json.loads(report.to_json(prefix_map=True))["prefixes"].get("ex") == EX
    assert "zz" not in json.loads(report.to_json(prefix_map=True))["prefixes"]


def test_an_empty_default_set_changes_nothing():
    assert not DEFAULT_PREFIX_SET
    g = StarGraph()
    g.add((A, P, B))
    assert g.serialize(format="turtle") == f"<{EX}a> <{EX}p> <{EX}b> .\n"
    assert f"<{EX}a>" in g.query("SELECT ?s WHERE { ?s ?p ?o }").to_table()
    g2 = StarGraph(prefixes={"ex": EX, "unused": OTHER})
    g2.add((A, P, B))
    assert g2.serialize(format="turtle", only_used=False) == f"@prefix ex: <{EX}> .\n@prefix unused: <{OTHER}> .\n\nex:a ex:p ex:b .\n"
    assert g2.serialize(format="turtle") == f"@prefix ex: <{EX}> .\n\nex:a ex:p ex:b .\n"
