import pytest
from starlayer.graph import StarGraph
from starlayer.graph import StarGraph as Graph
from starlayer.shacl import StarShacl, profiling
from tests.support.terms import RDF, RDFS, NamedNode, Namespace, lit

SH = Namespace("http://www.w3.org/ns/shacl#")
PROF = Namespace("http://www.w3.org/ns/dx/prof/")
DCTERMS = Namespace("http://purl.org/dc/terms/")
EX = Namespace("http://example.org/")


def declared_conformance_profile():
    """The profile graph in rdflib terms, for asserting with rdflib vocabulary."""
    return profiling.declared_conformance_profile()


def derive_conforms_to(*args, **kwargs):
    """The derived triples in rdflib terms, for asserting with rdflib vocabulary."""
    from starlayer.shacl.profiling.profiles import derive_conforms_to as _derive

    return _derive(*args, **kwargs)


_LIBRARY_IRI = NamedNode("https://github.com/hidden-graph/starlayer/tree/main/packages/starlayer/starlayer/shacl")
_DECLARED_PROFILES = (
    NamedNode("http://www.w3.org/ns/shacl/profile/core"),
    NamedNode("http://www.w3.org/ns/shacl/profile/sparql"),
    NamedNode("http://www.w3.org/ns/shacl/profile/node-expr"),
    NamedNode("http://www.w3.org/ns/shacl/profile/rules"),
    NamedNode("http://www.w3.org/ns/shacl/profile/profiling"),
)
_UNDECLARED_PROFILES = (
    NamedNode("http://www.w3.org/ns/shacl/profile/ui"),
)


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


def _conformant_report(*, conforms: bool = True) -> Graph:
    graph = Graph()
    report_node = NamedNode("urn:test:report")
    graph.add((report_node, RDF.type, SH.ValidationReport))
    graph.add((report_node, SH.conforms, lit(conforms)))
    return graph


def test_declared_conformance_profile_asserts_the_five_implemented_profiles() -> None:
    graph = declared_conformance_profile()
    declared = set(graph.objects(_LIBRARY_IRI, DCTERMS.conformsTo))
    for profile_iri in _DECLARED_PROFILES:
        assert profile_iri in declared


def test_declared_conformance_profile_does_not_claim_the_ui_profile() -> None:
    graph = declared_conformance_profile()
    declared = set(graph.objects(_LIBRARY_IRI, DCTERMS.conformsTo))
    for profile_iri in _UNDECLARED_PROFILES:
        assert profile_iri not in declared


def test_declared_conformance_profile_says_why_the_ui_profile_is_not_claimed() -> None:
    """The UI Profile is neither claimed nor excluded: the spec lists no
    members and states no conformance requirements for it, so a
    doesNotConformTo would assert more than the spec supports."""
    from starlayer.shacl.profiling import conformance

    graph = declared_conformance_profile()
    ui = NamedNode("http://www.w3.org/ns/shacl/profile/ui")
    assert (_LIBRARY_IRI, conformance.DOES_NOT_CONFORM_TO, ui) not in graph
    comments = " ".join(str(c) for c in graph.objects(_LIBRARY_IRI, RDFS.comment))
    assert "Not claimed: the UI Profile" in comments


def test_declared_conformance_profile_returns_independent_copies() -> None:
    first = profiling.declared_conformance_profile()  # the StarGraph itself: adding to it must not reach the next call
    first.add((_LIBRARY_IRI, DCTERMS.conformsTo, NamedNode("http://www.w3.org/ns/shacl/profile/ui")))

    second = profiling.declared_conformance_profile()

    assert (_LIBRARY_IRI, DCTERMS.conformsTo, NamedNode("http://www.w3.org/ns/shacl/profile/ui")) in first
    assert (_LIBRARY_IRI, DCTERMS.conformsTo, NamedNode("http://www.w3.org/ns/shacl/profile/ui")) not in second


def test_derive_conforms_to_from_conformant_report_produces_the_triple() -> None:
    report = _conformant_report(conforms=True)
    data_graph = NamedNode("urn:test:data")
    shacl_graph = NamedNode("urn:test:shapes")

    # Adversarial check per this repo's testing discipline: the triple must
    # not already be sitting in the input report, otherwise the assertion
    # below wouldn't actually be exercising derive_conforms_to.
    assert (data_graph, SH.conformsToShapesGraph, shacl_graph) not in report

    derived = derive_conforms_to(report, data_graph=data_graph, shacl_graph=shacl_graph)

    assert (data_graph, SH.conformsToShapesGraph, shacl_graph) in derived
    # The input report itself must not be mutated.
    assert (data_graph, SH.conformsToShapesGraph, shacl_graph) not in report


def test_derive_conforms_to_from_non_conformant_report_derives_no_conforms_to() -> None:
    # The rule is gated on sh:conforms true; sh:validationReport is not a
    # Profiling term any more and is never written.
    report = _conformant_report(conforms=False)

    derived = derive_conforms_to(report, data_graph="urn:test:data", shacl_graph="urn:test:shapes")

    assert list(derived.objects(NamedNode("urn:test:data"), SH.conformsToShapesGraph)) == []
    assert not any(True for _ in derived.triples((None, SH.validationReport, None)))


def test_derive_conforms_to_raises_without_validation_report_node() -> None:
    empty_report = Graph()

    with pytest.raises(ValueError):
        derive_conforms_to(empty_report, data_graph="urn:test:data", shacl_graph="urn:test:shapes")


def test_derive_conforms_to_raises_when_no_graph_iri_available() -> None:
    report = _conformant_report(conforms=True)

    with pytest.raises(ValueError):
        derive_conforms_to(report)


def test_derive_conforms_to_reads_graph_iris_from_report_when_omitted() -> None:
    # The realistic path: validate() was called with data_graph_iri=/
    # shapes_graph_iri=, so sh:usedDataGraph/sh:usedShapesGraph are
    # already on the report - derive_conforms_to() shouldn't need them
    # repeated.
    validator = StarShacl(source=_shapes(), provenance=True)
    validator.shapes_graph_iri = "http://example.org/graphs/shapes1"
    validator.data_graph_iri = "http://example.org/graphs/data1"
    validator.meta_shacl = False
    result = validator.validate(
        data_graph=_valid_data(),
    )
    assert result.conforms is True

    derived = derive_conforms_to(result.provenance.graph)  # (or the ProvenanceReport itself)

    assert (
        NamedNode("http://example.org/graphs/data1"),
        SH.conformsToShapesGraph,
        NamedNode("http://example.org/graphs/shapes1"),
    ) in derived


def test_derive_conforms_to_with_specification_graph_derives_dcterms_conforms_to() -> None:
    report = _conformant_report(conforms=True)
    data_graph = NamedNode("urn:test:data")
    shacl_graph = NamedNode("urn:test:shapes")
    specification = NamedNode("urn:test:some-specification")

    spec_graph = Graph()
    spec_graph.add((shacl_graph, PROF.isProfileOf, specification))

    # Adversarial check: confirm the second-rule derivation genuinely
    # depends on specification_graph being passed, not something that
    # would fall out of the first rule alone.
    without_spec = derive_conforms_to(report, data_graph=data_graph, shacl_graph=shacl_graph)
    assert (data_graph, DCTERMS.conformsTo, specification) not in without_spec

    with_spec = derive_conforms_to(
        report, data_graph=data_graph, shacl_graph=shacl_graph, specification_graph=spec_graph
    )

    assert (data_graph, SH.conformsToShapesGraph, shacl_graph) in with_spec
    assert (data_graph, DCTERMS.conformsTo, specification) in with_spec


def test_default_result_is_report_graph_merged_with_new_triples() -> None:
    report = _conformant_report(conforms=True)
    report_node = NamedNode("urn:test:report")
    data_graph = NamedNode("urn:test:data")
    shacl_graph = NamedNode("urn:test:shapes")

    merged = derive_conforms_to(report, data_graph=data_graph, shacl_graph=shacl_graph)

    # Everything report_graph already had is still there...
    assert (report_node, RDF.type, SH.ValidationReport) in merged
    assert (report_node, SH.conforms, lit(True)) in merged
    # ...plus the newly derived triple; sh:validationReport was dropped from
    # the Profiling draft and is never written.
    assert (data_graph, SH.conformsToShapesGraph, shacl_graph) in merged
    assert not any(True for _ in merged.triples((None, SH.validationReport, None)))
    assert not any(True for _ in merged.triples((None, SH.conformsTo, None)))

    # report_graph itself is still never mutated, merged or not.
    assert (data_graph, SH.conformsToShapesGraph, shacl_graph) not in report


def test_conforms_only_true_returns_only_the_conformsto_triples() -> None:
    report = _conformant_report(conforms=True)
    data_graph = NamedNode("urn:test:data")
    shacl_graph = NamedNode("urn:test:shapes")
    specification = NamedNode("urn:test:some-specification")

    spec_graph = Graph()
    spec_graph.add((shacl_graph, PROF.isProfileOf, specification))

    conforms_only = derive_conforms_to(
        report,
        data_graph=data_graph,
        shacl_graph=shacl_graph,
        specification_graph=spec_graph,
        conforms_only=True,
    )

    # Exactly the two conformance triples - nothing else, not even
    # report_graph's own pre-existing triples.
    assert set(conforms_only) == {
        (data_graph, SH.conformsToShapesGraph, shacl_graph),
        (data_graph, DCTERMS.conformsTo, specification),
    }


def test_derive_conforms_to_reads_the_validation_activity_form_of_the_draft() -> None:
    # S5.7 as published: sh:usedDataGraph / sh:usedShapesGraph sit on a sh:ShaclActivity that prov:generated the
    # report. A pair only the activity carries is derived too.
    activity = NamedNode("urn:test:activity")
    other_data = NamedNode("urn:test:other-data")
    other_shapes = NamedNode("urn:test:other-shapes")
    report = _conformant_report(conforms=True)
    report.add((activity, SH.usedDataGraph, other_data))
    report.add((activity, SH.usedShapesGraph, other_shapes))
    report.add((activity, NamedNode("http://www.w3.org/ns/prov#generated"), NamedNode("urn:test:report")))

    derived = derive_conforms_to(report, data_graph="urn:test:data", shacl_graph="urn:test:shapes", conforms_only=True)

    assert (other_data, SH.conformsToShapesGraph, other_shapes) in derived


def test_derive_conforms_to_ignores_the_names_on_the_report_node() -> None:
    # The old report-node form is no longer read (StarLayer writes the activity form only).
    report = _conformant_report(conforms=True)
    node = NamedNode("urn:test:report")
    report.add((node, SH.usedDataGraph, NamedNode("urn:test:old-data")))
    report.add((node, SH.usedShapesGraph, NamedNode("urn:test:old-shapes")))

    derived = derive_conforms_to(report, data_graph="urn:test:data", shacl_graph="urn:test:shapes", conforms_only=True)

    assert (NamedNode("urn:test:old-data"), SH.conformsToShapesGraph, NamedNode("urn:test:old-shapes")) not in derived
    with pytest.raises(ValueError):
        derive_conforms_to(report)
