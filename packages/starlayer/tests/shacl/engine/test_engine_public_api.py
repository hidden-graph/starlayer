"""The public SHACL API on the native engine: result types and option handling (``starlayer.shacl._adapter``)."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pytest
from pyoxigraph import NamedNode as URIRef
from rdflib import Graph
from starlayer.errors import ExecutionError
from starlayer.graph import StarGraph
from starlayer.graph.entailment import ENTAILMENT
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import (
    RulesResult,
    StarShacl,
    ValidationReport,
    apply_shacl_rules,
    evaluate,
    extract_subgraph,
    validate,
)
from starlayer.shacl._adapter import (
    conformance_disallows_for,
    translate_validate_options,
)
from starlayer.shacl.engine.terms import RDF, SH
from starlayer.shacl.validation_modes import resolve_mode_options

PFX = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
EX = "http://example.org/"
SHAPES = "ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."
BAD = "ex:a a ex:T ."
GOOD = "ex:a a ex:T ; ex:p 1 ."
RULES = (
    "ex: a sh:ShapesGraph ; sh:declare [ sh:prefix 'ex' ; sh:namespace 'http://example.org/' ] . "
    "ex:R a sh:NodeShape ; sh:targetClass ex:T ; sh:rule ex:R1 . "
    "ex:R1 a sh:SPARQLRule ; sh:prefixes ex: ; sh:construct 'CONSTRUCT { $this ex:flag ex:yes } WHERE { }' ."
)


def g(ttl: str, ident: str | None = None) -> StarGraph:
    graph = StarGraph(identifier=URIRef(ident)) if ident else StarGraph()
    graph.parse(data=PFX + ttl, format="turtle")
    return graph


# ---------------------------------------------------------------------------------------------------------------------
# results


class TestResultTypes:
    def test_native_validation_result_has_every_old_field(self):
        result = validate(data_graph=g(BAD), shacl_graph=g(SHAPES))
        assert isinstance(result, ValidationReport)
        assert result.conforms is False
        assert isinstance(result.report_graph, StarGraph)
        assert isinstance(result.report_text, str) and "Conforms: False" in result.report_text
        assert result.data_graph is None
        assert result.diagnostics is not None and result.diagnostics.report_triples == len(result.report_graph)
        assert any(True for _ in result.report_graph.subjects(RDF.type, SH.ValidationReport))

    def test_conforming_native_result(self):
        result = validate(data_graph=g(GOOD), shacl_graph=g(SHAPES))
        assert result.conforms is True and "Conforms: True" in result.report_text

    def test_positional_construction(self):
        result = ValidationReport(True, Graph(), "text", None, None)
        graph = Graph()
        rules = RulesResult(graph)
        assert rules.inferred_graph is graph and result.conforms is True

    def test_apply_rules_returns_a_rules_result(self):
        result = apply_shacl_rules(data_graph=g(BAD + RULES), shacl_graph=g(RULES))
        assert isinstance(result, RulesResult)
        assert not hasattr(result, "validation")
        assert (URIRef(EX + "a"), URIRef(EX + "flag"), URIRef(EX + "yes")) in result.inferred_graph
        assert len(result.inferred_graph) == 1  # only what the rules produced, not the base triples

    def test_apply_rules_does_not_mutate_the_data_graph(self):
        data = g(BAD)
        before = set(data)
        apply_shacl_rules(data_graph=data, shacl_graph=g(RULES))
        assert set(data) == before

    def test_apply_rules_rule_set_argument(self):
        shapes = g(
            "ex: a sh:ShapesGraph ; sh:declare [ sh:prefix 'ex' ; sh:namespace 'http://example.org/' ] . "
            "ex:Set a sh:RuleSet ; sh:hasRule ex:r1 . ex:Other a sh:RuleSet ; sh:hasRule ex:r2 . "
            "ex:r1 a sh:SPARQLRule ; sh:prefixes ex: ; "
            "sh:construct 'CONSTRUCT { ex:a ex:p1 ex:v } WHERE { }' . "
            "ex:r2 a sh:SPARQLRule ; sh:prefixes ex: ; "
            "sh:construct 'CONSTRUCT { ex:a ex:p2 ex:v } WHERE { }' ."
        )
        result = apply_shacl_rules(data_graph=g(BAD), shacl_graph=shapes, rule_set=URIRef(EX + "Set"))
        predicates = {p for _, p, _ in result.inferred_graph}
        assert predicates == {URIRef(EX + "p1")}

    def test_evaluate_and_extract_subgraph_return_graphs(self):
        shapes = g(SHAPES)
        data = g(GOOD)
        evaluated = evaluate(data_graph=data, shacl_graph=shapes)
        assert (URIRef(EX + "a"), URIRef(EX + "p"), None) in evaluated
        sub = extract_subgraph(data_graph=data, shacl_graph=shapes)
        assert (URIRef(EX + "a"), URIRef(EX + "p"), None) in sub

    def test_schema_close_shape_and_extract_shapes_graph_run_natively(self):
        schema = StarShacl(
            g("ex:M a sh:ShapesGraph ; rdfs:member ex:S . " + SHAPES)
        )
        assert schema.extract_shapes_graph(URIRef(EX + "M")) is not None
        closed = schema.close_shape(URIRef(EX + "S"))
        assert (URIRef(EX + "S"), SH.closed, None) in closed or len(closed) >= len(g(SHAPES))


# ---------------------------------------------------------------------------------------------------------------------
# option translation


class TestTranslation:
    def test_mode_presets(self):
        validation = translate_validate_options(resolve_mode_options("validation"))
        assert validation["rules"] is None and validation["inplace"] is False
        assert "meta_shacl" not in validation
        rules = translate_validate_options(resolve_mode_options("rules"))
        assert rules["rules"] is True and rules["inplace"] is True
        debug = translate_validate_options(resolve_mode_options("debug"))
        assert debug["rules"] is None and debug["inplace"] is False

    def test_rules_option_passes_through(self):
        for value in (None, True, False):
            assert translate_validate_options(resolve_mode_options("validation", overrides={"rules": value}))["rules"] is value

    def test_advanced_false_means_no_rules_and_warns(self):
        with pytest.warns(DeprecationWarning, match="rules=False"):
            assert translate_validate_options(resolve_mode_options("validation", overrides={"advanced": False}))["rules"] is False

    @pytest.mark.parametrize(
        ("allow_warnings", "allow_infos", "expected"),
        [(False, False, None), (True, False, SH.Violation), (False, True, SH.Warning), (True, True, SH.Violation)],
    )
    def test_allow_warnings_and_infos_map_to_conformance_disallows(self, allow_warnings, allow_infos, expected):
        assert conformance_disallows_for(allow_warnings, allow_infos) == expected
        options = resolve_mode_options(None, overrides={"allow_warnings": allow_warnings, "allow_infos": allow_infos})
        assert translate_validate_options(options)["conformance_disallows"] == expected

    def test_direct_options_pass_through(self):
        options = resolve_mode_options(
            None, overrides={"abort_on_first": True, "inplace": True, "meta_shacl": True}
        )
        out = translate_validate_options(options)
        assert out["abort_on_first"] is True and "max_validation_depth" not in out
        assert out["inplace"] is True and out["meta_shacl"] is True

    @pytest.mark.parametrize(
        "name", ["js", "sparql_mode", "do_owl_imports", "focus_nodes", "use_shapes", "serialize_report_graph", "iterate_rules", "decode_report"]
    )
    def test_options_of_the_earlier_validator_are_unknown(self, name):
        with pytest.raises(TypeError, match=name):
            validate(data_graph=g(GOOD), shacl_graph=g(SHAPES), **{name: True})

    def test_the_rules_preset_runs_rules(self):
        assert translate_validate_options(resolve_mode_options("rules"))["rules"] is True

    def test_allow_warnings_changes_conformance_natively(self):
        shapes = g(
            "ex:S a sh:NodeShape ; sh:targetClass ex:T ; "
            "sh:property [ sh:path ex:p ; sh:minCount 1 ; sh:severity sh:Warning ] ."
        )
        assert validate(data_graph=g(BAD), shacl_graph=shapes).conforms is False
        assert validate(data_graph=g(BAD), shacl_graph=shapes, allow_warnings=True).conforms is True
        assert validate(data_graph=g(BAD), shacl_graph=shapes, allow_infos=True).conforms is False

    def test_inplace_adds_inferred_triples_to_the_callers_graph(self):
        data = g(BAD)
        result = validate(data_graph=data, shacl_graph=g(RULES), mode="rules")
        assert result.data_graph is data
        assert (URIRef(EX + "a"), URIRef(EX + "flag"), URIRef(EX + "yes")) in data

    def test_plain_validation_never_mutates_the_data_graph(self):
        data = g(BAD)
        before = set(data)
        result = validate(data_graph=data, shacl_graph=g(RULES))
        assert result.data_graph is None and set(data) == before

    def test_provenance_options(self):
        result = validate(
            data_graph=g(GOOD),
            shacl_graph=g(SHAPES),
            data_graph_iri=URIRef(EX + "data"),
            shapes_graph_iri=URIRef(EX + "shapes"),
            provenance=True,
        )
        assert not list(result.report_graph.triples((None, SH.usedDataGraph, None)))  # the report graph is the Core report only
        assert result.data_graph_iri == URIRef(EX + "data") and result.shapes_graph_iri == URIRef(EX + "shapes")
        report = result.provenance.graph
        node = next(report.subjects(RDF.type, SH.ValidationReport))
        activity = next(report.subjects(RDF.type, SH.ShaclActivity))
        assert (activity, URIRef("http://www.w3.org/ns/prov#generated"), node) in report
        assert (activity, SH.usedDataGraph, URIRef(EX + "data")) in report
        assert (activity, SH.usedShapesGraph, URIRef(EX + "shapes")) in report
        assert not list(report.triples((node, SH.usedDataGraph, None)))
        assert not list(report.triples((node, SH.usedShapesGraph, None)))

    def test_ont_graph_is_part_of_the_base_graph_and_the_data_graph_is_not_changed(self):
        shapes = g("ex:S a sh:NodeShape ; sh:targetClass ex:Super ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .")
        data = g("ex:a a ex:Sub .")
        ont = g("ex:Sub rdfs:subClassOf ex:Super .")
        assert validate(data_graph=data, shacl_graph=shapes).conforms is True
        # #225: the ontology is part of the base graph with or without a regime, so a class target reads its rdfs:subClassOf as if merged by hand
        assert validate(data_graph=data, shacl_graph=shapes, entailment=StarEntailment(ont_graph=ont)).conforms is False
        result = validate(data_graph=data, shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
        assert result.conforms is False
        assert len(ont) == 1 and (URIRef(EX + "a"), RDF.type, URIRef(EX + "Super")) not in data

    def test_provenance_records_the_options_apart_from_the_report(self):
        result = validate(data_graph=g(GOOD), shacl_graph=g(SHAPES), provenance=True)
        assert any(True for _ in result.provenance.graph.triples((None, URIRef("urn:starlayer:shacl-engine:option:abortOnFirst"), None)))  # the options are properties of the activity
        assert not any(True for _ in result.report_graph.triples((None, URIRef("urn:starlayer:shacl-engine:option:abortOnFirst"), None)))

    def test_unresolved_owl_imports_raise_like_the_old_default(self):
        shapes = g(SHAPES + " <http://example.org/onto> <http://www.w3.org/2002/07/owl#imports> <http://example.org/missing> .")
        with pytest.raises(ExecutionError, match="owl:imports") as caught:
            validate(data_graph=g(GOOD), shacl_graph=shapes)
        assert caught.value.kind == "import"
        assert validate(data_graph=g(GOOD), shacl_graph=shapes, follow_imports=False).conforms is True

    def test_imports_loader_is_used(self):
        shapes = g(SHAPES + " <http://example.org/onto> <http://www.w3.org/2002/07/owl#imports> <http://example.org/mod> .")
        calls = []

        def loader(iri):
            calls.append(iri)
            return g("<http://example.org/mod> a <http://www.w3.org/2002/07/owl#Ontology> . ex:Extra a sh:NodeShape ; sh:targetClass ex:T ; sh:property [ sh:path ex:q ; sh:minCount 1 ] .")

        result = validate(data_graph=g(GOOD), shacl_graph=shapes, imports_loader=as_test_loader(loader))
        assert calls and result.conforms is False  # the imported shape demands ex:q

    def test_meta_shacl_preflight_rejects_a_bad_shapes_graph(self):
        bad = g("ex:S a sh:NodeShape ; sh:targetClass ex:T ; sh:minCount 'x' ; sh:path 3 .")
        with pytest.raises(Exception, match="(?i)shacl|shape|constraint|meta"):
            validate(data_graph=g(GOOD), shacl_graph=bad, meta_shacl=True)

    def test_unknown_option_is_a_type_error_before_anything_runs(self):
        with pytest.raises(TypeError, match="not_an_option"):
            validate(data_graph=g(GOOD), shacl_graph=g(SHAPES), not_an_option=1)
