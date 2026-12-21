"""SHACL consumers read ``owl:imports`` from the graph (maintainer decision 2026-11-26): the loader and flag a graph carries
(``StarGraph(imports_loader=..., ignore_imports=...)``) decide for the data, shapes and ontology graphs of ``validate()`` and of the
other readers of the shapes graph; ``imports_loader=`` / ``ignore_imports=`` on a call override them."""

from __future__ import annotations

import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import (
    StarShaclProcessor,
    close_shape,
    derive_shape,
    evaluate,
    extract_subgraph,
    select_widgets,
    target_nodes,
    target_shapes,
    validate,
)
from tests.support.terms import NamedNode, Namespace

from ._widgets import without_value

EX = Namespace("http://example.org/")
SH = Namespace("http://www.w3.org/ns/shacl#")
LIB = NamedNode("http://example.org/lib")
PREFIXES = """
@prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
"""


def graph(text: str, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.parse(data=PREFIXES + text, format="turtle")
    return g


class Loader:
    def __init__(self, graphs: dict) -> None:
        self.graphs, self.calls = graphs, []

    def __call__(self, iri):
        self.calls.append(iri)
        return self.graphs.get(iri)


def lib_shapes() -> Loader:
    """A module that holds the shape of ``ex:Person`` (``ex:name`` is required)."""
    return Loader({LIB: graph("""<http://example.org/lib> a owl:Ontology .
        ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .""")})


def shapes_importing(**kw) -> StarGraph:
    return graph("<http://example.org/shapes> a owl:Ontology ; owl:imports <http://example.org/lib> .", **kw)


def data(**kw) -> StarGraph:
    return graph("ex:alice a ex:Person .", **kw)  # no ex:name: the imported shape is violated


def test_imports_loader_on_the_graph_is_used():
    loader = lib_shapes()
    report = validate(data(), shapes_importing(imports_loader=loader))
    assert not report.conforms and loader.calls == [LIB]


def test_shapes_graph_without_loader_raises_and_flag_skips():
    with pytest.raises(ExecutionError) as e:
        validate(data(), shapes_importing())
    assert e.value.kind == "import" and e.value.unresolved == (LIB,)
    assert validate(data(), shapes_importing(ignore_imports=True)).conforms  # nothing imported: no shape applies


def test_call_overrides_the_graph_setting():
    own, other = lib_shapes(), lib_shapes()
    shapes = shapes_importing(imports_loader=own)
    assert not validate(data(), shapes, entailment=StarEntailment(imports_loader=other)).conforms
    assert other.calls == [LIB] and own.calls == []
    assert validate(data(), shapes, entailment=StarEntailment(ignore_imports=True)).conforms  # the call's flag beats a graph with a loader
    skipping = shapes_importing(ignore_imports=True, imports_loader=own)
    assert not validate(data(), skipping, entailment=StarEntailment(ignore_imports=False)).conforms  # and the other way


def test_data_graph_is_resolved_too_when_it_follows_its_imports():
    d = graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' .", follow_imports=True)
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person .")
    with pytest.raises(ExecutionError) as e:
        validate(d, shapes)
    assert e.value.kind == "import" and e.value.unresolved == (NamedNode("http://example.org/missing"),)
    d.ignore_imports = True
    assert validate(d, shapes).conforms
    plain = graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' .")
    assert validate(plain, shapes).conforms  # #226: a graph that does not follow reads no import and needs no loader


def test_data_graph_imports_are_base_data_only_with_follow_imports_and_never_added_to_the_graph():
    ont = Loader({LIB: graph("<http://example.org/lib> a owl:Ontology . ex:Student rdfs:subClassOf ex:Person .")})
    d = graph("<http://example.org/data> owl:imports <http://example.org/lib> . ex:bob a ex:Student .", imports_loader=ont)
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    # #226 (reverses #225): by default the imported triples are not read at all, not even by the reasoner of a regime: bob is no Person
    assert validate(d, shapes).conforms
    assert validate(d, shapes, entailment=ENTAILMENT.RDFS).conforms
    # follow_imports: they are part of the base graph, so a class target reads rdfs:subClassOf from them, with or without a regime
    d.follow_imports = True
    assert not validate(d, shapes).conforms
    assert not validate(d, shapes, entailment=ENTAILMENT.RDFS).conforms
    assert len(d) == 2  # the data graph did not gain the imported triples


def test_ont_graph_is_resolved_from_its_own_loader():
    lib = Loader({LIB: graph("<http://example.org/lib> a owl:Ontology . ex:Student rdfs:subClassOf ex:Person .")})
    ont = graph("<http://example.org/ont> owl:imports <http://example.org/lib> .")
    d = graph("ex:bob a ex:Student .")
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    assert not validate(d, shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=lib)).conforms
    # #226: the ontology's imports are read with the entailment's loader; the ontology graph's own loader and the data graph's are not
    own = graph("<http://example.org/ont> owl:imports <http://example.org/lib> .", imports_loader=lib)
    with pytest.raises(ExecutionError):
        validate(d, shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=own))
    with pytest.raises(ExecutionError):
        validate(graph("ex:bob a ex:Student .", imports_loader=lib), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
    assert validate(d, shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, follow_imports=False)).conforms  # not followed: bob is no Person


def test_processor_uses_the_graph_setting_and_constructor_and_call_override():
    loader = lib_shapes()
    processor = StarShaclProcessor(shapes_importing(imports_loader=loader))
    assert not processor.validate(data()).conforms
    bare = shapes_importing()
    p2 = StarShaclProcessor(bare)  # built without a loader: a call may still bring one (as before)
    assert not p2.validate(data(), entailment=StarEntailment(imports_loader=lib_shapes())).conforms
    p3 = StarShaclProcessor(bare, entailment=StarEntailment(imports_loader=lib_shapes()))
    assert not p3.validate(data()).conforms
    assert p3.validate(data(), entailment=StarEntailment(ignore_imports=True)).conforms


# ---- the six readers of the shapes graph --------------------------------------------------------------------------

def test_target_nodes_and_target_shapes_resolve_the_shapes_graph():
    shapes = shapes_importing(imports_loader=lib_shapes())
    assert target_nodes(data_graph=data(), shacl_graph=shapes, shape=EX.PersonShape) == (EX.alice,)
    assert target_shapes(data_graph=data(), shacl_graph=shapes, node=EX.alice) == (EX.PersonShape,)
    with pytest.raises(ExecutionError):
        target_nodes(data_graph=data(), shacl_graph=shapes_importing(), shape=EX.PersonShape)
    got = target_nodes(data_graph=data(), shacl_graph=shapes_importing(), shape=EX.PersonShape, entailment=StarEntailment(imports_loader=lib_shapes()))
    assert got == (EX.alice,)
    # with the imports ignored the shape is not in the graph: it has no focus nodes
    assert target_nodes(data_graph=data(), shacl_graph=shapes_importing(), shape=EX.PersonShape, entailment=StarEntailment(ignore_imports=True)) == ()


def test_evaluate_resolves_the_shapes_graph():
    lib = Loader({LIB: graph("""<http://example.org/lib> a owl:Ontology .
        ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:label ; sh:defaultValue "anon" ] .""")})
    out = evaluate(data(), shapes_importing(imports_loader=lib))
    assert (EX.alice, EX.label) in {(s, p) for s, p, _ in out.triples((None, None, None))}
    with pytest.raises(ExecutionError):
        evaluate(data(), shapes_importing())
    assert not list(evaluate(data(), shapes_importing(), entailment=StarEntailment(ignore_imports=True)).triples((None, None, None)))
    assert list(evaluate(data(), shapes_importing(), entailment=StarEntailment(imports_loader=lib)).triples((None, None, None)))


def test_extract_subgraph_resolves_the_shapes_graph():
    d = graph("ex:alice a ex:Person ; ex:name 'A' ; ex:other 'x' .")
    shapes = shapes_importing(imports_loader=lib_shapes())
    assert len(extract_subgraph(d, shapes)) > 0
    with pytest.raises(ExecutionError):
        extract_subgraph(d, shapes_importing())
    assert len(extract_subgraph(d, shapes_importing(), entailment=StarEntailment(imports_loader=lib_shapes()))) > 0
    assert len(extract_subgraph(d, shapes_importing(), entailment=StarEntailment(ignore_imports=True))) == 0


def test_close_shape_resolves_the_shapes_graph_and_holds_the_imported_shapes():
    closed = close_shape(shapes_importing(imports_loader=lib_shapes()), EX.PersonShape)
    assert (EX.PersonShape, SH.closed, None) in closed or any(True for _ in closed.triples((EX.PersonShape, SH.closed, None)))
    with pytest.raises(ExecutionError):
        close_shape(shapes_importing(), EX.PersonShape)
    assert any(True for _ in close_shape(shapes_importing(), EX.PersonShape, entailment=StarEntailment(imports_loader=lib_shapes())).triples((EX.PersonShape, SH.closed, None)))
    processor = StarShaclProcessor(shapes_importing(imports_loader=lib_shapes()))
    assert any(True for _ in processor.close_shape(EX.PersonShape).triples((EX.PersonShape, SH.closed, None)))


def test_select_widgets_resolves_the_shapes_graph():
    lib = Loader({LIB: graph("""<http://example.org/lib> a owl:Ontology .
        ex:S a sh:NodeShape ; sh:property ex:p1 . ex:p1 sh:path ex:name .""")})
    shapes = shapes_importing(imports_loader=lib)
    assert set(without_value(select_widgets(node_shape=EX.S, shapes_graph=shapes, role="editor"))) == {EX.p1}
    with pytest.raises(ExecutionError):
        without_value(select_widgets(node_shape=EX.S, shapes_graph=shapes_importing(), role="editor"))
    got = without_value(select_widgets(node_shape=EX.S, shapes_graph=shapes_importing(), role="editor", entailment=StarEntailment(imports_loader=lib)))
    assert set(got) == {EX.p1}
    processor = StarShaclProcessor(shapes_importing(imports_loader=lib))
    assert set(without_value(processor.select_widgets(node_shape=EX.S, role="editor"))) == {EX.p1}


def test_derive_shape_resolves_the_data_and_template_graphs():
    d = graph("ex:alice a ex:Person ; ex:name 'A' .")
    template = shapes_importing(imports_loader=lib_shapes())
    assert derive_shape(d, shape=EX.PersonShape, template_graph=template) is not None
    with pytest.raises(ExecutionError):
        derive_shape(d, shape=EX.PersonShape, template_graph=shapes_importing())
    bare = graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' .", follow_imports=True)
    with pytest.raises(ExecutionError):
        derive_shape(bare, cls=EX.Person)
    bare.ignore_imports = True  # the graph's own flag (the entailment's does not reach the data graph)
    assert derive_shape(bare, cls=EX.Person) is not None
    assert derive_shape(graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' ."), cls=EX.Person) is not None
