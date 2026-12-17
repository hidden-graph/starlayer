"""The vendored W3C SHACL UI widget files (`_sources/vendor/widgets/`): verbatim, so each must match the SHA-256 recorded in VENDORED_FROM.md."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from starlayer import starontology

VENDOR = Path(starontology.__file__).parent / "_sources" / "vendor"
WIDGETS = VENDOR / "widgets"


def _recorded() -> dict[str, str]:
    text = (VENDOR / "VENDORED_FROM.md").read_text(encoding="utf8")
    section = text.split("SHACL UI widgets and their scores", 1)[1]
    return dict(re.findall(r"^\s+- `([a-z/-]+\.ttl)`: `([0-9a-f]{64})`$", section, re.M))


def test_every_vendored_widget_file_matches_its_record():
    recorded = _recorded()
    files = {str(p.relative_to(WIDGETS)): p for p in WIDGETS.rglob("*.ttl")}
    assert set(files) == set(recorded), "a file was added or removed without VENDORED_FROM.md changing"
    for name, path in files.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == recorded[name], name


def test_the_vendored_widget_files_parse_as_turtle():
    import pyoxigraph

    for path in WIDGETS.rglob("*.ttl"):
        assert sum(1 for _ in pyoxigraph.parse(path.read_bytes(), format=pyoxigraph.RdfFormat.TURTLE)) > 0, path


def _vendored_graph():
    from starlayer.graph import StarGraph

    graph = StarGraph()
    for path in sorted(WIDGETS.rglob("*.ttl")):
        graph.parse(str(path), format="turtle")
    return graph


def test_shacl_ui_widgets_is_registered_as_a_scoring_catalog():
    [info] = [i for i in starontology.get_ontology_list() if i.name == "shacl_ui_widgets"]
    assert info.type == "scoring-catalog"


def test_the_registered_graph_is_the_union_of_the_vendored_files():
    from starlayer.graph import isomorphic

    assert isomorphic(starontology.get_ontology_graph("shacl_ui_widgets"), _vendored_graph())


def test_the_registered_graph_has_every_widget_score_and_matcher_the_files_define():
    from starlayer.graph import StarGraph

    registered = starontology.get_ontology_graph("shacl_ui_widgets")
    vendored = _vendored_graph()
    rdf_type = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    shui = "http://www.w3.org/ns/shacl-ui/"
    for cls in ("SingleEditor", "SingleViewer", "MultiViewer", "WidgetScore", "WidgetAcceptMatcher"):
        wanted = {str(s.value) for s, p, o in vendored if p.value == rdf_type and o.value == shui + cls}
        found = {str(s.value) for s, p, o in registered if p.value == rdf_type and o.value == shui + cls}
        assert wanted and wanted == found, cls
    assert isinstance(registered, StarGraph)


def test_the_stored_widgets_file_is_up_to_date():
    """scripts/build_starontology.py --check: the stored shacl/shacl-ui-widgets.ttl is the union of the vendored files."""
    import importlib.util
    import sys
    from pathlib import Path

    scripts = Path(__file__).resolve().parents[5] / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        spec = importlib.util.spec_from_file_location("build_starontology", scripts / "build_starontology.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        stored = module._parse(module._WIDGETS_TTL)
        from starlayer.graph import StarGraph, isomorphic

        union = StarGraph()
        for source in sorted(module._WIDGETS_SOURCES.rglob("*.ttl")):
            union += module._parse(source)
        assert isomorphic(stored, union), "shacl-ui-widgets.ttl is out of date - run scripts/build_starontology.py"
    finally:
        sys.path.remove(str(scripts))
