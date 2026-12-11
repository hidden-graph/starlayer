"""Round-trip tests for starlayer.sparql.srl's _ruleset_to_tree/_tree_to_ruleset -
Phase 2 of the SRL implementation plan (see docs/working/archive/functionality-overview.md):
SRL text -> srl_ast (via parse_ruleset) -> srl: RDF -> srl_ast again,
compared by value.

Each case parses real SRL text (reusing test_srl_grammar.py's own worked-
example fixtures where useful) rather than hand-building srl_ast trees
directly, so this also exercises the grammar and the encoder/decoder
together as a real pipeline, not just the encoder in isolation.
"""

from starlayer.sparql.srl import parse_ruleset, _ruleset_to_tree, _tree_to_ruleset

# The spec's own §6.6 worked example (R1-R5) - duplicated from
# test_srl_grammar.py rather than cross-imported, matching this project's
# existing convention of no test-module-to-test-module imports.
WORKED_EXAMPLE_RULES = """
PREFIX : <http://example.org/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
RULE { ?x :exposedTo ?v } WHERE { ?x :hasVulnerability ?v . }
RULE { ?x :exposedTo ?v } WHERE { ?x :dependsOn ?y . ?y :exposedTo ?v . }
RULE { ?x :status :criticallyExposed }
WHERE { ?x :exposedTo ?v . ?v :severity ?s . FILTER(?s >= 9.5) }
RULE { ?x :status :safeToDeploy }
WHERE { ?x rdf:type :Component . NOT { ?x :status :criticallyExposed } }
RULE { [] rdf:type :Notification ; :concerns ?x }
WHERE { ?x :status :criticallyExposed . }
"""


def _roundtrip(text):
    rs = parse_ruleset(text)
    graph, root = _ruleset_to_tree(rs)
    rs2 = _tree_to_ruleset(graph, root)
    return rs, rs2, graph


def test_full_worked_example_roundtrips():
    rs, rs2, _ = _roundtrip(WORKED_EXAMPLE_RULES)
    assert rs == rs2


def test_data_block_roundtrips():
    text = """
    PREFIX : <http://example.org/>
    DATA { :db :hasVulnerability :vuln1 . :vuln1 :severity 9.1 . }
    """
    rs, rs2, _ = _roundtrip(text)
    assert rs == rs2
    assert len(rs2.data) == 1


def test_imports_roundtrips():
    text = "IMPORTS <http://example.org/other-ruleset>\nPREFIX : <http://example.org/>\nRULE { ?x :p ?y } WHERE { ?x :q ?y . }"
    rs, rs2, _ = _roundtrip(text)
    assert rs2.imports == rs.imports == [__import__("pyoxigraph").NamedNode("http://example.org/other-ruleset")]


def test_assignment_and_filter_expression_roundtrip():
    text = """
    PREFIX : <http://example.org/>
    RULE { ?x :flag true } WHERE GROUND { ?x :severity ?s . SET (?y := ?s + 1) . FILTER(?y >= 9.5) }
    """
    rs, rs2, _ = _roundtrip(text)
    assert rs == rs2
    (rule,) = rs2.rules
    assert rule.evalground is False  # WHERE GROUND matches the base graph only


def test_negation_with_data_flag_roundtrips():
    text = """
    PREFIX : <http://example.org/>
    RULE { ?x :safe true } WHERE { ?x :seen true . NOT GROUND { ?x :flagged true . } }
    """
    rs, rs2, _ = _roundtrip(text)
    assert rs == rs2
    (rule,) = rs2.rules
    neg = rule.body[1]
    assert neg.evalground is False  # NOT GROUND matches the base graph only


def test_blank_node_identity_preserved_across_roundtrip():
    text = """
    PREFIX : <http://example.org/>
    RULE { [] a :Notification ; :concerns ?x } WHERE { ?x :status :criticallyExposed . }
    """
    rs, rs2, _ = _roundtrip(text)
    (rule,) = rs2.rules
    assert rule.head[0].subject == rule.head[1].subject


def test_root_typed_as_ruleset():
    from starlayer.sparql._oxterms import RDF
    from starlayer.sparql.vocab import SQE

    rs = parse_ruleset("PREFIX : <http://example.org/>\nRULE { ?x :p ?y } WHERE { ?x :q ?y . }")
    graph, root = _ruleset_to_tree(rs)
    assert (root, RDF.type, SQE.RuleSet) in graph


def test_rule_id_roundtrips():
    text = "PREFIX : <http://example.org/>\nRULE <http://example.org/r1> { ?x :p ?y } WHERE { ?x :q ?y . }"
    rs, rs2, _ = _roundtrip(text)
    assert rs2.rules[0].id == rs.rules[0].id
