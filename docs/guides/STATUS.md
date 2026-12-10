# Guide status

*First full review 2026-12-02 (no earlier per-guide review dates were recorded; the index README carries only "Last reviewed: 2026-11-17" for the whole set). Updated 2026-12-09: 01.01 and 05.01 reviewed and fixed, 05.01 split into 05.01 to 05.03, old 05.02 to 05.11 renumbered 05.04 to 05.13.*

How this was made: every guide was read in full or skimmed by heading and sample cells, its imported names and keyword arguments were checked against the current library, and all 41 notebooks were executed with `pytest tests/notebooks --notebooks` (37 ran clean, 4 failed; see below). The first pass edited nothing; the 2026-12-09 update records the fixes made since. "Last changed" is the last commit that touched the file, or "uncommitted" where the working tree differs. Update the table and the narrative when you review a guide again.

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

Ordered by impact, which is importance times how much is wrong, not by how bad the notebook is alone.

| # | Guide | Importance | Why it is on the list |
|---|---|---|---|
| 1 | 05.04 StarLayer SHACL engine | High | Runs (2026-12-10: the `owl:imports` demo, the function table and the other session's `build_form` edits are fixed). The descriptive-properties section has no runnable cell. |
| 2 | 05.12 Building on SHACL | Medium | Runs (2026-12-10: the form cells use `build_form` and `load_data`). The widget section is thin. |
| 3 | 05.09 SHACL UI | Medium | Reviewed 2026-12-10 and cleaned up (see its entry below); runs. |
| 4 | 05.06 Node expressions | High | Accurate and thorough, but 73 cells, `####` headings and a broken vocabulary table (cell 23). Its "Notes:" heading is now "Known limitations", where the dynamic SHACL note belongs. |
| 5 | 03.04 SPARQL entailment | Medium | **Fails when run** (cell 11 catches `ValueError`; the library raises `ExecutionError`). Links to the wrong guide for OWL-Direct. |
| 6 | 07.01 Serialization formats | Medium | Runs (2026-12-10: the JSON-LD cell catches `ExecutionError`). Spends space on dropped formats. |
| 7 | 05.07 SHACL and SPARQL | Medium | Self-contradictory text on `sh:validator` and `sh:nodeValidator`, and gaps (`sh:ask`, `sh:prefixes`, SPARQL targets). Its link to 05.01's Known limitations now resolves. |
| 8 | 02.04 Graph content, 02.01 Graphs | High | Accurate, but both are long and read as reference, with unnumbered subsections and typos. 02.04 should probably split `profile()` off. |
| 9 | 03.01 SPARQL | High | Sound, but the prose has many typos. Cheap to fix and widely read. |
| 10 | 06.01 and 06.04 | Medium / Low | Largely duplicate each other (sections 1 to 5). Pick one home for the registry material. 06.04 also needs the network. |
| 11 | 07.02 Backends | Medium | The `endpoint=` mirror, `sync()` and `EndpointError` appear only in the intro; one cell contradicts the intro about writes. Backend inference is not covered. |
| 12 | 02.06 Inferencing | High | In good shape. Only the regime table comes too late in the guide. |
| 13 | Appendix A | Low | The branch links are fixed; six bundled `shacl12-*` files are still not listed. |
| 14 | Everything else | Low to Medium | Mostly typos and style drift; see the narratives. |

Done since the first review: `to_json()` on `ReportResult` and `ValidationReport` (indent by default), 05.02 and 05.03 reviewed, 01.01 (install branch, optional packages, tagline, the `validate` calls) and 05.01 (split, reading results, Known limitations), the style guide moved to the numbered form, the `shacl-engine` links in Appendix A, "draft" wording removed except two status statements, `keyword` changed to `parameter` for function arguments.

Cross-cutting: [STYLE_GUIDE.md](STYLE_GUIDE.md) now prescribes the numbered form the notebooks use (`# 05.01 Title`, `## 05.01.1`). The "draft" status of a specification is stated in two places only, 05.08 (Known limitations) and 05.09 (Status of the specification), so a change in status is two edits. `docs/working/notes-on-guides.md` still lists two items that look settled (the profiling section "needs completing"; subgraph extraction "return a mapping of node to graph"). Library docstrings, one vocabulary source and some design docs still cite the old guide numbers (for example "05.07.2.1" in `validator.py`).

## Guides and review dates

| Guide | Last changed | Last reviewed | Runs clean | Status |
|---|---|---|---|---|
| 01.01 Getting started | uncommitted (2026-12-09) | 2026-12-09 | yes | Reviewed, fixes made |
| 02.01 Graphs | uncommitted (2026-11-27) | 2026-12-02 | yes | Minor issues |
| 02.02 Datasets | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 02.03 Oxigraph wrapper | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 02.04 Graph content | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 02.05 Combining and comparing | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 02.06 Inferencing | 2026-11-27 | 2026-12-02 | yes | Good |
| 02.07 OWL DL reasoning | 2026-11-26 | 2026-12-02 | yes | Minor issues |
| 02.08 Manchester syntax | 2026-11-26 | 2026-12-02 | yes | Good |
| 03.01 SPARQL | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 03.02 SPARQL 1.2 queries | 2026-11-27 | 2026-12-02 | yes | Good |
| 03.03 Preparing, extending, checking queries | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 03.04 SPARQL entailment | 2026-11-27 | 2026-12-02 | **fails** | Needs work |
| 04.01 SRL rules | 2026-11-25 | 2026-12-02 | yes | Good |
| 04.02 Running rule sets | 2026-11-27 | 2026-12-02 | yes | Good |
| 04.03 SRL more features | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 04.04 SRL vs SPARQL | 2026-11-25 | 2026-12-02 | yes | Minor issues |
| 05.01 Validating with SHACL 1.2 | split 2026-12-09 (uncommitted) | 2026-12-09 | yes | Reviewed, fixes made |
| 05.02 SHACL 1.2 constraints | new 2026-12-09 (uncommitted) | 2026-12-09 | yes | Reviewed, fixes made |
| 05.03 SHACL 1.2 targets, severity and values | new 2026-12-09 | not yet | yes | From 05.01, not yet reviewed |
| 05.04 SHACL engine | 2026-12-10 | 2026-12-02 | yes | Needs work |
| 05.05 Shapes as classes | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Good |
| 05.06 Node expressions | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Minor issues |
| 05.07 SHACL and SPARQL | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Needs work |
| 05.08 Inference rules | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Minor issues |
| 05.09 SHACL UI | 2026-12-10 | 2026-12-10 | yes | Good |
| 05.10 Profiling | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Good |
| 05.11 Subgraph extraction | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Minor issues |
| 05.12 Building on SHACL | 2026-12-10 | 2026-12-02 | yes | Minor issues |
| 05.13 SHACL evaluate | renumbered 2026-12-09 (uncommitted) | 2026-12-02 | yes | Good |
| 06.01 Schemas and ontologies | 2026-11-27 | 2026-12-02 | yes | Needs work |
| 06.02 SPARQL and SRL as RDF | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| 06.03 Manchester as RDF | 2026-11-26 | 2026-12-02 | yes | Minor issues |
| 06.04 SHACL library registry | 2026-11-27 | 2026-12-02 | yes (needs network) | Needs work |
| 07.01 Serialization formats | 2026-12-10 | 2026-12-02 | yes | Needs work |
| 07.02 Backend graph databases | 2026-11-27 | 2026-12-02 | yes | Needs work |
| 07.03 Canonical hashing | 2026-11-27 | 2026-12-02 | yes | Good |
| Appendix A Public resources | uncommitted (2026-12-09) | 2026-12-02 | yes | Needs work |
| Appendix B Complex examples (index) | 2026-11-26 | 2026-12-02 | yes | Good |
| Appendix B1 Shared parts in `sqe:` trees | 2026-11-26 | 2026-12-02 | yes | Needs work |
| Appendix B2 DL reasoning example | 2026-11-27 | 2026-12-02 | yes | Minor issues |
| Appendix C Manchester reference | 2026-11-25 | 2026-12-02 | yes | Good |
| Appendix D Error classification | 2026-11-27 | 2026-12-02 | yes | Good |
| Appendix E Objects as dicts, JSON and tables | uncommitted (2026-12-10) | 2026-12-10 | yes | Reviewed, done |

The three `parked-*.md` files in this folder are text cut from 02.03, 02.05 and 02.07 and kept until it is placed elsewhere or dropped. They are not guides. The 02.07 one holds RustDL claims that were not re-checked against rustdl 0.4.x.

## Narrative status

### 01 Getting started

**01.01 Getting started** (High, reviewed 2026-12-09). Fixed with John in a review doc: the install fallback now uses `@main`, the opening says rdflib is optional (pointing to 02.03.3) and needs Python 3.10 or later, the install text says the restart error is expected, a row value is explained, and the two `validate` calls are written the same way, and the query and validation examples print `to_json()` and `to_table()`. John confirmed it is in good shape. It runs clean.

### 02 Graphs

**02.01 Graphs** (High, minor issues). A well-sequenced tour of reifiers, triple terms, annotations and Turtle 1.2 syntax, with an example per construct and current API names. The reifier example is built three times in overlapping ways, a nested example is hard to follow, and there are typos (`reqiored`, `HRSytem`).

**02.02 Datasets** (Medium, minor issues). Compact and correct on named graphs and reification across them. It does not show parsing TriG into a dataset, removing a graph, querying across graphs or `from_rdflib`, and its section numbers are inconsistent.

**02.03 Oxigraph wrapper** (Medium, minor issues). Explains `.ox` versus `.store` and why writes should go through the wrapper, with a convincing cache demonstration. Typos, a forward reference to 03.04, and the install hint (`starlayer-reasoning`) should agree with the extra's name. Two sections were cut and parked.

**02.04 Graph content** (High, minor issues). Thorough, reference-style coverage of terms, Python values, lists, walks, prefixes and `profile()`. Long, with unnumbered `###` subsections, a garbled `profile()` bullet list and a "run the setup cell first" instruction that differs from the standard. Splitting `profile()` out would help.

**02.05 Combining and comparing** (Medium, minor issues). Accurate, with runnable code throughout. Sections 3 to 5 are rougher than 1 and 2: typos, a loose description of blank-node alignment that never names `min_overlap`/`max_changes` (parked), and no failing-import example.

**02.06 Inferencing** (High, good). The central reasoning guide: regimes, delta and in-place modes, inconsistency detection and a support table. Current and consistent with 02.07 and 03.04. The regime table sits at the end though the opening points to it, and two "use it when" cells are empty.

**02.07 OWL DL reasoning** (Medium, minor issues). Short and clear. The RustDL claims were written for an older version and not re-checked, RustDL is run without a comparison to HermiT, and the install cell runs code that stops the notebook if it fails.

**02.08 Manchester syntax** (Low, good). A concise how-to for `parse`/`serialize` with `format="manchester"`. It changes the global default prefixes without saying so loudly, and shows only OWL-RL reasoning.

### 03 SPARQL

**03.01 SPARQL** (High, minor issues). Sound coverage of queries, results, DESCRIBE and Update, but dense with typos (`SELETCT`, `delcare`, `paramater`) and one DESCRIBE statement that is engine behaviour presented as fact. Cheap to polish.

**03.02 SPARQL 1.2 queries** (Medium, good). Complete for the 1.2 query features, with a shared example graph. Small prose slips and a second numbering scheme inside code comments.

**03.03 Preparing, extending, checking** (Medium, minor issues). Four loosely related topics (`relevant_subgraph`, `StarQuery`, custom functions, `check_query`) with good explanations but an opening that is a list. The `check_query` warnings are not enumerated; no links to 07.03 or 05.11.

**03.04 SPARQL entailment** (Medium, needs work). **Fails when run:** cell 11 catches `ValueError` where the library now raises `ExecutionError` for an unsupported regime. The OWL-Direct link goes to Appendix B2 rather than 02.07, the timing demo is not reproducible, and the cache caveat is thinner than in 02.06.

### 04 SRL

**04.01 SRL** (High, good). A clean, incremental tutorial; every name checks out. An empty final cell and two typos.

**04.02 Running rule sets** (Medium, good). Thorough and consistent with the error scheme. Long; contains change history (`WHERE DATA` became `WHERE GROUND`) that belongs in release notes, and its `GROUND` material is repeated in 04.04. The `materialize()` section is thin.

**04.03 More features** (Medium, minor issues). Triple terms, paths, aggregates and `inference=`/`schema=`. The final `NOW()` section has no code, the aggregate list omits AVG, SAMPLE and GROUP_CONCAT without saying they are unsupported, and there is no "SRL or SHACL rules?" guidance (parked note).

**04.04 SRL vs SPARQL** (Medium, minor issues). Comprehensive and well organised but the largest guide (about 72 KB, 14 sections). Candidates to split; bold pseudo-headings, four-level numbering, and a reused variable that makes it order-sensitive.

### 05 SHACL

**05.01 Validating with SHACL 1.2** (High, reviewed 2026-12-09). Split into three guides. 05.01 keeps validating, reading the result (including `report_results()`), errors, entailment and rules, naming graphs and recording the configuration; it now has a tagline, a Known limitations section and no fourth-level headings. Wording was agreed with John comment by comment in a review doc: specifications rather than drafts, parameters rather than keywords, and a pointer to where `apply_rules()` and `build_form()` are covered.

**05.02 SHACL 1.2 constraints** (High, reviewed 2026-12-09). Cut from 05.01 and reviewed with John in a review doc. Fixed: the setup cell (an unused import and a comment naming a variable it does not define), two headings that did not match their code or content, the section 2 intro, wording in `sh:uniqueValuesFor` ("any of" the listed properties, `sh:minCount` on a property shape), the `sh:rootClass` example text, and the repeated processor comment, which the same pass also removed from 05.01, 05.03, 05.05 and 05.10. All SHACL 1.2 constraints the engine implements are shown in 05.02 or 05.03.

**05.03 SHACL 1.2 targets, severity and values** (High, reviewed 2026-12-09). Cut from 05.01 and reviewed with John in a review doc. It is the first guide to print results with `to_json()` (a `ValidationReport` now writes `conforms`, `conformance_disallows` and its results), which replaced hand-written reads of the report graph in three sections. Also: a new section 05.03.2 intro, the `sh:conformanceDisallows` wording (the parameters are `allow_infos` and `allow_warnings`), processor-level `allow_warnings`, a note on pairing `sh:defaultValue` with `sh:minCount`, and the sentence on how `sh:lessThan` sees added values.

**05.04 The StarLayer SHACL engine** (High, needs work; was 05.02). Useful overview of the processor and functions. It runs: on 2026-12-10 the other session's held edits (`build_form`) were applied, the imports demo was fixed (the loader's graph must declare the import's IRI), `evaluate_expression` was added to the function table and two stale links were corrected. The descriptive-properties section has no runnable cell; typos.

**05.05 Shapes as classes** (Medium, good). Focused and accurate. A long opening cell and one cell packing a list and rules together.

**05.06 Node expressions** (High, minor issues). Accurate and thorough, built from "what is a node expression" to custom functions, with every example run. Too long (73 cells), `####` headings, a malformed vocabulary table row (cell 23), a year-dependent example, and no "Known limitations" section where "dynamic SHACL is not supported" belongs.

**05.07 SHACL and SPARQL** (Medium, needs work). `sh:sparql` and user-defined components work, but cell 12 contradicts itself on `sh:validator`/`sh:propertyValidator`/`sh:nodeValidator`, the Known limitations link to 05.01 is broken, and it omits `sh:ask`, `sh:prefixes`/`sh:declare`, SPARQL targets and `sh:message` placeholders. Its assertions match report text instead of using `report_results()`.

**05.08 Inference rules** (Medium, minor issues). Complete: both rule kinds, ordering, rule sets, provenance, error table, limitations, citing the new rules draft. Small style problems; some cells use the function form where the guide says it teaches the processor; a hard-coded status date in its limitations.

**05.09 SHACL UI** (Medium, reviewed 2026-12-10; was 05.07). Runs. The code matches the 30 Nov draft (pinned widgets win, no default score, `implemented=`). On 2026-12-10 the prose that was mid-edit was cleaned up: the three copies of the "05.09.3.1" heading and the stale drafts in 05.09.4.1 (they still described `field.widgets`, `NO_VALUE` and `values=`) were removed, the scoring algorithm and per-shape choice became 05.09.5 "Selection in depth" and the UI section became 05.09.6, the pinned-widget matcher example moved into 05.09.3.3, typos and the `(insert refernece)` notes were fixed, the print helpers became `to_table()`, and the last example opts out of the default scores with an empty scoring graph. Two things to watch: the guide now explains scoring without the default catalog (StarLayer's baseline scores are on by default) and says so only in the last example, and the built-in widget appendix was not checked against the specification.

**05.10 Profiling** (Medium, good). All three profiling activities now have a section with a runnable example, so the note that it "needs completing" no longer holds. Long and dense in places.

**05.11 Subgraph extraction** (Medium, minor issues). Matches the `extract_subgraph` signature and has a real limitations section. The ledger vocabulary in the hash-and-verify section does not say whether it is a library feature or a pattern, and `include_targets=True` as the default is not discussed. The note about returning a mapping of node to graph is unresolved.

**05.12 Building on SHACL** (Medium, minor issues; was 05.10). Runs (the other session's held cells were applied on 2026-12-10, so the form cells use `build_form` and `load_data`). A clear tour of the editor-facing helpers; names are current. The widget section is thin, the component-parameter section has no code, and `warnings.simplefilter("ignore")` hides warnings from the cells that follow. (Uncommitted edits.)

**05.13 SHACL evaluate** (Medium, good). Short and correct. `validate=True`, `focus_nodes=` and `properties=` are described but never shown, and the closing "Related guides" list is the see-also pattern the style guide discourages.

### 06 Schemas and ontologies

**06.01 Schemas and ontologies** (Medium, needs work). Opening is vague with typos, and sections 1 to 5 duplicate 06.04. One of the two should be the registry guide.

**06.02 SPARQL and SRL as RDF** (Low, minor issues). Deep, accurate reference that uses current names (including `FormatError` kind, line and column). Dense, 61 KB, four-level numbering, two code cells back to back without explanation.

**06.03 Manchester as RDF** (Low, minor issues). A well-organised parse, edit, render, compile and validate walkthrough. It omits the `base=` option and has no limitations note.

**06.04 SHACL library registry** (Low, needs work). Accurate but largely duplicates 06.01. Cell 17 fetches from GitHub, so the notebook fails offline and does not say so. Its title ("SHACL library") is narrower than its content.

### 07 Other

**07.01 Serialization formats** (Medium, needs work). Runs: on 2026-12-10 cell 23 was changed to catch `ExecutionError` (kind `unsupported`) for JSON-LD with triple terms, and the RDF/XML cell writes blank nodes with `bnode_labels="short"`. Spends space on dropped formats (`trix12`, `longturtle12`), does not cover the `rdf_version="1.1"` export that 07.02 points to.

**07.02 Backend graph databases** (Medium, needs work). Promises three ways to go beyond memory and gives two sections. The `endpoint=` mirror, `sync()`, `max_age=` and `EndpointError` live only in the intro; cell 6 says StarLayer has no write function for an endpoint, contradicting the intro. Inference on a backend is not covered.

**07.03 Canonical hashing** (Medium, good). Short and correct, honest about RDFC-1.0 and RDF 1.2. An empty heading cell and a hash copied from earlier output.

### Appendices

**Appendix A Public resources** (Low, needs work). The 17 GitHub links now use `main`. The catalog still lists only one of the seven bundled SHACL files.

**Appendix B Complex examples** (Low, good). A two-entry index; nothing to fix.

**Appendix B1 Shared parts in `sqe:` trees** (Low, needs work). Good idea, unproofed prose: many typos, an unfenced Turtle block that renders badly, a cell that depends on an earlier one.

**Appendix B2 DL reasoning example** (Low, minor issues). A well-built 20-person example with current error handling. Long, slow to run (about 23 s), machine-dependent timing claims stated as facts.

**Appendix C Manchester reference** (Medium, good). Clean construct-by-construct reference.

**Appendix D Error classification** (High, good). Current with the new error scheme, with live registries and a cascade demo. A dangling "(see below)"; 07.02 should link here for `EndpointError`.

**Appendix E Objects as dicts, JSON and tables** (Medium, reviewed 2026-12-10). Reviewed with John in a review doc and done. Describes `to_dict()` (a full dump), `to_json()` (readable by default; `typed=True` with `prefixes="full"` equals `to_dict()`) and `to_table()` (on a query `Result` and a `ValidationReport`), and says a graph is shown with `serialize()`. Built for it: the methods on every non-graph object, including forms, searches, settings (an `Endpoint` shows `headers` as `omitted`), `Namespace` and errors. It runs clean.

## Next steps

1. Add `to_json()` to other result objects as each guide needs them (`ValueCheck`, `WidgetTraceCandidate`, ...), and use it in the guides that print objects field by field.
2. Decide how 05.09 should present StarLayer's default scores (the baseline catalog used when no scoring graph is given), which most of its examples bypass with their own scoring graphs.
3. Update the guide numbers cited in library docstrings, the UI vocabulary source and the design docs, and rebuild the generated docs.
4. Decide the 06.01 / 06.04 overlap, which is a decision, not an edit.

Limits of this review: reviewers read the notebooks and checked names and signatures; rendered outputs were verified only through the execution run, and the run does not check that printed output matches the prose. Links in the markdown were not checked beyond what the reviewers noted. Notebooks changed on 2026-12-09 (01.01, 05.01 to 05.13, Appendix A, the style guide, the README) are not yet committed.
