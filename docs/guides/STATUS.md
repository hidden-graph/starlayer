# Guide status

## Where the guides stand

Every guide is **Signed Off**, **Good**, or in the table below with a summary of its problems.

- **Signed Off:** the maintainer has approved it. Only the maintainer moves a guide here.
- **Good:** reviewed and runs clean, with nothing that needs fixing before sign-off (small notes, if any, are in its narrative). A guide is called Good before it is signed off.
- **Not yet Good:** 20 guides, in the table below.

**Signed Off (20 of 48):** 01.01, 01.02, 01.03, 02.01, 02.02, 02.03, 02.04, 02.05, 02.06, 02.07, 02.08, 03.01, 03.02, 03.03, 03.04, 04.01, 04.02, 04.03, Appendix F, Appendix H.

**Good (8 of 48):** 05.02, 05.03, 05.05, 05.07, 06.02, 07.01, Appendix B, Appendix G.

*Changed after sign-off, 2026-12-21: 02.05.5, 02.06.6.1, 03.04.1 and 03.04.3 (all reviewed and approved by the maintainer the same day) follow the single-loader model of #226. 03.04 says that the ontology's imports follow the entailment's own `follow_imports` and `imports_loader`, independent of a data graph's own. 02.06.6.1 also says that an `ont_graph` can import with the entailment's own settings, that the data graph and the entailment never change each other's settings, and that imports are fetched once and kept. 02.05.5 also says that a graph keeps the documents it fetched (`refresh_imports()` loads them again), that a `StarLoader` can be called on its own, and that five objects follow imports independently. The imports examples build a folder and use `StarLoader(base=...)` instead of a loader function, and `StarGraph.resolve_imports()` uses the graph's own loader and needs `follow_imports=True` (a graph with an import to resolve raises otherwise). Appendix G.4 and G.7 say the same (five owners, a graph's `resolve_imports()` needing `follow_imports=True`, kept documents, `refresh_imports()` on `StarEntailment`, `StarShaclProcessor` and `StarRuleSet`), reviewed and approved in its review copy. Appendix F, the user guide to `StarLoader`, was renamed "owl:imports and StarLoader" and signed off the same day.*

*Changed after sign-off, 2026-12-20: 02.06 is retitled "Graph inferencing using RDF, RDFS and OWL 2 RL" and its file renamed to match. 02.06.5 and 02.06.6 are short pointers to Appendix G (the regime table, the `StarEntailment` settings and the cache), and 02.06.6.2 and 02.06.6.3 are removed; added: the entailment a graph holds (02.06.1), the limit of OWL 2 RL (02.06.3), how to choose a mode and `StarDataset.infer()` (02.06.4), and an example of setting a `StarEntailment` on a graph (02.06.6). All the guides that link to 02.06 use the new name. 02.07 now says the regime is named for the OWL 2 Direct Semantics and the guides call it OWL 2 DL, points to Appendix G for `engine` and `timeout`, imports `StarEntailment` once in its setup cell, and the engine example sets the engine on a `StarEntailment` held by the graph and then swaps it. 03.04 points to Appendix G for the regimes, the `StarEntailment` settings and the cache, drops the timing example (it is in Appendix G.4.04) and the unused imports, and adds that `StarGraph.query()` does not use the graph's held entailment. Rule sets run with `StarRuleSet.apply_rules()` (the old `StarRuleSet.infer()`), and a graph runs one with `StarGraph.apply_rules(rules)`: 04.01 to 04.04, 06.02 and Appendix G follow the new name and were re-run. Entailment: Appendix G.4 now has eight settings (`follow_imports` is new), the ontology given as `ont_graph` is part of the base graph for every action (validation included), and the data graph's `owl:imports` are base data only with `follow_imports`; 03.04, 05.01 and 02.06 point to it. Reviewed in review copies.*

*Changed after sign-off, 2026-12-19: 03.01 to 03.04 and 04.01 now fill `DEFAULT_PREFIX_SET` in their setup and drop `prefixes=`, `PREFIX` lines and `@prefix` lines except where a section teaches them (reviewed in one review copy; 03.03.7 teaches `StarQuery.check()` only and points to `check_query()` for text that cannot become a `StarQuery`). Earlier: 02.01 to 02.08 now fill `DEFAULT_PREFIX_SET` in their setup and drop `bind()`, `prefixes=` and prefix lines, as the maintainer reviewed in one review copy; 02.04.5 is a pointer to 01.02; 02.03 has a setup cell for rdflib. And, for the prefix redesign (`prefixes=` in place of `initNs=` on `StarQuery`, `DEFAULT_PREFIX_SET` in place of `set_default_prefixes`, `iris=` in place of `prefixes="full"`):* 02.04, 03.01, 03.02, 03.03, 03.04 and 04.01 (signed off) need the changed text read again; 05.01 to 05.05, 05.12, 05.13, Appendix C and Appendix E had the same edits.

### Guides not yet Good

| Guide | Importance | Summary of problems |
|---|---|---|
| 05.01 Validating with SHACL 1.2 | High | Long opening before the first example; a markdown cell repeats output; unused `SH`; names rebound; `abort_on_first`, validating a Store and `result.to_json()` not shown. |
| 05.04 The StarLayer SHACL engine | High | Unused imports; the fidelity warning suppressed in cell 11 is unexplained; the "Discussed in" references were not re-checked. |
| 05.06 SHACL 1.2 node expressions | High | 75 cells with `####` headings; "in 2026 Alice is 36" depends on `sparql:now()`; unexplained fidelity warning (cell 42); no function summary table; 05.06.5.3 awaits review; one saved report output has older message wording. |
| 05.08 SHACL inference rules | Medium | Unnumbered heading; plain-text guide references; a live timestamp (cell 57); the `rdf:reifies` the prose mentions is not visible in the output. |
| 05.09 SHACL UI | Medium | The baseline catalog appears only in a comment; cells describe a scoring graph the code does not use; cell 21 contradicts the trace in cell 20; some reprs are typed, not run. |
| 05.10 SHACL profiling | Medium | Fidelity warnings with local paths in saved output; cell 24 says no default scoring catalog ships; "profiling" and "profiles" both used; cell 16 depends on earlier state. |
| 05.11 SHACL shape-scoped subgraph extraction | Medium | Abstract opening; a stray `False` (cell 13); a fidelity warning and a raw `<NamedNode>` list (cell 31). |
| 05.12 Building on SHACL | Medium | `warnings.simplefilter("ignore")` hides all later warnings; `StarForm` save, changes, search and refresh not shown; the widget section is one call; `sh:Graph` probably means `sh:ShapesGraph`. |
| 05.13 SHACL evaluate | Medium | `validate=`, `focus_nodes=`, `properties=`, `rules_entailment=` and `entailment=` not shown; process-wide prefixes; a stale "05.10.2" comment; "Related guides" is not numbered. |
| 06.01 StarLayer schemas and ontologies | Medium | Repeats 06.04; the opening promises text-to-object parsing the body does not cover; the Manchester bullet links 02.08, not 06.03; `skos_shacl` is loaded three times. |
| 06.03 OWL Manchester syntax as RDF | Low | The round trip is not faithful to the prefixed text (not said); report shown differently from 06.02; the edit needs low-level `graph.add`; no `base=` or limitations note. |
| 06.04 The SHACL library registry | Low | Out of date (5 prefix pairs against 18 registry entries); needs the network without saying so; overlaps 06.01; `local_loader` and custom entries not covered. |
| 07.02 Where the data lives | Medium | Only the on-disk store runs; the endpoint mirror, `sync()`, `max_age=` and `pull=False` have nothing runnable; the `SERVICE` cell only says "skipping"; byte figures unsourced. |
| 07.03 Graph comparison and canonical hashing | Medium | Heavy introduction; `rdfc_native` not used; `hash_algorithm=`, `sha384`, datasets and triple terms not shown; a hard-coded hash. |
| Appendix A Public resources | Low | Lists almost none of the bundled `shacl12-*` files; omits `query-library.generated.md`; says "a work in progress". |
| Appendix B1 Named, shared parts in sqe: syntax trees | Low | Unfenced Turtle snippet starting with a stray `[`; prints the whole private tree; sharing in SRL rule sets and updates not said. |
| Appendix B2 A complex DL reasoning example | Low | Hardware-dependent timings stated as fact; "unchanged from before"; sections numbered `1.x`. |
| Appendix C OWL 2 Manchester syntax reference | Medium | Constructs not covered (`Ontology:`, `Import:`, `inverse`, ...); unexplained fidelity warning (cell 37); `PositiveInt` defined as `>= 0`; no limits note. |
| Appendix D How StarLayer classifies errors | Medium | `to_dict()` and `to_json()` on errors not covered; the cascade never shows `ShapeError` or `EndpointError`; seven `ExecutionError` kinds only listed. |
| Appendix E Objects as dicts, JSON and tables | Medium | `typed=True`, `prefixes="full"`, `prefixes=True` and `indent` described, not run; "all objects" claim too broad; E.5.1 is a single subsection. |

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
4. **Update the file.** Keep "Where the guides stand" at the top current: a guide is Good when a review finds nothing to fix, and Signed Off only when the maintainer says so; every other guide has a row in "Guides not yet Good" with a summary of its problems. Set the "Reviewed" date at the top; update each row of the table (last changed, last reviewed, runs clean, status) and each narrative; rewrite the priority list. Rank it by importance times how much is wrong, not by how bad a notebook is alone: a widely read guide with a small fault outranks a niche guide in poor shape. Failing notebooks and wrong statements rank above style drift.
5. **Do not edit guides in the same step.** Fixes go through `docs/guides-staging/stage` (`scripts/guide_staging.py`) with approval per batch, as for any guide edit. After fixing a guide, re-run step 1 for it and change its row.
6. **Check** `pytest tests/repo/test_guide_staging.py tests/repo/test_hunt_docs_notebooks.py tests/kg/unit/test_notebook_links.py` still passes, since they read this folder. Add a new guide to the table when it is added to [README.md](README.md).

## Priority review list

Ordered by impact, which is importance times how much is wrong, not by how bad the notebook is alone. A wrong statement or a broken instruction ranks above style drift.

| # | Guide | Importance | Why it is on the list |
|---|---|---|---|
| 1 | 05.09 SHACL UI | Medium | The baseline default catalog is explained only in a comment (cell 59); the `build_form` docstring still says `None` means no catalog. Cells 50 to 54 say they reuse the scoring graph from 05.09.3.3 but build another; cell 21 says a matcher rejects a widget everywhere except Bob's bio while the trace in cell 20 shows it matched on Alice's birthday; the reprs of `WidgetTrace`, `Candidate` and `Condition` are typed as Markdown and the real class is `WidgetTraceCandidate`; the custom widget namespace differs between cells 33 and 47. |
| 2 | 07.02 Where the data lives | Medium | Only the on-disk store runs. The endpoint mirror, `sync()`, `max_age=`, `pull=False` and `path=` with `endpoint=` have nothing runnable, and the `SERVICE` cell saves only "skipping". The byte-per-triple figures are unsourced. |
| 3 | 06.01 and 06.04 | Medium / Low | They duplicate each other (list, load, validate, `derive_conforms_to`). 06.04 lists 5 prefix pairs plus `shacl_shacl` while the registry has 18 entries, needs the network for cell 17 without saying so, and calls `spexpr_owl` a vocabulary where the registry says `syntax-tree-graph`. 06.01 promises text-to-object parsing it does not cover, and its Manchester bullet links 02.08, not 06.03. |
| 4 | 05.06 and 05.08 | High / Medium | 05.06 is 73 cells with `####` headings (STYLE_GUIDE section 4), an example that is correct only in 2026 and a `StarLayerFidelityWarning` in cell 42 that the text does not explain. 05.08 has an unnumbered heading, plain-text guide references and a live timestamp in cell 57; the text says the rule adds `rdf:reifies` but the grouped output hides it. |
| 5 | 05.12 Building on SHACL | Medium | `StarForm` `save`, `changes`, `search` and `refresh` are not shown; the widget section is one call; `warnings.simplefilter("ignore")` hides every later warning; cell 12 builds `sh:path` by hand although `SH` is imported. |
| 6 | 02.02, 02.03 | Medium / High | 02.02: bold "3.1" and "3.2" contradict the headings, nothing parses TriG or N-Quads into a dataset, no graph removal, union semantics or `from_rdflib`. 02.03: cell 8 uses names from 02.03.1, nothing links to 07.02, and the parked 02.03 file points at a section that no longer exists. |
| 7 | 04.02 | Medium | 04.02: a case labelled "a rule that depends on itself" has two rules. |
| 8 | Appendix D and the library | Medium | Not covered: `to_dict()` / `to_json()` on errors, a cascade that includes `ShapeError` and `EndpointError`, and seven undemonstrated `ExecutionError` kinds. |
| 9 | Appendix B1, C, A | Low / Medium | B1: the Turtle snippet in cell 7 is unfenced and starts with a stray `[`, and the whole private tree is printed. C: an unexplained `StarLayerFidelityWarning` in the output of cell 37; `PositiveInt` is defined as `>= 0`; no limits note. A: lists none of the bundled `shacl12-*` files except `shacl12-shacl.ttl`, and says it is "a work in progress". |
| 10 | README and STYLE_GUIDE | Medium | README: "Last reviewed 2026-11-17", the Appendix A and D descriptions, the "How to run" claim. STYLE_GUIDE: names guides that no longer exist (`04a` to `04f`, `06b`), says "21 notebooks", and has no appendix numbering or template. |

Cross-cutting:
- Every import, keyword argument and link in the 44 notebooks resolves. No notebook uses `pretty=`, a removed format alias or `srl:`. No notebook has a leftover `CLAUDE:` or TODO note or an empty cell.
- The grouped default and `format="flat"` are used consistently, and 07.01 covers the RDF 1.1 write and read. 02.01 and 02.03 do not mention `parse(..., rdf_version="1.1")`, and 01.01 does not mention the `sqe:` syntax-tree route.
- Saved outputs in 05.10 (cells 6, 19 and 31) and Appendix C (cell 37) include `StarLayerFidelityWarning` text, some with local file paths, and nothing in the text explains them. 05.06 (cell 42) and 05.11 (cell 31) have the same.
- Style drift: `####` headings in 05.06 and 05.08 (STYLE_GUIDE section 4), unnumbered `###` headings in 05.08, and appendix sections numbered "1." instead of "A.1".
- Many guides open with a list or a general statement rather than one concrete capability (STYLE_GUIDE section 2): 01.01, 02.01 to 02.05, 05.01, 05.12, 06.01, Appendices A to C and E.
- Setup cells repeat the `SH` / `DEFAULT_PREFIX_SET.set_prefixes` boilerplate. That fills a process-wide set in 05.13 and Appendix C without saying so.
- Cells in several guides depend on variables from earlier cells (02.03, Appendix H, 05.01, 05.10, 06.02, 06.03, B1), so running one section alone fails.
- Timings and years in prose depend on the machine or the run date: 03.04, 05.06 (ages), 05.08 (a timestamp), 06.04 (network), Appendix B2.
- Unused imports and variables: 05.01 (`SH`), 05.03 (`report_results`), 05.04 (`target_nodes`, `validate`).
- `docs/working/notes-on-guides.md`: item 8 (complete the profiling section) is done and can be dropped; item 7 (introduce `StarLayerSchema` when SHACL starts) is not done and the term appears nowhere in the library or the guides; item 9 (inference on a backend) is open; item 11 (registry URLs) is open.
- Statements found in the review that are not checked against the library or the spec: 05.02 ("only one `sh:datatype` value" next to a list of datatypes); 05.04 (`sh:maxCount` "recomputed" against "never stricter"); 05.08 (the `max_triples` arithmetic and "21 passes"); 05.12 (`sh:Graph` where `sh:ShapesGraph` is likely meant); Appendix A (the `shacl_shacl` entry).
- Spelling and wording were last proofread across all notebooks, the README and the STYLE_GUIDE on 2026-12-11.

## Guides and review dates

| Guide | Last changed | Last reviewed | Runs clean | Status |
|---|---|---|---|---|
| 01.01 Getting started | 2026-12-17 | 2026-12-17 | yes | Signed Off |
| 01.02 Working with prefixes | 2026-12-19 | 2026-12-21 | yes | Signed Off |
| 01.03 Using help() | 2026-12-19 | 2026-12-21 | yes | Signed Off |
| 02.01 Graphs | 2026-12-17 | 2026-12-17 | yes | Signed Off |
| 02.02 Working with datasets | 2026-12-13 | 2026-12-13 | yes | Signed Off |
| 02.03 The Oxigraph-backed graph | 2026-12-13 | 2026-12-13 | yes | Signed Off |
| 02.04 Reading and building graph content | 2026-12-13 | 2026-12-13 | yes | Signed Off |
| 02.05 Combining and comparing graphs | 2026-12-17 | 2026-12-17 | yes | Signed Off |
| 02.06 Graph inferencing using RDF, RDFS and OWL 2 RL | 2026-12-16 | 2026-12-16 | yes | Signed Off |
| 02.07 OWL 2 DL reasoning | 2026-12-15 | 2026-12-15 | yes | Signed Off |
| 02.08 OWL 2 Manchester syntax | 2026-12-15 | 2026-12-15 | yes | Signed Off |
| 03.01 SPARQL | 2026-12-17 | 2026-12-17 | yes | Signed Off |
| 03.02 SPARQL 1.2 in queries | 2026-12-17 | 2026-12-17 | yes | Signed Off |
| 03.03 Extending StarQuery | 2026-12-18 | 2026-12-18 | yes | Signed Off |
| 03.04 SPARQL entailment | 2026-12-18 | 2026-12-18 | yes | Signed Off |
| 04.01 SRL (SPARQL Rules) | 2026-12-19 | 2026-12-19 | yes | Signed Off |
| 04.02 SRL: how a rule set runs | 2026-12-19 | 2026-12-21 | yes | Signed Off |
| 04.03 SRL: more features | 2026-12-11 | 2026-12-21 | yes | Signed Off |
| Appendix H SRL vs. SPARQL | 2026-12-11 | 2026-12-21 | yes | Signed Off |
| 05.01 Validating with SHACL 1.2 | 2026-12-13 | 2026-12-11 | yes |Minor issues |
| 05.02 SHACL 1.2 constraints | 2026-12-11 | 2026-12-11 | yes | Good |
| 05.03 SHACL 1.2 targets, severity and values | 2026-12-11 | 2026-12-11 | yes | Good |
| 05.04 The StarLayer SHACL engine | 2026-12-12 | 2026-12-12 | yes | Minor issues |
| 05.05 SHACL shapes as classes | 2026-12-11 | 2026-12-11 | yes | Good |
| 05.06 SHACL 1.2 node expressions | 2026-12-13 | 2026-12-11 | yes |Minor issues |
| 05.07 SHACL and SPARQL | 2026-12-12 | 2026-12-12 | yes | Good |
| 05.08 SHACL inference rules | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.09 SHACL UI | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.10 SHACL profiling | 2026-12-11 | 2026-12-11 | yes | Minor issues |
| 05.11 SHACL shape-scoped subgraph extraction | 2026-12-12 | 2026-12-12 | yes | Minor issues |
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
| Appendix E Objects as dicts, JSON and tables | 2026-12-13 | 2026-12-11 | yes |Minor issues |
| Appendix F owl:imports and StarLoader | 2026-12-21 | 2026-12-21 | yes | Signed off 2026-12-21 |
| Appendix G Entailment | 2026-12-20 | 2026-12-20 | yes | Good |

## Narrative status

### 01 Getting started

**01.01 Getting started** (High, signed off 2026-12-13). Install, build, query and validate all run and the text matches the output. Reviewed with the maintainer: the opening now says what the library does (manage RDF 1.2 graphs, query them with SPARQL 1.2, validate them with SHACL 1.2); the install cell prints a restart message instead of raising an error, so a run-all completes; `to_csv()` is mentioned for results and reports. The guide deliberately stays at build, query and validate: `update()`, `infer()` and the `sqe:` route are covered in later guides. Updated 2026-12-17: the guide works through the Star objects (`StarGraph`, `StarQuery`, `StarShaclProcessor`), with a section on binding a data graph (01.01.5) and a closing section of rdflib-style, pySHACL-style and Oxigraph-style (`.ox`) calls (01.01.6); methods are written class-first (`StarGraph.parse()`).

**01.02 Working with prefixes** (High, signed off 2026-12-21). `StarPrefixSet` and how a graph, dataset, query or rule set uses one: internal and shared sets (a shared set is held through a read-only view and an edit through an object that uses it raises `ExecutionError` kind `"shared"`), `DEFAULT_PREFIX_SET` (empty in the library, filled by the application, used to read text and to write names, never bound to an object), prefixed names (`qname`, `qname_term`, `compute_qname`, `expand_curie`), how a prefix is read from a document or text, and how output is written. Built from the review copy with the maintainer; the rules are in the guide. Not yet shown: a query adding the prefixes it uses to an internal graph set, and the graph adding what it finds to a query's set (section 01.02.6 describes the document case only). Reviewed with the maintainer 2026-12-21 in a review copy: the opening says what the guide covers before the RDF background; `header()` is shown; the 01.02.3 example builds a `StarDataset` and a `StarRuleSet` too; a new cell shows that an object using a shared set cannot change it (`ExecutionError`, kind `shared`) and another that an unresolved prefix is a `FormatError`; 01.02.1 says what a valid prefix name is; `used_prefixes()` and `iris="full"` are explained.

**01.03 Using help()** (Medium, signed off 2026-12-21). `help()` on a method or function, a class, an example run with `exec()`, `starlayer.help_index()`, the error classes and `Help.to_json()`. Added 2026-12-19 from another session. Reworked 2026-12-21 at the maintainer's request around how help is used: a table of questions and the call that answers each opens the guide, and the sections follow it (one method or function, one class, an example, everything in StarLayer, an error class, help as data). The groups of `help()` were cleaned up in the library the same day: one shared set of names (Read, Find and extract, Change, Parse and write, Query and infer, Prefixes, Imports, Settings, As data) in place of the schemes of each class, and the guide reads them from `group_order` instead of naming them. Reviewed with the maintainer in a review copy. Later the same day: `Help.to_dict()` returns the dictionary and `Help.to_json()` returns JSON text, and the printed help writes code in single backticks. Open: `as_store`, `engine_view` and `named_graphs` still sit under Read on `StarGraph`, and the `validate` example in the library docstring imports `NamedNode` without using it.
### 02 Graphs

**02.01 Graphs** (High, signed off 2026-12-13). A well-ordered tour of triple terms, reifiers, annotations and Turtle 1.2 syntax with current APIs. Reviewed with the maintainer: a reifier is shown in three labelled, self-contained ways (02.01.1.1 to 02.01.1.3), the methods example builds its own graph, the nested example explains that the inner `<< >>` stands for its reifier and prints the flat form, and 02.01.1.6 points to 07.01.3 for `rdf_version="1.1"`. The imports are in the first cell. The unused `@prefix rdf:` lines in 02.01.2.3 and 02.01.2.6 were left, since removing them changes the printed Turtle. Updated 2026-12-17: a closing section 02.01.3 shows reifiers with the Oxigraph store methods (`StarGraph.ox.add()`, `StarGraph.ox.quads_for_pattern()`), and the 07.01.3 reference is a link.

**02.02 Working with datasets** (Medium, signed off 2026-12-13). Correct and compact. Reviewed with the maintainer: the opening says what a dataset is for (facts and provenance in separate graphs, written together as TriG or N-Quads); the bold "3.1" and "3.2" now carry the section numbers 02.02.3.1 and 02.02.3.2; the imports are in the first cell; and a new section 02.02.4 shows parsing TriG into a dataset, `quads()`, `default_union` against `GRAPH ?g` queries, and `remove_graph()`, with a pointer to 02.03.2 for `from_rdflib`. Not covered: iterating the graphs of a dataset beyond `graph_names()`.

**02.03 The Oxigraph-backed graph** (Medium, signed off 2026-12-13). A method table for `.ox`, two loading routes and a working rdflib round trip. Reviewed with the maintainer: the rdflib example (cell 8) imports its own names; a paragraph points to 07.02 for on-disk, read-only and remote stores; the RDF 1.1 encoding sentence in 02.03.2 now names `parse(..., rdf_version="1.1")` and points to 07.01.3; the stale sentence in the parked 02.03 file is fixed. The opening was left as it was.

**02.04 Reading and building graph content** (High, signed off 2026-12-13). Terms, triples and quads, Turtle text, lists, `set`/`value`/`add` writes, transitive walks, prefixes and `profile()`, reviewed with the maintainer. Sections are numbered 02.04.x; the imports and `Quad` are in the first cell; each section builds the graph it uses; the `profile()` and dataset profile print `to_json()`; `quads()` shows 4-tuples; `set_default_prefixes` puts the process default back. It needs the `to-json-completeness` work, which is merged.

**02.05 Combining and comparing graphs** (Medium). Signed off 2026-12-17. Set operators with the in-place forms listed; `diff` and `GraphDelta` described as wrappers over the set operations, with `undo()` (new) and `to_json()`; blank-node matching with the three pair kinds (`exact`, `approximate`, `unmatched`), `min_overlap`, `max_changes` and a second example; skolemizing with a required `authority`; `owl:imports` moved last, with `mode="in-place"`, the failing import and `ignore_imports`. Notes: the skolem IRIs in the output carry random labels, so they differ on each run; the opening has no concrete example sentence (suggested, not accepted). Reworked 2026-12-21 for the imports model (#226): `ignore_imports` is retired; a graph's `follow_imports`, and `follow_imports` with an `imports_loader` on the entailment, the SHACL processor and the rule set, replace it; text and examples updated.

**02.06 Graph inferencing using RDF, RDFS and OWL 2 RL** (High, signed off 2026-12-15). The central reasoning guide, with before and after output per regime and delta and in-place modes; the regime table is in Appendix G. Reviewed with the maintainer: an install cell for StarLayer and starlayer-reasoning in the style of Getting Started; `to_table()` queries in place of the full after-graph for the `equivalentClass`, property-characteristics and `sameAs` examples and for alice's types in RDFS; `infer(mode="in-place")` shown returning the graph; the delta example says why 11 of the 15 new triples are hidden; the regime table says "RDFS data rules" and the mode list gives full section numbers; references to 02.07, 03.04, 05.08, 04.01 and 04.02 are links. Section 02.06.6 (2026-12-16) now introduces the `StarEntailment` object that holds a regime and its settings: when configuration is needed, the ontology and the data (the same graph, `ont_graph=`, `owl:imports` with an `imports_loader`, and `ignore_imports=True`, with an example of each), caching (`cache=`), and a table of every setting with a `to_json()` example. 02.06.1 says `entailment=` takes a regime, a set of regimes or a `StarEntailment`. There is no limitations section (it was drafted and removed at the maintainer's request). Reworked 2026-12-21 for the imports model (#226): `ignore_imports` is retired; a graph's `follow_imports`, and `follow_imports` with an `imports_loader` on the entailment, the SHACL processor and the rule set, replace it; text and examples updated.

**02.07 OWL 2 DL reasoning** (Medium, signed off 2026-12-15). Disjunction, inconsistency (a car contradiction and a functional-property literal clash that only OWL 2 DL notices), unsatisfiable classes, two engines and materialize-once, each contrasted with OWL 2 RL. Reviewed with the maintainer: the install cell prints a restart message instead of raising, the entailed graph is a `to_table()` query, HermiT and RustDL are both run in 02.07.4 with advice on which to use, the unnumbered Appendix section is gone (Appendix B2 is linked in 02.07.5), and links to 02.06 and Appendix B2 carry guide numbers. No timings are shown; Appendix B2 holds them. RustDL 0.6.1 was tested and its completeness warnings are filtered in the wrapper.

**02.08 OWL 2 Manchester syntax** (Medium, signed off 2026-12-15). Opens with why Manchester Syntax matters for the inferencing in 02.06 and 02.07, with a table of the same axioms in Manchester Syntax and as OWL in RDF (Turtle); then parse, serialize, edit, reasoning and errors. Reasoning keeps the ontology in its own graph (`ont_graph=`, 02.06.6): a vehicles example with OWL 2 RL, and the union and complement example of 02.07.1 written in Manchester Syntax, where OWL 2 DL reaches the conclusion and OWL 2 RL does not. Prefixes are set per graph (`PREFIXES`), so the guide no longer changes the process-wide default prefixes. W3C references for Manchester Syntax and the RDF mapping, and links to 02.06, 02.07, 06.03, Appendix C and 04.01. There is no list of constructs that do not round-trip.

### 03 SPARQL

**03.01 SPARQL** (High, signed off 2026-12-17; reworked around `StarQuery` the same day). A `StarQuery` holds the query text and `StarQuery.query(data_graph=)` or `StarQuery.update(data_graph=)` runs it. Running a query (SELECT rows and bindings, ASK, CONSTRUCT), prefixes (a `PREFIX` line, `initNs` in the call or on the `StarQuery`, then the graph's own prefixes, resolved when the query runs), writing results (`to_json()`, `to_table()` and `to_csv()` with a pointer to Appendix E; `serialize()` as csv, tsv, xml and json), DESCRIBE and CONSTRUCT (templates, the short form, RDF formats pointed to 07.01), SPARQL 1.2 Update (`INSERT DATA`, `INSERT ... WHERE`, `DELETE WHERE`), datasets (`GRAPH`, `FROM`, `FROM NAMED`, `default_union=False`, updating a dataset and one named graph, `CLEAR` and `DROP`), data from other sources (`SERVICE` on the Wikidata endpoint and `LOAD` of the RDF Schema vocabulary), and a closing section of rdflib-style (`StarGraph.query()`, `StarGraph.update()`) and Oxigraph-style (`StarGraph.ox.query()`, `StarGraph.ox.update()`) calls. Relative IRIs with `base=` moved to 03.03 (Extending StarQuery). Cross-references are links. The `SERVICE` and `LOAD` examples need network access and print a message when there is none. Not covered: `imports_loader`, `ignore_imports` and `ont_graph` with `query(entailment=)` (02.06.6 and 03.04).

**03.02 SPARQL 1.2 in queries** (High, signed off 2026-12-17; every query is a named `StarQuery` run with `StarQuery.query(data_graph=)`, with no `PREFIX` lines because the example graph declares them). Opens with what triple terms and reifiers are, with a pointer to 02.01. Triple functions (`isTRIPLE`, `TRIPLE`, `SUBJECT`, `PREDICATE`, `OBJECT`), triple-term and annotation syntax (`<<( )>>`, `{| |}`, `~`, `<< >>`), language and direction functions and the `VERSION` directive, all against one shared graph, each example introduced by a sentence and printed as a table. The cell labels no longer carry numbers, the unused `EX` and `RDF` are gone, the `VERSION` sentences are merged, and the `STRLANGDIR()` result is a table that keeps the language and direction (`to_table()` and `to_csv()` now write a language-tagged literal as `"hi"@en--ltr`, and `skip_language=True` hides it). `ADJUST()` and `LATERAL` run on Oxigraph but come from the SPARQL Enhancement Proposals SEP-0002 and SEP-0006, not from the SPARQL 1.2 draft, so they are not covered.

**03.03 Extending StarQuery** (High, signed off 2026-12-18; retitled from "Preparing, extending and checking queries", file renamed). Every parameter of a `StarQuery` in one table (`initNs`, `initBindings`, `base`, `data_graph`, `custom_functions`, `custom_aggregate_functions`, and `entailment` with a pointer to 03.04), `to_json()`, `text` and `base` read-only, `copy(text=None, **changes)` for similar queries, assignment checked, changing a parameter for one call, prefixes and bindings (also in updates), relative IRIs with `base`, binding a graph, custom functions and aggregates, `StarQuery.check()`, the rdflib-style and Oxigraph-style names for the same parameters, and `relevant_subgraph` last. Entailment is covered in 03.04 only. Library changes made with it: `StarQuery.run()` became `query()`, `StarQuery.update()`, update text, `initBindings` for updates, prefixes resolved when the query runs, `check()`, `copy()`, `text`/`base`.

**03.04 SPARQL entailment** (Medium, signed off 2026-12-18; shortened and rebuilt around `StarQuery`). Query-time entailment in four sections: applying a regime to a `StarQuery` in a call (one table per regime, the copy path and the RDF and RDFS fast path), caching with the `cache` setting, binding the regime to a `StarQuery`, and the graph's own `query(entailment=)`. The reasoning itself (regimes, inconsistencies, a separate ontology and imports, every `StarEntailment` setting, OWL-Direct) is left to 02.06 and 02.07, which the guide lists. The setup says that OWL 2 RL needs `starlayer-reasoning`, which a first cell installs, and that OWL-Direct needs a reasoner extra (02.07). Not covered here: inconsistency and ontology examples at query time (02.06.3.5, 02.06.6.1).

### 04 SRL

**04.01 SRL (SPARQL Rules)** (High, signed off 2026-12-19). Rules built up one feature at a time, with outputs that match the prose: rules, joins (with the `WHERE` clause run as a `StarQuery`), recursion, `FILTER`, `NOT`, `SET`, new nodes, `query()`. Every call names `data_graph=`; the setup cell fills `DEFAULT_PREFIX_SET`, and only the first rule keeps a `PREFIX` line; prefixes are resolved when the `StarRuleSet` is made (text, `prefixes`, `data_graph`, `DEFAULT_PREFIX_SET`), as in 03.01.2; `standard_ruleset()` shown; a pointer to `materialize()` in 04.02.

**04.02 SRL: how a rule set runs** (Medium, signed off 2026-12-21). The plan, run-once rules, rejection cases, errors, `materialize()`, `DATA`, `GROUND` and `IMPORTS`, with a useful reference table. Cell 4 prose uses `:frontend` while the code uses `ex:`; a case labelled "a rule that depends on itself" is two rules; "three steps" is followed by a fourth way. Reviewed with the maintainer 2026-12-19: the setup cell fills `DEFAULT_PREFIX_SET` and the examples declare no prefixes (the import libraries keep their own `PREFIX` lines, because a library is read on its own); `StarRuleSet.check()` replaces `validate_sparql_tree()` in the errors table and gets an example; the loader is always given in a `StarEntailment` that the guide defines once and reuses; new sentences on the three graphs of a `DATA` example, the plan table columns and `ignore_imports=True`. Reworked 2026-12-21 for the imports model (#226): `ignore_imports` is retired; a graph's `follow_imports`, and `follow_imports` with an `imports_loader` on the entailment, the SHACL processor and the rule set, replace it; text and examples updated. Reworked 2026-12-21 for the single-loader model of #226 (`StarLoader`, folder examples); the imports text in 04.02.11 was reviewed by the maintainer the same day and now says that a rule set reads its imports once and that `StarRuleSet.refresh_imports()` reads them again.

**04.03 SRL: more features** (Medium, signed off 2026-12-21). Triple terms, annotations, provenance, paths, `GROUP`, entailment and `shapes=`. Brought up to the style of 04.01 and 04.02: `DEFAULT_PREFIX_SET` in the setup in place of `prefixes=`, `PREFIX` lines, `bind()` and the `show()` helper, `data_graph=` in each call, and no unused import or duplicating asserts. 04.03.6 (`NOW()`) now has an example, 04.03.5 describes `shapes=` and its `CheckedInferenceResult` (base and inferred triples are validated together), and the opening says what a rule can do. Reviewed with the maintainer in a review copy.

**Appendix H SRL vs. SPARQL** (Medium, signed off 2026-12-21; was guide 04.04 until 2026-12-21, when the maintainer moved it to an appendix because it is a reference to look things up in, not a step in the learning path). A thorough comparison, with each construct checked against a `CONSTRUCT` using `isomorphic()`. Brought up to the style of 04.01 to 04.03: `DEFAULT_PREFIX_SET` in the setup in place of `prefixes=`, `PREFIX` lines, `bind()` and the `show()` helper, and `data_graph=` in each call. New: a dataset example and one for the rejected functions and the cast (H.3, H.13), a sentence on `INSERT DATA` (H.5), one `delete_marked()` helper in place of the same update three times, and correct timing for the `aggregate_in_expression` error (a run-time `FormatError`, not a parse error). It has 54 cells, past the 40 to 50 guideline, which a reference appendix is allowed. XSD casts are written with the full IRI because the prefixed form is rejected (#227). Reviewed with the maintainer in a review copy. Sections are H.1 to H.14; references to 04.04 in 04.01 and 04.03 point here.

### 05 SHACL

**05.01 Validating with SHACL 1.2** (High, minor issues). `validate()`, `StarShaclProcessor`, reading results, `validate_each`, `ShapeError` kinds, entailment, rules, graph naming and configuration, with cross-references that resolve. The opening is four paragraphs with SHACL-AF history before the first example; a markdown cell repeats printed output; `SH` is unused; `people` and `shapes` are rebound for different graphs; `abort_on_first`, validating a Store directly and `result.to_json()` are not shown.

**05.02 SHACL 1.2 constraints** (Medium, good). Each constraint has a conforming and a non-conforming case, and the printed reports match the prose. The tagline says `validate()` but every cell uses `StarShaclProcessor.validate()`; a Value Node line prints a real line break inside quotes; one "NOTE" uses a different style from the rest.

**05.03 SHACL 1.2 targets, severity and values** (Medium, good). Clear sections on `targetWhere`, `sh:shape`, severities, annotation overrides, `conformanceDisallows`, `defaultValue` and `values`. `report_results` is imported and unused; cell 17 says each student is shown as conforming or failing but only failures print; `show()` has a different signature from other guides; `allow_warnings` is referenced before it is explained.

**05.04 The StarLayer SHACL engine** (High, minor issues). The engine index: function and method table (now with `StarForm`, the baseline scoring catalog and the 05.12.3 pointer for `evaluate_expression()`), processor settings, imports, `derive_shape`, `meta_validate`, error kinds and descriptive properties, with outputs that match. `target_nodes` and `validate` are imported and unused; the fidelity warning suppressed in cell 11 is not explained; the other "Discussed in" section references were not re-checked.

**05.05 SHACL shapes as classes** (Medium, good). Three focused sections with runnable examples whose output matches. The "closed shape that is not a class must target via `sh:targetClass`" rule in cell 8 has no example.

**05.06 SHACL 1.2 node expressions** (High, minor issues). A complete, progressive tour of use sites, the `shnex:` vocabulary, `sparql:` built-ins and custom functions, with output that matches each description. 75 cells (05.06.5.3, function bodies written in SPARQL, was added from 05.07 and is awaiting review); `####` headings in cells 25, 27 and 53 to 61; "in 2026 Alice is 36" depends on `sparql:now()`; cell 42 shows an unexplained `StarLayerFidelityWarning`; no summary table of all functions.

**05.07 SHACL and SPARQL** (Medium, good). Done for now. It follows the maintainer's review copy: `sh:sparql` constraints (a whole-graph example, result mapping, message placeholders, `$PATH`, severity and deactivation, checks on the graph as a whole, the pre-binding restrictions), result annotations (default variable name and `sh:annotationValue` fallback implemented; `to_table()` shows them as columns), `?failure`, prefixes for query text (several declaring nodes are one set, a conflict is an error), constraint components (ASK validators, optional parameters, validator selection), and SPARQL node expressions and functions (calling a function from a query only; how function bodies are written is in 05.06.5.3). There is no helper: each example builds its own graphs and declares the data graph it uses. Every example prints a table, and all of them run. There is no Known limitations section and no `meta_validate()` section. Open: the sentence after the first example (05.07.1) still has stray backticks from the maintainer's edit in progress; the review copy still has the old 6.3 section and one open suggestion (the setup cell).

**05.08 SHACL inference rules** (Medium, minor issues). Complete and accurate, with one runnable example per concept and an error table. The heading in cell 5 is unnumbered; references to 02.06, 02.07, 04.01 and Getting Started are plain text; cell 57 prints a live timestamp; the prose says the rule adds `rdf:reifies` but the grouped output does not show it; the library's own message ends "raise max_iterations=".

**05.09 SHACL UI** (Medium, minor issues). Accurate on `select_widgets`, `explain_widgets`, `WidgetField` and the accept matchers, with explain traces. The baseline default catalog is introduced only in a comment (cell 59); several cells describe a scoring graph the code does not use; cell 21 conflicts with the trace in cell 20; the `WidgetTrace`, `Candidate` and `Condition` reprs are typed as Markdown, not run.

**05.10 SHACL profiling** (Medium, minor issues). All three profiling activities have runnable examples, but the guide is dense. Saved outputs contain `StarLayerFidelityWarning` text with local paths (cells 6, 19, 31); the printed comment in cell 24 says no default widget scoring catalog ships with the library, which contradicts the baseline catalog; "SHACL 1.2 Profiling" and "profiles" are both used; cell 16 depends on earlier state.

**05.11 SHACL shape-scoped subgraph extraction** (Medium, minor issues). The examples run and are clear, and the prose now agrees with the output on the `rdf:type` exemption of the derived strict shape and on the cross-references. The opening is abstract rather than the signed-hash scenario STYLE_GUIDE names as the model; cell 13 echoes a stray `False`; cell 31 shows a `StarLayerFidelityWarning` and a raw `<NamedNode ...>` list.

**05.12 Building on SHACL** (Medium, minor issues). A current tour of the editor-facing helpers; every call is correct. `warnings.simplefilter("ignore")` in cell 3 hides all later warnings; `StarForm` `save`, `changes`, `search` and `refresh` are not shown; the widget section is one call; the opening is a list of questions; `sh:Graph` in cell 23's text probably means `sh:ShapesGraph`.

**05.13 SHACL evaluate** (Medium, minor issues). Short and correct, with a concrete opening. `validate=True`, `focus_nodes=`, `properties=`, `rules_entailment=` and `entailment=` are not shown; `set_default_prefixes()` is process-wide; a "see section 05.10.2" comment is stale; "Related guides" is a see-also list, not a numbered section.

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

**Appendix E Objects as dicts, JSON and tables** (Medium, minor issues). A short tour of `to_dict()`, `to_json()`, `to_table()` and `to_csv()` (the cells of `to_table()` as CSV text, for a spreadsheet; E.3); the objects named exist. `typed=True`, `prefixes="full"`, `prefixes=True` and `indent` are described and not run; "all StarLayer objects that are not a graph have `to_dict()` and `to_json()`" is too broad; E.5.1 is a single subsection.

**Appendix F owl:imports and StarLoader** (Medium, signed off 2026-12-21; renamed from "Imports loaders"). What `owl:imports` is and the risks of following it; `StarLoader` on its own (reads one document, returns a graph or `None`); the four owners that follow imports (graph, shapes graph, rule set, entailment ontology) with one shared loader; when an import cannot be supplied; imports fetched once and kept, with `refresh_imports()` to reload; a data graph and an entailment together; the settings `base`, `allow`, `timeout`, `max_bytes`, `max_depth` and `formats`; and what `StarLoader` does not do (no credentials, no custom loading function). Reviewed in a Claude Docs review copy and signed off by the maintainer. The web examples (SKOS, the W3C Organization Ontology) need a network connection.

**Appendix G Entailment** (Good, new 2026-12-20, reviewed in one review copy). The one place that explains entailment: the regimes StarLayer supports (G.2), where each operation uses a regime (G.3), the `StarEntailment` object and its seven settings (G.4), reuse across calls (G.5), a graph that holds its own entailment (G.6) and the object's methods (G.7). It does not cover rule sets and entailment: that goes in the rules guides (04.02, 05.08). Open: `StarForm.save()` checks a change without entailment; G.3 describes this and the behaviour is to be decided later. The other guides still explain entailment in their own words and have not been trimmed or pointed at it yet.

## Next steps

1. Work down the priority list. Each item is a small edit through staging, except the 06.01 / 06.04 overlap (step 3) and the baseline catalog (step 4).
2. Fix the README's stale entries (the review date, the Appendix A and D descriptions, the "How to run" claim) and drop notes-on-guides item 8.
3. Decide the 06.01 / 06.04 overlap (a decision, not an edit) and whether `StarLayerSchema` (notes item 7) is still a term to introduce.
4. Decide how 05.09 should present StarLayer's default scores (the baseline catalog), which most of its examples bypass, and correct the `build_form` docstring that still says `None` means no catalog.
5. Update the guide numbers cited in library docstrings, the UI vocabulary source and the design docs (for example "05.07.2.1" in `validator.py`), and rebuild the generated docs.
6. Add `to_json()` to other result objects as each guide needs them (`ValueValidation`, `WidgetTraceCandidate`, ...).
7. Give the appendices a numbering scheme and a template in STYLE_GUIDE.md, and bring its guide names and counts up to date.

Limits of this review: reviewers read the notebooks and checked names, signatures and links; rendered outputs were verified through the execution run, which does not check that printed output matches the prose, and by the reviewers reading them. The 02.01 cell 22 fault was reproduced; the other findings are the reviewers' readings and were not each re-checked.
