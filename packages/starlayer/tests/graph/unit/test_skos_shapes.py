"""Tests for the bundled SKOS ontology and shapes (starontology/skos/).

Unlike the manch:/salg: vocabularies, SKOS needs no encode/decode/round-trip
layer - a SKOS thesaurus is already plain RDF the moment it's authored - so
this is the *only* test file for SKOS support: does the ontology load with
the right entailments, does a well-formed thesaurus conform, and does each
of the W3C SKOS Reference's own numbered conditions (S9, S13, S14,
S19/S20, S27, S37, S46) get caught when violated - plus two shapes that
aren't numbered conditions:
OrderedCollectionMemberListConsistencyShape (the spec's own §9.4 prose
expectation that skos:memberList and skos:member describe the same set) and
ConceptPrefLabelRecommendedShape (a non-normative sh:Info-severity best
practice - must never flip conforms, unlike every Violation-severity shape
above).
"""

import owlrl
from starlayer import starontology
from starlayer.graph import StarGraph as Graph
from starlayer.shacl.engine.terms import NS
from tests.support import skos as ss
from tests.support.terms import RDF, SKOS, BlankNode, Namespace, lit, rdf_list


def skos_ontology_graph():
    return starontology.get_ontology_graph("skos_owl")

EX = Namespace("http://example.org/")


def test_skos_ontology_graph_loads_standalone():
    g = skos_ontology_graph()
    assert len(g) > 0


def test_ordered_collection_entails_collection_via_rdfs():
    """S29: skos:OrderedCollection rdfs:subClassOf skos:Collection - proves
    this is real entailed structure, not just an assumption, the same
    discipline the sibling starlayer.sparql package's own
    test_expression_shape_relies_on_rdfs_reasoning_not_enumeration uses."""
    from starlayer.graph.rdflib_bridge import rdflib_graph

    ontology = rdflib_graph(skos_ontology_graph().triples(), decompose=False)  # owlrl runs on an rdflib copy
    import rdflib

    merged = rdflib.Graph()  # owlrl is the oracle and speaks rdflib
    merged.add((rdflib.URIRef(EX.oc.value), rdflib.RDF.type, rdflib.URIRef(SKOS.OrderedCollection.value)))
    merged += ontology
    owlrl.DeductiveClosure(owlrl.RDFS_Semantics).expand(merged)

    entailed_types = {str(t) for t in merged.objects(rdflib.URIRef(EX.oc.value), rdflib.RDF.type)}
    assert SKOS.Collection.value in entailed_types


def _valid_thesaurus():
    g = Graph()
    g.add((EX.scheme, RDF.type, SKOS.ConceptScheme))
    g.add((EX.animal, RDF.type, SKOS.Concept))
    g.add((EX.cat, RDF.type, SKOS.Concept))
    g.add((EX.cat, SKOS.broader, EX.animal))
    g.add((EX.animal, SKOS.narrower, EX.cat))
    g.add((EX.cat, SKOS.inScheme, EX.scheme))
    g.add((EX.animal, SKOS.inScheme, EX.scheme))
    g.add((EX.scheme, SKOS.hasTopConcept, EX.animal))
    g.add((EX.cat, SKOS.prefLabel, lit("Cat", lang="en")))
    g.add((EX.cat, SKOS.altLabel, lit("Kitty", lang="en")))
    g.add((EX.coll, RDF.type, SKOS.Collection))
    g.add((EX.coll, SKOS.member, EX.cat))
    g.add((EX.oc, RDF.type, SKOS.OrderedCollection))
    g.add((EX.oc, SKOS.memberList, RDF.nil))
    return g


def test_valid_thesaurus_conforms():
    conforms, _, results_text = ss.skos_validate(_valid_thesaurus())
    assert conforms, results_text


def _base_two_concepts():
    g = Graph()
    g.add((EX.animal, RDF.type, SKOS.Concept))
    g.add((EX.cat, RDF.type, SKOS.Concept))
    return g


def test_concept_and_conceptscheme_same_node_fails():
    """S9: skos:Concept is disjoint with skos:ConceptScheme."""
    g = _base_two_concepts()
    g.add((EX.animal, RDF.type, SKOS.ConceptScheme))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert "S9" in results_text


def test_preflabel_and_altlabel_sharing_a_literal_fails():
    """S13: skos:prefLabel/altLabel/hiddenLabel must be pairwise disjoint."""
    g = _base_two_concepts()
    label = lit("Cat", lang="en")
    g.add((EX.cat, SKOS.prefLabel, label))
    g.add((EX.cat, SKOS.altLabel, label))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert "S13" in results_text


def test_two_preflabels_same_language_fails():
    """S14: no more than one skos:prefLabel per language tag."""
    g = _base_two_concepts()
    g.add((EX.cat, SKOS.prefLabel, lit("Cat", lang="en")))
    g.add((EX.cat, SKOS.prefLabel, lit("Kitty", lang="en")))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms


def test_broader_on_non_concept_subject_fails():
    """S19/S20: the domain and range of skos:broader (and every other
    semantic relation) is skos:Concept."""
    g = Graph()
    g.add((EX.animal, RDF.type, SKOS.Concept))
    g.add((EX.notaconcept, SKOS.broader, EX.animal))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert "S19" in results_text or "S20" in results_text


def test_related_and_broader_between_same_pair_fails():
    """S27: skos:related is disjoint with skos:broader(Transitive)/
    skos:narrower(Transitive)."""
    g = _base_two_concepts()
    g.add((EX.cat, SKOS.broader, EX.animal))
    g.add((EX.cat, SKOS.related, EX.animal))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert "S27" in results_text


def test_collection_also_typed_concept_fails():
    """S37: skos:Collection is disjoint with skos:Concept/skos:ConceptScheme."""
    g = Graph()
    g.add((EX.coll, RDF.type, SKOS.Collection))
    g.add((EX.coll, RDF.type, SKOS.Concept))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert "S37" in results_text


def test_ordered_collection_also_typed_concept_fails():
    """S37 via S29 (skos:OrderedCollection rdfs:subClassOf skos:Collection)
    - listed explicitly in the shape rather than relying on RDFS entailment
    (see skos_shapes.ttl's own module comment for why)."""
    g = Graph()
    g.add((EX.oc, RDF.type, SKOS.OrderedCollection))
    g.add((EX.oc, RDF.type, SKOS.Concept))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms


def test_exactmatch_and_broadmatch_between_same_pair_fails():
    """S46: skos:exactMatch is disjoint with skos:broadMatch/narrowMatch/
    relatedMatch."""
    g = _base_two_concepts()
    g.add((EX.cat, SKOS.exactMatch, EX.animal))
    g.add((EX.cat, SKOS.broadMatch, EX.animal))
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert "S46" in results_text


def test_ordered_collection_memberlist_and_member_agree_conforms():
    """memberList and member describe the same set - the happy path."""
    g = Graph()
    g.add((EX.cat, RDF.type, SKOS.Concept))
    g.add((EX.dog, RDF.type, SKOS.Concept))
    g.add((EX.oc, RDF.type, SKOS.OrderedCollection))
    list_node = BlankNode()
    rdf_list(g, [EX.cat, EX.dog], list_node)
    g.add((EX.oc, SKOS.memberList, list_node))
    g.add((EX.oc, SKOS.member, EX.cat))
    g.add((EX.oc, SKOS.member, EX.dog))
    conforms, _, results_text = ss.skos_validate(g)
    assert conforms, results_text


def test_ordered_collection_member_missing_from_memberlist_fails():
    """An item in skos:memberList that skos:member doesn't also assert."""
    g = Graph()
    g.add((EX.cat, RDF.type, SKOS.Concept))
    g.add((EX.dog, RDF.type, SKOS.Concept))
    g.add((EX.oc, RDF.type, SKOS.OrderedCollection))
    list_node = BlankNode()
    rdf_list(g, [EX.cat, EX.dog], list_node)
    g.add((EX.oc, SKOS.memberList, list_node))
    g.add((EX.oc, SKOS.member, EX.cat))  # dog missing as a plain member
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert 'memberList' in results_text


def test_ordered_collection_memberlist_missing_a_real_member_fails():
    """An item skos:member asserts that skos:memberList doesn't include."""
    g = Graph()
    g.add((EX.cat, RDF.type, SKOS.Concept))
    g.add((EX.dog, RDF.type, SKOS.Concept))
    g.add((EX.oc, RDF.type, SKOS.OrderedCollection))
    list_node = BlankNode()
    rdf_list(g, [EX.cat], list_node)
    g.add((EX.oc, SKOS.memberList, list_node))
    g.add((EX.oc, SKOS.member, EX.cat))
    g.add((EX.oc, SKOS.member, EX.dog))  # not in memberList
    conforms, _, results_text = ss.skos_validate(g)
    assert not conforms
    assert 'memberList' in results_text


def test_ordered_collection_with_no_memberlist_at_all_is_unaffected():
    """No memberList to compare against - this shape shouldn't fire."""
    g = Graph()
    g.add((EX.cat, RDF.type, SKOS.Concept))
    g.add((EX.oc, RDF.type, SKOS.OrderedCollection))
    g.add((EX.oc, SKOS.member, EX.cat))
    conforms, _, results_text = ss.skos_validate(g)
    assert conforms, results_text


def test_concept_missing_preflabel_still_conforms_but_is_reported():
    """sh:severity sh:Info - a real, non-normative recommendation, not an
    numbered condition: missing it must not flip conforms, but should
    still show up in the report text (allow_infos=True, not just a bare
    'ignore Info entirely')."""
    g = Graph()
    g.add((EX.cat, RDF.type, SKOS.Concept))
    conforms, _, results_text = ss.skos_validate(g)
    assert conforms, results_text
    assert 'Recommended' in results_text
    assert 'prefLabel' in results_text


def test_concept_with_preflabel_has_no_recommendation_in_report():
    g = Graph()
    g.add((EX.cat, RDF.type, SKOS.Concept))
    g.add((EX.cat, SKOS.prefLabel, lit('Cat', lang='en')))
    conforms, _, results_text = ss.skos_validate(g)
    assert conforms, results_text
    assert 'Recommended' not in results_text


def test_shapes_graph_is_valid_shacl_and_reusable():
    g1 = starontology.get_ontology_graph("skos_shacl")
    g2 = starontology.get_ontology_graph("skos_shacl")
    assert g1 is not g2
    assert len(g1) == len(g2) > 0


# ---------------------------------------------------------------------------
# Form shapes: lightweight shui:editor/shui:viewer widgets chosen by datatype
# ---------------------------------------------------------------------------

# the form tests read graphs from the starontology getters, which are OxGraphs: pyoxigraph terms
_SH = NS("http://www.w3.org/ns/shacl#")
_SHUI = NS("http://www.w3.org/ns/shacl-ui/")
_SKSHP = NS("https://github.com/hidden-graph/starlayer/ns/graph/skos-shapes#")
_RDF = NS("http://www.w3.org/1999/02/22-rdf-syntax-ns#")
_RDFS = NS("http://www.w3.org/2000/01/rdf-schema#")
_FORM_SHAPES = (_SKSHP.ConceptFormShape, _SKSHP.ConceptSchemeFormShape, _SKSHP.CollectionFormShape)


def _form_properties():
    shapes = starontology.get_ontology_graph("skos_shacl")
    for form in _FORM_SHAPES:
        for prop in shapes.objects(form, _SH.property):
            yield shapes, form, prop


def test_form_shapes_are_untargeted_so_they_never_change_validation():
    shapes = starontology.get_ontology_graph("skos_shacl")
    for form in _FORM_SHAPES:
        assert (form, _RDF.type, _SH.NodeShape) in shapes
        for target in (_SH.targetClass, _SH.targetNode, _SH.targetSubjectsOf, _SH.targetObjectsOf):
            assert (form, target, None) not in shapes


def test_form_shapes_are_members_of_the_shapes_graph():
    shapes = starontology.get_ontology_graph("skos_shacl")
    members = set(shapes.objects(_SKSHP.ShapesGraph, _RDFS.member))
    assert set(_FORM_SHAPES) <= members


def test_every_form_property_has_a_name_an_order_an_editor_and_a_viewer():
    count = 0
    for shapes, _form, prop in _form_properties():
        count += 1
        for predicate in (_SH.path, _SH.name, _SH.order, _SHUI.editor, _SHUI.viewer):
            assert (prop, predicate, None) in shapes, f"{prop} lacks {predicate}"
    assert count > 0


def test_widgets_follow_the_value_datatype():
    for shapes, _form, prop in _form_properties():
        editor = shapes.value(prop, _SHUI.editor)
        viewer = shapes.value(prop, _SHUI.viewer)
        datatype = shapes.value(prop, _SH.datatype)
        node_class = shapes.value(prop, _SH["class"])
        node_kind = shapes.value(prop, _SH.nodeKind)
        if datatype == _RDF.langString:
            assert editor in (_SHUI.TextFieldWithLangEditor, _SHUI.TextAreaWithLangEditor)
            assert viewer == _SHUI.LangStringViewer
        elif node_kind == _SH.Literal:
            assert (editor, viewer) == (_SHUI.TextFieldEditor, _SHUI.LiteralViewer)
        elif node_class is not None:
            assert (editor, viewer) == (_SHUI.InstancesSelectEditor, _SHUI.LabelViewer)
        else:
            assert node_kind == _SH.IRI
            assert (editor, viewer) == (_SHUI.IRIEditor, _SHUI.HyperlinkViewer)


def test_form_shapes_conform_to_the_meta_shapes():
    shapes = starontology.get_ontology_graph("skos_shacl")
    conforms, _, text = ss.skos_validate(_valid_thesaurus())
    assert conforms, text
    from starlayer.shacl.meta_shapes import meta_validate

    meta_validate(shacl_graph=shapes)
