# Why each function of `starlayer.shacl` exists

*Written 2026-12-31 for the review of guide 05.04; kept as a record of why each public name is there. Not guide text.*

Each function or method is placed by its basis: a SHACL 1.2 draft defines it, StarLayer adds it on top of the drafts, or it exists only to support a SHACL-based editor and has no spec to point to. The spec names are the drafts; section numbers still need checking before they go into the guide.

"Used outside the workbench" was found by searching the StarLayer packages, the workbench source and SPARQLModel for the name, then reading each hit. Tests and guides are not counted as use. A word search can miss a call made through a variable.

## 1. Defined by the SHACL 1.2 drafts

| Function | Method | Reason it exists | Draft |
| --- | --- | --- | --- |
| `validate()` | yes | Checks data against shapes. | Core |
| `apply_shacl_rules()` | yes | Runs the shapes' rules and returns what they infer. | Inference Rules |
| `evaluate_expression()` | yes | Evaluates one node expression for a focus node. | Node Expressions |
| `evaluate()` | yes | Computes `sh:values` and `sh:defaultValue` for a node. | Node Expressions |
| `path_values()` | yes | The value nodes at the end of a property path, read from a graph under the processor's entailment, rules and imports as validation reads it. | Core, property paths |
| `infer_shacl_types()` | yes | The `rdf:type` of every SHACL construct whose type the graph does not state (shapes, rules, components, expressions), with the reasons for each. | Core, shape typing |
| `extract_shapes_graph()` | yes | One named `sh:ShapesGraph` as a graph of its own. | Profiling |
| `shapes_graph_members()` | yes | What belongs to a `sh:ShapesGraph`. | Profiling |
| `select_widgets()`, `explain_widgets()` | yes | Which widget a field gets, and why. | SHACL UI |
| `build_form()`, `StarForm` | yes | The form of a node shape. | SHACL UI |
| `node_label()`, `node_labels()` | yes | The Value Node Label chain, for a node with no form open. | SHACL UI |

## 2. StarLayer features built on the drafts

| Function | Method | Reason it exists | Used outside the workbench |
| --- | --- | --- | --- |
| `validate_each()` | yes | Validates each graph of a dataset on its own, with the shapes read once. | Guides and tests only. |
| `target_nodes()` | yes | Shows which nodes a shape targets, the nodes `validate()` checks. | The report classes in the library; the workbench also calls it. |
| `target_shapes()` | yes | The reverse: which shapes apply to a node. | Guides and tests only. The form's save check uses the engine's own version. |
| `extract_subgraph()` | yes | The part of the data one shape covers for a focus node (the Shape Fragments paper, not a draft). | The workbench; guides. |
| `close_shape()` | yes | The strict form a fragment is checked against. | `derive_shape()` uses it. |
| `derive_shape()` | no | A starting shape built from the data. Not part of SHACL. | Guides and tests only. |
| `meta_validate()` | yes | Checks a shacl graph, or a proposed edit, against SHACL's own shapes. The meta-shapes are the W3C's; checking an edit is StarLayer's. | Library checks of its own shapes; the workbench. |
| `referenced_shapes()` | yes | The shapes a shape refers to, so an extract can be self-contained (issue #19). | `derive_shape()`; the workbench. |
| `rule_dependencies()` | yes | What a shape's rules also need to be copied. | The workbench only. |
| `report_results()` | no | The results of a report as objects. | The library: `ValidationReport.results` is built from it. |
| `diff_reports()` | no | What changed between two validations. | The library's report module; guides and tests. |

## 3. Support for a SHACL-based graph editor

A SHACL-based editor shows a graph through forms made from shapes, and lets the user edit both the data and the shapes. The drafts say what a form is made of, but not what an editor must ask while the user works. It has to offer the values a field can take and check one before it is saved. It has to know how a field holds its value, to pick the right control. When the user edits the shapes themselves, it has to check each edit and show how much the check covered. It has to build node expressions, so it needs the names an expression may use. And it has to follow a field's path, so it can tell a path followed forwards from an inverse one. None of these has a spec to cite: they exist because an editor needs them.

| Function | Method | What an editor needs it for | Used outside the workbench |
| --- | --- | --- | --- |
| `candidate_values()` | yes | Offering a picker the values a property shape allows for its path. | Yes: `StarForm` and its search use it. |
| `validate_value()` | yes | Telling the user, before saving, whether the value they typed would be accepted for that field of that node. | Yes: a form field's `check()` and the search use it. |
| `NODE_EXPRESSION_FUNCTIONS`, `NODE_EXPRESSION_OPERATORS` | no | Filling the function and operator pickers of an expression editor with the names a node expression may use. Constants (tuples of IRIs), the same for every call. | Not found. The workbench calls both. |

## Decisions

- `NODE_EXPRESSION_FUNCTIONS` and `NODE_EXPRESSION_OPERATORS` stay public: an expression editor fills its pickers from them, and guide 05.04 lists them in its constants table.
- `node_label()`, `node_labels()`, `validate_each()`, `target_shapes()` and `derive_shape()` stay public as features, although only guides and tests call them. Guide 05.04 lists each.
- The editor functions (section 3) are a table of their own in guide 05.04, "Functions for editors".

Removed since this was written: `declared_conformance_profiles()` and the constant `DECLARED_CONFORMANCE_PROFILES` (the claims are the `dcterms:conformsTo` triples of `starontology.get_conformance_profiles()`), and the unused `data_graph=` of `StarShacl.check()`.
