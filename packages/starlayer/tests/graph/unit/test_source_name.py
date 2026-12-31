"""What a processor object holds is its ``source``: ``StarQuery.source`` and ``StarRules.source`` (the text), ``StarShacl.source`` (the shapes graph). The old names are gone."""

from __future__ import annotations

import pytest

from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl
from starlayer.sparql import StarQuery, StarRules

RULES = "RULE { ?s a <http://e/D> } WHERE { ?s a <http://e/C> }"


def test_a_query_and_a_rule_set_hold_their_text_as_source():
    q, r = StarQuery("ASK {}"), StarRules(RULES)
    assert q.source == "ASK {}" and r.source == RULES
    assert q.to_dict()["source"] == "ASK {}" and r.to_dict()["source"] == RULES and "text" not in q.to_dict() and "text" not in r.to_dict()
    assert q.copy("SELECT * WHERE {}").source == "SELECT * WHERE {}" and r.copy(source=RULES).source == RULES
    assert StarQuery(source="ASK {}") == q and StarRules(source=RULES) == r
    for obj in (q, r):
        with pytest.raises(AttributeError, match="read-only"):
            obj.source = "x"
        assert not hasattr(obj, "text")


def test_the_old_keyword_names_are_errors():
    with pytest.raises(TypeError):
        StarQuery(text="ASK {}")  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        StarRules(text=RULES)  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        StarQuery("ASK {}").copy(text="ASK {}")
    with pytest.raises(TypeError):
        StarShacl(shacl_graph=StarGraph())  # type: ignore[call-arg]
    with pytest.raises(TypeError):
        StarShacl(StarGraph()).copy(shacl_graph=StarGraph())


def test_a_processor_holds_its_shapes_graph_as_source():
    shapes = StarGraph()
    p = StarShacl(shapes)
    assert p.source is not None and len(p.source) == 0 and not hasattr(p, "shacl_graph")
    assert StarShacl(source=shapes) == p
    with pytest.raises(TypeError, match="source"):
        p.copy(source=None)
    assert "source" in StarShacl.SETTINGS and "shacl_graph" not in StarShacl.SETTINGS
    assert p.to_dict()["graphs"] == {"source": 0, "scoring_graph": None}
    assert "source" in repr(p)
    p.source = StarGraph()
    assert p.source is not None


def test_the_module_functions_take_shacl_graph():
    from starlayer.shacl import validate

    assert validate(data_graph=StarGraph(), shacl_graph=StarGraph()).conforms
