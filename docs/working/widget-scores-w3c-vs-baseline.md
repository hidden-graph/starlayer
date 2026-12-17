# Widget scores: the W3C's defaults against the baseline

Stage 1 of layering `shacl_ui_baseline` on the W3C widget scores. Nothing here changes a default. Sources: the vendored files in
`packages/starlayer/starlayer/starontology/_sources/vendor/widgets/` (upstream `w3c/data-shapes` gh-pages, `shacl12-ui/widgets`, commit
`8479565`, fetched 2026-12-16; see `VENDORED_FROM.md` there), the registered graph `shacl_ui_widgets` built from them, and
`packages/starlayer/starlayer/starontology/shacl/shacl-ui-baseline.ttl`. Every result below is a run of `select_widgets` on a small shapes
graph (one node shape, one property shape per row) with one focus node that has one value for each property.

## (a) What the W3C graph defines

26 widgets, each with the type its file gives it. The role of every one is also in the engine's built-in lists, so nothing depends on the catalog typing it.

- `shui:SingleEditor` (16): AutoCompleteEditor, BlankNodeEditor, BooleanEditor, DatePickerEditor, DateTimePickerEditor, DetailsEditor, EnumSelectEditor,
  InstancesSelectEditor, IRIEditor, NumberFieldEditor, RichTextEditor, SubClassEditor, TextAreaEditor, TextAreaWithLangEditor, TextFieldEditor, TextFieldWithLangEditor.
- `shui:SingleViewer` (9): BlankNodeViewer, DetailsViewer, HTMLViewer, HyperlinkViewer, ImageViewer, IRIViewer, LabelViewer, LangStringViewer, LiteralViewer.
- `shui:MultiViewer` (1): ValueTableViewer.

Also in the files: `score-shapes.ttl` (the shapes `shui:isString`, `shui:hasClassConstraint` ... that the scores name; they are the conditions) and
`score-validator.ttl` (shapes that check score and matcher nodes; the merged graph conforms to them).

## (b) Scores and conditions, in words

"value" is a condition on the value node in the data graph (`shui:dataGraphShape`); "shape" is a condition on the property shape (`shui:shapesGraphShape`).
The W3C files give most widgets a `shui:WidgetAcceptMatcher` too (22 of 26; ImageViewer, LangStringViewer, LiteralViewer and ValueTableViewer have none); the baseline has none, on purpose. The baseline column is its score and condition.

| widget | W3C scores | baseline |
|---|---|---|
| AutoCompleteEditor | matcher: value is an IRI. 10: shape has `sh:nodeKind sh:IRI` and `sh:class` | 4: shape has `shui:searchQuery` |
| BlankNodeEditor | matcher and 1: value is a blank node | none |
| BooleanEditor | matcher: value boolean. 20: value boolean; 10: shape datatype boolean | 2: shape datatype boolean |
| DatePickerEditor | the same, with `xsd:date` | 2 |
| DateTimePickerEditor | the same, with `xsd:dateTime` | 2 |
| DetailsEditor | matcher and 0: value is an IRI or blank node | none |
| EnumSelectEditor | matcher and 30: shape has `sh:in` | 3: shape has `sh:in` |
| InstancesSelectEditor | matcher: value IRI and shape has `sh:class`. 0: shape has `sh:class` | 3: shape has `sh:class` |
| IRIEditor | matcher: value IRI. 20: value IRI and shape (`sh:nodeKind sh:IRI`, no `sh:class`); 10: that shape condition alone; 0: value IRI | 3: `sh:nodeKind sh:IRI` and no `sh:class` |
| NumberFieldEditor | matcher: value numeric. 20: value numeric; 10: shape datatype one of 13 numeric datatypes (decimal, integer, double, float, short, byte, nonNegativeInteger, long, int, unsigned*) | 2: shape datatype integer, decimal, double or float |
| RichTextEditor | matcher: value `rdf:HTML`. 20: value `rdf:HTML`; 10: shape datatype `rdf:HTML` | none |
| SubClassEditor | matcher: value IRI. No score | none |
| TextAreaEditor | matcher: shape is not `sh:singleLine true`. 30: value string and `sh:singleLine false`; 20: value string; 5: shape datatype string; 0: `sh:singleLine false` | none |
| TextAreaWithLangEditor | matcher: not `sh:singleLine true`. 30: value lang string and `sh:singleLine false`; 20: value lang string; 5: datatype `rdf:langString` or `rdf:dirLangString`; 0: datatype string | none |
| TextFieldEditor | matcher: shape is not `sh:singleLine false`. 30: value string; 10: shape datatype string; 0: a datatype outside xsd/rdf; 0: `sh:nodeKind sh:Literal` | 1: no condition |
| TextFieldWithLangEditor | matcher: not `sh:singleLine false`. 30: value lang string; 10: datatype langString or dirLangString; 1: datatype string | 2: datatype langString or dirLangString |
| BlankNodeViewer | matcher and 1: value is a blank node | none |
| DetailsViewer | matcher and 0: value is an IRI or blank node | none |
| HTMLViewer | matcher: value `rdf:HTML` or string. 20: value `rdf:HTML` | none |
| HyperlinkViewer | matcher: value `xsd:anyURI` or string. 20: value `xsd:anyURI`; 0: value string | none |
| ImageViewer | no matcher. 20: value (IRI or literal) ends in an image extension (`.jpg`, `.png`, ... case-insensitive) | none |
| IRIViewer | matcher and 1: value is an IRI | none |
| LabelViewer | matcher: value IRI. 10: value IRI | 3: shape has `sh:class` or `sh:nodeKind sh:IRI` |
| LangStringViewer | no matcher. 20: value lang string | 2: shape datatype langString or dirLangString |
| LiteralViewer | no matcher. 1: value is a literal | 1: no condition |
| ValueTableViewer | no matcher, no score | none |

Differences in kind: (1) the W3C conditions are mostly on the value, with a shape condition as a weaker score of 10 or less; the baseline's are only on the shape.
(2) The W3C scale is 0 to 30, the baseline's 1 to 4. (3) A W3C widget carries a matcher that every layer shares, so TextFieldEditor and TextAreaEditor
exclude each other on `sh:singleLine` whatever scores are layered on them.
(4) No W3C score mentions `shui:searchQuery` (grep of the vendored files); the baseline's AutoCompleteEditor tier 4 is ours alone.

## (c) What each catalog picks

Properties of the run: the 14 asked for (string, langString, integer, decimal, boolean, date, dateTime, IRI, `sh:in`, `sh:class`, `sh:node`, `sh:nodeKind sh:BlankNode`,
`shui:searchQuery`, none) and six more that the W3C files score (dirLangString, `sh:rootClass`, `rdf:HTML`, `xsd:anyURI`, a value that ends in `.PNG`, `sh:singleLine false`).
Each cell is the widget for the property's value (the call with `focus_node` and `data_graph`); a widget in [ ] is the answer with no value (the call without them), the one a
form template shows, when it differs. Columns: the baseline alone; the W3C graph as shipped; the W3C graph with the engine reading every
`shui:shapesGraphShape` value (see the findings: the files give two values on three scores, the engine reads one; this column rewrites those into one `sh:and`);
the layered graph with the baseline's scores as they are (1 to 4, so under the W3C's); the layered graph with 100 added to each baseline score (so over the W3C's).

**Editor** (the name with its "Editor" suffix left off; the widget for the property's value; in [ ] the widget with no value, when it differs, `-` = none)

| property | ours alone | W3C as shipped | W3C, multi-values AND-ed | W3C(AND) + ours as they are | W3C(AND) + ours +100 |
|---|---|---|---|---|---|
| xsd:string | TextField | TextField [IRI] | TextField | TextField | TextField |
| rdf:langString | TextFieldWithLang | TextFieldWithLang [IRI] | TextFieldWithLang | TextFieldWithLang | TextFieldWithLang |
| rdf:dirLangString | TextFieldWithLang | TextFieldWithLang [IRI] | TextFieldWithLang | TextFieldWithLang | TextFieldWithLang |
| xsd:integer | NumberField | NumberField [IRI] | NumberField | NumberField | NumberField |
| xsd:decimal | NumberField | NumberField [IRI] | NumberField | NumberField | NumberField |
| xsd:boolean | Boolean | Boolean [IRI] | Boolean | Boolean | Boolean |
| xsd:date | DatePicker | DatePicker [IRI] | DatePicker | DatePicker | DatePicker |
| xsd:dateTime | DateTimePicker | DateTimePicker [IRI] | DateTimePicker | DateTimePicker | DateTimePicker |
| sh:nodeKind sh:IRI | IRI | IRI | IRI | IRI | IRI |
| sh:nodeKind sh:IRI, value `a.PNG` | IRI | IRI | IRI | IRI | IRI |
| sh:in list | EnumSelect | EnumSelect | EnumSelect | EnumSelect | EnumSelect |
| sh:class | InstancesSelect | AutoComplete | Details [InstancesSelect] | InstancesSelect | InstancesSelect |
| sh:rootClass | TextField | IRI | Details [-] | TextField | TextField |
| sh:node | TextField | BlankNode [IRI] | BlankNode [-] | BlankNode [TextField] | TextField |
| sh:nodeKind sh:BlankNode | TextField | BlankNode [IRI] | BlankNode [-] | BlankNode [TextField] | TextField |
| sh:nodeKind sh:IRI + shui:searchQuery | AutoComplete | IRI | IRI | IRI | AutoComplete |
| no constraints | TextField | TextField [IRI] | TextField [-] | TextField | TextField |
| rdf:HTML | TextField | RichText [IRI] | RichText | RichText | TextField |
| xsd:anyURI | TextField | - [IRI] | - | TextField | TextField |
| xsd:string + sh:singleLine false | TextField | TextArea | TextArea | TextArea | TextArea |

**Viewer** (the name with its "Viewer" suffix left off; the widget for the property's value; in [ ] the widget with no value, when it differs, `-` = none)

| property | ours alone | W3C as shipped | W3C, multi-values AND-ed | W3C(AND) + ours as they are | W3C(AND) + ours +100 |
|---|---|---|---|---|---|
| xsd:string | Literal | Literal [-] | Literal [-] | Literal | Literal |
| rdf:langString | LangString | LangString [-] | LangString [-] | LangString | LangString |
| rdf:dirLangString | LangString | LangString [-] | LangString [-] | LangString | LangString |
| xsd:integer | Literal | Literal [-] | Literal [-] | Literal | Literal |
| xsd:decimal | Literal | Literal [-] | Literal [-] | Literal | Literal |
| xsd:boolean | Literal | Literal [-] | Literal [-] | Literal | Literal |
| xsd:date | Literal | Literal [-] | Literal [-] | Literal | Literal |
| xsd:dateTime | Literal | Literal [-] | Literal [-] | Literal | Literal |
| sh:nodeKind sh:IRI | Label | Label [-] | Label [-] | Label | Label |
| sh:nodeKind sh:IRI, value `a.PNG` | Label | Image [-] | Image [-] | Image [Label] | Label |
| sh:in list | Literal | Literal [-] | Literal [-] | Literal | Literal |
| sh:class | Label | Label [-] | Label [-] | Label | Label |
| sh:rootClass | Literal | Label [-] | Label [-] | Label [Literal] | Literal |
| sh:node | Literal | BlankNode [-] | BlankNode [-] | BlankNode [Literal] | Literal |
| sh:nodeKind sh:BlankNode | Literal | BlankNode [-] | BlankNode [-] | BlankNode [Literal] | Literal |
| sh:nodeKind sh:IRI + shui:searchQuery | Label | Label [-] | Label [-] | Label | Label |
| no constraints | Literal | Literal [-] | Literal [-] | Literal | Literal |
| rdf:HTML | Literal | HTML [-] | HTML [-] | HTML [Literal] | Literal |
| xsd:anyURI | Literal | Hyperlink [-] | Hyperlink [-] | Hyperlink [Literal] | Literal |
| xsd:string + sh:singleLine false | Literal | Literal [-] | Literal [-] | Literal | Literal |

Where they differ, from the runs:

- Where both have a rule the editors agree: string, langString, dirLangString, integer, decimal, boolean, date, dateTime, IRI, `sh:in`.
- Only the W3C has an editor or viewer for: `rdf:HTML` (RichText, HTMLViewer), `sh:singleLine false` (TextArea), `xsd:anyURI` (HyperlinkViewer), an image URL (ImageViewer), a blank node or a nested `sh:node` (BlankNodeEditor, BlankNodeViewer, Details*), `sh:rootClass` value (LabelViewer).
- Only the baseline has: a default for a property that no W3C score matches with no value (no constraints, `xsd:anyURI`, `sh:rootClass`, `sh:node`, blank node: editor `-` in the W3C columns), a viewer with no value (every W3C viewer score has only a value condition, so the W3C graph alone gives `-` for every viewer in a template with no data), and AutoCompleteEditor for `shui:searchQuery`.
- `sh:class`: baseline InstancesSelectEditor. W3C, with a value, DetailsEditor (score 0 for any IRI value ties with InstancesSelectEditor's 0 and wins on widget IRI order; with no value InstancesSelectEditor). W3C's AutoCompleteEditor (10) needs `sh:nodeKind sh:IRI` as well, which the row does not state.
- Layered with the baseline's scores as they are: the W3C scores win wherever they have one and the baseline fills the gaps (anyuri, no constraints, rootClass, no-value viewers), but the baseline's AutoCompleteEditor (4) loses to IRIEditor (10 or 20) for `shui:searchQuery`.
- Layered with +100: the baseline wins everywhere it has a score, including its catch-alls (TextFieldEditor, LiteralViewer at 101), which hides RichText, Hyperlink, Image, HTMLViewer, BlankNode* and the value-conditioned scores. The W3C matchers still apply (TextArea still wins for `sh:singleLine false`).

## (d) W3C widgets the baseline never scores

Thirteen of 26: TextAreaEditor, TextAreaWithLangEditor, RichTextEditor, BlankNodeEditor, DetailsEditor, SubClassEditor, BlankNodeViewer, DetailsViewer, HTMLViewer,
HyperlinkViewer, ImageViewer, IRIViewer, ValueTableViewer. Of these, SubClassEditor and ValueTableViewer have no W3C score either: they are chosen only when a shape pins
them with `shui:editor` / `shui:viewer` (SubClassEditor has a matcher on IRI values; ValueTableViewer none). IRIViewer (1) never wins a score contest against LabelViewer (10).
Every widget the baseline scores (13) is in the W3C set.

## What the engine does with these files (findings, none fixed)

No call failed or raised; every W3C construct is read except:

1. **Several `shui:shapesGraphShape` values on one score are read as one.** `_shape_condition_holds` and `explain_widgets` take `next(objects(...))`. `shui:iriEditorScore20`, `shui:iriEditorScore10`
   and `shui:autoCompleteEditorScore10` each name two shapes; the engine checks one (for the IRI editor, `hasNoClassConstraint`, the one that holds for every property without `sh:class`).
   Effect with the W3C graph as shipped: IRIEditor (20) is the no-value editor for every property with no `sh:class`, including string, integer, boolean (column "W3C as shipped" in the editor table). Reading all values (the `sh:and` rewrite)
   gives the right answers. This must be fixed before the W3C scores are the base.
2. The same one-value reading applies to `shui:dataGraphShape`; no W3C node has more than one.
3. With no value a score that has only a value condition does not match (the engine, as its docstring says), and all viewer scores are of that kind: with no data the W3C viewers yield `-`.
4. A tie of scores is broken by widget IRI order, which makes the shape-only and the value answer differ for `sh:class` (DetailsEditor against InstancesSelectEditor, both 0).
5. `shui:SubClassEditor` and `shui:ValueTableViewer` are never selected from scores (none exist).
6. `sh:datatype` with a list (`shui:isLangString`) is read: a lang string and a direction lang string matched it, a plain string did not.

## (e) Recommendation for the layering

Build `shacl_ui_baseline` as the W3C graph plus a small file of ours, and read the W3C scores as written. In order:

1. **Engine first** (finding 1): read every `shui:shapesGraphShape` value (all must hold) and every `shui:dataGraphShape` value. Without it the W3C layer misleads (IRIEditor everywhere).
2. **Drop from ours what the W3C covers the same way**: tier 2 and 3 for number, boolean, date, dateTime, langString, `sh:in`, `sh:class`, `sh:nodeKind sh:IRI` (the runs agree on all of them), with the 13 numeric datatypes the W3C lists instead of our four.
3. **Keep from ours as the fallback layer, at scores below the W3C's** (the 1 to 4 as they are): the catch-alls TextFieldEditor and LiteralViewer (1), since the W3C has no rule for a property with no constraint, `xsd:anyURI` or `sh:rootClass`; and the shape-level viewers LabelViewer (class or IRI) and LangStringViewer (langString), because every W3C viewer needs a value and a form template without data would otherwise show no viewer.
4. **Keep AutoCompleteEditor for `shui:searchQuery`, with a score above 20** (the W3C's IRIEditor), since the W3C files have no search rule; at 4 it loses.
5. **Do not raise the baseline as a whole**: the +100 run hides the W3C's RichText, Hyperlink, Image, HTMLViewer, BlankNode and Details widgets. An application that wants a preference adds its own scores above 30, as the baseline file already says.
6. Decide separately: DetailsEditor / DetailsViewer score 0 for every IRI or blank node (they tie with InstancesSelectEditor and win on name). If a stable `sh:class` default is wanted, give InstancesSelectEditor a score above 0 in our file.

## Stage 2 result

Decided 2026-12-16 and built on branch `feat-widgets2`. Three layers: (1) the W3C widgets and scores (`shacl_ui_widgets`), always in the catalog; (2) `shacl_ui_baseline`, rebuilt so that it defines no widget and only changes scores of W3C widgets; (3) an application's layers. `scoring_graph` is one graph or a list/tuple of graphs; `widget_selection._catalog` merges `shacl_ui_widgets` first, then the graphs in the order given, into the one graph the scoring reads. With none given the group is `[shacl_ui_baseline]`. An empty graph or group means no extra layers (the W3C scores still apply). A score or matcher with several `shui:shapesGraphShape` / `shui:dataGraphShape` values needs all of them to hold. A tie falls to widget IRI order (kept).

The rebuilt baseline keeps: TextFieldEditor and LiteralViewer at 1, LangStringViewer at 2 and LabelViewer at 3 (shape level, for a template with no value), InstancesSelectEditor at 5 for `sh:class` (the W3C's 0 would lose to the text field with no value), AutoCompleteEditor at 25 for `shui:searchQuery` (above the W3C's IRIEditor 20). It drops number, boolean, date, dateTime, langString editors, `sh:in`, `sh:nodeKind sh:IRI` and the old tier-3 IRIEditor.

Before (main, old default) and after (branch, new default), the same 20 properties, `select_widgets` with the default catalog; each cell is "no value / one value". Changed rows are marked `*`.

| property | editor before | editor after | viewer before | viewer after |
|---|---|---|---|---|
| xsd:string | TextField | TextField | Literal | Literal |
| rdf:langString | TextFieldWithLang | TextFieldWithLang | LangString | LangString |
| rdf:dirLangString | TextFieldWithLang | TextFieldWithLang | LangString | LangString |
| xsd:integer | NumberField | NumberField | Literal | Literal |
| xsd:decimal | NumberField | NumberField | Literal | Literal |
| xsd:boolean | Boolean | Boolean | Literal | Literal |
| xsd:date | DatePicker | DatePicker | Literal | Literal |
| xsd:dateTime | DateTimePicker | DateTimePicker | Literal | Literal |
| nodeKind IRI | IRI | IRI | Label | Label |
| nodeKind IRI, value a.PNG * | IRI | IRI | Label | Label/Image |
| sh:in | EnumSelect | EnumSelect | Literal | Literal |
| sh:class | InstancesSelect | InstancesSelect | Label | Label |
| sh:rootClass * | TextField | TextField | Literal | Literal/Label |
| sh:node * | TextField | TextField/BlankNode | Literal | Literal/BlankNode |
| nodeKind BlankNode * | TextField | TextField/BlankNode | Literal | Literal/BlankNode |
| nodeKind IRI + searchQuery | AutoComplete | AutoComplete | Label | Label |
| no constraints | TextField | TextField | Literal | Literal |
| rdf:HTML * | TextField | RichText | Literal | Literal/HTML |
| xsd:anyURI * | TextField | TextField | Literal | Literal/Hyperlink |
| string + singleLine false * | TextField | TextArea | Literal | Literal |

Why each pick changed (all are the W3C's rules now applying; none is worse than before):
- `.PNG` value, viewer: ImageViewer (W3C 20, value ends in an image extension) instead of LabelViewer.
- `sh:rootClass`, viewer with a value: LabelViewer (W3C 10 for an IRI value); with no value the baseline's LiteralViewer.
- `sh:node` and `sh:nodeKind sh:BlankNode` with a blank-node value: BlankNodeEditor / BlankNodeViewer (W3C 1; ties with the baseline's 1 and wins on IRI order); with no value the text field / literal viewer, as before.
- `rdf:HTML`: RichTextEditor and HTMLViewer (W3C), instead of text field and literal viewer.
- `xsd:anyURI` viewer with a value: HyperlinkViewer (W3C 20); editor stays the text field (no W3C editor rule).
- `sh:singleLine false` editor: TextAreaEditor (W3C 30 / 0 and its accept matcher).
- Unchanged: string, langString, dirLangString, numbers, boolean, date, dateTime, IRI, `sh:in`, `sh:class` (InstancesSelect), `shui:searchQuery` (AutoComplete), no constraints.
- Not in the table: a property with `sh:class` and `sh:nodeKind sh:IRI` now gets AutoCompleteEditor (W3C 10) instead of InstancesSelectEditor.

Findings that are not baseline matters:
- The W3C accept matchers are shared by every layer: EnumSelectEditor needs `sh:in` on the property shape and InstancesSelectEditor needs `sh:class`. The `shacl_shacl_ui_scores` layer scores them (40) for `sh:severity` (now IRIEditor, was EnumSelectEditor) and for `sh:class`, `sh:datatype`, `sh:ignoredProperties` (now TextFieldEditor, were InstancesSelectEditor). A fix belongs in that layer (give those shapes the constraint the matcher reads, or pick a widget with no such matcher); reported, not changed.
- `per="shape"`: every W3C score reads the value, so every choice needs data and `resolve()` asks more conditions per node than before.
- Timing (30 string/integer/date/boolean properties, median of 15): `build_form` 44 ms on main, 60 ms here; `select_widgets` with a caller's layer 25 ms, 72 ms. The merge itself is cached (0 ms for the default and for an unchanged group); the rest is scoring the W3C's ~100 scores.

## Scores for editing SHACL itself

Measured 2026-12-16 with `select_widgets` on every property shape field of every `sh:NodeShape` form of `shacl_shacl_ui` (the shapes graph is `shacl_shacl_ui` plus `shacl_shacl`), editor and viewer, with the catalog the workbench builds: the baseline plus `shacl_shacl_ui_scores`. Old = main before stage 2 (`b6ff54f1`), the two layers combined into one graph as the workbench did; new = this branch, `scoring_graph=[shacl_ui_baseline, shacl_shacl_ui_scores]`. 310 editor fields and as many viewer fields: no viewer pick changed.

Because the W3C accept matchers apply to every layer, 14 editor picks first got worse (EnumSelectEditor needs `sh:in` on the field, InstancesSelectEditor needs `sh:class`, HyperlinkViewer takes only `xsd:anyURI` or string literals): `sh:severity` (any IRI is a severity, so no closed `sh:in`), `sh:class`, `sh:rootClass`, `sh:datatype` (a class or datatype need not be declared) and `sh:ignoredProperties` (a list, not an IRI). 2 of them (`sh:group`, which has `sh:class sh:PropertyGroup` on its form field) were fixed by adding `sh:group` to the layer's InstancesSelectEditor list (40). Decision (maintainer, 2026-12-16): a W3C widget whose accept matcher rejects a field is the wrong widget for it, and the forms are not made stricter. The editor layer (`shacl_shacl_ui_scores`, layer 3, so it may define widgets; the W3C and baseline layers never do) therefore defines four CUSTOM editors in `stsh:`, each typed `shui:SingleEditor` with an `rdfs:comment`, scored 40 under a shape on the field's `sh:path`, with no accept matcher (the Accept Function accepts a widget that has none, so they are accepted on exactly the fields their scores name):

| widget | field(s) | what an application must implement | W3C pick when not implemented |
|---|---|---|---|
| `stsh:SeverityEditor` | `sh:severity` | suggests `sh:Info`, `sh:Warning`, `sh:Violation`; accepts any IRI | IRIEditor |
| `stsh:ClassPickerEditor` | `sh:class`, `sh:rootClass` | picks a class from those known (shapes graph, data graph, the SHACL vocabulary, other classes declared in the graphs); accepts any IRI | IRIEditor |
| `stsh:DatatypePickerEditor` | `sh:datatype` | picks an XSD, `rdf:` or declared datatype; accepts any IRI | IRIEditor |
| `stsh:PropertyListEditor` | `sh:ignoredProperties` | edits an RDF list of property IRIs | TextFieldEditor |

The scores for those widgets of the W3C that used to serve these fields are removed from the layer (EnumSelectEditor stays for `sh:nodeKind`, InstancesSelectEditor for `sh:filterShape` and `sh:group`). `implemented=`: the default `EVERY_WIDGET` means every widget of the catalog, so the default picks the custom widgets; an application that does not implement them passes `implemented=` without them and selection falls back to the W3C pick in the last column (checked for all 12 form fields). The workbench has no widget of these names: it edits the same fields with its own `wbm:` descriptors (`EditSeverity`, `EditClasses`, `EditDatatype`, `EditIgnoredProperties`, widgets `wbm:Select` and `wbm:PickOrName`), outside the `shui:` widget catalog.

Re-measured, all 310 editor fields, old against new: 12 picks changed (`sh:severity` x3, `sh:class` x3, `sh:rootClass` x2, `sh:datatype` x3, `sh:ignoredProperties` x1), each the old pick replaced by the custom widget that does the same job (EnumSelectEditor or InstancesSelectEditor to the custom one): same intent; none worse; every other pick, `sh:group` included, equals the old one. Pinned by `tests/shacl/integration/test_shacl_shacl_ui_picks.py` (implemented and not-implemented variants).

### The workbench's own scores (read only, `graph-workbench/src/graph_workbench/scoring/app.ttl`, `metashapes/scores.ttl`)

The workbench passes ONE graph (its layers combined by `combine()`, which only drops the entries of a widget a higher workbench layer rescores; the W3C scores are added inside `select_widgets` and `combine()` cannot drop them) and `with_catch_all` adds TextFieldEditor at 1 only when none is left. `metashapes/scores.ttl` is the SHACL-for-SHACL layer's own: IRIEditor at 40 for `sh:path`, `sh:property`, `rdfs:member`, `owl:imports` (an IRIEditor or a text field accepts those; unaffected). Measured on a shape with an IRI-only property, a string with `sh:maxLength 300`, a string with `sh:maxLength 50`, with and without a value:

- `HyperlinkViewer` at 6 (the `wba:IRIOnly` shape: `sh:nodeKind sh:IRI`, no `sh:class`; app.ttl) loses to the W3C LabelViewer 10 for an IRI value, and raising it does not help: the W3C accept matcher of HyperlinkViewer takes only an `xsd:anyURI` or string literal, so a score of 40 still picks LabelViewer for an IRI node. For an `xsd:anyURI` literal the W3C's own HyperlinkViewer 20 already wins. To keep "a bare link for an IRI without a class", score `shui:IRIViewer` (accepts an IRI value, a known widget of the workbench) at 40 (anything above 10) under the same shape, instead of `shui:HyperlinkViewer` at 6. Measured: IRIViewer for the IRI-only property, with and without a value.
- `TextAreaEditor` at 5 (the `wba:LongText` shape: `sh:maxLength` at least 200) loses to the W3C TextFieldEditor 30 for a string value (and 10 for `sh:datatype xsd:string`). Raise it to 40 (anything above 30): measured TextAreaEditor with and without a value for the 300-long string, TextFieldEditor for the 50-long one.
- Everything else of the workbench's: the baseline layer it loads (`generic_scoring()`) is the library's `shacl_ui_baseline`, which now only adjusts W3C scores; `combine()` drops the baseline's entries of a widget the app rescores, so the workbench's HyperlinkViewer / TextAreaEditor replace nothing of the baseline's (it has none for them).
