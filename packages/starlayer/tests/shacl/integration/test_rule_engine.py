"""The rule execution algorithm of SHACL 1.2 Inference Rules, section 8 (``starlayer.shacl.rule_engine``).

pySHACL runs each rule to its own fixpoint, one shape after another, and adds what a rule infers before the next rule looks.
The specification has all rules of a layer take part in one iteration; rules of one ``sh:order`` read the same graph; the
rules no shape refers to (global rules, sh:SPARQLRule and sh:TripleRule) join that same iteration; the expected derived
triples of a layer are removed when the layer ends. Each test below fails with pySHACL's loop.
"""

import pyoxigraph as ox
import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import ShapeError, StarShaclProcessor
from starlayer.shacl.engine.terms import RDF as OXRDF
from starlayer.shacl.engine.terms import text, to_engine
from tests.support.terms import NamedNode, Namespace, lit

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")
REIFIES = NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#reifies")


PREFIXES = """
@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix ex: <http://example.org/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def _graph(turtle: str) -> StarGraph:
    graph = StarGraph()
    graph.parse(data=PREFIXES + turtle, format="turtle")
    return graph


def _apply(shapes: str, data: str = "ex:n ex:marker true .", **kwargs):
    return StarShaclProcessor(shacl_graph=_graph(shapes), **{"meta_shacl": False, **kwargs}).apply_shacl_rules(data_graph=_graph(data))


def _two_rules(order_a: str, order_b: str, run_once: str) -> str:
    return f"""
        ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:A, ex:B .
        ex:A a sh:SPARQLRule ; {order_a} {run_once}
          sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT {{ $this ex:p ex:x . }} WHERE {{ }}" .
        ex:B a sh:SPARQLRule ; {order_b} {run_once}
          sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT {{ $this ex:q ?o . }} WHERE {{ $this ex:p ?o . }}" .
    """


class TestOrderGroups:
    def test_rules_of_the_same_order_do_not_see_each_others_triples_in_one_iteration(self) -> None:
        """Both are run-once, so each gets one iteration: B reads the graph as it was before A's triple was added."""
        result = _apply(_two_rules("sh:order 0 ;", "sh:order 0 ;", "sh:runOnce true ;"))

        assert (EX.n, EX.p, EX.x) in result.inferred_graph
        assert (EX.n, EX.q, EX.x) not in result.inferred_graph

    def test_a_later_order_sees_what_an_earlier_order_inferred(self) -> None:
        result = _apply(_two_rules("sh:order 0 ;", "sh:order 1 ;", "sh:runOnce true ;"))

        assert (EX.n, EX.q, EX.x) in result.inferred_graph

    def test_iterating_rules_of_the_same_order_still_reach_the_fixpoint(self) -> None:
        """Not run-once: B misses A in the first iteration and gets it in the second."""
        result = _apply(_two_rules("sh:order 0 ;", "sh:order 0 ;", ""))

        assert (EX.n, EX.q, EX.x) in result.inferred_graph

    def test_both_rules_are_credited_with_a_triple_they_inferred_in_the_same_iteration(self) -> None:
        shapes = """
            ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:A, ex:B .
            ex:A a sh:SPARQLRule ; sh:runOnce true ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:p ex:x . } WHERE { }" .
            ex:B a sh:SPARQLRule ; sh:runOnce true ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:p ex:x . } WHERE { }" .
        """
        result = _apply(shapes, include_source_rule_provenance=True)

        graph = result.inferred_graph
        reifiers = {s for s, _, o in graph.triples((None, REIFIES, None)) if o == ox.Triple(to_engine(EX.n), to_engine(EX.p), to_engine(EX.x))}
        sources = {rule for r in reifiers for rule in graph.objects(r, SH.sourceRule)}
        assert sources == {EX.A, EX.B}


class TestLayers:
    def test_a_fractional_layer_orders_like_any_number(self) -> None:
        """The vocabulary says the layer is numeric (xsd:integer or xsd:decimal); 0.5 used to raise ValueError."""
        shapes = """
            ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:Late, ex:Early .
            ex:Late a sh:SPARQLRule ; sh:layer 1.5 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:b true . } WHERE { $this ex:a true . }" .
            ex:Early a sh:SPARQLRule ; sh:layer 0.5 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:a true . } WHERE { }" .
        """
        result = _apply(shapes)

        assert (EX.n, EX.b, lit(True)) in result.inferred_graph

    def test_a_global_rule_in_a_lower_layer_feeds_a_shape_rule_in_a_higher_layer(self) -> None:
        """The global rule makes ex:n an ex:C; only then does the shape that targets ex:C have a focus node."""
        shapes = """
            ex:Make a sh:SPARQLRule ; sh:layer 0 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ex:n a ex:C . } WHERE { }" .
            ex:CShape a sh:NodeShape ; sh:targetClass ex:C ; sh:rule ex:Use .
            ex:Use a sh:SPARQLRule ; sh:layer 1 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:done true . } WHERE { }" .
        """
        result = _apply(shapes, data="ex:other ex:marker true .")

        assert (EX.n, EX.done, lit(True)) in result.inferred_graph

    def test_a_shape_rule_in_a_lower_layer_feeds_a_global_rule_in_a_higher_layer(self) -> None:
        shapes = """
            ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:First .
            ex:First a sh:SPARQLRule ; sh:layer 0 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:stage1 true . } WHERE { }" .
            ex:Second a sh:SPARQLRule ; sh:layer 1 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:stage2 true . } WHERE { ?s ex:stage1 true . }" .
        """
        result = _apply(shapes)

        assert (EX.n, EX.stage2, lit(True)) in result.inferred_graph

    def test_a_global_run_once_rule_that_mints_blank_nodes_runs_once(self) -> None:
        shapes = """
            ex:Mint a sh:SPARQLRule ; sh:runOnce true ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ex:n ex:has _:fresh . } WHERE { }" .
        """
        result = _apply(shapes)

        assert len(list(result.inferred_graph.triples((EX.n, EX.has, None)))) == 1


class TestGlobalTripleRule:
    def test_a_triple_rule_no_shape_refers_to_infers_its_triple(self) -> None:
        """Section 8: a global rule runs with no focus node; section 11.2 evaluates its terms for it."""
        shapes = "ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:b ."

        result = _apply(shapes)

        assert (EX.a, EX.p, EX.b) in result.inferred_graph

    def test_a_missing_term_is_the_focus_node_and_a_global_rule_has_none(self) -> None:
        shapes = "ex:R a sh:TripleRule ; sh:predicate ex:p ; sh:object ex:b ."

        result = _apply(shapes)

        assert not list(result.inferred_graph.triples((None, EX.p, None)))

    def test_a_deactivated_global_triple_rule_is_ignored(self) -> None:
        shapes = "ex:R a sh:TripleRule ; sh:deactivated true ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:b ."

        result = _apply(shapes)

        assert (EX.a, EX.p, EX.b) not in result.inferred_graph

    def test_a_global_triple_rule_joins_the_layers(self) -> None:
        shapes = """
            ex:R a sh:TripleRule ; sh:layer 0 ; sh:subject ex:n ; sh:predicate ex:stage1 ; sh:object true .
            ex:Second a sh:SPARQLRule ; sh:layer 1 ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ?s ex:stage2 true . } WHERE { ?s ex:stage1 true . }" .
        """
        result = _apply(shapes)

        assert (EX.n, EX.stage2, lit(True)) in result.inferred_graph

    def test_a_global_rule_whose_expression_uses_the_focus_node_is_refused(self) -> None:
        shapes = "ex:R a sh:TripleRule ; sh:subject [ shnex:var \"focusNode\" ] ; sh:predicate ex:p ; sh:object ex:b ."

        with pytest.raises(ShapeError, match="global rule has no focus node") as caught:
            _apply(shapes)

        assert caught.value.kind == "compile"
        assert "ex:R" in str(caught.value) or "http://example.org/R" in str(caught.value)
        assert caught.value.context is not None

    def test_the_focus_node_nested_in_another_expression_is_refused_too(self) -> None:
        shapes = """
            ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ;
              sh:object [ shnex:if [ shnex:var "focusNode" ] ; shnex:then ex:b ; shnex:else ( ex:c [ shnex:var "focusNode" ] ) ] .
        """
        with pytest.raises(ShapeError, match="global rule has no focus node"):
            _apply(shapes)

    @pytest.mark.parametrize(
        ("expression", "reads"),
        [
            ("[ shnex:pathValues ex:q ]", "shnex:pathValues without a shnex:focusNode"),
            ("[ shnex:count [ shnex:pathValues ex:q ] ]", "shnex:pathValues without a shnex:focusNode"),
            ("[ shnex:if [ shnex:exists [ shnex:pathValues ex:q ] ] ; shnex:then ex:b ]", "shnex:pathValues without a shnex:focusNode"),
            ("[ shnex:flatMap [ shnex:pathValues ex:q ] ]", "shnex:flatMap without a shnex:nodes"),
            ("[ shnex:findFirst ex:Sh ]", "shnex:findFirst without a shnex:nodes"),
            ("[ shnex:matchAll ex:Sh ]", "shnex:matchAll without a shnex:nodes"),
            ('[ sh:select "SELECT ?x WHERE { $this <http://example.org/q> ?x }" ]', "sh:select that uses $this"),
            ('[ sh:sparqlExpr "IF(BOUND($this), 1, 2)" ]', "sh:sparqlExpr that uses $this"),
        ],
        ids=["pathValues", "count-of-pathValues", "nested-in-if", "flatMap", "findFirst", "matchAll", "select", "sparqlExpr"],
    )
    def test_a_form_that_reads_the_focus_node_when_it_gives_no_input_is_refused(self, expression: str, reads: str) -> None:
        """Decision 31: a form whose input defaults to the focus node reads it as much as shnex:var does; a global rule has none."""
        shapes = f"ex:Sh a sh:NodeShape . ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object {expression} ."

        with pytest.raises(ShapeError, match="global rule has no focus node") as caught:
            _apply(shapes, data="ex:a ex:q ex:v .")

        assert caught.value.kind == "compile"
        assert f"uses {reads}" in str(caught.value)
        assert caught.value.context is not None

    def test_the_body_of_a_custom_function_that_reads_the_focus_node_is_refused(self) -> None:
        shapes = """
            ex:fn a sh:ListParameterExpressionFunction ; sh:bodyExpression [ shnex:pathValues ex:q ] .
            ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object [ ex:fn ( ex:a ) ] .
        """
        with pytest.raises(ShapeError, match="uses shnex:pathValues without a shnex:focusNode"):
            _apply(shapes, data="ex:a ex:q ex:v .")

    def test_a_form_with_an_explicit_input_that_is_a_constant_still_runs_in_a_global_rule(self) -> None:
        shapes = """
            ex:Sh a sh:NodeShape .
            ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ;
              sh:object [ shnex:concat ( [ shnex:pathValues ex:q ; shnex:focusNode ex:a ]
                                         [ shnex:flatMap [ shnex:pathValues ex:q ] ; shnex:nodes ( ex:a ) ]
                                         [ shnex:findFirst ex:Sh ; shnex:nodes ( ex:a ) ]
                                         [ shnex:count ( ex:a ex:b ) ]
                                         [ sh:select "SELECT ?x WHERE { <http://example.org/a> <http://example.org/q> ?x }" ] ) ] .
        """
        result = _apply(shapes, data="ex:a ex:q ex:v .")

        assert {(EX.a, EX.p, EX.v), (EX.a, EX.p, EX.a), (EX.a, EX.p, lit(2))} <= set(result.inferred_graph)

    def test_the_focus_node_in_the_body_of_a_flat_map_is_the_node_it_runs_at(self) -> None:
        shapes = "ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object [ shnex:flatMap [ shnex:var \"focusNode\" ] ; shnex:nodes ( ex:b ) ] ."

        assert (EX.a, EX.p, EX.b) in _apply(shapes).inferred_graph

    def test_a_shape_rule_may_use_the_forms_that_read_the_focus_node(self) -> None:
        shapes = """
            ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:rule ex:R .
            ex:R a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ;
              sh:object [ shnex:concat ( [ shnex:pathValues ex:q ] [ shnex:findFirst ex:S ] [ sh:select "SELECT ?x WHERE { $this <http://example.org/q> ?x }" ] ) ] .
        """
        result = _apply(shapes, data="ex:a ex:q ex:v .")

        assert (EX.a, EX.p, EX.v) in result.inferred_graph

    def test_a_global_rule_with_an_expression_that_needs_no_focus_node_still_runs(self) -> None:
        shapes = "ex:R a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ( ex:b ex:c ) ."

        result = _apply(shapes)

        assert {(EX.a, EX.p, EX.b), (EX.a, EX.p, EX.c)} <= set(result.inferred_graph)

    def test_a_shape_rule_may_use_the_focus_node(self) -> None:
        shapes = """
            ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:R .
            ex:R a sh:TripleRule ; sh:subject [ shnex:var "focusNode" ] ; sh:predicate ex:p ; sh:object ex:b .
        """
        assert (EX.n, EX.p, EX.b) in _apply(shapes).inferred_graph

    def test_rule_sets_select_global_triple_rules_too(self) -> None:
        shapes = """
            ex:Set a sh:RuleSet ; sh:hasRule ex:In .
            ex:In a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:b .
            ex:Out a sh:TripleRule ; sh:subject ex:a ; sh:predicate ex:p ; sh:object ex:c .
        """
        result = _apply(shapes, rule_set=EX.Set)

        assert (EX.a, EX.p, EX.b) in result.inferred_graph
        assert (EX.a, EX.p, EX.c) not in result.inferred_graph


class TestDerivedTriplesPerLayer:
    SHAPES = """
        ex:RectangleShape a sh:NodeShape ; sh:targetClass ex:Rectangle ;
          sh:property [ sh:path ex:area ; sh:defaultValue 1 ] ;
          sh:rule ex:Layer0, ex:Layer2Without, ex:Layer1With .
        ex:Layer0 a sh:SPARQLRule ; sh:layer 0 ; sh:expectedPredicate ex:area ;
          sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:small0 true . } WHERE { $this ex:area ?a . }" .
        ex:Layer2Without a sh:SPARQLRule ; sh:layer 2 ;
          sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:small1 true . } WHERE { $this ex:area ?a . }" .
        ex:Layer1With a sh:SPARQLRule ; sh:layer 1 ; sh:expectedPredicate ex:area ;
          sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:small2 true . } WHERE { $this ex:area ?a . }" .
    """

    def test_derived_triples_are_computed_for_each_layer_and_removed_when_it_ends(self) -> None:
        result = _apply(self.SHAPES, data="ex:r a ex:Rectangle .")

        graph = result.inferred_graph
        assert (EX.r, EX.small0, lit(True)) in graph, "layer 0 saw the derived area"
        assert (EX.r, EX.small2, lit(True)) in graph, "a layer-1 rule that expects the predicate gets it again"
        assert (EX.r, EX.small1, lit(True)) not in graph, "the area was removed when layer 1 ended"
        assert (EX.r, EX.area, lit(1)) not in graph

    def test_a_derived_triple_a_rule_also_inferred_is_kept(self) -> None:
        shapes = """
            ex:RectangleShape a sh:NodeShape ; sh:targetClass ex:Rectangle ;
              sh:property [ sh:path ex:area ; sh:defaultValue 1 ] ; sh:rule ex:Same .
            ex:Same a sh:SPARQLRule ; sh:expectedPredicate ex:area ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:area 1 . } WHERE { }" .
        """
        result = _apply(shapes, data="ex:r a ex:Rectangle .")

        assert (EX.r, EX.area, lit(1)) in result.inferred_graph


class TestRunOnceAcrossShapes:
    def test_a_run_once_rule_two_shapes_refer_to_runs_once_per_focus_node(self) -> None:
        shapes = """
            ex:S1 a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:Mint .
            ex:S2 a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:Mint .
            ex:Mint a sh:SPARQLRule ; sh:runOnce true ;
              sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:has _:fresh . } WHERE { }" .
        """
        result = _apply(shapes)

        assert len(list(result.inferred_graph.triples((EX.n, EX.has, None)))) == 1


def test_a_rule_that_is_neither_a_triple_rule_nor_a_sparql_rule_is_a_failure() -> None:
    shapes = "ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:Weird . ex:Weird a ex:Other ."

    with pytest.raises(ShapeError):
        _apply(shapes)


def test_provenance_of_rules_run_over_a_graph_with_no_triple_terms_does_not_credit_the_encodings_support_triples() -> None:
    """GitHub issue #167: a SPARQL rule's CONSTRUCT came back with the adapter's support triples (``tt:HASH rdf:subject ...``), which were
    counted as inferred and then broke the reifier built for them ("the subject of a triple term must be an IRI or blank node")."""
    from starlayer import starontology
    from starlayer.shacl import apply_shacl_rules

    data = _graph("ex:P sh:values _:b . ex:Q sh:maxCount 1 .")
    rules = starontology.get_ontology_graph("shacl_shacl_rules")

    plain = apply_shacl_rules(data, shacl_graph=rules)
    traced = apply_shacl_rules(data, shacl_graph=rules, include_source_rule_provenance=True)

    assert len(plain.inferred_graph) == 3
    inferred = {t for t in traced.inferred_graph if t[1] == OXRDF.type}
    assert inferred == set(plain.inferred_graph)
    assert not [t for t in traced.inferred_graph if text(t[0]).startswith("urn:starlayer:tt:")]


class TestTargetsThatDependOnInferredTriples:
    """GitHub issue #182: implicit class targets and ``sh:targetWhere`` are read from the graph as the rules add triples, not once before."""

    MAKE = 'ex:Make a sh:SPARQLRule ; sh:runOnce true ; sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { ex:n a ex:C } WHERE { }" .'
    USE = 'ex:Use a sh:SPARQLRule ; sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT { $this ex:done true } WHERE { }" .'

    def test_a_shape_class_reaches_the_instances_a_rule_adds(self) -> None:
        shapes = self.MAKE + " ex:C a sh:ShapeClass ; sh:rule ex:Use . " + self.USE

        result = _apply(shapes, data="ex:other ex:marker true .")

        assert (EX.n, EX.done, lit(True)) in result.inferred_graph

    def test_a_target_where_shape_reaches_the_nodes_a_rule_makes_conform(self) -> None:
        shapes = self.MAKE + " ex:S a sh:NodeShape ; sh:targetWhere [ sh:class ex:C ] ; sh:rule ex:Use . " + self.USE

        result = _apply(shapes, data="ex:other ex:marker true .")

        assert (EX.n, EX.done, lit(True)) in result.inferred_graph

    def test_nothing_is_resolved_again_when_the_shapes_have_no_such_targets(self) -> None:
        """No extra cost for the ordinary shapes graph: the engine is given no resolver."""
        shapes = "ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule ex:Use . " + self.USE

        result = _apply(shapes)

        assert (EX.n, EX.done, lit(True)) in result.inferred_graph
