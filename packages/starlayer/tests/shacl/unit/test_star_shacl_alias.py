"""``StarShaclSchema`` is the deprecated alias of ``StarShacl``."""

import importlib

import pytest
import starlayer
import starlayer.shacl
import starlayer.shacl.validator
from starlayer.shacl import StarShacl

pytestmark = pytest.mark.shacl

MESSAGE = "StarShaclSchema is renamed StarShacl"
MODULES = ["starlayer", "starlayer.shacl", "starlayer.shacl.validator"]


@pytest.mark.parametrize("module_name", MODULES)
def test_alias_warns_and_is_the_same_class(module_name):
    module = importlib.import_module(module_name)
    with pytest.warns(DeprecationWarning, match=MESSAGE) as record:
        alias = module.StarShaclSchema
    assert alias is StarShacl
    assert record[0].filename == __file__


def test_from_import_warns():
    with pytest.warns(DeprecationWarning, match=MESSAGE):
        from starlayer.shacl import StarShaclSchema
    assert issubclass(StarShaclSchema, StarShacl)
    from starlayer.graph import StarGraph

    assert isinstance(StarShacl(StarGraph()), StarShaclSchema)


def test_alias_is_not_in_all_but_the_new_name_is():
    assert "StarShaclSchema" not in starlayer.shacl.__all__
    assert "StarShacl" in starlayer.shacl.__all__
    assert "StarShaclSchema" not in starlayer.__all__
    assert "StarShacl" in starlayer.__all__


def test_unknown_attribute_still_raises():
    with pytest.raises(AttributeError):
        starlayer.shacl.NoSuchName  # noqa: B018


def test_validate_through_the_new_name():

    from starlayer.graph import StarGraph


    shapes = StarGraph()
    shapes.parse(
        data="""
        @prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ex: <http://example.org/> .
        ex:S a sh:NodeShape ; sh:targetClass ex:P ;
          sh:property [ sh:path ex:name ; sh:minCount 1 ] .
        """,
        format="turtle",
    )
    data = StarGraph()
    data.parse(data="@prefix ex: <http://example.org/> . ex:a a ex:P . ex:b a ex:P ; ex:name 'b' .", format="turtle")
    result = StarShacl(source=shapes).validate(data)
    assert result.conforms is False
