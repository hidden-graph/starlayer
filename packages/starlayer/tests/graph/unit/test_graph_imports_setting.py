"""A graph carries its own ``owl:imports`` settings (maintainer decision 2026-11-26): ``imports_loader`` and ``follow_imports`` (constructor
keywords and properties; the old ignore flag is retired, #226 stage 2, and ``test_ignore_imports_is_gone_everywhere`` pins its absence) and the explicit accessor ``resolved_imports()``. The rule itself is tested in
``test_import_resolution.py``; the consumers (SHACL, ``infer``, ``query``) in their own files."""

from __future__ import annotations

from tests.support.loaders import as_test_loader, resolve_with
import copy
import pickle

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError
from starlayer.graph import StarDataset, StarGraph, StarLoader
from tests.support.entailment import entail

EX = "http://example.org/"
OWL = "http://www.w3.org/2002/07/owl#"
RDF_TYPE = ox.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
IMPORTS = ox.NamedNode(OWL + "imports")
ONTOLOGY = ox.NamedNode(OWL + "Ontology")


def n(local: str) -> ox.NamedNode:
    return ox.NamedNode(EX + local)


def ontology(iri: ox.NamedNode, *more: tuple) -> StarGraph:
    g = StarGraph()
    g.add((iri, RDF_TYPE, ONTOLOGY))
    for t in more:
        g.add(t)
    return g


class Loader:
    def __init__(self, graphs: dict) -> None:
        self.graphs = graphs
        self.calls: list = []

    def __call__(self, iri):
        self.calls.append(iri)
        return self.graphs.get(iri)


def importing(*iris: ox.NamedNode, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.add((n("root"), RDF_TYPE, ONTOLOGY))
    for iri in iris:
        g.add((n("root"), IMPORTS, iri))
    return g


FACT = (n("a"), n("p"), n("b"))


def lib() -> Loader:
    return Loader({n("lib"): ontology(n("lib"), FACT)})


def test_defaults_no_loader_not_followed():
    g = StarGraph()
    assert g.imports_loader is None and g.follow_imports is False
    assert StarDataset().follow_imports is False
    assert g.resolved_imports() == frozenset()


def test_ignore_imports_is_gone_everywhere():
    from starlayer.graph import StarEntailment

    for make in (StarGraph, StarDataset, StarEntailment):
        with pytest.raises(TypeError, match="ignore_imports"):
            make(ignore_imports=True)
    for obj in (StarGraph(), StarDataset(), StarEntailment()):
        assert not hasattr(obj, "ignore_imports")
    with pytest.raises(TypeError, match="ignore_imports"):
        StarEntailment().copy(ignore_imports=True)
    with pytest.raises(TypeError, match="ignore_imports"):
        StarGraph().resolve_imports(ignore_imports=True)
    with pytest.raises(TypeError, match="ignore_imports"):
        StarGraph().resolved_imports(ignore_imports=True)


def test_constructor_setting_and_property():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    assert g.imports_loader is as_test_loader(loader)
    assert FACT in g.resolved_imports()
    h = importing(n("lib"))
    h.imports_loader = as_test_loader(loader)
    assert FACT in h.resolved_imports()


def test_dataset_constructor_and_property():
    ds = StarDataset(imports_loader=as_test_loader(lib()), follow_imports=False)
    ds.add((n("root"), IMPORTS, n("lib")))
    assert FACT in ds.resolved_imports()
    ds.imports_loader = None
    with pytest.raises(ExecutionError) as e:
        ds.resolved_imports()
    assert e.value.kind == "import" and e.value.unresolved == (n("lib"),)


def test_loader_must_be_callable():
    with pytest.raises(TypeError):
        StarGraph(imports_loader=as_test_loader("not callable"))


def test_per_call_override_of_the_loader():
    own, other = lib(), Loader({n("lib"): ontology(n("lib"), (n("c"), n("p"), n("d")))})
    g = importing(n("lib"), imports_loader=as_test_loader(own))
    assert (n("c"), n("p"), n("d")) in g.resolved_imports(imports_loader=as_test_loader(other))
    assert not own.calls[1:] and len(other.calls) == 1


def test_lazy_nothing_loaded_until_consumed():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    g.add((n("x"), n("p"), n("y")))
    g.copy()
    len(g)
    assert loader.calls == []
    g.resolved_imports()
    assert loader.calls == [n("lib")]


def test_the_fetched_documents_are_kept_across_writes_and_reloaded_on_request():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    first = g.resolved_imports()
    assert g.resolved_imports() is first and len(loader.calls) == 1
    g.add((n("x"), n("p"), n("y")))  # a write: the result is merged again, the document is not fetched again
    g.resolved_imports()
    assert len(loader.calls) == 1
    g.remove((n("x"), n("p"), n("y")))
    g.resolved_imports()
    assert len(loader.calls) == 1
    g.clear_imports_cache()  # the explicit reload
    g.resolved_imports()
    assert len(loader.calls) == 2


def test_parse_that_adds_an_import_invalidates():
    loader = Loader({n("lib"): ontology(n("lib"), FACT), n("lib2"): ontology(n("lib2"), (n("e"), n("p"), n("f")))})
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    assert (n("e"), n("p"), n("f")) not in g.resolved_imports()
    g.parse(data=f"<{EX}root> <{OWL}imports> <{EX}lib2> .", format="turtle")
    assert (n("e"), n("p"), n("f")) in g.resolved_imports()


def test_clear_invalidates_and_drops_the_imports():
    g = importing(n("lib"), imports_loader=as_test_loader(lib()))
    assert g.resolved_imports()
    g.clear()
    assert g.resolved_imports() == frozenset()


def test_loader_set_after_the_fact_applies_at_next_consumption():
    g = importing(n("lib"))
    with pytest.raises(ExecutionError):
        g.resolved_imports()
    g.imports_loader = as_test_loader(lib())
    assert FACT in g.resolved_imports()
    g.imports_loader = None  # the cache is keyed by the loader: no stale answer
    with pytest.raises(ExecutionError):
        g.resolved_imports()


def test_a_failure_is_not_cached_and_a_later_loader_works():
    loader = Loader({})
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    for _ in range(2):
        with pytest.raises(ExecutionError):
            g.resolved_imports()
    assert len(loader.calls) == 2
    loader.graphs[n("lib")] = ontology(n("lib"), FACT)
    assert FACT in g.resolved_imports()


def test_clear_imports_cache_loads_again():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    g.resolved_imports()
    assert g.clear_imports_cache() is g
    g.resolved_imports()
    assert len(loader.calls) == 2


def test_unresolved_error_names_the_iris():
    g = importing(n("lib"), n("missing"), imports_loader=as_test_loader(lib()))
    with pytest.raises(ExecutionError) as e:
        g.resolved_imports()
    assert e.value.kind == "import" and e.value.unresolved == (n("missing"),)
    assert "imports_loader" in str(e.value)


def test_loader_that_raises_is_wrapped():
    def boom(iri):
        raise OSError("down")

    g = importing(n("lib"), imports_loader=as_test_loader(boom))
    with pytest.raises(ExecutionError) as e:
        g.resolved_imports()
    assert e.value.kind == "import" and isinstance(e.value.__cause__, OSError)


def test_cycle_ends():
    a, b = n("a-ont"), n("b-ont")
    loader = Loader({a: ontology(a, (a, IMPORTS, b)), b: ontology(b, (b, IMPORTS, a))})
    g = importing(a, imports_loader=as_test_loader(loader))
    got = g.resolved_imports()
    assert (b, IMPORTS, a) in got and sorted(loader.calls, key=str) == [a, b]


def test_a_graph_that_does_not_follow_its_imports_reads_and_checks_none_of_them():
    from starlayer.graph import ENTAILMENT

    g = importing(n("missing"))  # follow_imports is False by default: no loader needed, nothing raised
    assert entail(g, ENTAILMENT.RDFS).infer(mode="delta") is not None
    assert g.query("ASK { ?s ?p ?o }").askAnswer


def test_builtin_import_needs_no_loader():
    g = importing(ox.NamedNode("http://www.w3.org/ns/shacl#"))
    assert g.resolved_imports() == frozenset()


def test_copies_and_set_operations_keep_the_setting():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader), follow_imports=False)
    for c in (g.copy(), copy.copy(g), copy.deepcopy(g), g + StarGraph(), g - StarGraph(), g.empty_like()):
        assert c.imports_loader is as_test_loader(loader)
    ig = importing(n("lib"), follow_imports=True)
    assert ig.copy().follow_imports and (ig + StarGraph()).follow_imports
    assert (StarGraph() + g).imports_loader is None  # the left operand's setting


def test_pickle_keeps_the_flag_and_the_loader():
    loader = StarLoader(timeout=11)
    g = importing(n("lib"), imports_loader=loader, follow_imports=True)
    h = pickle.loads(pickle.dumps(g))
    assert h.follow_imports is True and h.imports_loader.to_dict() == loader.to_dict()
    ds = StarDataset(imports_loader=loader, follow_imports=True)
    d2 = pickle.loads(pickle.dumps(ds))
    assert d2.follow_imports is True and d2.imports_loader.to_dict() == loader.to_dict()


def test_dataset_views_and_copies_carry_the_setting():
    loader = lib()
    ds = StarDataset(imports_loader=as_test_loader(loader))
    assert ds.copy().imports_loader is as_test_loader(loader)
    assert ds.graph("urn:g:1").imports_loader is as_test_loader(loader)
    assert ds.default_graph.imports_loader is as_test_loader(loader)
    assert all(g.imports_loader is as_test_loader(loader) for g in ds.graphs())
    assert ds.to_graph().imports_loader is as_test_loader(loader)


def test_dataset_union_reads_all_graphs_and_default_only_otherwise():
    for union, expect_load in ((True, True), (False, False)):
        loader = lib()
        ds = StarDataset(default_union=union, imports_loader=as_test_loader(loader))
        ds.graph("urn:g:1").add((n("root"), IMPORTS, n("lib")))
        if expect_load:
            assert FACT in ds.resolved_imports()
        else:
            assert ds.resolved_imports() == frozenset()
        # the named graph's own view always resolves its own imports
        assert FACT in ds.graph("urn:g:1").resolved_imports()


def test_a_named_graph_is_resolved_per_graph():
    loader = lib()
    ds = StarDataset(imports_loader=as_test_loader(loader))
    ds.graph("urn:g:1").add((n("root"), IMPORTS, n("lib")))
    ds.graph("urn:g:2").add((n("other"), n("p"), n("q")))
    assert ds.graph("urn:g:2").resolved_imports() == frozenset()
    assert FACT in ds.graph("urn:g:1").resolved_imports()


def test_resolve_imports_uses_the_graphs_own_loader_and_needs_follow_imports():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    with pytest.raises(ExecutionError, match="follow_imports=False") as caught:
        g.resolve_imports()  # an import is found and the graph does not follow its imports
    assert caught.value.kind == "import" and caught.value.unresolved == (n("lib"),)
    assert StarGraph().resolve_imports() is not None  # nothing to resolve: no error whatever the setting
    g.follow_imports = True
    assert FACT in set(g.resolve_imports().triples((None, None, None)))
    other = Loader({n("lib"): ontology(n("lib"), (n("c"), n("p"), n("d")))})
    g.imports_loader = as_test_loader(other)  # the loader belongs to the graph: change it there
    assert (n("c"), n("p"), n("d")) in set(g.resolve_imports().triples((None, None, None)))
    with pytest.raises(TypeError):
        g.resolve_imports(imports_loader=as_test_loader(loader))  # not a parameter of the call
    full = g.resolve_imports()
    assert full.imports_loader is as_test_loader(other)


def test_two_wrappers_of_one_store_share_the_cache_per_loader():
    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    h = StarGraph(g.store, imports_loader=as_test_loader(loader))
    g.resolved_imports()
    h.resolved_imports()
    assert len(loader.calls) == 1
    h2 = StarGraph(g.store, imports_loader=as_test_loader(lib()))  # another loader is another answer
    h2.resolved_imports()
    assert len(loader.calls) == 1


def test_threads_asking_together_load_once():
    from concurrent.futures import ThreadPoolExecutor

    loader = lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader))
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: g.resolved_imports(), range(16)))
    assert all(r == results[0] for r in results) and len(loader.calls) == 1


# ---- follow_imports is a plain bool -------------------------------------------------------------------------------------

@pytest.mark.parametrize("make", [StarGraph, StarDataset])
def test_follow_imports_accepts_true_and_false(make):
    for value in (True, False):
        assert make(follow_imports=value).follow_imports is value
        obj = make()
        obj.follow_imports = value
        assert obj.follow_imports is value


@pytest.mark.parametrize("make", [StarGraph, StarDataset])
@pytest.mark.parametrize("bad", ["no", 1, 0, "", [], object(), None])
def test_follow_imports_refuses_anything_else_without_coercion(make, bad):
    with pytest.raises(TypeError, match="follow_imports"):
        make(follow_imports=bad)
    obj = make(follow_imports=True)
    with pytest.raises(TypeError, match="follow_imports"):
        obj.follow_imports = bad
    assert obj.follow_imports is True  # a refused value leaves the setting as it was


def test_the_value_survives_copy_pickle_and_dataset_views():
    for value in (True, False):
        g = StarGraph(follow_imports=value)
        assert g.copy().follow_imports is value and copy.deepcopy(g).follow_imports is value
        assert pickle.loads(pickle.dumps(g)).follow_imports is value
        ds = StarDataset(follow_imports=value)
        assert ds.copy().follow_imports is value and pickle.loads(pickle.dumps(ds)).follow_imports is value
        assert ds.default_graph.follow_imports is value and ds.to_graph().follow_imports is value


def test_the_graph_value_decides_for_the_data_graph():
    from starlayer.graph import ENTAILMENT, StarEntailment

    unset = StarEntailment(ENTAILMENT.RDFS)
    following = importing(n("missing"), follow_imports=True)
    with pytest.raises(ExecutionError) as e:
        entail(following, unset).infer(mode="delta")
    assert e.value.kind == "import"
    assert entail(importing(n("missing")), unset).infer(mode="delta") is not None  # a graph that does not follow reads nothing
    following.follow_imports = False
    assert entail(following, unset).infer(mode="delta") is not None  # nothing is loaded or checked


def test_the_entailment_objects_import_settings_never_reach_the_data_graph():
    from starlayer.graph import ENTAILMENT, StarEntailment

    skip = StarEntailment(ENTAILMENT.RDFS, follow_imports=False)
    with pytest.raises(ExecutionError) as e:
        entail(importing(n("missing"), follow_imports=True), skip).infer(mode="delta")  # the object's follow_imports=False does not skip them
    assert e.value.kind == "import"
    loader, other = lib(), lib()
    g = importing(n("lib"), imports_loader=as_test_loader(loader), follow_imports=True)
    assert entail(g, StarEntailment(ENTAILMENT.RDFS, imports_loader=as_test_loader(other))).infer(mode="delta") is not None
    assert loader.calls == [n("lib")] and other.calls == []


def test_resolved_imports_is_explicit_and_does_not_read_follow_imports():
    for follow in (True, False):
        g = importing(n("lib"), imports_loader=as_test_loader(lib()), follow_imports=follow)
        assert FACT in g.resolved_imports()


def test_the_loader_annotation_is_the_one_of_star_entailment():
    from starlayer.graph import StarEntailment

    loader_hint = StarGraph.imports_loader.fget.__annotations__["return"]
    entailment_hint = StarEntailment.__init__.__annotations__["imports_loader"]
    assert loader_hint == entailment_hint == "StarLoader | None"
