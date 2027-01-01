"""``StarShacl`` constructor defaults for the options that describe the shapes graph or are safety limits:
``meta_shacl``, ``meta_shapes_extra``, ``follow_imports``, ``imports_loader``, ``max_iterations``, ``max_triples``. Precedence, lowest first: built-in default, constructor, call keyword."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import inspect

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError, reraise_unless
from starlayer.graph import StarGraph
from starlayer.graph.entailment.star_entailment import StarEntailment
from starlayer.shacl import ShapeError, StarShacl, validate
from tests.shacl.integration._shape_loader import load_shape
from tests.support.datasets import dataset_of
from tests.support.errors import raises_kind
from tests.support.terms import Namespace

EX = Namespace("http://example.org/")
PFX = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
)


def g(ttl: str) -> StarGraph:
    graph = StarGraph()
    graph.parse(data=PFX + ttl, format="turtle")
    return graph


DATA = "ex:a a ex:T ."
PLAIN_SHAPES = "ex:S a sh:NodeShape ; sh:targetClass ex:T ."
# every sh:NodeShape must carry rdfs:label: a meta-shape the plain shapes break
LABEL_RULE = "[] a sh:NodeShape ; sh:targetClass sh:NodeShape ; sh:property [ sh:path rdfs:label ; sh:minCount 1 ] ."


def meta_fails(p: StarShacl, **kw) -> bool:
    try:
        (p.copy(**kw) if kw else p).validate(g(DATA))
    except ShapeError as error:
        reraise_unless(error, "meta")
        return True
    return False


# --- meta_shacl, meta_shapes_extra ------------------------------------------------------------------------------------------














# --- follow_imports, imports_loader ------------------------------------------------------------------------------------

IMPORTED = "http://example.org/imported"
IMPORTING = "<http://example.org/importing> owl:imports <http://example.org/imported> . ex:S a sh:NodeShape ; sh:targetClass ex:T ."
IMPORTED_SHAPES = "<http://example.org/imported> a owl:Ontology . ex:Strict a sh:NodeShape ; sh:targetClass ex:T ; sh:property [ sh:path ex:p ; sh:minCount 1 ] ."


def loader(iri):
    return g(IMPORTED_SHAPES) if str(iri.value) == IMPORTED else None


def importing(**kw) -> StarShacl:
    return StarShacl(g(IMPORTING), **kw)


def test_unset_imports_behaviour_is_unchanged() -> None:
    with pytest.raises(ExecutionError, match="owl:imports"):
        importing().validate(g(DATA))
    assert importing(follow_imports=False).validate(g(DATA)).conforms
    assert not importing(imports_loader=as_test_loader(loader)).validate(g(DATA)).conforms
    for keyword, value in (("follow_imports", False), ("imports_loader", as_test_loader(loader))):
        with pytest.raises(TypeError, match=keyword):
            importing().validate(g(DATA), **{keyword: value})


def test_constructor_follow_imports() -> None:
    p = importing(follow_imports=False)
    assert p.validate(g(DATA)).conforms
    assert len(p.apply_shacl_rules(g(DATA))) == 0  # the constructor's follow_imports applies to the rules' shapes graph too
    p.follow_imports = True  # assigned: read at the next call
    with pytest.raises(ExecutionError, match="owl:imports"):
        p.validate(g(DATA))
    with pytest.raises(ExecutionError, match="owl:imports"):
        p.apply_shacl_rules(g(DATA))
    p.follow_imports = False
    assert p.validate(g(DATA)).conforms
    assert p.follow_imports is False


def test_constructor_loader() -> None:
    p = importing(imports_loader=as_test_loader(loader))
    assert not p.validate(g(DATA)).conforms  # the imported shape applies
    assert len(p.apply_shacl_rules(g(DATA))) == 0  # the constructor's loader resolves the imports for the rules too
    p.entailment = StarEntailment()
    assert not p.validate(g(DATA)).conforms  # an entailment object neither replaces nor removes the processor's loader
    p.imports_loader = as_test_loader(lambda iri: None)  # another loader, which returns nothing: unresolved
    with pytest.raises(ExecutionError, match="owl:imports"):
        p.validate(g(DATA))
    with pytest.raises(ExecutionError, match="owl:imports"):
        p.apply_shacl_rules(g(DATA))
    p.follow_imports = False
    assert p.validate(g(DATA)).conforms
    other = importing(entailment=StarEntailment(imports_loader=as_test_loader(loader)))  # the entailment's loader is the ontology's: it never serves the shapes graph
    with pytest.raises(ExecutionError, match="owl:imports"):
        other.validate(g(DATA))


def test_the_processor_has_the_two_settings_as_checked_properties() -> None:
    p = importing()
    assert p.follow_imports is True and p.imports_loader is None
    p.imports_loader = as_test_loader(loader)
    assert not p.validate(g(DATA)).conforms  # assigned after construction, read at the next call
    p.follow_imports = False
    assert p.validate(g(DATA)).conforms
    for bad in ("yes", 1, None):
        with pytest.raises(TypeError, match="follow_imports"):
            p.follow_imports = bad
        with pytest.raises(TypeError, match="follow_imports"):
            importing(follow_imports=bad)
    with pytest.raises(TypeError, match="imports_loader"):
        p.imports_loader = as_test_loader("a path")
    with pytest.raises(TypeError, match="follow_imports"):
        p.follow_imports = "no"
        p.validate(g(DATA))
    assert p.to_dict()["follow_imports"] is False and p.to_dict()["imports_loader"] == "FakeLoader"


def test_constructor_loader_and_follow_imports_in_validate_each() -> None:
    results = importing(imports_loader=as_test_loader(loader)).validate_each(dataset_of([g(DATA), g(DATA)]))
    assert [r.conforms for r in results.values()] == [False, False]
    assert all(r.conforms for r in importing(follow_imports=False).validate_each(dataset_of([g(DATA)])).values())


# --- max_iterations (apply_rules only) -------------------------------------------------------------------------


def linear_chain(length: int) -> StarGraph:
    graph = StarGraph()
    for i in range(length):
        graph.add((EX[f"n{i}"], EX.base, EX[f"n{i + 1}"]))
        graph.add((EX[f"n{i}"], EX.reach, EX[f"n{i + 1}"]))
    return graph


def linear_shapes() -> StarGraph:
    shapes = StarGraph()
    shapes.parse(data=load_shape("rules_reach_linear_sparql.ttl"), format="turtle")
    return shapes


def test_max_iterations_constructor_and_call() -> None:
    data = linear_chain(10)  # one hop per iteration
    assert linear_shapes() is not None
    StarShacl(linear_shapes()).apply_shacl_rules(data)  # built-in 1000
    p = StarShacl(linear_shapes(), max_iterations=3)
    with raises_kind("limit", match="fixpoint"):
        p.apply_shacl_rules(data)
    p.max_iterations = 50
    p.apply_shacl_rules(data)  # the call beats the constructor
    with raises_kind("limit", match="fixpoint"):
        StarShacl(linear_shapes(), max_iterations=3).apply_shacl_rules(data)




# --- the closed set ---------------------------------------------------------------------------------------------------------


def test_unknown_names_are_still_type_errors() -> None:
    for name in ("meta_shacls", "max_iteration", "ignore_import"):
        with pytest.raises(TypeError):
            StarShacl(g(PLAIN_SHAPES), **{name: True})  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            StarShacl(g(PLAIN_SHAPES)).apply_shacl_rules(g(DATA), **{name: True})
    with pytest.raises(TypeError):
        StarShacl(g(PLAIN_SHAPES)).validate(g(DATA), meta_shacls=True)




def test_signature_stays_readable() -> None:
    params = inspect.signature(StarShacl.validate).parameters
    assert not {"entailment", "ont_graph", "engine", "timeout", "cache", "imports_loader", "follow_imports"} & set(params)  # the settings are the processor's own
    assert "max_validation_depth" not in inspect.signature(StarShacl).parameters
    assert "max_triples" in inspect.signature(StarShacl).parameters


# --- the options are the processor's own (2026-12-24) ----------------------------------------------------------------------


def test_meta_shacl_is_checked_at_construction_and_at_assignment() -> None:
    extra = [g(LABEL_RULE)]
    assert not meta_fails(StarShacl(g(PLAIN_SHAPES), meta_shapes_extra=extra))  # off by default: the extra is not applied
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        StarShacl(g(PLAIN_SHAPES), meta_shacl=True, meta_shapes_extra=extra)
    p = StarShacl(g(PLAIN_SHAPES), meta_shapes_extra=extra)
    with pytest.raises(ShapeError, check=lambda e: e.kind == "meta"):
        p.meta_shacl = True  # checked as the constructor checks it
    assert p.meta_shacl is None  # and the processor is as it was
    p.meta_shapes_extra = ()
    p.meta_shacl = True
    assert not meta_fails(p)


@pytest.mark.parametrize("removed", ["mode", "inplace", "abort_on_error", "build", "include_targets", "only_valid"])
def test_a_removed_option_is_an_unknown_option(removed: str) -> None:
    with pytest.raises(TypeError):
        StarShacl(g(PLAIN_SHAPES), **{removed: True})
    assert removed not in StarShacl.SETTINGS
    with pytest.raises(TypeError):
        StarShacl(g(PLAIN_SHAPES)).copy(**{removed: True})
    with pytest.raises(TypeError):
        validate(data_graph=g(DATA), shacl_graph=g(PLAIN_SHAPES), **{removed: True})


def test_a_call_takes_no_option_and_copy_changes_one() -> None:
    p = StarShacl(g(PLAIN_SHAPES), max_iterations=3)
    shape = ox.NamedNode("http://example.org/S")
    for call in (
        lambda: p.validate(g(DATA), allow_warnings=True),
        lambda: p.validate(g(DATA), meta_shacl=True),
        lambda: p.apply_shacl_rules(g(DATA), max_iterations=3),
        lambda: p.apply_shacl_rules(g(DATA), rule_set=None),
        lambda: p.evaluate(g(DATA), rules=True),
        lambda: p.extract_subgraph(g(DATA), rules=True),
        lambda: p.select_widgets(role="editor", implemented=[]),
        lambda: p.build_form(shape, languages=["en"]),
        lambda: p.target_nodes(data_graph=g(DATA), shape=shape, subclass_of_in_shapes_graph=True),
        lambda: p.close_shape(shape, shapes_graph_resource=None),
    ):
        with pytest.raises(TypeError):
            call()
    changed = p.copy(max_iterations=7, allow_warnings=True)
    assert (changed.max_iterations, changed.allow_warnings, p.max_iterations, p.allow_warnings) == (7, True, 3, False)
    with pytest.raises(TypeError, match="no setting"):
        p.copy(nonsense=1)
    for name, value in (("max_candidates", -1), ("allow_warnings", "yes"), ("max_iterations", "3")):
        with pytest.raises((TypeError, ValueError)):
            setattr(p, name, value)  # the checks of the constructor run on assignment
        with pytest.raises((TypeError, ValueError)):
            StarShacl(g(PLAIN_SHAPES), **{name: value})


def test_every_option_shows_in_to_dict_and_repr() -> None:
    from starlayer.shacl.validator import _OPTION_DEFAULTS

    p = StarShacl(g(PLAIN_SHAPES), allow_warnings=True)
    shown = p.to_dict()
    assert set(_OPTION_DEFAULTS) <= set(shown) and shown["allow_warnings"] is True
    assert "allow_warnings" in repr(p) and "per" not in shown


# ---- the defaults read back as the real defaults -------------------------------------------------------------------------------------------


def test_the_defaults_read_back_as_the_effective_values():
    from starlayer.shacl.engine.rules import DEFAULT_MAX_ITERATIONS, DEFAULT_MAX_TRIPLES

    p = StarShacl(StarGraph())
    assert (p.allow_warnings, p.allow_infos, p.rules, p.max_iterations, p.max_triples) == (False, False, "auto", DEFAULT_MAX_ITERATIONS, DEFAULT_MAX_TRIPLES)
    assert (DEFAULT_MAX_ITERATIONS, DEFAULT_MAX_TRIPLES) == (1000, 5_000_000)
    shown = p.to_dict()
    assert (shown["allow_warnings"], shown["allow_infos"], shown["rules"], shown["max_iterations"], shown["max_triples"]) == (False, False, "auto", 1000, 5_000_000)


def test_the_effective_defaults_round_trip_and_copy():
    s = StarGraph()
    p = StarShacl(s)
    again = StarShacl.from_dict(p.to_dict(), source=s)
    assert again == p and again.to_dict() == p.to_dict()
    assert p.copy() == p and p.copy(max_iterations=7).max_iterations == 7
    assert p == StarShacl(s, allow_warnings=False, max_iterations=1000, max_triples=5_000_000)
    assert p == StarShacl(s, allow_warnings=None, allow_infos=None, max_iterations=None)  # None reads as the default for these


def test_no_cap_is_still_representable():
    s = StarGraph()
    p = StarShacl(s, max_triples=None)
    assert p.max_triples is None and p.to_dict()["max_triples"] == "no cap"
    again = StarShacl.from_dict(p.to_dict(), source=s)
    assert again.max_triples is None and again == p and p != StarShacl(s)
    assert p.copy().max_triples is None and p.copy(max_triples=5).max_triples == 5
    q = StarShacl(s)
    q.max_triples = None
    assert q.max_triples is None
