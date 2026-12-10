# Shapes 2: the shapes tab, rebuilt on forms (plan, 2026-12-10)

Status: draft for the user's edits. Nothing here is built. Branches: StarLayer `shacl-ui-shapes2` (worktree `starlayer-shapes2`), graph-workbench `shapes2`.

## Why

The data tab now reads its fields, values, widgets, search choices and edit changes from `StarForm` (graph-workbench `starform-migration`, merged to main 2026-12-10). The shapes tab did not move: it has its own builder (`FormBuilder._shapes_tab_fields_for`) with rules the SHACL UI draft does not have (`wbm:notOnKind`, `wbm:notInForms`, IRI labels, paths and expressions written as text, constraint settings, a logic tree, "used by" panels), and its web code (`web/app.py`, about 250 graph or library touches in 2,363 lines) reads graphs directly. It has drifted from SHACL UI. Shapes 2 brings it back.

## The layers

1. **Front end (UI).** Draws what it is given and sends back edits. It sees only `StarForm` objects (and what they hold: `StarFormData`, fields, values, `FormValue`, `SearchResult`, `SaveResult`, `ValidationReport`). It never touches a graph, the processor or `sl`. Python objects, not JSON: nothing crosses a process boundary.
2. **App service layer (stays in the workbench).** What is specific to this application: the shapes graphs it edits and the form shapes for them, the scoring layers (baseline, `app.ttl`, user), the named-graph store and its write rule, the undo stack, the tree's kinds and sections. It builds `StarForm`s and hands them up.
3. **Generic service layer (moves to StarLayer later).** `StarForm`, and whatever is added to it. Built in the workbench first, kept apart from the app layer so it can move.

Decided (user, 2026-12-10): the app is Python, so no JSON between the layers. The shapes graphs of the application live in the app service layer, not in StarLayer. `shacl_shacl_ui` is what StarLayer ships to anyone building a SHACL editor; if the workbench wants to edit that file itself, that happens in the app layer. The tree must behave exactly as now. Every breach of the boundary is a conscious decision, and most likely a functional enhancement to `StarForm`.

## The tree

The tree reads graphs directly today (`TreeService`, about 20 direct reads). Its data is: roots by kind, the neighbours of a node in both directions grouped by predicate, labels, badges. A form can carry nearly all of it:

- roots by kind: a form on a class, with one inverse-type field per kind (tried 2026-12-10 with a `sh:NodeShape` focus node: all node shapes, each with its property shapes, in one `load_data`);
- outgoing links: the shape's fields, and `load_data(other_properties=True)` for the rest;
- incoming links: inverse-path fields for the predicates a shape names;
- labels and badges: value labels and the report attached to the form;
- lazy loading: `load_data` again for the node the user opens (decided fine).

Decided: page limits go (deal with them when they are a problem); counts without loading go.

## Gap register (to be agreed one by one)

| # | Gap | Where | Status |
|---|---|---|---|
| G1 | Incoming links under any predicate (SHACL paths have no wildcard, so a shape cannot say "everything that points here"). Example: `ex:invoice1 ex:billedTo ex:acme` is invisible to a form that names only `^ex:worksFor` and `^ex:parent`. | StarForm: an inbound counterpart of `other_properties` on `load_data` | Agreed as the one library gap; not built |
| G2 | Paged values | | Dropped |
| G3 | Counts without loading | | Dropped |
| G4 | Constraint settings (severity, message on a triple) | the reified annotation of a value | To audit: probably a new StarForm idea ("annotations on values"), or stays an app widget |
| G5 | Paths and node expressions shown as text and edited with a builder | widgets in the front end, declared with `shui:editor` in the app's shapes and app scoring | To audit |
| G6 | The logic tree (`sh:and`, `sh:or`, `sh:xone`, `sh:not`) | nested forms + a widget | To audit |
| G7 | Tables of members (`collection()`, `members()`) | `ValueTableViewer` multi widget | To audit |

## Phases

- **P0 Contract and audit.** Write the audit of the shapes tab: every feature sorted into (1) already a form feature, (2) possible with what StarLayer has now, (3) needs a new StarForm feature, (4) app-only. Agree each (3) and (4) with the user. Add an architecture test: the front end modules import nothing from `starlayer`, `_starlayer` or the graph code.
- **P1 App service object.** One object in the workbench (the "form service") that the UI asks for a `StarForm` for a node and role, applies an edit through `changes()`, runs undo and redo, and reports validation. Move the data tab onto it first: it is nearly there and it tests the contract.
- **P2 "Tree as forms" prototype.** Build the tree's root outline, and the neighbours of a node, from forms (plus G1). Compare with `TreeService` over the fixtures; the tree's behaviour must not change.
- **P3 Shapes 2, read only.** A second tab beside the old one. Built fresh on the contract, with the old tab as the reference and its CSS, templates and dialog widgets reused. Uses `shacl_shacl_ui` form shapes as shipped; anything they cannot say goes in the register.
- **P4 Shapes 2, editing.** Through `changes()`; the named-graph rule and undo stay in the app layer. Path, expression and prefix editors as front-end widgets named in the shapes.
- **P5 Replace panels** (logic, tables, used-by, constraint settings) one at a time, each either a form feature or a documented app widget.
- **P6 Retire the old shapes tab** and the helpers only it uses (`_chosen_widgets`, `widget_choices`, `resolve_widgets`, `_stored_values`, `_other_field`, `_shapes_tab_fields_for`).

## Rules for the work

- Targeted tests only; ask before a full run. Full workbench run with `--all` includes the browser tests (about 13 minutes).
- Confirm design changes before making them; commit as I go, no pushes of `main` without the user's word.
- A change to StarLayer is a conscious decision and listed in the gap register first.

## Open questions

1. Is the audit (P0) enough of a gate before P1, or should P1 start in parallel?
2. Where does the app service object live in the workbench (a new package `service/`), and does the data tab move before or after the audit is agreed?
3. G1: the inbound option goes on `load_data` (like `other_properties`), top form only first; nested forms later if the tree needs them.
