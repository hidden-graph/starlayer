"""``StarLoader`` (#226, stage 3): reads local files, ``file:`` URLs and web addresses (a local ``http.server`` here, never the network),
is never implicit, and works as the ``imports_loader`` of each of the four owners of imports."""

from __future__ import annotations

import http.server
import threading
import time

import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import StarLoader, StarEntailment, StarGraph
from starlayer.graph.entailment import ENTAILMENT
from starlayer.shacl import StarShaclProcessor
from starlayer.sparql import StarRuleSet

P = "@prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix ex: <http://example.org/> . @prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
EX = "http://example.org/"
PFX = {"ex": EX, "rdfs": "http://www.w3.org/2000/01/rdf-schema#"}
FACT = (ox.NamedNode(EX + "a"), ox.NamedNode(EX + "p"), ox.NamedNode(EX + "b"))


def node(iri: str) -> ox.NamedNode:
    return ox.NamedNode(iri)


def turtle(iri: str, extra: str = "") -> str:
    return P + f"<{iri}> a owl:Ontology . ex:a ex:p ex:b . {extra}"


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")


@pytest.fixture
def web():
    """A local server: ``routes`` maps a path to (status, content type, body, extra headers) or a callable that takes the handler and returns one."""
    routes: dict = {}
    hits: list = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            hits.append((self.path, self.headers.get("Accept")))
            route = routes.get(self.path)
            if route is None:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if callable(route):
                route = route(self)
            status, ctype, body, headers = route
            data = body.encode() if isinstance(body, str) else body
            self.send_response(status)
            if ctype:
                self.send_header("Content-Type", ctype)
            for k, v in headers.items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    class Web:
        pass

    w = Web()
    w.base, w.routes, w.hits = f"http://127.0.0.1:{server.server_address[1]}", routes, hits
    yield w
    server.shutdown()
    server.server_close()
    thread.join(5)


RDFXML = ('<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:owl="http://www.w3.org/2002/07/owl#" '
          'xmlns:ex="http://example.org/"><owl:Ontology rdf:about="{iri}"/><rdf:Description rdf:about="http://example.org/a">'
          '<ex:p rdf:resource="http://example.org/b"/></rdf:Description></rdf:RDF>')


# ---- local files ------------------------------------------------------------------------------------------------------------------


def test_a_file_url_and_a_path_give_a_fresh_graph(tmp_path):
    f = tmp_path / "lib.ttl"
    f.write_text(turtle("http://example.org/lib"))
    loader = StarLoader()
    by_url = loader(node(f.as_uri()))
    by_path = loader(str(f))
    assert isinstance(by_url, StarGraph) and FACT in set(by_url) and FACT in set(by_path)
    assert loader(node(f.as_uri())) is not by_url


NT = "<http://example.org/a> <http://example.org/p> <http://example.org/b> ."


@pytest.mark.parametrize("name,text", [
    ("d.ttl", NT),
    ("d.nt", NT),
    ("d.rdf", RDFXML.format(iri="http://example.org/o")),
    ("d.owl", RDFXML.format(iri="http://example.org/o")),
    ("d.trig", "<http://example.org/g> { " + NT + " }"),
    ("d.nq", "<http://example.org/a> <http://example.org/p> <http://example.org/b> <http://example.org/g> ."),
    ("d.jsonld", '{"@id": "http://example.org/a", "http://example.org/p": {"@id": "http://example.org/b"}}'),
])
def test_each_format_is_chosen_by_extension(tmp_path, name, text):
    f = tmp_path / name
    f.write_text(text)
    assert FACT in set(StarLoader()(node(f.as_uri())))


def test_manchester_by_extension(tmp_path):
    f = tmp_path / "d.omn"
    f.write_text("Prefix: : <http://example.org/>\nOntology: <http://example.org/o>\nClass: :A\n")
    assert len(StarLoader()(node(f.as_uri()))) > 0


def test_a_missing_file_is_none_and_a_bad_document_raises_format_error(tmp_path):
    loader = StarLoader()
    assert loader(node((tmp_path / "none.ttl").as_uri())) is None and loader(str(tmp_path)) is None
    (tmp_path / "bad.ttl").write_text("this is not turtle {")
    with pytest.raises(FormatError):
        loader(node((tmp_path / "bad.ttl").as_uri()))


def test_base_maps_an_iri_prefix_to_a_folder(tmp_path):
    (tmp_path / "onto.ttl").write_text(turtle("http://example.org/lib/onto"))
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "x.rdf").write_text(RDFXML.format(iri="http://example.org/lib/sub/x"))
    loader = StarLoader(base={"http://example.org/lib/": tmp_path})
    assert FACT in set(loader(node("http://example.org/lib/onto")))  # the extension is tried
    assert FACT in set(loader(node("http://example.org/lib/onto.ttl")))
    assert FACT in set(loader(node("http://example.org/lib/sub/x")))
    assert loader(node("http://example.org/lib/absent")) is None  # mapped, so never the web
    with pytest.raises(ExecutionError, match="leaves the folder"):
        loader("http://example.org/lib/../secret")


# ---- the web ----------------------------------------------------------------------------------------------------------------------


def test_web_turtle_and_rdfxml_with_right_and_wrong_content_types(web):
    iri = web.base + "/lib"
    web.routes["/right"] = (200, "text/turtle; charset=utf-8", turtle(web.base + "/right"), {})
    web.routes["/xml"] = (200, "application/rdf+xml", RDFXML.format(iri=web.base + "/xml"), {})
    web.routes["/plain.ttl"] = (200, "text/plain", turtle(iri), {})  # an unhelpful type: the extension decides
    web.routes["/octet"] = (200, "application/octet-stream", turtle(iri), {})  # no extension: Turtle
    web.routes["/wrong.rdf"] = (200, "text/turtle", turtle(iri), {})  # an RDF type wins over the extension
    loader = StarLoader()
    for path in ("/right", "/xml", "/plain.ttl", "/octet", "/wrong.rdf"):
        assert FACT in set(loader(node(web.base + path))), path
    assert "text/turtle" in web.hits[0][1] and "application/rdf+xml" in web.hits[0][1]
    web.routes["/liar"] = (200, "application/rdf+xml", turtle(iri), {})
    with pytest.raises(FormatError):
        loader(node(web.base + "/liar"))


def test_a_redirect_is_followed_and_a_redirect_loop_ends(web):
    web.routes["/old"] = (302, None, "", {"Location": "/new"})
    web.routes["/new"] = (200, "text/turtle", turtle(web.base + "/old"), {})
    web.routes["/loop"] = (302, None, "", {"Location": "/loop"})
    loader = StarLoader()
    assert FACT in set(loader(node(web.base + "/old")))
    with pytest.raises(ExecutionError, match="cannot be fetched"):
        loader(node(web.base + "/loop"))


def test_a_redirect_to_another_scheme_is_refused(web):
    web.routes["/ftp"] = (302, None, "", {"Location": "ftp://example.org/x.ttl"})
    with pytest.raises(ExecutionError, match="not an http or https"):
        StarLoader()(node(web.base + "/ftp"))


def test_404_is_none_and_other_failures_raise(web):
    web.routes["/boom"] = (500, "text/plain", "no", {})
    loader = StarLoader()
    assert loader(node(web.base + "/absent")) is None
    with pytest.raises(ExecutionError, match="HTTP 500") as e:
        loader(node(web.base + "/boom"))
    assert e.value.kind == "import"
    with pytest.raises(ExecutionError, match="cannot be fetched"):  # nothing listens on port 1
        loader(node("http://127.0.0.1:1/x"))


def test_timeout(web):
    def slow(handler):
        time.sleep(1.5)
        return 200, "text/turtle", turtle("http://example.org/o"), {}

    web.routes["/slow"] = slow
    with pytest.raises(ExecutionError, match="cannot be fetched"):
        StarLoader(timeout=0.3)(node(web.base + "/slow"))


def test_max_bytes_for_the_web_and_for_files(web, tmp_path):
    web.routes["/big"] = (200, "text/turtle", turtle(web.base + "/big", "# " + "x" * 5000), {})
    with pytest.raises(ExecutionError, match="max_bytes"):
        StarLoader(max_bytes=1000)(node(web.base + "/big"))
    assert StarLoader(max_bytes=100000)(node(web.base + "/big")) is not None
    (tmp_path / "big.ttl").write_text("# " + "x" * 5000)
    with pytest.raises(ExecutionError, match="max_bytes"):
        StarLoader(max_bytes=1000)(node((tmp_path / "big.ttl").as_uri()))


@pytest.mark.parametrize("iri", ["ftp://example.org/x.ttl", "data:text/turtle,%3Ca%3E", "jar:file:/x.jar!/y.ttl", "gopher://example.org/"])
def test_other_schemes_are_refused(iri):
    with pytest.raises(ExecutionError, match="scheme is not supported") as e:
        StarLoader()(node(iri))
    assert e.value.kind == "import"


def test_rules_kind_returns_the_text(web, tmp_path):
    text = "PREFIX ex: <http://example.org/>\nRULE { ?x ex:q ?y } WHERE { ?x ex:p ?y }"
    web.routes["/r.srl"] = (200, "text/plain; charset=utf-8", text, {})
    (tmp_path / "r.srl").write_text(text)
    loader = StarLoader()
    assert loader(node(web.base + "/r.srl"), kind="rules") == text
    assert loader(node((tmp_path / "r.srl").as_uri()), kind="rules") == text
    assert loader(node(web.base + "/none.srl"), kind="rules") is None


def test_custom_formats_and_settings_are_checked(tmp_path):
    (tmp_path / "d.data").write_text(NT)
    assert FACT in set(StarLoader(formats={".data": "nt"})(str(tmp_path / "d.data")))
    for bad in ({"timeout": 0}, {"max_bytes": 0}, {"formats": {".x": "nonsense"}}):
        with pytest.raises(ValueError):
            StarLoader(**bad)
    with pytest.raises(TypeError):
        StarLoader(allow="http://x/")


# ---- allow-list -------------------------------------------------------------------------------------------------------------------


def test_allow_list_for_the_web(web):
    web.routes["/ok"] = (200, "text/turtle", turtle(web.base + "/ok"), {})
    web.routes["/jump"] = (302, None, "", {"Location": "http://127.0.0.1:1/elsewhere"})
    allowed = StarLoader(allow=[web.base + "/ok"])
    assert allowed(node(web.base + "/ok")) is not None
    web.hits.clear()
    with pytest.raises(ExecutionError, match="none of the allowed") as e:
        allowed(node(web.base + "/other"))
    assert web.base + "/other" in str(e.value) and web.hits == []  # refused before anything was sent
    with pytest.raises(ExecutionError, match="redirect"):
        StarLoader(allow=[web.base + "/"])(node(web.base + "/jump"))


def test_allow_list_for_files(tmp_path):
    inside, outside = tmp_path / "in", tmp_path / "out"
    inside.mkdir()
    outside.mkdir()
    (inside / "a.ttl").write_text(turtle("http://example.org/a"))
    (outside / "b.ttl").write_text(turtle("http://example.org/b"))
    (inside / "link.ttl").symlink_to(outside / "b.ttl")
    for entry in (str(inside), inside.as_uri()):
        loader = StarLoader(allow=[entry])
        assert loader(str(inside / "a.ttl")) is not None
        with pytest.raises(ExecutionError, match="none of the allowed"):
            loader(node((outside / "b.ttl").as_uri()))
        with pytest.raises(ExecutionError):  # a symbolic link out of the folder does not get through
            loader(str(inside / "link.ttl"))
    mapped = StarLoader(allow=["http://example.org/lib/"], base={"http://example.org/lib/": inside})
    assert mapped(node("http://example.org/lib/a")) is not None


# ---- as the imports_loader of each owner ------------------------------------------------------------------------------------------


@pytest.fixture
def library(tmp_path):
    """Ontologies served from a folder through ``base``: ``top`` imports ``deep``."""
    (tmp_path / "top.ttl").write_text(P + "<http://example.org/lib/top> a owl:Ontology ; owl:imports <http://example.org/lib/deep> . "
                                          "ex:Employee rdfs:subClassOf ex:Person .")
    (tmp_path / "deep.rdf").write_text(RDFXML.format(iri="http://example.org/lib/deep"))
    (tmp_path / "shapes.ttl").write_text(P + "@prefix sh: <http://www.w3.org/ns/shacl#> . <http://example.org/lib/shapes> a owl:Ontology . "
                                             "ex:S a sh:NodeShape ; sh:targetClass ex:Person ; sh:property [ sh:path ex:name ; sh:minCount 1 ] .")
    (tmp_path / "rules.srl").write_text("PREFIX ex: <http://example.org/>\nRULE { ?x ex:q ?y } WHERE { ?x ex:p ?y }")
    return StarLoader(base={"http://example.org/lib/": tmp_path})


def importing(*iris: str, **kw) -> StarGraph:
    g = StarGraph(**kw)
    g.parse(data=P + "<http://example.org/root> a owl:Ontology . " + " ".join(f"<http://example.org/root> owl:imports <{i}> ." for i in iris), format="turtle")
    return g


def test_data_graph_follows_imports_transitively(library):
    g = importing("http://example.org/lib/top", follow_imports=True, imports_loader=library)
    assert g.query("ASK { ex:a ex:p ex:b . ex:Employee rdfs:subClassOf ex:Person }", prefixes=PFX).askAnswer
    assert FACT not in set(g)  # the graph holds only what was added to it


def test_entailment_reads_the_ontology_imports(library):
    data = StarGraph()
    data.parse(data=P + "ex:x a ex:Employee .", format="turtle")
    entailment = StarEntailment(ENTAILMENT.RDFS, ont_graph=importing("http://example.org/lib/top"), imports_loader=library)
    assert data.query("ASK { ex:x a ex:Person }", prefixes=PFX, entailment=entailment).askAnswer


def test_processor_reads_the_shapes_graph_imports(library):
    data = StarGraph()
    data.parse(data=P + "ex:x a ex:Person .", format="turtle")
    processor = StarShaclProcessor(importing("http://example.org/lib/shapes"), imports_loader=library)
    assert not processor.validate(data).conforms


def test_rule_set_reads_its_imports(library):
    data = StarGraph()
    data.parse(data=P + "ex:a ex:p ex:b .", format="turtle")
    rules = StarRuleSet("IMPORTS <http://example.org/lib/rules.srl>\n", imports_loader=library)
    assert (node(EX + "a"), node(EX + "q"), node(EX + "b")) in {tuple(t) for t in rules.apply_rules(data)}


def test_a_missing_import_is_an_import_error_and_a_refusal_carries_its_cause(library, tmp_path):
    g = importing("http://example.org/lib/absent", follow_imports=True, imports_loader=library)
    with pytest.raises(ExecutionError) as e:
        g.query("ASK { ?s ?p ?o }")
    assert e.value.kind == "import" and e.value.unresolved == (node("http://example.org/lib/absent"),)
    strict = StarLoader(allow=[str(tmp_path / "elsewhere")], base=library.base)
    g = importing("http://example.org/lib/top", follow_imports=True, imports_loader=strict)
    with pytest.raises(ExecutionError) as e:
        g.query("ASK { ?s ?p ?o }")
    assert e.value.kind == "import" and isinstance(e.value.__cause__, ExecutionError) and "allowed" in str(e.value.__cause__)


def test_imports_over_the_web_with_a_closure(web):
    web.routes["/top"] = (200, "text/turtle", P + f"<{web.base}/top> a owl:Ontology ; owl:imports <{web.base}/deep> .", {})
    web.routes["/deep"] = (200, "application/rdf+xml", RDFXML.format(iri=web.base + "/deep"), {})
    g = importing(web.base + "/top", follow_imports=True, imports_loader=StarLoader())
    assert g.query("ASK { ex:a ex:p ex:b }", prefixes=PFX).askAnswer
    assert sorted(p for p, _ in web.hits) == ["/deep", "/top"]  # each document once


def test_the_loader_is_never_implicit():
    g = importing("http://example.org/lib/top", follow_imports=True)
    with pytest.raises(ExecutionError, match="imports_loader") as e:
        g.query("ASK { ?s ?p ?o }")
    assert e.value.kind == "import"
    with pytest.raises(ExecutionError):
        StarRuleSet("IMPORTS <http://example.org/lib/rules.srl>\n").apply_rules(StarGraph())
    with pytest.raises(ExecutionError):
        StarShaclProcessor(importing("http://example.org/lib/shapes")).validate(StarGraph())
    assert StarEntailment().imports_loader is None and StarGraph().imports_loader is None


def test_the_loader_is_shareable_between_threads(tmp_path):
    (tmp_path / "x.ttl").write_text(turtle("http://example.org/x"))
    loader = StarLoader()
    results: list = []
    threads = [threading.Thread(target=lambda: results.append(loader(str(tmp_path / "x.ttl")))) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 8 and len({id(r) for r in results}) == 8 and all(FACT in set(r) for r in results)


# ---- max_depth: the loader holds it, the owner of the imports enforces it -------------------------------------------------------------


def _chain(tmp_path, length: int):
    """``c1`` imports ``c2`` imports ... ``c<length>``: each a file the loader maps from ``http://example.org/lib/``."""
    for i in range(1, length + 1):
        more = f"<http://example.org/lib/c{i}> owl:imports <http://example.org/lib/c{i + 1}> ." if i < length else ""
        (tmp_path / f"c{i}.ttl").write_text(P + f"<http://example.org/lib/c{i}> a owl:Ontology . {more}")
    return {"http://example.org/lib/": tmp_path}


def _root(loader):
    g = StarGraph(follow_imports=True, imports_loader=loader)
    g.parse(data=P + "ex:data owl:imports <http://example.org/lib/c1> .", format="turtle")
    return g


def test_max_depth_default_and_checks():
    assert StarLoader().max_depth == 10
    assert StarLoader(max_depth=None).max_depth is None
    assert "max_depth=3" in repr(StarLoader(max_depth=3))
    for bad in (0, -1, 1.5, True, "3"):
        with pytest.raises(ValueError, match="max_depth"):
            StarLoader(max_depth=bad)


def test_a_chain_within_max_depth_loads(tmp_path):
    base = _chain(tmp_path, 3)
    assert len(_root(StarLoader(base=base, max_depth=3)).resolve_imports()) > 0


def test_a_chain_past_max_depth_raises_and_names_the_document(tmp_path):
    base = _chain(tmp_path, 4)
    with pytest.raises(ExecutionError, match="max_depth=3") as caught:
        _root(StarLoader(base=base, max_depth=3)).resolve_imports()
    assert caught.value.kind == "import"
    assert [i.value for i in caught.value.unresolved] == ["http://example.org/lib/c4"]


def test_no_limit_follows_the_whole_chain(tmp_path):
    base = _chain(tmp_path, 12)
    with pytest.raises(ExecutionError, match="max_depth=10"):
        _root(StarLoader(base=base)).resolve_imports()  # the default stops at 10
    assert len(_root(StarLoader(base=base, max_depth=None)).resolve_imports()) > 0


def test_depth_is_counted_along_the_shortest_way(tmp_path):
    base = _chain(tmp_path, 3)
    (tmp_path / "c1.ttl").write_text(P + "<http://example.org/lib/c1> a owl:Ontology ; owl:imports <http://example.org/lib/c2> , <http://example.org/lib/c3> .")
    assert len(_root(StarLoader(base=base, max_depth=2)).resolve_imports()) > 0  # c3 is at depth 2 through c1 directly


def test_your_own_function_is_the_fetch_of_a_star_loader_and_gets_its_limits(tmp_path):
    base = _chain(tmp_path, 4)
    inner = StarLoader(base=base, max_depth=None)
    asked = []

    def mine(iri):
        asked.append(iri.value)
        return inner(iri)

    with pytest.raises(ExecutionError, match="max_depth=2"):
        _root(StarLoader(fetch=mine, max_depth=2)).resolve_imports()
    assert asked == ["http://example.org/lib/c1", "http://example.org/lib/c2"]  # c3 is never asked for
    assert len(_root(StarLoader(fetch=mine, max_depth=None)).resolve_imports()) > 0


def test_a_bare_function_is_wrapped_and_gets_the_default_depth(tmp_path):
    base = _chain(tmp_path, 12)
    inner = StarLoader(base=base, max_depth=None)
    with pytest.raises(ExecutionError, match="max_depth=10"):
        _root(lambda iri: inner(iri)).resolve_imports()
    (tmp_path / "short").mkdir()
    inner = StarLoader(base=_chain(tmp_path / "short", 3), max_depth=None)
    assert len(_root(lambda iri: inner(iri)).resolve_imports()) > 0


def test_fetch_is_checked_and_allow_applies_to_its_iris(tmp_path):
    with pytest.raises(TypeError, match="fetch"):
        StarLoader(fetch=StarLoader())
    with pytest.raises(TypeError, match="fetch"):
        StarLoader(fetch="not callable")
    with pytest.raises(ValueError, match="built-in"):
        StarLoader(fetch=lambda iri: None, base={"http://example.org/": tmp_path})
    called = []
    loader = StarLoader(fetch=lambda iri: called.append(iri) or None, allow=["http://example.org/lib/"])
    assert loader(node("http://example.org/lib/x")) is None
    with pytest.raises(ExecutionError, match="allowed"):
        loader(node("http://elsewhere.example/x"))
    assert len(called) == 1  # the refused one never reached fetch


def test_fetch_is_told_the_kind_when_it_declares_it():
    kinds = []

    def mine(iri, kind="graph"):
        kinds.append(kind)
        return None

    loader = StarLoader(fetch=mine)
    loader(node("http://example.org/x"), "rules")
    loader(node("http://example.org/x"))
    assert kinds == ["rules", "graph"]


def test_the_data_graph_that_follows_its_imports_stops_at_max_depth(tmp_path):
    base = _chain(tmp_path, 4)
    g = _root(StarLoader(base=base, max_depth=2))
    with pytest.raises(ExecutionError, match="max_depth=2"):
        g.query("SELECT * WHERE { ?s ?p ?o }")


def test_the_ontology_and_the_shapes_graph_stop_at_max_depth(tmp_path):
    base = _chain(tmp_path, 4)
    ontology = StarGraph()
    ontology.parse(data=P + "ex:onto owl:imports <http://example.org/lib/c1> .", format="turtle")
    data = StarGraph()
    data.parse(data=P + "ex:a a ex:C .", format="turtle")
    entailment = StarEntailment(regimes=ENTAILMENT.RDFS, ont_graph=ontology, imports_loader=StarLoader(base=base, max_depth=2))
    with pytest.raises(ExecutionError, match="max_depth=2"):
        data.infer(entailment=entailment)
    shapes = StarGraph()
    shapes.parse(data=P + "ex:s owl:imports <http://example.org/lib/c1> .", format="turtle")
    with pytest.raises(ExecutionError, match="max_depth=2"):
        StarShaclProcessor(shacl_graph=shapes, imports_loader=StarLoader(base=base, max_depth=2))
    assert StarShaclProcessor(shacl_graph=shapes, imports_loader=StarLoader(base=base, max_depth=4)).validate(data_graph=data).conforms


def test_rule_set_imports_stop_at_max_depth(tmp_path):
    for i in range(1, 5):
        more = f"IMPORTS <http://example.org/rules/r{i + 1}.srl>\n" if i < 4 else ""
        (tmp_path / f"r{i}.srl").write_text(more + f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:r{i} ?y }} WHERE {{ ?x ex:p ?y }}")
    loader = StarLoader(base={"http://example.org/rules/": tmp_path}, max_depth=3)
    text = "IMPORTS <http://example.org/rules/r1.srl>\n" + f"PREFIX ex: <{EX}>\nRULE {{ ?x ex:own ?y }} WHERE {{ ?x ex:p ?y }}"
    with pytest.raises(ExecutionError, match="max_depth=3") as caught:
        StarRuleSet(text, imports_loader=loader)
    assert caught.value.kind == "import"
    assert len(StarRuleSet(text, imports_loader=StarLoader(base={"http://example.org/rules/": tmp_path}, max_depth=4)).rules) == 5
