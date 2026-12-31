# StarLayer User Guides

*Last reviewed: 2026-11-17*

This is the single master index for every guide notebook - every notebook's own "How to run this notebook" cell links back here, rather than repeating this list in-body (see [`STYLE_GUIDE.md`](STYLE_GUIDE.md)). Update this file when a guide is added, renamed, or reordered; no other file needs to change.

The guides use three kinds of Star component. Graph components (`StarGraph`, `StarDataset`) hold the data. Processor components (`StarQuery`, `StarRules`, `StarShacl`) hold what they run and the settings they run with. Configuration components (`StarEntailment`, `StarPrefixSet`, `StarLoader`) are the values the others hold as settings. A graph takes a processor component and a processor component takes a graph, in the five basic methods `query`, `update`, `apply_srl_rules`, `apply_shacl_rules` and `validate`.

**Reading order**: a reader new to the project starts at the top and works down; a reader who already knows the project jumps straight to the topic needed.

## The guides

1. **[Getting Started](01.01-getting-started.ipynb)** - install, first parse, first query, first validate.
   - **01.02 [Working with prefixes](01.02-working-with-prefixes.ipynb)** - `StarPrefixSet`: internal and shared prefix sets for graphs, datasets, queries and rule sets, the default prefix set, prefixed names, and how prefixes are read and written.
   - **01.03 [Using help()](01.03-using-help.ipynb)** - `StarGraph.help()`, `StarGraph.query.help()` and `starlayer.help_index()`: groups, guide links, runnable examples.
2. **[Graphs](02.01-graphs.ipynb)** - RDF 1.2 triple terms, reifiers, annotations and directional language strings, and the Turtle 1.2 syntax for them.
   - **02.02 [Working with datasets](02.02-working-with-datasets.ipynb)** - `StarDataset`, multiple named graphs in one store.
   - **02.03 [The Oxigraph-backed graph](02.03-oxigraph-backed-graph.ipynb)** - `StarGraph` / `StarDataset` hold a `pyoxigraph.Store`: any store method can be called through `.ox` on the graph or dataset (`StarGraph.ox.load(...)`), which is better than `.store` because the wrapper records writes (the caching warning); converting to and from rdflib.
   - **02.04 [Reading and building graph content](02.04-reading-and-building-graph-content.ipynb)** - terms and Python values (`literal`, `to_python`, `parse_term`), RDF lists, single values and walks, prefixes, and `StarGraph.profile()`.
   - **02.05 [Combining and comparing graphs](02.05-combining-and-comparing-graphs.ipynb)** - set operations, `diff` and `GraphDelta`, matching blank nodes (`align_blank_nodes`), skolemizing blank nodes, and `owl:imports` with a loader.
   - **02.06 [Graph inferencing](02.06-graph-inferencing-using-rdf-rdfs-and-owl-2-rl.ipynb)** - RDF, RDFS and OWL 2 RL reasoning with `StarGraph.infer()` via `owlrl` (and natively for RDF), the full, delta and in-place modes, which regime to use (a pointer to Appendix G), and supplying an ontology graph and imports to an inference with a `StarEntailment`.
   - **02.07 [OWL 2 DL reasoning](02.07-owl-2-dl-reasoning.ipynb)** - `StarGraph.infer(entailment=ENTAILMENT["OWL-Direct"])`, genuine DL reasoning via HermiT (default, needs a real JVM) or RustDL (pure Rust, no JVM, with its own tradeoffs).
   - **02.08 [OWL 2 Manchester Syntax](02.08-owl-2-manchester-syntax.ipynb)** - OWL 2 Manchester Syntax's English-readable notation for ontologies, via `StarGraph.parse()`/`StarGraph.serialize()` with `format="manchester"`.
3. **[SPARQL](03.01-sparql.ipynb)** - running a query or an update with a `StarQuery` (`StarQuery.query()`, `StarQuery.update()`), prefixes, `DESCRIBE`, writing results as JSON, XML, CSV, TSV or RDF (`Result.serialize`), SPARQL Update on a graph and on a dataset, and the rdflib-style and Oxigraph-style calls (`StarGraph.query()`, `StarGraph.ox.query()`).
   - **03.02 [SPARQL 1.2 in queries](03.02-sparql-1.2-in-queries.ipynb)** - triple functions (`TRIPLE`, `SUBJECT`, `isTRIPLE`), triple-term and annotation syntax in queries, language and direction functions, and the `VERSION` directive.
   - **03.03 [Extending StarQuery](03.03-extending-starquery.ipynb)** - every setting of a `StarQuery` (`prefixes`, `initBindings`, `base`, custom functions and aggregates, `entailment`), changing one by assignment or `copy()`, giving a graph to a call, reading and copying a query (`source`, `base`, `copy()`), updates, checking a query before it runs (`StarQuery.check()`), the rdflib-style and Oxigraph-style names for the same parameters, and the triples an answer depends on (`relevant_subgraph`).
   - **03.04 [SPARQL entailment](03.04-sparql-entailment.ipynb)** - a `StarQuery` run under an entailment regime (`ENTAILMENT.RDF`, `RDFS`, OWL RL, OWL-Direct), the kept copies of the entailed triples, giving a regime to a query, and a graph that holds its own entailment; the reasoning is in [02.06](02.06-graph-inferencing-using-rdf-rdfs-and-owl-2-rl.ipynb) and [02.07](02.07-owl-2-dl-reasoning.ipynb).
4. **[SRL (SPARQL Rules)](04.01-srl-sparql-rules.ipynb)** - a Datalog-style rules language independent of SHACL: a first rule, matching several patterns, rules that build on each other, `FILTER`, negation (`NOT`), computing values (`SET`), creating nodes, and asking a question of a rule set (`query()`).
   - **04.02 [SRL: how a rule set runs](04.02-srl-how-a-rule-set-runs.ipynb)** - the evaluation plan, run-once rules, cycles and rejected rule sets, validation errors and `StarRules.check()`, running a rule set again, `materialize()`, `DATA` blocks, `WHERE GROUND` and `NOT GROUND`, and `IMPORTS` with a loader.
   - **04.03 [SRL: more features](04.03-srl-more-features.ipynb)** - RDF 1.2 triple terms and annotations, property paths, grouping and aggregation, and combining SRL with entailment (`entailment=`) and SHACL (`shapes=`).
5. **[Validating with SHACL 1.2](05.01-validating-with-shacl-1.2.ipynb)** - the `StarShacl` processor, running a validation, reading the result (`ValidationReport`, its results, report graph, report text and JSON), validating a dataset (`validate_each`) and the other ways to call validation. Its headings are numbered 05.01.1, 05.01.2 and so on.
   - **05.02 [SHACL constraints](05.02-shacl-constraints.ipynb)** - the constraints that SHACL 1.2 adds or extends: RDF 1.2 terms and reifiers, direction-aware datatypes, `sh:singleLine`, `sh:someValue`, `sh:uniqueValuesFor`, constraints on lists, property path comparisons, lists of choices and `sh:rootClass`.
   - **05.03 [SHACL 1.2 targets, severity and values](05.03-shacl-1.2-targets-severity-values.ipynb)** - `sh:targetWhere` and `sh:shape`, the `sh:Debug` and `sh:Trace` severities, severity and message on one constraint, `sh:conformanceDisallows`, `sh:defaultValue` and `sh:values`.
   - **05.04 [The StarLayer SHACL engine](05.04-starlayer-shacl-engine.ipynb)** - the processor and the functions of `starlayer.shacl`: what is a method of `StarShacl` and what is only a function, how the processor is configured, which graphs the engine accepts, and the errors of the engine.
   - **05.14 [Managing shapes graphs](05.14-managing-shapes-graphs.ipynb)** - deriving a shape from data (`derive_shape()`) and bringing an existing shape up to date, checking a shapes graph (`meta_validate()`, custom checks with `meta_shapes_extra`, checking an edit before it is made), and the properties that describe a shape without validating it (`sh:name`, `sh:description`, `sh:intent`, `sh:unit`, `sh:order` and others).
   - **05.05 [SHACL shapes as classes](05.05-shacl-shapes-as-classes.ipynb)** - a shape that is also a class (`sh:ShapeClass`) targeting its instances, inheriting properties through the class hierarchy with `sh:closed sh:ByTypes`, and reading the hierarchy from the shapes graph (`subclass_of_in_shapes_graph`).
   - **05.06 [SHACL node expressions](05.06-shacl-1.2-node-expressions.ipynb)** - the `shnex:`/`sparql:` node-expression vocabulary, `sh:values`/`sh:expression`, custom functions.
   - **05.07 [SHACL and SPARQL](05.07-shacl-and-sparql.ipynb)** - `sh:sparql` constraints, result annotations, user-defined `sh:ConstraintComponent`, functions called from queries, and prefix declarations.
   - **05.08 [SHACL inference rules](05.08-shacl-inference-rules.ipynb)** - `sh:rule`/`sh:TripleRule`/`sh:SPARQLRule`, execution ordering, rule sets, provenance.
   - **05.09 [SHACL UI](05.09-shacl-ui.ipynb)** - `shui:` widgets: fixed `shui:editor`/`shui:viewer` choices via `StarShacl.select_widgets()`, then `shui:WidgetScore` scoring and accept matchers for properties that name no widget, `explain_widgets()` for why a widget was chosen, the per-shape cache for many nodes of one shape, and a generated HTML form shown in the notebook.
   - **05.10 [SHACL profiling](05.10-shacl-profiling.ipynb)** - `sh:ShapesGraph`/`sh:DataGraph`/`owl:imports` packaging conventions, making a set of shapes self-contained (`referenced_shapes`, `rule_dependencies`), `sh:conformsToShapesGraph` inference, profiling with SHACL, and StarLayer's own declared profiles.
   - **05.11 [SHACL subgraph extraction & hashing](05.11-shacl-shape-scoped-subgraph-extraction.ipynb)** - `StarShacl.extract_subgraph()`, `StarShacl.close_shape()`, and the hash-and-verify commitment pattern.
   - **05.12 [Building on SHACL](05.12-building-on-shacl.ipynb)** - what an application that edits or displays shapes asks of `starlayer.shacl`: `infer_shacl_types`, `shapes_graph_members`, `meta_validate`, `path_values`, `evaluate_expression` and the widget functions.
   - **05.13 [`StarShacl.evaluate()`](05.13-shacl-evaluate.ipynb)** - using a shape to select the nodes and values to present, and to compute values and defaults, for a report or a UI.
6. **[StarLayer Schemas and Ontologies](06.01-starlayer-schemas-and-ontologies.ipynb)** - the vocabularies StarLayer defines for representing an artifact's own internal structure as RDF, inspectable/editable/validatable like any other graph; plus the registry that bundles all of them (including SKOS and the SHACL meta-shapes).
   - **06.02 [SPARQL queries, updates and rules as RDF](06.02-sparql-queries-updates-and-rules-as-rdf.ipynb)** - encoding SPARQL queries, SPARQL Update requests and SRL rule sets as RDF syntax trees (`sqe:`), editing them as graphs, writing them back to text and running them, and validating them with SHACL.
   - **06.03 [OWL Manchester Syntax as RDF](06.03-owl-manchester-syntax-as-rdf.ipynb)** - encoding, editing, validating and rendering a Manchester Syntax document's own structure as an RDF graph, under the `manch:` ontology.
   - **06.04 [The SHACL library registry](06.04-shacl-library-registry.ipynb)** - loading the bundled ontologies and shapes by name, validating data against them, the StarLayer profiles that tie each shapes graph to its specification, and fetching each file directly from GitHub.
7. **Other**
   - **07.01 [Serialization formats](07.01-serialization-formats.ipynb)** - the RDF formats `StarGraph.parse()`/`StarGraph.serialize()` read and write, `format="flat"`, and the RDF 1.1 export and import.
   - **07.02 [Choosing where the data lives](07.02-where-the-data-lives.ipynb)** - an on-disk Oxigraph store, and reading a remote SPARQL endpoint from a query with `SERVICE`.
   - **07.03 [Canonical hashing and graph comparison](07.03-graph-comparison-and-canonical-hashing.ipynb)** - RDFC-1.0 canonicalization/hashing and graph isomorphism.

## Appendices

Standalone reference notebooks that don't fit the numbered guide sequence above - catalogs and collections of more advanced examples, rather than topic walkthroughs.

- **[Appendix A: Public Resources](appendix-a-public-resources.ipynb)** - every ontology/SHACL/profile file StarLayer bundles, and how to fetch each one directly from GitHub.
- **[Appendix B: Complex examples](appendix-b.ipynb)** - index of worked examples too large to keep inline in the guide they're drawn from.
  - **B1. [Named, shared parts in `sqe:` query trees](appendix-b1-named-shared-parts-in-sqe-syntax-trees.ipynb)** - giving a query part a real, named identity instead of a private `BNode`, so more than one query can share and jointly edit it.
  - **B2. [A complex DL reasoning example](appendix-b2-complex-dl-reasoning-example.ipynb)** - a 20-person employee/job constraint-satisfaction problem encoded as an OWL 2 DL ontology and solved via consistency-checking alone.
- **[Appendix C: OWL 2 Manchester Syntax reference](appendix-c-owl-2-manchester-syntax-reference.ipynb)** - every Manchester Syntax construct, what it means, and the RDF it produces.
- **[Appendix D: How StarLayer classifies errors](appendix-d-how-starlayer-classifies-errors.ipynb)** - the error classes and kinds in plain terms, how to catch them, what changed from the earlier release, and the open questions about the scheme.
- **[Appendix E: Objects as dicts, JSON and tables](appendix-e-objects-as-dicts-json-and-tables.ipynb)** - `to_dict()`, `to_json()` and `to_table()`: what each writes, their options, and which objects have them.
- **[Appendix F: owl:imports and StarLoader](appendix-f-owl-imports-and-starloader.ipynb)** - what `owl:imports` is and the risks of following it, `StarLoader` on its own, then for a graph, a shapes graph, a rule set and an entailment, what happens when an import cannot be supplied, the documents a loader keeps and when imports are reloaded, and the settings (`base`, `allow`, `timeout`, `max_bytes`, `max_depth`, `formats`). There is one loader and no way to supply a loading function.
- **[Appendix G: Entailment](appendix-g-entailment.ipynb)** - what entailment is, the regimes StarLayer supports, where each operation uses it, and the `StarEntailment` object: its settings (`regimes`, `ont_graph`, `engine`, `timeout`, `imports_loader`, `follow_imports`), kept copies, reuse across calls, and a graph that holds its own entailment and what reads it.
- **[Appendix H: SRL vs. SPARQL](appendix-h-srl-vs-sparql.ipynb)** - a rule compared with a `CONSTRUCT`, `SET` and `BIND`, and the parts of the `WHERE` clause that SRL changes or leaves out: property paths, `EXISTS`, `NOT`, functions, and `WHERE GROUND` / `NOT GROUND`.

## Related project documentation

The guides above are user-facing walkthroughs. For implementation detail, compatibility contracts, and spec-tracking:

- [`functionality-overview.generated.md`](../generated/functionality-overview.generated.md) - an inventory of what's currently covered, generated from the curated functionality graph - start here for "does StarLayer support X".
- [`api-overview.generated.md`](../generated/api-overview.generated.md) and [`api-reference.generated.md`](../generated/api-reference.generated.md) - the public API surface, name by name, generated from the code knowledge graph - start here for "what's the exact signature of X."
- [`../../docs/design/future_enhancements.md`](../../docs/design/future_enhancements.md) - open suggestions and known, deliberately-deferred gaps.
- [`../../docs/design/shacl/compatibility.md`](../../docs/design/shacl/compatibility.md) - the shacl subpackage's graph contract, version support, and backend compatibility matrix.
- [`../../docs/design/shacl/shacl12-gap-matrix.md`](../../docs/design/shacl/shacl12-gap-matrix.md) - SHACL 1.2 feature-by-feature status across all six W3C documents.
