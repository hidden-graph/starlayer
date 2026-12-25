"""Tests for starlayer.sparql.srl_eval - SRL §4.3 (Rule Dependency),
§4.4 (Stratification), and §6 (Rule Set Evaluation).

The centerpiece is test_worked_example_end_to_end below: it parses the
exact base graph and rules (R1-R5) from the spec's own §6.6 "Worked
Example" and asserts the exact dependency edges, exact stratification,
and exact inferred graph the spec itself states - about as strong a
correctness oracle as is available for a pre-Recommendation spec with no
independent reference implementation.
"""

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarGraph as Graph
from starlayer.sparql.srl import StarRuleSet
from starlayer.sparql.srl_eval import (
    _build_dependency_graph,
    _stratify,
)
from tests.support.terms import RDF, BlankNode, NamedNode, py

EX = "http://example.org/"


def _p(local):
    return NamedNode(EX + local)


WORKED_EXAMPLE_BASE_TTL = f"""
@prefix : <{EX}> .
:frontend a :Component ; :dependsOn :app .
:app      a :Component ; :dependsOn :db , :logger .
:db       a :Component ; :hasVulnerability :vuln1 .
:logger   a :Component .
:vuln1    :severity 9.1 .
"""

WORKED_EXAMPLE_RULES = f"""
PREFIX : <{EX}>
PREFIX rdf: <{RDF}>
RULE {{ ?x :exposedTo ?v }} WHERE {{ ?x :hasVulnerability ?v . }}
RULE {{ ?x :exposedTo ?v }} WHERE {{ ?x :dependsOn ?y . ?y :exposedTo ?v . }}
RULE {{ ?x :status :criticallyExposed }}
WHERE {{ ?x :exposedTo ?v . ?v :severity ?s . FILTER(?s >= 9.0) }}
RULE {{ ?x :status :safeToDeploy }}
WHERE {{ ?x rdf:type :Component . NOT {{ ?x :status :criticallyExposed }} }}
RULE {{ [] rdf:type :Notification ; :concerns ?x }}
WHERE {{ ?x :status :criticallyExposed . }}
"""


def _worked_example():
    base = Graph()
    base.parse(data=WORKED_EXAMPLE_BASE_TTL, format="turtle")
    ruleset = StarRuleSet(WORKED_EXAMPLE_RULES)
    return base, ruleset


def _edge_labels_by_index(ruleset, edges):
    idx = {id(r): i for i, r in enumerate(ruleset.rules)}
    return {(idx[id(e.source)], idx[id(e.target)]): e.label for e in edges}


def test_worked_example_dependency_graph_matches_spec():
    """§4.3/6.6.1: "R2 → R1 (open), R2 → R2 (open), R3 → R1 (open),
    R3 → R2 (open), R4 → R3 (closed), R5 → R3 (closed)" - the spec's own
    stated dependency edges, by rule index (R1=0 .. R5=4)."""
    _, ruleset = _worked_example()
    edges = _build_dependency_graph(ruleset)
    labels = _edge_labels_by_index(ruleset, edges)
    assert labels == {
        (1, 0): "open",  # R2 -> R1
        (1, 1): "open",  # R2 -> R2 (self, recursive)
        (2, 0): "open",  # R3 -> R1
        (2, 1): "open",  # R3 -> R2
        (3, 2): "closed",  # R4 -> R3
        (4, 2): "closed",  # R5 -> R3
    }


def test_worked_example_is_run_once_matches_spec():
    """§6.6.2: "R5 has a blank node in its head, so it is a run-once rule;
    no other rule has an assignment element or a blank node in its head."""
    _, ruleset = _worked_example()
    r1, r2, r3, r4, r5 = ruleset.rules
    assert [r._is_run_once for r in (r1, r2, r3, r4)] == [False, False, False, False]
    assert r5._is_run_once is True


def test_worked_example_stratification_matches_spec():
    """§6.6.2: "Stratum 0: general R1, R2, R3; no run-once rules.
    Stratum 1: run-once R5; general R4"."""
    _, ruleset = _worked_example()
    layers = _stratify(ruleset)
    idx = {id(r): i for i, r in enumerate(ruleset.rules)}
    layers_by_index = [
        (sorted(idx[id(r)] for r in once), sorted(idx[id(r)] for r in general))
        for once, general in layers
    ]
    assert layers_by_index == [([], [0, 1, 2]), ([4], [3])]


def test_worked_example_end_to_end():
    """§6.6.3's final inference graph, reproduced exactly - 13 triples:
    3 :exposedTo, 3 :status :criticallyExposed, 3x2 Notification triples
    (fresh blank node per critically-exposed component), 1 :safeToDeploy
    (only :logger, per the stratification-correctness property the spec
    itself calls out: :frontend must NOT get an incorrect early
    :safeToDeploy)."""
    base, ruleset = _worked_example()
    gi = ruleset.apply_srl_rules(base)

    exposed_to = set(gi.triples((None, _p("exposedTo"), None)))
    assert exposed_to == {
        (_p("db"), _p("exposedTo"), _p("vuln1")),
        (_p("app"), _p("exposedTo"), _p("vuln1")),
        (_p("frontend"), _p("exposedTo"), _p("vuln1")),
    }

    critically_exposed = set(gi.triples((None, _p("status"), _p("criticallyExposed"))))
    assert critically_exposed == {
        (_p("db"), _p("status"), _p("criticallyExposed")),
        (_p("app"), _p("status"), _p("criticallyExposed")),
        (_p("frontend"), _p("status"), _p("criticallyExposed")),
    }

    # The crucial stratification-correctness property: only :logger is
    # safe, and it's the only safeToDeploy triple - not :frontend/:app/:db,
    # which an unstratified (single-pass) evaluation would have wrongly
    # produced (see the spec's own note in §6.6.3).
    safe_to_deploy = set(gi.triples((None, _p("status"), _p("safeToDeploy"))))
    assert safe_to_deploy == {(_p("logger"), _p("status"), _p("safeToDeploy"))}

    notifications = list(gi.subjects(RDF.type, _p("Notification")))
    assert len(notifications) == 3
    assert all(isinstance(n, BlankNode) for n in notifications)
    assert len(set(notifications)) == 3  # a distinct fresh blank node per solution
    concerns = {gi.value(n, _p("concerns")) for n in notifications}
    assert concerns == {_p("db"), _p("app"), _p("frontend")}

    assert len(gi) == 13


def test_infer_output_never_includes_base_graph_triples():
    base, ruleset = _worked_example()
    gi = ruleset.apply_srl_rules(base)
    assert not any(t in base for t in gi)


def test_where_data_matches_only_the_original_base_graph():
    """A surprising, directly spec-confirmed subtlety (§6.5's own
    pseudocode: every `evalRule(R, GE, G0)` call passes `G0`, the
    *original* base graph, as `evalRule`'s own `GD` parameter - not the
    algorithm's separate `GD = G0 ∪ D` variable despite the name
    collision, and not the accumulating evaluation graph `GE` either).
    A `WHERE GROUND {...}`-scoped rule can therefore only ever match the
    original base graph - not the rule set's own top-level `DATA {}`
    blocks, and not anything any rule (including itself) infers. The
    `DATA {}` block's own triple still appears in the output graph
    (`GI = {t in D | t not in G0}` unconditionally seeds it in) - it's
    just invisible to `WHERE GROUND` rule *matching* specifically.
    """
    base = Graph()
    base.parse(data=f"@prefix : <{EX}> . :a :seed :b .", format="turtle")
    text = f"""
    PREFIX : <{EX}>
    DATA {{ :b :seed :c . }}
    RULE {{ ?x :derived ?y }} WHERE GROUND {{ ?x :seed ?y . }}
    """
    ruleset = StarRuleSet(text)
    gi = ruleset.apply_srl_rules(base)
    # The DATA block's own fact is present (seeded directly into GI)...
    assert (_p("b"), _p("seed"), _p("c")) in gi
    # ...but the rule only ever derived from the *original* base graph,
    # never from the DATA block it nominally matches against.
    derived = set(gi.triples((None, _p("derived"), None)))
    assert derived == {(_p("a"), _p("derived"), _p("b"))}


def test_stratification_error_on_closed_self_cycle():
    """A rule whose own head feeds a negation in its own body (a closed
    self-dependency) violates §4.4.1's Stratification Condition."""
    text = f"""
    PREFIX : <{EX}>
    RULE {{ ?x :p true }} WHERE {{ ?x :q true . NOT {{ ?x :p true }} }}
    """
    ruleset = StarRuleSet(text)
    with pytest.raises(ExecutionError, match="stratification"):
        _stratify(ruleset)


def test_imports_rejected():
    text = f"IMPORTS <{EX}other>\nPREFIX : <{EX}>\nRULE {{ ?x :p ?y }} WHERE {{ ?x :q ?y . }}"
    ruleset = StarRuleSet(text)
    with pytest.raises(ExecutionError, match="IMPORTS"):
        ruleset.apply_srl_rules(Graph())


def test_filter_and_assignment_evaluate_correctly():
    base = Graph()
    base.parse(data=f"@prefix : <{EX}> . :a :severity 9.1 .", format="turtle")
    text = f"""
    PREFIX : <{EX}>
    RULE {{ ?x :bumped ?y }} WHERE {{ ?x :severity ?s . SET (?y := ?s + 1) . FILTER(?y > 9.0) }}
    """
    ruleset = StarRuleSet(text)
    gi = ruleset.apply_srl_rules(base)
    (triple,) = gi
    assert triple[0] == _p("a")
    assert float(py(triple[2])) == pytest.approx(10.1)


def test_query_matches_goal_pattern_against_base_and_inferred():
    base, ruleset = _worked_example()
    goal = ruleset.rules[2].head[0]  # ?x :status :criticallyExposed
    results = ruleset.query(goal, base)
    solutions = {r.x for r in results}
    assert solutions == {_p("db"), _p("app"), _p("frontend")}


class TestQueryGoalText:
    """``query()`` takes the goal as one triple pattern in SPARQL syntax."""

    RULES = f"""
    PREFIX ex: <{EX}>
    RULE {{ ?x ex:anc ?y }} WHERE {{ ?x ex:p ?y }}
    RULE {{ ?x ex:anc ?z }} WHERE {{ ?x ex:anc ?y . ?y ex:p ?z }}
    """

    def _base(self):
        from starlayer.graph import StarGraph

        base = StarGraph()
        base.parse(data=f"@prefix ex: <{EX}> . ex:a ex:p ex:b . ex:b ex:p ex:c .", format="turtle")
        return base

    def test_graph_prefixes_resolve_the_goal(self):
        rows = StarRuleSet(self.RULES).query("?who ex:anc ex:c", self._base())
        assert {r.who for r in rows} == {_p("a"), _p("b")}

    def test_text_gives_the_rows_of_the_same_goal_as_a_pattern(self):
        ruleset, base = StarRuleSet(self.RULES), self._base()
        goal = ruleset.rules[0].head[0]
        assert ruleset.query("?x ex:anc ?y", base).rows == ruleset.query(goal, base).rows

    def test_goal_without_variables_is_an_ask_answer(self):
        ruleset, base = StarRuleSet(self.RULES), self._base()
        assert ruleset.query("ex:a ex:anc ex:c", base).askAnswer is True
        assert ruleset.query("ex:c ex:anc ex:a", base).askAnswer is False

    def test_rule_set_prefix_when_the_graph_has_none(self):
        from starlayer.graph import StarGraph

        base = StarGraph(prefixes={})
        base.parse(data=f"<{EX}a> <{EX}p> <{EX}b> .", format="ntriples")
        assert StarRuleSet(self.RULES).query("ex:a ex:anc ?y", base)

    @pytest.mark.parametrize(
        "goal",
        ["?a ex:anc ?b . ?b ex:anc ?c", "?s ex:anc << ex:a ex:p ex:b >>", "?x ex:anc+ ?y", "?x nope:anc ?y", ""],
    )
    def test_a_goal_that_is_not_one_triple_pattern_raises(self, goal):
        from starlayer.errors import FormatError

        with pytest.raises(FormatError):
            StarRuleSet(self.RULES).query(goal, self._base())


class TestInferAndQueryEntailmentParameter:
    """``entailment=`` pre-entails base_graph (via StarGraph.infer())
    before the rule set runs against it - a per-call parameter, not stored
    on StarRuleSet itself (see StarRuleSet.apply_rules()'s own docstring for why)."""

    RULES = f"""
    PREFIX : <{EX}>
    RULE {{ ?x :flagged true }} WHERE {{ ?x :hasVulnerability ?v . ?v rdf:type :Vulnerability . }}
    """

    def _base_with_subclass_only(self):
        from starlayer.graph import StarGraph

        base = StarGraph()
        base.parse(
            data=f"""
            @prefix : <{EX}> .
            @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
            @prefix rdf: <{RDF}> .
            :CriticalVuln rdfs:subClassOf :Vulnerability .
            :vuln2 rdf:type :CriticalVuln .
            :bob :hasVulnerability :vuln2 .
            """,
            format="turtle",
        )
        return base

    def test_infer_without_entailment_misses_the_subclass_fact(self):
        from starlayer.sparql.srl import StarRuleSet

        base = self._base_with_subclass_only()
        ruleset = StarRuleSet(f"PREFIX rdf: <{RDF}>\n" + self.RULES)
        gi = ruleset.apply_srl_rules(base)
        assert len(gi) == 0

    def test_infer_with_rdfs_entailment_sees_the_subclass_fact(self):
        from starlayer.graph.entailment import ENTAILMENT
        from starlayer.sparql.srl import StarRuleSet

        base = self._base_with_subclass_only()
        ruleset = StarRuleSet(f"PREFIX rdf: <{RDF}>\n" + self.RULES)
        ruleset.entailment = ENTAILMENT.RDFS
        gi = ruleset.apply_srl_rules(base)
        assert len(gi) == 1
        ((s, p, o),) = gi
        assert s == _p("bob") and p == _p("flagged") and o.value == "true"

    def test_infer_entailment_does_not_mutate_the_callers_base_graph(self):
        from starlayer.graph.entailment import ENTAILMENT
        from starlayer.sparql.srl import StarRuleSet

        base = self._base_with_subclass_only()
        before = len(base)
        ruleset = StarRuleSet(f"PREFIX rdf: <{RDF}>\n" + self.RULES)
        ruleset.entailment = ENTAILMENT.RDFS
        ruleset.apply_srl_rules(base)
        assert len(base) == before

    def test_query_entailment_parameter_sees_the_subclass_fact_too(self):
        import pyoxigraph as ox
        from starlayer.graph.entailment import ENTAILMENT
        from starlayer.sparql.srl import StarRuleSet

        base = self._base_with_subclass_only()
        ruleset = StarRuleSet(f"PREFIX rdf: <{RDF}>\n" + self.RULES)
        goal = ruleset.rules[0].head[0]  # ?x :flagged true
        ruleset.entailment = ENTAILMENT.RDFS
        rows = ruleset.query(goal, base)
        assert {r.x.value for r in rows} == {_p("bob").value}


class TestInferSchemaParameter:
    """``shapes=`` validates the inferred result against a SHACL shape -
    either a bare shapes graph or an already-constructed StarShaclProcessor
    (("allow both") - returns the inferred graph unchanged when omitted."""

    def _base_and_ruleset(self):
        base = Graph()
        base.parse(
            data=f"@prefix : <{EX}> . :alice :hasVulnerability :vuln1 .",
            format="turtle",
        )
        ruleset = StarRuleSet(
            f"PREFIX : <{EX}>\nRULE {{ ?x :exposedTo ?v }} WHERE {{ ?x :hasVulnerability ?v . }}"
        )
        return base, ruleset

    def _shapes(self):
        shapes = Graph()
        shapes.parse(
            data=f"""
            @prefix : <{EX}> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            :S a sh:NodeShape ; sh:targetSubjectsOf :exposedTo ;
              sh:property [ sh:path :exposedTo ; sh:minCount 1 ] .
            """,
            format="turtle",
        )
        return shapes

    def test_schema_omitted_returns_a_bare_graph_unchanged(self):
        base, ruleset = self._base_and_ruleset()
        result = ruleset.apply_srl_rules(base)
        assert isinstance(result, Graph)
        assert len(result) == 1

    def test_schema_as_bare_shapes_graph_returns_rules_result(self):
        from starlayer.shacl import RulesResult

        base, ruleset = self._base_and_ruleset()
        result = ruleset.apply_srl_rules(base, shapes=self._shapes())
        assert isinstance(result, RulesResult)
        assert result.validation.conforms is True
        assert len(result.inferred_graph) == 1

    def test_schema_as_starshaclschema_instance_is_used_as_is(self):
        from starlayer.shacl import StarShaclProcessor

        base, ruleset = self._base_and_ruleset()
        schema_obj = StarShaclProcessor(shacl_graph=self._shapes())
        result = ruleset.apply_srl_rules(base, shapes=schema_obj)
        assert result.validation.conforms is True

    def test_schema_detects_non_conformance(self):
        # RulesResult.inferred_graph is strictly the newly-inferred triples
        # (":alice :exposedTo :vuln1" only, same as _base_and_ruleset()'s
        # own rule) - the shape below targets subjects of :exposedTo
        # (discoverable from that alone) but also requires :severity,
        # which this rule never produces, so it's a genuine violation
        # detectable purely from the inferred output.
        base, ruleset = self._base_and_ruleset()
        shapes = Graph()
        shapes.parse(
            data=f"""
            @prefix : <{EX}> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            :S a sh:NodeShape ; sh:targetSubjectsOf :exposedTo ;
              sh:property [ sh:path :severity ; sh:minCount 1 ] .
            """,
            format="turtle",
        )
        result = ruleset.apply_srl_rules(base, shapes=shapes)
        assert result.validation.conforms is False


def test_plan_shows_strata_and_dependency_edges_for_the_worked_example():
    """Same §6.6.2 example as above: stratum 0 holds general R1-R3, stratum 1 holds run-once R5 and general R4."""
    _, ruleset = _worked_example()
    plan = ruleset.plan()

    assert [
        (s.number, [r.index for r in s.run_once], [r.index for r in s.general])
        for s in plan.strata
    ] == [
        (0, [], [0, 1, 2]),
        (1, [4], [3]),
    ]
    # R4's NOT {} makes its dependency on R3 closed; open edges stay open
    labels = {(e.source, e.target): e.label for e in plan.edges}
    assert labels[(3, 2)] == "closed"
    assert labels[(2, 0)] == "open"
    # the edges are exactly what the private dependency graph computes
    assert len(plan.edges) == len(_build_dependency_graph(ruleset))
    # each planned rule carries its position and its rendered text
    assert plan.strata[1].general[0].text.startswith("RULE {")
    assert "safeToDeploy" in plan.strata[1].general[0].text


def test_plan_raises_stratification_error_without_running_anything():
    ruleset = StarRuleSet(
        f"PREFIX : <{EX}>\nRULE {{ ?x :p ?y }} WHERE {{ ?x :q ?y . NOT {{ ?x :p ?y }} }}"
    )
    with pytest.raises(ExecutionError, match="stratification"):
        ruleset.plan()


# --- SRL 2026-10-14: base-graph matching (WHERE GROUND / NOT GROUND) ---------
# The spec's Examples 9 and 10 (kilometres from miles), as written. They need
# xsd:integer() of a decimal, which starlayer.graph's operator patches fix in rdflib.

_DEFAULT_VALUE_BASE = f"""
@prefix : <{EX}> .
:A :miles 5 ; :km 8 .
:B :miles 10 .
"""


def _default_value_base():
    base = Graph()
    base.parse(data=_DEFAULT_VALUE_BASE, format="turtle")
    return base


def _km_triples(graph):
    return {
        (s.value.rsplit("/", 1)[-1], int(o.value))
        for s, _p, o in graph.triples((None, _p("km"), None))
    }


def test_not_data_does_not_count_as_a_dependency_on_the_rules_own_output():
    """Spec Example 9: a default-value rule negates a pattern over the same predicate it
    produces. ``NOT GROUND`` matches only the base graph, so it adds no dependency edge and
    the rule set stratifies (a plain ``NOT`` here is an ExecutionError)."""
    ruleset = StarRuleSet(
        f"PREFIX : <{EX}>\nPREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"
        "RULE { ?x :km ?k } WHERE { ?x :miles ?m . NOT GROUND { ?x :km ?old } SET(?k := xsd:integer(?m * 1.60934)) }"
    )
    assert ruleset.plan().edges == []
    assert _km_triples(ruleset.apply_srl_rules(_default_value_base())) == {
        ("B", 16)
    }  # A already has a km


def test_where_data_rule_has_no_dependencies_and_matches_only_the_base_graph():
    """Spec Example 10: every pattern of a ``WHERE GROUND`` rule matches the base graph only."""
    ruleset = StarRuleSet(
        f"PREFIX : <{EX}>\nPREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"
        "RULE { ?x :km ?k } WHERE GROUND { ?x :miles ?m . NOT { ?x :km ?old } SET(?k := xsd:integer(?m * 1.60934)) }"
    )
    assert ruleset.plan().edges == []
    assert _km_triples(ruleset.apply_srl_rules(_default_value_base())) == {("B", 16)}


def test_plain_not_over_the_rules_own_output_is_still_a_stratification_error():
    ruleset = StarRuleSet(
        f"PREFIX : <{EX}>\nPREFIX xsd: <http://www.w3.org/2001/XMLSchema#>\n"
        "RULE { ?x :km ?k } WHERE { ?x :miles ?m . NOT { ?x :km ?old } SET(?k := xsd:integer(?m * 1.60934)) }",
    )
    with pytest.raises(ExecutionError, match="stratification"):
        ruleset.plan()


def test_a_positive_pattern_in_a_rule_with_not_data_is_still_a_dependency():
    """Only the NOT GROUND body is exempt; the rest of the rule still depends on what it matches."""
    ruleset = StarRuleSet(
        f"PREFIX : <{EX}>\n"
        "RULE { ?x :a ?y } WHERE { ?x :base ?y }\n"
        "RULE { ?x :b ?y } WHERE { ?x :a ?y . NOT GROUND { ?x :b ?y } }"
    )
    assert {(e.source, e.target, e.label) for e in ruleset.plan().edges} == {
        (1, 0, "open")
    }


def test_blank_node_in_a_body_pattern_is_treated_as_a_variable_for_dependencies():
    ruleset = StarRuleSet(
        f"PREFIX : <{EX}>\n"
        "RULE { :a :p :b } WHERE { :s :q :t }\n"
        "RULE { ?x :r ?y } WHERE { ?x :q ?y . NOT { _:z :p :b } }"
    )
    assert {(e.source, e.target, e.label) for e in ruleset.plan().edges} == {
        (1, 0, "closed")
    }


def test_triple_term_in_a_pattern_depends_on_a_triple_term_template_with_variables():
    import pyoxigraph as ox
    from starlayer.sparql.triple_term import TripleTermNode

    _p = lambda local: ox.NamedNode(EX + local)  # noqa: E731

    q = _p("q")
    producer = _ast_rule(
        head=[
            _tp(
                ox.Variable("x"),
                _p("r"),
                TripleTermNode(
                    "TripleTerm",
                    subject=ox.Variable("a"),
                    predicate=q,
                    object=ox.Variable("b"),
                ),
            )
        ]
    )
    consumer = _ast_rule(
        head=[_tp(ox.Variable("x"), _p("s"), ox.Variable("y"))],
        body=[
            _tp(
                ox.Variable("x"),
                _p("r"),
                TripleTermNode(
                    "TripleTerm", subject=_p("s1"), predicate=q, object=_p("o1")
                ),
            )
        ],
    )
    plan = _ast_ruleset([producer, consumer]).plan()
    assert {(e.source, e.target) for e in plan.edges} == {(1, 0)}


def test_head_with_a_triple_term_containing_a_variable_makes_a_run_once_rule():
    import pyoxigraph as ox
    from starlayer.sparql.triple_term import TripleTermNode

    _p = lambda local: ox.NamedNode(EX + local)  # noqa: E731

    with_var = TripleTermNode(
        "TripleTerm", subject=ox.Variable("a"), predicate=_p("q"), object=_p("o")
    )
    ground = TripleTermNode(
        "TripleTerm", subject=_p("s"), predicate=_p("q"), object=_p("o")
    )
    assert _ast_rule(head=[_tp(ox.Variable("x"), _p("r"), with_var)])._is_run_once is True
    assert _ast_rule(head=[_tp(ox.Variable("x"), _p("r"), ground)])._is_run_once is False


def _tp(s, p, o):
    from starlayer.sparql.srl import TriplePattern

    return TriplePattern(subject=s, predicate=p, object=o)


def _ast_rule(head, body=None):
    from starlayer.sparql import _srl_ast

    return _srl_ast._Rule(
        head=head,
        body=body
        if body is not None
        else [_tp(ox.Variable("x"), _p("src"), ox.Variable("y"))],
    )


def _ast_ruleset(rules):
    from starlayer.sparql.srl import StarRuleSet

    return StarRuleSet._of(rules)


class TestQueryRunsOnlyWhatTheGoalNeeds:
    """``query()`` evaluates the rules the goal depends on, not the rest of the rule set."""

    RULES = f"""
    PREFIX ex: <{EX}>
    RULE {{ ?a ex:grandparentOf ?c }} WHERE {{ ?a ex:p ?b . ?b ex:p ?c }}
    RULE {{ ?a ex:ancestorOf ?c }} WHERE {{ ?a ex:grandparentOf ?c }}
    RULE {{ ?x ex:unrelated ?y }} WHERE {{ ?x ex:q ?y }}
    RULE {{ ?x ex:alsoUnrelated ?y }} WHERE {{ ?x ex:unrelated ?y }}
    """

    def test_the_cone_is_the_rules_the_goal_depends_on(self):
        from starlayer.sparql import srl_eval
        from starlayer.sparql._srl_ast import goal_from_text

        ruleset = StarRuleSet(self.RULES)
        goal = goal_from_text("?x ex:ancestorOf ?y", ruleset.prefixes)
        cone = srl_eval._rules_for_goal(ruleset, goal)
        assert [r for r in cone.rules] == ruleset.rules[:2]
        assert srl_eval._rules_for_goal(ruleset, goal_from_text("?x ?p ?y", ruleset.prefixes)) is ruleset  # a variable predicate

    def test_a_rule_outside_the_cone_is_not_run(self, monkeypatch):
        from starlayer.graph import StarGraph
        from starlayer.sparql import srl_eval

        base = StarGraph()
        base.parse(data=f"@prefix ex: <{EX}> . ex:a ex:p ex:b . ex:b ex:p ex:c . ex:x ex:q ex:y .", format="turtle")
        derived = []
        original = srl_eval._run_to_fixpoint
        monkeypatch.setattr(srl_eval, "_run_to_fixpoint", lambda rules, evaluation: (derived.extend(rules), original(rules, evaluation))[1])
        rows = StarRuleSet(self.RULES).query("?x ex:ancestorOf ?y", base)
        assert len(rows) == 1
        assert {rule.head[0].predicate for rule in derived} == {ox.NamedNode(EX + "grandparentOf"), ox.NamedNode(EX + "ancestorOf")}

    def test_a_rule_set_that_does_not_stratify_is_still_rejected(self):
        from starlayer.errors import ExecutionError

        ruleset = StarRuleSet(
            f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:a ?y }} WHERE {{ ?x ex:b ?y . NOT {{ ?x ex:a ?y }} }}\nRULE {{ ?x ex:c ?y }} WHERE {{ ?x ex:d ?y }}",
        )
        with pytest.raises(ExecutionError, match="stratification"):
            ruleset.query("?x ex:c ?y", self._graph())

    def _graph(self):
        from starlayer.graph import StarGraph

        return StarGraph()


class TestMaterialize:
    RULES = f"""
    PREFIX ex: <{EX}>
    RULE {{ ?a ex:anc ?b }} WHERE {{ ?a ex:p ?b }}
    RULE {{ ?a ex:anc ?c }} WHERE {{ ?a ex:anc ?b . ?b ex:p ?c }}
    """

    def _base(self):
        from starlayer.graph import StarGraph

        base = StarGraph()
        base.parse(data=f"@prefix ex: <{EX}> . ex:a ex:p ex:b . ex:b ex:p ex:c .", format="turtle")
        return base

    def test_it_answers_like_query_and_infer(self):
        ruleset, base = StarRuleSet(self.RULES), self._base()
        kept = ruleset.materialize(base)
        assert kept.query("?x ex:anc ex:c").rows == ruleset.query("?x ex:anc ex:c", base).rows
        assert len(kept.inferred) == len(ruleset.apply_srl_rules(base)) == 3

    def test_it_does_not_run_the_rules_again_for_a_goal(self, monkeypatch):
        from starlayer.sparql import srl_eval

        kept = StarRuleSet(self.RULES).materialize(self._base())
        monkeypatch.setattr(srl_eval, "_evaluate", lambda *a, **k: pytest.fail("the rules were run again"))
        assert kept.query("?x ex:anc ex:c") and kept.query("ex:a ex:anc ?y")

    def test_it_is_a_snapshot_that_says_when_it_is_stale_and_refresh_updates_it(self):
        ruleset, base = StarRuleSet(self.RULES), self._base()
        kept = ruleset.materialize(base)
        assert not kept.stale
        base.add((_p("c"), _p("p"), _p("d")))
        assert kept.stale
        assert not kept.query("ex:a ex:anc ex:d")
        kept.refresh()
        assert not kept.stale
        assert kept.query("ex:a ex:anc ex:d")

    def test_a_write_to_another_graph_does_not_make_it_stale(self):
        kept = StarRuleSet(self.RULES).materialize(self._base())
        other = self._base()
        other.add((_p("x"), _p("p"), _p("y")))
        assert not kept.stale

    def test_a_write_to_the_store_of_the_graph_makes_it_stale_through_any_wrapper_of_it(self):
        from starlayer.graph import StarDataset, StarGraph

        dataset = StarDataset()
        graph = StarGraph(dataset.as_store(), identifier=ox.NamedNode(EX + "g"))
        graph.add((_p("a"), _p("p"), _p("b")))
        kept = StarRuleSet(self.RULES).materialize(graph)
        assert not kept.stale
        dataset.add((_p("c"), _p("p"), _p("d"), ox.NamedNode(EX + "other")))  # another graph of the same store
        assert kept.stale

    def test_a_write_that_names_no_store_makes_every_materialization_stale(self):
        from starlayer.graph.execution import union

        kept = StarRuleSet(self.RULES).materialize(self._base())
        union.touch()  # what a write on a raw store reference has to call
        assert kept.stale
        kept.refresh()
        assert not kept.stale

    def test_close_drops_what_was_kept(self):
        kept = StarRuleSet(self.RULES).materialize(self._base())
        kept.close()
        with pytest.raises(ValueError, match="closed"):  # an object in a state the call refuses, not a StarLayerError
            kept.query("?x ex:anc ?y")
        kept.refresh()
        assert kept.query("?x ex:anc ?y")

    def test_entailment_is_applied_to_the_base_graph_first(self):
        from starlayer.graph import ENTAILMENT, StarGraph

        base = StarGraph()
        base.parse(
            data=f"@prefix ex: <{EX}> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:Dog rdfs:subClassOf ex:Animal . ex:rex a ex:Dog .",
            format="turtle",
        )
        ruleset = StarRuleSet(f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:seen true }} WHERE {{ ?x a ex:Animal }}")
        assert not ruleset.materialize(base).query("ex:rex ex:seen ?v")
        ruleset.entailment = ENTAILMENT.RDFS
        assert ruleset.materialize(base).query("ex:rex ex:seen ?v")
