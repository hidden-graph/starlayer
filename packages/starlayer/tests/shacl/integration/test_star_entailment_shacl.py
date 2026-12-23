"""The SHACL engine and ``StarRuleSet`` take their entailment settings as one ``StarEntailment`` (stage 3 of
``docs/working/star-entailment-object-design-2026-12-16.md``): one object is one kept copy across a processor, a rule set and ``query()``;
a call's object replaces the processor's as a whole; the shapes graph's ``sh:entailment`` is an override for one run that never changes
the user's object; the run records the object's settings under the ``slopt:`` names it always used."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import json

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarEntailment, StarGraph
from starlayer.graph.entailment import cache
from starlayer.shacl import StarShaclProcessor, apply_rules, validate
from starlayer.shacl.engine.report import _OPTION
from starlayer.shacl.validator import ENTAILMENT_SLOPT_NAMES, SLOPT_NAMES
from starlayer.sparql import StarRuleSet

EX = "http://example.org/"
SH_RESULT = ox.NamedNode("http://www.w3.org/ns/shacl#ValidationResult")
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
OWL_RL = ENTAILMENT["OWL-RDF-Based"]
PFX = "@prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
SHAPES = "ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] ."
SEEN = f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:seen true }} WHERE {{ ?x a ex:Person }}"


def g(ttl: str) -> StarGraph:
    graph = StarGraph()
    graph.parse(data=PFX + ttl, format="turtle")
    return graph


def data() -> StarGraph:
    return g("ex:Employee rdfs:subClassOf ex:Person . ex:a a ex:Employee . ex:b a ex:Employee .")


def violations(report) -> int:
    return len(list(report.report_graph.subjects(RDF_TYPE, SH_RESULT)))


@pytest.fixture
def builds(monkeypatch) -> list:
    made: list = []
    real = cache.build_entailed_copy

    def counting(*args, **kwargs):
        made.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(cache, "build_entailed_copy", counting)
    return made


# ---- one object, one copy, whoever asks ------------------------------------------------------------------------------------------


def test_a_processor_a_rule_set_and_query_given_one_object_share_one_copy(builds):
    pytest.importorskip("owlrl")
    mine = StarEntailment(OWL_RL)
    d = data()
    assert violations(StarShaclProcessor(g(SHAPES), entailment=mine).validate(d)) == 2
    assert len(builds) == 1
    assert len(StarRuleSet(SEEN, entailment=mine).apply_rules(d)) == 2  # the rule set found the copy the processor kept
    assert len(list(d.query("SELECT ?x WHERE { ?x a <http://example.org/Person> }", entailment=mine))) == 2
    assert len(builds) == 1
    other = StarEntailment(OWL_RL)  # equal settings, another object: its own copy
    StarRuleSet(SEEN, entailment=other).apply_rules(d)
    assert len(builds) == 2


def test_the_rule_set_builds_first_and_the_processor_finds_the_copy(builds):
    pytest.importorskip("owlrl")
    mine = StarEntailment(OWL_RL)
    d = data()
    StarRuleSet(SEEN, entailment=mine).apply_rules(d)
    assert violations(StarShaclProcessor(g(SHAPES), entailment=mine).validate(d)) == 2
    assert len(builds) == 1


def test_the_bare_regime_is_the_shared_default_for_the_processor_the_rule_set_and_query(builds):
    d = data()
    assert violations(StarShaclProcessor(g(SHAPES), entailment=ENTAILMENT.RDFS).validate(d)) == 2
    assert len(StarRuleSet(SEEN, entailment=[ENTAILMENT.RDFS]).apply_rules(d)) == 2
    assert len(builds) == 1


def test_a_changed_setting_of_the_shared_object_reaches_the_processor_that_holds_it(builds):
    mine = StarEntailment(ENTAILMENT.RDFS)
    p = StarShaclProcessor(g(SHAPES), entailment=mine)
    d = data()
    assert violations(p.validate(d)) == 2
    mine.regimes = None  # the processor keeps a reference, so it sees the change (and the copies were dropped)
    assert p.validate(d).conforms is False  # class targets read rdfs:subClassOf from the data anyway
    assert p.entailment is mine


# ---- a call's object replaces the processor's as a whole -------------------------------------------------------------------------


def test_an_assigned_object_replaces_the_processors_as_a_whole(builds):
    ont = g("ex:Person rdfs:subClassOf ex:Agent .")
    shapes = g("ex:SA a sh:NodeShape ; sh:targetClass ex:Agent ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    p = StarShaclProcessor(shapes, entailment=StarEntailment(OWL_RL, ont_graph=ont))
    d = data()
    pytest.importorskip("owlrl")
    assert violations(p.validate(d)) == 2  # agents through the processor's ontology graph
    p.entailment = OWL_RL
    assert violations(p.validate(d)) == 0  # the assigned object has none: the ontology graph is not borrowed
    p.entailment = StarEntailment(OWL_RL, ont_graph=ont)
    assert violations(p.validate(d)) == 2
    p.entailment = None
    assert violations(p.validate(d)) == 0  # None: no regime and none of the object's settings
    with pytest.raises(TypeError, match="entailment"):
        p.validate(d, entailment=OWL_RL)  # a call brings none


def test_the_shapes_imports_settings_belong_to_the_processor_and_a_call_object_never_carries_them():
    shapes = g(SHAPES + f" <{EX}onto> <http://www.w3.org/2002/07/owl#imports> <{EX}mod> .")
    seen: list = []

    def loader(iri):
        seen.append(iri.value)
        return g(f"<{EX}mod> a <http://www.w3.org/2002/07/owl#Ontology> .")

    p = StarShaclProcessor(shapes, imports_loader=as_test_loader(loader))
    assert p.validate(data()).conforms is not None and seen == [EX + "mod"]
    p.entailment = StarEntailment(ENTAILMENT.RDFS)
    assert p.validate(data()).conforms is not None  # the call's object does not touch the processor's loader
    p.follow_imports = False
    assert p.validate(data()).conforms is not None
    ontology_only = StarShaclProcessor(shapes, entailment=StarEntailment(imports_loader=as_test_loader(loader)))
    with pytest.raises(Exception, match="owl:imports"):
        ontology_only.validate(data())  # the entailment's loader is the ontology's, so the shapes graph's import is unresolved


# ---- sh:entailment is an override for one run -------------------------------------------------------------------------------------


def test_sh_entailment_overrides_for_the_run_only_and_the_users_object_is_untouched(builds):
    declared = g(SHAPES + f" ex:S2 sh:entailment <{ENTAILMENT.RDFS.value}> .")
    mine = StarEntailment(None, cache="no-refresh", follow_imports=False)
    before = dict(mine.to_dict())
    d = data()
    assert violations(validate(d, declared, entailment=mine)) == 2
    assert violations(StarShaclProcessor(declared, entailment=mine).validate(d)) == 2
    assert mine.to_dict() == before and mine.regimes == frozenset()
    result = apply_rules(d, declared, entailment=mine)
    assert result.inferred_graph is not None and mine.regimes == frozenset()
    # validate(), the processor and apply_rules() on the same object and shapes graph found the one copy the override made
    assert len(builds) == 1
    mine.cache = "auto"  # still the user's, still writable (and the copies it kept are dropped)
    assert mine.cache == "auto"


# ---- the configuration record -----------------------------------------------------------------------------------------------------


def _recorded(report) -> dict:
    out: dict = {}
    for _s, p, o in report.report_graph:
        if p.value.startswith(_OPTION):
            out.setdefault(p.value[len(_OPTION):], []).append(o)
    return out


def test_include_used_configuration_records_the_objects_fields_under_the_same_names():
    loader = lambda iri: None  # noqa: E731
    mine = StarEntailment(ENTAILMENT.RDFS, follow_imports=False, imports_loader=as_test_loader(loader))
    recorded = _recorded(StarShaclProcessor(g(SHAPES), entailment=mine, imports_loader=as_test_loader(loader), follow_imports=False).validate(data(), include_used_configuration=True))
    assert ox.NamedNode(ENTAILMENT.RDFS.value) in recorded["entailment"]
    assert recorded["followImports"][0].value == "false" and "shapesGraphLoader" in recorded  # the processor's: the shapes graph's imports
    assert not {"engine", "timeout", "cache"} & set(recorded)  # OWL-Direct only: they do nothing for another regime
    # a bare regime records the same fields as the object that stands for it
    bare = _recorded(StarShaclProcessor(g(SHAPES), entailment=ENTAILMENT.RDFS).validate(data(), include_used_configuration=True))
    default = _recorded(StarShaclProcessor(g(SHAPES), entailment=StarEntailment(ENTAILMENT.RDFS)).validate(data(), include_used_configuration=True))
    assert bare == default


def test_the_owl_direct_fields_are_recorded_from_the_object():
    from starlayer.shacl.engine.api import _owl_direct_options

    assert _owl_direct_options(StarEntailment(ENTAILMENT.RDFS, follow_imports=False)) == {}
    direct = StarEntailment(ENTAILMENT["OWL-Direct"], engine="rustdl", timeout=7, cache="no-refresh")
    assert _owl_direct_options(direct) == {"engine": "rustdl", "timeout": 7, "cache": "no-refresh"}
    declared = StarEntailment(ENTAILMENT.RDFS).with_extra_regimes(ENTAILMENT["OWL-Direct"])  # a regime a shapes graph names counts for the run
    assert set(_owl_direct_options(declared)) == {"engine", "timeout", "cache"}


def test_the_processor_to_dict_nests_the_object_and_the_slopt_names_cover_both_views():
    loader = lambda iri: None  # noqa: E731
    mine = StarEntailment(ENTAILMENT.RDFS, ont_graph=g("ex:A a ex:B ."), imports_loader=as_test_loader(loader), timeout=None, follow_imports=True)
    processor = StarShaclProcessor(g(SHAPES), entailment=mine, meta_shacl=True, subclass_of_in_shapes_graph=True, meta_shapes_extra=[StarGraph()], imports_loader=as_test_loader(loader))
    shown = json.loads(processor.to_json())
    assert shown["entailment"]["regimes"] == [ENTAILMENT.RDFS.value] and shown["entailment"]["ont_graph"] == {"type": "StarGraph", "triples": 1}
    assert shown["entailment"]["follow_imports"] is True and shown["entailment"]["imports_loader"] == "FakeLoader"
    assert not {"engine", "timeout", "cache", "ont_graph"} & set(shown)  # the object's flat keys are gone (``imports_loader`` and ``follow_imports`` are the processor's own)
    assert shown["follow_imports"] is True and shown["imports_loader"] == "FakeLoader"
    assert set(SLOPT_NAMES) <= set(shown)
    assert {"engine", "timeout", "cache", "imports_loader", "follow_imports"} <= set(shown["entailment"])
    assert set(ENTAILMENT_SLOPT_NAMES) <= {"entailment", *shown["entailment"]}
    bare = json.loads(StarShaclProcessor(g(SHAPES), entailment=ENTAILMENT.RDFS).to_json())
    assert set(bare["entailment"]) == set(shown["entailment"])  # a bare regime shows the same shape
    assert json.loads(StarShaclProcessor(g(SHAPES)).to_json())["entailment"]["regimes"] == []


# ---- the processor's entailment attribute -----------------------------------------------------------------------------------------


def test_the_entailment_attribute_is_the_object_and_can_be_assigned():
    p = StarShaclProcessor(g(SHAPES))
    assert p.entailment.regimes == frozenset()
    p.entailment = ENTAILMENT.RDFS
    assert p.entailment.regimes == StarEntailment(ENTAILMENT.RDFS).regimes
    mine = StarEntailment(ENTAILMENT.RDFS)
    p.entailment = mine
    assert p.entailment is mine
    assert violations(p.validate(data())) == 2
    with pytest.raises(Exception, match="not a registered|unsupported|entailment regime"):
        p.entailment = "rdfs"


# --- #224/#225/#226: the ont_graph is part of the base graph for every action; the imports of the data graph only with the graph's own follow_imports --------------------------------------------------------
PFX2 = PFX + "@prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
ONTO = "ex:Cat rdfs:subClassOf ex:Mammal . ex:Mammal ex:hasFeature ex:Hair ."
HAIR = (ox.NamedNode(EX + "myCat"), ox.NamedNode(EX + "hasFeature"), ox.NamedNode(EX + "Hair"))
FEATURE = (ox.NamedNode(EX + "myCat"), ox.NamedNode(EX + "feature"), ox.NamedNode(EX + "Hair"))
FEATURE_RULE = (
    "ex:R a sh:NodeShape ; sh:targetClass ex:Mammal ; sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:hasFeature ; "
    "sh:object [ shnex:pathValues ( rdf:type ex:hasFeature ) ] ] ."
)
SUB_MAMMAL = (ox.NamedNode(EX + "Cat"), ox.NamedNode("http://www.w3.org/2000/01/rdf-schema#subClassOf"), ox.NamedNode(EX + "Mammal"))
FEATURE_VALUES = "ex:V a sh:NodeShape ; sh:targetClass ex:Mammal ; sh:property [ sh:path ex:feature ; sh:values [ shnex:pathValues ( rdf:type ex:hasFeature ) ] ] ."


def g2(ttl: str, **kw) -> StarGraph:
    graph = StarGraph(**kw)
    graph.parse(data=PFX2 + ttl, format="turtle")
    return graph


def onto() -> StarGraph:
    return g2(ONTO)


def cat() -> StarGraph:
    return g2("ex:myCat a ex:Cat .")


def triples_of(graph) -> set:
    return set(graph.triples((None, None, None)))


def subjects_of(graph) -> set:
    return {t[0] for t in triples_of(graph)}


def shacl_rules(ent, shapes=FEATURE_RULE, data_graph=None):
    return StarShaclProcessor(shacl_graph=g2(shapes), entailment=ent).apply_rules(data_graph=data_graph if data_graph is not None else cat()).inferred_graph


def test_a_shacl_rule_reads_the_ont_graph_and_the_result_leaves_it_out():
    inferred = shacl_rules(StarEntailment(ENTAILMENT.RDFS, ont_graph=onto()))
    assert HAIR in triples_of(inferred)
    assert ox.NamedNode(EX + "Cat") not in subjects_of(inferred) and ox.NamedNode(EX + "Mammal") not in subjects_of(inferred)  # no ontology triple comes back
    assert HAIR not in triples_of(shacl_rules(ENTAILMENT.RDFS))


def test_evaluate_reads_the_ont_graph():
    from starlayer.shacl import evaluate

    assert FEATURE in triples_of(evaluate(cat(), g2(FEATURE_VALUES), entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=onto())))
    assert not triples_of(evaluate(cat(), g2(FEATURE_VALUES), entailment=ENTAILMENT.RDFS))


def _form_values(ent):
    from starlayer.shacl import build_form

    shapes = g2("ex:S a sh:NodeShape ; sh:property ex:F . ex:F sh:path ex:feature ; sh:values [ shnex:pathValues ( rdf:type ex:hasFeature ) ] .")
    form = build_form(node_shape=ox.NamedNode(EX + "S"), shapes_graph=shapes, data_graph=cat(), entailment=ent)
    form.load_data(ox.NamedNode(EX + "myCat"))
    return [v.term for v in form.data.field(ox.NamedNode(EX + "feature")).values]


def test_a_form_value_reads_the_ont_graph():
    assert _form_values(StarEntailment(ENTAILMENT.RDFS, ont_graph=onto())) == [ox.NamedNode(EX + "Hair")]
    assert _form_values(ENTAILMENT.RDFS) == []


class _Loader:
    def __init__(self, graph):
        self.graph = graph
        self.calls = []

    def __call__(self, iri):
        self.calls.append(iri)
        return self.graph


IMPORTED = "<http://example.org/lib> a owl:Ontology . ex:Cat rdfs:subClassOf ex:Mammal . ex:Mammal ex:hasFeature ex:Hair . ex:myCat ex:tag 'x' ."


def importing(extra: str = "ex:myCat a ex:Cat .", **kw) -> StarGraph:
    return g2("<http://example.org/data> owl:imports <http://example.org/lib> . " + extra, **kw)


def _base_asks(graph, ent):
    """What a query, a SPARQL rule, a SHACL rule and evaluate read of the imported ontology, as booleans (the imported Mammal feature)."""
    from starlayer.shacl import evaluate

    query = graph.query(f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Hair> }}", entailment=ent).askAnswer
    rules = StarRuleSet(f"RULE {{ ?x <{EX}hasFeature> ?f }} WHERE {{ ?x a ?c . ?c <{EX}hasFeature> ?f }}", entailment=ent)
    sparql_rule = HAIR in triples_of(rules.apply_rules(data_graph=graph))
    shacl_rule = HAIR in triples_of(shacl_rules(ent, data_graph=graph))
    evaluated = FEATURE in triples_of(evaluate(graph, g2(FEATURE_VALUES), entailment=ent))
    return query, sparql_rule, shacl_rule, evaluated


def _followed(graph=None, via=None, flag=True):
    graph = importing() if graph is None else graph
    graph.imports_loader = as_test_loader(via if via is not None else _Loader(g2(IMPORTED)))
    graph.follow_imports = flag
    return graph


def test_the_imports_of_the_data_graph_are_not_read_at_all_by_default_not_even_by_the_reasoner():
    loader = _Loader(g2(IMPORTED))
    graph = importing(imports_loader=as_test_loader(loader))
    ent = StarEntailment(ENTAILMENT.RDFS, imports_loader=as_test_loader(loader))
    assert _base_asks(graph, ent) == (False, False, False, False)
    assert not graph.query(f"ASK {{ <{EX}myCat> a <{EX}Mammal> }}", entailment=ent).askAnswer  # #226: #225's reasoner-only loading is gone
    closed = graph.infer(entailment=ent)
    assert SUB_MAMMAL not in triples_of(closed) and not any(t[1] == ox.NamedNode(EX + "tag") for t in triples_of(closed))
    assert loader.calls == []


@pytest.mark.parametrize("regime", [None, ENTAILMENT.RDFS, ENTAILMENT["OWL-RDF-Based"]])
def test_with_follow_imports_false_nothing_is_read_and_nothing_is_raised_whatever_the_loader(regime):
    pytest.importorskip("owlrl")

    def boom(iri):
        raise OSError("down")

    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Cat ; sh:property [ sh:path ex:tag ; sh:minCount 1 ] .")
    for graph in (importing(), importing(imports_loader=as_test_loader(boom))):  # no loader; a loader that raises
        assert not graph.query(f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Hair> }}", entailment=regime).askAnswer
        assert not validate(graph, shapes, entailment=regime).conforms
        assert graph.infer(entailment=regime or ENTAILMENT.RDFS) is not None
    plain = importing()
    assert StarEntailment(imports_loader=as_test_loader(_Loader(g2(IMPORTED)))).view(plain) is plain  # no regime, no ont_graph, no follow: nothing is read


@pytest.mark.parametrize("regime", [ENTAILMENT.RDFS, None])
def test_follow_imports_on_the_graph_makes_the_imports_base_data_for_every_action(regime):
    ent = StarEntailment(regime)
    graph = _followed()
    asks = _base_asks(graph, ent)
    # with no regime Cat is not entailed to be a Mammal, so only the query, which reads the imported triple itself, answers
    assert asks == ((True, True, True, True) if regime is not None else (True, False, False, False))
    closed = graph.infer(entailment=StarEntailment(ENTAILMENT.RDFS))
    assert SUB_MAMMAL not in triples_of(closed)
    assert not any(t[1] == ox.NamedNode(EX + "tag") for t in triples_of(closed))  # infer() leaves the imports out
    assert not any(t[1] == ox.NamedNode(EX + "tag") for t in triples_of(graph))  # the graph itself never gains them
    assert len(graph) == len(importing())


def test_a_plain_query_reads_the_imports_of_a_graph_that_follows_them():
    ask = f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Hair> }}"
    assert _followed().query(ask).askAnswer and not importing().query(ask).askAnswer


def test_the_entailment_objects_follow_imports_never_reaches_the_data_graph():
    loader = _Loader(g2(IMPORTED))
    ask = f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Hair> }}"
    assert _followed().query(ask, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=as_test_loader(loader), follow_imports=False)).askAnswer
    assert not importing().query(ask, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=as_test_loader(loader), follow_imports=True)).askAnswer
    assert loader.calls == []  # the object's loader serves the ontology only


def test_a_constraint_met_only_by_an_imported_triple_passes_only_when_the_graph_follows_its_imports():
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Cat ; sh:property [ sh:path ex:tag ; sh:minCount 1 ] .")
    for regime in (None, ENTAILMENT.RDFS):
        assert not validate(importing(), shapes, entailment=StarEntailment(regime, imports_loader=as_test_loader(_Loader(g2(IMPORTED))), follow_imports=True)).conforms
        assert validate(_followed(), shapes, entailment=StarEntailment(regime)).conforms
        assert validate(_followed(), shapes, entailment=StarEntailment(regime, follow_imports=False)).conforms  # not the object's to switch off
        flagged = _followed()
        flagged.follow_imports = False
        assert not validate(flagged, shapes, entailment=StarEntailment(regime)).conforms  # the graph's own flag does


def test_follow_imports_with_an_unresolved_import_raises_an_import_error_with_or_without_a_regime():
    from starlayer.errors import ExecutionError

    for regime in (None, ENTAILMENT.RDFS):
        with pytest.raises(ExecutionError) as caught:
            importing(follow_imports=True).query("ASK { ?s ?p ?o }", entailment=StarEntailment(regime))
        assert caught.value.kind == "import" and caught.value.unresolved == (ox.NamedNode("http://example.org/lib"),)


def test_follow_imports_false_on_the_entailment_does_not_skip_the_data_graphs_imports_and_an_unresolved_import_still_raises():
    from starlayer.errors import ExecutionError

    with pytest.raises(ExecutionError) as caught:
        shacl_rules(StarEntailment(ENTAILMENT.RDFS, follow_imports=False), data_graph=importing(follow_imports=True))
    assert caught.value.kind == "import"
    assert HAIR not in triples_of(shacl_rules(StarEntailment(ENTAILMENT.RDFS), data_graph=importing()))  # no follow: nothing read, nothing raised


def test_validation_reads_the_ont_graph_and_its_imports_as_data():
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Cat ; sh:property [ sh:path ex:tag ; sh:minCount 1 ] .")
    tagged = g2("ex:myCat ex:tag 'x' .")
    for regime in (None, ENTAILMENT.RDFS):
        assert validate(cat(), shapes, entailment=StarEntailment(regime, ont_graph=tagged)).conforms  # a triple only the ontology holds satisfies it
    assert not validate(cat(), shapes, entailment=ENTAILMENT.RDFS).conforms
    lib = g2("<http://example.org/lib> a owl:Ontology . ex:myCat ex:tag 'x' .")
    holder = g2("<http://example.org/ont> owl:imports <http://example.org/lib> .")
    assert validate(cat(), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=holder, imports_loader=as_test_loader(_Loader(lib)))).conforms
    assert validate(cat(), shapes, entailment=StarEntailment(ont_graph=holder, imports_loader=as_test_loader(_Loader(lib)))).conforms


def test_target_nodes_and_target_shapes_see_ontology_nodes():
    from starlayer.shacl import target_nodes, target_shapes

    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Marker .")
    ent = StarEntailment(ENTAILMENT.RDFS, ont_graph=g2("ex:ghost a ex:Marker ."))
    assert target_nodes(data_graph=cat(), shacl_graph=shapes, shape=ox.NamedNode(EX + "S"), entailment=ent) == (ox.NamedNode(EX + "ghost"),)
    assert ox.NamedNode(EX + "S") in target_shapes(data_graph=cat(), shacl_graph=shapes, node=ox.NamedNode(EX + "ghost"), entailment=ent)
    assert target_nodes(data_graph=cat(), shacl_graph=shapes, shape=ox.NamedNode(EX + "S"), entailment=ENTAILMENT.RDFS) == ()


def test_shacl_rules_choose_targets_from_the_merged_graph_so_an_ontology_node_can_be_a_focus_node():
    rule = "ex:R a sh:NodeShape ; sh:targetClass ex:Marker ; sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:seen ; sh:object true ] ."
    inferred = shacl_rules(StarEntailment(ENTAILMENT.RDFS, ont_graph=g2("ex:ghost a ex:Marker .")), rule)
    assert ox.NamedNode(EX + "ghost") in subjects_of(inferred)


def test_a_change_to_the_ont_graph_reaches_the_next_rule_run_and_no_refresh_keeps_the_old_answer():
    ontology = g2("ex:Cat rdfs:subClassOf ex:Mammal .")
    auto, frozen = StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology), StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology, cache="no-refresh")
    data = cat()
    assert HAIR not in triples_of(shacl_rules(auto, data_graph=data)) and HAIR not in triples_of(shacl_rules(frozen, data_graph=data))
    ontology.parse(data=PFX2 + "ex:Mammal ex:hasFeature ex:Hair .", format="turtle")
    assert HAIR in triples_of(shacl_rules(auto, data_graph=data)) and HAIR not in triples_of(shacl_rules(frozen, data_graph=data))


def test_a_change_to_the_ont_graph_reaches_validation_and_no_refresh_keeps_the_old_answer():
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Cat ; sh:property [ sh:path ex:tag ; sh:minCount 1 ] .")
    ontology = g2("ex:other ex:tag 'y' .")
    auto, frozen = StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology), StarEntailment(ENTAILMENT.RDFS, ont_graph=ontology, cache="no-refresh")
    data = cat()
    assert not validate(data, shapes, entailment=auto).conforms and not validate(data, shapes, entailment=frozen).conforms
    ontology.parse(data=PFX2 + "ex:myCat ex:tag 'x' .", format="turtle")
    assert validate(data, shapes, entailment=auto).conforms and not validate(data, shapes, entailment=frozen).conforms


def test_a_change_to_an_imported_ontology_needs_refresh_imports_and_then_remakes_the_kept_copy():
    state = {"g": g2(IMPORTED)}
    auto = StarEntailment(ENTAILMENT.RDFS)
    data = _followed(via=lambda iri: state["g"])
    ask = f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Wings> }}"
    assert not data.query(ask, entailment=auto).askAnswer
    state["g"] = g2(IMPORTED + " ex:Mammal ex:hasFeature ex:Wings .")
    data.refresh_imports()
    assert data.query(ask, entailment=auto).askAnswer  # the imported content is part of what the kept copy was built on


def test_one_object_serves_a_query_and_a_validation_and_graphs_with_and_without_follow_imports_without_mixing_copies():
    ent = StarEntailment(ENTAILMENT.RDFS, ont_graph=g2("ex:ghost a ex:Marker ."))
    data = cat()
    ask = f"ASK {{ <{EX}ghost> a <{EX}Marker> }}"
    assert data.query(ask, entailment=ent).askAnswer
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Marker ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    assert not validate(data, shapes, entailment=ent).conforms  # the same copy holds the ontology for both
    assert data.query(ask, entailment=ent).askAnswer
    plain, followed = importing(), _followed()
    imported = f"ASK {{ <{EX}myCat> <{EX}tag> 'x' }}"
    assert not plain.query(imported, entailment=ent).askAnswer and followed.query(imported, entailment=ent).askAnswer
    assert not plain.query(imported, entailment=ent).askAnswer  # the copy made for the following graph is not served to the plain one
    assert followed.query(imported, entailment=ent).askAnswer


def test_the_follow_imports_setting_is_carried_compared_shown_pickled_and_discards_the_kept_copies(builds):
    import pickle

    graph = _followed()
    assert graph.copy().follow_imports is True and (graph + importing()).follow_imports is True and graph.empty_like().follow_imports is True
    assert pickle.loads(pickle.dumps(graph)).follow_imports is True and StarGraph().follow_imports is False
    from starlayer.graph import StarDataset

    ds = StarDataset(follow_imports=True)
    assert ds.follow_imports is True and ds.copy().follow_imports is True and ds.default_graph.follow_imports is True
    assert pickle.loads(pickle.dumps(ds)).follow_imports is True and StarDataset().follow_imports is False
    ent = StarEntailment(ENTAILMENT.RDFS, follow_imports=False)
    assert ent.copy().follow_imports is False and ent.copy(follow_imports=True).follow_imports is True
    assert pickle.loads(pickle.dumps(ent)).follow_imports is False
    assert ent == ent.copy() and ent != ent.copy(follow_imports=True) and json.loads(ent.to_json())["follow_imports"] is False
    assert StarEntailment(ENTAILMENT.RDFS).follow_imports is True and StarEntailment().to_dict()["follow_imports"] is True  # #226: a bool, True by default
    with pytest.raises(TypeError):
        StarEntailment(follow_imports=None)
    with pytest.raises(TypeError):
        StarEntailment(follow_imports="yes")
    with pytest.raises(TypeError):
        StarGraph(follow_imports=None)
    held = StarEntailment(ENTAILMENT.RDFS, imports_loader=as_test_loader(_Loader(g2(IMPORTED))))
    data = importing()
    held.view(data)
    held.view(data)
    assert builds == [1]
    held.follow_imports = False
    held.view(data)
    assert builds == [1, 1]
