# SHACL 1.2 UI Specification - Questions and Issues to Report

*Last reviewed: 2026-12-08*

Questions and issues found while implementing the SHACL 1.2 UI draft (https://github.com/w3c/data-shapes, `shacl12-ui/`; this repo follows the draft of 30 November 2026). Nothing here has been filed. Each entry's `##` / `###` structure can be pasted into a GitHub issue against `w3c/data-shapes` with minimal editing (title = the `##` heading; body = `### Description` through the end).

## Status Summary

| # | Topic | Reporting upstream? |
| --- | --- | --- |
| 1 | Does the "report this to the application" requirement apply to every selection, or only when the application asks? | **Yes** (not yet filed) |
| 2 | How are the scores and pins of several property shapes with one path combined into one property UI component? | **Yes** (not yet filed) |
| 3 | Can widget selection depend on how many values a property has in the data graph, and not only on how many it may have? | **Yes** (not yet filed) |
| 4 | Are the members of `shui:labelPreference` property IRIs or property paths? | **Yes** (not yet filed) |
| 5 | How is the label of a property group (and of a node shape) resolved? | **Yes** (not yet filed) |
| 6 | Which literal is shown when none matches the language preference, and what is the default language list outside a browser? | **Yes** (not yet filed) |
| 7 | Should the draft define a standard RDF description of a form, so that a SHACL UI tool can serve a renderer the way a SPARQL endpoint serves results? | **Yes**, as a proposal for discussion (not yet filed) |
| 8 | Can the draft name the part of a SHACL Renderer that draws, so that an engine that decides what to show can be separate from the code that draws it? | **Yes**, as a proposal for discussion (not yet filed) |
| 9 | Should the draft define the candidates of a field as the nodes that could be added as a value (those that satisfy the shape's value constraints), with `shui:searchQuery` as the override, and define paging? | **Yes**, as a proposal for the select pattern in the editor's note (not yet filed) |
| 10 | Should a `shui:searchQuery` be able to refer to the focus node of the form, as `$this`? | **Yes**, as a proposal for discussion (not yet filed) |
| 11 | Should a `shui:searchQuery` be able to return its own labels for the nodes it finds? | **Yes**, as a proposal for discussion (not yet filed) |
| 12 | Does SHACL UI expect `sh:in` to take a node expression (`sh:select`) everywhere, or only on engines that support the optional Dynamic SHACL? Should node expressions in `sh:in` be part of Core? | **Yes**, as a proposal for discussion (not yet filed) |

## Issue 1 - Is the application told about unimplemented or missing widgets on every selection, or only when it asks? (found 2026-12-02)

### Description

The Scoring System introduction says:

> An implementation MUST NOT select or offer a widget that it does not implement. When a widget that the implementation does not implement matches, or when no widget matches, the implementation MUST report this to the application. How these reports are handled or presented is left to the application.

The text leaves open when the report is made:

1. **On every selection.** Each time the implementation selects a widget, it also tells the application which matching widgets it skipped because it does not implement them, and whether no widget matched.
2. **Only on request.** The implementation can report these on demand, through a separate call the application makes when it wants to know why a widget was not offered. An implementation that offers such a call (a trace or an explanation) would then comply without reporting anything unless asked.

The StarLayer implementation returns the list of matching unimplemented widgets with every selection (reading 1), so the application always has it. It is a small list and costs nothing when every widget is implemented. It would help implementers to know whether reading 2 also complies.

### Questions

1. Does the requirement apply to every selection, or is a report that is available when the application asks sufficient?
2. What counts as a match for the report? An implementation can read it as a widget whose score conditions hold, before the Accept Function is run (the widget may later be refused by its `shui:WidgetAcceptMatcher`), or as a widget that would have been selected had it been implemented. The text says "matches" without saying which.
3. Does a pinned widget (`shui:editor` / `shui:viewer`) that is not implemented fall under the same requirement? A pinned widget is accepted by the Accept Function rather than scored, so it is not clear that it "matches".

### Suggested clarification

Say whether the report is made with each selection or on request, and name the step at which a widget counts as matching (Matcher Function, Accept Function, or selection).

## Issue 2 - How are the scores and pins of property shapes that share a path combined? (found 2026-12-02)

### Description

The Terminology section defines a Property UI Component as "a combination of constraints across multiple property shapes that share the same focus node and property path", and the Alerts section presents the alerts of two property shapes with the same path in one property UI component. Widget selection, however, is defined with a shape node: the Score Function takes "a focus node and a shape node" (the property shape), and `shui:editor` / `shui:viewer` are properties of one property shape.

When two property shapes of one node shape have the same `sh:path`, the draft does not say:

1. **Scores.** Whether a score's `shui:shapesGraphShape` is validated against each property shape on its own (so a condition that needs two constraints, one on each shape, matches neither), or against a combination of the shapes (a union of their constraints), and how the candidates of the shapes are ranked together.
2. **Pins.** What happens when the shapes pin different widgets, for example `ex:MailA shui:editor shui:TextAreaEditor` and `ex:MailB shui:editor shui:IRIEditor`.
3. **Qualified value shapes.** Several shapes on one path are the usual way to write `sh:qualifiedValueShape` constraints for different values (a father and a mother on `ex:parent`); an editor's note asks how they would work, and does not say whether they are one field or two.

### Current StarLayer behaviour

The shapes of one path are one field. Each shape is scored on its own and the candidates of all of them are pooled and ranked by score; the first pin (in `sh:order`, then IRI order) is the pin and the others are dropped (the explanation of a selection shows them).

### Questions

1. Is a field one property UI component (one path), with one widget for each value?
2. Are the score conditions evaluated against each property shape or against their combination?
3. Which pin wins when several are given, and should the others be reported?

## Issue 3 - Can widget selection depend on how many values a property has in the data graph? (found 2026-12-02)

### Description

A `shui:WidgetMatcher` can test the shapes graph, through `shui:shapesGraphShape` (validated against the shape node), and the data graph, through `shui:dataGraphShape` (validated against the focus node). A shape can say how many values a property may have (`sh:maxCount`, `sh:minCount`), so a score can prefer a multi-value widget (`shui:MultiEditor`, "editors that take control of all values of a property at a focus node") for a property that allows several values.

Selection is defined for a value node. The data condition is checked against one value, so a condition cannot see how many values the focus node has for the property. It is therefore not expressible that a property whose shape allows many values should get a single-value widget when the data has one value and a multi-value widget when it has several, or that a table viewer should be preferred only when there is more than one value.

An implementation can report the fact (StarLayer returns `multi`, True when the focus node has more than one value for the path, with the result), but the draft gives an application no rule for what to do with it when it changes the widget: whether the implementation should select a different widget, or whether the application has to.

### Questions

1. Is the number of values of a property in the data graph meant to influence widget selection, in addition to the number the shapes allow?
2. If so, which part of the scoring system carries it: a condition on the property's values as a set (the focus node being the subject), or a property of the selection result?
3. If not, is the choice between a single and a multi widget made from the shapes graph alone, with the application handling the case of one value shown in a multi widget?

## Issue 4 - Are the members of shui:labelPreference property IRIs or property paths? (found 2026-12-05)

### Description

Global Configuration says `shui:labelPreference` takes an ordered SHACL list of "SHACL Property Paths". Label Property Resolution, in Label and Language Resolution, speaks of "the preferred property IRIs listed in" `shui:labelPreference`, and the defaults are given as properties (`sh:name` for property labels, `rdfs:label` for value node labels).

The two readings differ. A property path can be a sequence (`skosxl:prefLabel/skosxl:literalForm`), an alternative (`skos:prefLabel|rdfs:label`) or an inverse. The steps of Label Resolution then need to say what is looked up for a path (the values at the end of the path from the property shape, the predicate or the value node), and, for an alternative, which member has priority when two give a value, since the list order no longer settles it.

### Current StarLayer behaviour

The members are read as IRIs. A member that is not an IRI is ignored, and the form says so in its notes.

### Questions

1. Are the members IRIs, or paths?
2. If paths, what does each step of Label Resolution evaluate for a path, and which value wins when an alternative path gives several?

## Issue 5 - How is the label of a property group or a node shape resolved? (found 2026-12-05)

### Description

Label Resolution is defined for two contexts, property labels (the field or column heading of a property UI component) and value node labels. It does not define the label of a `sh:PropertyGroup` or of a node shape. The Grouping, Ordering, and Layout Hints section gives groups an `rdfs:label` in its example, and breaks ties between members "by their resolved label", but a group's label is neither of the two contexts, and the default label property differs between them (`sh:name` for property labels, `rdfs:label` for value node labels). SHACL Core allows `sh:name` on a property group.

Examples also put `rdfs:label` on node shapes as a title; the draft has no rule for what title a form gets.

### Current StarLayer behaviour

A group and a node shape are labelled from the shapes graph with the label properties of `shui:labelPreference`, else `sh:name` then `rdfs:label`, in the language chosen by Language Resolution, and else the local name of an IRI.

### Questions

1. Which label properties and which context apply to a property group and to a node shape?
2. Is the label of a group, used for tie-breaking, the same label the renderer shows?

## Issue 6 - Which literal is shown when none matches the language preference? (found 2026-12-05)

### Description

Language Resolution takes an ordered list from the application (`shui:languagePreference` or a language selector) and, when none is configured, "SHOULD" use the browser's languages. If no literal matches, an implementation "MAY" fall back to a literal in another language or one with no language tag.

Two things are left open. An implementation that is not a browser has no default list. And when it falls back to another language, which literal is chosen is not said, so one form can show names in different languages for different fields, or the same form can differ between implementations or runs.

### Current StarLayer behaviour

The list is the application's, else the configuration's, with `en` and then the untagged literal added at the end when they are not in it. When no literal matches, the literal with the smallest language tag is used, so the same language is shown wherever this happens.

### Questions

1. Should the draft give a default language list for an implementation that is not a browser?
2. When no literal matches, should an implementation use the untagged literal first, and then a defined choice among the tagged ones, so that the result does not depend on the order of the graph?

## Issue 7 - Should the draft define a standard RDF description of a form? (proposal, 2026-12-07)

### Description

The draft defines how a SHACL Renderer computes a form: the node UI component, its property UI components, labels, alerts, widgets and order. It does not define the result as something one tool can hand to another. A SHACL Renderer is software that "dynamically generates a user-interface", and what lies between the computation and the screen (state management, widget management, the interface to the data layer) is left to the implementation. Issue #1083 argues the draft should give building blocks and not a single rendering algorithm.

A SPARQL endpoint is the comparison. The protocol and the result formats are standard, so one client can read any endpoint and decide how to show the results. For SHACL UI, an application that wants to use a SHACL UI tool (a server, a library) and draw the form itself has no standard format to read. It needs its own translation for each tool.

A form is already described in terms of RDF concepts the draft defines (node UI component, property UI component, alert, widget, property role, `shui:Configuration`). A graph that describes a computed form, with a JSON-LD context to give the JSON serialization, would let a SHACL UI tool return "the information you need to render how you see fit", and leave the drawing to the renderer. This does not constrain how a renderer draws.

### What the vocabulary would have to cover

- The fields of a form and the values of a field, each with its order.
- The results of the draft's own rules: the label chosen for a form, field, group and value (Label Resolution), and the widget chosen for each value (the Scoring System).
- A value that is itself a form (a nested form).
- Alerts, on a field and on a value, with their severity.
- The candidates for a field, if they are to be part of the description.
- The configuration the form was built with (language and label preferences).

### Current StarLayer behaviour

StarLayer returns a form as a JSON template and JSON data, designed by StarLayer. The names are not defined by the draft. The aim is that each JSON name maps to one term of an RDF description, so that a future standard would need a small change to the output.

### Questions

1. Does the task force want a standard description of a computed form (a form graph), or is the form deliberately left inside the renderer?
2. If so, should it be an RDF vocabulary with a JSON-LD context, so that a SPARQL query, an RDF store and a JSON client can all read it?
3. Is the description an output of a renderer (resolved labels, chosen widgets), an input (a configuration), or both?
4. Does this sit in the UI specification, or in a separate note about interchange?

## Issue 8 - Can the draft separate the part of a SHACL Renderer that decides what to show from the part that draws it? (proposal, 2026-12-07)

### Description

A SHACL Renderer is defined (section 3.1) as software that processes shapes and data and generates a user interface. The draft gives the same software every job: selecting widgets, resolving labels, anchoring validation results, evaluating `shui:searchQuery` ("a SHACL Renderer that supports `shui:searchQuery` MUST evaluate the query"), and drawing the widgets. "Implementation" is used for the same software: "an implementation MUST NOT select or offer a widget that it does not implement".

These are two kinds of work that need different things. Deciding what to show needs the shapes graph, the data graph, the scoring graph and a SPARQL engine. Drawing needs a widget library and a screen, and none of the graphs. Putting them in one definition means that a web front end, which cannot query an RDF store, is not a SHACL Renderer by itself, and an engine that computes everything but draws nothing is not one either. The two halves cannot both claim conformance for what they do.

### Current StarLayer behaviour

StarLayer is the engine side. It builds a form (fields, labels, chosen widgets, alerts, candidates) and evaluates search queries on request. A separate front end implements the widgets and draws the form. It understands the form object that StarLayer returns, and nothing else. Together they meet the draft's requirements for a SHACL Renderer, but the draft has no words for the two parts.

### Questions

1. Should the draft name the two parts, for example an engine (decides what to show) and a front end (implements widgets and draws), and say which requirements fall on which?
2. Which of the draft's MUSTs are meant for the part that draws (respecting read-only state, presenting messages) and which for the part that decides (not selecting an unimplemented widget, evaluating `shui:searchQuery`)?
3. Related to Issue 7: if a standard description of a computed form exists, it is the interface between the two parts.

## Issue 9 - Should the candidates of a field be defined as the nodes that could be added as a value? (proposal, 2026-12-08)

### Description

An editor's note in the draft asks for "a pattern for select widgets" that covers "common sources for option lists: `sh:in`, class-based instance selection, SKOS concepts, node expressions, and implementation-provided query services". The draft defines two sources: `sh:in` (a list, or a select expression) and `shui:searchQuery` (a live query). The note says "dynamic lookups of class instances are rendered by the AutoCompleteEditor", but nothing says how a class gives candidates, or what the candidates are for a property shape with `sh:class` and no query.

The sources can be read as one rule. The candidates of a field are the nodes that could be added as one of its values: a node qualifies when, with the triple (focus node, path, node) added, the property shape's constraints on a value still hold (`sh:class`, `sh:datatype`, `sh:nodeKind`, `sh:node`, `sh:in`, `sh:pattern` and the rest). Constraints on the number of values (`sh:minCount`, `sh:maxCount`) belong to the field and are not part of the test. `sh:in`, `sh:class` and `sh:node` then only shorten the search for nodes to test: the members of `sh:in`, the instances of the class, the targets of the node shape. A search narrows the set to the nodes whose labels contain the text. `shui:searchQuery` stays the override for what the rule cannot reach: nodes held outside the data graph, matching better than a label search, and a set narrower than everything valid.

### What the draft leaves open

1. Whether a property shape with `sh:class` and no `sh:in` or `shui:searchQuery` offers anything, and whether the AutoCompleteEditor is then selected.
2. Whether the candidates of a field are the nodes that satisfy the shape's value constraints, and which constraints count (those on a value, not those on the number of values).
3. How a node expression in `sh:in` is searched. The draft says it "cannot be parameterized with a user's live search input", so the renderer has to narrow the result itself.
4. Whether the results of a long list have a defined order and a way to page. Paging needs a fixed order, so that a page starts where the last one ended, and a way to say that another page follows.
5. Whether a result may be kept for a short time so that the pages of one search come from one result, or the query is evaluated again for each page.
6. Whether a renderer may refuse a list that is too long to be useful. A property shape with only a `sh:sparql` constraint, or a class with a very large number of instances, has no cheap way to produce candidates, and testing each node is too slow.

### Current StarLayer behaviour

The set is derived as above. With a `shui:searchQuery`, StarLayer runs it and tests each returned node against the field's constraints. Without one, it takes the starting list, keeps the nodes whose label contains the text, and tests them. The results are sorted by label and then IRI. `search()` takes `offset` and `limit`, and returns `more`, true when another page follows. The checked results are kept for a time that grows with the length of the list, and the application can ask for a fresh result. The work is in two groups. The starting list, the quick tests that look at a node alone (`sh:nodeKind`, `sh:datatype`, `sh:pattern`) and the search text come first. The result is then counted against `max_candidates` (default 10,000) and, if there are more, returned empty with `too_many` set. Only a list that fits goes on to the slow tests (`sh:node`, `sh:sparql`). A `shui:searchQuery` is read like a class's instances, up to `max_candidates` plus one rows.

### Questions

1. Should the select pattern define the candidates of a field as the nodes that could be added as a value, with `shui:searchQuery` as the override?
2. Should the draft define an order and a paging mechanism for long lists, or leave both to the implementation?
3. Should the draft say what narrows a node-expression set by search text, so that renderers show the same candidates?
4. Should the draft allow a renderer to refuse a candidate list over a size it sets, and how should it say so to the application?
5. The security section says search queries "may be evaluated on every keystroke". Should the draft say that a renderer may wait for a pause in typing and may require a minimum text length before it evaluates a query that reads a remote endpoint?

## Issue 10 - Should a shui:searchQuery be able to refer to the focus node? (proposal, 2026-12-08)

### Description

Section 11.1 gives a `shui:searchQuery` two variables: `$searchTerm` and `$language`. It does not give it the focus node. In SHACL-SPARQL constraints (`sh:sparql`) `$this` is bound to the focus node, but a search query is not a constraint, so that binding does not carry over.

Without the focus node a query can depend only on the search text. It cannot offer the reviewers from the same department as this employee, the parts that fit this product, the tasks in this node's project, or leave out values the node already has. A renderer could rewrite the query text to put the node in, but that is fragile and is the kind of behaviour the draft should define.

A property shape can apply to many focus nodes, and the node being edited may not exist yet, so the draft would also have to say what `$this` is then.

### What the draft leaves open

1. Whether a `shui:searchQuery` may use `$this`, and what it is bound to (the focus node of the form, or of the nested form when the field is in one).
2. What happens when there is no focus node yet: unbound, or the query is not run.
3. Whether results that depend on the focus node may be reused for another node (they should not be).

### Current StarLayer behaviour

`$this` is bound to the focus node of the form, or to the focus node of the nested form when `search()` is given `nested_node`. This is StarLayer's addition and is marked so in the guide. With no focus node `$this` is left unbound. The kept results are dropped when another node is loaded.

### Questions

1. Should the draft add `$this` to the variables of a `shui:searchQuery`?
2. Should it say what `$this` is for a node that does not exist yet?

## Issue 11 - Should a shui:searchQuery be able to return its own labels? (proposal, 2026-12-08)

### Description

A `shui:searchQuery` returns the nodes to offer: the first projected variable is the node or literal. The draft does not say whether a query may return more than that, such as a label for each node. Without it the renderer has to look each label up itself, using the label preference of the form, after the query has run.

A query can often return a better label than that lookup finds: a label made from several properties ("Smith, Jane (Sales)"), a label from a store that is not the data graph, or a label from a remote endpoint that the renderer cannot read except through the query. For a literal the question does not arise, as the literal is its own label.

On the other side, a label from the query would bypass the form's label preference and its languages, so two renderers could show different labels for the same node.

### What the draft leaves open

1. Whether a second projected variable (for example `?label`) is read as the label of the node.
2. If it is, whether it replaces the renderer's own label lookup, or is only used when the lookup finds nothing.
3. How a label from a query meets the language preference: whether the query is expected to return the language wanted, or the renderer filters it.
4. Whether the search text is matched against the label the query returns, or against the labels the renderer would have found.

### Current StarLayer behaviour

Not built. The planned behaviour reads only the first projected variable and resolves labels by the form's label preference and languages.

### Questions

1. Should a `shui:searchQuery` be allowed to project a label for each node it returns?
2. If so, should it replace the renderer's label lookup or only fill a gap, and how do languages apply?

## Issue 12 - Is `sh:in` as a node expression part of SHACL UI, of Dynamic SHACL, or of Core? (proposal, 2026-12-09)

### Description

The drafts speak about `sh:in` in three different ways:

- **SHACL 1.2 Core** says each value of `sh:in` is a SHACL list.
- **SHACL 1.2 Node Expressions**, section 8 "Dynamic SHACL", lets any constraint parameter be a node expression, evaluated at the focus node, and names parameters that take lists. Support for Dynamic SHACL is optional (its Conformance section). Its example is `sh:in [ shnex:pathValues ( ex:country ex:stateCode ) ]`.
- **SHACL UI** treats `sh:in` as a list where it describes the EnumSelectEditor (accept: "the property has a `sh:in` constraint", rendering: "based on the `sh:in` list, in that order"), but in the Search Query section it describes choices "computed dynamically using a select expression (`sh:select`) inside `sh:in`", with an example `sh:in [ sh:select """...""" ]`. A renderer is to evaluate `shui:searchQuery` instead of the `sh:in` select expression while the user is searching, and to fall back to the `sh:in` select expression when the search query fails. Shape authors SHOULD express the permitted values with `sh:in` and a select expression that queries the same endpoint. The editor's note on patterns for select widgets lists node expressions and dynamic SHACL as ideas under discussion.

So the UI draft relies on a form of `sh:in` that Core does not allow and that the Node Expressions draft makes optional, and it does not say what a renderer does without that support.

### What the drafts leave open

1. Whether a SHACL UI renderer may assume `sh:in` can be an expression, or only a renderer on an engine with Dynamic SHACL.
2. What a renderer does with an expression-valued `sh:in` when its engine has no Dynamic SHACL: treat it as no constraint, refuse the shape, or show no choices.
3. What the EnumSelectEditor offers for an expression: its accept matcher and rendering speak of the list. The members depend on the focus node, so a blank form (no focus node) cannot list them.
4. Whether expression-valued parameters belong in Core, at least for `sh:in`, or whether the UI draft should say "when Dynamic SHACL is supported".

### Current StarLayer behaviour

StarLayer evaluates `sh:in` as a node expression at the focus node in validation and in candidate lists (GitHub issue #216). The UI draft's own `sh:in [ sh:select ... ]` example validates, and `StarForm.search()` returns the nodes it names. A list keeps working as before. `StarForm.choices` is `None` for an expression, so no drop-down list is built from it (the choices of a field are the members of a list only).

### Questions

1. Should SHACL UI say that an expression in `sh:in` needs Dynamic SHACL, so that a renderer on another engine knows what it may assume?
2. Should the draft say what the EnumSelectEditor does for an `sh:in` that is an expression, including on a form with no focus node?
3. Should Node Expressions or Core 1.2 include `sh:in` as an expression-valued parameter in the base conformance, since the UI draft and its examples already use it?
