# Guide status

*Second full review 2026-12-11. The first was 2026-12-02 (no earlier per-guide review dates were recorded; the index README carries only "Last reviewed: 2026-11-17" for the whole set). Between them: 01.01 and 05.01 reviewed and fixed and 05.01 split into 05.01 to 05.03 (2026-12-09), 05.09 and Appendix E reviewed (2026-12-10), and on 2026-12-11 the file names were made to follow the titles.*

How this was made: seven read-only reviewers read all 44 notebooks cell by cell (grouped by chapter), checked every imported name, keyword argument and link against the current library and files, and compared each guide with the previous review; all 44 notebooks were executed with `pytest tests/notebooks/test_guide_notebooks.py --notebooks` (44 passed, 82 s). Nothing was edited in this pass. The run does not check that printed output matches the prose. "Last changed" is the last commit that changed the file's content, not counting the 2026-12-11 renames and the link rewrites that came with them. Update the table and the narrative when you review a guide again.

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
| 1 | 02.07 OWL 2 DL reasoning | Medium | Install fallback fixed 2026-12-11 (`@main`). The install cell still stops the notebook with a `RuntimeError`, which breaks "Run all". |
| 2 | 05.04 StarLayer SHACL engine | High | Fixed 2026-12-11: the kinds table (now all 13), the wrong link, the descriptive-properties section now runs, typos. Still open: no row for `StarForm` / `load_data` in the index, and the baseline-catalog default is not said. |
| 3 | 05.06 and 05.07 | High / Medium | The contradiction is fixed 2026-12-11: calling a custom function from `sh:select` works, so 05.07 has a new section 05.07.3 with a runnable example, the `sh:validator` text is corrected, the stale anchor and a wrong "not parsed as SPARQL" limitation are removed. Still open: 05.07 lacks `sh:ask`, `sh:prefixes` and SPARQL targets; 05.06 is 73 cells with `####` headings and a year-dependent example. |
| 4 | 05.09 SHACL UI | Medium | Known limitations corrected 2026-12-11 (`build_form` does labels and languages). Still open: the baseline default catalog is explained only in the last example's comment. |
| 5 | 07.02 Where the data lives | Medium | The writes contradiction, `.store.flush()` and the "three ways" wording are fixed 2026-12-11 and `EndpointError` is linked to Appendix D. Still open: nothing runnable for the endpoint mirror, `sync()` or `max_age=`; backend inference is not covered. |
| 6 | 07.01 Serialization formats | Medium | Never shows `rdf_version="1.1"`, which 07.02 points to. About a third of the text is on dropped formats (`trix12`, `longturtle12`, `longturtle`). |
| 7 | 03.01 SPARQL | High | Sound, but the typos asked for in the first review are still there (`SELETCT`, `delcare`, `paramater`, "does not exists"). Cheap to fix and widely read. |
| 8 | 06.01, 06.03, 06.04 | Medium / Low | 06.01 and 06.04 still duplicate each other (sections 1 to 5), and 06.04 lists only seven of the 18 registry entries and needs the network without saying so. 06.03's reference to the non-existent `sqe_validate()` and `srl_validate()` was removed 2026-12-11. |
| 9 | 05.12 Building on SHACL | Medium | `StarForm` save, search, `changes` and `refresh` are not mentioned; the widget section is thin; the component-parameter section has no code; `warnings.simplefilter("ignore")` hides every later warning. |
| 10 | 02.04, 02.01, 02.02 | High / High / Medium | Accurate. 02.04 has unnumbered `###` headings, a garbled `profile()` list and its setup cell does not define what later cells use; 02.01 has two typos and a reifier example built three times; 02.02 has wrong bold section numbers and no TriG parsing, graph removal or `from_rdflib`. |
| 11 | 02.03 Oxigraph-backed graph | Medium | Reworked and consistent. The README still says the wrapper matters because raw `.store` writes skip cache tracking, which the guide no longer says; cell 8 relies on names from section 02.03.1; no link to 07.02 for creating on-disk or remote stores. |
| 12 | 05.01 to 05.05, 05.08, 05.10, 05.11, 05.13 | High to Medium | Small items: unused `SH` and a stale "see section 05.01.2" comment (05.01, 05.04, 05.05), unused imports (05.03, 05.04), a bold-pseudo-heading opening (05.05), `####` headings and a hard-coded draft date (05.08), stale cross-references (05.11), unshown `validate=`, `focus_nodes=`, `properties=` and a see-also list (05.13). |
| 13 | 03.03, 03.04, 04.03, 04.04 | Medium | 03.04 links "DL reasoning guide" to Appendix B2 instead of 02.07; 03.03 does not link to 05.11 or 07.03; 04.03 has an untested `NOW()` section and does not say AVG, SAMPLE and GROUP_CONCAT are unsupported; 04.04 has bold pseudo-headings and is order-sensitive. |
| 14 | Appendix A, B1, B2, D | Low | A lists one of the bundled `shacl12-*` files (the dead `starontology.trig` row was removed 2026-12-11); B1 has many typos and an unfenced Turtle block; B2 states timings as fact; D has a dangling "(see below)" and the README promises sections it does not have. |
| 15 | README | Medium | Stale entries: "Last reviewed 2026-11-17", "three processing modes" (05.01 lists four), "all eight RDF 1.2 formats" (07.01 covers six), 07.02 and 07.03 titles differ from the notebooks, Appendix D description. |

Fixed on 2026-12-11 (the wrong or broken items): the 02.07 install fallback, the 05.04 tables and links, the 05.06/05.07 contradiction, the 05.09 limitations, the 07.02 writes contradiction, the 06.03 sentence and the Appendix A dead link. Done since the first review: `to_json()` on `ReportResult` and `ValidationReport`, 05.02 and 05.03 reviewed, 01.01 and 05.01 reviewed and fixed, 05.04 runs (imports demo, function table, `build_form` edits), 05.09 cleaned up, 05.12 uses `build_form` and `load_data`, 07.01 catches `ExecutionError`, 07.01 to 07.03 use `as_store()` and `.ox`, 02.03 reworked, Appendix E written, the style guide moved to the numbered form, Appendix A links use `main`, 03.04 cell 11 catches `ExecutionError`, 04.02's `materialize()` section has a runnable example, 05.10 has all three activities, and the guide file names follow the titles (2026-12-11).

Cross-cutting:
- Every import, keyword argument and link in the 44 notebooks resolves, including the new file names. No notebook has a leftover `CLAUDE:` or TODO note or an empty cell.
- Style drift is concentrated in 05.06, 05.08 and 05.09 (`####`, second person, unnumbered headings). Appendices A, B1, B2 and C number sections "1." instead of "A.1"; B1, B2 and C add a second link to the Guide Index cell.
- Many guides open with a list or a general statement rather than one concrete capability (STYLE_GUIDE section 2): 01.01, 02.01, 02.02, 02.03, 02.04, 03.03, 03.04, 05.05, 05.11, 06.01, Appendix E.
- Setup cells repeat the same `SH` / `set_default_prefixes` boilerplate with a stale "see section 05.01.2" comment in 05.01, 05.04, 05.05 and 05.13. `set_default_prefixes` changes a process-wide setting in 02.08, 05.13 and Appendix C without saying so.
- Cells in several guides depend on variables from earlier cells (04.04, 06.02, 06.03, 05.10, B1), so running one section alone fails.
- `docs/working/notes-on-guides.md`: item 8 (complete the profiling section) is done and can be dropped; item 7 (introduce `StarLayerSchema` when SHACL starts) is not done and the term appears nowhere in the library or the guides; item 9 (inference on a backend) is open; item 11 (registry URLs) is open; the subgraph-extraction "mapping of node to graph" note is a design decision, not a guide fix, because `extract_subgraph()` still returns one graph. The "draft" status of a specification is stated in 05.08 and 05.09 only, though 05.08 also hard-codes a draft date.

## Guides and review dates

| Guide | Last changed | Last reviewed | Runs clean | Status |
|---|---|---|---|---|
| 01.01 Getting started | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 02.01 Graphs | 2026-12-09 | 2026-12-11 | yes | Minor issues |
| 02.02 Working with datasets | 2026-11-27 | 2026-12-11 | yes | Minor issues |
| 02.03 The Oxigraph-backed graph | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 02.04 Reading and building graph content | 2026-11-27 | 2026-12-11 | yes | Minor issues |
| 02.05 Combining and comparing graphs | 2026-11-27 | 2026-12-11 | yes | Minor issues |
| 02.06 Inferencing using RDF, RDFS and OWL 2 RL | 2026-12-10 | 2026-12-11 | yes | Good |
| 02.07 OWL 2 DL reasoning | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 02.08 OWL 2 Manchester syntax | 2026-11-26 | 2026-12-11 | yes | Minor issues |
| 03.01 SPARQL | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 03.02 SPARQL 1.2 in queries | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 03.03 Preparing, extending and checking queries | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 03.04 SPARQL entailment | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 04.01 SRL (SPARQL Rules) | 2026-11-25 | 2026-12-11 | yes | Good |
| 04.02 SRL: how a rule set runs | 2026-12-10 | 2026-12-11 | yes | Good |
| 04.03 SRL: more features | 2026-11-27 | 2026-12-11 | yes | Minor issues |
| 04.04 SRL vs. SPARQL | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.01 Validating with SHACL 1.2 | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.02 SHACL 1.2 constraints | 2026-12-10 | 2026-12-11 | yes | Good |
| 05.03 SHACL 1.2 targets, severity and values | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.04 The StarLayer SHACL engine | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.05 SHACL shapes as classes | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.06 SHACL 1.2 node expressions | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.07 SHACL and SPARQL | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 05.08 SHACL inference rules | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.09 SHACL UI | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.10 SHACL profiling | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.11 SHACL shape-scoped subgraph extraction | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.12 Building on SHACL | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 05.13 SHACL evaluate | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 06.01 StarLayer schemas and ontologies | 2026-12-10 | 2026-12-11 | yes | Needs work |
| 06.02 SPARQL queries, updates and rules as RDF | 2026-12-10 | 2026-12-11 | yes | Minor issues |
| 06.03 OWL Manchester syntax as RDF | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 06.04 The SHACL library registry | 2026-12-10 | 2026-12-11 | yes (needs network) | Needs work |
| 07.01 Serialization formats | 2026-12-10 | 2026-12-11 | yes | Needs work |
| 07.02 Where the data lives | 2026-12-11 | 2026-12-11 | yes | Needs work |
| 07.03 Graph comparison and canonical hashing | 2026-12-10 | 2026-12-11 | yes | Good |
| Appendix A Public resources | 2026-12-11 | 2026-12-11 | yes | Needs work |
| Appendix B Complex examples (index) | 2026-11-26 | 2026-12-11 | yes | Good |
| Appendix B1 Named, shared parts in `sqe:` syntax trees | 2026-11-26 | 2026-12-11 | yes | Needs work |
| Appendix B2 A complex DL reasoning example | 2026-11-27 | 2026-12-11 | yes | Minor issues |
| Appendix C OWL 2 Manchester syntax reference | 2026-11-25 | 2026-12-11 | yes | Good |
| Appendix D How StarLayer classifies errors | 2026-12-10 | 2026-12-11 | yes | Good |
| Appendix E Objects as dicts, JSON and tables | 2026-12-10 | 2026-12-11 | yes | Good |

The three `parked-*.md` files in this folder are text cut from 02.03, 02.05 and 02.07 and kept until it is placed elsewhere or dropped. They are not guides. The 02.07 one holds RustDL claims that were not re-checked against rustdl 0.4.x. The 02.05 one holds the `min_overlap` / `max_changes` text that 02.05 still lacks.

## Narrative status

### 01 Getting started

**01.01 Getting started** (High, minor issues). The entry point is clean and every fix from the 2026-12-09 review is in place. Remaining: the tagline says what StarLayer is rather than what it unlocks; "This section of the guide" should be "This guide"; a stray "and" in cell 10; `to_json()` and `to_dict()` are never mentioned and there is no pointer to Appendix E or D.

### 02 Graphs

**02.01 Graphs** (High, minor issues). A well-ordered tour of triple terms, reifiers, annotations and Turtle 1.2 syntax; every name is current and subsections are now numbered. Still open: the typos `reqiored` (cell 8) and `HRSytem` (cell 20), the reifier example built three times (cells 5, 6, 9) and the hard-to-follow nested example. The opening does not link to 02.02 or 02.04.

**02.02 Working with datasets** (Medium, minor issues). Correct and compact. Cell 12 has bold "3.1" and "3.2" that contradict the real headings and the style guide. Still missing: parsing TriG into a dataset, removing a graph, querying across graphs, `from_rdflib`, default-graph versus union semantics. Unused names in cell 3 and an unneeded `initNs` in cell 16.

**02.03 The Oxigraph-backed graph** (Medium, minor issues). Reworked on 2026-12-10 and 11: `.ox` wraps the store, a method table, two loading routes, and the rdflib section (02.03.2) with its link to RDF 1.2 Interoperability. The earlier typos, forward reference and install hint are gone. Open: the README still describes a caching argument the guide no longer makes; cell 8 uses names from section 02.03.1; nothing shows how to create an on-disk or remote store or links to 07.02; backend inference (notes item 9) has no home.

**02.04 Reading and building graph content** (High, minor issues). Thorough and accurate on terms, lists, walks, prefixes and `profile()`. Still open from the first review: unnumbered `###` headings (cells 13, 15, 23), a garbled `profile()` bullet list (cell 25), "run the setup cell first" while the setup cell defines only `EXL` and `NamedNode`, and `profile()` is a candidate to split off. `set_default_prefixes(None)` in cell 22 is not restored.

**02.05 Combining and comparing graphs** (Medium, minor issues). Accurate and runnable. Section 3 still has typos ("eacn", "fucntions", "is a able to"), never names `min_overlap` and `max_changes`, and has no failing-import example although cell 10 describes one. "`StarLayer`" is backticked in cell 6.

**02.06 Inferencing using RDF, RDFS and OWL 2 RL** (High, good). The central reasoning guide, current and consistent with 02.07 and 03.04. The regime table still comes last although the opening points to it, the D-Entailment and RIF Core rows still have an empty "Use it when" cell, and cell 21 cites "(4.1)" and "(4.2)". The `ImportError` claim in cell 10 was not checked.

**02.07 OWL 2 DL reasoning** (Medium, minor issues). Short and clear, with the `inconsistent` kind shown correctly. The fallback install now uses `@main` (it pointed at the deleted `shacl-engine` branch until 2026-12-11). The install cell still stops the notebook with a `RuntimeError`; RustDL is run with no HermiT comparison although the text says both agree; cell 11 names the example section 02.07.1 but the heading is 02.07.4; an unnumbered "Appendix" heading in cell 15.

**02.08 OWL 2 Manchester syntax** (Low, minor issues). A concise how-to with `FormatError` examples. Still open: `set_default_prefixes` changes the global default without a warning, only OWL-RL reasoning is shown (no DL example), the `FormatError` example prints `why` but not `line`. "`StarLayer`" is backticked in cell 1.

### 03 SPARQL

**03.01 SPARQL** (High, minor issues). Sound coverage; the typo cleanup asked for in the first review is not done (`SELETCT`, `delcare` twice, `paramater`, "does not exists", "a `initNs`"). The DESCRIBE sentence now names Oxigraph but still reads as a general rule. `to_json()` and `to_dict()` on `Result` are not introduced.

**03.02 SPARQL 1.2 in queries** (Medium, minor issues). Complete for the 1.2 query features, with the `VERSION` `FormatError` example. Still has the second numbering scheme in code comments ("2.1", "5.2"), "introduces now functions" (cell 6), a garbled shorthand sentence (cell 9) and a duplicated sentence (cell 15).

**03.03 Preparing, extending and checking queries** (Medium, minor issues). Four topics, each with a runnable example, and the current error scheme. Typo "exampe" (cell 5); the opening is a list; the `check_query` warnings are not listed; no links to 05.11 or 07.03 from `relevant_subgraph`.

**03.04 SPARQL entailment** (Medium, minor issues). The first review's failure is fixed (cell 11 catches `ExecutionError` and `ValueError`). Still open: "DL reasoning guide" links to Appendix B2 instead of 02.07 (cell 10), the timing demo prints wall-clock seconds, no link back to 03.03.4, and the tagline.

### 04 SRL

**04.01 SRL (SPARQL Rules)** (High, good). A clean incremental tutorial; every name checks out. An empty last cell, "passeed" (cell 6), an unused `ex()` helper, and the pointer to 04.04 for the differences should name sections.

**04.02 SRL: how a rule set runs** (Medium, good). Thorough and consistent with the error scheme; `materialize()` now has a runnable example. Cell 25 still carries change history ("until November 2026 ... `WHERE DATA`"), the opening omits the `GROUND` section, and no example shows the `import` kind for an unreadable file that the table promises.

**04.03 SRL: more features** (Medium, minor issues). Good examples with asserts. The `NOW()` section has no code and is not in the intro; the aggregate list does not say AVG, SAMPLE and GROUP_CONCAT are unsupported (they fail with `FormatError`); no "SRL or SHACL rules?" guidance or link to 05.08; unused `isomorphic` import; a stale comment in cell 5.

**04.04 SRL vs. SPARQL** (Medium, minor issues). Comprehensive and accurate but the largest SRL guide (51 cells). Bold pseudo-headings, variables reused across cells so it is order-sensitive, "delted" (cell 32), a dated change note (cell 31), and 04.04.8 repeats 04.02.10 without a link.

### 05 SHACL

**05.01 Validating with SHACL 1.2** (High, minor issues). The first-review fixes are in (split, reading results, Known limitations). The opening holds the whole SHACL-AF history; `SH` is unused with a stale "section 05.01.2" comment; names are rebound across cells; `StarLayerSchema` is not introduced (notes item 7).

**05.02 SHACL 1.2 constraints** (High, good). Every constraint the engine implements is shown with a conforming and a non-conforming example. Remaining: a bare "NOTE" (cell 14) and the `sh:singleLine` "at risk" caveat would fit in a Known limitations section; lowercase fragment comments in cell 10.

**05.03 SHACL 1.2 targets, severity and values** (High, minor issues). First full review. Clear and runnable; `to_json()` is used correctly. Unused `report_results` import; `sh:deactivated` override not shown (cell 12); `sh:shape` shown only with conforming nodes (cells 7 and 8); the intro does not say whether other 1.2 target mechanisms exist; the `show` helper has the same name as another guide's with a different meaning.

**05.04 The StarLayer SHACL engine** (High, minor issues). A useful reference and it runs. Fixed 2026-12-11: the descriptive-properties section now has a runnable cell (meta-check, then validation), the `ExecutionError` kinds table lists all 13 kinds and the text names `FormatError` and `EndpointError`, the `allow_warnings` link, and the typos. Open: the index has no row for `StarForm` or `load_data` and does not say that `select_widgets()` scores with the baseline catalog by default.

**05.05 SHACL shapes as classes** (Medium, minor issues). Focused and accurate. The opening cell is seven paragraphs with two bold pseudo-headings and a reasoner discussion that belongs further down; cell 8 packs seven conditions before its example; no limitations section; "a type not declared a class adds no properties" is not demonstrated.

**05.06 SHACL 1.2 node expressions** (High, minor issues). Accurate and thorough, every example run. 73 cells with `####` headings; the year-dependent age example (cell 55); typos (cells 9, 30, 32); the vocabulary table row in cell 23 is mostly fixed but one row has code spans that stop mid-row and one has a stray comma; the Known limitations bullet on custom functions in SPARQL now links to 05.07.3 (fixed 2026-12-11); "Rules have their own notebook, 05.08 (SHACL Rules)" has the wrong title and no link.

**05.07 SHACL and SPARQL** (Medium, needs work). The `sh:sparql` and custom-component examples are clear. Fixed 2026-12-11: cell 12's account of `sh:validator`, `sh:propertyValidator` and `sh:nodeValidator` (checked against the engine), the stale anchor, and a Known limitations bullet that was wrong (query text is checked as SPARQL by `meta_validate()`); a new section 05.07.3 shows a custom function called from `sh:select`. Still open: no `sh:ask`, `sh:prefixes` / `sh:declare`, SPARQL targets or `sh:message` placeholders; assertions match `report_text` instead of using `report_results()`; the anchor to 05.06 in cell 16 no longer resolves.

**05.08 SHACL inference rules** (Medium, minor issues). Complete, with the current error scheme. An unnumbered heading (cell 5) and the claim that it demonstrates the processor while later cells call `apply_rules()`; stray punctuation in cell 1; "you" in cell 6; a hard-coded Working Draft date in cell 68; `####` headings; 69 cells.

**05.09 SHACL UI** (Medium, minor issues). Accurate on `select_widgets`, `explain_widgets` and the matchers; the 2026-12-10 cleanup holds. Known limitations was corrected 2026-12-11 (`build_form` does labels and languages). Open: the baseline catalog is explained only in the last example's comment; first and second person in cells 5, 17, 43 and 47; broken bold in cell 56; the `Condition`, `Candidate` and `WidgetTrace` reprs are typed as Markdown and not run; the 26-widget appendix was still not checked against the specification.

**05.10 SHACL profiling** (Medium, minor issues). All three profiling activities have a runnable example. Dense; cells depend on earlier state; "SHACL Profiles 1.2" and "SHACL 1.2 Profiling" are used for the same specification; no Known limitations section; the "five of the seven official profiles" claim is not asserted.

**05.11 SHACL shape-scoped subgraph extraction** (Medium, minor issues). Matches the `extract_subgraph` signature and has a real limitations section. Stale cross-references in cells 10 and 18; the opening does not use the signed-hash scenario; the ledger vocabulary is not said to be the guide's own pattern; `include_targets=True` as the default is not discussed; the same shapes graph is rebuilt in a dozen cells.

**05.12 Building on SHACL** (Medium, minor issues). A current tour of the editor-facing helpers. The form material uses `build_form` and `load_data`. Open: the widget section is two cells, the component-parameter section has no code, `warnings.simplefilter("ignore")` is global, `StarForm.save`, `search`, `changes` and `refresh` are not mentioned, and two cells are very long.

**05.13 SHACL evaluate** (Medium, minor issues). Short and correct. `validate=True`, `focus_nodes=`, `properties=` and `rules_entailment=` are described but never shown; the "Related guides" list is the see-also pattern; the pointer to "section 05.01.2" for graphs is wrong; `set_default_prefixes` is global and not flagged.

### 06 Schemas and ontologies

**06.01 StarLayer schemas and ontologies** (Medium, needs work). Still the twin of 06.04: cells 5, 7, 9, 11 and 13 repeat 06.04's. A vague, typo-ridden opening ("fortheir"), further typos in cells 4, 10, 12 and 13, a "Further reading" heading the style guide bans, and a shacl_graph set by attribute in one cell and by keyword in another. Notes item 7 is not done.

**06.02 SPARQL queries, updates and rules as RDF** (Low, minor issues). Deep, accurate reference with the current names. Two code cells back to back (cells 28 and 29), a plain-text reference to 02.03 (cell 12), `EX` and `NamedNode` redefined in three cells, order-sensitive (cells 20, 33, 37), 46 cells.

**06.03 OWL Manchester syntax as RDF** (Low, minor issues). A clear parse, edit, render, compile and validate walkthrough. The reference to `sqe_validate()` and `srl_validate()`, which do not exist, was removed 2026-12-11. Still no `base=` option and no limitations note; cells 18 and 19 depend on a graph that is edited and then broken.

**06.04 The SHACL library registry** (Low, needs work). Accurate on the functions, out of date on contents: the registry has 18 entries and the guide describes six pairs plus `shacl_shacl`. Cell 17 fetches from GitHub and the guide says nothing about the network. The title is narrower than the content; the overlap with 06.01 is unresolved.

### 07 Other

**07.01 Serialization formats** (Medium, needs work). Runs and is current (`ExecutionError` kind `unsupported`, `bnode_labels="short"`, `as_store()`). Dropped formats take about a third of the text; the `rdf_version="1.1"` export is not covered although 07.02 refers to it; the "six formats" count conflicts with a seventh subsection; `pretty=` as a string and `base`, `prefixes`, `only_used`, `encoding` are not shown.

**07.02 Where the data lives** (Medium, needs work). Fixed 2026-12-11: the writes contradiction in cell 6, `g.store.flush()` in cell 4, the "three ways" wording, and `EndpointError` is now linked to Appendix D. Open: nothing runnable for the endpoint mirror, `sync()` or `max_age=`, and no inference on a backend. `StarLayerGraph(backend=...)` is accepted by the signature but always raises, which "there is no `backend=` argument" does not say.

**07.03 Graph comparison and canonical hashing** (Medium, good). Short and correct, honest about RDFC-1.0 and RDF 1.2, and the hard-coded hash was checked against the library today. A heading with no intro sentence (cell 4); `rdfc_native` and `rdfc10_hash(hash_algorithm=)` are described and not shown.

### Appendices

**Appendix A Public resources** (Low, needs work). Links use `main`. Lists one of the bundled SHACL files and none of the `tree:` files; the dead `starontology.trig` row was removed 2026-12-11; "a work in progress and a live document" is left in the intro.

**Appendix B Complex examples** (Low, good). A two-entry index; nothing to fix.

**Appendix B1 Named, shared parts in `sqe:` syntax trees** (Low, needs work). Works against the current API. Many typos ("treasts", "covverted", "descendents", "validitity"), an unfenced Turtle block with a stray `[`, and cell 14 cannot run on its own.

**Appendix B2 A complex DL reasoning example** (Low, minor issues). A well-built, self-checking example with current error handling. Timings stated as fact (cells 4 and 16), an unused `RDF` import, "1.1" numbering, a closing imperative, and no mention of RustDL as the JVM-free option.

**Appendix C OWL 2 Manchester syntax reference** (Medium, good). A clean construct-by-construct reference. Gaps: the `Ontology:`/`Import:` header, property expressions such as `inverse`, ontology annotations; the global prefix default is not reset.

**Appendix D How StarLayer classifies errors** (High, good). Current with the error scheme and read live from the registries. A dangling "(see below)" in cell 8; the README promises "what changed from the earlier release" and "open questions", which the notebook does not have; 07.02 should link here for `EndpointError`.

**Appendix E Objects as dicts, JSON and tables** (Medium, good). Accurate and short; `to_dict`, `to_json` and `to_table` exist on the objects it names. The options `typed=True`, `prefixes="full"` and `indent=None` are described but not demonstrated, and the tagline does not say what it unlocks.

## Next steps

1. Fix the broken or wrong items first (priority 1 to 6, and 06.03): the 02.07 install fallback, the 05.04 tables and links, the 05.06/05.07 contradiction, the 05.09 limitations, the 07.02 writes contradiction, the `sqe_validate()` sentence. Each is a small edit through staging.
2. Fix the README's stale entries and drop notes-on-guides item 8.
3. Decide the 06.01 / 06.04 overlap (a decision, not an edit) and whether `StarLayerSchema` (notes item 7) is still a term to introduce.
4. Decide how 05.09 should present StarLayer's default scores (the baseline catalog), which most of its examples bypass.
5. Update the guide numbers cited in library docstrings, the UI vocabulary source and the design docs (for example "05.07.2.1" in `validator.py`), and rebuild the generated docs.
6. Add `to_json()` to other result objects as each guide needs them (`ValueCheck`, `WidgetTraceCandidate`, ...).

Limits of this review: reviewers read the notebooks and checked names, signatures and links; rendered outputs were verified only through the execution run, which does not check that printed output matches the prose. A few claims were flagged but not verified (the 02.06 `ImportError` text and the 05.09 widget reprs). Nothing was fixed in this pass.
