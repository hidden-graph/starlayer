"""``StarLayerGraph._objects_list`` / ``_subjects_list`` (the SHACL engine's path reads) give what ``objects`` / ``subjects`` give."""

import pyoxigraph as ox
import pytest

from starlayer.graph import StarLayerDataset, StarLayerGraph

A, B, C, P, Q = (ox.NamedNode(f"urn:x:{n}") for n in "abcpq")
BN = ox.BlankNode("bn")
LIT = ox.Literal("v")


def _graph():
    g = StarLayerGraph()
    for t in [(A, P, B), (A, P, LIT), (A, P, BN), (A, Q, C), (BN, P, B), (C, P, B)]:
        g.add(t)
    return g


@pytest.mark.parametrize("subject", [A, BN, C, B, LIT, None])
@pytest.mark.parametrize("predicate", [P, Q, None])
def test_objects_list_matches_objects(subject, predicate):
    g = _graph()
    assert sorted(map(str, g._objects_list(subject, predicate))) == sorted(map(str, g.objects(subject, predicate)))


@pytest.mark.parametrize("obj", [B, LIT, BN, A, None])
@pytest.mark.parametrize("predicate", [P, Q, None])
def test_subjects_list_matches_subjects(obj, predicate):
    g = _graph()
    assert sorted(map(str, g._subjects_list(predicate, obj))) == sorted(map(str, g.subjects(predicate, obj)))


def test_a_union_counts_a_triple_held_by_two_graphs_once():
    ds = StarLayerDataset(default_union=True)
    for name in (ox.NamedNode("urn:g:1"), ox.NamedNode("urn:g:2")):
        ds.store.add(ox.Quad(A, P, B, name))
    assert list(ds._objects_list(A, P)) == list(ds.objects(A, P)) == [B]
    assert list(ds._subjects_list(P, B)) == list(ds.subjects(P, B)) == [A]


def test_a_wrapper_that_forwards_attributes_still_records_a_path_step():
    """``RecordingGraph`` forwards what it does not define; a path step must go through its own ``objects`` / ``subjects``, not the forwarded lean read."""
    from starlayer.shacl.engine.paths import Path, _step
    from starlayer.shacl.engine.reads import RecordingGraph

    rec = RecordingGraph(_graph())
    with rec.recording() as forward:
        assert _step(rec, Path("pred", iri=Q), A) == [C]
    assert forward == {(A, Q, C)}
    with rec.recording() as inverse:
        assert _step(rec, Path("inverse", args=(Path("pred", iri=Q),)), C) == [A]
    assert inverse == {(A, Q, C)}
