"""An empty named graph survives a TriG round trip (starlayer #218); N-Quads cannot hold one."""

import io

import pyoxigraph as ox
import pytest
from starlayer import StarLayerDataset as D
from starlayer.graph.trig_empty import empty_graph_names

G, H, K = (ox.NamedNode(f"http://e/{n}") for n in "ghk")


def _names(d):
    return sorted(str(g.identifier) for g in d.graphs())


def _dataset():
    d = D()
    d.graph(G)
    d.graph(H).add((ox.NamedNode("http://e/a"), ox.NamedNode("http://e/p"), ox.Literal("x")))
    d.graph(K)
    d.add((ox.NamedNode("http://e/s"), ox.NamedNode("http://e/p"), ox.Literal("y")))
    return d


@pytest.mark.parametrize("fmt", ["trig", "flat"])
def test_empty_named_graph_round_trips(fmt):
    d = _dataset()
    text = d.serialize(format=fmt)
    assert "http://e/g" in text
    back = D()
    back.parse(data=text, format="trig")
    assert _names(back) == _names(d)
    assert set(back.ox.named_graphs()) == {G, H, K}
    assert len(back.graph(H)) == 1 and len(back.graph(G)) == 0
    assert len(back) == 2


def test_only_empty_graph_and_empty_dataset():
    d = D()
    d.graph(G)
    assert d.serialize(format="trig").strip() == "GRAPH <http://e/g> {}"
    assert D().serialize(format="trig") == ""


@pytest.mark.parametrize("source", ["data", "stream", "file"])
def test_parse_inputs(source, tmp_path):
    text = "@prefix e: <http://e/> .\ne:g {}\n"
    d = D()
    if source == "data":
        d.parse(data=text, format="trig")
    elif source == "stream":
        d.parse(file=io.BytesIO(text.encode()), format="trig")
    else:
        p = tmp_path / "x.trig"
        p.write_text(text)
        d.parse(str(p))
    assert set(d.ox.named_graphs()) == {G}


def test_parse_forms_and_non_graphs():
    text = (
        '@base <http://e/> . PREFIX e: <http://e/>\n'
        '# GRAPH <http://e/no> {}\n'
        '<g> {}\nGRAPH e:h { # note\n }\nGRAPH _:b {}\n[] {}\n{}\n'
        'e:s e:p "text { } here" .\nGRAPH e:k { e:s e:p e:o {| e:q 1 |} }\n'
    )
    assert empty_graph_names(text) == ["http://e/g", "http://e/h"]
    d = D()
    d.parse(data=text, format="trig")
    assert {g.value for g in d.ox.named_graphs() if isinstance(g, ox.NamedNode)} == {"http://e/g", "http://e/h", "http://e/k"}


def test_nquads_drops_the_empty_graph():
    d = _dataset()
    back = D()
    back.parse(data=d.serialize(format="nquads"), format="nquads")
    assert set(back.ox.named_graphs()) == {H}  # inherent to N-Quads: it has no way to say an empty graph
