"""More regression tests from the SHACL API bug hunt (meta_shacl prefixes, apply_rules options, modules, reports)."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph.core import StarGraph
from starlayer.shacl import validate

pytestmark = pytest.mark.filterwarnings("ignore")

PFX = (
    "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . "
    "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> .\n"
)


def g(text, identifier=None):
    x = StarGraph(identifier=identifier) if identifier is not None else StarGraph()
    x.parse(data=PFX + text, format="turtle")
    return x


_XA = '"http://ex/"^^xsd:anyURI'


def test_meta_shacl_prefix_through_owl_imports():
    sg = g(
        f"""<http://ex/Main> a owl:Ontology ; owl:imports <http://ex/Lib> ; sh:declare [ sh:prefix "a" ; sh:namespace {_XA} ] .
<http://ex/Lib> a owl:Ontology ; sh:declare [ sh:prefix "lib" ; sh:namespace "http://lib/"^^xsd:anyURI ] .
<http://ex/S> a sh:NodeShape ; sh:targetNode <http://ex/n> ;
  sh:sparql [ sh:prefixes <http://ex/Main> ; sh:select "SELECT $this WHERE {{ $this lib:p ?x }}" ; sh:message "m" ] .""",
        ox.NamedNode("http://ex/g"),
    )
    d = g("<http://ex/n> <http://lib/p> 1 .")
    assert validate(data_graph=d, shacl_graph=sg, follow_imports=False, meta_shacl=True).conforms is False


def test_meta_shacl_prefix_from_shapes_graph_declare_without_sh_prefixes():
    sg = g(
        f"""<http://ex/G> a sh:ShapesGraph ; sh:declare [ sh:prefix "zz" ; sh:namespace {_XA} ] .
<http://ex/S> a sh:NodeShape ; sh:targetNode <http://ex/n> ;
  sh:sparql [ sh:select "SELECT $this WHERE {{ $this zz:p ?x }}" ; sh:message "m" ] .""",
        ox.NamedNode("http://ex/g"),
    )
    d = g("<http://ex/n> <http://ex/p> 1 .")
    assert validate(data_graph=d, shacl_graph=sg, meta_shacl=True).conforms is False


# --- imports and the shapes graph's identity


def test_validate_without_shapes_graph_resolves_imports_with_loader():
    imported = "<http://e/imp> a owl:Ontology . ex:T a sh:NodeShape ; sh:targetNode ex:a ; sh:nodeKind sh:Literal ."
    data = g("ex:a ex:p 1 . <http://e/onto> a owl:Ontology ; owl:imports <http://e/imp> .")
    loader = lambda iri: g(imported)  # noqa: E731
    assert validate(data_graph=data, imports_loader=as_test_loader(loader)).conforms is False
    assert validate(data_graph=data, shacl_graph=data, imports_loader=as_test_loader(loader)).conforms is False


def test_validate_without_shapes_graph_unresolved_import_raises():
    data = g("ex:a ex:p 1 . <http://e/onto> a owl:Ontology ; owl:imports <http://e/imp> .")
    with pytest.raises(ExecutionError) as caught:
        validate(data_graph=data)
    assert caught.value.kind == "import"


def test_used_shapes_graph_kept_when_imports_resolved_with_loader():
    shapes = g(
        "ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:class ex:C . <http://e/shapesG> owl:imports <http://e/imp> .",
        ox.NamedNode("http://e/shapesG"),
    )
    loader = lambda iri: g("<http://e/imp> a owl:Ontology . ex:T a sh:NodeShape ; sh:targetNode ex:a ; sh:minCount 1 .")  # noqa: E731
    data = g("ex:a ex:p 1 .")
    used = ox.NamedNode("http://www.w3.org/ns/shacl#usedShapesGraph")
    r = validate(data_graph=data, shacl_graph=shapes, imports_loader=as_test_loader(loader), provenance=True)
    assert [o for _, _, o in r.provenance.graph.triples((None, used, None))] == [ox.NamedNode("http://e/shapesG")]
    assert r.shapes_graph_iri == ox.NamedNode("http://e/shapesG")


# --- #226 stage 2: a data graph that is its own shapes graph has its imports read AS SHAPES, by the processor's setting alone

_IMPORTED_SHAPE = "<http://e/imp> a owl:Ontology . ex:T a sh:NodeShape ; sh:targetNode ex:a ; sh:nodeKind sh:Literal ."
_SELF_SHAPED = "ex:a ex:p 1 . <http://e/onto> a owl:Ontology ; owl:imports <http://e/imp> ."


def test_a_data_graph_used_as_its_own_shapes_graph_follows_the_processors_follow_imports():
    from starlayer.shacl import StarShacl

    data = g(_SELF_SHAPED)
    assert validate(data_graph=data, follow_imports=False).conforms is True  # not followed: nothing read, nothing raised, no imported shape
    with pytest.raises(ExecutionError):
        validate(data_graph=data, follow_imports=True)  # followed by default, and no loader
    assert validate(data_graph=data, imports_loader=as_test_loader(lambda iri: g(_IMPORTED_SHAPE))).conforms is False
    processor = StarShacl(data, follow_imports=False)  # the data graph is its own shapes graph
    assert processor.validate(data).conforms is True
    processor.follow_imports = True
    processor.imports_loader = as_test_loader(lambda iri: g(_IMPORTED_SHAPE))
    assert processor.validate(data).conforms is False


def test_a_data_graph_used_as_its_own_shapes_graph_is_independent_of_the_data_graphs_own_import_settings():
    shapes_calls: list = []
    data_calls: list = []

    def shapes_loader(iri):
        shapes_calls.append(iri)
        return g(_IMPORTED_SHAPE)

    def data_loader(iri):
        data_calls.append(iri)
        return g(_IMPORTED_SHAPE)

    data = g(_SELF_SHAPED)
    data.imports_loader = as_test_loader(data_loader)  # its own loader (follow_imports is False): it does not stand in for the shapes' loader
    with pytest.raises(ExecutionError):
        validate(data_graph=data)
    assert data_calls == []
    assert validate(data_graph=data, imports_loader=as_test_loader(shapes_loader)).conforms is False
    assert len(shapes_calls) == 1 and data_calls == []
    following = g(_SELF_SHAPED)  # a data graph that follows its own imports does so with its own loader, whatever the shapes' setting says)
    following.follow_imports, following.imports_loader = True, as_test_loader(data_loader)
    assert validate(data_graph=following, follow_imports=False).conforms is True  # the shapes' imports are off; the data's own are followed as data (a shape is not a shape there)
    assert len(data_calls) == 1
    assert validate(data_graph=following, imports_loader=as_test_loader(shapes_loader)).conforms is False  # now the shapes' imports are read too, by the processor's loader
    assert len(shapes_calls) == 1 and len(data_calls) == 1  # each loader kept the document it fetched, and served it again


# --- apply_rules takes validate()'s options


def test_apply_rules_meta_shacl_checks_sparql_text_like_validate():
    from starlayer.shacl import ShapeError, apply_shacl_rules

    def shapes():
        return g(
            """ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:sparql [ sh:select "SELECT $this ?y WHERE { $this ex:p ?x }" ;
              sh:prefixes ex:Pf ; sh:message "m" ] .
            ex:Pf sh:declare [ sh:prefix "ex" ; sh:namespace "http://e/"^^xsd:anyURI ] .""",
            ox.NamedNode("http://e/g"),
        )

    d = g("ex:a ex:p 1 .")
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        validate(data_graph=d, shacl_graph=shapes(), meta_shacl=True)
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        apply_shacl_rules(data_graph=d, shacl_graph=shapes(), meta_shacl=True)


_RULE = (
    "<http://e/lib> a owl:Ontology . ex:S a sh:NodeShape ; sh:targetNode ex:n ; sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:made ; "
    "sh:object 1 ] ; sh:property [ sh:path ex:made ; sh:minCount 1 ] ."
)


def test_apply_rules_runs_rules_of_imported_shapes():
    from starlayer.shacl import apply_shacl_rules, validate

    main = g("<http://e/main> a owl:Ontology ; owl:imports <http://e/lib> .")
    d = g("ex:n a ex:C .")
    r = apply_shacl_rules(data_graph=d, shacl_graph=main, imports_loader=as_test_loader(lambda iri: g(_RULE)))
    assert len(r) == 1
    # the rules-then-validate path reads the imported rules too: the shape's minCount holds only because the rule ran
    assert validate(data_graph=d, shacl_graph=main, rules=True, imports_loader=as_test_loader(lambda iri: g(_RULE))).conforms is True
    assert validate(data_graph=d, shacl_graph=main, rules=False, imports_loader=as_test_loader(lambda iri: g(_RULE))).conforms is False


# --- extract_shapes_graph(include_referenced=True) copies every shape the members name


def _focus_nodes(report):
    focus = ox.NamedNode("http://www.w3.org/ns/shacl#focusNode")
    return sorted(str(o) for _, _, o in report.report_graph.triples((None, focus, None)))


def test_extract_shapes_graph_copies_shape_named_in_node_expression():
    from starlayer.shacl import StarShacl

    shapes = g("""ex:M a sh:ShapesGraph ; rdfs:member ex:S .
      ex:S a sh:NodeShape ; sh:targetClass ex:P ;
        sh:deactivated [ shnex:exists [ shnex:filterShape ex:Legacy ; shnex:nodes [ shnex:var "focusNode" ] ] ] ;
        sh:property [ sh:path ex:age ; sh:minInclusive 18 ] .
      ex:Legacy a sh:NodeShape ; sh:property [ sh:path ex:legacy ; sh:hasValue true ] .""")
    data = g("ex:alice a ex:P ; ex:age 12 ; ex:legacy true . ex:dave a ex:P ; ex:age 12 ; ex:legacy false .")
    ext = StarShacl(shapes).extract_shapes_graph(ox.NamedNode("http://e/M"), include_referenced=True)
    assert _focus_nodes(validate(data_graph=data, shacl_graph=shapes)) == _focus_nodes(validate(data_graph=data, shacl_graph=ext)) == ["<http://e/dave>"]


def test_extract_shapes_graph_copies_target_where_and_rule_condition_shapes():
    from starlayer.shacl import StarShacl, apply_shacl_rules, target_nodes

    m = ox.NamedNode("http://e/M")
    s = ox.NamedNode("http://e/S")
    data = g("ex:a ex:p 1 . ex:c ex:r 1 .")
    shapes = g("""ex:M a sh:ShapesGraph ; rdfs:member ex:S . ex:S a sh:NodeShape ; sh:targetWhere ex:W ; sh:nodeKind sh:Literal .
      ex:W a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .""")
    ext = StarShacl(shapes).extract_shapes_graph(m, include_referenced=True)
    assert set(target_nodes(data_graph=data, shacl_graph=ext, shape=s)) == set(
        target_nodes(data_graph=data, shacl_graph=shapes, shape=s)
    )
    shapes = g("""ex:M a sh:ShapesGraph ; rdfs:member ex:S . ex:S a sh:NodeShape ; sh:targetNode ex:a, ex:c ;
      sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:q ; sh:object 5 ; sh:condition ex:W ] .
      ex:W a sh:NodeShape ; sh:property [ sh:path ex:p ; sh:minCount 1 ] .""")
    ext = StarShacl(shapes).extract_shapes_graph(m, include_referenced=True)
    assert len(apply_shacl_rules(data_graph=data, shacl_graph=ext)) == len(apply_shacl_rules(data_graph=data, shacl_graph=shapes)) == 1


# --- modules keep the reifier annotation of a sh:property link


def test_module_keeps_deactivation_annotation_on_property_link():
    from starlayer.shacl import StarShacl

    sg = g("""ex:M a sh:ShapesGraph ; rdfs:member ex:S .
      ex:S a sh:NodeShape ; sh:targetNode ex:n ;
        sh:property [ sh:path ex:p ; sh:minCount 1 ] {| sh:deactivated true |} .""")
    d = g("ex:n a ex:C .")
    m = ox.NamedNode("http://e/M")
    assert validate(data_graph=d, shacl_graph=sg).conforms is True
    assert validate(data_graph=d, shacl_graph=sg, shapes_graph_resource=m).conforms is True
    ext = StarShacl(sg).extract_shapes_graph(m)
    assert validate(data_graph=d, shacl_graph=ext).conforms is True


def test_evaluate_ignores_property_shape_whose_link_is_deactivated():
    from starlayer.shacl import evaluate

    shapes = g(
        "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; sh:property ex:PS {| sh:deactivated true |} .\n"
        "ex:PS sh:path ex:echo ; sh:values [ shnex:pathValues ex:friend ] ."
    )
    out = evaluate(data_graph=g("ex:alice ex:friend ex:bob ."), shacl_graph=shapes)
    assert not list(out.triples((None, ox.NamedNode("http://e/echo"), None)))
    active = g("ex:S a sh:NodeShape ; sh:targetNode ex:alice ; sh:property ex:PS .\nex:PS sh:path ex:echo ; sh:values [ shnex:pathValues ex:friend ] .")
    assert list(evaluate(data_graph=g("ex:alice ex:friend ex:bob ."), shacl_graph=active).triples((None, ox.NamedNode("http://e/echo"), None)))


def test_close_shape_lets_parent_paths_through_a_shape_reused_as_node_and_or_member():
    from starlayer.shacl import StarShacl, extract_subgraph

    shapes = g("""ex:Leaf a sh:NodeShape .
      ex:Root a sh:NodeShape ; sh:targetNode ex:n0 ;
        sh:property [ sh:path ex:a ; sh:node ex:Leaf ] ;
        sh:or ( ex:Leaf [ sh:property [ sh:path ex:b ; sh:minCount 1 ] ] ) .""")
    data = g("ex:n0 ex:a ex:n1 .")
    root, n0 = ox.NamedNode("http://e/Root"), ox.NamedNode("http://e/n0")
    assert validate(data_graph=data, shacl_graph=shapes).conforms
    fragment = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=root, focus_node=n0)
    closed = StarShacl(shapes).close_shape(root)
    assert validate(data_graph=fragment, shacl_graph=closed).conforms


def _chain(n):
    return g(
        "ex:S0 a sh:NodeShape ; sh:targetNode ex:a ; sh:node ex:S1 .\n"
        + "".join(f"ex:S{i} a sh:NodeShape ; sh:node ex:S{i + 1} .\n" for i in range(1, n))
        + f"ex:S{n} a sh:NodeShape ; sh:nodeKind sh:IRI ."
    )


def test_deep_shape_chain_is_bounded_by_the_default_depth_not_the_interpreter():
    from tests.support.errors import raises_kind

    data = g("ex:a ex:p 1 .")
    assert validate(data_graph=data, shacl_graph=_chain(300)).conforms is True  # under the default bound of 500
    with raises_kind("limit"):
        validate(data_graph=data, shacl_graph=_chain(600))


def test_the_record_holds_the_entailment_regime():
    from starlayer.graph import ENTAILMENT

    shapes = g("ex:S a sh:NodeShape ; sh:targetNode ex:a ; sh:nodeKind sh:IRI .")
    r = validate(data_graph=g("ex:a ex:p 1 ."), shacl_graph=shapes, entailment=ENTAILMENT.RDFS, provenance=True)
    option = ox.NamedNode("urn:starlayer:shacl-engine:option:entailment")
    assert [o for _, _, o in r.provenance.graph.triples((None, option, None))] == [ENTAILMENT.RDFS]


def test_close_shape_returns_the_closed_shape_and_what_it_needs_and_not_the_other_shapes():
    from starlayer.shacl import StarShacl

    s = g(
        "ex:A a sh:NodeShape ; sh:node ex:B ; sh:property [ sh:path ex:p ; sh:minCount 1 ] . ex:B a sh:NodeShape ; sh:property [ sh:path ex:q ; sh:minCount 1 ] . "
        "ex:Other a sh:NodeShape ; sh:nodeKind sh:IRI . ex:Unrelated a sh:NodeShape ; sh:property [ sh:path ex:z ; sh:minCount 1 ] ."
    )
    closed = StarShacl(s).close_shape(ox.NamedNode("http://e/A"))
    subjects = {t[0] for t in closed.triples((None, None, None))}
    assert ox.NamedNode("http://e/A") in subjects and ox.NamedNode("http://e/B") in subjects  # the shape and the shape it reaches
    assert ox.NamedNode("http://e/Other") not in subjects and ox.NamedNode("http://e/Unrelated") not in subjects  # the other shapes are not in the result
    sh_closed = ox.NamedNode("http://www.w3.org/ns/shacl#closed")
    assert list(closed.triples((ox.NamedNode("http://e/A"), sh_closed, None))) and list(closed.triples((ox.NamedNode("http://e/B"), sh_closed, None)))
    assert len(s) > len(closed)  # the input is not changed and is larger than the slice


def test_close_shape_keeps_the_prefix_declarations_a_query_of_the_shape_needs():
    from starlayer.shacl import StarShacl

    s = g(
        "ex:Prefixes a owl:Ontology ; sh:declare [ sh:prefix \"ex\" ; sh:namespace \"http://e/\"^^xsd:anyURI ] . "
        "ex:A a sh:NodeShape ; sh:sparql [ sh:select \"SELECT $this WHERE { $this ex:p ?o }\" ; sh:prefixes ex:Prefixes ] . ex:Other a sh:NodeShape ; sh:nodeKind sh:IRI ."
    )
    closed = StarShacl(s).close_shape(ox.NamedNode("http://e/A"))
    subjects = {t[0] for t in closed.triples((None, None, None))}
    assert ox.NamedNode("http://e/Prefixes") in subjects and ox.NamedNode("http://e/Other") not in subjects


def test_widget_only_a_matcher_mentions_still_gets_the_default_score():
    from starlayer.shacl import select_widgets

    ui = "@prefix shui: <http://www.w3.org/ns/shacl-ui/> . "
    shapes = g(ui + "ex:N a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:p ; shui:editor ex:W .")
    scoring = g(ui + "ex:M a shui:WidgetAcceptMatcher ; shui:widget ex:W .")
    result = select_widgets(node_shape=ox.NamedNode("http://e/N"), shacl_graph=shapes, scoring_graph=scoring, role="editor")
    assert result[ox.NamedNode("http://e/P")].default_widget == ox.NamedNode("http://e/W")
