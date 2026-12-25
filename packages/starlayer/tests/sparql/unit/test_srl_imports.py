"""``IMPORTS`` in SRL (§3.7, §4.5, Appendix B): resolved only when the caller supplies
a loader; each document is read once; rules and DATA are merged; failures are errors."""

from __future__ import annotations

from tests.support.loaders import as_test_loader
import pyoxigraph as ox
import pytest
from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import StarGraph as Graph
from starlayer.sparql import srl
from starlayer.sparql.srl import StarRuleSet, resolve_imports

EX = "http://example.org/"
P = f"PREFIX ex: <{EX}>\n"
BASE_LIB = EX + "lib/base.srl"
EXPOSURE_LIB = EX + "lib/exposure.srl"

DOCS = {
    BASE_LIB: P + "RULE { ?x ex:exposedTo ?v } WHERE { ?x ex:hasVulnerability ?v }",
    EXPOSURE_LIB: P
    + f"IMPORTS <{BASE_LIB}>\n"
    + "RULE { ?x ex:exposedTo ?v } WHERE { ?x ex:dependsOn ?y . ?y ex:exposedTo ?v }",
}


def _u(local):
    return ox.NamedNode(EX + local)


class _Loader:
    def __init__(self, docs):
        self.docs = docs
        self.calls = []

    def __call__(self, iri):
        assert isinstance(iri, ox.NamedNode)  # one type of IRI for every kind of import
        self.calls.append(iri.value)
        return self.docs[iri.value]


def _graph():
    g = Graph()
    g.parse(
        data=f"@prefix ex: <{EX}> . ex:a ex:dependsOn ex:b . ex:b ex:hasVulnerability ex:v1 .",
        format="turtle",
    )
    return g


ROOT = (
    P
    + f"IMPORTS <{EXPOSURE_LIB}>\nRULE {{ ?x ex:status ex:critical }} WHERE {{ ?x ex:exposedTo ?v }}"
)


def test_a_rule_set_with_imports_is_still_rejected_without_a_loader():
    with pytest.raises(ExecutionError, match="IMPORTS"):
        StarRuleSet(ROOT).apply_srl_rules(_graph())


def test_imported_rules_are_merged_and_the_result_has_no_imports_left():
    root = StarRuleSet(ROOT)
    resolved = resolve_imports(root, as_test_loader(_Loader(DOCS)))
    assert resolved.imports == [] and len(resolved.rules) == 3
    assert root.imports and len(root.rules) == 1  # the original is not changed


def test_infer_with_a_loader_uses_the_imported_rules():
    inferred = StarRuleSet(ROOT, imports_loader=as_test_loader(_Loader(DOCS))).apply_srl_rules(_graph())
    assert {tuple(t) for t in inferred} == {
        (_u("a"), _u("exposedTo"), _u("v1")),
        (_u("b"), _u("exposedTo"), _u("v1")),
        (_u("a"), _u("status"), _u("critical")),
        (_u("b"), _u("status"), _u("critical")),
    }


def test_query_and_plan_accept_a_loader_too():
    root = StarRuleSet(ROOT)
    goal = srl.TriplePattern(
        subject=_u("a"), predicate=_u("status"), object=_u("critical")
    )
    root.imports_loader = as_test_loader(_Loader(DOCS))
    assert root.query(goal, _graph()).askAnswer is True
    root.imports_loader = as_test_loader(_Loader(DOCS))
    assert len(root.plan().strata[0].general) >= 2


def test_a_document_imported_twice_is_read_only_once():
    loader = _Loader(DOCS)
    root = StarRuleSet(P + f"IMPORTS <{EXPOSURE_LIB}>\nIMPORTS <{BASE_LIB}>\n")
    resolve_imports(root, as_test_loader(loader))
    assert sorted(loader.calls) == sorted([EXPOSURE_LIB, BASE_LIB])


def test_a_cycle_among_imports_does_not_loop():
    docs = {
        EX + "a.srl": P
        + f"IMPORTS <{EX}b.srl>\nRULE {{ ?x ex:a ?y }} WHERE {{ ?x ex:p ?y }}",
        EX + "b.srl": P
        + f"IMPORTS <{EX}a.srl>\nRULE {{ ?x ex:b ?y }} WHERE {{ ?x ex:p ?y }}",
    }
    loader = _Loader(docs)
    resolved = resolve_imports(StarRuleSet(P + f"IMPORTS <{EX}a.srl>"), as_test_loader(loader))
    assert len(resolved.rules) == 2 and sorted(loader.calls) == [
        EX + "a.srl",
        EX + "b.srl",
    ]


def test_the_location_of_the_root_counts_as_already_imported():
    loader = _Loader({})
    root = StarRuleSet(
        P + f"IMPORTS <{EX}self.srl>\nRULE {{ ?x ex:a ?y }} WHERE {{ ?x ex:p ?y }}"
    )
    resolved = resolve_imports(root, as_test_loader(loader), location=EX + "self.srl")
    assert loader.calls == [] and len(resolved.rules) == 1


def test_a_loader_may_return_an_already_parsed_rule_set():
    parsed = {BASE_LIB: StarRuleSet(DOCS[BASE_LIB])}
    resolved = resolve_imports(
        StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(lambda iri: parsed[iri.value])
    )
    assert len(resolved.rules) == 1


def test_a_relative_import_is_resolved_against_the_base_of_the_rule_set():
    loader = _Loader({EX + "lib/base.srl": DOCS[BASE_LIB]})
    root = StarRuleSet(f"BASE <{EX}lib/>\nIMPORTS <base.srl>\n")
    resolve_imports(root, as_test_loader(loader))
    assert loader.calls == [EX + "lib/base.srl"]


def test_a_loader_that_fails_is_reported_with_the_import_iri():
    def broken(iri):
        raise OSError("no such file")

    with pytest.raises(ExecutionError, match="lib/base.srl.*no such file"):
        resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(broken))


def test_an_import_that_is_not_a_valid_rule_set_is_an_error():
    loader = _Loader({BASE_LIB: "RULE { this is not srl"})
    with pytest.raises(FormatError, match="not a valid rule set"):
        resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(loader))


def test_an_import_that_fails_well_formedness_loads_and_running_the_rules_is_an_error():
    from starlayer.errors import FormatError

    loader = _Loader({BASE_LIB: P + "RULE { ?x ex:r ?unbound } WHERE { ?x ex:p ?y }"})
    resolved = resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(loader))
    with pytest.raises(FormatError, match="unbound_head_variable"):
        resolved.apply_srl_rules(Graph())


def test_data_is_merged_and_blank_nodes_in_different_documents_stay_distinct():
    lib = P + "DATA { _:x ex:p 1 . }"
    root = StarRuleSet(P + f"IMPORTS <{BASE_LIB}>\nDATA {{ _:x ex:q 2 . }}")
    resolved = resolve_imports(root, as_test_loader(_Loader({BASE_LIB: lib})))
    subjects = [t.subject for block in resolved.data for t in block.triples]
    assert len(subjects) == 2 and all(isinstance(s, ox.BlankNode) for s in subjects)
    assert (
        subjects[0] != subjects[1]
    )  # the same label `_:x` in two documents is two nodes


def test_the_importing_rule_set_comes_first_then_its_imports_in_order():
    docs = {
        EX + "1.srl": P + "RULE { ?x ex:one ?y } WHERE { ?x ex:p ?y }",
        EX + "2.srl": P + "RULE { ?x ex:two ?y } WHERE { ?x ex:p ?y }",
    }
    root = StarRuleSet(
        P
        + f"IMPORTS <{EX}1.srl>\nIMPORTS <{EX}2.srl>\nRULE {{ ?x ex:own ?y }} WHERE {{ ?x ex:p ?y }}"
    )
    heads = [r.head[0].predicate for r in resolve_imports(root, as_test_loader(_Loader(docs))).rules]
    assert heads == [ox.NamedNode(EX + name) for name in ("own", "one", "two")]


class TestParseDoesNotCheckTheOrder:
    """``StarRuleSet()`` loads any text the grammar accepts, so it does not check that the rules have an evaluation order and
    gives no warning about ``IMPORTS``. ``validate_sparql_tree`` reports an unorderable rule set, ``infer()`` raises for it, and
    ``resolve_imports()`` checks the combined rule set."""

    P = "PREFIX ex: <http://example.org/>\n"
    SELF_NOT = "RULE { ?x ex:a ?y } WHERE { ?x ex:b ?y . NOT { ?x ex:a ?y } }"

    def test_a_rule_set_that_cannot_be_ordered_loads_and_validate_reports_it(self):
        from starlayer.sparql import validate_sparql_tree
        from starlayer.sparql.srl import _ruleset_to_tree

        ruleset = StarRuleSet(self.P + self.SELF_NOT)
        assert ruleset.rules
        report = validate_sparql_tree(_ruleset_to_tree(ruleset)[0])
        assert not report.conforms and "no well-defined evaluation" in report.report_text or "closed edge" in report.report_text

    def test_running_it_raises(self):
        from starlayer.errors import ExecutionError

        with pytest.raises(ExecutionError, match="stratification"):
            StarRuleSet(self.P + self.SELF_NOT).apply_srl_rules(Graph())

    def test_a_rule_set_with_imports_loads_without_a_warning(self, recwarn):
        ruleset = StarRuleSet("IMPORTS <http://example.org/lib>\n" + self.P + self.SELF_NOT)
        assert not ruleset.is_resolved
        assert not [w for w in recwarn if "IMPORTS" in str(w.message)]

    def test_no_warning_without_imports(self, recwarn):
        ruleset = StarRuleSet(self.P + "RULE { ?x ex:a ?y } WHERE { ?x ex:b ?y }")
        assert ruleset.is_resolved
        assert not [w for w in recwarn if "IMPORTS" in str(w.message)]

    def test_an_import_that_adds_the_cycle_is_caught_when_the_imports_are_resolved(self):
        from starlayer.errors import ExecutionError
        from starlayer.sparql.srl import resolve_imports

        library = self.P + "RULE { ?x ex:b ?y } WHERE { ?x ex:c ?y . NOT { ?x ex:a ?y } }"
        ruleset = StarRuleSet("IMPORTS <http://example.org/lib>\n" + self.P + "RULE { ?x ex:a ?y } WHERE { ?x ex:b ?y }")
        with pytest.raises(ExecutionError, match="stratification"):
            resolve_imports(ruleset, as_test_loader(lambda iri: library))


class TestParseWithAnImportsLoader:
    P = "PREFIX ex: <http://example.org/>\n"
    LIB = P + "RULE { ?x ex:e ?v } WHERE { ?x ex:h ?v }"
    TEXT = "IMPORTS <http://example.org/lib>\n" + P + "RULE { ?x ex:s ?v } WHERE { ?x ex:e ?v }"

    def test_it_returns_the_resolved_rule_set_without_a_warning(self, recwarn):
        ruleset = StarRuleSet(self.TEXT, imports_loader=as_test_loader(lambda iri: self.LIB))
        assert ruleset.is_resolved
        assert len(ruleset.rules) == 2
        assert not [w for w in recwarn if "IMPORTS" in str(w.message)]

    def test_it_runs_without_a_loader_afterwards(self):
        base = Graph()
        base.parse(data="@prefix ex: <http://example.org/> . ex:a ex:h ex:b .", format="turtle")
        ruleset = StarRuleSet(self.TEXT, imports_loader=as_test_loader(lambda iri: self.LIB))
        assert len(ruleset.apply_srl_rules(base)) == 2

    def test_the_combined_rule_set_loads_and_running_it_is_checked(self):
        from starlayer.errors import ExecutionError

        library = self.P + "RULE { ?x ex:e ?y } WHERE { ?x ex:h ?y . NOT { ?x ex:s ?y } }"
        ruleset = StarRuleSet(self.TEXT, imports_loader=as_test_loader(lambda iri: library))
        assert ruleset.is_resolved
        with pytest.raises(ExecutionError, match="stratification"):
            ruleset.apply_srl_rules(Graph())

    def test_the_loader_is_not_called_when_there_are_no_imports(self):
        def loader(iri):
            raise AssertionError("no import to read")

        assert StarRuleSet(self.LIB, imports_loader=as_test_loader(loader)).is_resolved

    def test_a_loader_that_fails_is_an_import_error(self):
        def loader(iri):
            raise KeyError(iri)

        with pytest.raises(ExecutionError, match="not found"):
            StarRuleSet(self.TEXT, imports_loader=as_test_loader(loader))


class TestTheImportRule:
    """The one import rule (decision 2026-11-26) for rule sets: a loader that returns ``None``, a missing loader and a loader that raises are
    all ``ExecutionError`` kind ``"import"`` (with ``unresolved``), ``follow_imports=False`` runs the document's own rules (#226: it is the rule set's own switch, and its own loader)."""

    def test_a_loader_that_returns_none_is_an_error_naming_the_iri(self):
        with pytest.raises(ExecutionError) as caught:
            resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(lambda iri: None))
        assert caught.value.kind == "import"
        assert caught.value.unresolved == (ox.NamedNode(BASE_LIB),)
        assert BASE_LIB in caught.value.context

    def test_no_loader_is_an_error_too(self):
        with pytest.raises(ExecutionError) as caught:
            resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), None)
        assert caught.value.kind == "import" and caught.value.unresolved == (ox.NamedNode(BASE_LIB),)

    def test_every_unresolved_import_is_listed_and_the_resolved_one_is_not(self):
        root = StarRuleSet(P + f"IMPORTS <{BASE_LIB}>\nIMPORTS <{EXPOSURE_LIB}>\n")
        with pytest.raises(ExecutionError) as caught:
            resolve_imports(root, as_test_loader(lambda iri: {BASE_LIB: DOCS[BASE_LIB]}.get(iri.value)))
        assert caught.value.unresolved == (ox.NamedNode(EXPOSURE_LIB),)

    def test_a_loader_that_raises_is_wrapped_with_the_original_as_cause(self):
        def broken(iri):
            raise OSError("no such file")

        with pytest.raises(ExecutionError) as caught:
            resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(broken))
        assert isinstance(caught.value.__cause__, OSError)
        assert caught.value.unresolved == (ox.NamedNode(BASE_LIB),)

    def test_follow_imports_false_never_calls_the_loader(self):
        loader = _Loader({})
        root = StarRuleSet(ROOT, imports_loader=as_test_loader(loader), follow_imports=False)
        assert not root.is_resolved and loader.calls == []  # the IMPORTS stay as written and nothing was asked
        assert len(root.apply_srl_rules(_graph())) == 0 and loader.calls == []

    def test_parse_ruleset_with_a_loader_that_returns_none_raises_and_with_follow_imports_false_does_not(self):
        with pytest.raises(ExecutionError) as caught:
            StarRuleSet(ROOT, imports_loader=as_test_loader(lambda iri: None))
        assert caught.value.kind == "import"
        assert not StarRuleSet(ROOT, imports_loader=as_test_loader(lambda iri: None), follow_imports=False).is_resolved

    def test_infer_query_materialize_and_plan_run_the_documents_own_rules_with_follow_imports_false(self):
        root = StarRuleSet(ROOT)
        root.follow_imports = False
        inferred = root.apply_srl_rules(_graph())
        assert len(inferred) == 0  # ex:status needs ex:exposedTo, which only the imports derive
        root.follow_imports = False
        assert len(root.query("?x ex:status ex:critical", _graph())) == 0
        root.follow_imports = False
        assert root.materialize(_graph()).inferred is not None
        root.follow_imports = False
        assert len(root.plan().strata) >= 1
        bound = StarRuleSet(ROOT, follow_imports=False)  # or bound on the object
        assert len(bound.apply_srl_rules(_graph())) == 0 and len(bound.query("?x ex:status ex:critical", _graph())) == 0
        assert bound.materialize(_graph()).inferred is not None and len(bound.plan().strata) >= 1

    def test_plan_without_a_loader_raises_like_infer(self):
        with pytest.raises(ExecutionError) as caught:
            StarRuleSet(ROOT).plan()
        assert caught.value.kind == "import" and caught.value.unresolved == (ox.NamedNode(EXPOSURE_LIB),)

    def test_infer_without_a_loader_names_the_iris_on_the_error(self):
        with pytest.raises(ExecutionError) as caught:
            StarRuleSet(ROOT).apply_srl_rules(_graph())
        assert caught.value.unresolved == (ox.NamedNode(EXPOSURE_LIB),)

    def test_the_error_survives_pickle(self):
        import pickle

        with pytest.raises(ExecutionError) as caught:
            StarRuleSet(ROOT).apply_srl_rules(_graph())
        again = pickle.loads(pickle.dumps(caught.value))
        assert again.unresolved == caught.value.unresolved and again.kind == "import"


class TestTheOneLoaderContract:
    """The loader is the one of ``starlayer.graph.imports``: a ``NamedNode``, and ``kind="rules"`` when it declares ``kind`` (or ``**kwargs``)."""

    def test_a_loader_that_declares_kind_is_told_rules(self):
        seen = []

        def loader(iri, *, kind):
            seen.append((iri, kind))
            return DOCS[iri.value]

        resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(loader))
        assert seen == [(ox.NamedNode(BASE_LIB), "rules")]

    def test_a_loader_with_kwargs_is_told_rules_and_one_with_one_argument_is_not(self):
        seen = []

        def with_kwargs(iri, **kw):
            seen.append(kw)
            return DOCS[iri.value]

        resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(with_kwargs))
        assert seen == [{"kind": "rules"}]
        resolve_imports(StarRuleSet(P + f"IMPORTS <{BASE_LIB}>"), as_test_loader(lambda iri: DOCS[iri.value]))
