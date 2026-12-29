"""Regression coverage for starlayer.shacl.extract_subgraph() - see
starlayer.shacl/subgraph_extraction.py's module docstring for the full design
(agreed with the user across several turns before implementation: multi-hop
paths keep every intervening triple with cycle detection, nested/referenced
shapes are included recursively, only the branch that actually passed is
included for sh:or/sh:xone, ambiguous "at least one" requirements widen to
include every satisfying candidate rather than picking an arbitrary one,
and only real stored triples are ever included).
"""

from starlayer.graph import StarGraph
from starlayer.shacl import StarShacl, extract_subgraph
from starlayer.shacl.engine.terms import RDF, text

RDF_TYPE = RDF.type


def _graph(data: str) -> StarGraph:
    g = StarGraph()
    g.parse(data=data, format="turtle")
    return g


def _closes(data_graph, shapes_ttl: str) -> bool:
    """The acceptance test the user specified: the extracted subgraph,
    re-validated against the same shape but with sh:closed true and no
    ignored properties, must itself conform."""
    closed_shapes = _graph(shapes_ttl)
    return StarShacl(source=closed_shapes, meta_shacl=False).validate(data_graph=data_graph).conforms


class TestBasicExtractionAndAcceptanceTest:
    """The motivating use case: a journal entry with a note added later that
    isn't part of the shape - the note must not survive extraction, and the
    result must independently conform when the shape is closed."""

    DATA = """
        @prefix ex: <http://example.org/> .
        ex:je1 a ex:JournalEntry ; ex:amount 100 ; ex:account ex:acct1 ; ex:note "later note" .
    """
    SHAPE = """
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:JEShape a sh:NodeShape ; sh:targetClass ex:JournalEntry ;
          sh:property [ sh:path ex:amount ; sh:minCount 1 ] ;
          sh:property [ sh:path ex:account ; sh:minCount 1 ] .
    """
    CLOSED_SHAPE = """
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:JEShape a sh:NodeShape ; sh:targetClass ex:JournalEntry ; sh:closed true ;
          sh:property [ sh:path ex:amount ; sh:minCount 1 ] ;
          sh:property [ sh:path ex:account ; sh:minCount 1 ] .
    """

    CLOSED_SHAPE_ALLOWING_TYPE = CLOSED_SHAPE.replace("sh:closed true ;", "sh:closed true ; sh:ignoredProperties ( rdf:type ) ;").replace(
        "@prefix sh:", "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .\n        @prefix sh:", 1
    )

    def _extract(self, **kwargs):
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        result = extract_subgraph(
            data_graph=_graph(self.DATA),
            shacl_graph=_graph(self.SHAPE),
            shape=EX.JEShape,
            focus_node=EX.je1,
            **kwargs,
        )
        return result

    def test_conforms_and_note_is_excluded(self) -> None:
        result = self._extract()
        assert len(result) > 0
        serialized = result.serialize(format="turtle")
        assert "later note" not in serialized
        assert "100" in serialized  # amount
        assert "acct1" in serialized  # account

    def test_extracted_subgraph_passes_the_closed_shape_acceptance_test(self) -> None:
        """Traversal alone (``include_targets=False``): nothing the shape does not mention, so the strict closed shape
        accepts it as it stands."""
        result = self._extract(include_targets=False)
        assert _closes(result, self.CLOSED_SHAPE) is True

    def test_with_the_target_triples_only_rdf_type_is_added(self) -> None:
        """By default the fragment also holds the triple that makes the node a target (``a ex:JournalEntry``), so the
        closed shape must let ``rdf:type`` through, and nothing else."""
        result = self._extract()
        assert _closes(result, self.CLOSED_SHAPE) is False
        assert _closes(result, self.CLOSED_SHAPE_ALLOWING_TYPE) is True
        extra = set(self._extract()) - set(self._extract(include_targets=False))
        assert {p for _, p, _ in extra} == {RDF_TYPE}

    def test_non_conforming_focus_node_gives_no_subgraph(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph("@prefix ex: <http://example.org/> . ex:je2 a ex:JournalEntry .")  # missing amount/account
        result = extract_subgraph(data_graph=data, shacl_graph=_graph(self.SHAPE), shape=EX.JEShape, focus_node=EX.je2)
        assert len(result) == 0


class TestMultiHopPaths:
    """Decision 1: a sequence path keeps every intervening triple, not just
    the endpoint."""

    def test_sequence_path_includes_both_hops(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(
            "@prefix ex: <http://example.org/> . "
            'ex:alice ex:employee ex:bob ; ex:unrelated "noise" . '
            'ex:bob ex:name "Bob" ; ex:secret "shh" .'
        )
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; "
            "sh:property [ sh:path (ex:employee ex:name) ; sh:minCount 1 ] ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "ex:bob" in serialized or "bob" in serialized
        assert "Bob" in serialized
        assert "noise" not in serialized
        assert "shh" not in serialized

    def test_zero_or_more_path_terminates_on_a_cycle_and_captures_reachable_edges(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(
            "@prefix ex: <http://example.org/> . "
            "ex:alice ex:friend ex:bob . "
            "ex:bob ex:friend ex:alice, ex:carol . "
            "ex:carol ex:friend ex:carol . "  # self-loop
            "ex:dave a ex:Unrelated ."
        )
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; "
            "sh:property [ sh:path [ sh:zeroOrMorePath ex:friend ] ; sh:minCount 1 ] ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        assert len(result) > 0
        serialized = result.serialize(format="turtle")
        assert "dave" not in serialized
        # alice, bob, carol should all appear via their friend edges,
        # including the self-loop - and it must have terminated at all
        # (this test itself timing out would be the real failure mode).
        assert sum(1 for _, p, _ in result.triples((None, None, None)) if str(p).endswith("friend>")) == 4


class TestNestedShapes:
    """Decision 2: sh:node recurses into the referenced shape."""

    def test_sh_node_includes_the_nested_shapes_own_required_triples(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(
            "@prefix ex: <http://example.org/> . "
            'ex:alice ex:employee ex:bob . ex:bob ex:name "Bob" ; ex:secret "shh" .'
        )
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:PersonShape a sh:NodeShape ; sh:property [ sh:path ex:name ; sh:minCount 1 ] . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; "
            "sh:property [ sh:path ex:employee ; sh:node ex:PersonShape ] ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "Bob" in serialized
        assert "shh" not in serialized


class TestLogicalConstraints:
    """Decision 3 (revised): sh:or includes *every* disjunct that passes -
    not just the first in list order, since sh:or only requires at least
    one to pass and more than one may legitimately conform at once. sh:xone
    includes just the one that passes, since sh:xone requires *exactly*
    one - not an arbitrary determinism choice, but the only value that can
    ever legitimately exist (see test_sh_xone below for the consequence
    when data later makes a second disjunct pass too)."""

    def test_sh_or_excludes_the_failing_branch(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(
            '@prefix ex: <http://example.org/> . ex:alice ex:email "a@example.org" ; ex:phoneUnused "555" .'
        )
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:HasEmail a sh:NodeShape ; sh:property [ sh:path ex:email ; sh:minCount 1 ] . "
            "ex:HasPhone a sh:NodeShape ; sh:property [ sh:path ex:phone ; sh:minCount 1 ] . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; sh:or ( ex:HasEmail ex:HasPhone ) ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "a@example.org" in serialized
        assert "phoneUnused" not in serialized

    def test_sh_or_includes_every_passing_branch(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(
            '@prefix ex: <http://example.org/> . ex:alice ex:email "a@example.org" ; ex:phone "555" .'
        )
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:HasEmail a sh:NodeShape ; sh:property [ sh:path ex:email ; sh:minCount 1 ] . "
            "ex:HasPhone a sh:NodeShape ; sh:property [ sh:path ex:phone ; sh:minCount 1 ] . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; sh:or ( ex:HasEmail ex:HasPhone ) ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "a@example.org" in serialized
        assert "555" in serialized

    def test_sh_xone_includes_the_one_passing_branch(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph('@prefix ex: <http://example.org/> . ex:alice ex:email "a@example.org" .')
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:HasEmail a sh:NodeShape ; sh:property [ sh:path ex:email ; sh:minCount 1 ] . "
            "ex:HasPhone a sh:NodeShape ; sh:property [ sh:path ex:phone ; sh:minCount 1 ] . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; sh:xone ( ex:HasEmail ex:HasPhone ) ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        assert len(result) > 0
        assert "a@example.org" in result.serialize(format="turtle")

    def test_sh_xone_second_passing_branch_breaks_conformance(self) -> None:
        """If data later changes so a second xone disjunct also passes,
        sh:xone itself is no longer satisfied - extraction must fail
        outright (returns an empty graph), not silently include a
        different subgraph."""
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(
            '@prefix ex: <http://example.org/> . ex:alice ex:email "a@example.org" ; ex:phone "555" .'
        )
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:HasEmail a sh:NodeShape ; sh:property [ sh:path ex:email ; sh:minCount 1 ] . "
            "ex:HasPhone a sh:NodeShape ; sh:property [ sh:path ex:phone ; sh:minCount 1 ] . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; sh:xone ( ex:HasEmail ex:HasPhone ) ."
        )
        result = extract_subgraph(data_graph=data, shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        assert len(result) == 0


class TestQualifiedValueShapeDeterminism:
    """Decision 4 (include every satisfying candidate, not just the
    minimum) plus the narrowing fix found via live testing (a candidate that
    does *not* satisfy the qualifying shape should be excluded entirely when
    sh:qualifiedValueShape is the only thing constraining the property)."""

    DATA = """
        @prefix ex: <http://example.org/> .
        ex:alice ex:employee ex:bob, ex:carol, ex:dave .
        ex:bob ex:dept ex:Sales . ex:carol ex:dept ex:Sales . ex:dave ex:dept ex:Eng .
    """

    def test_all_qualifying_candidates_are_included_non_qualifying_excluded(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; "
            "sh:property [ sh:path ex:employee ; "
            "sh:qualifiedValueShape [ sh:property [ sh:path ex:dept ; sh:hasValue ex:Sales ] ] ; "
            "sh:qualifiedMinCount 1 ] ."
        )
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "bob" in serialized and "carol" in serialized
        assert "dave" not in serialized
        assert "Eng" not in serialized

    def test_a_coexisting_plain_mincount_forces_the_full_raw_value_set(self) -> None:
        """When something else on the same property shape needs every
        value (here, a plain sh:minCount on the raw path), narrowing must
        not drop the non-qualifying candidate."""
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        shapes = _graph(
            "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
            "ex:S a sh:NodeShape ; sh:targetNode ex:alice ; "
            "sh:property [ sh:path ex:employee ; sh:minCount 3 ; "
            "sh:qualifiedValueShape [ sh:property [ sh:path ex:dept ; sh:hasValue ex:Sales ] ] ; "
            "sh:qualifiedMinCount 1 ] ."
        )
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=shapes, shape=EX.S, focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "dave" in serialized


class TestCloseShape:
    """close_shape() derives the strict, no-exemptions verification shape
    the closed-shape acceptance test needs from a shape's normal production
    form (which very often *does* need sh:ignoredProperties, e.g. for
    rdf:type) - without hand-maintaining a second, drift-prone copy."""

    PROD_SHAPE = """
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        @prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
        ex:JEShape a sh:NodeShape ; sh:targetClass ex:JournalEntry ; sh:closed true ;
          sh:ignoredProperties ( rdf:type ex:note ) ;
          sh:property [ sh:path ex:amount ; sh:minCount 1 ] ;
          sh:property [ sh:path ex:account ; sh:minCount 1 ] .
    """
    DATA = """
        @prefix ex: <http://example.org/> .
        ex:je1 a ex:JournalEntry ; ex:amount 100 ; ex:account ex:acct1 ; ex:note "reviewed by Bob" .
    """

    def test_derived_shape_keeps_closed_and_allows_only_what_extraction_adds(self) -> None:
        from tests.support.terms import SH, Namespace

        EX = Namespace("http://example.org/")
        prod_shapes = _graph(self.PROD_SHAPE)
        strict_shapes = StarShacl(source=prod_shapes).close_shape(EX.JEShape)

        closed_values = list(strict_shapes.objects(EX.JEShape, SH.closed))
        assert len(closed_values) == 1 and text(closed_values[0]) == "true"
        # the production shape's own exemptions are gone; only rdf:type remains allowed, because the shape has a class target
        # and extract_subgraph() includes the triple that makes a node a target
        ignored = list(strict_shapes.objects(EX.JEShape, SH.ignoredProperties))
        assert len(ignored) == 1
        from rdflib.collection import Collection

        assert list(Collection(strict_shapes, ignored[0])) == [RDF_TYPE]

    def test_original_shape_is_never_mutated(self) -> None:
        from tests.support.terms import SH, Namespace

        EX = Namespace("http://example.org/")
        prod_shapes = _graph(self.PROD_SHAPE)
        before = len(prod_shapes)
        StarShacl(source=prod_shapes).close_shape(EX.JEShape)
        assert len(prod_shapes) == before
        assert list(prod_shapes.objects(EX.JEShape, SH.ignoredProperties)) != []

    def test_extract_subgraph_does_not_mutate_the_callers_shapes_graph(self) -> None:
        """A real bug found while testing close_shape(): extract_subgraph()'s
        internal ShapesGraph() wrapper was mutating the caller's own
        shacl_graph in place (injecting RDFS/OWL axiom triples as a side
        effect of shape harvesting) - confirmed live before the fix that
        len(shacl_graph) grew after a single extract_subgraph() call."""
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        prod_shapes = _graph(self.PROD_SHAPE)
        before = len(prod_shapes)
        extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=prod_shapes, shape=EX.JEShape, focus_node=EX.je1)
        assert len(prod_shapes) == before

    def test_extracted_subgraph_conforms_to_the_derived_strict_shape(self) -> None:
        """The end-to-end workflow: production shape (open enough to tolerate
        rdf:type and free-form notes) -> extract_subgraph() -> close_shape()
        derives the strict version -> the extracted subgraph conforms to it
        with no exemptions beyond rdf:type (the target triple extraction now
        includes), since extraction already dropped the note."""
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        prod_shapes = _graph(self.PROD_SHAPE)
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=prod_shapes, shape=EX.JEShape, focus_node=EX.je1)
        assert len(result) > 0

        strict_shapes = StarShacl(source=prod_shapes).close_shape(EX.JEShape)
        check = StarShacl(source=strict_shapes, meta_shacl=False).validate(data_graph=result)
        assert check.conforms is True


class TestNoShapesGraphFallsBackToDataGraph:
    """2026-10-08: extract_subgraph() with no shacl_graph of its own falls
    back to data_graph itself as the shapes source - matching validate()'s
    own long-standing "data graph doubles as shapes graph" allowance, for a
    data file carrying its own embedded shapes."""

    DATA_WITH_EMBEDDED_SHAPE = """
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:JEShape a sh:NodeShape ; sh:targetClass ex:JournalEntry ;
          sh:property [ sh:path ex:amount ; sh:minCount 1 ] ;
          sh:property [ sh:path ex:account ; sh:minCount 1 ] .
        ex:je1 a ex:JournalEntry ; ex:amount 100 ; ex:account ex:acct1 ; ex:note "later note" .
    """

    def test_extract_subgraph_uses_data_graph_as_its_own_shapes_graph(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        data = _graph(self.DATA_WITH_EMBEDDED_SHAPE)
        result = extract_subgraph(data_graph=data, shape=EX.JEShape, focus_node=EX.je1)
        assert len(result) > 0
        serialized = result.serialize(format="turtle")
        assert "later note" not in serialized
        assert "100" in serialized


class TestWholeShapesGraphExtraction:
    """shape=/focus_node= are optional filters - given neither, extraction
    discovers every real entry point (shape, focus_node) pair the whole
    shapes graph declares (via pySHACL's own Shape.focus_nodes()) and
    returns the union of every conforming pair's own extraction, not a
    per-pair breakdown (decided directly with the user)."""

    DATA = """
        @prefix ex: <http://example.org/> .
        ex:alice a ex:Person ; ex:name "Alice" .
        ex:acme a ex:Company ; ex:name "Acme" .
        ex:bob a ex:Person .
    """
    SHAPES = """
        @prefix ex: <http://example.org/> .
        @prefix sh: <http://www.w3.org/ns/shacl#> .
        ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
          sh:property [ sh:path ex:name ; sh:minCount 1 ] .
        ex:CompanyShape a sh:NodeShape ; sh:targetClass ex:Company ;
          sh:property [ sh:path ex:name ; sh:minCount 1 ] .
    """

    def test_no_filters_unions_every_conforming_entry_point_across_every_shape(self) -> None:
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=_graph(self.SHAPES))
        serialized = result.serialize(format="turtle")
        assert "Alice" in serialized
        assert "Acme" in serialized

    def test_non_conforming_candidate_contributes_nothing_not_an_error(self) -> None:
        # bob (a Person with no ex:name) doesn't conform to PersonShape -
        # must be silently excluded from the union, not raise.
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=_graph(self.SHAPES))
        assert "bob" not in result.serialize(format="turtle")

    def test_shape_alone_unions_every_real_target_of_that_one_shape(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=_graph(self.SHAPES), shape=EX.PersonShape)
        serialized = result.serialize(format="turtle")
        assert "Alice" in serialized
        assert "Acme" not in serialized  # CompanyShape's own target, not PersonShape's

    def test_focus_node_alone_unions_every_shape_that_actually_targets_it(self) -> None:
        # alice is a real target of PersonShape (sh:targetClass ex:Person)
        # but not of CompanyShape - focus_node= alone must anchor to what
        # the shapes graph itself declares, not "any shape alice happens
        # to conform to" (she'd trivially conform to CompanyShape's bare
        # sh:property too, if CompanyShape ever targeted her - it doesn't).
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=_graph(self.SHAPES), focus_node=EX.alice)
        serialized = result.serialize(format="turtle")
        assert "Alice" in serialized
        assert "Acme" not in serialized

    def test_deactivated_shape_is_not_treated_as_an_entry_point(self) -> None:
        shapes = _graph(
            """
            @prefix ex: <http://example.org/> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ; sh:deactivated true ;
              sh:property [ sh:path ex:name ; sh:minCount 1 ] .
            """
        )
        result = extract_subgraph(data_graph=_graph(self.DATA), shacl_graph=shapes)
        assert len(result) == 0

    def test_both_filters_given_reproduces_the_original_single_pair_behavior(self) -> None:
        from tests.support.terms import Namespace

        EX = Namespace("http://example.org/")
        result = extract_subgraph(
            data_graph=_graph(self.DATA), shacl_graph=_graph(self.SHAPES), shape=EX.PersonShape, focus_node=EX.alice
        )
        serialized = result.serialize(format="turtle")
        assert "Alice" in serialized
        assert "Acme" not in serialized


def test_a_dataset_is_refused_and_one_of_its_graphs_is_accepted() -> None:
    import pytest
    from starlayer.graph import StarDataset

    prefixes = "@prefix ex: <http://example.org/> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
    dataset = StarDataset()
    dataset.parse(data=prefixes + "ex:a a ex:P ; ex:v 1 .", format="turtle")
    shapes = StarGraph()
    shapes.parse(
        data=prefixes + "ex:S a sh:NodeShape ; sh:targetClass ex:P ; sh:property [ sh:path ex:v ; sh:minCount 1 ] .", format="turtle"
    )
    with pytest.raises(TypeError, match="not a dataset"):
        extract_subgraph(data_graph=dataset, shacl_graph=shapes)
    assert len(extract_subgraph(data_graph=dataset.to_graph(), shacl_graph=shapes)) > 0
