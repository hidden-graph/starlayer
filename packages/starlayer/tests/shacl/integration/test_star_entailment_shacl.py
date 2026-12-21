"""The SHACL engine and ``StarRuleSet`` take their entailment settings as one ``StarEntailment`` (stage 3 of
``docs/working/star-entailment-object-design-2026-12-16.md``): one object is one kept copy across a processor, a rule set and ``query()``;
a call's object replaces the processor's as a whole; the shapes graph's ``sh:entailment`` is an override for one run that never changes
the user's object; the run records the object's settings under the ``slopt:`` names it always used."""

from __future__ import annotations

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


def test_a_call_object_replaces_the_processors_as_a_whole(builds):
    ont = g("ex:Person rdfs:subClassOf ex:Agent .")
    shapes = g("ex:SA a sh:NodeShape ; sh:targetClass ex:Agent ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    p = StarShaclProcessor(shapes, entailment=StarEntailment(OWL_RL, ont_graph=ont))
    d = data()
    pytest.importorskip("owlrl")
    assert violations(p.validate(d)) == 2  # agents through the processor's ontology graph
    assert violations(p.validate(d, entailment=OWL_RL)) == 0  # the call's object has none: the ontology graph is not borrowed
    assert violations(p.validate(d, entailment=StarEntailment(OWL_RL, ont_graph=ont))) == 2
    assert violations(p.validate(d, entailment=None)) == 0  # None: no regime and none of the object's settings
    assert p.entailment.ont_graph is ont  # the processor's own object is as it was


def test_the_imports_settings_of_the_processor_are_replaced_with_its_object_too():
    shapes = g(SHAPES + f" <{EX}onto> <http://www.w3.org/2002/07/owl#imports> <{EX}mod> .")
    seen: list = []

    def loader(iri):
        seen.append(iri.value)
        return g(f"<{EX}mod> a <http://www.w3.org/2002/07/owl#Ontology> .")

    p = StarShaclProcessor(shapes, entailment=StarEntailment(imports_loader=loader))
    assert p.validate(data()).conforms is not None and seen == [EX + "mod"]
    with pytest.raises(Exception, match="owl:imports"):
        p.validate(data(), entailment=StarEntailment(ENTAILMENT.RDFS))  # no loader on the call's object, and none borrowed
    assert p.validate(data(), entailment=StarEntailment(ignore_imports=True)).conforms is not None


# ---- sh:entailment is an override for one run -------------------------------------------------------------------------------------


def test_sh_entailment_overrides_for_the_run_only_and_the_users_object_is_untouched(builds):
    declared = g(SHAPES + f" ex:S2 sh:entailment <{ENTAILMENT.RDFS.value}> .")
    mine = StarEntailment(None, cache="no-refresh", ignore_imports=True)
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
    mine = StarEntailment(ENTAILMENT.RDFS, ignore_imports=True, imports_loader=loader)
    recorded = _recorded(StarShaclProcessor(g(SHAPES), entailment=mine).validate(data(), include_used_configuration=True))
    assert ox.NamedNode(ENTAILMENT.RDFS.value) in recorded["entailment"]
    assert recorded["ignoreImports"][0].value == "true" and "shapesGraphLoader" in recorded
    assert not {"engine", "timeout", "cache"} & set(recorded)  # OWL-Direct only: they do nothing for another regime
    # a bare regime records the same fields as the object that stands for it
    bare = _recorded(StarShaclProcessor(g(SHAPES), entailment=ENTAILMENT.RDFS).validate(data(), include_used_configuration=True))
    default = _recorded(StarShaclProcessor(g(SHAPES), entailment=StarEntailment(ENTAILMENT.RDFS)).validate(data(), include_used_configuration=True))
    assert bare == default


def test_the_owl_direct_fields_are_recorded_from_the_object():
    from starlayer.shacl.engine.api import _owl_direct_options

    assert _owl_direct_options(StarEntailment(ENTAILMENT.RDFS, ignore_imports=True)) == {}
    direct = StarEntailment(ENTAILMENT["OWL-Direct"], engine="rustdl", timeout=7, cache="no-refresh")
    assert _owl_direct_options(direct) == {"engine": "rustdl", "timeout": 7, "cache": "no-refresh"}
    declared = StarEntailment(ENTAILMENT.RDFS).with_extra_regimes(ENTAILMENT["OWL-Direct"])  # a regime a shapes graph names counts for the run
    assert set(_owl_direct_options(declared)) == {"engine", "timeout", "cache"}


def test_the_processor_to_dict_nests_the_object_and_the_slopt_names_cover_both_views():
    loader = lambda iri: None  # noqa: E731
    mine = StarEntailment(ENTAILMENT.RDFS, ont_graph=g("ex:A a ex:B ."), imports_loader=loader, timeout=None, ignore_imports=False)
    processor = StarShaclProcessor(g(SHAPES), entailment=mine, meta_shacl=True, subclass_of_in_shapes_graph=True, meta_shapes_extra=[StarGraph()])
    shown = json.loads(processor.to_json())
    assert shown["entailment"]["regimes"] == [ENTAILMENT.RDFS.value] and shown["entailment"]["ont_graph"] == {"type": "StarGraph", "triples": 1}
    assert shown["entailment"]["ignore_imports"] is False and shown["entailment"]["imports_loader"].endswith("<lambda>")
    assert not {"engine", "timeout", "cache", "ont_graph", "imports_loader", "ignore_imports"} & set(shown)  # flat keys are gone
    assert set(SLOPT_NAMES) <= set(shown)
    assert {"engine", "timeout", "cache", "imports_loader", "ignore_imports"} <= set(shown["entailment"])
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


# --- #224: the imports of the data graph and the ont_graph as part of the base graph --------------------------------------------------------
PFX2 = PFX + "@prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> . "
ONTO = "ex:Cat rdfs:subClassOf ex:Mammal . ex:Mammal ex:hasFeature ex:Hair ."
HAIR = (ox.NamedNode(EX + "myCat"), ox.NamedNode(EX + "hasFeature"), ox.NamedNode(EX + "Hair"))
FEATURE = (ox.NamedNode(EX + "myCat"), ox.NamedNode(EX + "feature"), ox.NamedNode(EX + "Hair"))
FEATURE_RULE = (
    "ex:R a sh:NodeShape ; sh:targetClass ex:Mammal ; sh:rule [ a sh:TripleRule ; sh:subject [ shnex:var 'focusNode' ] ; sh:predicate ex:hasFeature ; "
    "sh:object [ shnex:pathValues ( rdf:type ex:hasFeature ) ] ] ."
)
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

    def __call__(self, iri):
        return self.graph


IMPORTED = "<http://example.org/lib> a owl:Ontology . ex:Cat rdfs:subClassOf ex:Mammal . ex:Mammal ex:hasFeature ex:Hair . ex:myCat ex:tag 'x' ."


def importing(extra: str = "ex:myCat a ex:Cat .") -> StarGraph:
    return g2("<http://example.org/data> owl:imports <http://example.org/lib> . " + extra)


def test_the_imports_of_the_data_graph_are_read_by_a_query_a_sparql_rule_a_shacl_rule_and_evaluate():
    from starlayer.shacl import evaluate

    ent = StarEntailment(ENTAILMENT.RDFS, imports_loader=_Loader(g2(IMPORTED)))
    assert importing().query(f"ASK {{ <{EX}Mammal> <{EX}hasFeature> <{EX}Hair> }}", entailment=ent).askAnswer
    rules = StarRuleSet(f"RULE {{ ?x <{EX}hasFeature> ?f }} WHERE {{ ?x a ?c . ?c <{EX}hasFeature> ?f }}", entailment=ent)
    inferred = rules.apply_rules(data_graph=importing())
    assert HAIR in triples_of(inferred)
    assert ox.NamedNode(EX + "Cat") not in subjects_of(inferred)  # the imports are base, not inferred
    assert HAIR in triples_of(shacl_rules(ent, data_graph=importing()))
    assert FEATURE in triples_of(evaluate(importing(), g2(FEATURE_VALUES), entailment=ent))


def test_a_constraint_met_only_by_an_imported_triple_passes_with_and_without_a_regime():
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Cat ; sh:property [ sh:path ex:tag ; sh:minCount 1 ] .")
    loader = _Loader(g2(IMPORTED))
    assert validate(importing(), shapes, entailment=StarEntailment(imports_loader=loader)).conforms
    assert validate(importing(), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=loader)).conforms
    assert not validate(importing(), shapes, entailment=StarEntailment(ignore_imports=True)).conforms
    closed = importing().infer(entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=loader))
    assert not any(t[1] == ox.NamedNode(EX + "tag") for t in triples_of(closed))  # infer() leaves the imports out


def test_ignore_imports_skips_them_and_an_unresolved_import_still_raises():
    from starlayer.errors import ExecutionError

    assert HAIR not in triples_of(shacl_rules(StarEntailment(ENTAILMENT.RDFS, ignore_imports=True), data_graph=importing()))
    with pytest.raises(ExecutionError) as caught:
        shacl_rules(StarEntailment(ENTAILMENT.RDFS), data_graph=importing())
    assert caught.value.kind == "import"


def test_validation_does_not_read_the_ont_graph_but_reads_the_data_graphs_imports():
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Cat ; sh:property [ sh:path ex:tag ; sh:minCount 1 ] .")
    tagged = g2("ex:myCat ex:tag 'x' .")
    assert not validate(cat(), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=tagged)).conforms
    lib = g2("<http://example.org/lib> a owl:Ontology . ex:myCat ex:tag 'x' .")
    assert validate(importing(), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, imports_loader=_Loader(lib))).conforms
    # the imports of the ont_graph are read like the ont_graph: by the actions that compute values, not by validation
    holder = g2("<http://example.org/ont> owl:imports <http://example.org/lib> .")
    assert not validate(cat(), shapes, entailment=StarEntailment(ENTAILMENT.RDFS, ont_graph=holder, imports_loader=_Loader(lib))).conforms


def test_target_nodes_do_not_read_the_ont_graph():
    from starlayer.shacl import target_nodes

    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Marker .")
    ent = StarEntailment(ENTAILMENT.RDFS, ont_graph=g2("ex:ghost a ex:Marker ."))
    assert target_nodes(data_graph=cat(), shacl_graph=shapes, shape=ox.NamedNode(EX + "S"), entailment=ent) == ()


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


def test_one_object_serves_a_query_and_a_validation_without_mixing_copies():
    ent = StarEntailment(ENTAILMENT.RDFS, ont_graph=g2("ex:ghost a ex:Marker ."))
    data = cat()
    ask = f"ASK {{ <{EX}ghost> a <{EX}Marker> }}"
    assert data.query(ask, entailment=ent).askAnswer
    shapes = g2("ex:S a sh:NodeShape ; sh:targetClass ex:Marker ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    assert validate(data, shapes, entailment=ent).conforms  # the query's copy holds the ontology; the validation's must not
    assert data.query(ask, entailment=ent).askAnswer
