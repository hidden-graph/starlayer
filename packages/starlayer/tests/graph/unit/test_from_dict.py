"""``from_dict`` and ``from_json``: the readable counterpart of ``to_dict`` / ``to_json`` for the configuration objects. A setting that is not plain data is given back as a keyword."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest

from starlayer.errors import FormatError
from starlayer.graph import StarDataset, StarEntailment, StarGraph, StarLoader, StarPrefixSet
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRules
from starlayer.starontology import local_loader
from tests.support.loaders import FakeLoader

RDFS = "http://www.w3.org/ns/entailment/RDFS"
XSD_INT = ox.NamedNode("http://www.w3.org/2001/XMLSchema#integer")
G = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . ex:S a sh:NodeShape ; sh:targetClass ex:C ."
RULES = "PREFIX ex: <http://e/> RULE { ?s a ex:D } WHERE { ?s a ex:C }"


def shapes():
    return StarGraph().parse(data=G, format="turtle")


def double(x):
    return x


def roundtrips(x, cls=None, **objects):
    """``from_dict(x.to_dict())`` and ``from_json(x.to_json())`` both give an object equal to ``x``; returns the first."""
    cls = cls or type(x)
    by_dict = cls.from_dict(x.to_dict(), **objects)
    by_json = cls.from_json(x.to_json(), **objects)
    assert by_dict == x and by_json == x and by_dict is not x
    return by_dict


# ---- the plain objects ---------------------------------------------------------------------------------------------------------

def test_a_prefix_set_round_trips():
    assert roundtrips(StarPrefixSet()) == StarPrefixSet()
    roundtrips(StarPrefixSet({"ex": "http://e/", "": "http://d/"}))


def test_a_loader_round_trips_with_every_setting():
    roundtrips(StarLoader())
    roundtrips(StarLoader(allow=["http://x/"], timeout=None, max_bytes=10, max_depth=2, base={"http://x/": "/data"}, formats={"ttl": "turtle"}))


def test_a_loader_subclass_is_given_back_not_guessed():
    with pytest.raises(FormatError) as caught:
        StarLoader.from_dict(local_loader.to_dict())
    assert caught.value.kind == "settings" and caught.value.context == "type"
    assert type(local_loader).from_dict(local_loader.to_dict()) == local_loader


def test_an_entailment_round_trips_with_every_plain_setting():
    roundtrips(StarEntailment())
    roundtrips(StarEntailment([RDFS, "http://www.w3.org/ns/entailment/RDF"], timeout=None, follow_imports=False))
    roundtrips(StarEntailment(RDFS, imports_loader=StarLoader(timeout=3), follow_imports=True))


def test_an_entailment_with_an_ontology_graph_needs_it_as_a_keyword():
    ontology = StarGraph()
    e = StarEntailment(RDFS, ont_graph=ontology)
    with pytest.raises(FormatError, match="ont_graph") as caught:
        StarEntailment.from_dict(e.to_dict())
    assert caught.value.kind == "settings" and caught.value.context == "ont_graph" and "ont_graph=" in str(caught.value)
    assert roundtrips(e, ont_graph=ontology).ont_graph is ontology


def test_an_entailment_with_another_loader_needs_it_as_a_keyword():
    loader = FakeLoader(double)
    e = StarEntailment(RDFS, imports_loader=loader)
    with pytest.raises(FormatError, match="imports_loader"):
        StarEntailment.from_dict(e.to_dict())
    assert StarEntailment.from_dict(e.to_dict(), imports_loader=loader) == e


# ---- a query and a rule set ----------------------------------------------------------------------------------------------------

def test_a_default_query_round_trips():
    roundtrips(StarQuery("SELECT * WHERE { ?s ?p ?o }"))
    roundtrips(StarQuery("INSERT DATA { <http://e/a> <http://e/p> 1 }"))


def test_a_query_with_every_plain_setting_round_trips():
    q = StarQuery("SELECT * WHERE { ?s a ex:C }", base="http://e/", prefixes={"ex": "http://e/"}, entailment=RDFS,
                  initBindings={"s": ox.NamedNode("http://e/a"), "n": ox.Literal("5", datatype=XSD_INT), "l": ox.Literal("x", language="en"), "t": ox.Literal("plain")})
    again = roundtrips(q)
    assert again.initBindings == q.initBindings
    assert StarQuery.from_json(q.to_json()).initBindings["n"] == ox.Literal("5", datatype=XSD_INT)  # the datatype survives to_json


def test_a_query_with_an_entailment_object_reads_it_with_the_entailment_from_dict():
    q = StarQuery("SELECT * WHERE { ?s ?p ?o }", entailment=StarEntailment(RDFS, timeout=2, imports_loader=StarLoader(timeout=3)))
    again = roundtrips(q)
    assert again.entailment == q.entailment and again.entailment is not q.entailment


def test_a_query_with_an_ontology_graph_or_functions_needs_them_as_keywords():
    q = StarQuery("SELECT * WHERE { ?s ?p ?o }", entailment=StarEntailment(RDFS, ont_graph=StarGraph()), custom_functions={"http://e/f": double})
    with pytest.raises(FormatError, match="ont_graph") as caught:
        StarQuery.from_dict(q.to_dict())
    assert caught.value.kind == "settings" and "entailment=" in str(caught.value)
    with pytest.raises(FormatError, match="custom_functions=") as caught:
        StarQuery.from_dict({**q.to_dict(), "entailment": None})
    assert caught.value.context == "custom_functions"
    again = StarQuery.from_dict(q.to_dict(), entailment=q.entailment, custom_functions={"http://e/f": double})
    assert again == q


def test_a_query_with_an_aggregate_needs_it_as_a_keyword():
    class Agg:  # noqa: D106
        pass

    q = StarQuery("SELECT (<http://e/agg>(?o) AS ?x) WHERE { ?s ?p ?o }", custom_aggregate_functions={"http://e/agg": Agg})
    with pytest.raises(FormatError, match="custom_aggregate_functions="):
        StarQuery.from_dict(q.to_dict())
    assert StarQuery.from_dict(q.to_dict(), custom_aggregate_functions={"http://e/agg": Agg}) == q


def test_a_rule_set_round_trips():
    roundtrips(StarRules(RULES))
    roundtrips(StarRules(RULES, base="http://e/", prefixes={"x": "http://x/"}, entailment=RDFS, imports_loader=StarLoader(timeout=3), follow_imports=False))
    roundtrips(StarRules(RULES, entailment=StarEntailment(RDFS, timeout=4)))


def test_a_rule_set_with_another_loader_or_an_ontology_graph_needs_the_objects():
    loader = FakeLoader(double)
    r = StarRules(RULES, imports_loader=loader)
    with pytest.raises(FormatError, match="imports_loader="):
        StarRules.from_dict(r.to_dict())
    assert StarRules.from_dict(r.to_dict(), imports_loader=loader) == r
    held = StarEntailment(RDFS, ont_graph=StarGraph())
    with pytest.raises(FormatError, match="entailment="):
        StarRules.from_dict(StarRules(RULES, entailment=held).to_dict())
    assert StarRules.from_dict(StarRules(RULES, entailment=held).to_dict(), entailment=held).entailment is held


# ---- the processor -------------------------------------------------------------------------------------------------------------

def test_a_processor_round_trips_by_its_description_and_its_shapes_graph():
    s = shapes()
    p = StarShacl(s, abort_on_first=True, entailment=RDFS, imports_loader=StarLoader(timeout=3), follow_imports=False, max_triples=None, languages=["en"],
                  data_graph_iri=ox.NamedNode("http://e/d"), read_only_graphs=[ox.NamedNode("http://e/g")], implemented=[ox.NamedNode("http://e/w")],
                  label_preference=[ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#label")], rule_set=ox.NamedNode("http://e/rs"), max_candidates=7, suggestions=True)
    for again in (StarShacl.from_dict(p.to_dict(), source=s), StarShacl.from_json(p.to_json(), source=s)):
        assert again.to_dict() == p.to_dict() and again == p and again.source is not None


def test_a_default_processor_round_trips_and_a_dict_with_no_shapes_graph_is_refused():
    s = shapes()
    assert StarShacl.from_dict(StarShacl(s).to_dict(), source=s).to_dict() == StarShacl(s).to_dict()
    assert StarShacl.from_dict(StarShacl(s).to_dict(), source=s) == StarShacl(s)
    assert StarShacl.from_json(StarShacl(s).to_json(), source=s) == StarShacl(s)
    for data in (StarShacl(s).to_dict(), {}, {"graphs": {"source": None, "scoring_graph": None}}):
        with pytest.raises(FormatError, match="source=") as caught:
            StarShacl.from_dict(data)
        assert caught.value.kind == "settings" and caught.value.context == "source"
    with pytest.raises(TypeError, match="source"):
        StarShacl.from_dict(StarShacl(s).to_dict(), source=None)


def test_a_processor_with_graphs_needs_them_as_keywords():
    s, scores = shapes(), StarGraph()
    p = StarShacl(s, scoring_graph=scores)
    with pytest.raises(FormatError, match="source=") as caught:
        StarShacl.from_dict(p.to_dict())
    assert caught.value.kind == "settings" and caught.value.context == "source"
    with pytest.raises(FormatError, match="scoring_graph="):
        StarShacl.from_dict(p.to_dict(), source=s)
    assert StarShacl.from_dict(p.to_dict(), source=s, scoring_graph=scores) == p


def test_a_processor_with_object_options_needs_them_as_keywords():
    extra = StarGraph()
    s = shapes()
    p = StarShacl(s, meta_shapes_extra=[extra], specification_graph=StarGraph(), write_graph=StarGraph())
    for name in ("meta_shapes_extra", "specification_graph", "write_graph"):
        data = {**StarShacl(s).to_dict(), name: p.to_dict()[name]}
        with pytest.raises(FormatError, match=f"{name}="):
            StarShacl.from_dict(data, source=s)
    again = StarShacl.from_dict(p.to_dict(), source=s, meta_shapes_extra=[extra], specification_graph=p.specification_graph, write_graph=p.write_graph)
    assert again.meta_shapes_extra == (extra,)


def test_a_processor_with_a_nested_entailment_object_or_another_loader():
    held = StarEntailment(RDFS, ont_graph=StarGraph())
    s = shapes()
    p = StarShacl(s, entailment=held, imports_loader=FakeLoader(double))
    with pytest.raises(FormatError, match="imports_loader="):
        StarShacl.from_dict(p.to_dict(), source=s, entailment=held)
    with pytest.raises(FormatError, match="entailment="):
        StarShacl.from_dict(p.to_dict(), source=s, imports_loader=p.imports_loader)
    assert StarShacl.from_dict(p.to_dict(), source=s, entailment=held, imports_loader=p.imports_loader) == p


# ---- the three error cases, for every class ------------------------------------------------------------------------------------

CLASSES = [(StarEntailment, StarEntailment()), (StarQuery, StarQuery("ASK {}")), (StarRules, StarRules(RULES)), (StarShacl, StarShacl(shapes())), (StarLoader, StarLoader())]


@pytest.mark.parametrize("cls,obj", CLASSES, ids=lambda x: getattr(x, "__name__", ""))
def test_an_unknown_key_is_a_settings_format_error(cls, obj):
    with pytest.raises(FormatError, match="no_such_key") as caught:
        cls.from_dict({**obj.to_dict(), "no_such_key": 1})
    assert caught.value.kind == "settings" and caught.value.context == "no_such_key"


@pytest.mark.parametrize("cls,obj", CLASSES, ids=lambda x: getattr(x, "__name__", ""))
def test_an_unknown_keyword_and_a_dict_of_the_wrong_type_are_type_errors(cls, obj):
    with pytest.raises(TypeError, match="no_such_setting"):
        cls.from_dict(obj.to_dict(), no_such_setting=1) if cls is not StarLoader else cls.from_dict(obj.to_dict(), no_such_setting=1)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        cls.from_dict([1, 2])


def test_a_value_of_the_wrong_type_is_the_constructors_type_error():
    with pytest.raises(TypeError):
        StarShacl.from_dict({**StarShacl(shapes()).to_dict(), "abort_on_first": "yes"}, source=shapes())
    with pytest.raises(TypeError):
        StarRules.from_dict({**StarRules(RULES).to_dict(), "follow_imports": "yes"})
    with pytest.raises(TypeError):
        StarLoader.from_dict({**StarLoader().to_dict(), "allow": "http://x/"})
    with pytest.raises(ValueError):  # the constructor says so for a namespace that is not an IRI
        StarPrefixSet.from_dict({"ex": 5})


def test_json_text_that_is_not_json_is_a_settings_format_error():
    for cls in (StarPrefixSet, StarLoader, StarEntailment, StarQuery, StarRules, StarShacl):
        with pytest.raises(FormatError) as caught:
            cls.from_json("{not json")
        assert caught.value.kind == "settings"
    with pytest.raises(TypeError):
        StarQuery.from_json(5)


def test_a_dict_with_no_text_is_a_settings_format_error():
    for cls in (StarQuery, StarRules):
        with pytest.raises(FormatError, match="source"):
            cls.from_dict({})


def test_to_json_writes_whole_iris_so_from_json_reads_it():
    q = StarQuery("SELECT * WHERE { ?s ?p ?o }", initBindings={"s": ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")})
    assert json.loads(q.to_json())["initBindings"]["s"] == "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    p = StarShacl(shapes(), implemented=[ox.NamedNode("http://www.w3.org/ns/shacl-ui#TextFieldEditor")])
    assert json.loads(p.to_json())["implemented"] == ["http://www.w3.org/ns/shacl-ui#TextFieldEditor"]


def test_a_graph_or_dataset_has_no_from_dict():
    for cls in (StarGraph, StarDataset):
        assert not hasattr(cls, "from_dict") and not hasattr(cls, "from_json")
        assert hasattr(cls(), "to_dict")  # a description of the object, never the triples
