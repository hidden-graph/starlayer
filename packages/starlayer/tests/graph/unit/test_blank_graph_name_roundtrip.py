"""#219: a graph named by a blank node keeps its (document-scoped) name through trig and nquads."""
import pyoxigraph as ox
import pytest

from starlayer.graph import StarLayerDataset

E = lambda x: ox.NamedNode("http://e/" + x)


def _names(ds):
    return {q.graph_name for q in ds.ox.quads_for_pattern(None, None, None, None)}


@pytest.mark.parametrize("fmt", ["trig", "nquads"])
def test_blank_node_graph_name_round_trip(fmt):
    d = StarLayerDataset()
    for g in (ox.BlankNode("g"), E("ig"), ox.DefaultGraph()):
        d.ox.add(ox.Quad(E("s"), E("p"), E("o"), g))
    text = d.serialize(format=fmt)
    e = StarLayerDataset()
    e.parse(data=text, format=fmt)
    names = _names(e)
    assert len(names) == 3 and E("ig") in names and ox.DefaultGraph() in names
    (blank,) = [n for n in names if isinstance(n, ox.BlankNode)]
    assert blank != ox.BlankNode("g")  # relabelled: labels are scoped to the document


def test_anonymous_blank_graph_label_parses():
    e = StarLayerDataset()
    e.parse(data="[] { <http://e/s> <http://e/p> <http://e/o> }", format="trig")
    (n,) = _names(e)
    assert isinstance(n, ox.BlankNode)
