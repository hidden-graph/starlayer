# Guide status

*Reviewed 2026-12-11, all 44 guides (the previous full review was earlier the same day).*

How this was made: seven read-only reviewers read all 44 notebooks cell by cell (grouped by chapter), with their printed outputs, and checked every imported name, keyword argument and link against the library and the files. All 44 notebooks were executed with `pytest tests/notebooks/test_guide_notebooks.py --notebooks` (44 passed). The run does not check that printed output matches the prose. "Last changed" is the last commit that changed the file's content, not counting file renames and link rewrites. Update the table and the narrative when you review a guide again.

Readers' importance is my judgment of how many readers reach the guide and how central it is to learning StarLayer.

## How to update this document

Do this after a batch of guide edits, or when the library changes in a way that touches the guides. Only a full pass moves the review date at the top; a single re-review changes just that guide's row and narrative.

1. **Run the notebooks.** From `packages/starlayer`: `.venv/bin/python -m pytest tests/notebooks/test_guide_notebooks.py --notebooks -p no:cacheprovider -W ignore -q` (about a minute; the repo's `.venv` is at the checkout root). A failure message names the cell. A notebook that needs the network (06.04) or an optional package is reported as the test treats it. This is the only check that cells still run; it does not compare printed output with the prose.
2. **Get last-changed dates.** `git log -1 --format=%cs -- docs/guides/<file>` for each notebook; `git status --short docs/guides` shows the ones with uncommitted edits, which the table marks "uncommitted" (with the last commit date in brackets). Do not touch those notebooks if another session is editing them.
3. **Review the content**, read-only, one pass per notebook (one agent per group of four to eight notebooks works well, grouped by chapter). Give each reviewer the same brief: do not edit or run anything that changes the repo, use the session scratchpad, and for each notebook report `Status: Good | Minor issues | Needs work | Poor`, `Audience importance: High | Medium | Low`, a two to four sentence summary and up to six concrete issues with a cell number. They should check:
   - that imported names and keyword arguments exist in the library (the API overview `docs/generated/api-overview.generated.md` or `starlayer/` itself);
   - stale or contradicting statements, leftover `CLAUDE:`/TODO notes, empty cells, placeholders;
   - gaps in the topic, and what [STYLE_GUIDE.md](STYLE_GUIDE.md) requires;
   - the known-gaps list in `docs/working/notes-on-guides.md`, which should be reconciled (drop items that are done).
   Tell them which recent API or spec changes to look for (the last review named the widget-selection renames and the error scheme).
4. **Update the file.** Set the "Reviewed" date at the top; update each row of the table (last changed, last reviewed, runs clean, status) and each narrative; rewrite the priority list. Rank it by importance times how much is wrong, not by how bad a notebook is alone: a widely read guide with a small fault outranks a niche guide in poor shape. Failing notebooks and wrong statements rank above style drift.
5. **Do not edit guides in the same step.** Fixes go through `docs/guides-staging/stage` (`scripts/guide_staging.py`) with approval per batch, as for any guide edit. After fixing a guide, re-run step 1 for it and change its row.
6. **Check** `pytest tests/repo/test_guide_staging.py tests/repo/test_hunt_docs_notebooks.py tests/kg/unit/test_notebook_links.py` still passes, since they read this folder. Add a new guide to the table when it is added to [README.md](README.md).

## Priority review list

Ordered by impact, which is importance times how much is wrong, not by how bad the notebook is alone. A wrong statement or a broken instruction ranks above style drift.

| # | Guide | Importance | Why it is on the list |
|---|---|---|---|
| 1 | 02.01 Graphs | High | Cell 22 calls `g.objects((EX.report123, None, None))`, which returns nothing (checked: the tuple form is not a pattern; `g.objects(EX.report123)` returns the reifiers), so the "assert the triples" loop adds nothing and the text implies it did. The second print in cells 16, 18 and 24 is labelled "canonical form" but repeats the same call and output. |
| 2 | 05.11 Subgraph extraction | Medium | The text and a final `print` say extraction dropped `rdf:type` and the strict shape needs no exemptions, but the printed strict shape still has `sh:ignoredProperties ( rdf:type )`. "Section 05.11.2" should be 05.11.3; "Example 7.2" and "the discussion above" point to nothing; the opening is abstract. |
| 3 | 05.07 SHACL and SPARQL | Medium | The thinnest SHACL guide (19 cells): no `sh:ask`, `sh:prefixes` / `sh:declare`, `$PATH`, `$shapesGraph`, `sh:SPARQLRule` or `sh:failure` (the `constraint-query` kind in 05.04 is never shown). Success is checked by matching report text. The `sh:propertyValidator` example prints `conforms: True` with no explanation. |
| 4 | 05.04 StarLayer SHACL engine | High | `evaluate_expression()` is sent to 05.06, which never mentions it, and to 05.12 in the error table; its one demonstration is in this guide. The function index has no row for `StarForm` or `load_data` and does not say that `select_widgets()` scores with the baseline catalog by default. Cells 19 and 21 redefine `EX`, `SH` and `XSD`. |
| 5 | 05.09 SHACL UI | Medium | The baseline default catalog is explained only in a comment (cell 59); the `build_form` docstring still says `None` means no catalog. Cells 50 to 54 say they reuse the scoring graph from 05.09.3.3 but build another; cell 21 says a matcher rejects a widget everywhere except Bob's bio while the trace in cell 20 shows it matched on Alice's birthday; the reprs of `WidgetTrace`, `Candidate` and `Condition` are typed as Markdown and the real class is `WidgetTraceCandidate`; the custom widget namespace differs between cells 33 and 47. |
| 6 | 07.02 Where the data lives | Medium | Only the on-disk store runs. The endpoint mirror, `sync()`, `max_age=`, `pull=False` and `path=` with `endpoint=` have nothing runnable, and the `SERVICE` cell saves only "skipping". The byte-per-triple figures are unsourced. |
| 7 | 06.01 and 06.04 | Medium / Low | They duplicate each other (list, load, validate, `derive_conforms_to`). 06.04 lists 5 prefix pairs plus `shacl_shacl` while the registry has 18 entries, needs the network for cell 17 without saying so, and calls `spexpr_owl` a vocabulary where the registry says `syntax-tree-graph`. 06.01 promises text-to-object parsing it does not cover, and its Manchester bullet links 02.08, not 06.03. |
| 8 | 03.01 SPARQL | High | Typos are fixed. The "Bindings" printout is the raw pyoxigraph repr; `base=`, `FROM` / `GRAPH` / default-union querying, `SERVICE`, `LOAD` / `CLEAR` / `DROP`, `imports_loader` and `ignore_imports` are not covered; cell 11 re-creates `g_team` against the "run top to bottom" rule. |
| 9 | 05.06 and 05.08 | High / Medium | 05.06 is 73 cells with `####` headings (STYLE_GUIDE section 4), an example that is correct only in 2026 and a `StarLayerFidelityWarning` in cell 42 that the text does not explain. 05.08 has an unnumbered heading, plain-text guide references and a live timestamp in cell 57; the text says the rule adds `rdf:reifies` but the grouped output hides it. |
| 10 | 05.12 Building on SHACL | Medium | `StarForm` `save`, `changes`, `search` and `refresh` are not shown; the widget section is one call; `warnings.simplefilter("ignore")` hides every later warning; cell 12 builds `sh:path` by hand although `SH` is imported. |
| 11 | 02.02, 02.03, 02.04, 02.05 | Medium / High | 02.02: bold "3.1" and "3.2" contradict the headings, nothing parses TriG or N-Quads into a dataset, no graph removal, union semantics or `from_rdflib`. 02.03: cell 8 uses names from 02.03.1, nothing links to 07.02, and the parked 02.03 file points at a section that no longer exists. 02.04: unnumbered `###` headings, a garbled `profile()` list, a setup cell that defines too little. 02.05: `min_overlap` and `max_changes` are not named, no failing-import example, `skolemize` shows no IRI. |
| 12 | 02.07 and 02.08 | Medium | 02.07: the install cell raises on purpose, which breaks "Run all"; RustDL is shown with no HermiT comparison; an unnumbered "Appendix" heading. 02.08: `set_default_prefixes` persists for the kernel and the text does not say so; the OWL RL contrast is not shown. |
| 13 | 03.02, 03.03, 03.04 | High / Medium | 03.02: in-cell labels "2.1", "3.1" do not match 03.02.x; the last two sentences repeat. 03.03: the `check_query` warning names an unexplained `sqe:where` pattern, `StarQuery` does not accept custom functions (not said), no link to 05.11 or 07.03. 03.04: "DL reasoning guide" links to Appendix B2 instead of 02.07, and `OWL-Direct` is never exercised. |
| 14 | 04.02, 04.03, 04.04 | Medium | 04.02: the `validate_sparql_tree()` table row names no import; a case labelled "a rule that depends on itself" has two rules. 04.03: the `NOW()` section is two sentences with no code. 04.04: `INSERT DATA` is in the summary but not the section; the dataset claim has no demonstration; the same cleanup update is repeated three times. |
| 15 | Appendix D and the library | Medium | The error registry now says `sqe: tree`. Not covered: `to_dict()` / `to_json()` on errors, a cascade that includes `ShapeError` and `EndpointError`, and seven undemonstrated `ExecutionError` kinds. |
| 16 | Appendix B1, C, A | Low / Medium | B1: the Turtle snippet in cell 7 is unfenced and starts with a stray `[`, and the whole private tree is printed. C: an unexplained `StarLayerFidelityWarning` in the output of cell 37; `PositiveInt` is defined as `>= 0`; no limits note. A: lists none of the bundled `shacl12-*` files except `shacl12-shacl.ttl`, and says it is "a work in progress". |
| 17 | README and STYLE_GUIDE | Medium | README: "Last reviewed 2026-11-17", the Appendix A and D descriptions, the "How to run" claim. STYLE_GUIDE: names guides that no longer exist (`04a` to `04f`, `06b`), says "21 notebooks", and has no appendix numbering or template. |

Cross-cutting:
- Every import, keyword argument and link in the 44 notebooks resolves. No notebook uses `pretty=`, a removed format alias or `srl:`. No notebook has a leftover `CLAUDE:` or TODO note or an empty cell.
- The grouped default and `format="flat"` are used consistently, and 07.01 covers the RDF 1.1 write and read. 02.01 and 02.03 do not mention `parse(..., rdf_version="1.1")`, and 01.01 does not mention the `sqe:` syntax-tree route.
- Saved outputs in 05.10 (cells 6, 19 and 31) and Appendix C (cell 37) include `StarLayerFidelityWarning` text, some with local file paths, and nothing in the text explains them. 05.06 (cell 42) and 05.11 (cell 31) have the same.
- Style drift: `####` headings in 05.06 and 05.08 (STYLE_GUIDE section 4), unnumbered `###` headings in 02.04, 05.08 and 02.07, and appendix sections numbered "1." instead of "A.1".
- Many guides open with a list or a general statement rather than one concrete capability (STYLE_GUIDE section 2): 01.01, 02.01 to 02.05, 03.03, 03.04, 04.03, 05.01, 05.12, 06.01, Appendices A to C and E.
- Setup cells repeat the `SH` / `set_default_prefixes` boilerplate. `set_default_prefixes` changes a process-wide setting in 02.04, 02.08, 05.13 and Appendix C without saying so.
- Cells in several guides depend on variables from earlier cells (02.03, 02.04, 04.04, 05.01, 05.10, 06.02, 06.03, B1), so running one section alone fails.
- Timings and years in prose depend on the machine or the run date: 03.04, 05.06 (ages), 05.08 (a timestamp), 06.04 (network), Appendix B2.
- Unused imports and variables: 04.03 (`isomorphic`), 04.04 (`StarLayerDataset`), 05.01 (`SH`), 05.03 (`report_results`), 05.04 (`target_nodes`, `validate`).
- `docs/working/notes-on-guides.md`: item 8 (complete the profiling section) is done and can be dropped; item 7 (introduce `StarLayerSchema` when SHACL starts) is not done and the term appears nowhere in the library or the guides; item 9 (inference on a backend) is open; item 11 (registry URLs) is open.
- Statements found in the review that are not checked against the library or the spec: 02.06 (the RDFS table says "full RDFS data ruleset" while 02.06.2.2 lists a subset); 02.07 ("OWL 2 RL cannot reason by cases"); 05.02 ("only one `sh:datatype` value" next to a list of datatypes); 05.04 (`sh:maxCount` "recomputed" against "never stricter"); 05.08 (the `max_triples` arithmetic and "21 passes"); 05.12 (`sh:Graph` where `sh:ShapesGraph` is likely meant); Appendix A (the `shacl_shacl` entry).
- Spelling and wording were last proofread across all notebooks, the README and the STYLE_GUIDE on 2026-12-11.

## Guides and review dates

| Guide | Last changed | Last reviewed | Runs clean | Status |
|---|---|---|---|---|
| 01.01 Getting started | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.01 Graphs | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 02.02 Working with datasets | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.03 The Oxigraph-backed graph | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.04 Reading and building graph content | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.05 Combining and comparing graphs | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.06 Inferencing using RDF, RDFS and OWL 2 RL | 2026-12-11 | 2026-12-11 | yes | Good |
| 02.07 OWL 2 DL reasoning | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.08 OWL 2 Manchester syntax | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 03.01 SPARQL | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 03.02 SPARQL 1.2 in queries | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 03.03 Preparing, extending and checking queries | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 03.04 SPARQL entailment | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 04.01 SRL (SPARQL Rules) | 2026-12-11 | 2026-12-11 | yes | Good |
| 04.02 SRL: how a rule set runs | 2026-12-11 | 2026-12-11 | yes | Good |
| 04.03 SRL: more features | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 04.04 SRL vs. SPARQL | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.01 Validating with SHACL 1.2 | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.02 SHACL 1.2 constraints | 2026-12-11 | 2026-12-11 | yes | Good |
| 05.03 SHACL 1.2 targets, severity and values | 2026-12-11 | 2026-12-11 | yes | Good |
| 05.04 The StarLayer SHACL engine | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.05 SHACL shapes as classes | 2026-12-11 | 2026-12-11 | yes | Good |
| 05.06 SHACL 1.2 node expressions | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.07 SHACL and SPARQL | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 05.08 SHACL inference rules | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.09 SHACL UI | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.10 SHACL profiling | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.11 SHACL shape-scoped subgraph extraction | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 05.12 Building on SHACL | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.13 SHACL evaluate | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 06.01 StarLayer schemas and ontologies | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 06.02 SPARQL queries, updates and rules as RDF | 2026-12-11 | 2026-12-11 | yes | Good |
| 06.03 OWL Manchester syntax as RDF | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 06.04 The SHACL library registry | 2026-12-11 | 2026-12-11 | yes (needs network) | Needs work |
| 07.01 Serialization formats | 2026-12-11 | 2026-12-11 | yes | Good |
| 07.02 Where the data lives | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 07.03 Graph comparison and canonical hashing | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| Appendix A Public resources | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| Appendix B Complex examples (index) | 2026-12-11 | 2026-12-11 | yes | Good |
| Appendix B1 Named, shared parts in sqe: syntax trees | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| Appendix B2 A complex DL reasoning example | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| Appendix C OWL 2 Manchester syntax reference | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| Appendix D How StarLayer classifies errors | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| Appendix E Objects as dicts, JSON and tables | 2026-12-11 | 2026-12-11 | yes | Minor issues |

## Narrative status

### 01 Getting started

**01.01 Getting started** (High, minor issues). Install, build, query and validate all run and the text matches the output. The tagline says what the library is, not one concrete capability it unlocks; the "How to run" cell is not the standard sentence and does not mention Python 3.10 or a JVM; the install cell raises on purpose, so a run-all on a fresh machine reports a failure; `update()`, `infer()` and the `sqe:` route are not mentioned.

### 02 Graphs

**02.01 Graphs** (High, needs work). A well-ordered tour of triple terms, reifiers, annotations and Turtle 1.2 syntax with current APIs. Cell 22 has a real fault: `g.objects((EX.report123, None, None))` returns nothing, so the "assert the triples" loop adds nothing. The second print in cells 16, 18 and 24 repeats the first. The reifier example is built three times (cells 5 to 7). No coverage of `rdf_version="1.1"`.

**02.02 Working with datasets** (Medium, minor issues). Correct and compact. The bold "3.1" and "3.2" in cell 12 contradict the headings. Missing: parsing TriG or N-Quads into a `StarLayerDataset`, graph removal, querying across graphs and default versus union semantics, `from_rdflib`, quad iteration. Unused imports in cell 3.

**02.03 The Oxigraph-backed graph** (Medium, minor issues). A method table for `.ox`, two loading routes and a working rdflib round trip. Cell 8 depends on names from 02.03.1; nothing links to 07.02 for on-disk, read-only or remote stores; the RDF 1.1 encoding shown in cell 8 is not linked to `parse(rdf_version="1.1")`; the parked 02.03 file points at a section that no longer exists.

**02.04 Reading and building graph content** (High, minor issues). Thorough and accurate on terms, lists, walks, prefixes and `profile()`. Unnumbered `###` headings (cells 13, 15, 23), a garbled `profile()` list (cell 25), a setup cell that defines only `EXL`, `NamedNode` and `literal` while later cells use more, `value()` used but never explained, and `set_default_prefixes(None)` in cell 22 is process-wide.

**02.05 Combining and comparing graphs** (Medium, minor issues). The set operators, `diff` and `GraphDelta` and `align_blank_nodes` are correct. Later sections are thin: `min_overlap` and `max_changes` are not named, there is no failing-import example although cell 10 describes one, `mode="in-place"` and `ignore_imports=True` are not shown, and `skolemize` prints no IRI.

**02.06 Inferencing using RDF, RDFS and OWL 2 RL** (High, good). The central reasoning guide, with before and after output per regime, delta and in-place modes and a regime table. The RDFS table says "full RDFS data ruleset" while 02.06.2.2 lists four rules; cell 21 cites "(4.1)" and "(4.2)" instead of full section numbers; there is no limitations section.

**02.07 OWL 2 DL reasoning** (Medium, minor issues). Disjunction, inconsistency and unsatisfiable classes, each contrasted with RL. The install cell raises on purpose and breaks "Run all"; an unnumbered "Appendix" heading duplicates the link in cell 13; RustDL is shown with no HermiT comparison; "far more time than OWL 2 RL" has no numbers.

**02.08 OWL 2 Manchester syntax** (Medium, minor issues). Parse, serialize, edit, reason and errors, with matching output. `set_default_prefixes` persists for the kernel and the text says "every new graph" only; the RL contrast is not shown; there is no list of constructs that do not round-trip.

### 03 SPARQL

**03.01 SPARQL** (High, minor issues). SELECT, ASK, CONSTRUCT, DESCRIBE, prefixes, result serialization and updates, with accurate output. The "Bindings" printout is the raw pyoxigraph repr; `base=`, `FROM` / `GRAPH`, `SERVICE`, `LOAD` / `CLEAR` / `DROP`, `imports_loader` and `ignore_imports` are not covered; cell 11 re-creates `g_team`; `result.triples` is mentioned and not shown.

**03.02 SPARQL 1.2 in queries** (High, minor issues). Triple functions, annotation and reifier syntax, language and direction functions and `VERSION`, all against one shared graph with matching output. In-cell labels "2.1", "3.1", "4.2", "5.1" do not match 03.02.x; `EX` and `RDF` are unused; the last two sentences repeat; a leading `print()` and the type name `Triple` expose pyoxigraph.

**03.03 Preparing, extending and checking queries** (Medium, minor issues). `relevant_subgraph`, `StarQuery`, custom functions and aggregates, and `check_query`, each shown working. The tagline is generic; the `check_query` warning prints an unexplained `sqe:where` pattern; `StarQuery` does not accept custom functions and the guide does not say so; no link to 05.11 or 07.03; no `ASK` or `CONSTRUCT` example for `relevant_subgraph`.

**03.04 SPARQL entailment** (Medium, minor issues). Four regimes, caching with `recompute=`, inconsistency and rejected arguments; the timing demonstration matches the text. "DL reasoning guide" links to Appendix B2 instead of 02.07; cell 7 leaves a `<StarLayerGraph ...>` repr as output; `OWL-Direct` is never exercised; no limitations section.

### 04 SRL

**04.01 SRL (SPARQL Rules)** (High, good). A clean incremental tour with outputs that match the prose: rules, joins, recursion, `FILTER`, `NOT`, `SET`, new nodes, `query()`. The opening says what SRL is, not what it unlocks; a `StarLayerDataset` input is claimed and not shown; cell 21 prints only qnames so the dict-per-match shape is not shown.

**04.02 SRL: how a rule set runs** (Medium, good). The plan, run-once rules, rejection cases, errors, `materialize()`, `DATA`, `GROUND` and `IMPORTS`, with a useful reference table. Cell 4 prose uses `:frontend` while the code uses `ex:`; the table row for `validate_sparql_tree()` names no import (06.02.4 has it); a case labelled "a rule that depends on itself" is two rules; "three steps" is followed by a fourth way.

**04.03 SRL: more features** (Medium, minor issues). Triple terms, annotations, provenance, paths, `GROUP`, entailment and `schema=`. Section 04.03.6 (`NOW()`) is two sentences with no code and is not in the opening list; `isomorphic` is imported and unused; a comment in cell 5 points to a "safe" rule in 04.03.4 that is not there.

**04.04 SRL vs. SPARQL** (Medium, minor issues). A thorough comparison, with each construct checked against a `CONSTRUCT` using `isomorphic()`. At 49 cells it is at the size limit. `StarLayerDataset` is imported and unused; the dataset claim (cell 8) and custom functions (cell 49) have no demonstration; the summary lists `INSERT DATA` but the section does not; the same cleanup update appears three times.

### 05 SHACL

**05.01 Validating with SHACL 1.2** (High, minor issues). `validate()`, `StarShaclProcessor`, reading results, `validate_each`, `ShapeError` kinds, entailment, rules, graph naming and configuration, with cross-references that resolve. The opening is four paragraphs with SHACL-AF history before the first example; a markdown cell repeats printed output; `SH` is unused; `people` and `shapes` are rebound for different graphs; `abort_on_first`, validating a Store directly and `result.to_json()` are not shown.

**05.02 SHACL 1.2 constraints** (Medium, good). Each constraint has a conforming and a non-conforming case, and the printed reports match the prose. The tagline says `validate()` but every cell uses `StarShaclProcessor.validate()`; a Value Node line prints a real line break inside quotes; one "NOTE" uses a different style from the rest.

**05.03 SHACL 1.2 targets, severity and values** (Medium, good). Clear sections on `targetWhere`, `sh:shape`, severities, annotation overrides, `conformanceDisallows`, `defaultValue` and `values`. `report_results` is imported and unused; cell 17 says each student is shown as conforming or failing but only failures print; `show()` has a different signature from other guides; `allow_warnings` is referenced before it is explained.

**05.04 The StarLayer SHACL engine** (High, minor issues). The engine index: function and method table, processor settings, imports, `derive_shape`, `meta_validate`, error kinds and descriptive properties, with outputs that match. `evaluate_expression()` is sent to 05.06 and 05.12, neither of which covers it; no row for `StarForm` or `load_data`; the default baseline catalog is not stated; cells 19 and 21 redefine `EX`, `SH` and `XSD`; the fidelity warning suppressed in cell 11 is not explained.

**05.05 SHACL shapes as classes** (Medium, good). Three focused sections with runnable examples whose output matches. The "closed shape that is not a class must target via `sh:targetClass`" rule in cell 8 has no example.

**05.06 SHACL 1.2 node expressions** (High, minor issues). A complete, progressive tour of use sites, the `shnex:` vocabulary, `sparql:` built-ins and custom functions, with output that matches each description. 73 cells; `####` headings in cells 25, 27 and 53 to 61; "in 2026 Alice is 36" depends on `sparql:now()`; cell 42 shows an unexplained `StarLayerFidelityWarning`; no summary table of all functions.

**05.07 SHACL and SPARQL** (Medium, needs work). `sh:sparql`, `sh:resultAnnotation`, user-defined components and calling a custom function from a query. The examples run, but coverage is shallow: no `sh:ask`, `sh:prefixes` / `sh:declare`, `$PATH`, `$shapesGraph`, `sh:SPARQLRule` or `sh:failure`; success is checked by matching report text; the `sh:propertyValidator` example prints `conforms: True` unexplained; no `sh:nodeValidator` example.

**05.08 SHACL inference rules** (Medium, minor issues). Complete and accurate, with one runnable example per concept and an error table. The heading in cell 5 is unnumbered; references to 02.06, 02.07, 04.01 and Getting Started are plain text; cell 57 prints a live timestamp; the prose says the rule adds `rdf:reifies` but the grouped output does not show it; the library's own message ends "raise max_iterations=".

**05.09 SHACL UI** (Medium, minor issues). Accurate on `select_widgets`, `explain_widgets`, `WidgetField` and the accept matchers, with explain traces. The baseline default catalog is introduced only in a comment (cell 59); several cells describe a scoring graph the code does not use; cell 21 conflicts with the trace in cell 20; the `WidgetTrace`, `Candidate` and `Condition` reprs are typed as Markdown, not run.

**05.10 SHACL profiling** (Medium, minor issues). All three profiling activities have runnable examples, but the guide is dense. Saved outputs contain `StarLayerFidelityWarning` text with local paths (cells 6, 19, 31); the printed comment in cell 24 says no default widget scoring catalog ships with the library, which contradicts the baseline catalog; "SHACL 1.2 Profiling" and "profiles" are both used; cell 16 depends on earlier state.

**05.11 SHACL shape-scoped subgraph extraction** (Medium, needs work). The examples run and are clear, but the prose disagrees with the output: the text says extraction dropped `rdf:type` and the strict shape needs no exemptions, while the printed shape has `sh:ignoredProperties ( rdf:type )`. "Section 05.11.2" should be 05.11.3; "Example 7.2" and "the discussion above" point to nothing; the opening is abstract; cell 31 shows a `StarLayerFidelityWarning` and a raw `<NamedNode ...>` list.

**05.12 Building on SHACL** (Medium, minor issues). A current tour of the editor-facing helpers; every call is correct. `warnings.simplefilter("ignore")` in cell 3 hides all later warnings; `StarForm` `save`, `changes`, `search` and `refresh` are not shown; the widget section is one call; the opening is a list of questions; `sh:Graph` in cell 23's text probably means `sh:ShapesGraph`.

**05.13 SHACL evaluate** (Medium, minor issues). Short and correct, with a concrete opening. `validate=True`, `focus_nodes=`, `properties=`, `rules_entailment=` and `inference=` are not shown; `set_default_prefixes()` is process-wide; a "see section 05.10.2" comment is stale; "Related guides" is a see-also list, not a numbered section.

### 06 Schemas and ontologies

**06.01 StarLayer schemas and ontologies** (Medium, needs work). A short registry tour (list, load, validate with SKOS, conformance chain) that runs. Sections 1 to 5 largely repeat 06.04; the opening promises text-to-object and text-to-tree parsing but the body covers only the registry; the Manchester bullet links 02.08, not 06.03; `skos_shacl` is loaded three times; `shapes_graph_resource=` is not used here although 06.04.5 uses it.

**06.02 SPARQL queries, updates and rules as RDF** (Medium, good). Clear and consistent with the one `sqe:` vocabulary: text to tree, editing, shared parts, validation, rule sets and errors with `kind`, `line` and `col`, and outputs that match. Section 06.04.3 is cited for `sqe_shacl` but is a SKOS demo; later cells depend on earlier edits to `tree`; no `validate_sparql_tree` example on an update tree.

**06.03 OWL Manchester syntax as RDF** (Low, minor issues). A complete walkthrough: parse to tree, edit, render, compile to OWL, validate. Output matches the text. The tree stores IRIs in full, so the round trip is not faithful to the prefixed text and the guide does not say so; the validation report is shown differently from 06.02 (no `to_table()`); the edit needs low-level `graph.add` calls; no `base=` option and no limitations note.

**06.04 The SHACL library registry** (Low, needs work). Covers the registry but is out of date and overlaps 06.01. The table lists 5 prefix pairs plus `shacl_shacl` while the registry has 18 entries; cell 17 fetches from GitHub and the guide does not say a network is needed; `local_loader` and adding a custom entry are not covered; cell 14's "06.04.5 above" reads oddly.

### 07 Other

**07.01 Serialization formats** (High, good). Grouped default, `format="flat"`, `bnode_labels`, JSON-LD limits and the RDF 1.1 write and read are shown and match the library; the format table matches `formats.py`. The `FormatError` for a malformed encoding and direction literals through the 1.1 encoding are prose only; `destination=` and `encoding=` are described and not run; `base=` is not mentioned.

**07.02 Where the data lives** (Medium, needs work). On-disk stores have a runnable example and the `rdf_version="1.1"` reference is correct. The endpoint mirror, `sync()`, `max_age=`, `pull=False` and `path=` with `endpoint=` have nothing runnable; the `SERVICE` cell saves only "skipping"; the byte-per-triple figures are unsourced; backend inference (notes item 9) is not covered.

**07.03 Graph comparison and canonical hashing** (Medium, minor issues). Clear, honest about RDFC-1.0 and RDF 1.2, with demonstrations that match. The introduction is heavy for three cells; `rdfc_native` is described and not used here; `hash_algorithm=` and `sha384` are not shown; no dataset or triple-term example; the committed hash in cell 8 is hard-coded.

### Appendices

**Appendix A Public resources** (Low, minor issues). A catalog of the bundled ontologies, shapes and profiles with links that resolve; the `sqe:` row is correct. It lists none of the `shacl12-vocabulary`, `-shacl-rules`, `-shacl-starlayer`, `-shacl-ui`, `-shacl-ui-scores` or `shacl-ui-baseline` files, omits `query-library.generated.md`, and says it is "a work in progress".

**Appendix B Complex examples** (Low, good). A two-entry index; nothing to fix.

**Appendix B1 Named, shared parts in `sqe:` syntax trees** (Low, minor issues). A worked example of two queries sharing a named filter; outputs match and `validate_sparql_tree` conforms. The Turtle snippet in cell 7 is unfenced and starts with a stray `[`; cell 6 prints the whole private tree; the guide does not say whether sharing applies to SRL rule sets or updates.

**Appendix B2 A complex DL reasoning example** (Low, minor issues). A long, self-checking 20-employee assignment problem; the printed results are consistent and the 02.07 anchor resolves. Timings (about 20 s) are hardware-dependent and stated as fact; "unchanged from before" refers to an earlier version; sections are numbered `1.x`.

**Appendix C OWL 2 Manchester syntax reference** (Medium, minor issues). A construct-by-construct reference with text, explanation and the resulting Turtle. Not covered: `Ontology:` / `Import:`, `inverse` property expressions, `AnnotationProperty:` frames, property `EquivalentTo:` / `DisjointWith:`, data facets other than `>=` / `<=`. Cell 37's output includes an unexplained `StarLayerFidelityWarning`; `PositiveInt` is defined as `>= 0`; no limits note.

**Appendix D How StarLayer classifies errors** (Medium, minor issues). Explains `StarLayerError`, `FormatError`, `ShapeError`, `ExecutionError` and `EndpointError` with `KINDS`, `reraise_unless` and an `except` cascade; outputs match. `to_dict()` and `to_json()` on errors are not covered; the cascade never shows `ShapeError` or `EndpointError`; seven `ExecutionError` kinds are only listed; the setup has two helpers before the first idea.

**Appendix E Objects as dicts, JSON and tables** (Medium, minor issues). A short tour of `to_dict()`, `to_json()` and `to_table()`; the objects named exist. `typed=True`, `prefixes="full"`, `prefixes=True` and `indent` are described and not run; "all StarLayer objects that are not a graph have `to_dict()` and `to_json()`" is too broad; E.5.1 is a single subsection.

## Next steps

1. Work down the priority list. Each item is a small edit through staging, except the 06.01 / 06.04 overlap (step 3) and the baseline catalog (step 4).
2. Fix the README's stale entries (the review date, the Appendix A and D descriptions, the "How to run" claim) and drop notes-on-guides item 8.
3. Decide the 06.01 / 06.04 overlap (a decision, not an edit) and whether `StarLayerSchema` (notes item 7) is still a term to introduce.
4. Decide how 05.09 should present StarLayer's default scores (the baseline catalog), which most of its examples bypass, and correct the `build_form` docstring that still says `None` means no catalog.
5. Update the guide numbers cited in library docstrings, the UI vocabulary source and the design docs (for example "05.07.2.1" in `validator.py`), and rebuild the generated docs.
6. Add `to_json()` to other result objects as each guide needs them (`ValueCheck`, `WidgetTraceCandidate`, ...).
7. Give the appendices a numbering scheme and a template in STYLE_GUIDE.md, and bring its guide names and counts up to date.

Limits of this review: reviewers read the notebooks and checked names, signatures and links; rendered outputs were verified through the execution run, which does not check that printed output matches the prose, and by the reviewers reading them. The 02.01 cell 22 fault was reproduced; the other findings are the reviewers' readings and were not each re-checked.
