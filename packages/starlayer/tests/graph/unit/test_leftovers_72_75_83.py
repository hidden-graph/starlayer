"""Leftovers of GitHub issues #72 (triple-term encoding, isomorphism, skolemize), #75 (native dirLangString
and blank-node labels) and #83 (resolve_imports, RDF closure)."""

from tests.support.loaders import as_test_loader, resolve_with
import warnings

import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph, isomorphic
from starlayer.graph.entailment import ENTAILMENT
from tests.support.terms import OWL, RDF
from tests.support.entailment import entail

warnings.simplefilter("ignore")
E = lambda n: ox.NamedNode("http://e/" + n)  # noqa: E731


def Literal(value, lang=None):  # noqa: N802
    return ox.Literal(value, language=lang)


def TripleTerm(s, p, o):  # noqa: N802
    return ox.Triple(s, p, o)


BNode = ox.BlankNode


def DirLangString(text, lang, direction):  # noqa: N802
    return ox.Literal(text, language=lang, direction=ox.BaseDirection.LTR if direction == "ltr" else ox.BaseDirection.RTL)


@pytest.fixture
def native():
    # every StarGraph is a native Oxigraph store now
    return StarGraph


# --- #72 ---

def test_remove_of_last_use_drops_the_triple_term_and_its_encoding():
    tt = ox.Triple(E("a"), E("p"), E("b"))
    g = StarGraph()
    g.add((E("s"), E("q"), tt))
    g.remove((E("s"), E("q"), tt))
    g.add((E("s"), E("p"), E("o")))
    h = StarGraph()
    h.add((E("s"), E("p"), E("o")))
    assert isomorphic(g, h) and isomorphic(h, g)
    assert list(g.triple_terms()) == [] and (None, None, (E("a"), E("p"), E("b"))) not in g
    assert len(list(g.triples((None, None, None)))) == 1


def test_remove_keeps_a_triple_term_still_used_and_cascades_to_nested_terms():
    inner = ox.Triple(E("a"), E("p"), E("b"))
    outer = ox.Triple(E("x"), E("r"), inner)
    g = StarGraph()
    g.add((E("s1"), E("q"), outer))
    g.add((E("s2"), E("q"), outer))
    g.remove((E("s1"), E("q"), outer))
    assert (None, None, (E("x"), E("r"), inner)) in g
    g.remove((E("s2"), E("q"), outer))
    assert list(g.triple_terms()) == []
    assert len(list(g.triples((None, None, None)))) == 0


def test_isomorphic_ignores_language_tag_case():
    g, h = StarGraph(), StarGraph()
    g.add((E("s"), E("p"), Literal("a", lang="en")))
    h.add((E("s"), E("p"), Literal("a", lang="EN")))
    assert isomorphic(g, h)
    g, h = StarGraph(), StarGraph()
    g.add((E("s"), E("p"), ox.Triple(E("a"), E("b"), Literal("a", lang="en"))))
    h.add((E("s"), E("p"), ox.Triple(E("a"), E("b"), Literal("a", lang="EN"))))
    assert isomorphic(g, h)


def test_skolemize_replaces_blank_nodes_inside_triple_terms_consistently():
    b = BNode("x1")
    g = StarGraph()
    g.add((E("x"), E("s"), b))
    g.add((E("y"), E("s"), ox.Triple(E("q"), E("r"), b)))
    sk = g.skolemize(authority="http://example.org")
    (skolem,) = [o for _, _, o in sk.triples((E("x"), E("s"), None))]
    assert isinstance(skolem, ox.NamedNode)
    (tt,) = [o for _, _, o in sk.triples((E("y"), E("s"), None))]
    assert tt == ox.Triple(E("q"), E("r"), skolem)
    assert isomorphic(sk.de_skolemize(), g)


def test_skolemize_triple_term_subject_position():
    g = StarGraph()
    g.add((E("x"), E("s"), ox.Triple(BNode("x1"), E("b"), E("c"))))
    (tt,) = [o for _, _, o in g.skolemize(authority="http://example.org").triples((None, None, None))]
    assert isinstance(tt.subject, ox.NamedNode)


# --- #75 ---

def test_dirlangstring_with_uppercase_tag_in_a_query_pattern_matches():
    g = StarGraph()
    g.add((E("b"), E("p"), DirLangString("x", "en", "ltr")))
    assert g.query('ASK {?s <http://e/p> "x"@EN--ltr}').askAnswer
    assert len(list(g.query('SELECT * {?s <http://e/p> "x"@EN--ltr}'))) == 1


@pytest.mark.parametrize("text", ["a\nb", "a\rb", "a\r\nb"])
def test_native_dirlangstring_with_line_breaks_round_trips(native, text):
    g = native()
    g.add((E("s"), E("p"), DirLangString(text, "en", "ltr")))
    assert list(g.objects(E("s"), E("p"))) == [DirLangString(text, "en", "ltr")]






# --- #83 ---

def test_resolve_imports_follows_imports_declared_on_a_different_ontology_iri():
    a = StarGraph()
    a.add((E("A"), RDF.type, OWL.Ontology))
    a.add((E("A"), OWL.imports, E("B")))

    def loader(iri):
        h = StarGraph()
        if iri == E("B"):
            h.add((E("B"), RDF.type, OWL.Ontology))  # the imported IRI must be a subject (the import rule)
            h.add((E("B-ont"), RDF.type, OWL.Ontology))
            h.add((E("B-ont"), OWL.imports, E("C")))
            h.add((E("x"), E("p"), E("y")))
            return h
        if iri == E("C"):
            h.add((E("C"), RDF.type, OWL.Ontology))
            h.add((E("z"), E("p"), E("w")))
            return h
        return None

    r = resolve_with(a, as_test_loader(loader))
    assert (E("z"), E("p"), E("w")) in r
    assert set(resolve_with(r, as_test_loader(loader))) == set(r)


def test_infer_rdf_is_a_closure():
    g = StarGraph()
    g.add((E("a"), E("p"), E("b")))
    f = entail(g, ENTAILMENT.RDF).infer()
    assert (RDF.type, RDF.type, RDF.Property) in f
    assert set(entail(f, ENTAILMENT.RDF).infer()) == set(f)


def test_skolemize_needs_an_authority_and_uses_the_well_known_path():
    g = StarGraph()
    g.add((E("x"), E("s"), BNode("x1")))
    with pytest.raises(TypeError, match="authority"):
        g.skolemize()
    (o,) = [o for _, _, o in g.skolemize(authority="http://example.org").triples((None, None, None))]
    assert o.value.startswith("http://example.org/.well-known/genid/")
    (o,) = [o for _, _, o in g.skolemize(authority="http://example.org", basepath="/ids/").triples((None, None, None))]
    assert o.value.startswith("http://example.org/ids/")
