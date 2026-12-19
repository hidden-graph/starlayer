"""``parse_term`` reads a prefixed name with ``prefixes``, then ``DEFAULT_PREFIX_SET``; neither is changed."""

from __future__ import annotations

import pytest
from starlayer.errors import FormatError
from starlayer.graph import DEFAULT_PREFIX_SET, NamedNode, StarPrefixSet, parse_term

_EX = "http://example.org/"


@pytest.fixture
def defaults():
    earlier = dict(DEFAULT_PREFIX_SET)
    DEFAULT_PREFIX_SET.set_prefixes({"ex": _EX})
    yield
    DEFAULT_PREFIX_SET.set_prefixes(earlier)


def test_a_name_in_the_default_set_needs_no_prefixes(defaults):
    assert parse_term("ex:a") == NamedNode(_EX + "a")


def test_prefixes_win_over_the_defaults(defaults):
    assert parse_term("ex:a", {"ex": "http://other.example/"}) == NamedNode("http://other.example/a")
    assert parse_term("ex:a", StarPrefixSet({"ex": "http://other.example/"})) == NamedNode("http://other.example/a")


def test_a_typed_literal_uses_the_defaults(defaults):
    DEFAULT_PREFIX_SET.bind("xsd", "http://www.w3.org/2001/XMLSchema#")
    assert parse_term('"4"^^xsd:integer').datatype.value.endswith("#integer")


def test_a_name_in_neither_is_an_error():
    with pytest.raises(FormatError):
        parse_term("nope:a")


def test_nothing_is_written(defaults):
    before = dict(DEFAULT_PREFIX_SET)
    given = {"z": "http://z/"}
    parse_term("z:a", given)
    assert dict(DEFAULT_PREFIX_SET) == before and given == {"z": "http://z/"}
