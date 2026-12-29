"""A dataset given as the data graph is read as one graph the way it says (its ``default_union``: the union of its graphs, or the default graph only);
``validate_each`` validates the graphs of a dataset one by one whatever ``default_union`` says."""

from __future__ import annotations

import pyoxigraph as ox
import pytest
from starlayer.graph import StarDataset, StarGraph
from starlayer.shacl import StarShacl, validate, validate_each

PREFIXES = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
GOOD, BAD = ox.NamedNode("http://g/good"), ox.NamedNode("http://g/bad")

SHAPES = PREFIXES + "ex:S a sh:NodeShape ; sh:targetClass ex:P ; sh:property [ sh:path ex:v ; sh:minCount 1 ] ."


def _shapes() -> StarGraph:
    g = StarGraph()
    g.parse(data=SHAPES, format="turtle")
    return g


def _dataset(default_union: bool) -> StarDataset:
    dataset = StarDataset(default_union=default_union)
    dataset.graph(GOOD).parse(data=PREFIXES + "ex:a a ex:P ; ex:v 1 .", format="turtle")
    dataset.graph(BAD).parse(data=PREFIXES + "ex:b a ex:P .", format="turtle")
    return dataset


@pytest.mark.parametrize("default_union,conforms", [(True, False), (False, True)])
def test_a_dataset_is_validated_as_one_graph_the_way_it_says(default_union: bool, conforms: bool) -> None:
    assert validate(data_graph=_dataset(default_union), shacl_graph=_shapes(), meta_shacl=False).conforms is conforms  # the data sit in named graphs: False sees the empty default graph


def test_a_violation_that_needs_triples_of_two_graphs_is_found_only_in_the_union() -> None:
    dataset = StarDataset(default_union=True)
    dataset.graph(GOOD).parse(data=PREFIXES + "ex:a a ex:P .", format="turtle")  # the type
    dataset.graph(BAD).parse(data=PREFIXES + "ex:a ex:v 1 .", format="turtle")  # the value
    assert validate(data_graph=dataset, shacl_graph=_shapes(), meta_shacl=False).conforms  # together the node conforms
    per_graph = validate_each(dataset=dataset, shacl_graph=_shapes(), meta_shacl=False)
    assert {name: r.conforms for name, r in per_graph.items()} == {GOOD: False, BAD: True}  # alone, one of them does not


def test_validate_each_validates_the_graphs_of_a_dataset_alone() -> None:
    results = validate_each(dataset=_dataset(False), shacl_graph=_shapes(), meta_shacl=False)
    assert {name: r.conforms for name, r in results.items()} == {BAD: False, GOOD: True}
    assert list(results) == [BAD, GOOD]  # in a fixed order (by name)


def test_validate_each_includes_the_default_graph_only_when_it_holds_triples() -> None:
    dataset = _dataset(True)
    assert None not in validate_each(dataset=dataset, shacl_graph=_shapes(), meta_shacl=False)
    dataset.default_graph.parse(data=PREFIXES + "ex:c a ex:P ; ex:v 2 .", format="turtle")
    results = validate_each(dataset=dataset, shacl_graph=_shapes(), meta_shacl=False)
    assert list(results)[0] is None and results[None].conforms


def _graph() -> StarGraph:
    graph = StarGraph()
    graph.parse(data=PREFIXES + "ex:a a ex:P ; ex:v 1 .", format="turtle")
    return graph


def _each_arguments() -> dict[str, object]:
    graph = _graph()
    return {
        "a list": [graph, graph],
        "a tuple": (graph, graph),
        "a dict": {"one": graph},
        "a generator": (g for g in (graph,)),
        "a StarGraph": graph,
    }


@pytest.mark.parametrize("name", list(_each_arguments()))
def test_validate_each_refuses_what_is_not_a_dataset(name: str) -> None:
    argument = _each_arguments()[name]
    with pytest.raises(TypeError, match=r"validate_each\(\) takes a dataset") as caught:
        validate_each(dataset=argument, shacl_graph=_shapes(), meta_shacl=False)
    assert "StarDataset" in str(caught.value) and "validate(data_graph=graph, shacl_graph=...)" in str(caught.value)
    with pytest.raises(TypeError, match="dataset"):
        StarShacl(_shapes()).validate_each(argument)


def test_validate_each_refuses_an_rdflib_graph_naming_the_conversion() -> None:
    rdflib = pytest.importorskip("rdflib")
    with pytest.raises(TypeError, match=r"dataset.*from_rdflib"):
        validate_each(dataset=rdflib.Graph(), shacl_graph=_shapes(), meta_shacl=False)
    with pytest.raises(TypeError, match=r"dataset.*from_rdflib"):
        validate_each(dataset=rdflib.Dataset(), shacl_graph=_shapes(), meta_shacl=False)


def test_validate_each_takes_a_pyoxigraph_store_as_a_dataset() -> None:
    dataset = _dataset(True)
    results = validate_each(dataset=dataset.store, shacl_graph=_shapes(), meta_shacl=False)
    assert {k: r.conforms for k, r in results.items()} == {BAD: False, GOOD: True}


def test_validate_each_keys_a_default_graph_with_triples_by_none() -> None:
    dataset = _dataset(True)
    dataset.default_graph.parse(data=PREFIXES + "ex:c a ex:P ; ex:v 2 .", format="turtle")
    results = validate_each(dataset=dataset, shacl_graph=_shapes(), meta_shacl=False)
    assert list(results) == [None, BAD, GOOD] and results[None].conforms


def test_the_method_form_equals_the_function() -> None:
    dataset = _dataset(True)
    function = validate_each(dataset=dataset, shacl_graph=_shapes(), meta_shacl=False)
    method = StarShacl(_shapes(), meta_shacl=False).validate_each(dataset)
    assert list(method) == list(function)
    assert {k: r.conforms for k, r in method.items()} == {k: r.conforms for k, r in function.items()}
    assert {k: r.report_text for k, r in method.items()} == {k: r.report_text for k, r in function.items()}


def test_the_method_form_reads_a_bound_dataset_by_default() -> None:
    processor = StarShacl(_shapes(), meta_shacl=False)
    assert set(processor.validate_each(_dataset(True))) == {GOOD, BAD}
