from starlayer.graph import StarDataset
from starlayer.graph.entailment import ENTAILMENT
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import StarShacl
from tests.support.terms import Namespace, lit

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


def _dataset_with_named_graph(data: str) -> "StarDataset":
    ds = StarDataset(default_union=False)  # StarDataset is a union by default; the old class was not
    ds.graph(EX.g1).parse(data=data, format="turtle")
    return ds


class TestStarDatasetDefaultUnion:
    def test_default_union_false_reads_the_data_graph_as_its_default_graph_only(self) -> None:
        # A dataset given as the DATA graph is one graph, the way the dataset says (default_union): with False that is its default graph, which is
        # empty here (the data sits in a named graph), so ex:bob is not seen. A dataset given as the SHAPES graph is still its union (the shapes sit
        # in a named graph here and are read).
        data = _dataset_with_named_graph(_PERSON_DATA)
        shapes = _dataset_with_named_graph(_PERSON_SHAPE)

        result = StarShacl(source=shapes, meta_shacl=False).validate(
            data_graph=data
        )

        assert result.conforms is True
        union = StarDataset(store=data.store, default_union=True)  # the same store, read as the union
        seen = StarShacl(source=shapes, meta_shacl=False).validate(data_graph=union)
        assert seen.conforms is False and "ex:bob" in seen.report_text

    def test_default_union_true_sees_named_graph_content(self) -> None:
        data = StarDataset(default_union=True)
        data.graph(EX.g1).parse(data=_PERSON_DATA, format="turtle")

        shapes = StarDataset(default_union=True)
        shapes.graph(EX.g1).parse(data=_PERSON_SHAPE, format="turtle")

        result = StarShacl(source=shapes, meta_shacl=False).validate(
            data_graph=data
        )

        assert result.conforms is False
        assert "ex:bob" in result.report_text

    def test_data_in_default_graph_validates_without_default_union(self) -> None:
        data = StarDataset(default_union=False)
        data.add((EX.alice, EX.age, lit(30)))
        data.add((EX.alice, EX.age, lit(31)))  # extra unrelated triple

        shapes = StarDataset(default_union=False)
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

        result = StarShacl(source=shapes, meta_shacl=False).validate(
            data_graph=data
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
        ont = StarDataset(default_union=False)
        ont.graph(EX.ctx1).parse(
            data="""
                @prefix ex: <http://example.org/> .
                @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
                ex:Dog rdfs:subClassOf ex:Animal .
            """,
            format="turtle",
        )

        data = StarDataset()
        data.default_graph.parse(
            data="@prefix ex: <http://example.org/> .\nex:rex a ex:Dog .",
            format="turtle",
        )

        shapes = StarDataset()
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

        result = StarShacl(source=shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=ont), meta_shacl=False).validate(
            data_graph=data,
        )

        # ex:rex only conforms to ex:Dog explicitly - it's only a target of
        # AnimalShape (targetClass ex:Animal) at all if rdfs:subClassOf
        # inference saw the ont_graph's subclass triple, which lives only in
        # a named context. If the ont_graph Dataset's default_union hadn't
        # been auto-forced, that triple would be invisible and this would
        # trivially conform (ex:rex never targeted).
        assert result.conforms is False
        assert "ex:rex" in result.report_text

