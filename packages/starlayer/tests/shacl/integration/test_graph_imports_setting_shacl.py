"""SHACL consumers read ``owl:imports`` by owner (#226): the DATA graph's are its own (``follow_imports`` and ``imports_loader`` on the graph), the
ontology's the ``StarEntailment``'s, and the SHAPES graph's the processor's (``StarShacl(imports_loader=, follow_imports=)``, or the
``imports_loader=`` / ``follow_imports=`` of a call of ``validate()`` and the other readers of the shapes graph)). The shapes graph's own loader and the
data graph's and the entailment's are never used for it."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import ENTAILMENT, StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import (
    StarShacl,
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


def test_the_call_loader_serves_the_shapes_graph_and_the_shapes_graphs_own_loader_does_not():
    loader, own = lib_shapes(), lib_shapes()
    report = validate(data_graph=data(), shacl_graph=shapes_importing(imports_loader=as_test_loader(own)), imports_loader=as_test_loader(loader))
    assert not report.conforms and loader.calls == [LIB] and own.calls == []
    with pytest.raises(ExecutionError) as e:  # the shapes graph's own loader is for the graph as data, not for this
        validate(data_graph=data(), shacl_graph=shapes_importing(imports_loader=as_test_loader(own)))
    assert e.value.kind == "import" and e.value.unresolved == (LIB,) and own.calls == []


def test_shapes_graph_without_loader_raises_and_follow_imports_false_skips():
    with pytest.raises(ExecutionError) as e:
        validate(data_graph=data(), shacl_graph=shapes_importing())
    assert e.value.kind == "import" and e.value.unresolved == (LIB,)
    assert validate(data_graph=data(), shacl_graph=shapes_importing(), follow_imports=False).conforms  # nothing imported: no shape applies


def test_the_processors_settings_are_its_own_and_a_call_cannot_override_them():
    own, other = lib_shapes(), lib_shapes()
    processor = StarShacl(shapes_importing(), imports_loader=as_test_loader(own))
    with pytest.raises(TypeError, match="imports_loader"):
        processor.validate(data(), imports_loader=as_test_loader(other))
    with pytest.raises(TypeError, match="follow_imports"):
        processor.validate(data(), follow_imports=False)
    processor.imports_loader = as_test_loader(other)  # assigning the property changes the processor
    assert not processor.validate(data()).conforms
    assert other.calls == [LIB] and own.calls == [LIB]  # (the constructor asked its own loader once, to compile the shapes)
    processor.follow_imports = False
    assert processor.validate(data()).conforms  # the flag beats the loader
    processor.follow_imports = True
    assert not processor.validate(data()).conforms
    skipping = StarShacl(shapes_importing(), imports_loader=as_test_loader(own), follow_imports=False)
    assert skipping.validate(data()).conforms
    skipping.follow_imports = True
    assert not skipping.validate(data()).conforms  # and the other way
    assert skipping.imports_loader is as_test_loader(own)


def test_data_graph_is_resolved_too_when_it_follows_its_imports():
    d = graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' .", follow_imports=True)
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person .")
    with pytest.raises(ExecutionError) as e:
        validate(data_graph=d, shacl_graph=shapes)
    assert e.value.kind == "import" and e.value.unresolved == (NamedNode("http://example.org/missing"),)
    d.follow_imports = False
    assert validate(data_graph=d, shacl_graph=shapes).conforms
    plain = graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' .")
    assert validate(data_graph=plain, shacl_graph=shapes).conforms  # #226: a graph that does not follow reads no import and needs no loader


def test_data_graph_imports_are_base_data_only_with_follow_imports_and_never_added_to_the_graph():
    ont = Loader({LIB: graph("<http://example.org/lib> a owl:Ontology . ex:Student rdfs:subClassOf ex:Person .")})
    d = graph("<http://example.org/data> owl:imports <http://example.org/lib> . ex:bob a ex:Student .", imports_loader=as_test_loader(ont))
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    # #226 (reverses #225): by default the imported triples are not read at all, not even by the reasoner of a regime: bob is no Person
    assert validate(data_graph=d, shacl_graph=shapes).conforms
    assert validate(data_graph=d, shacl_graph=shapes, entailment=ENTAILMENT.RDFS).conforms
    # follow_imports: they are part of the base graph, so a class target reads rdfs:subClassOf from them, with or without a regime
    d.follow_imports = True
    assert not validate(data_graph=d, shacl_graph=shapes).conforms
    assert not validate(data_graph=d, shacl_graph=shapes, entailment=ENTAILMENT.RDFS).conforms
    assert len(d) == 2  # the data graph did not gain the imported triples


def test_ont_graph_is_resolved_from_its_own_loader():
    lib = Loader({LIB: graph("<http://example.org/lib> a owl:Ontology . ex:Student rdfs:subClassOf ex:Person .")})
    ont = graph("<http://example.org/ont> owl:imports <http://example.org/lib> .")
    d = graph("ex:bob a ex:Student .")
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    assert not validate(data_graph=d, shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, imports_loader=as_test_loader(lib))).conforms
    # #226: the ontology's imports are read with the entailment's loader; the ontology graph's own loader, the data graph's and the shapes graph's are not
    with pytest.raises(ExecutionError):
        validate(data_graph=d, shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont), imports_loader=as_test_loader(lib))
    own = graph("<http://example.org/ont> owl:imports <http://example.org/lib> .", imports_loader=as_test_loader(lib))
    with pytest.raises(ExecutionError):
        validate(data_graph=d, shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=own))
    with pytest.raises(ExecutionError):
        validate(data_graph=graph("ex:bob a ex:Student .", imports_loader=as_test_loader(lib)), shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont))
    assert validate(data_graph=d, shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont, follow_imports=False)).conforms  # not followed: bob is no Person


def test_processor_uses_its_own_setting_and_the_call_overrides_it():
    loader = lib_shapes()
    processor = StarShacl(shapes_importing(), imports_loader=as_test_loader(loader))
    assert not processor.validate(data()).conforms
    bare = shapes_importing()
    p2 = StarShacl(bare)  # built without a loader: a call may still bring one (as before)
    p2.imports_loader = as_test_loader(lib_shapes())
    assert not p2.validate(data()).conforms
    p3 = StarShacl(bare, imports_loader=as_test_loader(lib_shapes()))
    assert not p3.validate(data()).conforms
    p3.follow_imports = False
    assert p3.validate(data()).conforms
    p4 = StarShacl(bare, entailment=StarEntailment(imports_loader=as_test_loader(lib_shapes())))  # the entailment's loader is the ontology's, never the shapes graph's
    with pytest.raises(ExecutionError):
        p4.validate(data())


# ---- the six readers of the shapes graph --------------------------------------------------------------------------

def test_target_nodes_and_target_shapes_resolve_the_shapes_graph():
    shapes = shapes_importing()
    assert target_nodes(data_graph=data(), shacl_graph=shapes, shape=EX.PersonShape, imports_loader=as_test_loader(lib_shapes())) == (EX.alice,)
    assert target_shapes(data_graph=data(), shacl_graph=shapes, node=EX.alice, imports_loader=as_test_loader(lib_shapes())) == (EX.PersonShape,)
    with pytest.raises(ExecutionError):
        target_nodes(data_graph=data(), shacl_graph=shapes_importing(), shape=EX.PersonShape)
    got = target_nodes(data_graph=data(), shacl_graph=shapes_importing(), shape=EX.PersonShape, imports_loader=as_test_loader(lib_shapes()))
    assert got == (EX.alice,)
    # with the imports ignored the shape is not in the graph: it has no focus nodes
    assert target_nodes(data_graph=data(), shacl_graph=shapes_importing(), shape=EX.PersonShape, follow_imports=False) == ()


def test_evaluate_resolves_the_shapes_graph():
    lib = Loader({LIB: graph("""<http://example.org/lib> a owl:Ontology .
        ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:label ; sh:defaultValue "anon" ] .""")})
    out = evaluate(data_graph=data(), shacl_graph=shapes_importing(), imports_loader=as_test_loader(lib))
    assert (EX.alice, EX.label) in {(s, p) for s, p, _ in out.triples((None, None, None))}
    with pytest.raises(ExecutionError):
        evaluate(data_graph=data(), shacl_graph=shapes_importing())
    assert not list(evaluate(data_graph=data(), shacl_graph=shapes_importing(), follow_imports=False).triples((None, None, None)))
    assert list(evaluate(data_graph=data(), shacl_graph=shapes_importing(), imports_loader=as_test_loader(lib)).triples((None, None, None)))


def test_extract_subgraph_resolves_the_shapes_graph():
    d = graph("ex:alice a ex:Person ; ex:name 'A' ; ex:other 'x' .")
    shapes = shapes_importing()
    assert len(extract_subgraph(data_graph=d, shacl_graph=shapes, imports_loader=as_test_loader(lib_shapes()))) > 0
    with pytest.raises(ExecutionError):
        extract_subgraph(data_graph=d, shacl_graph=shapes_importing())
    assert len(extract_subgraph(data_graph=d, shacl_graph=shapes_importing(), follow_imports=False)) == 0


def test_close_shape_resolves_the_shapes_graph_and_holds_the_imported_shapes():
    closed = close_shape(EX.PersonShape, shacl_graph=shapes_importing(), imports_loader=as_test_loader(lib_shapes()))
    assert (EX.PersonShape, SH.closed, None) in closed or any(True for _ in closed.triples((EX.PersonShape, SH.closed, None)))
    with pytest.raises(ExecutionError):
        close_shape(EX.PersonShape, shacl_graph=shapes_importing())
    assert not any(True for _ in close_shape(EX.PersonShape, shacl_graph=shapes_importing(), follow_imports=False).triples((EX.PersonShape, SH.targetClass, None)))  # not followed: the imported shape is not there
    processor = StarShacl(shapes_importing(), imports_loader=as_test_loader(lib_shapes()))
    assert any(True for _ in processor.close_shape(EX.PersonShape).triples((EX.PersonShape, SH.closed, None)))
    assert any(True for _ in StarShacl(shapes_importing(), imports_loader=as_test_loader(lib_shapes())).close_shape(EX.PersonShape).triples((EX.PersonShape, SH.closed, None)))


def test_select_widgets_resolves_the_shapes_graph():
    lib = Loader({LIB: graph("""<http://example.org/lib> a owl:Ontology .
        ex:S a sh:NodeShape ; sh:property ex:p1 . ex:p1 sh:path ex:name .""")})
    shapes = shapes_importing()
    assert set(without_value(select_widgets(node_shape=EX.S, shacl_graph=shapes, role="editor", imports_loader=as_test_loader(lib)))) == {EX.p1}
    with pytest.raises(ExecutionError):
        without_value(select_widgets(node_shape=EX.S, shacl_graph=shapes_importing(), role="editor"))
    got = without_value(select_widgets(node_shape=EX.S, shacl_graph=shapes_importing(), role="editor", imports_loader=as_test_loader(lib)))
    assert set(got) == {EX.p1}
    processor = StarShacl(shapes_importing(), imports_loader=as_test_loader(lib))
    assert set(without_value(processor.select_widgets(node_shape=EX.S, role="editor"))) == {EX.p1}


def test_derive_shape_resolves_the_data_and_template_graphs():
    d = graph("ex:alice a ex:Person ; ex:name 'A' .")
    template = shapes_importing()
    assert derive_shape(d, shape=EX.PersonShape, template_graph=template, imports_loader=as_test_loader(lib_shapes())) is not None
    with pytest.raises(ExecutionError):
        derive_shape(d, shape=EX.PersonShape, template_graph=shapes_importing())
    bare = graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' .", follow_imports=True)
    with pytest.raises(ExecutionError):
        derive_shape(bare, cls=EX.Person)
    bare.follow_imports = False  # the graph's own flag
    assert derive_shape(bare, cls=EX.Person) is not None
    assert derive_shape(graph("<http://example.org/data> owl:imports <http://example.org/missing> . ex:alice a ex:Person ; ex:name 'A' ."), cls=EX.Person) is not None


# ---- #226 stage 2: every call that reads a shapes graph takes imports_loader= as_test_loader(and follow_imports= -----------------------------)

def local_shapes() -> StarGraph:
    """A shapes graph that imports ``ex:lib`` and has a node shape of its own (the widget and form calls need one)."""
    return graph(
        "<http://example.org/shapes> a owl:Ontology ; owl:imports <http://example.org/lib> . "
        "ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:p1 . ex:p1 sh:path ex:name ."
    )


def _dataset():
    from tests.support.datasets import dataset_of

    return dataset_of([data()])


def _build_form(shapes, **kw):
    from starlayer.shacl import build_form

    return build_form(node_shape=EX.S, shacl_graph=shapes, data_graph=data(), **kw)


def _function_calls() -> dict:
    from starlayer.shacl import apply_shacl_rules, validate_each

    return {
        "validate": lambda shapes, **kw: validate(data_graph=data(), shacl_graph=shapes, **kw),
        "validate_each": lambda shapes, **kw: validate_each(dataset=_dataset(), shacl_graph=shapes, **kw),
        "apply_rules": lambda shapes, **kw: apply_shacl_rules(data_graph=data(), shacl_graph=shapes, **kw),
        "evaluate": lambda shapes, **kw: evaluate(data_graph=data(), shacl_graph=shapes, **kw),
        "target_nodes": lambda shapes, **kw: target_nodes(data_graph=data(), shacl_graph=shapes, shape=EX.S, **kw),
        "target_shapes": lambda shapes, **kw: target_shapes(data_graph=data(), shacl_graph=shapes, node=EX.alice, **kw),
        "extract_subgraph": lambda shapes, **kw: extract_subgraph(data_graph=data(), shacl_graph=shapes, **kw),
        "select_widgets": lambda shapes, **kw: select_widgets(node_shape=EX.S, shacl_graph=shapes, role="editor", **kw),
        "close_shape": lambda shapes, **kw: close_shape(EX.S, shacl_graph=shapes, **kw),
        "build_form": _build_form,
    }


FUNCTION_CALLS = _function_calls()
PROCESSOR_CALLS = {
    "validate": lambda p, **kw: p.validate(data(), **kw),
    "validate_each": lambda p, **kw: p.validate_each(_dataset(), **kw),
    "apply_rules": lambda p, **kw: p.apply_shacl_rules(data(), **kw),
    "evaluate": lambda p, **kw: p.evaluate(data(), **kw),
    "target_nodes": lambda p, **kw: p.target_nodes(data_graph=data(), shape=EX.S, **kw),
    "target_shapes": lambda p, **kw: p.target_shapes(data_graph=data(), node=EX.alice, **kw),
    "extract_subgraph": lambda p, **kw: p.extract_subgraph(data(), **kw),
    "select_widgets": lambda p, **kw: p.select_widgets(node_shape=EX.S, role="editor", **kw),
    "close_shape": lambda p, **kw: p.close_shape(EX.S, **kw),
    "build_form": lambda p, **kw: p.build_form(EX.S, data_graph=data(), **kw),
}


def _must_not_be_asked(iri):
    raise AssertionError("imports are not followed: the loader must not be asked")


@pytest.mark.parametrize("name", sorted(FUNCTION_CALLS))
def test_a_function_that_reads_the_shapes_graph_takes_the_call_keywords(name):
    call = FUNCTION_CALLS[name]
    with pytest.raises(ExecutionError) as caught:  # follow_imports defaults to true, and no loader is given
        call(local_shapes())
    assert caught.value.kind == "import" and caught.value.unresolved == (LIB,)
    call(local_shapes(), follow_imports=False, imports_loader=as_test_loader(_must_not_be_asked))  # nothing read, nothing raised
    loader = lib_shapes()
    call(local_shapes(), imports_loader=as_test_loader(loader))
    assert loader.calls == [LIB]
    with pytest.raises(ExecutionError) as caught:  # a loader that answers nothing: still the one error
        call(local_shapes(), imports_loader=as_test_loader(lambda iri: None))
    assert caught.value.unresolved == (LIB,)


@pytest.mark.parametrize("name", sorted(PROCESSOR_CALLS))
def test_a_processor_method_uses_the_processors_own_settings_and_takes_no_call_keywords(name):
    call = PROCESSOR_CALLS[name]
    own, other = lib_shapes(), lib_shapes()
    processor = StarShacl(local_shapes(), imports_loader=as_test_loader(own))
    call(processor)
    assert LIB in own.calls  # the processor's own loader serves it
    for keyword, value in (("imports_loader", as_test_loader(other)), ("follow_imports", False), ("entailment", None)):
        with pytest.raises(TypeError, match=keyword):
            call(processor, **{keyword: value})
    assert other.calls == []
    processor.imports_loader = as_test_loader(other)  # the property is the way
    call(processor)
    assert other.calls == [LIB]
    call(StarShacl(local_shapes(), imports_loader=as_test_loader(_must_not_be_asked), follow_imports=False))  # the processor's own follow_imports=False
    unbound = StarShacl(local_shapes())  # follow_imports true, no loader
    with pytest.raises(ExecutionError) as caught:
        call(unbound)
    assert caught.value.unresolved == (LIB,)
    unbound.follow_imports = False
    call(unbound)
    unbound.follow_imports = True
    unbound.imports_loader = as_test_loader(lib_shapes())
    call(unbound)
    with pytest.raises(ExecutionError):  # following on, with no loader, is the error
        call(StarShacl(local_shapes(), follow_imports=True))


def test_built_in_ontologies_need_no_loader_and_the_loader_is_not_asked_for_them():
    shapes = graph("ex:S a sh:NodeShape ; sh:targetClass ex:Person . <http://example.org/shapes> owl:imports <http://www.w3.org/ns/shacl#> .")
    asked = []
    assert validate(data_graph=data(), shacl_graph=shapes, imports_loader=as_test_loader(lambda iri: asked.append(iri))).conforms
    assert validate(data_graph=data(), shacl_graph=shapes).conforms and asked == []
    assert StarShacl(shapes).validate(data()).conforms


def test_a_loader_that_raises_is_wrapped_and_never_asked_with_follow_imports_false():
    def boom(iri):
        raise OSError("down")

    with pytest.raises(ExecutionError) as caught:
        validate(data_graph=data(), shacl_graph=shapes_importing(), imports_loader=as_test_loader(boom))
    assert caught.value.kind == "import" and isinstance(caught.value.__cause__, OSError) and caught.value.unresolved == (LIB,)
    assert validate(data_graph=data(), shacl_graph=shapes_importing(), imports_loader=as_test_loader(boom), follow_imports=False).conforms


def test_each_owner_has_its_own_loader_and_none_stands_in_for_another():
    ont_doc = "<http://example.org/lib> a owl:Ontology ."
    shapes_loader, ontology_loader, data_loader, unused = lib_shapes(), Loader({LIB: graph(ont_doc)}), Loader({LIB: graph(ont_doc)}), lib_shapes()
    ont = graph("<http://example.org/ont> owl:imports <http://example.org/lib> .")
    d = graph("<http://example.org/data> owl:imports <http://example.org/lib> . ex:alice a ex:Person ; ex:name 'A' .", follow_imports=True, imports_loader=as_test_loader(data_loader))
    # all three owners import ex:lib; each is resolved by its own loader (the shapes graph's by the call's)
    report = validate(data_graph=d, shacl_graph=shapes_importing(), imports_loader=as_test_loader(shapes_loader), entailment=StarEntailment(ont_graph=ont, imports_loader=as_test_loader(ontology_loader)))
    assert report.conforms  # alice has the name the imported shape wants
    assert shapes_loader.calls == [LIB] and ontology_loader.calls == [LIB] and data_loader.calls == [LIB] and unused.calls == []
    # and a loader missing for one owner is that owner's error alone, whatever the other two have
    for kw, missing in (
        ({"entailment": StarEntailment(ont_graph=ont, imports_loader=as_test_loader(ontology_loader))}, "shapes"),
        ({"imports_loader": as_test_loader(shapes_loader), "entailment": StarEntailment(ont_graph=ont)}, "ontology"),
    ):
        with pytest.raises(ExecutionError) as caught:
            validate(data_graph=d, shacl_graph=shapes_importing(), **kw)
        assert caught.value.unresolved == (LIB,), missing
