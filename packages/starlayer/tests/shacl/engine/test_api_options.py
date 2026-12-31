"""Options of ``shacl.engine.api.validate`` against the old validator on the same inline Turtle."""

from __future__ import annotations

import pytest
from pyoxigraph import Literal
from pyoxigraph import NamedNode as URIRef
from starlayer.graph import StarGraph
from starlayer.graph.entailment import ENTAILMENT
from starlayer.shacl import validate as old_validate
from starlayer.shacl.engine.api import validate as new_validate
from starlayer.shacl.engine.api import validate_each as new_validate_each
from starlayer.shacl.engine.terms import RDF, SH, XSD
from tests.support.errors import raises_kind

PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
EX = "http://example.org/"


def g(ttl: str, ident: str | None = None) -> StarGraph:
    graph = StarGraph(identifier=URIRef(ident)) if ident else StarGraph()
    graph.parse(data=PFX + ttl, format="turtle")
    return graph


def report_node(graph):
    return next(graph.subjects(RDF.type, SH.ValidationReport))


def activity_node(graph):
    """The sh:ShaclActivity that prov:generated the report: provenance is there, not on the report node."""
    n = next(graph.subjects(RDF.type, SH.ShaclActivity))
    assert (n, URIRef("http://www.w3.org/ns/prov#generated"), report_node(graph)) in graph
    return n


def record(result):
    """The results graph (report plus activity) of a result: ``ProvenanceReport.graph`` of the public report, or the same written from an engine ``Outcome``."""
    if getattr(result, "provenance", None) is not None and hasattr(result.provenance, "graph"):
        return result.provenance.graph
    from starlayer.shacl.engine.report import annotate_provenance

    info = result.provenance
    copy = StarGraph()
    copy.extend(list(result.report_graph.triples((None, None, None))))
    annotate_provenance(copy, data_graph_iri=info["data_graph_iri"], shapes_graph_iri=info["shapes_graph_iri"], configuration=info["configuration"],
                        specification_graph=info["specification_graph"], started_at=info["started_at"], ended_at=info["ended_at"])
    return copy


def results_of(graph):
    return len(list(graph.objects(report_node(graph), SH.result)))


SHAPES = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property [ sh:path ex:p ; sh:minCount 1 ; sh:message 'need p'@en, 'brauche p'@de ] ."
BAD = "ex:a a ex:T . ex:b a ex:T ."
GOOD = "ex:a a ex:T ; ex:p 1 ."


def both(data, shapes, **kw):
    old = old_validate(data_graph=g(data), shacl_graph=g(shapes), meta_shacl=False, follow_imports=False, **kw)
    return old, new_validate(g(data), g(shapes), **{k: v for k, v in kw.items() if k in NEW_KW})


NEW_KW = {"data_graph_iri", "shapes_graph_iri", "shapes_graph_resource", "abort_on_first"}


# --- provenance -----------------------------------------------------------------------------------------------------
def test_used_graphs_match_the_old_validator() -> None:
    kw = {"data_graph_iri": EX + "d", "shapes_graph_iri": EX + "s"}
    old, new = both(GOOD, SHAPES, provenance=True, **kw)
    for r in (record(old), record(new)):
        n = activity_node(r)
        assert not list(r.triples((report_node(r), SH.usedDataGraph, None)))
        assert set(r.objects(n, SH.usedDataGraph)) == {URIRef(EX + "d")}
        assert set(r.objects(n, SH.usedShapesGraph)) == {URIRef(EX + "s")}
    # both graph identities known, conforming: the Profiling sh:conformsToShapesGraph rule fired in both
    assert (URIRef(EX + "d"), SH.conformsToShapesGraph, URIRef(EX + "s")) in record(old)
    assert (URIRef(EX + "d"), SH.conformsToShapesGraph, URIRef(EX + "s")) in record(new)
    assert not list(old.report_graph.triples((None, SH.usedDataGraph, None))) and not list(new.report_graph.triples((None, SH.usedDataGraph, None)))  # the report graph holds none of it


def test_graph_identifier_is_the_fallback() -> None:
    old = old_validate(data_graph=g(GOOD, EX + "dd"), shacl_graph=g(SHAPES, EX + "ss"), meta_shacl=False, follow_imports=False, provenance=True)
    new = new_validate(g(GOOD, EX + "dd"), g(SHAPES, EX + "ss"))
    for r in (record(old), record(new)):
        n = activity_node(r)
        assert not list(r.triples((report_node(r), SH.usedDataGraph, None)))
        assert set(r.objects(n, SH.usedDataGraph)) == {URIRef(EX + "dd")}
        assert set(r.objects(n, SH.usedShapesGraph)) == {URIRef(EX + "ss")}


def test_no_identity_no_provenance() -> None:
    old, new = both(GOOD, SHAPES)
    for r in (old.report_graph, new.report_graph):
        assert not list(r.triples((None, SH.usedDataGraph, None)))
        assert not list(r.triples((None, SH.usedShapesGraph, None)))
        assert not [t for t in r if t[1].value.startswith("urn:starlayer:shacl-engine:option:")]


def test_used_configuration() -> None:
    old, new = both(BAD, SHAPES, provenance=True)
    option = "urn:starlayer:shacl-engine:option:"
    for r in (record(old), record(new)):
        a = activity_node(r)
        assert [p for p, _o in r.predicate_objects(a) if p.value.startswith(option)]  # the options are properties of the activity itself
        assert not list(r.triples((None, SH.usedConfiguration, None)))
    written = record(new)
    assert len([p for p, _o in written.predicate_objects(activity_node(written)) if p.value.startswith(option)]) > 1


MODULES = """
ex:M1 a sh:ShapesGraph . ex:M2 a sh:ShapesGraph .
ex:S1 a sh:NodeShape ; rdfs:isDefinedBy ex:M1 ; sh:targetNode ex:a ; sh:property [ sh:path ex:x ; sh:minCount 1 ] .
ex:S2 a sh:NodeShape ; sh:targetNode ex:a ; sh:property [ sh:path ex:y ; sh:minCount 1 ] .
ex:M2 rdfs:member ex:S2 .
"""


def test_shapes_graph_resource_selects_a_module() -> None:
    data = "ex:a ex:x 1 ."  # S1 satisfied, S2 (ex:y) not
    old = old_validate(data_graph=g(data), shacl_graph=g(MODULES), shapes_graph_resource=EX + "M1", meta_shacl=False, follow_imports=False, provenance=True)
    new = new_validate(g(data), g(MODULES), shapes_graph_resource=URIRef(EX + "M1"))
    assert old.conforms is new.conforms is True
    for r in (record(old), record(new)):
        assert set(r.objects(activity_node(r), SH.usedShapesGraph)) == {URIRef(EX + "M1")}
    old2 = old_validate(data_graph=g(data), shacl_graph=g(MODULES), shapes_graph_resource=EX + "M2", meta_shacl=False, follow_imports=False)
    new2 = new_validate(g(data), g(MODULES), shapes_graph_resource=URIRef(EX + "M2"))
    assert old2.conforms is new2.conforms is False


def test_shapes_graph_resource_not_a_module_is_a_value_error() -> None:
    with pytest.raises(ValueError, match="not typed `a sh:ShapesGraph`"):
        old_validate(data_graph=g(BAD), shacl_graph=g(SHAPES), shapes_graph_resource=EX + "tag", meta_shacl=False, follow_imports=False)
    with pytest.raises(ValueError, match="not typed `a sh:ShapesGraph`"):
        new_validate(g(BAD), g(SHAPES), shapes_graph_resource=URIRef(EX + "tag"))
    with pytest.raises(ValueError, match="not typed `a sh:ShapesGraph`") as once:  # validate_each: once, before any data graph
        new_validate_each([g(BAD), g(BAD)], g(SHAPES), shapes_graph_resource=URIRef(EX + "tag"))
    assert "tag" in str(once.value)


def test_the_module_iri_names_the_graph_and_wins_over_shapes_graph_iri() -> None:
    data = "ex:a ex:x 1 ."
    m1, name = URIRef(EX + "M1"), URIRef(EX + "name")

    def used(outcome) -> set:
        r = record(outcome)
        return set(r.objects(activity_node(r), SH.usedShapesGraph))

    assert used(new_validate(g(data), g(MODULES), shapes_graph_resource=m1)) == {m1}
    named = new_validate(g(data), g(MODULES), shapes_graph_resource=m1, shapes_graph_iri=name)
    assert named.conforms is True and used(named) == {m1}  # the resource wins, shapes_graph_iri is ignored
    assert used(new_validate(g(data), g(MODULES), shapes_graph_iri=name)) == {name}  # no resource: shapes_graph_iri
    assert m1 not in used(new_validate(g(data), g(MODULES)))  # resource None: unchanged
    each = new_validate_each([g(data), g(data)], g(MODULES), shapes_graph_resource=m1)
    assert [used(o) for o in each.values()] == [{m1}, {m1}]
    each = new_validate_each([g(data)], g(MODULES), shapes_graph_resource=m1, shapes_graph_iri=name)
    assert [used(o) for o in each.values()] == [{m1}]


def test_shapes_graph_resource_needs_a_shapes_graph() -> None:
    with pytest.raises(ValueError):
        old_validate(data_graph=g(BAD), shacl_graph=None, shapes_graph_resource=EX + "M1", meta_shacl=False, follow_imports=False)
    with pytest.raises(ValueError):
        new_validate(g(BAD), None, shapes_graph_resource=URIRef(EX + "M1"))


# --- messages and annotations ---------------------------------------------------------------------------------------
def test_shape_messages_keep_their_language() -> None:
    old, new = both(BAD, SHAPES)
    want = {Literal("need p", language="en"), Literal("brauche p", language="de")}
    for r in (old.report_graph, new.report_graph):
        assert set(r.objects(None, SH.resultMessage)) >= want


ANNOTATED = """
ex:S a sh:NodeShape ; sh:targetSubjectsOf ex:score ;
  sh:sparql [
    sh:select "PREFIX ex: <http://example.org/> SELECT $this ?actual WHERE { $this ex:score ?actual . FILTER(?actual < 50) }" ;
    sh:resultAnnotation [ sh:annotationProperty ex:reported ; sh:annotationVarName "actual" ] ,
                        [ sh:annotationProperty ex:origin ; sh:annotationValue "score-check" ] ,
                        [ sh:annotationProperty ex:unbound ; sh:annotationVarName "nope" ] ;
  ] .
"""


def test_result_annotations_match_the_old_validator() -> None:
    data = "ex:alice ex:score 20 . ex:bob ex:score 80 ."
    old, new = both(data, ANNOTATED)
    for r in (old.report_graph, new.report_graph):
        assert [o for _, _, o in r.triples((None, URIRef(EX + "reported"), None))] == [Literal("20", datatype=XSD.integer)]
        assert [o for _, _, o in r.triples((None, URIRef(EX + "origin"), None))] == [Literal("score-check")]
        assert not list(r.triples((None, URIRef(EX + "unbound"), None)))


# --- abort_on_first -------------------------------------------------------------------------------------------------
def test_abort_on_first() -> None:
    old_all, new_all = both(BAD, SHAPES)
    assert results_of(old_all.report_graph) == results_of(new_all.report_graph) == 2
    old, new = both(BAD, SHAPES, abort_on_first=True)
    assert old.conforms is new.conforms is False
    assert results_of(new.report_graph) == 1
    assert results_of(old.report_graph) >= 1  # the old validator reports every focus node of the first failing component


def test_abort_on_first_conforming() -> None:
    old, new = both(GOOD, SHAPES, abort_on_first=True)
    assert old.conforms is new.conforms is True


# --- max_validation_depth (an engine parameter; the public validate() does not take it) -----------------------------------
DEEP = "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:node [ sh:node [ sh:node [ sh:closed false ] ] ] ."


def test_max_validation_depth_is_a_failure() -> None:
    with raises_kind("limit", match="too deep"):
        new_validate(g("ex:a ex:p 1 ."), g(DEEP), max_validation_depth=2)
    assert new_validate(g("ex:a ex:p 1 ."), g(DEEP), max_validation_depth=10).conforms
    assert old_validate(data_graph=g("ex:a ex:p 1 ."), shacl_graph=g(DEEP), meta_shacl=False, follow_imports=False).conforms


# --- recursion ------------------------------------------------------------------------------------------------------
PERSON = "ex:P a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] , [ sh:path ex:friend ; sh:node ex:P ] ."


def test_positive_cycle_conforms_like_the_old_validator() -> None:
    data = "ex:a a ex:Person ; ex:name 'A' ; ex:friend ex:b . ex:b ex:name 'B' ; ex:friend ex:a ."
    old, new = both(data, PERSON)
    assert old.conforms is new.conforms is True


def test_positive_cycle_with_a_violation_is_found() -> None:
    data = "ex:a a ex:Person ; ex:name 'A' ; ex:friend ex:b . ex:b ex:friend ex:a ."
    old, new = both(data, PERSON)
    assert old.conforms is new.conforms is False


def test_chain_is_evaluated_in_full() -> None:
    data = "ex:a a ex:Person ; ex:name 'A' ; ex:friend ex:b . ex:b ex:name 'B' ; ex:friend ex:c . ex:c ex:friend ex:d . ex:d a ex:Thing ."
    old, new = both(data, PERSON)
    assert old.conforms is new.conforms is False


NOT_CYCLE = "ex:N a sh:NodeShape ; sh:targetNode ex:a ; sh:not [ sh:property [ sh:path ex:next ; sh:node ex:N ] ] ."


def test_a_cycle_through_sh_not_is_a_failure() -> None:
    data = "ex:a ex:next ex:a ."
    with raises_kind("recursion", match="sh:not"):
        new_validate(g(data), g(NOT_CYCLE))


def test_sh_not_without_a_data_cycle_is_fine() -> None:
    data = "ex:a ex:next ex:b ."
    old, new = both(data, NOT_CYCLE)
    assert old.conforms is new.conforms


def test_double_negation_cycle_is_a_failure_too() -> None:
    """Even through two sh:not the cycle has two consistent readings (the old validator picks one by evaluation order)."""
    shapes = "ex:N a sh:NodeShape ; sh:targetNode ex:a ; sh:not [ sh:not [ sh:property [ sh:path ex:next ; sh:node ex:N ] ] ] ."
    with raises_kind("recursion", match="sh:not"):
        new_validate(g("ex:a ex:next ex:a ."), g(shapes))


def test_negation_in_a_chain_that_never_returns_is_evaluated() -> None:
    shapes = "ex:N a sh:NodeShape ; sh:targetNode ex:a ; sh:not [ sh:not [ sh:property [ sh:path ex:next ; sh:node ex:N ] ] ] ."
    old, new = both("ex:a ex:next ex:b .", shapes)
    assert old.conforms is new.conforms


# --- inplace --------------------------------------------------------------------------------------------------------
def test_inplace_adds_entailed_triples_to_the_data_graph() -> None:
    data = g("ex:T rdfs:subClassOf ex:U . " + GOOD)
    before = len(data)
    plain = new_validate(data, g(SHAPES), entailment=ENTAILMENT.RDFS)
    assert plain.data_graph is None and len(data) == before
    out = new_validate(data, g(SHAPES), entailment=ENTAILMENT.RDFS, inplace=True)
    assert out.data_graph is data
    assert (URIRef(EX + "a"), RDF.type, URIRef(EX + "U")) in data


# --- rules= replaces the deprecated advanced= ---------------------------------------------------------------------------------------
_RULE_SHAPES = """
@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://example.org/> .
ex:S a sh:NodeShape ; sh:targetClass ex:C ;
  sh:rule [ a sh:TripleRule ; sh:subject [ <http://www.w3.org/ns/shacl-node-expr#var> "focusNode" ] ; sh:predicate ex:tag ; sh:object ex:yes ] ;
  sh:property [ sh:path ex:tag ; sh:minCount 1 ] .
"""


def _run_rules_case(**options):
    from starlayer.graph import StarGraph
    from starlayer.shacl import validate

    shapes, data = StarGraph(), StarGraph()
    shapes.parse(data=_RULE_SHAPES, format="turtle")
    data.parse(data="@prefix ex: <http://example.org/> . ex:a a ex:C .", format="turtle")
    return validate(data_graph=data, shacl_graph=shapes, meta_shacl=False, **options).conforms


def test_rules_true_runs_the_rules_and_false_does_not_without_a_warning() -> None:
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _run_rules_case(rules=True) is True
        assert _run_rules_case(rules=False) is False


def test_advanced_false_still_disables_rules_and_warns_at_the_callers_line() -> None:
    with pytest.warns(DeprecationWarning, match="rules=False instead of advanced=False") as caught:
        assert _run_rules_case(advanced=False) is False
    assert caught[0].filename == __file__


def test_advanced_true_warns_and_changes_nothing() -> None:
    with pytest.warns(DeprecationWarning, match="advanced=True is the default"):
        with_option = _run_rules_case(advanced=True)
    assert with_option == _run_rules_case()


def test_rules_wins_when_advanced_is_also_given() -> None:
    with pytest.warns(DeprecationWarning):
        assert _run_rules_case(advanced=False, rules=True) is True


def test_a_mode_preset_emits_no_warning() -> None:
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for mode in ("validation", "rules", "debug"):
            _run_rules_case(mode=mode)
