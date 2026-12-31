"""Four shapes-about-shapes checks (GitHub issues #187, #188, #189, #200): two namespaces for one prefix on one holder of
``sh:declare`` (Violation), a prefix or namespace that cannot make a valid ``PREFIX`` line (Warning), a minimum above its
maximum (Warning), two values of ``sh:name`` / ``sh:description`` / ``sh:message`` in one language (Info, because the
Recommendation says "should" and a Warning would make a valid shapes graph invalid). Each is paired with graphs it must leave alone."""

from __future__ import annotations

import pytest
from starlayer.graph import StarGraph as Graph
from starlayer.shacl import ShapeError, meta_validate

PRE = (
    "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    "@prefix shnex: <http://www.w3.org/ns/shacl-node-expr#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> . "
)


def _declarations(*pairs: tuple[str, str]) -> str:
    body = "".join(f"ex:D{i} a sh:PrefixDeclaration ; sh:prefix {p} ; sh:namespace {n} . " for i, (p, n) in enumerate(pairs))
    return body + "ex:H sh:declare " + ", ".join(f"ex:D{i}" for i in range(len(pairs))) + " ."


def _problems(ttl: str) -> tuple[str, ...]:
    """The problems that make the shapes graph invalid; empty when it is valid."""
    try:
        meta_validate(shacl_graph=Graph().parse(data=PRE + ttl, format="turtle"))
    except ShapeError as error:
        assert error.kind == "meta"
        return tuple(error.problems)
    return ()


def _report(ttl: str) -> str:
    return meta_validate(shacl_graph=Graph().parse(data=PRE + ttl, format="turtle")).report_text


A = '"http://one.example/"^^xsd:anyURI'
B = '"http://two.example/"^^xsd:anyURI'


def test_one_prefix_with_two_namespaces_is_a_violation() -> None:
    problems = _problems(_declarations(('"d"', A), ('"d"', B)))
    assert problems == ("ex:H: The prefix d is declared with two different namespaces (http://one.example/ and http://two.example/) by this node (the shapes graph is ill-formed).",)


@pytest.mark.parametrize(
    "ttl",
    [
        _declarations(('"d"', A), ('"e"', B)),
        _declarations(('"d"', A), ('"d"', '"http://one.example/"')),  # one namespace, written two ways
        _declarations(('"d"', A), ('"d"', B)) + " ex:H sh:deactivated true .",  # a deactivated holder
    ],
)
def test_declarations_that_agree_pass(ttl: str) -> None:
    assert _problems(ttl) == ()


@pytest.mark.parametrize("prefix", ['"bad prefix"', '"1a"', '"a."', '"a:b"'])
def test_an_unparseable_prefix_is_a_warning(prefix: str) -> None:
    (problem,) = _problems(_declarations((prefix, A)))
    assert problem.startswith("Warning: ex:D0: The prefix ") and "cannot be used in a SPARQL PREFIX line" in problem


@pytest.mark.parametrize("namespace", ['"not a namespace"', '"relative/path"', '"http://x.example/a b"^^xsd:anyURI'])
def test_a_namespace_that_is_not_an_absolute_iri_is_a_warning(namespace: str) -> None:
    (problem,) = _problems(_declarations(('"p"', namespace)))
    assert problem.startswith("Warning: ex:D0: The namespace ") and "is not an absolute IRI" in problem


@pytest.mark.parametrize("prefix", ['""', '"a"', '"a.b-c_1"', '"été"', '"A1"'])
def test_prefixes_the_grammar_accepts_pass(prefix: str) -> None:
    assert _problems(_declarations((prefix, A), ('"u"', '"urn:x:y"'), ('"h"', '"http://x.example/#"'))) == ()


@pytest.mark.parametrize(
    ("body", "names"),
    [
        ("sh:minCount 3 ; sh:maxCount 1", ("sh:minCount (3) and sh:maxCount (1)",)),
        ("sh:qualifiedMinCount 4 ; sh:qualifiedMaxCount 2 ; sh:qualifiedValueShape [ sh:class ex:C ]", ("sh:qualifiedMinCount (4) and sh:qualifiedMaxCount (2)",)),
        ("sh:minLength 5 ; sh:maxLength 2", ("sh:minLength (5) and sh:maxLength (2)",)),
        ("sh:minInclusive 5 ; sh:maxInclusive 1", ("sh:minInclusive (5) and sh:maxInclusive (1)",)),
        ("sh:minExclusive 5 ; sh:maxInclusive 5", ("sh:minExclusive (5) and sh:maxInclusive (5)",)),
        ("sh:minInclusive 5 ; sh:maxExclusive 5", ("sh:minInclusive (5) and sh:maxExclusive (5)",)),
        ("sh:minInclusive '2021-01-01'^^xsd:date ; sh:maxInclusive '2020-01-01'^^xsd:date", ("sh:minInclusive (2021-01-01) and sh:maxInclusive (2020-01-01)",)),
    ],
)
def test_a_minimum_above_its_maximum_is_a_warning(body: str, names: tuple[str, ...]) -> None:
    (problem,) = _problems(f"ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; {body} ] .")
    assert problem.startswith("Warning: ") and names[0] in problem and "leave an empty range, so no value can conform." in problem


@pytest.mark.parametrize(
    "body",
    [
        "sh:minCount 1 ; sh:maxCount 1",
        "sh:minCount 0 ; sh:maxCount 3 ; sh:minLength 1 ; sh:maxLength 1 ; sh:minInclusive 5 ; sh:maxInclusive 5",
        "sh:minExclusive 5 ; sh:maxExclusive 6",
        "sh:minCount [ shnex:pathValues ex:least ] ; sh:maxCount 1",  # a node expression is not comparable (Dynamic SHACL)
        "sh:minCount 5 ; sh:maxCount [ shnex:pathValues ex:most ]",
        "sh:minInclusive 5 ; sh:maxInclusive 'a'",  # types that do not compare
        "sh:minExclusive 5 ; sh:maxExclusive '2020-01-01'^^xsd:date",
        "sh:deactivated true ; sh:minCount 3 ; sh:maxCount 1",
    ],
)
def test_ranges_that_can_be_satisfied_or_are_not_comparable_pass(body: str) -> None:
    assert _problems(f"ex:S a sh:NodeShape ; sh:property [ sh:path ex:p ; {body} ] .") == ()


@pytest.mark.parametrize(
    "body",
    ["sh:name \"Alter\"@en, \"Age\"@en", "sh:name \"Alter\"@en, \"Age\"@EN", "sh:description \"a\"@de, \"b\"@de", "sh:message \"a\"@en, \"b\"@en"],
)
def test_two_values_in_one_language_is_an_info_note_that_does_not_invalidate(body: str) -> None:
    ttl = f"ex:S a sh:NodeShape ; {body} ."
    assert _problems(ttl) == ()
    report = _report(ttl)
    assert "Info" in report and "has two values in the language" in report and "one value per language" in report


@pytest.mark.parametrize(
    "body",
    [
        'sh:name "Alter"@de, "Age"@en',
        'sh:name "a", "b"',  # untagged strings are not a language (as sh:uniqueLang)
        'sh:name "a", "a"@en',
        'sh:message "a"@en, "b"@fr',
        'sh:deactivated true ; sh:name "a"@en, "b"@en',
    ],
)
def test_one_value_per_language_has_no_note(body: str) -> None:
    ttl = f"ex:S a sh:NodeShape ; {body} ."
    assert _problems(ttl) == ()
    assert "has two values" not in _report(ttl)
