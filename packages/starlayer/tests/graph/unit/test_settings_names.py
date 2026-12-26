"""Every object has a public ``SETTINGS``: the names of its settings, readable on an instance, assignable where the object allows it, accepted by ``copy()`` where
``copy`` takes changes; an unknown name stays the existing error; ``help()`` of the class mentions ``SETTINGS``."""

from __future__ import annotations

import pytest

from starlayer.graph import StarDataset, StarEntailment, StarGraph, StarLoader, StarPrefixSet
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRuleSet

SHAPES = "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://e/> . ex:S a sh:NodeShape ; sh:targetClass ex:C ."


def objects():
    shapes = StarGraph().parse(data=SHAPES, format="turtle")
    return [
        StarGraph(), StarDataset(), StarQuery("SELECT * WHERE { ?s ?p ?o }"), StarRuleSet("RULE { ?s a <http://e/D> } WHERE { ?s a <http://e/C> }"),
        StarShacl(shapes), StarEntailment(), StarPrefixSet({"ex": "http://e/"}), StarLoader(),
    ]


def ids(items):
    return [type(x).__name__ for x in items]


@pytest.mark.parametrize("obj", objects(), ids=ids(objects()))
def test_settings_is_a_tuple_of_names_readable_on_an_instance(obj):
    assert isinstance(type(obj).SETTINGS, tuple) and type(obj).SETTINGS and len(set(type(obj).SETTINGS)) == len(type(obj).SETTINGS)
    for name in type(obj).SETTINGS:
        if isinstance(obj, StarPrefixSet):
            assert dict(obj) == {"ex": "http://e/"}  # the setting is the bindings themselves
        else:
            getattr(obj, name)


@pytest.mark.parametrize("obj", objects(), ids=ids(objects()))
def test_a_setting_assigned_back_its_own_value_works_where_assignment_is_allowed(obj):
    assigned = 0
    for name in type(obj).SETTINGS:
        if isinstance(obj, StarPrefixSet):
            continue
        value = getattr(obj, name)
        try:
            setattr(obj, name, value)
        except AttributeError:
            continue  # a read-only setting (a query's base, a loader's or entailment's own checks name it); not assignable here
        assigned += 1
        assert getattr(obj, name) == value or getattr(obj, name) is value or name in ("entailment", "prefixes", "custom_functions")
    if not isinstance(obj, (StarPrefixSet,)):
        assert assigned >= 1


@pytest.mark.parametrize("obj", [o for o in objects() if hasattr(o, "copy") and not isinstance(o, (StarGraph, StarDataset, StarPrefixSet))],
                         ids=lambda o: type(o).__name__)
def test_copy_accepts_every_name_in_settings(obj):
    for name in type(obj).SETTINGS:
        copy = obj.copy(**{name: getattr(obj, name)})
        assert type(copy) is type(obj)


@pytest.mark.parametrize("obj", [o for o in objects() if not isinstance(o, (StarGraph, StarDataset, StarPrefixSet))], ids=lambda o: type(o).__name__)
def test_an_unknown_name_is_still_the_existing_type_error(obj):
    with pytest.raises(TypeError, match="no_such_setting"):
        obj.copy(no_such_setting=1)


@pytest.mark.parametrize("cls", [type(o) for o in objects()], ids=lambda c: c.__name__)
def test_help_of_the_class_mentions_settings(cls):
    text = cls.help().text
    assert "SETTINGS" in text and "SETTINGS" in (cls.__doc__ or "")
    names = cls.SETTINGS
    assert all(isinstance(n, str) for n in names)


def test_the_private_duplicates_are_gone():
    import starlayer.graph.entailment.star_entailment as se

    assert not hasattr(se, "SETTINGS") and StarEntailment.SETTINGS == ("regimes", "ont_graph", "engine", "timeout", "imports_loader", "follow_imports")
    assert StarQuery.SETTINGS[0] == "base" and StarRuleSet.SETTINGS[0] == "base"
    assert {"imports_loader", "follow_imports", "entailment", "prefixes"} == set(StarGraph.SETTINGS) == set(StarDataset.SETTINGS)
    assert {"shacl_graph", "scoring_graph", "implemented", "entailment", "imports_loader", "follow_imports", "abort_on_first", "per"} <= set(StarShacl.SETTINGS)
