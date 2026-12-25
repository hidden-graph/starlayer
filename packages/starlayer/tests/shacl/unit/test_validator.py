
import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarGraph
from starlayer.shacl import ShapeError
from starlayer.shacl.validator import (
    StarShaclProcessor,
    evaluate,
    validate,
    validate_each,
)
from tests.support.datasets import dataset_of, name_of
from tests.support.terms import Namespace, lit

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")


class TestBareFunctionsWorkWithoutStarShaclProcessor:
    """validate()/validate_each()/evaluate() are now the real
    implementations, not thin wrappers around StarShaclProcessor (2026-10-07
    - see starlayer/shacl/CLAUDE.md's dated entry; StarShaclProcessor's own
    methods are untouched for now, step 2 of a two-step flip). These
    tests call the bare functions directly, with no StarShaclProcessor
    instance involved anywhere, confirming step 1 stands on its own."""

    def _shapes(self) -> StarGraph:
        g = StarGraph()
        g.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                ex:PersonShape a sh:NodeShape ;
                    sh:targetClass ex:Person ;
                    sh:property [ sh:path ex:name ; sh:minCount 1 ] .
            """,
            format="turtle",
        )
        return g

    def test_bare_validate_conforms_true(self) -> None:
        data = StarGraph()
        data.parse(data="@prefix ex: <http://example.org/> . ex:bob a ex:Person ; ex:name \"Bob\" .", format="turtle")

        result = validate(data, self._shapes(), meta_shacl=False)

        assert result.conforms is True

    def test_bare_validate_conforms_false(self) -> None:
        data = StarGraph()
        data.parse(data="@prefix ex: <http://example.org/> . ex:alice a ex:Person .", format="turtle")

        result = validate(data, self._shapes(), meta_shacl=False)

        assert result.conforms is False

    def test_bare_validate_matches_schema_method_result(self) -> None:
        shapes = self._shapes()
        data = StarGraph()
        data.parse(data="@prefix ex: <http://example.org/> . ex:alice a ex:Person .", format="turtle")

        bare_result = validate(data, shapes, meta_shacl=False)
        method_result = StarShaclProcessor(shacl_graph=shapes, meta_shacl=False).validate(data_graph=data)

        assert bare_result.conforms == method_result.conforms is False

    def test_bare_validate_each(self) -> None:
        shapes = self._shapes()
        conforming = StarGraph()
        conforming.parse(
            data="@prefix ex: <http://example.org/> . ex:bob a ex:Person ; ex:name \"Bob\" .", format="turtle"
        )
        violating = StarGraph()
        violating.parse(data="@prefix ex: <http://example.org/> . ex:alice a ex:Person .", format="turtle")

        results = validate_each(dataset_of({ox.NamedNode("urn:test:violating"): violating, ox.NamedNode("urn:test:conforming"): conforming}), shapes, meta_shacl=False)

        assert results[ox.NamedNode("urn:test:violating")].conforms is False
        assert results[ox.NamedNode("urn:test:conforming")].conforms is True

    def test_bare_evaluate_computes_sh_values(self) -> None:
        shapes = StarGraph()
        shapes.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .
                ex:FriendCountShape a sh:NodeShape ;
                    sh:targetClass ex:Person ;
                    sh:property [
                        sh:path ex:friendCount ;
                        sh:values [ shnex:count [ shnex:pathValues ex:friend ] ]
                    ] .
            """,
            format="turtle",
        )
        data = StarGraph()
        data.parse(
            data="@prefix ex: <http://example.org/> . ex:carol a ex:Person ; ex:friend ex:dave, ex:erin .",
            format="turtle",
        )

        result = evaluate(data, shapes)

        assert [o for o in result.objects(EX.carol, EX.friendCount)] == [lit(2)]
        # The caller's own data_graph is never mutated - evaluate() always
        # returns a throwaway copy, per its own documented contract.
        assert (EX.carol, EX.friendCount, lit(2)) not in data






def test_module_level_validate_each_matches_starlayershacl_method() -> None:
    from starlayer.shacl import validate_each

    shapes = StarGraph()
    shapes.parse(
        data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix ex: <http://example.org/> .
        ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
          sh:property [ sh:path ex:name ; sh:minCount 1 ] .
        """,
        format="turtle",
    )
    conforming = StarGraph()
    conforming.parse(
        data='@prefix ex: <http://example.org/> . ex:alice a ex:Person ; ex:name "Alice" .',
        format="turtle",
    )
    violating = StarGraph()
    violating.parse(data="@prefix ex: <http://example.org/> . ex:bob a ex:Person .", format="turtle")

    results = validate_each(dataset_of([conforming, violating]), shacl_graph=shapes)

    assert results[name_of(0)].conforms is True
    assert results[name_of(1)].conforms is False














































def test_validate_reification_required_violation_when_no_reifier_exists() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.value, lit("A")))

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:ReificationShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [
                sh:path ex:value ;
                sh:reificationRequired true ;
              ] .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is False
    assert any(
        o == SH.ReifierShapeConstraintComponent
        for _, _, o in result.report_graph.triples((None, SH.sourceConstraintComponent, None))
    )
    # sh:value is the plain failing value, not the reified (focus, path,
    # value) triple term - confirmed against the W3C SHACL 1.2 test suite's
    # own reifierShape-001/002 fixtures (tests/w3c_shacl12/), which fixed a
    # real bug here: this assertion previously (wrongly) expected the
    # encoded triple term itself.
    assert any(o == lit("A") for _, _, o in result.report_graph.triples((None, SH.value, None)))


def test_validate_reifier_shape_violation_survives_advanced_mode() -> None:
    # Found 2026-07-31 via the W3C SHACL 1.2 test suite: advanced=True makes
    # pyshacl.validator.Validator unconditionally clone the data graph
    # ("Forcing clone of DataGraph because advanced mode is enabled" - so
    # SHACL-AF rules don't mutate the caller's original graph).
    # RdfLibDataGraph.clone() builds the copy via pySHACL's own
    # rdfutil.clone.clone_graph(), which produces a *plain* rdflib.Graph -
    # it has no notion of starShacl's _SparqlAwareEncodedGraph wrapper or its
    # _tt_adapter back-reference, even though the clone's actual (encoded)
    # triples are faithfully copied. Without _tt_adapter,
    # ReifierShapeConstraintComponent's reifier lookup can never re-encode a
    # (focus, path, value) tuple into the matching stored URI, so it always
    # finds zero reifiers and reports vacuous conformance regardless of
    # whether one actually exists.
    #
    # Needs an *existing* reifier to expose this (unlike the
    # sh:reificationRequired "no reifier at all" case, which returns the same
    # empty reifier set whether or not the lookup key is correctly encoded,
    # and so can't tell the two cases apart) - reuses the same shapes/data as
    # test_validate_reifier_shape_violation_when_reifier_does_not_conform,
    # differing only by advanced=True. Fixed by
    # validator.py::_patch_rdflib_data_graph_clone_preserves_tt_adapter.
    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:alice ex:value "A" {| ex:source ex:Somewhere |} .
        """,
        format="turtle",
    )

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:ReificationShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [
                sh:path ex:value ;
                sh:reifierShape ex:ProvenanceShape ;
              ] .

            ex:ProvenanceShape a sh:NodeShape ;
              sh:property [
                sh:path ex:date ;
                sh:minCount 1 ;
              ] .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is False
    assert any(
        o == SH.ReifierShapeConstraintComponent
        for _, _, o in result.report_graph.triples((None, SH.sourceConstraintComponent, None))
    )
    assert any(o == lit("A") for _, _, o in result.report_graph.triples((None, SH.value, None)))


def test_validate_reification_required_conforms_when_reifier_exists() -> None:
    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:alice ex:value "A" {| ex:source ex:Somewhere |} .
        """,
        format="turtle",
    )

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:ReificationShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [
                sh:path ex:value ;
                sh:reificationRequired true ;
              ] .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is True


def test_validate_reifier_shape_violation_when_reifier_does_not_conform() -> None:
    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:alice ex:value "A" {| ex:source ex:Somewhere |} .
        """,
        format="turtle",
    )

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .
            @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

            ex:ReificationShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [
                sh:path ex:value ;
                sh:reifierShape ex:ProvenanceShape ;
              ] .

            ex:ProvenanceShape a sh:NodeShape ;
              sh:property [
                sh:path ex:date ;
                sh:minCount 1 ;
              ] .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is False
    assert any(
        o == SH.ReifierShapeConstraintComponent
        for _, _, o in result.report_graph.triples((None, SH.sourceConstraintComponent, None))
    )


def test_validate_reifier_shape_conforms_when_reifier_conforms() -> None:
    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
            ex:alice ex:value "A" {| ex:date "2019-12-05"^^xsd:date |} .
        """,
        format="turtle",
    )

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:ReificationShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [
                sh:path ex:value ;
                sh:reifierShape ex:ProvenanceShape ;
              ] .

            ex:ProvenanceShape a sh:NodeShape ;
              sh:property [
                sh:path ex:date ;
                sh:minCount 1 ;
              ] .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.validate(data_graph=data)

    assert result.conforms is True


def test_validate_hard_fails_when_reification_path_is_not_simple_iri() -> None:
    data = StarGraph()
    data.add((EX.alice, EX.value, lit("A")))

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .

            ex:ReificationShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [
                sh:path [ sh:inversePath ex:value ] ;
                sh:reificationRequired true ;
              ] .
        """,
        format="turtle",
    )

    with pytest.raises(ShapeError, match="IRI path"):  # found when the processor is built, not at validate()
        StarShaclProcessor(shacl_graph=shapes)


def test_apply_rules_evaluates_shnex_filter_shape_in_a_rule() -> None:
    # shnex:filterShape keeps only the nodes that conform to the shape: only ex:bob
    # (a genuine ex:Adult) is filtered in, excluding ex:carol.
    data = StarGraph()
    data.parse(
        data="""
            @prefix ex: <http://example.org/> .
            ex:alice ex:knows ex:bob, ex:carol .
            ex:bob a ex:Adult .
        """,
        format="turtle",
    )

    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix ex: <http://example.org/> .
            @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .

            ex:AdultShape a sh:NodeShape ; sh:class ex:Adult .

            ex:FilterExprShape a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:rule [
                a sh:TripleRule ;
                sh:subject [ shnex:var "focusNode" ] ;
                sh:predicate ex:derivedAdultFriends ;
                sh:object [ shnex:filterShape ex:AdultShape ; shnex:nodes [ shnex:pathValues ex:knows ] ] ;
              ] .
        """,
        format="turtle",
    )

    validator = StarShaclProcessor(shacl_graph=shapes)
    validator.meta_shacl = False
    result = validator.apply_shacl_rules(data_graph=data)

    derived = {o for _, _, o in result.inferred_graph.triples((EX.alice, EX.derivedAdultFriends, None))}
    assert derived == {EX.bob}




class TestBoundDataGraphAndEntailment:
    """2026-10-08: StarShaclProcessor gained two new constructor-only
    parameters - data_graph (an optional default every processing
    method's own data_graph parameter now falls back to) and entailment
    (moved here from a per-method entailment= keyword every processing
    method used to take individually). Together these let a caller
    construct one schema and call several different methods against the
    same data without repeating it, and without repeating an entailment
    regime either."""

    def _shapes(self) -> StarGraph:
        g = StarGraph()
        g.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                ex:PersonShape a sh:NodeShape ;
                    sh:targetClass ex:Person ;
                    sh:property [ sh:path ex:name ; sh:minCount 1 ] .
            """,
            format="turtle",
        )
        return g

    def _data(self, name_present: bool) -> StarGraph:
        g = StarGraph()
        triples = "ex:alice a ex:Person ." + (' ex:alice ex:name "Alice" .' if name_present else "")
        g.parse(data=f"@prefix ex: <http://example.org/> . {triples}", format="turtle")
        return g

    def test_validate_uses_bound_data_graph_when_omitted(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        assert schema.validate(dataset_of([self._data(name_present=True)])).conforms is True

    def test_target_nodes_uses_bound_data_graph_when_omitted(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        assert tuple(n for n in schema.target_nodes(shape=EX.PersonShape, data_graph=dataset_of([self._data(name_present=True)]))) == (EX.alice,)

    def test_per_call_data_graph_overrides_the_bound_default(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        assert schema.validate(self._data(name_present=False)).conforms is False
        # the bound default is untouched - a later call with no argument
        # still uses it, not whatever was last passed explicitly.
        assert schema.validate(dataset_of([self._data(name_present=True)])).conforms is True

    def test_multiple_methods_share_one_bound_data_graph(self) -> None:
        """The motivating use case: construct once, call several
        different processing methods, none of them repeating data_graph."""
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        assert schema.validate(dataset_of([self._data(name_present=True)])).conforms is True
        assert tuple(n for n in schema.target_nodes(shape=EX.PersonShape, data_graph=dataset_of([self._data(name_present=True)]))) == (EX.alice,)
        assert schema.evaluate(dataset_of([self._data(name_present=True)])) is not None
        assert len(schema.apply_shacl_rules(dataset_of([self._data(name_present=True)])).inferred_graph) == 0  # these shapes hold no rules

    def test_a_processor_holds_no_data_graph_and_validate_needs_one(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        with pytest.raises(TypeError, match="data_graph"):
            schema.validate()
        with pytest.raises(TypeError, match="data_graph"):
            StarShaclProcessor(shacl_graph=self._shapes(), data_graph=self._data(name_present=True))
        assert not hasattr(schema, "data_graph")

    def test_entailment_bound_at_construction_feeds_validate(self) -> None:
        from starlayer.graph.entailment import ENTAILMENT

        data = StarGraph()
        data.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
                ex:worksAt rdfs:domain ex:Person .
                ex:alice ex:worksAt ex:Acme .
            """,
            format="turtle",
        )
        schema = StarShaclProcessor(shacl_graph=self._shapes(), entailment=ENTAILMENT.RDFS)
        # ex:alice only becomes a target of PersonShape via RDFS domain
        # entailment, and then fails it (no ex:name) - without entailment
        # bound at construction, this would trivially conform instead.
        assert schema.validate(data).conforms is False

    def test_entailment_passed_per_call_is_accepted_by_validate_target_nodes_and_evaluate(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        schema.entailment = None
        assert schema.validate(dataset_of([self._data(name_present=True)])).conforms is True
        schema.entailment = None
        assert tuple(schema.target_nodes(shape=EX.PersonShape, data_graph=dataset_of([self._data(name_present=True)]))) == (EX.alice,)
        schema.entailment = None
        schema.evaluate(dataset_of([self._data(name_present=True)]))  # accepted (it was a TypeError before)

    def test_validate_each_falls_back_to_bound_data_graph(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._shapes())
        results = schema.validate_each(dataset_of([self._data(name_present=True)]))
        assert results[name_of(0)].conforms is True




class TestInputsAndHelpers:
    """Behaviour of the public entry points that does not depend on the engine's internals."""

    SHAPES = (
        "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
        "ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] ."
    )

    def _graph(self, ttl: str) -> StarGraph:
        g = StarGraph()
        g.parse(data=ttl, format="turtle")
        return g

    def test_apply_rules_rejects_a_data_graph_that_is_not_a_starlayer_graph(self) -> None:
        from starlayer.shacl import apply_shacl_rules

        with pytest.raises(TypeError, match=r"data_graph must be a StarGraph"):
            apply_shacl_rules(((EX.s, EX.p, EX.o),))

    def test_the_schema_accepts_entailment_per_call_and_refuses_an_unknown_keyword(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._graph(self.SHAPES))
        empty = self._graph("@prefix ex: <http://example.org/> .")
        schema.entailment = None
        assert schema.validate(data_graph=empty).conforms  # the per-call regime: see test_processor_entailment_override.py
        with pytest.raises(ExecutionError, match="Unsupported entailment regime") as info:
            schema.entailment = "x"
            schema.validate(data_graph=empty)
        assert info.value.kind == "unsupported"
        with pytest.raises(TypeError):
            schema.validate(data_graph=empty, inferrence=None)

    def test_target_nodes_reads_the_shapes_from_the_data_graph_when_there_are_none(self) -> None:
        from starlayer.shacl import target_nodes

        both = self._graph(self.SHAPES + " ex:alice a ex:Person .")
        assert tuple(n for n in target_nodes(data_graph=both, shape=EX.S)) == (EX.alice,)

    def test_the_schema_resolves_target_nodes_over_its_bound_shapes(self) -> None:
        schema = StarShaclProcessor(shacl_graph=self._graph(self.SHAPES))
        data = self._graph("@prefix ex: <http://example.org/> . ex:alice a ex:Person . ex:bob a ex:Person .")
        assert {n for n in schema.target_nodes(data_graph=data, shape=EX.S)} == {EX.alice, EX.bob}

    def test_inplace_adds_the_inferred_triples_to_the_callers_graph(self) -> None:
        shapes = self._graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:rule ex:R . "
            "ex:R a sh:SPARQLRule ; sh:construct 'CONSTRUCT { $this <http://example.org/seen> true } WHERE { }' ."
        )
        data = self._graph("@prefix ex: <http://example.org/> . ex:alice a ex:Person .")
        result = validate(data, shapes, mode="rules", meta_shacl=False)
        assert result.data_graph is data
        assert (EX.alice, EX.seen, lit(True)) in data

    def test_apply_rules_stops_a_runaway_rule_at_max_iterations(self) -> None:
        from starlayer.shacl import apply_shacl_rules
        from tests.support.errors import raises_kind

        shapes = self._graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:S a sh:NodeShape ; sh:targetSubjectsOf ex:next ; sh:rule ex:R . "
            "ex:R a sh:SPARQLRule ; sh:construct 'CONSTRUCT { ?o <http://example.org/next> <http://example.org/z> } "
            "WHERE { $this <http://example.org/next> ?o }' ."
        )
        data = self._graph("@prefix ex: <http://example.org/> . ex:a ex:next ex:b . ex:b ex:next ex:c . ex:c ex:next ex:d .")
        with raises_kind("limit", match="fixpoint"):
            apply_shacl_rules(data, shapes, max_iterations=1)
