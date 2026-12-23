"""A query the RDF / RDFS rewrite cannot answer exactly runs on the kept entailed copy, the one the OWL regimes and SHACL use.

The cases (``sparql/sqe/entailment.py::rewrite_is_exact``): a property path, under RDFS a triple term in a pattern, and ``SELECT *`` /
``DESCRIBE *`` with no variable. Every answer is held to ``infer()`` followed by the plain query.
"""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarEntailment, StarGraph
from starlayer.graph.entailment import cache
from starlayer.graph.entailment.infer import ENTAILMENT
from starlayer.sparql.sqe.entailment import rewrite_for_entailment, rewrite_is_exact
from starlayer.sparql.star_query import StarQuery
from tests.support.entailment import entail

EX = "http://example.org/"
P = ("PREFIX ex: <http://example.org/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> "
     "PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> ")
DATA = """@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Manager rdfs:subClassOf ex:Employee . ex:Employee rdfs:subClassOf ex:Person .
ex:supervises rdfs:domain ex:Manager ; rdfs:subPropertyOf ex:worksWith .
ex:alice a ex:Manager . ex:carol ex:supervises ex:dave . ex:eve ex:p ex:Employee .
ex:report ex:says <<( ex:alice ex:worksFor ex:acme )>> .
"""

PATH_QUERIES = [
    "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }",
    "SELECT ?x ?c WHERE { ?x a/rdfs:subClassOf* ?c }",
    "SELECT ?x ?c WHERE { ?c ^a ?x }",
    "SELECT ?x ?y WHERE { ?x ex:worksWith+ ?y }",
    "SELECT ?x ?y WHERE { ?x !ex:nothing ?y }",
    "SELECT ?x WHERE { ?x a ex:Employee . FILTER EXISTS { ?x ex:worksWith|a ?z } }",
    "SELECT ?x WHERE { { SELECT ?x WHERE { ?x (a|ex:p) ex:Person } } }",
]


def _graph() -> StarGraph:
    g = StarGraph()
    g.parse(data=DATA, format="turtle")
    return g


def _rows(res) -> list:
    return sorted(tuple(getattr(r[v], "value", str(r[v])) for v in res.vars) for r in res)


def _builds(monkeypatch) -> list:
    out: list = []
    real = cache.build_entailed_copy

    def counting(*a, **kw):
        out.append(1)
        return real(*a, **kw)

    monkeypatch.setattr(cache, "build_entailed_copy", counting)
    return out


@pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS], ids=["RDF", "RDFS"])
@pytest.mark.parametrize("query", PATH_QUERIES)
def test_a_path_query_answers_what_infer_then_the_plain_query_answers(regime, query):
    g = _graph()
    assert _rows(entail(g, regime).query(P + query)) == _rows(entail(g, regime).infer().query(P + query))


def test_the_alternative_path_finds_the_entailed_answer_under_rdfs():
    g = _graph()
    q = P + "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }"
    assert _rows(g.query(q)) == [(EX + "eve",)]
    assert _rows(entail(g, ENTAILMENT.RDFS).query(q)) == [(EX + "alice",), (EX + "carol",), (EX + "eve",)]


def test_a_path_that_cannot_reach_rdf_type_stays_on_the_rewrite_under_rdf(monkeypatch):
    builds = _builds(monkeypatch)
    g = _graph()
    assert len(list(entail(g, ENTAILMENT.RDF).query(P + "SELECT ?x WHERE { ?x ex:p+ ?y }"))) == 1
    assert builds == []
    entail(g, ENTAILMENT.RDF).query(P + "SELECT ?x WHERE { ?x a|ex:p ?y }")
    assert len(builds) == 1


@pytest.mark.parametrize("regime", [ENTAILMENT.RDF, ENTAILMENT.RDFS], ids=["RDF", "RDFS"])
def test_select_star_and_describe_star_without_a_variable_use_the_copy(regime):
    g = _graph()
    ask = P + "SELECT * WHERE { ex:alice a ex:Person }"
    assert len(list(entail(g, regime).query(ask))) == len(list(entail(g, regime).infer().query(ask)))
    d = P + "DESCRIBE * WHERE { ex:alice a ex:Person }"
    assert len(entail(g, regime).query(d)) == len(entail(g, regime).infer().query(d))


def test_a_triple_term_in_a_pattern_uses_the_copy_under_rdfs_only():
    q = P + "SELECT ?w WHERE { ex:report ex:says <<( ex:alice ex:worksFor ?w )>> }"
    assert rewrite_is_exact(q, ENTAILMENT.RDFS) is False
    assert rewrite_is_exact(q, ENTAILMENT.RDF) is True
    g = _graph()
    assert _rows(entail(g, ENTAILMENT.RDFS).query(q)) == _rows(entail(g, ENTAILMENT.RDFS).infer().query(q)) == [(EX + "acme",)]


def test_a_service_body_and_a_construct_template_are_not_judged():
    assert rewrite_is_exact(P + "SELECT ?x WHERE { SERVICE <http://x/s> { ?x (a|ex:p) ex:C } }", ENTAILMENT.RDFS)
    assert rewrite_is_exact(P + "CONSTRUCT { ?x ex:q <<( ex:a ex:b ex:c )>> } WHERE { ?x a ex:Employee }", ENTAILMENT.RDFS)


def test_a_query_the_rewrite_handles_builds_no_copy(monkeypatch):
    builds = _builds(monkeypatch)
    g = _graph()
    assert _rows(entail(g, ENTAILMENT.RDFS).query(P + "SELECT ?x WHERE { ?x a ex:Employee }")) == [(EX + "alice",), (EX + "carol",)]
    assert builds == []


def test_the_copy_is_kept_and_rebuilt_after_a_write(monkeypatch):
    builds = _builds(monkeypatch)
    g = _graph()
    q = P + "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }"
    rdfs = StarEntailment(ENTAILMENT.RDFS)
    entail(g, rdfs).query(q)
    entail(g, rdfs).query(q)
    assert len(builds) == 1
    g.update(P + "INSERT DATA { ex:frank a ex:Manager }")
    assert (EX + "frank",) in _rows(entail(g, rdfs).query(q))
    assert len(builds) == 2
    rdfs.cache = "drop"  # the copies made under "auto" go with the change
    entail(g, rdfs).query(q)
    assert len(builds) == 3  # nothing kept: built for the call alone
    entail(g, rdfs).query(q)
    assert len(builds) == 4


def test_two_path_queries_share_one_copy(monkeypatch):
    builds = _builds(monkeypatch)
    g = _graph()
    entail(g, ENTAILMENT.RDFS).query(P + "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }")
    entail(g, ENTAILMENT.RDFS).query(P + "SELECT * WHERE { ex:alice a ex:Person }")
    assert len(builds) == 1


@pytest.mark.parametrize("kwargs", [{"engine": "rustdl"}, {"timeout": 5}])
def test_engine_and_timeout_are_ignored_for_a_path_query(kwargs):
    text = P + "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }"
    expected = list(entail(_graph(), ENTAILMENT.RDFS).query(text))
    assert list(entail(_graph(), StarEntailment(ENTAILMENT.RDFS, **kwargs)).query(text)) == expected


def test_a_bad_cache_raises_for_a_path_query():
    with pytest.raises(ValueError):
        entail(_graph(), StarEntailment(ENTAILMENT.RDFS, cache="sometimes")).query(P + "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }")


def test_too_deep_a_query_is_still_a_limit_error():
    text = "SELECT ?x WHERE { " + "{ " * 3000 + "?x a ?c" + " }" * 3000 + " }"
    with pytest.raises(ExecutionError) as caught:
        entail(_graph(), ENTAILMENT.RDFS).query(text)
    assert caught.value.kind == "limit"


def test_the_rewrite_called_directly_still_raises_unsupported():
    with pytest.raises(ExecutionError) as caught:
        rewrite_for_entailment("SELECT * WHERE { <http://a> <http://b> <http://c> }", ENTAILMENT.RDFS)
    assert caught.value.kind == "unsupported"


def test_star_query_finds_the_entailed_answer_through_a_path():
    q = StarQuery(P + "SELECT ?x WHERE { ?x (a|ex:p) ex:Employee }", entailment=ENTAILMENT.RDFS)
    assert _rows(q.query(_graph())) == [(EX + "alice",), (EX + "carol",), (EX + "eve",)]
