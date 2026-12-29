"""A constraint component is built once per shape, not once per focus node (slow parts hunt, sh:in over many nodes)."""

import pyoxigraph as ox
from starlayer.graph import StarGraph
from starlayer.shacl import validate
from starlayer.shacl.engine.terms import text

P = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
N = 40


def _graph(ttl):
    g = StarGraph()
    g.parse(data=ttl, format="turtle")
    return g


def _shapes(list_size):
    members = " ".join(f'"v{i}"' for i in range(list_size))
    return _graph(P + f"ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:in ( {members} ) ] .")


def _data(bad_every=None):
    lines = []
    for i in range(N):
        value = "bad" if bad_every and i % bad_every == 0 else "v1"
        lines.append(f'ex:n{i} a ex:C ; ex:p "{value}" .')
    return _graph(P + "\n".join(lines))


def test_results_are_unchanged_by_reusing_the_component():
    result = validate(data_graph=_data(bad_every=4), shacl_graph=_shapes(30), meta_shacl=False)
    assert not result.conforms
    focus_nodes = {text(o) for o in result.report_graph.objects(None, ox.NamedNode("http://www.w3.org/ns/shacl#focusNode"))}
    assert focus_nodes == {f"http://example.org/n{i}" for i in range(0, N, 4)}


def test_a_changed_shapes_graph_is_not_served_from_an_earlier_run():
    data = _data()
    assert validate(data_graph=data, shacl_graph=_shapes(30), meta_shacl=False).conforms
    narrower = _graph(P + 'ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:in ( "other" ) ] .')
    assert not validate(data_graph=data, shacl_graph=narrower, meta_shacl=False).conforms
