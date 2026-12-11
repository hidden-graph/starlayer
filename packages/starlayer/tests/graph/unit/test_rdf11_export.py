"""``serialize(rdf_version="1.1")`` goes through the interop export: no triple term and no base-direction literal remain."""

from __future__ import annotations

import pytest
from starlayer.graph import StarLayerDataset, StarLayerGraph

REIFIES = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies>"
TTL = f'<http://e/r> {REIFIES} <<( <http://e/s> <http://e/p> <http://e/o> )>> . <http://e/s> <http://e/p> "x"@en--ltr .'


def test_rdf12_output_keeps_triple_terms() -> None:
    g = StarLayerGraph()
    g.parse(data=TTL, format="turtle")
    assert "<<(" in g.serialize(format="turtle")


def test_rdf11_output_has_no_triple_term_and_no_directional_literal() -> None:
    g = StarLayerGraph()
    g.parse(data=TTL, format="turtle")
    out = g.serialize(format="turtle", rdf_version="1.1")
    assert "<<(" not in out and "@en--ltr" not in out
    assert "PropositionForm" in out  # the basic encoding of the triple term


@pytest.mark.parametrize("fmt", ["nt", "turtle", "rdfxml"])
def test_rdf11_output_in_triple_formats(fmt: str) -> None:
    g = StarLayerGraph()
    g.parse(data=TTL, format="turtle")
    assert "<<(" not in g.serialize(format=fmt, rdf_version="1.1")


def test_rdf11_output_of_a_dataset_keeps_graph_names() -> None:
    d = StarLayerDataset()
    d.parse(data=f"<http://e/r> {REIFIES} <<( <http://e/s> <http://e/p> <http://e/o> )>> <http://e/g> .", format="nq")
    out = d.serialize(format="nq", rdf_version="1.1")
    assert "<<(" not in out and "<http://e/g>" in out


def test_unknown_version_is_refused() -> None:
    with pytest.raises(ValueError, match="rdf_version"):
        StarLayerGraph().serialize(format="turtle", rdf_version="1.3")


@pytest.mark.parametrize("fmt", ["nt", "turtle", "xml"])
def test_parse_rdf11_decodes_the_basic_encoding_back_to_the_graph(fmt: str) -> None:
    from starlayer.graph.compare import isomorphic

    g = StarLayerGraph()
    g.parse(data=TTL, format="turtle")
    back = StarLayerGraph()
    back.parse(data=g.serialize(format=fmt, rdf_version="1.1"), format=fmt, rdf_version="1.1")
    assert isomorphic(g, back)  # the triple term and the base-direction literal are both restored


def test_parse_rdf11_into_a_dataset_keeps_graph_names() -> None:
    d = StarLayerDataset()
    d.parse(data=f"<http://e/r> {REIFIES} <<( <http://e/s> <http://e/p> <http://e/o> )>> <http://e/g> .", format="nq")
    back = StarLayerDataset()
    back.parse(data=d.serialize(format="nq", rdf_version="1.1"), format="nq", rdf_version="1.1")
    assert back.serialize(format="nq", rdf_version="1.2") == d.serialize(format="nq", rdf_version="1.2")


def test_parse_without_rdf_version_leaves_the_encoding_as_triples() -> None:
    g = StarLayerGraph()
    g.parse(data=TTL, format="turtle")
    back = StarLayerGraph()
    back.parse(data=g.serialize(format="nt", rdf_version="1.1"), format="nt")
    assert "<<(" not in back.serialize(format="nt") and len(back) > len(g)


def test_parse_rdf11_refuses_a_malformed_encoding_and_adds_nothing() -> None:
    from starlayer.errors import FormatError

    g = StarLayerGraph()
    bad = ("_:a <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://www.w3.org/1999/02/22-rdf-syntax-ns#PropositionForm> .\n"
           "<http://e/s> <http://e/p> _:a .\n")
    with pytest.raises(FormatError):
        g.parse(data=bad, format="nt", rdf_version="1.1")
    assert len(g) == 0
    with pytest.raises(ValueError):
        g.parse(data=bad, format="nt", rdf_version="2.0")
