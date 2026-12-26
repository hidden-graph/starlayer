"""The examples ``help()`` shows (``@documented(example=...)``). Each runs as it stands, on its own: ``tests/graph/unit/test_help.py`` runs them."""

_SHAPES = '''from pyoxigraph import NamedNode
from starlayer import StarGraph, StarShacl

shapes = StarGraph()
shapes.parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . ex:S a sh:NodeShape ; sh:targetClass ex:P ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .", format="turtle")
processor = StarShacl(shapes)
'''

CHECK = _SHAPES + '''result = processor.check()   # the shapes graph holds together: imports resolve, the shapes compile; no data is validated
print(result.ok, result.form, result.problems)
'''

FROM_DICT = '''from starlayer import StarQuery

query = StarQuery("SELECT * WHERE { ?s ?p ?o }", entailment="http://www.w3.org/ns/entailment/RDFS")
saved = query.to_json()           # a setting that is plain data is written; a function or a graph is only named
again = StarQuery.from_json(saved)
print(again == query)
'''

VALIDATE = _SHAPES + '''data = StarGraph()
data.parse(data="@prefix ex: <http://e/> . ex:a a ex:P .", format="turtle")
processor.validate(data).conforms   # False: ex:a has no ex:name
'''

SELECT_WIDGETS = _SHAPES + '''processor.select_widgets(node_shape=NamedNode("http://e/S"), role="editor")   # a widget for each property of ex:S
'''

BUILD_FORM = _SHAPES + '''form = processor.build_form(NamedNode("http://e/S"), role="editor")
[field.name for field in form.fields]
'''

INFER = '''from starlayer import StarGraph
from starlayer.graph import ENTAILMENT

g = StarGraph()
g.parse(data="@prefix ex: <http://e/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . ex:A rdfs:subClassOf ex:B . ex:x a ex:A .", format="turtle")
closure = g.infer(ENTAILMENT.RDFS)   # a new graph: g plus what RDFS entails, such as ex:x a ex:B
'''

DATASET_GRAPH = '''from starlayer import StarDataset

ds = StarDataset()
ds.graph("http://e/g").parse(data="<http://e/a> <http://e/p> <http://e/b> .", format="turtle")
ds.graph_names()
'''

ISOMORPHIC = '''from starlayer import StarGraph
from starlayer.graph import isomorphic

a = StarGraph()
a.parse(data="_:x <http://e/p> <http://e/o> .", format="turtle")
b = StarGraph()
b.parse(data="_:y <http://e/p> <http://e/o> .", format="turtle")
isomorphic(a, b)   # True: they differ only in the blank node's label
'''
