from starlayer.graph import StarLayerDataset
from starlayer.graph.entailment import ENTAILMENT
from starlayer.shacl import StarShaclProcessor
from tests.support.terms import Namespace, lit
from starlayer.graph.entailment.star_entailment import StarEntailment

EX = Namespace("http://example.org/")

_PERSON_SHAPE = """
    @prefix ex: <http://example.org/> .
    @prefix sh: <http://www.w3.org/ns/shacl#> .
    @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
    ex:PersonShape a sh:NodeShape ;
      sh:targetClass ex:Person ;
      sh:property [ sh:path ex:age ; sh:minCount 1 ; sh:datatype xsd:integer ] .
"""

_PERSON_DATA = """
    @prefix ex: <http://example.org/> .
    ex:alice a ex:Person ; ex:age 30 .
    ex:bob a ex:Person .
"""


def _dataset_with_named_graph(data: str) -> "StarLayerDataset":
    ds = StarLayerDataset(default_union=False)  # StarLayerDataset is a union by default; the old class was not
    ds.graph(EX.g1).parse(data=data, format="turtle")
    return ds


class TestStarLayerDatasetDefaultUnion:
    def test_default_union_false_still_validates_the_union_of_all_graphs(self) -> None:
        # SHACL validates one data graph, and a dataset is the union of its graphs whatever its own default_union says (as pySHACL
        # does). The data and the shapes sit in a named graph here, the default graph is empty, and ex:bob (missing ex:age) is found.
        data = _dataset_with_named_graph(_PERSON_DATA)
        shapes = _dataset_with_named_graph(_PERSON_SHAPE)

        result = StarShaclProcessor(shacl_graph=shapes).validate(
            data_graph=data, meta_shacl=False
        )

        assert result.conforms is False
        assert "ex:bob" in result.report_text

    def test_default_union_true_sees_named_graph_content(self) -> None:
        data = StarLayerDataset(default_union=True)
        data.graph(EX.g1).parse(data=_PERSON_DATA, format="turtle")

        shapes = StarLayerDataset(default_union=True)
        shapes.graph(EX.g1).parse(data=_PERSON_SHAPE, format="turtle")

        result = StarShaclProcessor(shacl_graph=shapes).validate(
            data_graph=data, meta_shacl=False
        )

        assert result.conforms is False
        assert "ex:bob" in result.report_text

    def test_data_in_default_graph_validates_without_default_union(self) -> None:
        data = StarLayerDataset(default_union=False)
        data.add((EX.alice, EX.age, lit(30)))
        data.add((EX.alice, EX.age, lit(31)))  # extra unrelated triple

        shapes = StarLayerDataset(default_union=False)
        shapes.graph(EX.shapes).parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                ex:AgeShape a sh:NodeShape ;
                  sh:targetSubjectsOf ex:age ;
                  sh:property [ sh:path ex:age ; sh:minCount 1 ] .
            """,
            format="turtle",
        )

        result = StarShaclProcessor(shacl_graph=shapes).validate(
            data_graph=data, meta_shacl=False
        )

        assert result.conforms is True


class TestOntGraphDatasetAutoUnion:
    """pySHACL's own native handling of a raw ``rdflib.Dataset`` passed as
    ``ont_graph`` forces ``default_union = True`` on it before use
    (``pyshacl/validator.py``), regardless of how the caller constructed it -
    unlike ``data_graph``/``shacl_graph``, which respect whatever
    ``default_union`` the caller set. starShacl's own normalization
    (``starlayer.shacl/engine/normalization.py``) mirrors this exactly, so an
    ``ont_graph`` Dataset's named-graph content is never silently invisible
    to inference just because the caller didn't explicitly opt into
    ``default_union=True``.
    """

    def test_ont_graph_named_graph_content_visible_without_explicit_default_union(self) -> None:
        ont = StarLayerDataset(default_union=False)
        ont.graph(EX.ctx1).parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
                ex:Dog rdfs:subClassOf ex:Animal .
            """,
            format="turtle",
        )

        data = StarLayerDataset()
        data.default_graph.parse(
            data="@prefix ex: <http://example.org/> .\nex:rex a ex:Dog .",
            format="turtle",
        )

        shapes = StarLayerDataset()
        shapes.default_graph.parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix sh: <http://www.w3.org/ns/shacl#> .
                ex:AnimalShape a sh:NodeShape ;
                  sh:targetClass ex:Animal ;
                  sh:property [ sh:path ex:name ; sh:minCount 1 ] .
            """,
            format="turtle",
        )

        result = StarShaclProcessor(shacl_graph=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont)).validate(
            data_graph=data,
            meta_shacl=False,
        )

        # ex:rex only conforms to ex:Dog explicitly - it's only a target of
        # AnimalShape (targetClass ex:Animal) at all if rdfs:subClassOf
        # inference saw the ont_graph's subclass triple, which lives only in
        # a named context. If the ont_graph Dataset's default_union hadn't
        # been auto-forced, that triple would be invisible and this would
        # trivially conform (ex:rex never targeted).
        assert result.conforms is False
        assert "ex:rex" in result.report_text

