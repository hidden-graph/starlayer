# SHACL UI: topics for discussion with the SHACL development team

Draft for review and collaboration. Every topic has three parts:

- **Background:** what the draft says.
- **Questions:** what we would ask the group.
- **Suggestion:** what we would propose as the answer.

Part A asks the group to clarify the draft. Part B proposes additions. Quotations come from the SHACL 1.2 User Interfaces draft (late November to 1 December 2026), the Node Expressions draft and SHACL Core. Some were read through a tool that summarises, so every quotation should be checked against the current text before anything is filed. Items marked “to check” are a best reading and may be wrong.

## Part A. Clarifying the draft

### A1. Can the number of values in the data influence the widget?

**Background.** A matcher’s `shui:shapesGraphShape` is validated against the shape node, so it can choose a widget from the number of values allowed (for example `sh:maxCount`) for a path. However, a UI application may want to choose a widget based on the number of actual values present in the graph. `shui:dataGraphShape` is “validated against the focus node in the data graph”, but in widget selection that focus node is the value node, so it cannot count the other values of the property. The draft’s use of “focus node” here may be ambiguous.

Multi Viewers (`shui:MultiViewer`, and `shui:MultiEditor` for editors) “take more complete control over how multiple values of a property at a focus node are rendered”. A shape says how many values a property may have, not how many it has. So a shape cannot say “use a Multi Viewer if there are several values and a Single Viewer if there is one”. It has to name the Multi Viewer from the values allowed, and that widget then decides how to present one value or many.

**Questions.**

- Is there benefit to allowing widget selection be based on the number of values in the data or other conditions on the node being edited, not only on the value?

**Suggestion.** Consider allowing matching and/or acceptance to consider the number of values of a given path from the focus node. This is likely most relevant to viewer widgets and would introduce data shape tests on the node being edited (the subject), not only on the value.

### A2. Labels of groups and node shapes

**Background.** Label resolution is defined for property labels and for value node labels. Label resolution is not defined for property group labels and a node shape title. Without label resolution rules, label resolution is left to the discretion of each renderer. A group’s label is also used to break ties when ordering groups, so the choice can change the order of property groups on a form as well.

**Questions.**

- Which label resolution rules should apply to property groups and to node shapes?

**Suggestion.** Resolve a group’s and a node shape’s label using the same rules as a property label: using `shui:labelPreference` when set; otherwise `sh:name`, then `rdfs:label`.

### A3. Choosing among labels in the same language

**Background.** The label steps say to “select the best matching value using language resolution”, but language resolution only ranks languages. Two labels in the same language, or two untagged labels, are a tie that the draft gives no rule for, so a renderer may show different labels on each run.

The draft’s only tie-break rule is for ordering form members: when two share an sh:order, compare their resolved labels, then their IRIs (a SHOULD). That rule itself relies on labels being resolved the same way each time.

**Questions.**

- When several values share the chosen language, which one should be chosen?

**Suggestion.** Make the choice deterministic in the same spirit as the ordering tie-break: among values in the same language, take the first in lexicographic order, as the ordering tie-break does.

### A4. `sh:in` as a node expression

**Background.** SHACL Core says each value of `sh:in` is a SHACL list. The Node Expressions draft does not list `sh:in` among the predicates that take a node expression function (`sh:targetNode`, `sh:values`, `sh:defaultValue`, `sh:deactivated`).

sh:in would allow node expression functions under the optional Dynamic SHACL, where “any parameter of a constraint can be computed using a node expression”, and list-valued parameters “such as `sh:class`, `sh:datatype`, and `sh:in`” are included.

SHACL UI describes the EnumSelectEditor as “based on the `sh:in` list, in that order”, which implies a SHACL list, while the Search Query section describes "a property shape's permissible value nodes can also be computed dynamically using a select expression (sh:select) inside sh:in … as described in Dynamic SHACL."

**Questions.**

- Is it expected that the conformance criteria (pending) will outline that SHACL UI requires the SHACL renderer to support node expression functions?
- If so, does SHACL UI expect a renderer to support node expression functions for `sh:in`, or only where Dynamic SHACL is supported?

**Suggestion.** Consider whether sh:in should be added to the base set of predicates in the Node Expressions draft.

## Part B. Other Suggestions

### B1. A standard description of a computed form

Assuming that the SHACL UI Application and SHACL Renderer are separate system components, there will be a need to share information through an interface. There may be a benefit to defining the data structure of the form a SHACL Renderer produces, perhaps in a graph structure.

This would make it explicit as to what information a SHACL Renderer should produce. It could also create a standards-based way for data providers (e.g. SPARQL endpoints) to provide both data and a ready-made form description to consuming applications.

### B2. `$this` in `shui:searchQuery`

Consider requiring `$this` in `shui:searchQuery`. A search query currently supports `$searchTerm` and `$language` inside a SPARQL query. It may be helpful to include `$this` as a way to refer to the focus node as well. The draft already allows implementations to “substitute additional implementation-specific variables in the same way”, so a renderer may offer `$this` today, but it is not required.

`$this` lets one query use both the focus node being edited and the typed text. A Dynamic SHACL `sh:in` (where supported) can use the focus node but does not use the typed text to limit the results.

This may have a greater impact on remote endpoints. When the related information lives at a remote endpoint, the search query has to name the node to ask for it.

## Parked

Open in the group already, or likely to follow from other items; we watch these before raising them.

### P1. Several property shapes with one path

**Background.** All property shapes with the same path are combined as one field (one Property UI Component). But it chooses widgets per shape: a Score Function sees one shape, and `shui:editor` and `shui:viewer` sit on one shape. So when two shapes share a path, such as a father and a mother as qualified value shapes on `ex:parent`, it is unclear how the field gets its widget. An editor’s note raises the same question.

**Status.** Parked. The editor’s note shows the group already has this open, so we will watch how it evolves before raising it.

**Questions.**

1. Does the field get one widget, or one per shape?
2. Are scores tested against each shape, or against all of them together?
3. If two shapes pin different widgets, which one wins?

**Suggestion.** One field per focus node and path. Score each shape on its own and rank all the candidates together. If several shapes pin a widget, the first by `sh:order` (then IRI) wins, and the others are reported.

### P2. Conflicting attributes across property shapes with one path

**Background.** The draft combines the shapes of one path into one component and presents their alerts together. It does not say how labels, descriptions, order, group, counts or suggested values from two shapes combine; an editor’s note still asks for this aggregation behaviour to be described.

**Status.** Parked. Open issue [#1119](https://github.com/w3c/data-shapes/issues/1119) already asks to clarify what happens when several shapes on one path set labels, restrictions or cardinality, so we will watch how it evolves before raising it.

**Questions.**

1. Which shape’s label, description, order, group and suggested values does a field take when several have one, and in what order?
2. How do counts combine?

**Suggestion.** “The first shape that has one, in `sh:order` and then IRI order”, with counts combined as the strictest (the largest minimum, the smallest maximum). Alerts keep adding up, as they do now.

### P3. What are the candidates of a field?

**Background.** An editor’s note asks for a pattern for select widgets covering `sh:in`, class-based instance selection, SKOS concepts, node expressions and query services. The draft defines `sh:in` and `shui:searchQuery` as sources and says dynamic class lookups are rendered by the AutoCompleteEditor, whose example lets the user type “Nig” and get “Niger” and “Nigeria”. It does not define how a class gives candidates, how typed text matches, the order, paging or limits.

**Status.** Parked. These are mostly implementation questions; they may follow from B1 once a form description is defined.

**Questions.**

1. Should the draft define candidates this way, with an order and paging?
2. May a renderer refuse a list over a size it sets, and say so to the application?
3. May a renderer wait for a pause in typing, and require a minimum text length, before it runs a query that reads a remote endpoint? (The Security section already says queries “may be evaluated on every keystroke”.)

**Suggestion.** Define the candidates of a field as the nodes that would satisfy the shape’s value constraints (not the count constraints), with `sh:in` and `sh:class` shortening the search and `shui:searchQuery` as the override. Define a fixed order and a way to page, allow a size ceiling, and say that a renderer may debounce typing and require a minimum length for remote queries.

### P4. What does “SHACL Renderer” cover?

**Background.** The UI draft, in its Rendering Concepts section (subsection SHACL Renderer), defines a SHACL Renderer as software that “processes SHACL shapes and data and dynamically generates a user-interface”.

This definition covers both deciding what to show (widgets, labels, alerts, order) and drawing the user interface (e.g. an HTML page that translates widgets into UI controls).

**Status.** Parked. PRs [#1118](https://github.com/w3c/data-shapes/pull/1118) and [#1133](https://github.com/w3c/data-shapes/pull/1133) and issue [#1177](https://github.com/w3c/data-shapes/issues/1177) are reworking these concepts and names (SHACL UI Application, SHACL Renderer); we will watch how they settle before raising it.

**Questions.**

- Is the term “SHACL Renderer” intended to cover both deciding and drawing?

**Suggestion.** Consider whether it may be helpful to draw a distinction between the “SHACL UI Application” and the “SHACL Renderer”, noting that one product may serve both purposes.

## Closed

Settled by the current draft; kept for reference.

### C1. When is the application told about widgets that were not implemented?

**Background.** The Scoring System introduction says an implementation “MUST NOT select or offer a widget that it does not implement”, and that when an unimplemented widget matches, or none matches, it “MUST report this to the application”; how the report is handled is left to the application.

**Status.** Closed. The draft now requires the report, and the discussion in [#1178](https://github.com/w3c/data-shapes/issues/1178) supports flagging that widgets were skipped and giving the list on request. Nothing to raise.

**Questions.**

- This implies that each time a widget is not selected the unimplemented widget be reported. Is that the expectation? This could lead to repetitive reporting of unimplemented widgets on every widget selection.

**Suggestion.**

- Each report should indicate when a widget was not selected because it was not implemented and the renderer should provide the list of unimplemented widgets on request.
