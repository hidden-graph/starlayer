from tests.support.loaders import as_test_loader
import pytest
from starlayer.graph import StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import StarShacl
from starlayer.shacl.engine.terms import text
from tests.support.terms import RDF, NamedNode, Namespace, lit

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")
# SHACL 1.2 Core sections 6.7.1.5-6.7.1.8 (added to the published spec
# 2026-08-03, found via a spec-drift audit - see docs/shacl12-gap-matrix.md)
# add sh:usedDataGraph/sh:usedShapesGraph/sh:usedConfiguration/
# sh:ProcessorConfiguration to the validation report vocabulary: all
# optional (MAY) provenance metadata a processor can choose to populate.
# sh:usedDataGraph/sh:usedShapesGraph need the caller to supply IRI identity
# for graphs that are normally anonymous in-memory rdflib.Graphs - no
# default/invented IRI. sh:usedConfiguration/sh:ProcessorConfiguration is
# opt-in (provenance=True) since the spec leaves its
# properties fully undefined - an empty blank node by default on every
# report would be pure noise.
# Since 2026-11-23 all of it is on a sh:ShaclActivity that prov:generated
# the report (Profiling "Persisting validation results with context"), never on
# the report node.
PROV = Namespace("http://www.w3.org/ns/prov#")
AGENT = NamedNode("https://github.com/hidden-graph/starlayer/tree/main/packages/starlayer/starlayer/shacl")
OLD = (SH.usedDataGraph, SH.usedShapesGraph, SH.usedConfiguration)


def _report_node(g):
    return next(g.subjects(RDF.type, SH.ValidationReport))


def _activity(g):
    """The one activity of the report graph; its ``prov:generated`` is the report node."""
    found = list(g.subjects(RDF.type, SH.ShaclActivity))
    assert len(found) == 1
    assert (found[0], PROV.generated, _report_node(g)) in g
    return found[0]


def test_the_processor_settings_use_the_names_a_run_records():
    """``to_dict()`` of a processor and the options a run records name the shared options alike (``SLOPT_NAMES``)."""
    import json

    from starlayer.graph import ENTAILMENT
    from starlayer.shacl.engine.api import _owl_direct_options
    from starlayer.shacl.engine.report import _OPTION
    from starlayer.shacl.validator import ENTAILMENT_SLOPT_NAMES, SLOPT_NAMES

    processor = StarShacl(
        _shapes(), entailment=StarEntailment(ENTAILMENT.RDFS, follow_imports=False, imports_loader=as_test_loader(lambda iri: None)), meta_shacl=True, imports_loader=as_test_loader(lambda iri: None),
        subclass_of_in_shapes_graph=True, meta_shapes_extra=[StarGraph()],
    )
    processor.provenance = True
    report = processor.validate(_valid_data())
    recorded = {str(p.value)[len(_OPTION):] for _s, p, _o in report.provenance.graph if str(p.value).startswith(_OPTION)}
    owl_direct = set(_owl_direct_options(StarEntailment(ENTAILMENT["OWL-Direct"])))
    assert owl_direct == {"engine", "timeout"}
    # the processor's own options and the fields of its object are recorded under the slopt: names the saved reports have always had
    assert (set(SLOPT_NAMES.values()) | set(ENTAILMENT_SLOPT_NAMES.values())) - owl_direct <= recorded
    shown = json.loads(processor.to_json())
    assert set(SLOPT_NAMES) <= set(shown)
    assert set(ENTAILMENT_SLOPT_NAMES) <= set(shown["entailment"]) | {"entailment"}


def _valid_data() -> StarGraph:
    data = StarGraph()
    data.add((EX.alice, EX.age, lit(30)))
    return data


def _shapes() -> StarGraph:
    shapes = StarGraph()
    shapes.parse(
        data="""
            @prefix ex: <http://example.org/> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
            ex:S a sh:NodeShape ;
              sh:targetNode ex:alice ;
              sh:property [ sh:path ex:age ; sh:datatype xsd:integer ] .
        """,
        format="turtle",
    )
    return shapes


@pytest.mark.parametrize(
    ("kwargs", "data", "shapes"),
    [
        ({"data_graph_iri": "http://example.org/d"}, True, False),
        ({"shapes_graph_resource": "http://example.org/s"}, False, True),
        ({"data_graph_iri": "http://example.org/d", "shapes_graph_resource": "http://example.org/s"}, True, True),
        ({}, False, False),
    ],
)
def test_activity_carries_exactly_the_known_names_and_the_agent(kwargs, data, shapes) -> None:
    result = StarShacl(source=_shapes(), provenance=True, **{"meta_shacl": False, **kwargs}).validate(data_graph=_valid_data())
    g = result.provenance.graph
    activity = _activity(g)
    assert (activity, RDF.type, SH.ShaclActivity) in g
    assert [o for o in g.objects(activity, SH.usedDataGraph)] == ([NamedNode("http://example.org/d")] if data else [])
    assert [o for o in g.objects(activity, SH.usedShapesGraph)] == ([NamedNode("http://example.org/s")] if shapes else [])
    recorded = [p for p, _o in g.predicate_objects(activity) if p.value.startswith(OPTION)]
    assert recorded  # the options are always recorded when provenance is on
    assert list(g.triples((None, SH.usedConfiguration, None))) == [] and list(g.triples((None, RDF.type, SH.ProcessorConfiguration))) == []
    assert list(g.objects(activity, PROV.wasAssociatedWith)) == [AGENT]
    assert (AGENT, RDF.type, SH.ShaclAgent) in g
    # the report node keeps none of the old report-node properties
    for predicate in OLD:
        assert list(g.triples((_report_node(g), predicate, None))) == []
    # the run's start and end times are on the activity (and only the activity)
    assert len(list(g.triples((activity, PROV.startedAtTime, None)))) == 1 and len(list(g.triples((activity, PROV.endedAtTime, None)))) == 1
    assert len(list(g.triples((None, PROV.startedAtTime, None)))) == 1
    assert list(g.triples((None, PROV.generatedAtTime, None))) == []
    assert (data and shapes) == ((NamedNode("http://example.org/d"), SH.conformsToShapesGraph, NamedNode("http://example.org/s")) in g)


def test_no_provenance_without_the_setting_whatever_is_named() -> None:
    result = StarShacl(source=_shapes(), meta_shacl=False, data_graph_iri="http://example.org/d", shapes_graph_resource="http://example.org/s").validate(data_graph=_valid_data())
    g = result.report_graph
    assert result.provenance is None
    assert list(g.triples((None, RDF.type, SH.ShaclActivity))) == []
    assert list(g.triples((None, PROV.generated, None))) == []
    assert list(g.triples((None, RDF.type, SH.ShaclAgent))) == []
    assert result.data_graph_iri == NamedNode("http://example.org/d") and result.shapes_graph_iri == NamedNode("http://example.org/s")


def test_activity_report_serialises_with_the_prov_prefix() -> None:
    result = StarShacl(source=_shapes(), provenance=True, data_graph_iri="http://example.org/d", meta_shacl=False).validate(
        data_graph=_valid_data()
    )
    ttl = result.provenance.graph.serialize(format="turtle")
    assert "prov:generated" in ttl and "@prefix prov:" in ttl


def test_non_conforming_run_has_the_activity_but_no_conforms_to_shapes_graph() -> None:
    bad = StarGraph()
    bad.add((EX.alice, EX.age, lit("old")))
    result = StarShacl(source=_shapes(), provenance=True, shapes_graph_resource="http://example.org/s", data_graph_iri="http://example.org/d", meta_shacl=False).validate(
        data_graph=bad
    )
    assert (_activity(result.provenance.graph), SH.usedDataGraph, NamedNode("http://example.org/d")) in result.provenance.graph
    assert list(result.provenance.graph.triples((None, SH.conformsToShapesGraph, None))) == []


def test_report_text_provenance_reads_the_activity() -> None:
    result = StarShacl(source=_shapes(), provenance=True, shapes_graph_resource="http://example.org/s", data_graph_iri="http://example.org/d", meta_shacl=False).validate(
        data_graph=_valid_data()
    )
    text_out = result.report_text
    assert "Provenance:" in text_out
    assert "Used Data Graph: ex:d" in text_out
    assert "Used Shapes Graph: ex:s" in text_out


def test_used_data_graph_and_shapes_graph_absent_by_default() -> None:
    validator = StarShacl(source=_shapes())
    validator.meta_shacl = False
    result = validator.validate(data_graph=_valid_data())

    assert result.provenance is None
    assert list(result.report_graph.triples((None, SH.usedDataGraph, None))) == []
    assert list(result.report_graph.triples((None, SH.usedShapesGraph, None))) == []


def test_used_data_graph_and_shapes_graph_added_when_iris_supplied() -> None:
    validator = StarShacl(source=_shapes(), provenance=True)
    validator.shapes_graph_resource = "http://example.org/graphs/shapes1"
    validator.data_graph_iri = "http://example.org/graphs/data1"
    validator.meta_shacl = False
    result = validator.validate(
        data_graph=_valid_data(),
    )

    report_node = _activity(result.provenance.graph)
    assert (report_node, SH.usedDataGraph, NamedNode("http://example.org/graphs/data1")) in result.provenance.graph
    assert (report_node, SH.usedShapesGraph, NamedNode("http://example.org/graphs/shapes1")) in result.provenance.graph


def test_used_data_graph_accepts_a_real_uriref_and_versioned_literal() -> None:
    # The spec explicitly allows "the version IRI of a data/shapes graph"
    # as a value too - a Literal in the general case, not always a NamedNode.
    validator = StarShacl(source=_shapes(), provenance=True)
    validator.shapes_graph_resource = lit("http://example.org/graphs/shapes1#v2")
    validator.data_graph_iri = NamedNode("http://example.org/graphs/data1")
    validator.meta_shacl = False
    result = validator.validate(
        data_graph=_valid_data(),
    )

    report_node = _activity(result.provenance.graph)
    assert (report_node, SH.usedDataGraph, NamedNode("http://example.org/graphs/data1")) in result.provenance.graph
    assert (
        report_node,
        SH.usedShapesGraph,
        lit("http://example.org/graphs/shapes1#v2"),
    ) in result.provenance.graph


def test_used_configuration_absent_by_default() -> None:
    validator = StarShacl(source=_shapes())
    validator.meta_shacl = False
    result = validator.validate(data_graph=_valid_data())

    assert result.provenance is None
    assert list(result.report_graph.triples((None, SH.usedConfiguration, None))) == []
    assert list(result.report_graph.triples((None, RDF.type, SH.ProcessorConfiguration))) == []


def test_used_configuration_added_when_opted_in() -> None:
    validator = StarShacl(source=_shapes())
    validator.provenance = True
    validator.meta_shacl = False
    result = validator.validate(
        data_graph=_valid_data(),
    )

    activity = _activity(result.provenance.graph)
    assert [p for p, _o in result.provenance.graph.predicate_objects(activity) if p.value.startswith(OPTION)]  # the options sit on the activity
    assert list(result.provenance.graph.triples((None, SH.usedConfiguration, None))) == []


OPTION = "urn:starlayer:shacl-engine:option:"


def _options(report_graph) -> dict:
    """The recorded options of the one configuration node, by name, with their lexical values."""
    activity = _activity(report_graph)
    return {predicate.value[len(OPTION):]: value.value for predicate, value in report_graph.predicate_objects(activity) if predicate.value.startswith(OPTION)}


def test_the_options_the_agent_and_the_regime_print_as_prefixed_names() -> None:
    from starlayer.graph import ENTAILMENT

    processor = StarShacl(source=_shapes(), provenance=True, entailment=ENTAILMENT.RDFS)
    processor.provenance = True
    text_ = processor.validate(data_graph=_valid_data()).provenance.graph.serialize(format="turtle")
    for expected in ("slopt:abortOnFirst", "starlayer:shacl a sh:ShaclAgent", "slopt:entailment ent:RDFS"):
        assert expected in text_, expected


def test_the_configuration_records_every_option_in_effect_with_its_default() -> None:
    result = StarShacl(source=_shapes(), provenance=True).validate(data_graph=_valid_data())
    assert _options(result.provenance.graph) == {
        "abortOnFirst": "false", "inplace": "false", "maxValidationDepth": "500",
        "subclassOfInShapesGraph": "false", "followImports": "true", "metaShacl": "false",
    }


def test_the_configuration_records_the_settings_that_were_turned_on() -> None:
    from starlayer.graph import ENTAILMENT

    processor = StarShacl(source=_shapes(), provenance=True, entailment=ENTAILMENT.RDFS, subclass_of_in_shapes_graph=True, meta_shacl=True)
    processor.abort_on_first = True
    processor.provenance = True
    options = _options(processor.validate(data_graph=_valid_data()).provenance.graph)
    assert options["subclassOfInShapesGraph"] == "true" and options["metaShacl"] == "true" and options["abortOnFirst"] == "true"
    assert options["entailment"] == "http://www.w3.org/ns/entailment/RDFS"
    assert "engine" not in options and "timeout" not in options  # the OWL-Direct settings are recorded only for that regime


def test_the_configuration_records_the_owl_direct_settings_for_that_regime() -> None:
    from starlayer.graph import ENTAILMENT

    pytest.importorskip("jpype")
    processor = StarShacl(source=_shapes(), provenance=True, entailment=ENTAILMENT["OWL-Direct"])
    processor.provenance = True
    options = _options(processor.validate(data_graph=_valid_data()).provenance.graph)
    assert options["engine"] == "hermit"


def test_the_owl_direct_settings_are_picked_out_only_for_that_regime() -> None:
    from starlayer.graph.entailment import ENTAILMENT, OWL_DIRECT_REGIME
    from starlayer.shacl.engine.api import _owl_direct_options

    assert _owl_direct_options(StarEntailment([OWL_DIRECT_REGIME, ENTAILMENT.RDFS.value], engine="hermit", timeout=30)) == {"engine": "hermit", "timeout": 30}
    assert _owl_direct_options(StarEntailment(ENTAILMENT.RDFS)) == {}
    assert _owl_direct_options(StarEntailment(None)) == {}


class TestUsedGraphsFallBackToGraphIdentifier:
    """sh:usedDataGraph/sh:usedShapesGraph also fall back to data_graph.identifier
    /shacl_graph.identifier (2026-10-09), when it's a real NamedNode the caller
    explicitly gave the graph at construction - never the default random
    BNode every rdflib Graph otherwise gets. An explicit data_graph_iri=/
    shapes_graph_resource= is never overridden by this fallback."""

    def test_falls_back_to_identifier_when_a_real_uriref(self) -> None:
        data = StarGraph(identifier=EX.MyDataGraph)
        data.add((EX.alice, EX.age, lit(30)))
        shapes = StarGraph(identifier=EX.MyShapesGraph)
        shapes.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
                ex:S a sh:NodeShape ;
                  sh:targetNode ex:alice ;
                  sh:property [ sh:path ex:age ; sh:datatype xsd:integer ] .
            """,
            format="turtle",
        )

        result = StarShacl(source=shapes, provenance=True, meta_shacl=False).validate(data_graph=data)

        assert (None, SH.usedDataGraph, EX.MyDataGraph) in result.provenance.graph
        assert (None, SH.usedShapesGraph, EX.MyShapesGraph) in result.provenance.graph

    def test_default_bnode_identifier_is_never_used(self) -> None:
        validator = StarShacl(source=_shapes())
        validator.meta_shacl = False
        result = validator.validate(data_graph=_valid_data())

        assert result.provenance is None
        assert not any(True for _ in result.report_graph.triples((None, SH.usedDataGraph, None)))
        assert not any(True for _ in result.report_graph.triples((None, SH.usedShapesGraph, None)))

    def test_explicit_iri_is_never_overridden_by_identifier(self) -> None:
        data = StarGraph(identifier=EX.MyDataGraph)
        data.add((EX.alice, EX.age, lit(30)))

        result = StarShacl(source=_shapes(), provenance=True, data_graph_iri="http://example.org/graphs/explicit", meta_shacl=False).validate(
            data_graph=data,
        )

        used = list(result.provenance.graph.triples((None, SH.usedDataGraph, None)))
        assert len(used) == 1
        assert text(used[0][2]) == "http://example.org/graphs/explicit"

    def test_bare_validate_function_also_falls_back_to_identifier(self) -> None:
        from starlayer.shacl.validator import validate as bare_validate

        data = StarGraph(identifier=EX.MyDataGraph)
        data.add((EX.alice, EX.age, lit(30)))

        result = bare_validate(data_graph=data, shacl_graph=_shapes(), meta_shacl=False, provenance=True)

        assert (None, SH.usedDataGraph, EX.MyDataGraph) in result.provenance.graph


class TestAutomaticConformsToDerivation:
    """validate() automatically derives and merges SHACL 1.2 Profiling
    S5.7's sh:conformsToShapesGraph triple into report_graph (2026-10-09), whenever
    both data_graph_iri=/shapes_graph_resource= resolve to real values - no
    separate derive_conforms_to() call needed. Fires on either the IRIs
    being given explicitly, or via the .identifier fallback/shapes_graph_resource=
    naming a real module (2026-10-10, see TestValidateShapesGraph in
    test_extract_shapes_graph.py for the full module-vs-tag design) - the
    merge itself doesn't care which path produced them."""

    def test_both_iris_given_conforming_report_gets_conforms_to(self) -> None:
        result = StarShacl(source=_shapes(), provenance=True, shapes_graph_resource="http://example.org/graphs/shapes1", data_graph_iri="http://example.org/graphs/data1", meta_shacl=False).validate(
            data_graph=_valid_data(),
        )
        assert result.conforms is True
        assert (
            NamedNode("http://example.org/graphs/data1"),
            SH.conformsToShapesGraph,
            NamedNode("http://example.org/graphs/shapes1"),
        ) in result.provenance.graph
        # the draft has no sh:validationReport and no sh:conformsTo (it is sh:conformsToShapesGraph)
        assert not any(True for _ in result.provenance.graph.triples((None, SH.validationReport, None)))
        assert not any(True for _ in result.provenance.graph.triples((None, SH.conformsTo, None)))

    def test_only_one_iri_given_no_conforms_to_attempted(self) -> None:
        """derive_conforms_to() would raise ValueError if only one graph
        identity were resolvable - this must never be attempted unless
        both are present, not just left to fail silently."""
        result = StarShacl(source=_shapes(), provenance=True, data_graph_iri="http://example.org/graphs/data1", meta_shacl=False).validate(
            data_graph=_valid_data(),
        )
        assert not any(True for _ in result.provenance.graph.triples((None, SH.conformsToShapesGraph, None)))

    def test_neither_iri_given_no_conforms_to(self) -> None:
        result = StarShacl(source=_shapes(), provenance=True, meta_shacl=False).validate(data_graph=_valid_data())
        assert not any(True for _ in result.provenance.graph.triples((None, SH.conformsToShapesGraph, None)))

    def test_non_conforming_report_gets_no_conforms_to(self) -> None:
        bad_shapes = StarGraph()
        bad_shapes.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
                ex:S a sh:NodeShape ;
                  sh:targetNode ex:alice ;
                  sh:property [ sh:path ex:age ; sh:datatype xsd:string ; sh:minCount 1 ] .
            """,
            format="turtle",
        )
        result = StarShacl(source=bad_shapes, provenance=True, shapes_graph_resource="http://example.org/graphs/shapes1", data_graph_iri="http://example.org/graphs/data1", meta_shacl=False).validate(
            data_graph=_valid_data(),
        )
        assert result.conforms is False
        assert not any(True for _ in result.provenance.graph.triples((None, SH.conformsToShapesGraph, None)))

    def test_bare_validate_function_also_derives_automatically(self) -> None:
        from starlayer.shacl.validator import validate as bare_validate

        result = bare_validate(
            data_graph=_valid_data(),
            shacl_graph=_shapes(),
            meta_shacl=False,
            provenance=True,
            data_graph_iri="http://example.org/graphs/data1",
            shapes_graph_iri="http://example.org/graphs/shapes1",
        )
        assert (
            NamedNode("http://example.org/graphs/data1"),
            SH.conformsToShapesGraph,
            NamedNode("http://example.org/graphs/shapes1"),
        ) in result.provenance.graph

    def test_fires_via_the_identifier_fallback_too(self) -> None:
        """The merge is keyed off the resolved data_graph_iri/shapes_graph_iri
        values, not off whether the caller passed them explicitly - so the
        same-day .identifier fallback (see TestUsedGraphsFallBackToGraphIdentifier
        above) triggers this derivation too, with no extra wiring needed."""
        data = StarGraph(identifier=EX.MyDataGraph)
        data.add((EX.alice, EX.age, lit(30)))
        shapes = StarGraph(identifier=EX.MyShapesGraph)
        shapes.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
                ex:S a sh:NodeShape ;
                  sh:targetNode ex:alice ;
                  sh:property [ sh:path ex:age ; sh:datatype xsd:integer ] .
            """,
            format="turtle",
        )
        result = StarShacl(source=shapes, provenance=True, meta_shacl=False).validate(data_graph=data)
        assert (EX.MyDataGraph, SH.conformsToShapesGraph, EX.MyShapesGraph) in result.provenance.graph


class TestValidateSpecificationGraphParameter:
    """specification_graph= is deliberately *not* a StarShacl
    construction-time property or a validate() parameter - it was
    briefly both (2026-10-10), reverted the same day: "what specification
    does this data conform to" is a publishing decision about the result,
    not an intrinsic fact about how to validate (unlike shacl_graph/
    ont_graph/entailment), so binding it at construction would make every
    validate() call on one schema instance always assert the same
    external-spec claim whether or not that caller wanted it. The real,
    supported path is calling profiling.derive_conforms_to()
    explicitly, after validate() returns - see its own module docstring.
    sh:conformsToShapesGraph (S5.7's rule) is unaffected either way; it never
    depended on specification_graph. The bare module-level validate()
    function still keeps its own per-call specification_graph= - it has
    no "schema" object for this reasoning to apply to."""

    from tests.support.terms import Namespace as _Namespace

    DCTERMS = _Namespace("http://purl.org/dc/terms/")
    PROF = _Namespace("http://www.w3.org/ns/dx/prof/")

    def _specification_graph(self, shapes_graph_iri, specification_iri):
        from starlayer.graph import StarGraph as Graph

        graph = Graph()
        graph.add((shapes_graph_iri, self.PROF.isProfileOf, specification_iri))
        return graph

    def test_the_specification_graph_is_a_setting_of_the_processor(self) -> None:
        processor = StarShacl(source=_shapes(), provenance=True, specification_graph=StarGraph())
        assert processor.specification_graph is not None
        with pytest.raises(TypeError):
            processor.validate(_valid_data(), specification_graph=StarGraph())  # a call takes none

    def test_explicit_derive_conforms_to_after_validate_derives_dcterms_conforms_to(self) -> None:
        from starlayer.shacl.profiling import derive_conforms_to

        shapes_iri = NamedNode("http://example.org/graphs/shapes1")
        spec_iri = NamedNode("http://example.org/specs/my-spec")
        result = StarShacl(source=_shapes(), provenance=True, shapes_graph_resource=shapes_iri, data_graph_iri="http://example.org/graphs/data1", meta_shacl=False).validate(
            data_graph=_valid_data(),
        )
        assert result.conforms is True
        assert (NamedNode("http://example.org/graphs/data1"), SH.conformsToShapesGraph, shapes_iri) in result.provenance.graph
        # dcterms:conformsTo is absent until the application asks for it -
        # validate() itself never derives it.
        assert not any(True for _ in result.provenance.graph.triples((None, self.DCTERMS.conformsTo, None)))

        derived = derive_conforms_to(
            result.provenance.graph,
            specification_graph=self._specification_graph(shapes_iri, spec_iri),
        )
        for t in derived:
            result.provenance.graph.add(t)
        assert (NamedNode("http://example.org/graphs/data1"), self.DCTERMS.conformsTo, spec_iri) in result.provenance.graph

    def test_no_specification_graph_only_sh_conforms_to_as_before(self) -> None:
        """validate() alone, with no application-level derive_conforms_to()
        call afterward, never produces dcterms:conformsTo."""
        result = StarShacl(source=_shapes(), provenance=True, shapes_graph_resource="http://example.org/graphs/shapes1", data_graph_iri="http://example.org/graphs/data1", meta_shacl=False).validate(
            data_graph=_valid_data(),
        )
        assert not any(True for _ in result.provenance.graph.triples((None, self.DCTERMS.conformsTo, None)))

    def test_bare_validate_function_also_accepts_specification_graph(self) -> None:
        from starlayer.shacl.validator import validate as bare_validate

        shapes_iri = NamedNode("http://example.org/graphs/shapes1")
        spec_iri = NamedNode("http://example.org/specs/my-spec")
        result = bare_validate(
            data_graph=_valid_data(),
            shacl_graph=_shapes(),
            meta_shacl=False,
            provenance=True,
            data_graph_iri="http://example.org/graphs/data1",
            shapes_graph_iri=shapes_iri,
            specification_graph=self._specification_graph(shapes_iri, spec_iri),
        )
        assert (NamedNode("http://example.org/graphs/data1"), self.DCTERMS.conformsTo, spec_iri) in result.provenance.graph
