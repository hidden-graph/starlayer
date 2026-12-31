"""``sh:in`` as a node expression (issue #216): the validator, ``candidate_values`` and the meta check."""

from __future__ import annotations

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import (
    Candidates,
    ShapeError,
    candidate_values,
    meta_validate,
    validate,
)
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.com/ns#")
PFX = (
    "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://example.com/ns#> . "
    "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .\n"
)


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(format="turtle", data=PFX + turtle)


EXPRESSION_SHAPES = g("""
ex:S a sh:NodeShape ; sh:targetClass ex:Task ; sh:property ex:MemberShape .
ex:MemberShape sh:path ex:teamMember ;
    sh:in [ shnex:pathValues ( [ sh:inversePath ex:task ] ex:teamMember ) ] .
""")
LIST_SHAPES = g("""
ex:S a sh:NodeShape ; sh:targetClass ex:Task ; sh:property ex:MemberShape .
ex:MemberShape sh:path ex:teamMember ; sh:in ( ex:ada ex:bob ) .
""")
DATA = g("""
ex:apollo ex:teamMember ex:ada, ex:bob ; ex:task ex:design .
ex:zeus ex:teamMember ex:cy ; ex:task ex:build .
ex:design a ex:Task ; ex:teamMember ex:ada .
ex:build a ex:Task ; ex:teamMember ex:cy, ex:ada .
""")


def violations(report):
    return [(r.focus, r.value) for r in report.results]


def test_the_issue_repro_validates():
    shapes = g("""
    ex:S a sh:NodeShape ; sh:targetClass ex:Task ; sh:property [
        sh:path ex:teamMember ;
        sh:in [ shnex:pathValues ( [ sh:inversePath ex:task ] ex:teamMember ) ] ] .
    """)
    data = g("ex:apollo ex:teamMember ex:ada ; ex:task ex:design . ex:design a ex:Task ; ex:teamMember ex:ada .")
    assert validate(data_graph=data, shacl_graph=shapes).conforms


def test_each_focus_node_gets_its_own_members_and_a_value_outside_them_is_a_violation():
    # ex:design: members are apollo's team; ex:build: zeus's team, so ex:ada is outside there
    assert violations(validate(data_graph=DATA, shacl_graph=EXPRESSION_SHAPES)) == [(EX.build, EX.ada)]


def test_a_list_still_works():
    assert violations(validate(data_graph=DATA, shacl_graph=LIST_SHAPES)) == [(EX.build, EX.cy)]


def test_candidates_with_a_focus_node_come_from_the_expression_and_without_one_name_nothing():
    assert candidate_values(EX.MemberShape, shacl_graph=EXPRESSION_SHAPES, data_graph=DATA, focus=EX.design) == Candidates("list", (EX.ada, EX.bob), True, (), checked=True)
    assert candidate_values(EX.MemberShape, shacl_graph=EXPRESSION_SHAPES, data_graph=DATA, focus=EX.build).values == (EX.cy,)
    assert candidate_values(EX.MemberShape, shacl_graph=EXPRESSION_SHAPES, data_graph=DATA) == Candidates("open", (), False, ())


def test_candidates_of_a_list_do_not_need_a_focus_node():
    assert candidate_values(EX.MemberShape, shacl_graph=LIST_SHAPES, data_graph=DATA).values == (EX.ada, EX.bob)


def test_the_meta_check_accepts_an_expression_and_refuses_a_plain_value():
    assert meta_validate(shacl_graph=EXPRESSION_SHAPES).conforms
    with pytest.raises(ShapeError):
        meta_validate(shacl_graph=g("ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:in ex:a ] ."))
