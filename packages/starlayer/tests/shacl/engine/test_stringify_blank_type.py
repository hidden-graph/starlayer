"""``stringify_node`` writes a blank node's ``rdf:type`` as Turtle's ``a``, first, also in a graph that binds no ``rdf:`` prefix."""

from __future__ import annotations

import pyoxigraph as ox
from starlayer.graph import StarGraph
from starlayer.shacl.engine.text import stringify_node


def test_a_typed_blank_node_reads_as_turtle_writes_it() -> None:
    graph = StarGraph()
    graph.parse(
        data=(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            'ex:S sh:sparql [ a sh:SPARQLConstraint ; sh:message "late" ] .'
        ),
        format="turtle",
    )
    blank = next(o for _s, _p, o in graph if isinstance(o, ox.BlankNode))
    text = stringify_node(graph, blank)
    assert text == '[ a sh:SPARQLConstraint ; sh:message "late" ]', text
