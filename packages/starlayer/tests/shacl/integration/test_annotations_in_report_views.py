"""``sh:resultAnnotation`` values show in ``ValidationReport.results.to_table()`` (a column for each property) and in the ``report_text`` of the result."""

from __future__ import annotations

from starlayer.graph import StarGraph
from starlayer.graph.qnames import JsonTerms
from starlayer.shacl import validate

_P = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
_SHAPES = _P + """
ex:Pf sh:declare [ sh:prefix "ex" ; sh:namespace "http://example.org/" ] .
ex:S a sh:NodeShape ; sh:targetNode ex:bob ; sh:sparql [
  sh:prefixes ex:Pf ;
  sh:select "SELECT $this ?a WHERE { $this ex:score ?a FILTER(?a < 50) }" ;
  sh:resultAnnotation [ sh:annotationProperty ex:reportedScore ; sh:annotationVarName "a" ] ,
                      [ sh:annotationProperty ex:reviewedBy ; sh:annotationValue "ops" ] ] .
"""


def _report(shapes: str = _SHAPES):
    s, d = StarGraph(), StarGraph()
    s.parse(data=shapes, format="turtle")
    d.parse(data=_P + "ex:bob ex:score 20 .", format="turtle")
    return validate(data_graph=d, shacl_graph=s)


def test_the_table_has_a_column_for_each_annotation_property() -> None:
    header, _rule, row = _report().results.to_table().splitlines()[:3]
    assert header.split()[-2:] == ["ex:reportedScore", "ex:reviewedBy"]
    assert row.split()[-2:] == ["20", "ops"]


def test_annotations_false_leaves_the_columns_out() -> None:
    assert _report().results.to_table(annotations=False).splitlines()[0].split() == ["severity", "focus", "path", "value", "component", "message"]


def test_a_report_without_annotations_has_the_six_columns() -> None:
    plain = _SHAPES.replace(
        ' ,\n                      [ sh:annotationProperty ex:reviewedBy ; sh:annotationValue "ops" ] ] .', " ] ."
    ).replace("  sh:resultAnnotation [ sh:annotationProperty ex:reportedScore ; sh:annotationVarName \"a\" ]", "")
    assert _report(plain).results.to_table().splitlines()[0].split()[-1] == "message"


def test_the_report_text_lists_the_annotations() -> None:
    lines = [line.strip() for line in _report().report_text.splitlines()]
    assert 'Annotation: ex:reportedScore 20' in lines and 'Annotation: ex:reviewedBy "ops"' in lines


def test_text_writes_each_whole_iri_a_prefix_fits_as_a_prefixed_name() -> None:
    terms = JsonTerms({"ex": "http://example.org/"})
    assert terms.text("http://example.org/bob scored <http://example.org/a>, not http://other.example/x.") == "ex:bob scored ex:a, not http://other.example/x."


def _annotated(annotation: str) -> str:
    return _SHAPES.split("  sh:resultAnnotation")[0] + f"  sh:resultAnnotation {annotation} ] .\n"


def test_the_variable_defaults_to_the_local_name_of_the_property() -> None:
    shapes = _annotated("[ sh:annotationProperty ex:a ]").replace("SELECT $this ?a WHERE", "SELECT $this ?a WHERE")
    assert _report(shapes).results.to_table().splitlines()[2].split()[-1] == "20"


def test_the_fixed_value_is_used_where_the_variable_is_unbound() -> None:
    shapes = _annotated('[ sh:annotationProperty ex:nope ; sh:annotationVarName "unbound" ; sh:annotationValue "fallback" ]')
    assert _report(shapes).results.to_table().splitlines()[2].split()[-1] == "fallback"


def test_a_bound_variable_wins_over_the_fixed_value() -> None:
    shapes = _annotated('[ sh:annotationProperty ex:s ; sh:annotationVarName "a" ; sh:annotationValue "fallback" ]')
    assert _report(shapes).results.to_table().splitlines()[2].split()[-1] == "20"
