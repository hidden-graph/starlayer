"""Help carried by the objects: StarGraph.help(), StarGraph.query.help() (prototype on query and parse)."""

import inspect

import pytest

from starlayer import StarDataset, StarGraph
from starlayer.help import GROUP_ORDER, Help, documented, help_of


def test_a_decorated_method_has_help_from_its_docstring_and_the_decorator():
    h = StarGraph.query.help()
    assert isinstance(h, Help) and h.name == "query"
    assert h.summary.startswith("Run SPARQL") and h.summary.endswith("as it is.")
    assert h.see == "03.01" and "g.query(" in h.example
    assert "(query" in h.signature and "self" not in h.signature


def test_help_is_reached_from_an_instance_too():
    assert StarGraph().parse.help().name == "parse"


def test_the_class_help_lists_the_public_methods_one_line_each():
    h = StarGraph.help()
    names = {m.name.rsplit(".", 1)[-1] for m in h.members}
    assert {"query", "parse", "serialize", "update"} <= names and not any(n.startswith("_") for n in names)
    assert "query" in h.text and h.to_dict()["members"]
    assert StarDataset.help().name == "StarDataset"


def test_a_method_with_no_decorator_still_has_help_from_its_docstring():
    def plain(a):
        """Do a thing. More about it."""

    h = help_of(plain)
    assert h.name == "plain" and h.summary == "Do a thing." and h.see is None and h.group is None


def test_the_decorator_leaves_the_method_unchanged():
    @documented(see="x", example="f()")
    def f(self, a, *, b=1):
        """Add."""
        return a + b

    assert f(None, 1, b=2) == 3 and f.help().to_dict()["see"] == "x"


def _documented_methods():
    return [m for cls in (StarGraph, StarDataset) for _, m in inspect.getmembers(cls, inspect.isfunction) if hasattr(m, "_help_extra")]


def _documented_things():
    import starlayer
    import starlayer.graph
    import starlayer.shacl

    things = {}
    for module in (starlayer, starlayer.shacl, starlayer.graph):
        for name in getattr(module, "__all__", []):
            obj = getattr(module, name, None)
            if inspect.isfunction(obj) and hasattr(obj, "_help_extra"):
                things[name] = obj
            elif inspect.isclass(obj):
                for member_name, member in inspect.getmembers(obj, inspect.isfunction):
                    if hasattr(member, "_help_extra"):
                        things[f"{name}.{member_name}"] = member
    return things


def test_some_documented_things_have_an_example():
    assert sum(1 for t in _documented_things().values() if t._help_extra.get("example")) >= 8


@pytest.mark.parametrize("name", sorted(n for n, t in _documented_things().items() if t._help_extra.get("example")))
def test_every_example_runs_as_it_stands(name):
    exec(_documented_things()[name].help().example, {"g": StarGraph()})  # noqa: S102


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
def test_every_public_method_and_setting_has_a_group_and_a_description(cls):
    members = cls.help().members
    assert members
    assert [m.name for m in members if not m.group] == [] and [m.name for m in members if m.summary.startswith("(no description")] == []


def test_one_group_can_be_asked_for():
    h = StarGraph.help("Find and extract")
    assert {m.name.rsplit(".", 1)[-1] for m in h.members} == {"cbd", "profile", "relevant_subgraph", "transitive_objects", "transitive_subjects"}
    with pytest.raises(ValueError, match="no group.*Change.*Read"):
        StarGraph.help("Nope")


def test_the_graph_groups_are_the_shared_vocabulary_in_order():
    assert StarGraph.help().group_order == GROUP_ORDER == (
        "Read", "Find and extract", "Change", "Parse and write", "Run a configuration", "Query and infer", "Prefixes", "Imports", "Settings", "As data")
    shown = [name for name in StarGraph.help().text.splitlines() if name.startswith("  ") and not name.startswith("   ")]
    assert [n.strip() for n in shown if n.strip() in GROUP_ORDER] == [g for g in GROUP_ORDER if g in {m.group for m in StarGraph.help().members}]


def _classes_with_help():
    import importlib
    import pkgutil
    import sys

    import starlayer

    for info in pkgutil.walk_packages(starlayer.__path__, "starlayer."):
        try:
            importlib.import_module(info.name)
        except Exception:  # noqa: BLE001 - an optional dependency that is not installed
            continue
    found = {}
    for module in list(sys.modules.values()):
        if getattr(module, "__name__", "").startswith("starlayer"):
            for obj in vars(module).values():
                if inspect.isclass(obj) and obj.__module__.startswith("starlayer") and "_help_groups" in vars(obj):
                    found[obj] = None
    return sorted([*found, StarGraph, StarDataset], key=lambda c: c.__qualname__)


def test_a_class_that_uses_groups_puts_every_member_in_one_of_its_groups():
    """Every documented member of a class with groups has a group; the groups are the shared vocabulary plus at most three of the class's own."""
    from starlayer.help import class_help

    checked = []
    for cls in _classes_with_help():
        declared = tuple(getattr(cls, "_help_groups", ()) or ())
        if not declared and cls not in (StarGraph, StarDataset):
            continue
        checked.append(cls.__name__)
        declared = declared or GROUP_ORDER  # the graph classes take the shared vocabulary itself
        members = class_help(cls).members
        assert [m.name for m in members if not m.group] == [], cls.__name__
        assert {m.group for m in members} <= set(declared), (cls.__name__, {m.group for m in members} - set(declared))
        domain = [g for g in declared if g not in GROUP_ORDER and g != "Kinds"]
        assert len(domain) <= 3, (cls.__name__, domain)
        shared = [g for g in declared if g in GROUP_ORDER]
        assert shared == [g for g in GROUP_ORDER if g in shared], (cls.__name__, "shared groups out of order")
    assert {"StarGraph", "StarDataset", "StarQuery", "StarRuleSet", "StarEntailment", "StarShaclProcessor", "StarPrefixSet", "StarForm"} <= set(checked)


def _exported_classes():
    import starlayer
    import starlayer.graph
    import starlayer.shacl
    import starlayer.sparql

    found = {}
    for module in (starlayer, starlayer.shacl, starlayer.graph, starlayer.sparql):
        for name in getattr(module, "__all__", []):
            obj = getattr(module, name, None)
            if inspect.isclass(obj) and obj.__module__.startswith("starlayer") and not issubclass(obj, BaseException):
                found[name] = obj
    return found


NO_HELP: set[str] = set()


@pytest.mark.parametrize("name", sorted(set(_exported_classes()) - NO_HELP))
def test_every_exported_class_has_help_and_every_member_is_described(name):
    cls = _exported_classes()[name]
    h = cls.help()
    assert h.name == name and h.summary
    assert [m.name for m in h.members if m.summary.startswith("(no description")] == []
    assert h.to_dict()["name"] == name and h.text


def _exported_functions():
    import starlayer.graph
    import starlayer.shacl
    import starlayer.sparql

    return {f"{m.__name__}.{n}": getattr(m, n) for m in (starlayer.shacl, starlayer.graph, starlayer.sparql) for n in m.__all__ if inspect.isfunction(getattr(m, n, None))}


@pytest.mark.parametrize("name", sorted(_exported_functions()))
def test_every_exported_function_has_help(name):
    function = _exported_functions()[name]
    h = function.help()
    assert h.name == function.__name__ and h.summary and not h.summary.startswith("(no")


def test_the_index_lists_every_exported_class_and_function_by_area():
    import starlayer

    index = starlayer.help_index()
    names = {m.name for m in index.members}
    assert set(_exported_classes()) <= names, "every exported class is in it"
    assert {"StarGraph", "StarShaclProcessor", "validate", "check_query"} <= names
    assert {m.group for m in index.members} == {"Graphs and datasets", "SHACL", "SPARQL"}
    assert "validate" in index.text and index.to_dict()["members"]


def test_the_sibling_packages_functions_have_help():
    pytest.importorskip("starlayer_kg")
    import starlayer_kg

    assert starlayer_kg.load.help().summary and starlayer_kg.path.help().summary and starlayer_kg.build_info.help().summary
    reasoning = pytest.importorskip("starlayer_reasoning")
    assert reasoning.owl_rl_delta.help().see == "02.06" and reasoning.owl_direct_delta.help().see == "02.07"


@pytest.mark.parametrize("name", ["ExecutionError", "ShapeError", "FormatError", "EndpointError"])
def test_an_error_class_lists_its_kinds(name):
    from starlayer import errors

    cls = getattr(errors, name)
    h = cls.help()
    kinds = {m.name.split(".")[1] for m in h.members if m.group == "Kinds"}
    assert kinds == set(cls.KINDS) and all(m.summary for m in h.members)


def test_help_as_data_follows_the_to_dict_and_to_json_rule():
    """``to_dict()`` is plain Python values; ``to_json()`` is the same data as JSON text (indented by default), as on the other objects."""
    import json

    h = StarGraph.parse.help()
    assert isinstance(h.to_dict(), dict) and isinstance(h.to_json(), str)
    assert json.loads(h.to_json()) == h.to_dict()
    assert h.to_json().startswith("{\n  ")
    assert h.to_json(indent=None).startswith('{"name"')
    members = StarGraph.help().to_dict()["members"]
    assert isinstance(members, list) and all(isinstance(m, dict) for m in members)


def test_printed_help_marks_code_with_single_backticks_and_the_data_keeps_the_docstring():
    """The docstrings write code as ``name``; ``text`` prints it as `name`, and ``to_dict()`` keeps the docstring text."""
    h = StarGraph.infer.help()
    assert "``" in h.to_dict()["summary"] + h.to_dict()["detail"]
    assert "``" not in h.text.split("Example:")[0]
    assert "`entailment`" in h.text
    assert "``" not in StarGraph.help().text
