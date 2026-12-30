"""``sh:condition`` on a shape (SHACL 1.2 Core 3.1.7): a focus node that does not meet the conditions is not validated
against the shape, wherever the shape was reached from."""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
SH = NS("http://www.w3.org/ns/shacl#")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n"
)


def _g(text: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=PFX + text, format="turtle")
    return g


def _violators(shapes: str, data: str) -> set:
    result = StarShacl(source=_g(shapes), meta_shacl=False).validate(data_graph=_g(data))
    return set(result.report_graph.objects(None, SH.focusNode))


VOTERS = """
ex:Bob a ex:Person ; ex:age 21 ; ex:voted true .
ex:Dave a ex:Person ; ex:age 40 ; ex:voted false .
ex:Kid a ex:Person ; ex:age 9 .
"""
ADULT = "ex:AdultShape a sh:NodeShape ; sh:property [ sh:path ex:age ; sh:minInclusive 18 ] ."


def test_condition_skips_the_shape_for_a_node_that_does_not_meet_it() -> None:
    shapes = ADULT + """
    ex:VoterShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:condition ex:AdultShape ;
      sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    """
    assert _violators(shapes, VOTERS) == {EX.Dave}


def test_condition_on_a_property_shape_is_checked_against_the_focus_node() -> None:
    shapes = ADULT + """
    ex:VoterShape a sh:NodeShape ; sh:targetClass ex:Person ;
      sh:property [ sh:path ex:voted ; sh:condition ex:AdultShape ; sh:hasValue true ] .
    """
    assert _violators(shapes, VOTERS) == {EX.Dave}


def test_property_shape_condition_is_not_about_the_value_nodes() -> None:
    # The condition holds for the focus node (ex:p), not for the value ex:v, so the constraint applies.
    shapes = """
    ex:S a sh:NodeShape ; sh:targetNode ex:p ;
      sh:property [ sh:path ex:knows ; sh:condition [ sh:class ex:Person ] ; sh:class ex:Friend ] .
    """
    assert _violators(shapes, "ex:p a ex:Person ; ex:knows ex:v . ex:v a ex:Other .") == {EX.p}
    assert _violators(shapes, "ex:p a ex:Other ; ex:knows ex:v . ex:v a ex:Person .") == set()


def test_all_conditions_must_be_met() -> None:
    shapes = ADULT + """
    ex:VotingStateShape a sh:NodeShape ; sh:property [ sh:path ex:state ; sh:hasValue ex:Ohio ] .
    ex:VoterShape a sh:NodeShape ; sh:targetClass ex:Person ;
      sh:condition ex:AdultShape, ex:VotingStateShape ;
      sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    """
    data = """
    ex:A a ex:Person ; ex:age 30 ; ex:state ex:Ohio .
    ex:B a ex:Person ; ex:age 30 ; ex:state ex:Utah .
    ex:C a ex:Person ; ex:age 10 ; ex:state ex:Ohio .
    """
    assert _violators(shapes, data) == {EX.A}


def test_class_shape_condition_also_needs_its_superclass_shapes() -> None:
    shapes = """
    ex:Registered a sh:NodeShape, rdfs:Class ; sh:property [ sh:path ex:id ; sh:minCount 1 ] .
    ex:Adult a sh:NodeShape, rdfs:Class ; rdfs:subClassOf ex:Registered ; sh:property [ sh:path ex:age ; sh:minInclusive 18 ] .
    ex:VoterShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:condition ex:Adult ;
      sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    """
    data = """
    ex:A a ex:Person ; ex:id 1 ; ex:age 30 .
    ex:B a ex:Person ; ex:age 30 .
    ex:C a ex:Person ; ex:id 3 ; ex:age 5 .
    """
    # B has the age but not the id that the superclass shape asks for, so its condition is not met.
    assert _violators(shapes, data) == {EX.A}


def test_condition_applies_to_a_shape_reached_through_sh_node() -> None:
    shapes = ADULT + """
    ex:Outer a sh:NodeShape ; sh:targetClass ex:Person ; sh:node ex:VoterShape .
    ex:VoterShape a sh:NodeShape ; sh:condition ex:AdultShape ; sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    """
    assert _violators(shapes, VOTERS) == {EX.Dave}


def test_a_skipped_shape_conforms_inside_sh_not() -> None:
    # Kid does not meet the condition, so VoterShape conforms for Kid and sh:not of it is violated.
    shapes = ADULT + """
    ex:VoterShape a sh:NodeShape ; sh:condition ex:AdultShape ; sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    ex:NotVoter a sh:NodeShape ; sh:targetClass ex:Person ; sh:not ex:VoterShape .
    """
    assert _violators(shapes, VOTERS) == {EX.Bob, EX.Kid}


def test_a_skipped_shape_conforms_inside_sh_or() -> None:
    shapes = ADULT + """
    ex:VoterShape a sh:NodeShape ; sh:condition ex:AdultShape ; sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:or ( ex:VoterShape [ sh:class ex:Nobody ] ) .
    """
    assert _violators(shapes, VOTERS) == {EX.Dave}


def test_a_deactivated_condition_has_no_effect() -> None:
    shapes = """
    ex:Never a sh:NodeShape ; sh:deactivated true ; sh:property [ sh:path ex:age ; sh:minInclusive 100 ] .
    ex:VoterShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:condition ex:Never ;
      sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    """
    assert _violators(shapes, VOTERS) == {EX.Dave, EX.Kid}


def test_a_failure_in_a_condition_is_a_failure_of_the_shape() -> None:
    shapes = """
    ex:Loop a sh:NodeShape ; sh:not [ sh:not [ sh:node ex:Loop ] ] .
    ex:VoterShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:condition ex:Loop ;
      sh:property [ sh:path ex:voted ; sh:hasValue true ] .
    """
    with pytest.raises(ExecutionError, match="recursive shape"):
        StarShacl(source=_g(shapes), meta_shacl=False).validate(data_graph=_g(VOTERS))


def test_condition_is_part_of_the_plan_json() -> None:
    from starlayer.shacl.engine.plan import Plan
    from starlayer.shacl.engine.plan_json import plan_from_json, plan_to_json

    graph = _g(ADULT + "ex:V a sh:NodeShape ; sh:targetClass ex:Person ; sh:condition ex:AdultShape .")
    plan = Plan(shapes_graph=graph)
    obj = plan_to_json(plan)
    by_node = {s["node"]["v"]: s for s in obj["shapes"]}
    assert [c["v"] for c in by_node["http://example.org/V"]["conditions"]] == ["http://example.org/AdultShape"]
    assert "http://example.org/AdultShape" in by_node
    assert plan_from_json(obj).shape(EX.V).conditions == (EX.AdultShape,)
