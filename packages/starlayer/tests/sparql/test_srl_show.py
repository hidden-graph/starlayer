"""An SRL rule set and its plan write themselves: to_dict(), to_json() and, for the plan, to_table()."""

from __future__ import annotations

import json

from starlayer.graph import StarLayerGraph
from starlayer.sparql import srl

RULES = """
PREFIX ex: <http://example.org/>
RULE ex:R1 { ?x ex:exposedTo ?v } WHERE { ?x ex:hasVulnerability ?v . }
RULE { ?x ex:status ex:safeToDeploy } WHERE { ?x a ex:Component . NOT { ?x ex:status ex:criticallyExposed } }
RULE ex:R3 { ?x ex:status ex:criticallyExposed } WHERE { ?x ex:exposedTo ?v . ?v ex:severity ?s . FILTER(?s >= 9.0) }
"""


def test_a_plan_is_a_table_with_one_line_for_each_rule_and_what_it_depends_on():
    plan = srl.parse_ruleset(RULES).plan()
    lines = plan.to_table().splitlines()
    assert lines[0].split() == ["stratum", "runs", "rule", "depends", "on"]
    assert [line.split() for line in lines[2:]] == [
        ["0", "repeat", "ex:R1"],
        ["0", "repeat", "ex:R3", "ex:R1", "(open)"],
        ["1", "repeat", "R2", "ex:R3", "(closed)"],
    ]
    assert "http://example.org/R3" in plan.to_table(prefixes="full")


def test_a_plan_writes_the_cells_of_its_table_as_csv():
    plan = srl.parse_ruleset(RULES).plan()
    assert plan.to_csv().splitlines() == [
        "stratum,runs,rule,depends on",
        "0,repeat,ex:R1,",
        "0,repeat,ex:R3,ex:R1 (open)",
        "1,repeat,R2,ex:R3 (closed)",
    ]
    assert "http://example.org/R3" in plan.to_csv(prefixes="full")


def test_a_plan_and_a_rule_set_are_dict_and_json():
    ruleset = srl.parse_ruleset(RULES)
    plan = ruleset.plan()
    assert plan.to_dict()["strata"][0]["general"][0]["id"] == "http://example.org/R1"
    assert json.loads(plan.to_json())["strata"][0]["general"][0]["id"] == "ex:R1"
    assert json.loads(plan.to_json(typed=True, prefixes="full")) == plan.to_dict()
    shown = ruleset.to_dict()
    assert [rule["index"] for rule in shown["rules"]] == [0, 1, 2] and shown["rules"][1]["id"] is None and shown["imports"] == []
    assert json.loads(ruleset.to_json(typed=True, prefixes="full")) == shown
    assert json.loads(ruleset.to_json())["rules"][0]["id"] == "ex:R1"


def test_a_checked_inference_result_writes_its_validation_and_not_its_graph():
    shapes = StarLayerGraph().parse(
        data="@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . ex:S a sh:NodeShape ; sh:targetClass ex:C ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .",
        format="turtle",
    )
    data = StarLayerGraph().parse(data="@prefix ex: <http://example.org/> . ex:a a ex:C .", format="turtle")
    result = srl.parse_ruleset("PREFIX ex: <http://example.org/> RULE { ?x ex:q ex:z } WHERE { ?x a ex:C }").infer(data, schema=shapes)
    assert set(result.to_dict()) == {"validation"} and result.to_dict()["validation"]["conforms"] is False
    assert json.loads(result.to_json())["validation"]["results"][0]["focus"] == "ex:a"
