"""The SHACL engine and ``StarRuleSet`` take their entailment settings as one ``StarEntailment`` (stage 3 of
``docs/working/star-entailment-object-design-2026-12-16.md``): one object is one kept copy across a processor, a rule set and ``query()``;
a call's object replaces the processor's as a whole; the shapes graph's ``sh:entailment`` is an override for one run that never changes
the user's object; the run records the object's settings under the ``slopt:`` names it always used."""

from __future__ import annotations

import json

import pyoxigraph as ox
import pytest
from starlayer.graph import ENTAILMENT, StarEntailment, StarLayerGraph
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


def g(ttl: str) -> StarLayerGraph:
    graph = StarLayerGraph()
    graph.parse(data=PFX + ttl, format="turtle")
    return graph


def data() -> StarLayerGraph:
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
    assert len(StarRuleSet(SEEN, entailment=mine).infer(d)) == 2  # the rule set found the copy the processor kept
    assert len(list(d.query("SELECT ?x WHERE { ?x a <http://example.org/Person> }", entailment=mine))) == 2
    assert len(builds) == 1
    other = StarEntailment(OWL_RL)  # equal settings, another object: its own copy
    StarRuleSet(SEEN, entailment=other).infer(d)
    assert len(builds) == 2


def test_the_rule_set_builds_first_and_the_processor_finds_the_copy(builds):
    pytest.importorskip("owlrl")
    mine = StarEntailment(OWL_RL)
    d = data()
    StarRuleSet(SEEN, entailment=mine).infer(d)
    assert violations(StarShaclProcessor(g(SHAPES), entailment=mine).validate(d)) == 2
    assert len(builds) == 1


def test_the_bare_regime_is_the_shared_default_for_the_processor_the_rule_set_and_query(builds):
    d = data()
    assert violations(StarShaclProcessor(g(SHAPES), entailment=ENTAILMENT.RDFS).validate(d)) == 2
    assert len(StarRuleSet(SEEN, entailment=[ENTAILMENT.RDFS]).infer(d)) == 2
    assert len(builds) == 1


def test_a_changed_setting_of_the_shared_object_reaches_the_processor_that_holds_it(builds):
    mine = StarEntailment(ENTAILMENT.RDFS)
    p = StarShaclProcessor(g(SHAPES), entailment=mine)
    d = data()
    assert violations(p.validate(d)) == 2
    mine.entailment = None  # the processor keeps a reference, so it sees the change (and the copies were dropped)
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
    assert mine.to_dict() == before and mine.entailment == frozenset()
    result = apply_rules(d, declared, entailment=mine)
    assert result.inferred_graph is not None and mine.entailment == frozenset()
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
    processor = StarShaclProcessor(g(SHAPES), entailment=mine, meta_shacl=True, subclass_of_in_shapes_graph=True, meta_shapes_extra=[StarLayerGraph()])
    shown = json.loads(processor.to_json())
    assert shown["entailment"]["entailment"] == [ENTAILMENT.RDFS.value] and shown["entailment"]["ont_graph"] == {"type": "StarLayerGraph", "triples": 1}
    assert shown["entailment"]["ignore_imports"] is False and shown["entailment"]["imports_loader"].endswith("<lambda>")
    assert not {"engine", "timeout", "cache", "ont_graph", "imports_loader", "ignore_imports"} & set(shown)  # flat keys are gone
    assert set(SLOPT_NAMES) <= set(shown)
    assert {"engine", "timeout", "cache", "imports_loader", "ignore_imports"} <= set(shown["entailment"])
    assert set(ENTAILMENT_SLOPT_NAMES) <= {"entailment", *shown["entailment"]}
    bare = json.loads(StarShaclProcessor(g(SHAPES), entailment=ENTAILMENT.RDFS).to_json())
    assert set(bare["entailment"]) == set(shown["entailment"])  # a bare regime shows the same shape
    assert json.loads(StarShaclProcessor(g(SHAPES)).to_json())["entailment"]["entailment"] == []


# ---- the processor's entailment attribute -----------------------------------------------------------------------------------------


def test_the_entailment_attribute_is_the_object_and_can_be_assigned():
    p = StarShaclProcessor(g(SHAPES))
    assert p.entailment.entailment == frozenset()
    p.entailment = ENTAILMENT.RDFS
    assert p.entailment.entailment == StarEntailment(ENTAILMENT.RDFS).entailment
    mine = StarEntailment(ENTAILMENT.RDFS)
    p.entailment = mine
    assert p.entailment is mine
    assert violations(p.validate(data())) == 2
    with pytest.raises(Exception, match="not a registered|unsupported|entailment regime"):
        p.entailment = "rdfs"
