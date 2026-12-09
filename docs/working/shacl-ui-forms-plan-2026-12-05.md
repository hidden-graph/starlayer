# SHACL UI forms and widgets: coverage and plan (2026-12-05)

Written after reading the whole published draft, **SHACL 1.2 User Interfaces, W3C Working Draft 01 December 2026** (https://www.w3.org/TR/shacl12-ui/), downloaded and read from the text, not through a summary. Not read: the table of contents, the term index and the reference list. `python scripts/check_spec_drift.py` says `shacl12-ui` moved from 2026-11-11 (recorded) to 2026-12-01 and that the vendored `w3c-shacl-ui.ttl` differs from upstream, so a spec-delta pass is part of this plan.

Nothing here is built yet unless a row says `done`. The decisions behind it are in the memory file `project_widget_field_redesign_2026_12_03.md`.

## 1. The model agreed so far

- **`StarShaclProcessor`** holds the shared graphs and options: shapes graph (at least), data graph, scoring graph, `implemented`, and the inference regime (so a value is `inferred` when only the processor's entailed view has it; no per-form `inferred_graph`).
- **`StarForm`** is created from a processor and a node shape: `processor.form(node_shape, **overrides)`. Overrides are only what differs between forms (`role`, `languages`, `widgets`, `placement`, candidate options); the data graph is not overridable. It is the blank form: fields, groups, labels, alerts, a default widget selection, and which paths are data dependent. It relies on the shapes graph not changing; `refresh()` rebuilds it.
- **`Form`** is a `StarForm` populated for one focus node: values, each with its widget and label, errors, candidates. Widget selection runs only on data-dependent paths.
- **`select_widgets()` and `explain_widgets()` stay public** (the widgets guide, non-form uses); `per="shape"` and `WidgetChoice` become `StarForm`'s tools.
- **Guides:** SHACL UI Forms first (with the spec introduction; every field a generic text box), then SHACL UI Widgets.

## 2. What the draft asks of a form model, and where we are

Level is the draft's own: MUST / SHOULD / MAY. "Home" says where it lives: `select_widgets` (SW), `StarForm` (SF), `Form` (F) or the application (App).

| Draft section | Requirement | Level | Status | Home |
| --- | --- | --- | --- | --- |
| 4, 5, 6, 13 Scoring, selection, built-in widgets | Score and accept functions, pinned widgets, report unimplemented widgets | MUST | done (Nov draft); re-check scores, accept matchers and the vendored vocabulary against 01 Dec | SW |
| 5 | Offer alternative widgets for a value | MAY | not built | SW / F |
| 6.2 | Multi viewers/editors take all values of a property (`shui:ValueTableViewer`, columns from the `sh:node` shape) | MUST be representable | not modelled: a widget is per value today | F |
| 2.4, 13.1.6, 13.2.2 | Nested forms: `shui:DetailsEditor` / `DetailsViewer` render the form of the value node, shape from `sh:node`, `sh:class` or nested `sh:property` | part of the widget's behaviour | not built | F (a value holds a nested `Form`) |
| 9.1, 3.4 `shui:languagePreference` | Language list, basic filtering, `""` untagged | MUST | done (build_form `languages=`) | SF |
| 9.2.2 Property labels | `sh:name`, then the predicate's label in data, then shapes, local name, complex path text | MUST | done | SF |
| 9.2.3 Value node labels | literal, `shui:LabelRole` of the applicable node shape, data, shapes, local name, placeholder | MUST | done, but a **computed label** (`sh:values` on an `rdfs:label` property shape, draft section 2.3) is not read | SF / F |
| 3.4 `shui:labelPreference` | ordered list of "SHACL Property Paths" (text says IRIs) | MUST | IRIs only; upstream issue 4 drafted | SF |
| 10.4 Grouping, ordering | one sequence of groups and ungrouped fields, `shui:parentGroup`, `shui:defaultOrder`, ties by label | MUST | done | SF |
| 10.5 `shui:hidden` | node expression, per shape or group, inherited through `sh:group` / `shui:parentGroup`; hidden fields not presented and not editable | **MUST** | **not built.** StarLayer's own `stsh:formHeldBy` / `formOnlyFor` do part of this and could be replaced | SF (static) / F (needs the focus node) |
| 10.6 `shui:readOnly` | node expression, same inheritance; no add, edit or remove | **MUST** | **not built** (`editable` today comes from role and path only) | F |
| 3.4 `shui:readOnlyGraph` | triples in these graphs are not editable and must be shown as read-only | **MUST** | **not built** | F (needs a dataset) |
| 3.5.1, 3.5.2 Alerts | `shui:alert`, severity, one per property shape, node shape alerts | MUST | done | SF |
| 3.5.2 Result anchoring | value, property component, node, form; **equivalent paths** (a deep copy of a blank-node path) | SHOULD | done by value, field, node, form; **path matching is by term, so a complex-path result is not found** (draft example 13) | F |
| 3.5.2 | `sh:sourceShape` to choose among several components | MAY | not built | F |
| 8.1, 8.2 Paths | predicate and inverse paths in view and edit; complex paths in view | MUST / SHOULD | done (complex paths read only) | F |
| 8.2.2 | alternative paths editable by choosing the predicate | SHOULD | not built | F |
| 12 `shui:suggestedValues` | offer in order; label IRIs by label resolution; language-resolve literals; may drop ones that would violate | SHOULD | `suggested` terms only: **no labels, no language choice** | SF / F |
| 11 `shui:searchQuery` | live search with `$searchTerm`, `$language`; raises the score of AutoCompleteEditor | MUST if supported | not supported (optional) | App / SW |
| 14 Property roles | Label (done), Depiction, Classification, Description, Icon | SHOULD | only LabelRole | F (node and value metadata) |
| 3.4 `shui:defaultNamespace`, `shui:timeZone` | for new nodes and new `xsd:dateTime` values | MAY | not read | App (a small helper later) |
| 2.1 | forms from a data graph alone | non-normative | a shapes graph is required | out |
| 3.1 modes, 10.1, 10.2, 10.7, 10.8, 10.9, 3.5.3 aggregation | still editor's TODOs upstream | n/a | nothing to build | out |

## 3. What this means for the plan

1. **Three MUST items are missing from the form model**: `shui:hidden`, `shui:readOnly`, `shui:readOnlyGraph`. They belong in the first build of `StarForm` / `Form`, because they change which fields exist and which are editable, and they replace our own `stsh:formHeldBy` / `formOnlyFor` (one vocabulary instead of two). `shui:hidden` and `shui:readOnly` are node expressions evaluated at the focus node, so a blank form can only record them and a populated `Form` evaluates them.
2. **One real bug**: result anchoring compares paths by term, so a complex-path result is not found. Fix by comparing canonical path text.
3. **The "a value has a widget" model needs two exceptions** the draft makes explicit: a Multi widget belongs to the whole field, and a Details widget owns a nested form. Both go on the field or value as optional parts.
4. **Labels are nearly complete.** Missing: computed labels, labels and language choice for suggested values, and the other roles.
5. **Out of scope on purpose:** rendering, search, validation timing, submission, new-node IRIs, and everything the draft itself marks TODO.

## 4. How each phase runs

Decided 2026-12-05: every phase starts with the narrative, then the code.

1. **Narrative first.** The phase's text goes into the forms guide as markdown cells only: what the form does, an example in Turtle, the output we expect, and the decisions the phase settles. Nothing is built yet.
2. **Agree.** You read it, we change the text until it says what should happen. The narrative is the specification for the phase.
3. **Build.** The library change, the tests, and then the code cells and their real output are added under that narrative. If the build shows the narrative was wrong, the text changes with the code, and we say so.
4. **Close the phase.** `shacl/CLAUDE.md`, the API docs, the memory file and the notebook-link stamps are updated, targeted tests run, nothing is committed until you say.

The forms guide is developed as a working notebook in `docs/working/` (not in `docs/guides/`), so no numbering, README or link checks run on it while it is in progress. Pushing it to the guides, renumbering 05.07 onwards and splitting the widgets guide is the last phase. The guide follows `STYLE_GUIDE.md`.

## 5. The phases

| Phase | Narrative (forms guide section) | Build | Spec items |
| --- | --- | --- | --- |
| 0 | Introduction: what SHACL UI is, the status of the draft, node and property UI components, the processor, the global configuration | spec-delta pass: re-vendor `w3c-shacl-ui.ttl`, run the widget tests, record the drift | 1, 3.1 to 3.4 |
| 1 | A form for a node shape: the processor, `StarForm`, the blank form, `populate`, values and where they come from, generic text boxes | `StarForm` and `Form` from the existing `build_form`; the inference regime from the processor; `refresh()` | 2, 8 |
| 2 | Labels, languages, groups and alerts | port what is built (languages, label resolution, groups tree, alerts) into the new objects; computed labels | 9, 10.4, 3.5.1 |
| 3 | Hidden, read-only and read-only graphs | `shui:hidden`, `shui:readOnly`, `shui:readOnlyGraph`; `editable` follows them; `stsh:formHeldBy` / `formOnlyFor` removed | 10.5, 10.6, 3.4 |
| 4 | Results and messages | anchoring by equivalent path, `sh:sourceShape`, value and form level results | 3.5.2, 3.5.3 |
| 5 | Candidates, suggested values and checking a value | candidates and `check()` on the new objects; labels and language for suggested values | 12 |
| 6 | Widgets in a form, multi widgets and nested forms | `widgets=` takes the per-shape selection; data-dependent paths resolved at `populate`; a Multi widget owns its field; a Details widget owns a nested `Form` | 5, 6, 13 |
| 7 | Property roles and node descriptions | Depiction, Classification, Description and Icon roles on values and on the focus node | 14 |
| 8 | The two guides | SHACL UI Forms, then SHACL UI Widgets; renumber from 05.07; re-point and restamp notebook links; split the review copy; update the upstream issue drafts | |

Search queries, rendering, validation timing, submission and new-node IRIs stay with the application, and are named as such in the guide.

## 6. Upstream issues to raise

Drafted in `docs/upstream-issues/shacl-ui-spec-issues.md` (4 to 6). From this reading, candidates to add: the draft never says how a Multi widget and the per-value rule fit together in the selection result; `shui:hidden` and `shui:readOnly` on a shape that a property UI component is built from several shapes (the draft says "if any ... is hidden"); computed labels need the shapes' `sh:values` evaluated before label resolution but the order is not stated.
