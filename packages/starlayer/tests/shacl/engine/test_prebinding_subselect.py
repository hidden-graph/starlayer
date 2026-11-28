"""A pre-bound variable (``$this``) in a query whose WHERE group is a sub-select alone (GitHub issue #214).

``WHERE { SELECT ... }`` has no group to put the ``VALUES`` clause in, so the clause went inside the sub-select, which does not project the variable:
the CONSTRUCT template saw it unbound and the rule inferred nothing. The group is now wrapped, ``{ VALUES ... { SELECT ... } }``, which is what the
same query written with one more pair of braces already did."""

from starlayer.graph import StarLayerGraph
from starlayer.graph.execution.sparql_text import inject_init_bindings
from starlayer.shacl import StarShaclProcessor
from starlayer.shacl.engine.oxigraph_view import inject_everywhere

DATA = "@prefix ex: <http://example.org/> . ex:a ex:p ex:b, ex:c . ex:d ex:p ex:e ."
SUB = "SELECT (COUNT(*) AS ?n) WHERE { $this ex:p ?o }"


def _counts(where: str) -> list[tuple[str, int]]:
    data = StarLayerGraph()
    data.parse(data=DATA, format="turtle")
    shapes = StarLayerGraph()
    shapes.parse(
        data=f"""@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:S a sh:NodeShape ; sh:targetSubjectsOf ex:p ;
          sh:rule [ a sh:SPARQLRule ; sh:construct "PREFIX ex: <http://example.org/> CONSTRUCT {{ $this ex:n ?n }} WHERE {where}" ] .""",
        format="turtle",
    )
    result = StarShaclProcessor(shacl_graph=shapes).apply_rules(data_graph=data)
    return sorted((s.value.rsplit("/", 1)[-1], int(o.value)) for s, _p, o in result.inferred_graph)


def test_a_sub_select_alone_in_the_where_group_gets_the_focus_node() -> None:
    assert _counts("{ " + SUB + " }") == [("a", 2), ("d", 1)]


def test_the_same_query_in_one_more_group_gives_the_same_answer() -> None:
    assert _counts("{ { " + SUB + " } }") == _counts("{ " + SUB + " }")


def test_inject_everywhere_wraps_a_group_that_is_a_sub_select() -> None:
    out = inject_everywhere("CONSTRUCT { $this <x:n> ?n } WHERE { SELECT (COUNT(*) AS ?n) WHERE { $this <x:p> ?o } }", "VALUES (?this) { (<x:a>) }")
    assert "WHERE { VALUES (?this) { (<x:a>) } { SELECT" in out and out.count("{") == out.count("}")


def test_a_sub_select_inside_a_group_is_left_as_it_was() -> None:
    text = "CONSTRUCT { ?s <x:n> ?n } WHERE { ?s <x:p> ?o . { SELECT (COUNT(*) AS ?n) WHERE { ?s <x:p> ?q } } }"
    assert inject_everywhere(text, "VALUES (?s) { (<x:a>) }").count("VALUES") == 2  # the outer group and the sub-select's own group; no wrapper


def test_inject_init_bindings_wraps_a_group_that_is_a_sub_select() -> None:
    out = inject_init_bindings("CONSTRUCT { ?this <x:n> ?n } WHERE { SELECT (COUNT(*) AS ?n) WHERE { ?this <x:p> ?o } }", {"this": "<x:a>"})
    assert "VALUES (?this) { (<x:a>) }  { " in out and out.count("{") == out.count("}")
