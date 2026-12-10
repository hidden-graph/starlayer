# Moving graph-workbench to StarForm (guide, 2026-12-09)

For whoever changes `graph-workbench` (a separate repo, `src/graph_workbench`) once StarLayer's `StarForm` exists. The StarLayer side is `shacl-ui-forms-build-plan-2026-12-08.md`; the behaviour is the review copy of guide 05.07 "SHACL UI Forms". Nothing here changes the workbench yet, and the workbench is not edited from the StarLayer repo without your word.

There is no compatibility layer. StarLayer breaks its own names (`form_model` is already gone, no alias), and the workbench moves to the new calls piece by piece. Each step ends with the workbench tests passing and the old code for that piece deleted.

## 1. What the workbench has today

Read from the code on 2026-12-09 (line counts are from that day):

| Piece | Where | What it does |
| --- | --- | --- |
| The form model | `forms.py` (1,409 lines): `FormBuilder`, `FormModel`, `Field`, `Value`, `Section`, `Collection`, `WidgetChoice` | Turns a node, its shape and a role into fields, with labels, order, constraints, widgets, stored and computed values, errors |
| StarLayer wrappers | `_starlayer.py` (1,640 lines): `widgets_for`, `widget_choices`, `resolve_widgets`, `widget_trace`, `walk_path`, `validate`, `shape_fragment*` | Calls `select_widgets`, `explain_widgets`, the validator and subgraph extraction |
| Layout | `layout.py`: `placement`, `sort_key` | Order and groups |
| Edits | `edits.py` (1,775 lines): `Change`, `build_change`, `build_values_change`, `check_values`, `check_typed_values` | Turns posted rows into a change on the effective graph, checks typed values, keeps changes for linear undo and redo |
| Web | `web/app.py`: renders the panel, posts edits | HTML templates and request handling |
| Scoring catalog | `scoring/` | The per-role scores the widget selection reads |
| Shapes editing | `tree.py`, `pathedit.py`, `nodeexpr.py`, `reifier.py`, `membership.py` | Edits the shapes graph itself |

## 2. What StarForm takes over

| Workbench piece | Becomes | Library phase that makes it possible |
| --- | --- | --- |
| `FormBuilder`, `FormModel`, `Field`, `Section` | `processor.build_form(node_shape, role=...)`, then `star_form.load_data(id)`; the panel is drawn from `star_form.data` or `to_json()` | 1 |
| Labels, languages, descriptions | `build_form(languages=, label_preference=)` and the shapes graph's `shui:Configuration` | 2 |
| `placement`, `sort_key`, sections | The form's groups and `default_order`, `sh:order` | 1, 2 |
| `widgets_for`, `widget_choices`, `resolve_widgets` | The widget on each field and value in the form. `explain_widgets` stays public, so `widget_trace` keeps using it | 1, 5 |
| Hidden and read-only fields and values | `shui:hidden`, `shui:readOnly`, `shui:readOnlyGraph`, and `editable` with its reason on each value | 3 |
| Per-field errors and the validation index | The form's results and alerts (05.07.3.1) | 4 |
| `Collection`, nested rows, blank-node display | Nested forms, multi widgets, the blank-node viewer | 5 |
| The choices and typed-value lists, `check_typed_values` for a value that must be a candidate | `star_form.search(path, ...)` and the field's `check` | 6, 7, 8 |
| `build_values_change` and the code that turns posted rows into triples | The front end edits `star_form.data`; StarLayer works out the triples | 9 |
| `check_values` for shape-level rules on a posted value | `save()`'s check, or `check_value` for one field | 9 |

## 3. What stays in the workbench

- **The change log.** Undo and redo (`Change`, `EditSession`: one linear stack) are the workbench's, not the form's. There is no branching.
- **Prefix edits**, **import and export**, **sessions**.
- **Shapes-graph editing** (`tree.py`, `pathedit.py`, `nodeexpr.py`, `reifier.py`, `membership.py`) and the scoring-catalog editing. The Shapes tab uses `shacl_shacl` as shipped; moving it to StarForm is the optional last step.
- **Rendering**: the HTML templates and the request handling.

## 4. The change log and `save()`

The workbench records every edit as a `Change` so it can be undone and redone, and applies it to an effective graph. `StarForm.save()` writes straight to the data graph, so by itself it would skip that log.

Recommendation: StarForm gets a second call, `star_form.changes()`, that does steps 1 and 2 of `save()` (work out the triples to delete and insert, run the check) and returns them with the report, and writes nothing. `save()` is `changes()` followed by the write. The workbench calls `changes()`, wraps the two sets in its `Change`, and applies it through its own path. A workbench that wants the library to write uses `save()`. This is added to library phase 9 in the build plan.

## 5. The order of the moves

Each step needs the library phases named, and ends with the workbench tests green and the old code deleted.

1. **Read-only panels** (library phases 1, 2). Replace `FormBuilder` for the viewer role. Before deleting the old code, run both on every node of `fixtures/` and `demos/` and compare field by field: labels, order, groups, values, widgets. Write the differences down; each is either a bug in the new code or a correction of the old.
2. **Editor panels without saving** (3, 4, 5). Hidden and read-only fields, alerts, results, nested forms and multi widgets. Compare as in step 1.
3. **Choices and search** (6, 7, 8). Replace the workbench's choice lists and the checks that a typed value is a candidate. Keep one check for the cases where the workbench has its own list (a prefix, a graph name) that StarForm does not know.
4. **Saving** (9). Posted edits become edits of `star_form.data`, then `changes()`, wrapped in a `Change`. Delete `build_values_change` for forms and the duplicate checks in `check_values`.
5. **Delete the old code.** `FormBuilder` and its dataclasses, the wrappers in `_starlayer.py` that StarForm covers, and the `form_model` use. Update `docs/where-things-live.md`, `docs/import-report.md` and `docs/audit-2026-11-24.md`.
6. **Optional: the Shapes tab on StarForm**, through `shacl_shacl` shapes and StarLayer's feature request for UI elements there (#12).

## 6. How to check each step

- The workbench's own test suite, run for the whole repo at the end of each step.
- The side-by-side comparison of steps 1 and 2, kept as a script in `tools/` until step 5, then deleted.
- A manual pass over `demos/`, with the edits that the demos describe.
- No step starts before its library phase is merged, so the workbench is never built on an unfinished call.

## 7. What to ask StarLayer for as you go

`docs/working/workbench-api-needs.md` already collects the workbench's needs. Add to it, in the same form, anything a step finds the form does not give: a per-field list the workbench has no way to build, a flag it needs on a value, a result it cannot anchor. Each request goes in as an issue with a short repro, and the workbench carries on; only a real blocker is fixed at once.
