"""``StarForm.search()``: the nodes that could be added as a value of a field, a page at a time (guide 05.07.2.13.1)."""

from __future__ import annotations

import json

import pytest
from starlayer.graph import StarGraph
from starlayer.shacl import SearchResult, build_form
from starlayer.shacl import search as search_module
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> . "
    "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
    "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
)


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


NAMES = ["Abbott Analytics", "Acme Corporation Ltd", "Aldridge and Sons", "Alpine Logistics", "Apex Biotech", "Bayside Logistics", "Northern Logistics Ltd"]
SHAPES = """
ex:OrderShape a sh:NodeShape ; sh:property ex:OrderCustomer .
ex:OrderCustomer sh:path ex:customer ; sh:name "Customer" ; sh:maxCount 1 ; sh:nodeKind sh:IRI ; sh:class ex:Customer .
"""


def customers(extra: int = 0) -> str:
    rows = "".join(f'ex:c{i} a ex:Customer ; rdfs:label "{n}" .\n' for i, n in enumerate(NAMES))
    rows += "".join(f'ex:x{i} a ex:Customer ; rdfs:label "Customer {i:04d}" .\n' for i in range(extra))
    return rows + "ex:order1 a ex:Order .\nex:other a ex:Supplier ; rdfs:label \"Not a customer\" .\n"


def order_form(shapes: str = SHAPES, data: str | None = None, extra: int = 0, **options):
    form = build_form(node_shape=EX.OrderShape, shapes_graph=g(shapes), data_graph=g(data if data is not None else customers(extra)), **options)
    form.load_data(EX.order1)
    return form


def labels(result: SearchResult) -> list[str]:
    return [v.label.value for v in result.values]


def test_the_candidates_of_a_class_field_are_its_instances_in_label_order_with_a_page_and_a_total():
    result = order_form().search("ex:customer")
    assert labels(result) == sorted(NAMES, key=str.casefold)
    assert (result.more, result.offset, result.limit, result.total, result.too_many) == (False, 0, 100, 7, False)
    assert [v.term for v in result.values][:2] == [EX.c0, EX.c1]  # the nodes, not only their labels


def test_pages_come_from_one_ordered_list_and_the_last_page_says_there_is_no_more():
    form = order_form(extra=60)  # 67 customers
    first = form.search("ex:customer", limit=20)
    second = form.search("ex:customer", limit=20, offset=20)
    last = form.search("ex:customer", limit=20, offset=60)
    assert (first.more, second.more, last.more) == (True, True, False)
    assert (len(first.values), len(last.values), first.total) == (20, 7, 67)
    ordered = [v.label.value for v in (*first.values, *second.values)]
    assert ordered == sorted(ordered, key=str.casefold) and len(set(ordered)) == 40  # no node twice, a page starts where the last ended


def test_the_search_text_keeps_the_nodes_whose_label_contains_it_in_any_case_and_anywhere():
    form = order_form()
    assert labels(form.search("ex:customer", "logi")) == ["Alpine Logistics", "Bayside Logistics", "Northern Logistics Ltd"]
    assert labels(form.search("ex:customer", "LOGISTICS")) == labels(form.search("ex:customer", "logistics"))
    assert labels(form.search("ex:customer", "ine ")) == ["Alpine Logistics"]  # anywhere in the label
    assert form.search("ex:customer", "zzz").total == 0 and form.search("ex:customer", "zzz").values == ()


def test_a_blank_node_is_never_a_candidate_and_a_node_that_is_not_an_instance_is_left_out():
    result = order_form(data=customers() + "_:b a ex:Customer ; rdfs:label 'Anonymous' .").search("ex:customer")
    assert "Anonymous" not in labels(result) and "Not a customer" not in labels(result) and result.total == 7


def test_more_than_max_candidates_after_the_text_is_too_many_with_no_values():
    form = order_form(extra=60)
    over = form.search("ex:customer", max_candidates=50)
    assert over.too_many and over.values == () and over.total is None and not over.more
    assert not form.search("ex:customer", "logi", max_candidates=50).too_many  # the text narrows first
    small = order_form(extra=60, max_candidates=10)
    assert small.max_candidates == 10 and small.search("ex:customer").too_many
    assert not small.search("ex:customer", max_candidates=100).too_many  # a call replaces the form's
    assert order_form().max_candidates == 10000


def test_the_default_limit_is_a_hundred():
    assert order_form(extra=150).search("ex:customer").limit == 100 and len(order_form(extra=150).search("ex:customer").values) == 100


def test_without_a_class_or_list_every_literal_of_the_datatype_is_a_candidate_and_a_constraint_that_reads_the_node_is_tried():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:code ; sh:datatype xsd:string ; sh:pattern '^[A-Z]{3}$' ."
    form = build_form(node_shape=EX.S, shapes_graph=g(shapes), data_graph=g('ex:a ex:code "ABC", "xyz", "QRS" . ex:b ex:age 5 . ex:b ex:name "Bob" .'))
    form.load_data(EX.a)
    found = form.search("ex:code")
    assert sorted(v.term.value for v in found.values) == ["ABC", "QRS"]  # strings that match the pattern; the integer is not a string, "Bob" and "xyz" fail it


def test_sh_in_names_the_starting_list_and_the_other_constraints_of_the_path_narrow_it():
    shapes = (
        "ex:S a sh:NodeShape ; sh:property ex:A, ex:B . ex:A sh:path ex:level ; sh:in ( ex:low ex:mid ex:high ) . "
        "ex:B sh:path ex:level ; sh:class ex:Level ."
    )
    form = build_form(node_shape=EX.S, shapes_graph=g(shapes), data_graph=g("ex:low a ex:Level . ex:mid a ex:Level . ex:high a ex:Other . ex:x a ex:Level ."))
    form.load_data(EX.x)
    assert sorted(v.term for v in form.search("ex:level").values) == [EX.low, EX.mid]  # in the list AND an ex:Level, the shapes of one path all hold


def test_the_slow_constraints_are_not_run_when_the_starting_list_and_the_quick_tests_settle_everything(monkeypatch):
    from starlayer.shacl import _adapter

    calls = []
    real = _adapter.check_value
    monkeypatch.setattr(_adapter, "check_value", lambda **kw: calls.append(1) or real(**kw))
    form = order_form()
    form.search("ex:customer")
    assert calls == []  # a class and a node kind: nothing left to try
    slow = order_form(SHAPES.replace("sh:class ex:Customer", "sh:class ex:Customer ; sh:pattern '^http'"))
    slow.search("ex:customer")
    assert len(calls) == 7  # a pattern is a constraint to try on each node of the list


def test_the_checked_list_is_kept_so_the_pages_of_one_search_build_it_once_and_fresh_builds_it_again(monkeypatch):
    built = []
    real = search_module._candidates
    monkeypatch.setattr(search_module, "_candidates", lambda *a, **k: built.append(1) or real(*a, **k))
    form = order_form(extra=60)
    form.search("ex:customer", limit=20)
    form.search("ex:customer", limit=20, offset=20)
    form.search("ex:customer", limit=20, offset=40)
    assert built == [1]  # one list, three pages
    form.search("ex:customer", "logi")
    assert built == [1, 1]  # another text is another list
    form.search("ex:customer", limit=20, fresh=True)
    assert built == [1, 1, 1]


def test_the_kept_list_is_dropped_when_another_node_is_loaded_on_refresh_and_when_the_data_changes(monkeypatch):
    built = []
    real = search_module._candidates
    monkeypatch.setattr(search_module, "_candidates", lambda *a, **k: built.append(1) or real(*a, **k))
    data = g(customers())
    form = build_form(node_shape=EX.OrderShape, shapes_graph=g(SHAPES), data_graph=data)
    form.load_data(EX.order1)
    form.search("ex:customer")
    form.search("ex:customer")
    assert built == [1]
    form.load_data(EX.order1)
    form.search("ex:customer")
    assert len(built) == 2  # loading a node drops the lists
    form.refresh()
    form.search("ex:customer")
    assert len(built) == 3
    data.add((EX.c9, NS("http://www.w3.org/1999/02/22-rdf-syntax-ns#").type, EX.Customer))
    form.search("ex:customer")
    assert len(built) == 4  # a write to the store through the library makes the kept list stale


def test_a_longer_list_is_kept_longer():
    cache = search_module.SearchCache
    assert cache.lifetime(0) == 10 and cache.lifetime(5000) > cache.lifetime(50) and cache.lifetime(10**7) == 600


MESSAGES = (
    "ex:M a sh:NodeShape ; sh:property ex:B . ex:B sh:path ex:body ; sh:name 'Message' ; sh:datatype rdf:langString . "
    'ex:inbox ex:body "Bonjour à tous."@fr , "Hello everyone."@en , "Merci beaucoup."@fr .'
)


def _messages(**options):
    form = build_form(node_shape=EX.M, shapes_graph=g(MESSAGES), data_graph=g(MESSAGES), **options)
    form.load_data(EX.inbox)
    return form


def test_language_limits_the_literals_to_a_tag_to_none_or_to_every_language():
    form = _messages()
    assert [(v.label.value, v.language) for v in form.search("ex:body").values] == [("Hello everyone.", "en")]  # no language given: the form's languages decide
    assert [(v.label.value, v.language) for v in form.search("ex:body", language="fr").values] == [("Bonjour à tous.", "fr"), ("Merci beaucoup.", "fr")]
    assert labels(form.search("ex:body", language="*")) == ["Bonjour à tous.", "Hello everyone.", "Merci beaucoup."]
    assert form.search("ex:body", language="").values == ()  # every message has a language tag
    assert labels(_messages(languages="fr").search("ex:body")) == ["Bonjour à tous.", "Merci beaucoup."]  # the form's languages: French first


def test_an_iri_is_never_dropped_by_the_language_and_a_literal_carries_its_tag_in_the_json():
    form = _messages()
    record = json.loads(form.search("ex:body", language="fr").to_json())
    assert record["values"][0] == {"value": "Bonjour à tous.", "label": "Bonjour à tous.", "language": "fr"}
    assert set(record) == {"values", "more", "offset", "limit", "total"}  # too_many and too_short are there only when true
    assert order_form().search("ex:customer", language="fr").total == 7


def test_the_json_of_a_result_is_the_guide_s_and_says_too_many_when_it_is():
    form = order_form(extra=60)
    record = json.loads(form.search("ex:customer", "logi").to_json())
    assert record["values"][0] == {"value": "ex:c3", "label": "Alpine Logistics"} and (record["more"], record["total"]) == (False, 3)
    assert json.loads(form.search("ex:customer", max_candidates=5).to_json())["too_many"] is True


PROJECT = """
ex:ProjectShape a sh:NodeShape ; sh:property ex:ProjectTeam, ex:ProjectTask .
ex:ProjectTeam sh:path ex:teamMember ; sh:name "Team" ; sh:class ex:Employee .
ex:ProjectTask sh:path ex:task ; sh:name "Tasks" ; sh:node ex:TaskShape ; shui:editor shui:DetailsEditor .
ex:TaskShape a sh:NodeShape ; sh:property ex:TaskTeam .
ex:TaskTeam sh:path ex:teamMember ; sh:name "Assigned to" ; sh:class ex:Employee ; sh:in ( ex:ada ex:grace ) .
ex:apollo a ex:Project ; ex:teamMember ex:ada , ex:grace ; ex:task ex:design . ex:design a ex:Task .
ex:ada a ex:Employee ; rdfs:label "Ada Lovelace" . ex:alan a ex:Employee ; rdfs:label "Alan Turing" . ex:grace a ex:Employee ; rdfs:label "Grace Hopper" .
"""


def test_the_same_path_in_a_nested_form_has_its_own_candidates_and_the_names_may_be_prefixed():
    form = build_form(node_shape=EX.ProjectShape, shapes_graph=g(PROJECT), data_graph=g(PROJECT))
    form.load_data("ex:apollo")
    assert labels(form.search("ex:teamMember")) == ["Ada Lovelace", "Alan Turing", "Grace Hopper"]  # the project's own field: any employee
    nested = form.search("ex:teamMember", nested_form="ex:TaskShape", nested_node="ex:design")
    assert labels(nested) == ["Ada Lovelace", "Grace Hopper"]  # the nested field: the members its shape allows
    assert labels(form.search("ex:teamMember", nested_form=EX.TaskShape, nested_node=EX.design)) == labels(nested)  # terms work too


def test_a_search_with_no_node_loaded_still_lists_the_candidates():
    form = build_form(node_shape=EX.OrderShape, shapes_graph=g(SHAPES), data_graph=g(customers()))
    assert form.data is None and form.search("ex:customer").total == 7


def test_a_bad_call_is_a_value_error_that_says_what_is_wrong():
    form = order_form()
    with pytest.raises(ValueError, match="not a field of the form"):
        form.search("ex:nowhere")
    with pytest.raises(ValueError, match="nested form"):
        form.search("ex:customer", nested_form="ex:NoSuchShape")
    for bad, name in (({"limit": 0}, "limit"), ({"limit": True}, "limit"), ({"offset": -1}, "offset"), ({"max_candidates": 0}, "max_candidates"), ({"language": 3}, "language"), ({"fresh": 1}, "fresh")):
        with pytest.raises(ValueError, match=name):
            form.search("ex:customer", **bad)
    with pytest.raises(ValueError, match="search must be text"):
        form.search("ex:customer", 5)
    with pytest.raises(ValueError, match="needs a data graph"):
        build_form(node_shape=EX.OrderShape, shapes_graph=g(SHAPES)).search("ex:customer")
    with pytest.raises(ValueError, match="max_candidates"):
        build_form(node_shape=EX.OrderShape, shapes_graph=g(SHAPES), max_candidates=0)


# --- shui:searchQuery (guide 05.07.2.13.2) -------------------------------------------------------------------------------


def loaded(shapes: str, data: str, node, shape, **options):
    form = build_form(node_shape=shape, shapes_graph=g(shapes), data_graph=g(data), **options)
    form.load_data(node)
    return form


REVIEWER = """
ex:DocumentShape a sh:NodeShape ; sh:property ex:R .
ex:ActiveEmployeeShape a sh:NodeShape ; sh:property [ sh:path ex:status ; sh:hasValue ex:active ] .
ex:R sh:path ex:reviewer ; sh:name "Reviewer" ; sh:class ex:Employee ; sh:node ex:ActiveEmployeeShape ; shui:searchQuery \"\"\"
    SELECT ?reviewer WHERE {
        { SELECT ?reviewer (COUNT(DISTINCT ?doc) AS ?reviews) WHERE { ?doc ex:reviewer ?reviewer . FILTER (?doc != $this) } GROUP BY ?reviewer }
        FILTER (?reviews > 2)
        ?reviewer rdfs:label ?label . FILTER (CONTAINS(LCASE(?label), LCASE($searchTerm)))
    }\"\"\" .
"""
REVIEWS = """
ex:ada a ex:Employee ; rdfs:label "Ada Lovelace" ; ex:status ex:active . ex:alan a ex:Employee ; rdfs:label "Alan Turing" ; ex:status ex:retired .
ex:grace a ex:Employee ; rdfs:label "Grace Hopper" ; ex:status ex:active .
ex:spec1 a ex:Document . ex:spec2 a ex:Document ; ex:reviewer ex:ada , ex:alan , ex:grace .
ex:spec3 a ex:Document ; ex:reviewer ex:ada , ex:alan . ex:spec4 a ex:Document ; ex:reviewer ex:ada , ex:alan .
"""


def test_a_search_query_names_the_nodes_and_the_constraints_of_the_shape_still_have_to_hold():
    form = loaded(REVIEWER, REVIEWS, "ex:spec1", "ex:DocumentShape")
    assert labels(form.search("ex:reviewer")) == ["Ada Lovelace"]  # grace has one prior review; alan has three but is retired, so sh:node drops him
    assert labels(form.search("ex:reviewer", "ada")) == ["Ada Lovelace"] and form.search("ex:reviewer", "grace").values == ()


def test_this_is_the_focus_node_and_the_search_text_is_a_bound_value_that_cannot_change_the_query():
    shapes = (
        "ex:PS a sh:NodeShape ; sh:property ex:R . ex:R sh:path ex:buddy ; sh:class ex:Person ; shui:searchQuery \"\"\""
        "SELECT ?member WHERE { $this ex:memberOf ?team . ?member ex:memberOf ?team ; ex:name ?name . FILTER (?member != $this) "
        "FILTER (CONTAINS(LCASE(?name), LCASE($searchTerm))) }\"\"\" ."
    )
    data = (
        'ex:ada a ex:Person ; ex:name "Ada Lovelace" ; ex:memberOf ex:analytics . ex:grace a ex:Person ; ex:name "Grace Hopper" ; ex:memberOf ex:analytics . '
        'ex:alan a ex:Person ; ex:name "Alan Turing" ; ex:memberOf ex:analytics . ex:linus a ex:Person ; ex:name "Linus Torvalds" ; ex:memberOf ex:kernel .'
    )
    form = loaded(shapes, data, EX.ada, EX.PS)
    assert sorted(v.term for v in form.search("ex:buddy").values) == [EX.alan, EX.grace]  # her team, not herself, not the other team
    assert [v.term for v in form.search("ex:buddy", "gra").values] == [EX.grace]
    assert form.search("ex:buddy", '"} UNION { ?member ?p ?o . FILTER ("').values == ()  # the text is a value, not part of the query


def test_a_search_query_that_does_not_use_the_search_text_is_filtered_by_label_afterwards():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:pick ; shui:searchQuery 'SELECT ?x WHERE { ?x a ex:Thing }' ."
    form = loaded(shapes, 'ex:a a ex:Thing ; rdfs:label "Apple" . ex:b a ex:Thing ; rdfs:label "Banana" .', EX.a, EX.S)
    assert labels(form.search("ex:pick")) == ["Apple", "Banana"] and labels(form.search("ex:pick", "nan")) == ["Banana"]


def test_the_queries_of_several_shapes_of_one_path_are_united_and_every_shape_still_has_its_constraints():
    shapes = (
        "ex:S a sh:NodeShape ; sh:property ex:P1, ex:P2 . "
        "ex:P1 sh:path ex:pick ; sh:nodeKind sh:IRI ; shui:searchQuery 'SELECT ?x WHERE { ?x a ex:Red }' . "
        "ex:P2 sh:path ex:pick ; shui:searchQuery 'SELECT ?x WHERE { ?x a ex:Blue }' ."
    )
    form = loaded(shapes, 'ex:r a ex:Red ; rdfs:label "Rose" . ex:b a ex:Blue ; rdfs:label "Sky" . ex:g a ex:Green ; rdfs:label "Leaf" .', EX.r, EX.S)
    assert labels(form.search("ex:pick")) == ["Rose", "Sky"]


def test_the_rows_of_a_query_are_distinct_never_blank_nodes_and_in_label_order_whatever_its_order_by():
    shapes = (
        "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:pick ; "
        "shui:searchQuery 'SELECT ?x WHERE { { ?x a ex:T } UNION { ?x a ex:T } UNION { ?x ex:link ?y } } ORDER BY DESC(?x)' ."
    )
    data = 'ex:b a ex:T ; rdfs:label "Beta" . ex:a a ex:T ; rdfs:label "Alpha" . _:anon ex:link ex:z .'
    found = loaded(shapes, data, EX.a, EX.S).search("ex:pick")
    assert labels(found) == ["Alpha", "Beta"] and found.total == 2


def test_the_prefixes_of_the_shapes_graph_are_there_for_a_query_and_a_prefix_it_declares_itself_wins():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:pick ; shui:searchQuery 'PREFIX ex: <http://other.example/> SELECT ?x WHERE { ?x a ex:T }' ."
    form = loaded(shapes, "ex:a a ex:T . <http://other.example/q> a <http://other.example/T> .", EX.a, EX.S)
    assert [v.term.value for v in form.search("ex:pick").values] == ["http://other.example/q"]


def test_a_query_that_returns_far_more_rows_than_max_candidates_is_too_many():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:pick ; shui:searchQuery 'SELECT ?x WHERE { ?x a ex:T }' ."
    form = loaded(shapes, "".join(f"ex:t{i} a ex:T . " for i in range(60)), EX.t0, EX.S)
    assert form.search("ex:pick", max_candidates=5).too_many  # 60 rows, more than ten times 5
    assert form.search("ex:pick", max_candidates=50).too_many  # a list that is read in full and then counted
    assert form.search("ex:pick", max_candidates=60).total == 60


def test_a_query_the_engine_cannot_run_is_an_execution_error_of_kind_query_naming_the_field_and_is_not_kept():
    from starlayer.errors import ExecutionError

    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:pick ; shui:searchQuery 'SELECT ?x WHERE { ?x ' ."
    form = loaded(shapes, "ex:a a ex:T .", EX.a, EX.S)
    for _ in range(2):  # the failure is not cached: it happens again
        with pytest.raises(ExecutionError) as caught:
            form.search("ex:pick")
        assert caught.value.kind == "query" and "pick" in caught.value.context


def test_a_search_that_reads_a_remote_endpoint_is_not_sent_for_text_of_fewer_than_three_characters():
    shapes = (
        "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:country ; sh:nodeKind sh:IRI ; "
        "shui:searchQuery 'SELECT ?c WHERE { SERVICE <http://127.0.0.1:9/sparql> { ?c ?p ?o . FILTER (CONTAINS(STR(?c), $searchTerm)) } }' ."
    )
    form = loaded(shapes, "ex:a ex:x 1 .", EX.a, EX.S)
    for short in ("", "n", "ni", "  "):
        result = form.search("ex:country", short)
        assert result.too_short and result.values == () and result.total is None and not result.too_many
    assert json.loads(form.search("ex:country", "ni").to_json())["too_short"] is True
    from starlayer.errors import ExecutionError

    with pytest.raises(ExecutionError) as caught:  # long enough: the request is sent, and nothing answers on that port
        form.search("ex:country", "nig")
    assert caught.value.kind == "query"


def test_a_remote_call_that_takes_too_long_fails_as_a_query_error_and_a_remote_list_is_kept_longer(monkeypatch):
    import socket

    from starlayer.errors import ExecutionError

    silent = socket.socket()
    silent.bind(("127.0.0.1", 0))
    silent.listen(1)  # accepts the connection and never answers
    try:
        shapes = (
            "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:country ; "
            f"shui:searchQuery 'SELECT ?c WHERE {{ SERVICE <http://127.0.0.1:{silent.getsockname()[1]}/sparql> {{ ?c ?p ?o }} }}' ."
        )
        form = loaded(shapes, "ex:a ex:x 1 .", EX.a, EX.S)
        monkeypatch.setattr(search_module, "REMOTE_TIME_LIMIT", 0.3)
        with pytest.raises(ExecutionError, match="took longer"):
            form.search("ex:country", "abc")
    finally:
        silent.close()
    life = search_module.SearchCache.lifetime
    assert life(100, remote=True) > life(100) and life(10**7, remote=True) == 3600


def test_a_nested_field_whose_sh_in_is_a_node_expression_offers_the_nodes_the_expression_names():
    shapes = PROJECT.replace(
        "sh:in ( ex:ada ex:grace ) .",
        "sh:in [ <http://www.w3.org/ns/shacl-node-expr#pathValues> ( [ sh:inversePath ex:task ] ex:teamMember ) ] .",
    )  # the guide's example: from the task back to its project, then to the project's team
    form = build_form(node_shape=EX.ProjectShape, shapes_graph=g(shapes), data_graph=g(shapes))
    form.load_data("ex:apollo")
    assert labels(form.search("ex:teamMember", nested_form="ex:TaskShape", nested_node="ex:design")) == ["Ada Lovelace", "Grace Hopper"]
    assert labels(form.search("ex:teamMember")) == ["Ada Lovelace", "Alan Turing", "Grace Hopper"]


FRIEND_SHAPES = "ex:PersonShape a sh:NodeShape ; sh:property [ sh:path ex:friend ; sh:class ex:Person ; sh:disjoint ex:enemy ] ."


def friend_data(n: int) -> str:
    return "ex:alice a ex:Person ; ex:enemy ex:p0 .\n" + "".join(f'ex:p{i} a ex:Person ; rdfs:label "P {i:04d}" .\n' for i in range(n))


def test_search_on_a_loaded_node_tries_only_the_pages_asked_for_and_never_offers_a_refused_node(monkeypatch):
    from starlayer.shacl import _adapter

    form = build_form(node_shape=EX.PersonShape, shapes_graph=g(FRIEND_SHAPES), data_graph=g(friend_data(200)))
    form.load_data(EX.alice)
    tried = []
    real = _adapter.check_value
    monkeypatch.setattr(_adapter, "check_value", lambda **kw: (tried.append(kw["value"]), real(**kw))[1])
    first = form.search("ex:friend", limit=10)
    assert EX.p0 not in [v.term for v in first.values] and [v.term for v in first.values][0] == EX.alice or len(first.values) == 10
    assert len(first.values) == 10 and first.more and first.total is None and len(tried) <= 12  # the page and the refused node before it, one past the page
    second = form.search("ex:friend", limit=10, offset=10)
    assert not set(v.term for v in first.values) & set(v.term for v in second.values) and EX.p0 not in [v.term for v in second.values]
    assert len(tried) <= 22  # the first page was not tried again
    everything = form.search("ex:friend", limit=500)
    assert everything.total == 200 and not everything.more  # alice and p1..p199 (p0 is refused)
    assert EX.p0 not in [v.term for v in everything.values]


def test_search_with_no_node_loaded_is_not_tried_on_a_node():
    form = build_form(node_shape=EX.PersonShape, shapes_graph=g(FRIEND_SHAPES), data_graph=g(friend_data(20)))
    result = form.search("ex:friend")
    assert result.total == 21 and EX.p0 in [v.term for v in result.values]
