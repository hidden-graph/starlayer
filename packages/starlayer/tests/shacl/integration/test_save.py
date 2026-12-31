"""``StarForm.save()`` and ``changes()``: the front end edits the data of a form, StarLayer checks the change and writes it (guide 05.07.3.4)."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarDataset, StarGraph
from starlayer.shacl import SaveResult, build_form
from starlayer.shacl.engine.pending import PendingView, stored_form
from starlayer.shacl.engine.terms import NS

EX = NS("http://example.org/")
XSD = NS("http://www.w3.org/2001/XMLSchema#")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix shui: <http://www.w3.org/ns/shacl-ui/> . "
    "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n"
)


def g(turtle: str) -> StarGraph:
    return StarGraph().parse(data=PFX + turtle, format="turtle")


SHAPES = """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:PName, ex:PEmail, ex:PNick .
ex:PName sh:path ex:name ; sh:name "Name" ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 .
ex:PEmail sh:path ex:email ; sh:name "Email" ; sh:datatype xsd:string ; sh:pattern "^[^@]+@[^@]+$" .
ex:PNick sh:path ex:nick ; sh:name "Nick" ; sh:datatype xsd:string ; sh:maxLength 6 .
"""
DATA = 'ex:ada a ex:Person ; ex:name "Ada Lovelace" ; ex:email "ada@example.com" ; ex:nick "ada" .'


def person(data: StarGraph | None = None, shapes: str = SHAPES, **options):
    data = data if data is not None else g(DATA)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(shapes), data_graph=data, **options)
    form.load_data(EX.ada)
    return form, data


def values_of(data: StarGraph, predicate) -> list[str]:
    return sorted(t[2].value for t in data.triples((None, predicate, None)))


def test_changes_lists_the_triples_to_delete_and_insert_and_writes_nothing():
    form, data = person()
    form.data.field("ex:email").replace_value("ada@example.com", "ada@lovelace.example.com")
    result = form.changes()
    assert isinstance(result, SaveResult) and not result.saved and result.ok
    assert result.deleted == ((EX.ada, EX.email, ox.Literal("ada@example.com")),)
    assert result.inserted == ((EX.ada, EX.email, ox.Literal("ada@lovelace.example.com")),)
    assert values_of(data, EX.email) == ["ada@example.com"]  # nothing was written


def test_save_writes_the_change_and_the_data_then_counts_as_unchanged():
    form, data = person()
    form.data.field("ex:email").replace_value("ada@example.com", "ada@lovelace.example.com")
    result = form.save()
    assert result.saved and result.ok and result.report.conforms
    assert values_of(data, EX.email) == ["ada@lovelace.example.com"]
    again = form.save()
    assert again.saved and again.deleted == () and again.inserted == ()  # no change to make, and nothing is written
    assert [v.term.value for v in form.data.field("ex:email").values] == ["ada@lovelace.example.com"]  # the data shows what was saved


def test_a_value_may_be_added_set_replaced_and_removed_from_python_values():
    form, data = person()
    nick = form.data.field("ex:nick")
    nick.add_value("lady")
    nick.add_value("lady")  # not added twice
    assert [v.term.value for v in nick.values] == ["ada", "lady"]
    nick.remove_value("ada")
    assert form.save().saved and values_of(data, EX.nick) == ["lady"]
    nick.set_values(["a", "b"])
    nick.replace_value("a", "c")
    assert form.save().saved and values_of(data, EX.nick) == ["b", "c"]


def test_a_change_that_adds_a_violation_is_refused_with_the_report_and_nothing_is_written_unless_the_check_is_none():
    form, data = person()
    form.data.field("ex:email").replace_value("ada@example.com", "not an email")
    form.data.field("ex:nick").add_value("far too long")
    refused = form.save()
    assert not refused.saved and not refused.ok and not refused.report.conforms
    assert values_of(data, EX.email) == ["ada@example.com"] and values_of(data, EX.nick) == ["ada"]
    assert form.changes().ok is False
    forced = form.save(check="none")
    assert forced.saved and forced.report is None and values_of(data, EX.email) == ["not an email"]


def test_only_the_violations_a_change_adds_refuse_it_so_a_node_that_is_already_invalid_can_be_repaired_a_step_at_a_time():
    form, data = person(g('ex:ada a ex:Person ; ex:name "Ada" ; ex:email "bad one" ; ex:nick "much too long" .'))
    form.data.field("ex:nick").set_values(["ada"])  # repairs the nick; the email is still invalid
    step = form.save()
    assert step.saved and step.ok and not step.report.conforms  # the node is not valid yet, and the change did not make it worse
    assert values_of(data, EX.nick) == ["ada"]
    form.data.field("ex:email").set_values(["also bad"])  # a different violation in place of the old one: the old one is gone, this one is the same kind and value-different, so it is new
    assert not form.save().saved
    form.data.field("ex:email").set_values(["ada@example.com"])
    assert form.save().report.conforms


def test_a_triple_to_delete_that_has_gone_is_a_conflict_and_nothing_is_written():
    form, data = person()
    form.data.field("ex:email").replace_value("ada@example.com", "new@example.com")
    form.data.field("ex:nick").add_value("lady")
    data.remove((EX.ada, EX.email, ox.Literal("ada@example.com")))  # someone else removed it since the form loaded
    with pytest.raises(ExecutionError) as caught:
        form.save()
    assert caught.value.kind == "conflict"
    assert values_of(data, EX.nick) == ["ada"] and values_of(data, EX.email) == []  # the insert was not made either


def test_a_field_or_value_that_cannot_be_edited_cannot_be_changed():
    shapes = SHAPES + "ex:PEmail shui:readOnly true . "
    form, data = person(shapes=shapes)
    with pytest.raises(ValueError, match="cannot be edited"):
        form.data.field("ex:email").add_value("x@y")
    viewer, _ = person(role="viewer")
    with pytest.raises(ValueError, match="cannot be edited"):
        viewer.data.field("ex:nick").add_value("x")
    inferred = person(None)[0]
    assert inferred.save().saved  # nothing changed


def test_a_value_that_only_a_read_only_graph_holds_cannot_be_removed_and_a_new_value_goes_to_the_write_graph():
    ds = StarDataset()
    ds.graph(EX.own.value).parse(data=PFX + 'ex:ada a ex:Person ; ex:name "Ada" ; ex:nick "mine" .', format="turtle")
    ds.graph(EX.hr.value).parse(data=PFX + 'ex:ada ex:nick "from hr" .', format="turtle")
    shapes = SHAPES + "ex:Config a shui:Configuration ; shui:readOnlyGraph ( ex:hr ) . "
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(shapes), data_graph=ds, write_graph=EX.own.value)
    form.load_data(EX.ada)
    nick = form.data.field("ex:nick")
    assert {v.term.value: v.editable for v in nick.values} == {"mine": True, "from hr": False}
    with pytest.raises(ValueError, match="cannot be changed"):
        nick.remove_value("from hr")
    nick.add_value("new")
    nick.remove_value("mine")
    assert form.save().saved
    own = sorted(t[2].value for t in ds.graph(EX.own.value).triples((None, EX.nick, None)))
    assert own == ["new"] and [t[2].value for t in ds.graph(EX.hr.value).triples((None, EX.nick, None))] == ["from hr"]


def test_a_failure_while_writing_puts_back_what_was_done(monkeypatch):
    form, data = person()
    form.data.field("ex:email").replace_value("ada@example.com", "new@example.com")
    real_add = StarGraph.add

    calls = []

    def broken(self, triple):
        calls.append(triple)
        if len(calls) == 1:
            raise RuntimeError("disk full")  # the first insert fails; putting back the delete works
        return real_add(self, triple)

    monkeypatch.setattr(StarGraph, "add", broken)
    with pytest.raises(RuntimeError, match="disk full"):
        form.save()
    monkeypatch.setattr(StarGraph, "add", real_add)
    assert values_of(data, EX.email) == ["ada@example.com"]  # the delete was undone


NESTED = """
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property ex:PName, ex:PAddress .
ex:PName sh:path ex:name ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 .
ex:PAddress sh:path ex:address ; sh:node ex:AddressShape ; shui:editor shui:DetailsEditor .
ex:AddressShape a sh:NodeShape ; sh:property [ sh:path ex:city ; sh:datatype xsd:string ; sh:minCount 1 ] , [ sh:path ex:street ; sh:datatype xsd:string ] .
"""
NDATA = 'ex:ada a ex:Person ; ex:name "Ada" ; ex:address ex:home , [ ex:city "London" ; ex:street "1 Way" ] . ex:home ex:city "Paris" ; ex:street "2 Rue" .'


def test_the_nested_forms_of_a_node_are_saved_with_it():
    form, data = person(g(NDATA), NESTED)
    home = next(v.form_data for v in form.data.field("ex:address").values if v.term == EX.home)
    home.field("ex:city").set_values(["Lyon"])
    form.data.field("ex:name").set_values(["Ada L"])
    result = form.save()
    assert result.saved and {t[0] for t in result.inserted} == {EX.ada, EX.home}
    assert values_of(data, EX.city) == ["London", "Lyon"] and values_of(data, EX.name) == ["Ada L"]


def test_removing_a_blank_node_value_takes_its_contents_with_it_and_removing_an_iri_value_takes_only_the_link():
    form, data = person(g(NDATA), NESTED)
    address = form.data.field("ex:address")
    blank = next(v for v in address.values if isinstance(v.term, ox.BlankNode))
    address.remove_value(blank)
    assert form.save().saved
    assert values_of(data, EX.city) == ["Paris"] and "1 Way" not in values_of(data, EX.street)
    address.remove_value(EX.home)
    assert form.save().saved
    assert values_of(data, EX.city) == ["Paris"]  # the resource itself is still there: only ex:ada ex:address ex:home went
    assert (EX.ada, EX.address, EX.home) not in data


def test_an_inverse_path_edit_writes_the_triple_the_other_way_round():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path [ sh:inversePath ex:knows ] ; sh:nodeKind sh:IRI ."
    data = g("ex:ada ex:name 'Ada' . ex:bob ex:knows ex:ada .")
    form = build_form(node_shape=EX.S, shacl_graph=g(shapes), data_graph=data)
    form.load_data(EX.ada)
    form.data.field("[ sh:inversePath ex:knows ]").add_value(EX.cy)
    assert form.save().saved and (EX.cy, EX.knows, EX.ada) in data


def test_the_whole_graph_check_finds_what_the_node_check_cannot_a_change_that_breaks_another_node():
    shapes = """
    ex:DeptShape a sh:NodeShape ; sh:targetClass ex:Dept ; sh:property [ sh:path [ sh:inversePath ex:memberOf ] ; sh:minCount 1 ] .
    ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:memberOf ; sh:nodeKind sh:IRI ] .
    """
    data = g("ex:sales a ex:Dept . ex:ada a ex:Person ; ex:memberOf ex:sales .")
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(shapes), data_graph=data)
    form.load_data(EX.ada)
    form.data.field("ex:memberOf").set_values([])
    assert form.changes(check="node").ok  # Ada herself is fine
    graph_level = form.changes(check="graph")
    assert not graph_level.ok and not graph_level.report.conforms  # the department lost its last member
    assert not form.save(check="graph").saved and (EX.ada, EX.memberOf, EX.sales) in data
    assert form.save(check="node").saved and (EX.ada, EX.memberOf, EX.sales) not in data


def test_the_check_sees_a_literal_as_the_store_would_hold_it():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:level ; sh:in ( 1 2 ) ."
    data = g("ex:a ex:x 1 .")
    form = build_form(node_shape=EX.S, shacl_graph=g(shapes), data_graph=data)
    form.load_data(EX.a)
    form.data.field("ex:level").add_value(ox.Literal("+2", datatype=XSD.integer))  # stored as "2"
    result = form.save()
    assert result.saved and values_of(data, EX.level) == ["2"]


def test_the_front_end_may_hand_back_the_json_of_the_data():
    form, data = person()
    edited = json.loads(form.data.to_json())
    fields = {f["path"]: f for f in edited["fields"]}
    fields["ex:email"]["values"][0]["value"] = "ada@lovelace.example.com"
    fields["ex:nick"]["values"].append({"value": "lady"})
    result = form.save(json.dumps(edited))
    assert result.saved and values_of(data, EX.email) == ["ada@lovelace.example.com"] and values_of(data, EX.nick) == ["ada", "lady"]
    with pytest.raises(ValueError, match="names a field"):
        form.save({"fields": [{"path": "ex:nowhere", "values": []}]})


def test_python_values_become_terms_of_the_datatype_the_field_asks_for():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:A, ex:B, ex:C . ex:A sh:path ex:age ; sh:datatype xsd:integer . ex:B sh:path ex:friend ; sh:class ex:P . ex:C sh:path ex:flag ; sh:datatype xsd:boolean ."
    form = build_form(node_shape=EX.S, shacl_graph=g(shapes), data_graph=g("ex:a ex:age 1 . ex:bob a ex:P ."))
    form.load_data(EX.a)
    assert form.data.field("ex:age").add_value("42").term == ox.Literal("42", datatype=XSD.integer)  # text, for a field of integers
    assert form.data.field("ex:age").add_value(7).term == ox.Literal("7", datatype=XSD.integer)
    assert form.data.field("ex:flag").add_value(True).term == ox.Literal("true", datatype=XSD.boolean)
    assert form.data.field("ex:friend").add_value("ex:bob").term == EX.bob  # a field of nodes: text is a node, a prefixed name is expanded


def test_a_bad_call_is_a_value_error():
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=g(DATA))
    with pytest.raises(ValueError, match="no data"):
        form.save()
    form.load_data(EX.ada)
    with pytest.raises(ValueError, match="check must be"):
        form.save(check="everything")


def test_the_pending_view_is_the_base_without_the_deleted_triples_and_with_the_inserted_ones():
    base = g("ex:a ex:p 1 , 2 . ex:b ex:p 3 .")
    view = PendingView(base, [(EX.a, EX.p, ox.Literal("9", datatype=XSD.integer))], [(EX.a, EX.p, ox.Literal("1", datatype=XSD.integer))])
    assert sorted(o.value for o in view.objects(EX.a, EX.p)) == ["2", "9"] and sorted(o.value for o in view.objects(EX.b, EX.p)) == ["3"]
    assert (EX.a, EX.p, ox.Literal("9", datatype=XSD.integer)) in view and (EX.a, EX.p, ox.Literal("1", datatype=XSD.integer)) not in view
    assert (EX.a, EX.p, None) in view and (EX.z, None, None) not in view
    assert len(list(base.triples((EX.a, EX.p, None)))) == 2  # the base is as it was
    assert len(view.materialised()) == 3 and view.sparql_query("SELECT ?o WHERE { ?s <http://example.org/p> ?o }").rows
    assert stored_form(ox.Literal("+1", datatype=XSD.integer)) == ox.Literal("1", datatype=XSD.integer)


def test_a_blank_node_can_be_the_focus_node_of_a_form_and_its_values_are_saved():
    shapes = "ex:S a sh:NodeShape ; sh:property ex:P . ex:P sh:path ex:name ; sh:datatype xsd:string ; sh:minCount 1 ; sh:maxCount 1 ."
    data = g('_:b ex:name "before" .')
    blank = next(iter(data.triples((None, EX.name, None))))[0]
    form = build_form(node_shape=EX.S, shacl_graph=g(shapes), data_graph=data)
    form.load_data(blank)
    form.data.field("ex:name").set_values(["after"])
    assert form.changes().deleted == ((blank, EX.name, ox.Literal("before")),)
    assert form.save().saved and values_of(data, EX.name) == ["after"]


def test_a_dataset_with_two_editable_graphs_takes_a_deleted_triple_out_of_each_graph_that_holds_it():
    ds = StarDataset()
    for name in ("a", "b"):
        ds.graph(EX[name].value).parse(data=PFX + 'ex:ada a ex:Person ; ex:name "Ada" ; ex:nick "shared" .', format="turtle")
    ds.graph(EX.b.value).parse(data=PFX + 'ex:ada ex:nick "only b" .', format="turtle")
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=ds, write_graph=EX.a.value)
    form.load_data(EX.ada)
    nick = form.data.field("ex:nick")
    nick.remove_value("shared")
    nick.remove_value("only b")
    nick.add_value("new")
    assert form.save().saved
    held = {name: sorted(t[2].value for t in ds.graph(EX[name].value).triples((None, EX.nick, None))) for name in ("a", "b")}
    assert held == {"a": ["new"], "b": []}  # gone from both graphs that had them; the new one is in the write graph only


def test_an_inferred_value_cannot_be_removed_and_is_not_part_of_what_a_save_compares():
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=g(DATA), inferred_graph=g('ex:ada ex:nick "inferred" .'))
    form.load_data(EX.ada)
    nick = form.data.field("ex:nick")
    assert {v.term.value: (v.source, v.editable) for v in nick.values} == {"ada": ("stored", True), "inferred": ("inferred", False)}
    with pytest.raises(ValueError, match="cannot be changed"):
        nick.remove_value("inferred")
    nick.set_values(["ada", "new"])  # the inferred value is left as it is
    assert [v.term.value for v in nick.values] == ["ada", "new", "inferred"]
    result = form.save()
    assert result.saved and [t[2].value for t in result.inserted] == ["new"] and result.deleted == ()


def test_json_from_the_front_end_makes_nodes_for_a_field_of_nodes_and_tagged_literals_when_it_says_a_language():
    shapes = (
        "ex:S a sh:NodeShape ; sh:property ex:F, ex:B . ex:F sh:path ex:friend ; sh:class ex:P ; sh:nodeKind sh:IRI . "
        "ex:B sh:path ex:bio ; sh:datatype rdf:langString ."
    )
    data = g('ex:ada ex:friend ex:bob ; ex:bio "Hello"@en . ex:bob a ex:P . ex:cy a ex:P .')
    form = build_form(node_shape=EX.S, shacl_graph=g(shapes), data_graph=data)
    form.load_data(EX.ada)
    edited = json.loads(form.data.to_json())
    fields = {f["path"]: f for f in edited["fields"]}
    fields["ex:friend"]["values"].append({"value": "ex:cy"})
    fields["ex:bio"]["values"].append({"value": "Bonjour", "language": "fr"})
    assert form.save(edited).saved
    assert (EX.ada, EX.friend, EX.cy) in data and (EX.ada, EX.bio, ox.Literal("Bonjour", language="fr")) in data


def test_a_sparql_constraint_is_checked_on_the_changed_node_and_refuses_a_change_that_breaks_it():
    shapes = (
        SHAPES.replace("ex:PersonShape a sh:NodeShape ;", "ex:PersonShape a sh:NodeShape ; sh:sparql [ sh:message 'no two people share an email' ; sh:select "
                       "'SELECT $this ?value WHERE { $this <http://example.org/email> ?value . ?other <http://example.org/email> ?value . FILTER (?other != $this) }' ] ;")
    )
    data = g(DATA + ' ex:bob a ex:Person ; ex:name "Bob" ; ex:email "bob@example.com" .')
    form, _ = person(data, shapes)
    form.data.field("ex:email").set_values(["bob@example.com"])  # Bob's address
    refused = form.save()
    assert not refused.saved and any("share an email" in str(m) for r in refused.report.results for m in r.messages)
    form.data.field("ex:email").set_values(["ada@new.example.com"])
    assert form.save().saved


def test_checking_a_change_does_not_scan_the_graph_so_it_stays_fast_on_a_larger_one():
    import time

    rows = "".join(f'ex:p{i} a ex:Person ; ex:name "Person {i}" ; ex:email "p{i}@example.com" .\n' for i in range(5000))
    data = g(rows)
    form = build_form(node_shape=EX.PersonShape, shacl_graph=g(SHAPES), data_graph=data)
    form.load_data(EX.p5)
    form.data.field("ex:email").replace_value("p5@example.com", "five@example.com")
    started = time.perf_counter()
    result = form.save()
    assert result.saved and time.perf_counter() - started < 5.0  # about 0.04 s for 60,000 triples on a laptop; the bound is for a slow machine


def test_a_save_result_is_its_flags_triples_and_report_as_dict_and_json():
    form, _ = person()
    form.data.field("ex:email").replace_value("ada@example.com", "ada@lovelace.example.com")
    result = form.changes()
    whole = result.to_dict()
    assert whole["saved"] is False and whole["ok"] is True and whole["check"] == "node"
    assert whole["deleted"] == [["http://example.org/ada", "http://example.org/email", {"value": "ada@example.com"}]]
    assert whole["report"]["conforms"] is True
    assert json.loads(result.to_json())["inserted"] == [["ex:ada", "ex:email", "ada@lovelace.example.com"]]
    assert json.loads(result.to_json(typed=True, iris="full")) == whole
    assert form.changes(check="none").to_dict()["report"] is None


# --- the check reads the stored data plus the inferred triples the form was built with

ANIMAL_SHAPES = """
ex:OwnerShape a sh:NodeShape ; sh:targetClass ex:Owner ; sh:property ex:OPet .
ex:OPet sh:path ex:pet ; sh:name "Pet" ; sh:class ex:Animal .
"""
ANIMAL_DATA = "ex:ann a ex:Owner . ex:rex ex:barks true . ex:barks rdfs:domain ex:Animal . ex:rock a ex:Rock ."


def owner(shapes=ANIMAL_SHAPES, data=ANIMAL_DATA, **options):
    store = g(data)
    form = build_form(node_shape=EX.OwnerShape, shacl_graph=g(shapes), data_graph=store, **options)
    form.load_data(EX.ann)
    return form, store


def test_a_value_valid_only_through_entailment_is_saved_and_written_as_a_stored_triple():
    from starlayer.graph.entailment import ENTAILMENT

    form, data = owner(entailment=ENTAILMENT.RDFS)
    form.data.field("ex:pet").add_value(EX.rex)
    result = form.save()
    assert result.saved and result.ok
    assert list(data.triples((EX.ann, EX.pet, EX.rex)))  # written to the data graph
    assert not list(data.triples((EX.rex, ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), EX.Animal)))  # nothing inferred is written


def test_without_entailment_the_same_value_is_refused_as_before():
    form, data = owner()
    form.data.field("ex:pet").add_value(EX.rex)
    result = form.save()
    assert not result.saved and not result.ok
    assert not list(data.triples((EX.ann, EX.pet, None)))


def test_a_value_that_fails_even_with_the_inferred_triples_is_refused():
    from starlayer.graph.entailment import ENTAILMENT

    form, data = owner(entailment=ENTAILMENT.RDFS)
    form.data.field("ex:pet").add_value(EX.rock)
    assert not form.save().saved
    assert not list(data.triples((EX.ann, EX.pet, None)))


RULE_SHAPES = ANIMAL_SHAPES.replace("ex:Animal", "ex:Person") + """
ex:Infer a sh:NodeShape ; sh:targetClass ex:Emp ; sh:rule [ a sh:TripleRule ; sh:predicate rdf:type ; sh:object ex:Person ] .
"""
RULE_DATA = "ex:ann a ex:Owner . ex:bob a ex:Emp ."


def test_a_value_valid_only_through_a_rule_is_saved_when_rules_are_on_and_refused_when_off():
    form, data = owner(RULE_SHAPES, RULE_DATA, rules=True)
    form.data.field("ex:pet").add_value(EX.bob)
    assert form.save().saved
    assert list(data.triples((EX.ann, EX.pet, EX.bob)))
    assert not list(data.triples((EX.bob, ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type"), EX.Person)))
    form, data = owner(RULE_SHAPES, RULE_DATA, rules=False)
    form.data.field("ex:pet").add_value(EX.bob)
    assert not form.save().saved


def test_saving_a_value_that_is_only_inferred_writes_it_as_a_stored_triple():
    form, data = person(inferred_graph=g('ex:ada ex:nick "inf" .'))
    nick = form.data.field("ex:nick")
    nick.add_value("inf")  # the value exists only inferred: it is added as a stored one
    result = form.save()
    assert result.saved and [t[2].value for t in result.inserted] == ["inf"]
    assert "inf" in values_of(data, EX.nick)
