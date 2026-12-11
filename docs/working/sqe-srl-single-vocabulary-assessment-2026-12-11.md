# One ontology and one shapes file for the SPARQL and SRL syntax trees: assessment (2026-12-11)

Status: assessment for John to decide. Nothing in the code, tests, guides or ontologies was changed to produce it. It follows
`syntax-tree-framework-plan-2026-11-25.md`, which left "a shared namespace for terms both SPARQL and SRL use" (Q11 of
`sqe-vocabulary-table-2026-11-25.md`) deferred until the encoding decision. The encoding decision has since been carried out
(ordinals, the grammar-named vocabulary), so Q11 is now the open question. Counts below are from a read of the working tree on
2026-12-11; where something was read quickly and not traced, it says so.

## Decisions (John, 2026-12-11)

- D1: everything stays in `sqe:`; `srl:` is retired, no alias.
- D2: a separate negation body element, not a Filter holding `sqe:NotExists`.
- D4: the SRL restrictions are shapes on the context (head, body, data), not on the class.
- D5: validation is one function. The public surface already is: `sparql_to_tree`, `tree_to_sparql` and `validate_sparql_tree` (`sparql/syntax_tree.py`) handle queries, updates and rule sets and choose the vocabulary by the root class. What merges is the code behind it: `validate_sqe_tree` and `validate_srl_tree`, and the two `sqe:` / `srl:` shapes graphs, become one pipeline over one shapes graph, so the dispatch and `_merge_reports` go. No public name changes.
- D3 (DATA) and D6 (aggregation): no preference. Defaults taken unless changed: `Data` stays its own class holding triple patterns; an SRL aggregation is an `sqe:Alias` with a `spexpr:` aggregate in it, and the COUNT, MIN, MAX and SUM limits are a shape.

Built on branch `sqe-srl-one-vocabulary` (2026-12-11); see "What was built" at the end. One refinement of D4: the rule containers keep names of their own (`sqe:head`, `body`, `inner`, `pattern`, `dataTriples`, `keys`, `aggregations`) instead of reusing `sqe:template` / `sqe:where`, because a shape can then target "the objects of a rule container" and a query's patterns are never checked as rule elements.

## 1. Short answer

- It is feasible, and most of the hard part is already done. `spexpr:` (expressions, variables, paths), `tree:` (ordered children)
  and the term encoder are shared, and SRL text is already parsed by the SPARQL parser (`parse_srl.py` builds on `parse_sparql._Parser`).
  What is separate is only the small `srl:` vocabulary (47 lines of ontology, 523 of shapes, 27 shapes) and the SRL tree writer and
  decoder in `srl.py` (about 250 lines). The SRL evaluator does not read the tree at all: it works on the `RuleSet` object
  (`_srl_ast.py`, `srl_eval.py`), so the merge does not touch rule evaluation.
- The work is mostly decisions, then a mechanical merge. Six decisions (section 4) shape the result; two of them (the namespace and
  how negation is encoded) have real consequences.
- Recommended shape: one vocabulary, in the existing `sqe:` namespace (so the 977 stored query triples in `query-library.ttl`
  and the 24 stored queries do not change), with the SRL constructs added as a rule-set family and the SRL restrictions written as
  shapes on the context (the rule's head, body and data), not on the class. `srl:` is retired with no alias, as for every earlier
  rename.
- Size: a vocabulary and shapes merge of about 600 lines of Turtle edited, about 400 lines of Python changed or deleted, about
  ten test files, and the SRL half of guide 06.02 plus a few mentions elsewhere. No evaluator, parser or SQE query code changes.
  I would plan it as four stages (section 5).
- The extra gain beyond tidiness: a rule and a `CONSTRUCT` query become the same tree shape, so "this CONSTRUCT as a rule" (the
  SPARQL-to-SRL translator parked in the 04c note) becomes a tree rewrite plus a shape check, not a second parser.

## 2. Where the two stand today

| Piece | SPARQL (`sqe:`) | SRL (`srl:`) | Shared already |
|---|---|---|---|
| Ontology | `sqe-ontology.ttl`, 310 lines, about 60 classes | `srl-ontology.ttl`, 47 lines, 11 classes | `spexpr-ontology.ttl` (224), `tree-ontology.ttl` (16) |
| Shapes | `sqe_shapes.ttl`, 1,246 lines, 62 shapes, 10 `sh:sparql` constraints | `srl_shapes.ttl`, 523 lines, 27 shapes, 16 `sh:sparql` constraints (14 are the SRL 4.2 well-formedness conditions) | `spexpr_shapes.ttl` (426), `tree_shapes.ttl` (71) |
| Tree writer and reader | `parse_sparql._Encoder` writes it, `sqe/to_text.py` reads it | `srl.py` `_Writer` and `_decode_*` (lines 249 to 495), same encoder for expressions | the term and expression encoder |
| Validation pipeline | `sqe/shapes.py` (195 lines) | `srl.py` lines 730 to 910 (about 170 lines) | each builds its own shapes graph, merges the shared graphs by hand |
| Text parser | `parse_sparql.py` (2,245 lines) | `parse_srl.py` (319 lines) on top of the SPARQL parser | the parser |
| What the tree is used for | edit and validate a query | edit and validate a rule set; the evaluator uses the AST | |

Three leaks show that the separation is already thin: SRL's triple terms are written as `sqe:TripleTerm` and SRL decodes them with
`sqe.vocab`; the registry lists `sqe_owl`, `sqe_shacl`, `srl_owl`, `srl_shacl` separately but their shapes both import `spexpr_shacl` and
`tree_shacl`; and five term-position shapes (term, subject, predicate or variable, triple pattern, triple-term subject and predicate)
exist twice.

## 3. Concept by concept

| Concept | `sqe:` today | `srl:` today | In one vocabulary |
|---|---|---|---|
| Triple pattern | `sqe:TriplePattern` (subject, predicate, object; predicate may be a path) | `srl:TriplePattern` (same three properties, no paths) | One class. "No path" is a shape on the rule's head, body and data, not a second class |
| Triple term | `sqe:TripleTerm` | reuses it | One class; the 4.2 rule that a triple term is not a subject or predicate is a shape on rule contexts |
| FILTER | `sqe:Filter` (`sqe:expr`) | `srl:FilterElement` (`srl:expr`) | `sqe:Filter` |
| SET / BIND | `sqe:Bind` (`sqe:var`, `sqe:expr`) | `srl:AssignmentElement` (`srl:var`, `srl:expr`) | `sqe:Bind`; the text keyword (BIND or SET) follows the root |
| Head | `sqe:ConstructQuery` with `sqe:template` (ordered triple patterns) | `srl:Rule` `srl:head` (ordered triple patterns) | `sqe:template`, same meaning |
| Body | `sqe:where` (ordered pattern elements) | `srl:body` (ordered body elements) | `sqe:where`, with the SRL subset as a shape |
| Aggregation | `sqe:Alias` (var plus an aggregate expression such as `spexpr:COUNT`), `sqe:groupBy`, `sqe:having`, on a select | `srl:GroupElement` with `srl:Aggregation` (var, `srl:function` as a string, `srl:argument`, `srl:distinct`) | `srl:Aggregation` is an `sqe:Alias` with a `spexpr:` aggregate in it: the same pair. The string function and argument fields go. `sqe:GroupElement` (keys, pattern, aggregations) stays an SRL-only construct |
| Negation | `sqe:Exists` / `sqe:NotExists` are expressions, used inside a filter or any expression | `srl:NegationElement`: a body element with `srl:inner` and a `negationEvalground` flag | Different. See decision D2 |
| DATA | `sqe:InsertData` (quads) | `srl:Data` (ground triples) | `srl:Data` stays a block of triple patterns (see D3) |
| Rule, rule set, imports, ids, `evalground` | none | `srl:Rule`, `srl:RuleSet`, `srl:imports`, `srl:id`, `srl:ruleEvalground` | New classes in the merged vocabulary |
| Query forms, OPTIONAL, UNION, MINUS, GRAPH, VALUES, SERVICE, sub-select, dataset clauses, update operations, prologue | `sqe:` | none | `sqe:` only; SRL's restrictions forbid all of them in a rule |
| Expressions, variables, paths | `spexpr:` | `spexpr:` | unchanged |
| Ordered children | `tree:ord` | `tree:ord` | unchanged |

So the SRL vocabulary is mostly a subset of the SPARQL one plus a rule-set layer. The merge adds roughly six classes
(`RuleSet`, `Rule`, `Data`, a negation element, a group element, and the `evalground` flags) to `sqe:` and removes five (`srl:TriplePattern`,
`FilterElement`, `AssignmentElement`, `Aggregation`, `BodyElement` and the three union classes that become shapes).

## 4. Decisions

**D1. Namespace.** Options:
1. Add the SRL constructs to `sqe:` and retire `srl:` (recommended). The IRI says "query-edit", which is a misnomer for rules
   but it is only a label; `query-library.ttl` (977 `sqe:` occurrences), the stored trees, guide 06.02, B1 (60 mentions), the
   tests and `scripts/` keep working.
2. A new neutral namespace for both (for example `sx:`). Cleaner, but it moves every stored `sqe:` tree: the 977 occurrences
   in the query library, the generated knowledge graph, about 150 test and guide mentions and the registry names. With no alias,
   old trees stop validating. I would not do it as part of this merge.
3. One file, two namespaces. Cheap, and it satisfies "a single file", but the vocabulary stays duplicated (the same
   `Filter`, `TriplePattern`, `Bind`), which is the actual cost.

Note the conflict with an earlier decision: the 2026-11-25 notes say SRL keeps its spec section 4.1 names. Option 1 keeps
those names for the constructs that exist only in SRL (`RuleSet`, `Rule`, `evalground`, imports) and uses the SPARQL names where
the construct is the same one. If the SRL spec is still moving (the draft of 2026-11-19), that is worth confirming first.

**D2. Negation.** An SRL `NOT { ... }` is a body element and SRL forbids EXISTS inside a FILTER or SET expression. A SPARQL
`sqe:NotExists` is an expression. Encoding an SRL negation as a `sqe:Filter` holding `sqe:NotExists` would make a rule tree a
literal subset of a query tree, but then the SRL rule "no EXISTS in a filter" would have to say "except as the whole filter", and the
`GROUND` flag would hang on an expression class. Recommendation: keep a separate negation body element (`sqe:Negation`, with
`sqe:where` for its inner list and the flag). The CONSTRUCT-to-rule rewrite then maps a top-level `FILTER NOT EXISTS` to it; it is
one rule in the translator.

**D3. DATA.** `srl:Data` holds ground triples with no graph. Reusing `sqe:InsertData` brings quads and graph names that SRL does not
have. Keep `Data` as its own small class holding `sqe:TriplePattern` children. No change to the DATA text.

**D4. How the SRL restrictions are expressed.** Today they are in shapes that target `srl:` classes, so the restriction follows the
class. After the merge there is one `sqe:TriplePattern`, so the restriction must follow the context: the rule's `sqe:template`,
`sqe:where` and `srl:Data` triples are checked against narrower node shapes (`sh:node` on the property), and the 14 SRL 4.2
SPARQL constraints target the rule elements. This is the one real change in how the shapes are written. It also means a query and a rule
are validated by the same shapes graph with no profile switch: a rule tree is checked by the rule shapes because it has a `sqe:Rule`.

**D5. The two validate functions.** `sqe_validate` and `srl_validate` can stay, with their extras (the engine check for a query, the
ordering check and the 4.2 Python gate for a rule set). Both would build the same shapes graph. Whether `sqe_validate` of a rule set
should succeed is a choice; I would make both accept both (a generic `validate_tree` is in the framework plan), keeping the two
names for callers.

**D6. SRL aggregation functions.** SRL allows only COUNT, MIN, MAX and SUM, and `*` only for COUNT with `distinct` only on COUNT. With
`sqe:Alias` and `spexpr:` aggregates, those become one shape on the group element, and the text renderer reads the aggregate
class instead of a string. This changes the stored form of an SRL aggregation (the `srl:function` string goes), so any stored `srl:`
tree is invalid afterwards. I found no stored `srl:` tree in the repository outside tests and the 06.02 guide.

## 5. Work

| Stage | What | Rough size |
|---|---|---|
| 0. Decide | D1 to D6; confirm the SRL spec names are stable | a conversation and a short decision note |
| 1. Vocabulary and shapes | Add the rule-set classes and properties to `sqe-ontology.ttl`; fold `srl_shapes.ttl` into `sqe_shapes.ttl`; remove the five duplicate term-position shapes; re-point the 14 4.2 constraints and the structure shapes to the merged names; delete `srl-ontology.ttl` and `srl_shapes.ttl` | about 300 lines of ontology and shapes written, 570 deleted |
| 2. Python | `srl.py`: the vocabulary constants, `_Writer`, `_decode_*` and `_ordering_problems` read and write `sqe:` terms (about 250 lines); one validation pipeline in place of `sqe/shapes.py` and `srl.py` lines 730 to 910 (about 370 lines to about 200); drop `srl_owl` and `srl_shacl` from the registry, `starlayer-profiles.ttl` (5 mentions), `starontology/__init__.py` (9) and the `srl:` prefix lines in `skos-ontology.ttl` and `shacl12-vocabulary.ttl`; a test that an old name does not return | about 400 lines changed or deleted |
| 3. Tests | `test_srl_shapes`, `test_srl_ordinals`, `test_srl_evalground`, `test_srl_to_rdf`, `test_srl_errors`, `test_srl_group` (the six `test_srl_*` files), `test_starontology`, the tree-shape test, `tests/support` and `tests/repo`; the conformance corpus (`tests/sparql/srl_conformance`) runs from text and should not need changes, which would be the check that the merge preserved behaviour | about 10 files |
| 4. Guides and docs | 06.02 (81 `srl:` mentions in the SRL walkthrough), 06.01 (7), 06.04 (3), 05.10 (2), Appendix A and D, 03.03 (1); generated API docs; the `starontology` and `sparql` CLAUDE notes | one large notebook edit and four small ones, through staging |
| 5. Optional | A function that rewrites a `CONSTRUCT` tree as a rule when it fits the SRL subset (the 04c parked idea) | its own piece of work |

Stages 1 and 2 have to land together (the shapes and the writer name the same terms); 3 follows with them. Stage 4 can follow. The
per-stage check is the one the earlier unification used: the same findings on the same corpus. Here that is the 443 rule sets
and the 4.2 results that the SRL shapes tests already compare, plus the 24 stored queries rendering as before.

## 6. Risks and costs

- A larger shapes graph is compiled for every tree validation. The SRL shapes target classes a query tree does not have, so most
  of the extra constraints select nothing, but I did not measure it. The framework plan measured `sqe_validate` of a 4,000-triple
  query at 0.6 s and `srl_validate` of 40 rules at 1.4 s; those two numbers are the baseline to compare after the merge.
- "No path in a rule" and "no triple term as subject or predicate" move from class-level to context-level shapes. A context shape
  is easy to leave out when someone adds a new place a triple pattern can appear; a test per context (head, body, data, negation
  inner, group pattern) would pin it.
- The `sqe:` label ("query-edit") will say less about the content. Documentation and the registry label can change without
  changing the IRI; renaming the IRI later is the D1 option 2 cost.
- The SRL specification is still a draft, and the SRL part of the vocabulary follows its section 4.1. Merging puts those names in
  the namespace the stable SPARQL trees use. A spec change would then be an edit to the shared vocabulary, with no
  separate SRL file to absorb it.
- The two `starlayer.sparql` error and result surfaces (`FormatError` kinds `sparql` and `srl`) need no change.

## 7. Not checked

- Whether any application outside this repository stores `srl:` trees (the workbench and the apps showed no `sqe:` or `srl:` use in the
  2026-11-25 search; I did not repeat it).
- The cost of the merged shapes graph (above).
- Whether the SRL 4.2 constraints can be re-pointed unchanged. I read their targets and the structure, not every constraint body; the
  ones that name `srl:` classes inside their SPARQL text (the in-scope and in-use constraints) need the closest reading in stage 1.
- The `skos-ontology.ttl` and `shacl12-vocabulary.ttl` `srl:` prefix lines were seen in a search only. They look like prefix declarations,
  not uses.

## What was built (2026-12-11)

- **Vocabulary and shapes.** `sqe-ontology.ttl` has the five new classes (`RuleSet`, `Rule`, `Data`, `NegationElement`, `GroupElement`) and the containers and flags; `sqe_shapes.ttl` holds the rule shapes, the 14 section 4.2 constraints and the unresolved-imports warning, ported from `srl_shapes.ttl`; `srl/` is deleted, with its registry entries (`srl_owl`, `srl_shacl`), the `srl` prefix and the profile resources (the SparqlRL profile now lists the `sqe_` pair). An SRL aggregation is an `sqe:Alias` holding a `spexpr:COUNT`, `MIN`, `MAX` or `SUM`; its COUNT-only DISTINCT and `*` rules are a shape on `sqe:aggregations`.
- **Code.** `srl.py` writes and reads `sqe:` terms (`_Writer`, `_decode_*`, constants from `sqe/vocab.py`); its own validation pipeline (about 170 lines) is gone. `sqe/shapes.py::validate_tree` is the one function behind `validate_sparql_tree` (shapes, then Oxigraph on each query, then the rule-set ordering), and `syntax_tree.py` lost `_merge_reports`. No public name changed.
- **Shapes targeting.** The constraints about a FILTER or SET target `sqe:Filter` / `sqe:Bind` with a guard that the node is in a rule container; targeting the container objects made 40 rules take 0.72 s instead of 0.46 s (a constraint then runs on every element of every class). The ones about a triple pattern target the container objects.
- **Measured** (`docs/working` scratch benchmark; same machine): 3 rules 0.03 s before, 0.04 s after; 40 rules 0.46 s before, 0.49 s after; a 300-pattern SELECT 0.91 s before, 0.88 s after.
- **Tests.** 10,102 passed, 444 skipped, 18 xfailed over `tests/sparql`, `tests/repo`, `tests/starontology`, `tests/graph/unit`, `tests/kg`, `tests/packaging` and the two SHACL integration files that touch the sqe validation; the opt-in SRL conformance suite 967 passed; the 3 opt-in `sqe_coverage` failures are `test_sqe_modifiers.py` cases that pass rdflib terms into the library and are unrelated. `test_sqe_ordinals.py` now covers a rule set, so every ordered rule container is exercised.
- **Guides.** 06.02 is one narrative in `sqe:` (the rule-set sections no longer name a second ontology), and 06.01, 06.04, 05.10, Appendix A and the README follow.
