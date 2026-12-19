"""``StarGraph.query()`` and ``update()`` take ``prefixes=`` as another name for ``initNs=``; giving both is a ``TypeError``."""

from __future__ import annotations

import pytest
from starlayer.graph import StarDataset, StarGraph, StarPrefixSet

_EX = "http://example.org/"


def _graph(cls=StarGraph):
    g = cls()
    g.parse(data=f"<{_EX}a> <{_EX}p> <{_EX}b> .", format="turtle")
    return g


@pytest.mark.parametrize("cls", [StarGraph, StarDataset])
@pytest.mark.parametrize("given", [{"ex": _EX}, StarPrefixSet({"ex": _EX})])
def test_query_and_update_take_prefixes(cls, given):
    g = _graph(cls)
    assert [str(r.o.value) for r in g.query("SELECT ?o WHERE { ex:a ex:p ?o }", prefixes=given)] == [_EX + "b"]
    g.update("INSERT DATA { ex:a ex:q ex:c }", prefixes=given)
    assert len(g) == 2


def test_prefixes_and_initns_together_are_refused():
    g = _graph()
    with pytest.raises(TypeError, match="not both"):
        g.query("ASK {}", initNs={"ex": _EX}, prefixes={"ex": _EX})
    with pytest.raises(TypeError, match="not both"):
        g.update("INSERT DATA { <a:a> <a:p> <a:b> }", initNs={"ex": _EX}, prefixes={"ex": _EX})


def test_initns_still_works():
    assert len(list(_graph().query("SELECT ?o WHERE { ex:a ex:p ?o }", initNs={"ex": _EX}))) == 1
