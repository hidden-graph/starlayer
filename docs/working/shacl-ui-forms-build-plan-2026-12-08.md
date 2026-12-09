# SHACL UI forms and widgets: build plan (2026-12-08)

The guide narrative is the specification for this work: the review copy of "SHACL UI Forms" (05.07) in Claude Docs, project `7gvfhuGh9dVBEjETxSfD32`. It was written the way the forms should work, so it is ahead of the code. This plan says what to build, in what order, and how each step is checked. It replaces the phase table in `shacl-ui-forms-plan-2026-12-05.md`, which uses names the guide has since changed (`processor.form`, `Form`). That file's coverage table of the draft (MUST / SHOULD / MAY) still stands.

Nothing here is built unless a row says `done`. No commits and no pushes until you say. Upstream issues 7 to 11 are drafted in `docs/upstream-issues/shacl-ui-spec-issues.md` and not filed.

## 1. Where the code is now

- `shacl/form.py` (806 lines): `Form`, `FormField`, `FormValue`, `FormGroup`, `FormAlert`; `build_form()` returns a blank `Form`; `Form.populate_form(focus_node, ...)` returns a populated `Form`. Labels, languages, groups, alerts and candidates for `sh:in` and `sh:class` are done (stage 1 of 2026-12-05). `ui/labels.py`, `ui/field_info.py`, `ui/widget_selection.py` are the supporting code.
- Not built: `shui:hidden`, `shui:readOnly`, `shui:readOnlyGraph`, nested forms, multi widgets, property roles beyond the label role, `shui:searchQuery`, `search()`, `save()`, `refresh()`, `to_json()` as a method, `load_data()`, suggested values with labels.
- Exists and is reused: `check_value`, `candidate_values(only_valid=True)`, `extract_subgraph`, `InferredView` (adds inferred triples over a graph view, tested, about 6% of a validate-with-inference run), `StarShaclProcessor` with `imports_loader`, `inference`, `recompute`.
- Outside this repo: `graph-workbench/_starlayer.py` still calls `form_model`. List it for you; do not edit it.

## 2. What was designed (the scope)

**Objects.** `processor.build_form(node_shape, *, role, languages, label_preference, default_order, default_namespace, time_zone, read_only_graphs, validate, max_candidates, ...)` returns a `StarForm`: the template (fields, groups, labels, alerts, widgets, nested forms, configuration). A `StarForm` has `load_data(id)`, `.data`, `to_json()`, `refresh()`, `search(path, ...)` and `save(check=...)`. The front end needs only the StarForm. The old `Form` / `populate_form` go with no alias.

**Template** (guide 05.07.2): shapes-graph configuration and parameter overrides; fields pooled by path; labels, descriptions and languages; groups and order; alerts; hidden and read-only fields; choices and suggested values; widgets; nested forms; property roles; blank nodes (view-only, delete by surrounding UI); cardinality and value constraints.

**Data** (05.07.3): loading is a query, and a query of the inferred view re-infers when the data changed; values carry `editable` and a reason (read-only graph, computed, inferred, path not editable); results and messages; datasets and `shui:readOnlyGraph`.

**Search** (05.07.2.13):
- Candidates are the nodes that could be added as a value: the value constraints of every property shape on the path hold. Starting list is `sh:in`, else `sh:class` instances, else `sh:node` targets, else every node. IRIs and literals only.
- Order by label then IRI. Paging: `limit` 100, `offset`, `more`, `total` (null when it cannot be counted). Short-lived result cache, longer for longer lists; `fresh=True` bypasses it.
- `language`: omitted uses the form's languages; a tag, `""` for untagged, `"*"` for all.
- `nested_form`, `nested_node`.
- `max_candidates` (form default 10,000, overridable): two groups of work. Starting list, quick node-only tests and the search text first; count; over the limit returns `too_many` and no values; only then the slow tests (`sh:node`, `sh:sparql`).
- `shui:searchQuery` is read like a class's instances (stops at `max_candidates` + 1 rows). `$searchTerm`, `$language` (spec), `$this` (ours). Several shapes on a path: union of the queries, then all constraints. `ORDER BY` ignored; unbound rows and blank nodes skipped; `SERVICE` allowed, no switch. A failing query is `ExecutionError` kind `"query"` with the field in `context`. A query that uses `$searchTerm` is not filtered by label again; one that does not is.
- Suggested values are not search results; they come with the field and are checked against the constraints before they are offered, as are the members of `sh:in`.

**Save** (05.07.3.4):
- The front end edits `star_form.data` and calls `save()`; StarLayer works out the triples to delete and insert.
- `check="node"` (default) validates the focus node and nested nodes against every shape that applies; `"graph"` validates the whole graph; `"none"` writes as it stands. The first two refuse only violations the change adds.
- The check runs on an overlay (inserted set, deleted set) over the data, never a copy and never a write. Inserted literals are normalised first. One atomic SPARQL update does the write and the conflict check; a gone triple is `ExecutionError` kind `"conflict"`.
- The result has `saved`, `report`, `deleted`, `inserted`. Not designed: new-node IRIs, deleting a node, drafts.

## 3. Phases

Every phase follows the rule of 2026-12-05: the guide text is agreed first, then the code, then the tests, then the docs. Each phase ends with targeted tests only; the full suite (about 4 minutes) only when you ask. Sizes are S, M, L, relative to each other.

| # | Phase | Build | Guide | Size | Needs |
| --- | --- | --- | --- | --- | --- |
| 0 | Settle the narrative | You read the review doc and accept or reject the open suggestions. Decide the open points in section 5. Run `scripts/check_spec_drift.py`; re-vendor `w3c-shacl-ui.ttl` and run the widget tests (the draft moved to 2026-12-01). | 05.07 review copy | S | you |
| 1 | The StarForm shell (**done 2026-12-09**, committed `3c37df55`; the guide 05.10 §7 fix is staged, not pushed) | `StarForm` replaces `Form`; `processor.build_form` returns it; `load_data()`, `.data`, `to_json()`, `refresh()`; loading re-infers through the processor. Port `form.py` onto it. | 05.07.1 | M | 0 |
| 2 | Configuration and parameters (**done 2026-12-09**) | `shui:Configuration` and every `build_form` parameter (`label_preference`, `default_order`, `default_namespace`, `time_zone`, `read_only_graphs`, `max_candidates`); precedence: call, shapes graph, built-in. Computed labels (`sh:values` on a label property). | 05.07.2.1 to 2.3 | M | 1 |
| 3 | Hidden and read-only (**done 2026-12-09**; `stsh:formHeldBy` / `formOnlyFor` stay for now, they are used by the `shacl_shacl_ui` form shapes) | `shui:hidden`, `shui:readOnly` (node expressions, inherited through groups), `shui:readOnlyGraph`; `editable` and its reason; replace `stsh:formHeldBy` / `formOnlyFor`. | 05.07.2.6, 3.2, 3.3 | M | 1 |
| 4 | Results and messages (**done 2026-12-09**; the guide section 05.07.3.1 is still only a heading) | Anchoring by equivalent path (fixes the complex-path bug), `sh:sourceShape`, form and value level results. | 05.07.3.1 | S | 1 |
| 5 | Nested forms and multi widgets (**done 2026-12-09**; value-table columns not built) | A value holds a nested form (Details widget); a multi widget owns its field; blank-node viewer and delete. | 05.07.2.8, 2.9, 2.11 | L | 1, 3 |
| 6 | Choices and suggested values (**done 2026-12-09**, except `sh:in` as a node expression) | Labels and language for suggested values; check suggested values and `sh:in` members against constraints before offering; `sh:in` with a node expression. | 05.07.2.7, 2.12 | M | 2 |
| 7 | `search()` core (**done 2026-12-09**) | Candidate rule, two work groups, `max_candidates` and `too_many`, order, paging, cache and `fresh`, `language`, `nested_form` / `nested_node`; reuse `check_value`; de-duplicate; return object. | 05.07.2.13.1 | L | 5, 6 |
| 8 | Search queries (**done 2026-12-09**; no local query time limit yet) | `shui:searchQuery`: `$searchTerm`, `$language`, `$this`; union across shapes; `SERVICE`; error model; label-filter rule; check with `sparql_query_problems` at build time; blank-node and unbound-row rules. Test `SERVICE` against a local endpoint, not a public one. The remote guard (`too_short`, longer cache, fixed time limit). | 05.07.2.13.2 | M | 7 |
| 9 | `save()` (**done 2026-12-09**; the write is an undo-on-failure, not one SPARQL update) | Diff of `data` against the loaded values; overlay with a removed set (new code beside `InferredView`); the three `check` levels with "no new violations"; literal normalisation; atomic update with the conflict check; `ExecutionError` kind `"conflict"`; result object; nested forms in one write; `changes()` does the diff and the check without writing, and `save()` is `changes()` followed by the write (for an application with its own change log, such as the workbench). | 05.07.3.4 | L | 1, 3, 5 |
| 10 | Property roles (**done 2026-12-09**; the `roles` map; no role values on a value) | Depiction, Classification, Description, Icon on values and on the focus node. | 05.07.2.10 | S | 2 |
| 11 | The guides | Move the review copy into `docs/working/shacl-ui-forms-draft.ipynb`, then through `docs/guides-staging` to the guides; renumber from 05.07; re-point and restamp notebook links; regenerate the API docs; update `shacl/CLAUDE.md`, the memory files and the upstream drafts. | all | M | the rest |
| 12 | The workbench | Move graph-workbench to StarForm in six steps, each unlocked by the library phases named in `workbench-starform-migration-guide-2026-12-09.md`; old code deleted as each piece moves. Done in the workbench repo, with your word. | the workbench guide | L | 1 to 9 |

Phases 2, 3 and 4 can run in either order after 1. 7 and 9 can be built side by side after 5, since they share only the value-check code.

## 4. Checks for each phase

- **Tests:** new files under `packages/starlayer/tests/shacl/integration/`, named for the phase (for example `test_star_form.py`, `test_search_candidates.py`, `test_search_query.py`, `test_save.py`). Each guide example is a test, so the guide cannot drift from the code.
- **Phase 7:** a graph of about 50,000 nodes to show `too_many`, the order and the paging are stable.
- **Phase 9:** the overlay needs its own tests for the removed set and for what `InferredView` already does, and a literal-normalisation test (`"+1"^^xsd:integer`). Measure a node check and a graph check on one graph of a few thousand triples and one of a few hundred thousand, and write the numbers in the guide.
- **Phase 8:** run `SERVICE` tests against a local SPARQL endpoint so no test needs the network.
- **Existing suites:** after each phase, the form tests, widget tests and the public-API test; the full suite when you ask.
- **Each phase closes with:** `shacl/CLAUDE.md`, the API docs, the memory file, the notebook-link stamps. Nothing is committed until you say.

## 5. Decisions of phase 0 (2026-12-09)

Settled with you:

1. Blank nodes are not offered as candidates.
2. A language-tagged literal in a result carries `"language": "fr"` beside `value`.
3. `search()` works on a blank form with no focus node (`$this` unbound). A blank form may begin with choosing the node to edit, from the nodes of a given type. How the focus node is chosen is new and open (item 12).
4. The names stay: `max_candidates`, `check`, `saved`, `report`, `deleted`, `inserted`, `too_many`.
5. The application names the write graph once, when the processor or form is built.
6. A query timeout is a processor setting, with `ExecutionError` kind `"timeout"` widened from OWL-only to queries.
7. A search query's prefixes come from the shapes graph's declarations first, then the data graph's.
8. A suggested value that fails a constraint is left out. There is no `dropped` list.
9. Cache times: defaults that grow with the length of the list, and a processor setting for them. The numbers are chosen when phase 7 is built.
10. A graph check that finds a problem elsewhere after a node check passed is left to the application.
11. `StarForm` gets `changes()` (the diff and the check without the write); `save()` is `changes()` plus the write.

13. A fixed guard for remote searches (a `SERVICE`, or a data graph that is a remote endpoint): text under three characters is not sent (`too_short`), remote results are cached longer, and the call has a fixed time limit. Constants in the code, not parameters. Local searches rely on `max_candidates`, the processor's query time limit and the cache. Debouncing is the application's, and the guide says so in one sentence. Added to phase 8.

12. A form always has a focus node; there is no picker call. Choosing which node to edit is an ordinary field, for example `ex:hasSelected` with `sh:class ex:Person` and no value, whose candidates come from `search()`. The application then either loads a new form for the chosen node (`load_data(chosen)`) or, once the field has a value, loads the nested form for it. A value the user has chosen and not saved is enough to load the nested form. Nothing is added to StarLayer for this.

Nothing is open from phase 0.

## 6. Risks

- **Scope:** phases 5, 7 and 9 are each large. If time is short, 7 without 8 and 9 with only `check="node"` and `"none"` still give a working form.
- **The workbench** calls `form_model`, which is gone, and has its own 1,409-line form builder and edit model. `workbench-starform-migration-guide-2026-12-09.md` says how it moves; until phase 1 lands it stays as it is.
- **Spec drift:** the draft moved to 2026-12-01 while this repo follows 2026-11-30; phase 0 finds out what changed before anything is built on it.
- **Uncommitted work:** 54 files are modified and not committed. Decide what is committed before phase 1 so each phase's diff stays readable.
- **The overlay's removed set** is new code in a tested area; it needs the tests of section 4 before anything uses it.

## 7. Upstream

Issues 7 to 11 are drafted and not filed: standard RDF description of a form (7), separating the part that decides from the part that draws (8), candidates, ordering, paging and refusing long lists (9), `$this` in a search query (10), queries returning their own labels (11). To add: who loads the default scoring graph, conflicting attributes across property shapes with the same path, a security note for `SERVICE`.

## 8. Branch and commits

The work is on `main` today, with 54 files uncommitted (the stage-1 form work, its tests, guide notebooks, generated docs, the plan and the upstream drafts). Recommendation: create a branch for the forms work (`shacl-ui-forms`) from the current state, commit the existing work there in batches (the form code and its tests; the guides and generated docs; the plans and upstream drafts), and build each phase as its own commits on that branch. `main` stays clean until you decide to merge. No stash (it would sit over your uncommitted files), no pushes until you ask.
