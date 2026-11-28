"""``sh:sourceRule`` (SHACL 1.2 Inference Rules section 9): opt-in
provenance tracking linking each rule-inferred triple back to the rule that
produced it, via a reifier (``_:id rdf:reifies <<( s p o )>> . _:id
sh:sourceRule <rule> .``). Off by default - the spec says a rule engine MAY
generate these triples, and they add nothing but noise to a caller who
didn't ask for them.

Covers both kinds of rule the rule engine runs (``starlayer.shacl.rule_engine``,
which tells ``_record_source_rule`` what each rule inferred): shape-attached
``sh:rule``s and standalone/global ``sh:SPARQLRule``s with no ``sh:rule`` edge -
see ``tests/integration/test_global_sparql_rules.py`` for the base behavior
these build on.
"""

import pyoxigraph as ox
from starlayer.graph import StarLayerGraph
from starlayer.shacl import StarShaclProcessor
from tests.support.terms import NamedNode, Namespace, lit

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")
REIFIES = NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies")
def _source_rule_for(graph, triple_term) -> set:
    """Every ``sh:sourceRule`` value linked to ``triple_term`` via a reifier
    in ``graph`` - empty if none."""
    reifiers = {s for s, _, o in graph.triples((None, REIFIES, None)) if o == triple_term}
    values = set()
    for reifier in reifiers:
        values.update(v for v in graph.objects(reifier, SH.sourceRule))
    return values


def _two_rule_shapes() -> StarLayerGraph:
    shapes = StarLayerGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:PersonShape a sh:NodeShape ;
              sh:targetClass ex:Person ;
              sh:rule ex:AgeRule, ex:NameRule .

            ex:AgeRule a sh:SPARQLRule ;
              sh:construct \"\"\"
                PREFIX ex: <http://example.org/>
                CONSTRUCT { $this ex:isAdult true . }
                WHERE { $this ex:age ?age . FILTER(?age >= 18) }
              \"\"\" .

            ex:NameRule a sh:SPARQLRule ;
              sh:construct \"\"\"
                PREFIX ex: <http://example.org/>
                CONSTRUCT { $this ex:hasName true . }
                WHERE { $this ex:name ?n . }
              \"\"\" .
        """,
        format="turtle",
    )
    return shapes


def _two_rule_data() -> StarLayerGraph:
    data = StarLayerGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:Alice a ex:Person ; ex:age 30 ; ex:name "Alice" .
        """,
        format="turtle",
    )
    return data


def test_source_rule_provenance_off_by_default_adds_nothing() -> None:
    shapes = _two_rule_shapes()
    data = _two_rule_data()

    result = StarShaclProcessor(shacl_graph=shapes).apply_rules(data_graph=data, meta_shacl=False)

    assert (EX.Alice, EX.isAdult, lit(True)) in result.inferred_graph
    assert (EX.Alice, EX.hasName, lit(True)) in result.inferred_graph
    assert next(result.inferred_graph.triples((None, REIFIES, None)), None) is None
    assert next(result.inferred_graph.triples((None, SH.sourceRule, None)), None) is None


def test_source_rule_provenance_attributes_each_triple_to_its_own_rule() -> None:
    shapes = _two_rule_shapes()
    data = _two_rule_data()

    result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
        data_graph=data,
        meta_shacl=False,
        include_source_rule_provenance=True,
    )

    age_triple = ox.Triple(EX.Alice, EX.isAdult, lit(True))
    name_triple = ox.Triple(EX.Alice, EX.hasName, lit(True))

    assert _source_rule_for(result.inferred_graph, age_triple) == {EX.AgeRule}
    assert _source_rule_for(result.inferred_graph, name_triple) == {EX.NameRule}
    # Not swapped/merged - each triple's provenance is exclusively its own rule.
    assert EX.NameRule not in _source_rule_for(result.inferred_graph, age_triple)
    assert EX.AgeRule not in _source_rule_for(result.inferred_graph, name_triple)


def test_source_rule_provenance_covers_global_sparql_rules_too() -> None:
    shapes = StarLayerGraph()
    shapes.parse(
        data="""
            @prefix ex: <http://example.org/> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:SymmetricPropertyRule a sh:SPARQLRule ;
              sh:construct \"\"\"
                PREFIX ex: <http://example.org/>
                CONSTRUCT { ?o ?p ?s . }
                WHERE { ?p a ex:SymmetricProperty . ?s ?p ?o . }
              \"\"\" .
        """,
        format="turtle",
    )
    data = StarLayerGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:friend a ex:SymmetricProperty .
            ex:Bob ex:friend ex:Caren .
        """,
        format="turtle",
    )

    result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
        data_graph=data,
        meta_shacl=False,
        include_source_rule_provenance=True,
    )

    inferred = ox.Triple(EX.Caren, EX.friend, EX.Bob)
    assert (EX.Caren, EX.friend, EX.Bob) in result.inferred_graph
    assert _source_rule_for(result.inferred_graph, inferred) == {EX.SymmetricPropertyRule}


def test_source_rule_provenance_not_visible_to_executing_rules() -> None:
    """SHACL 1.2 Inference Rules section 9: "the [provenance] triples
    MUST NOT be visible to executing rules." A second rule's own WHERE
    clause here specifically looks for any sh:sourceRule triple - if
    provenance were added mid-execution rather than deferred to the very
    end, this rule would spuriously fire and produce ex:Leak."""
    shapes = StarLayerGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:PersonShape a sh:NodeShape ;
              sh:targetClass ex:Person ;
              sh:rule ex:NameRule, ex:LeakDetectorRule .

            ex:NameRule a sh:SPARQLRule ;
              sh:construct \"\"\"
                PREFIX ex: <http://example.org/>
                CONSTRUCT { $this ex:hasName true . }
                WHERE { $this ex:name ?n . }
              \"\"\" .

            ex:LeakDetectorRule a sh:SPARQLRule ;
              sh:construct \"\"\"
                PREFIX ex: <http://example.org/>
                PREFIX sh: <http://www.w3.org/ns/shacl#>
                CONSTRUCT { ex:Leak ex:detected true . }
                WHERE { ?r sh:sourceRule ?anyRule . }
              \"\"\" .
        """,
        format="turtle",
    )
    data = StarLayerGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:Alice a ex:Person ; ex:name "Alice" .
        """,
        format="turtle",
    )

    result = StarShaclProcessor(shacl_graph=shapes).apply_rules(
        data_graph=data,
        meta_shacl=False,
        include_source_rule_provenance=True,
    )

    assert (EX.Alice, EX.hasName, lit(True)) in result.inferred_graph
    assert (EX.Leak, EX.detected, lit(True)) not in result.inferred_graph
    # And provenance was still correctly added after execution finished.
    name_triple = ox.Triple(EX.Alice, EX.hasName, lit(True))
    assert _source_rule_for(result.inferred_graph, name_triple) == {EX.NameRule}


STSH = Namespace("https://github.com/hidden-graph/starlayer/ns/shacl#")


def _reifiers(graph) -> dict:
    """``{reifier: (rule, layer, order, pass, {reified triple terms})}`` for every reifier that has a ``sh:sourceRule``."""
    out = {}
    for reifier, _, rule in graph.triples((None, SH.sourceRule, None)):
        number = lambda p: int(next(iter(graph.objects(reifier, p))).value)  # noqa: E731
        reified = {o for o in graph.objects(reifier, REIFIES)}
        out[reifier] = (rule, number(STSH.layer), number(STSH.order), number(STSH["pass"]), reified)
    return out


def _run(shapes_ttl: str, data_ttl: str):
    shapes = StarLayerGraph()
    shapes.parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> .\n@prefix ex: <http://example.org/> .\n" + shapes_ttl, format="turtle")
    data = StarLayerGraph()
    data.parse(data="@prefix ex: <http://example.org/> .\n" + data_ttl, format="turtle")
    return StarShaclProcessor(shacl_graph=shapes).apply_rules(data_graph=data, meta_shacl=False, include_source_rule_provenance=True)


def test_one_reifier_for_a_rule_covers_every_triple_it_added_in_that_pass() -> None:
    result = _run(
        """
        ex:R a sh:SPARQLRule ; sh:layer 2 ; sh:order 3 ; sh:construct '''
            PREFIX ex: <http://example.org/>
            CONSTRUCT { ?s ex:flag true } WHERE { ?s a ex:Thing }''' .
        """,
        "ex:a a ex:Thing . ex:b a ex:Thing . ex:c a ex:Thing .",
    )
    reifiers = _reifiers(result.inferred_graph)
    assert len(reifiers) == 1
    (rule, layer, order, pass_number, reified), = reifiers.values()
    assert (rule, layer, order, pass_number) == (EX.R, 2, 3, 1)
    assert reified == {ox.Triple(EX[x], EX.flag, lit(True)) for x in "abc"}


def test_run_once_rule_is_pass_zero() -> None:
    result = _run(
        "ex:R a sh:SPARQLRule ; sh:runOnce true ; sh:construct 'PREFIX ex: <http://example.org/> CONSTRUCT { ex:x ex:p ex:y } WHERE { }' .",
        "",
    )
    assert [r[3] for r in _reifiers(result.inferred_graph).values()] == [0]


def test_a_triple_already_in_the_data_gets_no_record() -> None:
    result = _run(
        "ex:R a sh:SPARQLRule ; sh:construct 'PREFIX ex: <http://example.org/> CONSTRUCT { ex:a ex:flag true } WHERE { ex:a a ex:Thing }' .",
        "ex:a a ex:Thing ; ex:flag true .",
    )
    assert _reifiers(result.inferred_graph) == {}


def test_a_later_rederivation_adds_no_record() -> None:
    """A transitive rule produces its earlier triples again on every pass; only the pass that first added a triple records it."""
    result = _run(
        """
        ex:T a sh:SPARQLRule ; sh:construct '''
            PREFIX ex: <http://example.org/>
            CONSTRUCT { ?a ex:next ?c } WHERE { ?a ex:next ?b . ?b ex:next ?c }''' .
        """,
        "ex:n1 ex:next ex:n2 . ex:n2 ex:next ex:n3 . ex:n3 ex:next ex:n4 . ex:n4 ex:next ex:n5 .",
    )
    seen: dict = {}
    for rule, layer, order, pass_number, reified in _reifiers(result.inferred_graph).values():
        for triple in reified:
            assert triple not in seen, "a triple is recorded once for a rule"
            seen[triple] = pass_number
    assert len(seen) == 6  # n1-n3, n2-n4, n3-n5, n1-n4, n2-n5, n1-n5
    assert sorted(set(seen.values())) == [1, 2]


def test_two_rules_that_add_the_same_triple_in_one_group_are_both_recorded() -> None:
    result = _run(
        """
        ex:A a sh:SPARQLRule ; sh:construct 'PREFIX ex: <http://example.org/> CONSTRUCT { ex:x ex:p ex:y } WHERE { }' .
        ex:B a sh:SPARQLRule ; sh:construct 'PREFIX ex: <http://example.org/> CONSTRUCT { ex:x ex:p ex:y } WHERE { }' .
        """,
        "",
    )
    assert _source_rule_for(result.inferred_graph, ox.Triple(EX.x, EX.p, EX.y)) == {EX.A, EX.B}


def test_a_later_group_rederiving_an_inferred_triple_is_not_recorded() -> None:
    result = _run(
        """
        ex:A a sh:SPARQLRule ; sh:order 1 ; sh:construct 'PREFIX ex: <http://example.org/> CONSTRUCT { ex:x ex:p ex:y } WHERE { }' .
        ex:B a sh:SPARQLRule ; sh:order 2 ; sh:construct 'PREFIX ex: <http://example.org/> CONSTRUCT { ex:x ex:p ex:y } WHERE { }' .
        """,
        "",
    )
    assert _source_rule_for(result.inferred_graph, ox.Triple(EX.x, EX.p, EX.y)) == {EX.A}
