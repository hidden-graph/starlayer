# Imports and ontologies: one design (2026-12-20)

Status: decided with the maintainer in conversation on 2026-12-20; supersedes the behaviour of #223, #224 and #225 where they differ. Build in three stages (below). Nothing in this note is built until its stage is merged.

## Why

An ontology that is given to a graph, or named by `owl:imports`, has to mean one thing for every action (query, SPARQL rules, SHACL rules, `evaluate`, forms, validation). Before this design the same ontology was visible to a SPARQL rule and invisible to a SHACL rule, and `ignore_imports`, `imports_loader` and an entailment setting overlapped in ways that nobody could state in one sentence.

## What the specifications say (checked 2026-12-20)

- OWL 2 Syntax 3.4: an import gives access to the entities, expressions and axioms of another ontology; the axiom closure of an ontology is the union of the axioms of its import closure, with anonymous individuals standardized apart. How an IRI is resolved to a document, and what happens when it cannot be, is left to the implementation.
- SPARQL 1.2 Entailment Regimes 8.1.1: under OWL Direct Semantics the imported axioms are taken into account; the `owl:imports` statement is non-logical.
- SHACL 1.0 and 1.2 Core: processors should extend the shapes graph with its `owl:imports` closure. In the data graph (6.2, non-normative note): "owl:imports in the data graph is not enacted ... pass all of them to the SHACL processor, do not rely on owl:imports links", and "the data graph is expected to include all the ontology axioms related to the data".
- SRL (SPARQL 1.2 RL) and SHACL 1.2 Inference Rules: one base graph, an inference graph of the new triples, and an evaluation graph (base plus inferred). Neither mentions ontologies or entailment regimes. SRL `IMPORTS` imports rule sets, not data.
- pySHACL 0.40.1: `ont_graph` mixes only the RDFS and OWL axioms of the ontology into the data graph (a full mix is opt-in and crashed on this version). `do_owl_imports` (off by default) follows imports of the shapes graph and of the ont_graph through its own importer (files, `file:` URLs, web addresses, depth limit, cycle guard); the data graph is always loaded with imports off.

## The design

### Three kinds of base graph

| Part | Setting | Loader | Default |
|---|---|---|---|
| Data graph (`StarGraph`, `StarDataset`) | `follow_imports` | the graph's `imports_loader` | `False` |
| Ontology (`StarEntailment(ont_graph=...)`, a `StarGraph`) | `StarEntailment.follow_imports` | `StarEntailment.imports_loader` | `True` |
| Shapes graph (`StarShaclProcessor`) | `StarShaclProcessor.follow_imports` | the processor's loader | `True` |
| Rule set `IMPORTS` (`StarRuleSet`) | `StarRuleSet.follow_imports` | the rule set's loader | `True` |

The loaders are separate and never fall back to each other. `ignore_imports` is retired everywhere (no alias): "ignore" is `follow_imports=False`.

### Layer 1: the data graph

- With `follow_imports=True` the graph keeps a cached, imports-resolved version of itself (data plus the transitive imports closure). Nothing outside the graph can switch it off; to turn imports off, change the graph's setting.
- The graph itself is unchanged: `len(g)`, iteration and `serialize()` show only its own triples. The resolved copy is internal and every action that reads the graph uses it.
- It is built lazily on first use. An import that cannot be loaded raises `ExecutionError` kind `"import"` listing the unresolved IRIs; a missing loader is the same error.
- A write to the graph makes the copy stale and the next use rebuilds the merged copy. The fetched import documents are kept: they are fetched again only when the set of imported IRIs changes or on `refresh_imports()`.
- The closure is transitive; a document is fetched once; cycles end. Built-in ontologies (`sh:`, SHACL UI, SHACL-SHACL, SKOS) count as satisfied without a loader.
- Blank nodes of each imported document are standardized apart from the data's and from each other (OWL 2 Syntax 3.4) when the documents are merged.
- Datasets: the dataset owns the cache (it belongs to the store, so a write to any graph invalidates it). A query on the dataset reads the resolved copy: the union (or the default graph when `default_union=False`) plus the imports, placed in the default graph of the copy. A query on a named graph `ds.graph(g)` reads that graph's triples plus the imports declared in that graph only, through the same cache; the imported triples sit in the default graph of its copy, so a `GRAPH ex:g { ... }` pattern does not show them. A graph made by `ds.graph()` starts with the dataset's `follow_imports`.
- `infer()` and `apply_rules()` take the resolved copy as the base graph and never return imported triples (they only return triples not in the base).
- A plain `query()` on a graph with `follow_imports=True` reads the resolved copy; no regime is needed. A graph with `follow_imports=False` reads no imports and raises no import error, with or without a regime.
- The cache holds a copy of the store plus the imports for as long as it is kept; `clear()` frees it.

### Layer 2: the entailment and the ontology

- The entailment uses the data graph's resolved copy if one exists. It adds nothing else about the data graph's imports.
- `ont_graph` is a `StarGraph` only (no path or IRI). It is merged in full into the base graph for every action, validation included, so a triple that only the ontology holds can satisfy a constraint and ontology nodes can be targeted (SHACL 6.2: the data graph is expected to include the ontology axioms). `infer()` and `apply_rules()` never return the ontology.
- The ontology's imports are followed when `StarEntailment.follow_imports` is true (default), with `StarEntailment.imports_loader`. The ontology graph's own `follow_imports` and loader are ignored: the entailment's two settings govern it.
- `StarEntailment.follow_imports` has no effect on the data graph.
- The kept copy follows changes to the data, the ont_graph and the imports, as today (`cache`, `clear()`, per-graph retention, four copies per store).

### Layer 3: shapes graph and rule sets

`StarShaclProcessor(follow_imports=True)` follows the `owl:imports` of the shapes graph (SHACL asks for it); `StarRuleSet(follow_imports=True)` follows its `IMPORTS`. Each has its own loader.

### The built-in loader

`StarLoader(allow=None, timeout=30, max_bytes=50 MiB, base=None, formats=None, max_depth=10)` (built in stage 3) follows pySHACL's importer for one document at a time: it reads `file:` URLs, local paths and `http`/`https` addresses (any other scheme is refused), and the resolver does the closure, the cycle guard and the single fetch. The resolver owns the closure, so the loader only holds `max_depth` (default 10, `None` = no limit) and the object that follows the imports enforces it (added 2026-12-21). Decided 2026-12-21 with the maintainer: there is ONE loader, `StarLoader`, and no way to give StarLayer a loading function (a `fetch=` was built and removed the same day): an `imports_loader` is a `StarLoader` or `None`, anything else is a `TypeError`; an application that wants its own loading logic loads the documents itself and hands them over. `max_depth` (default 10) is held by the loader and enforced by the shared resolver, never in the owner code; the data graph hands the resolver its kept documents. `StarLoader` has no headers or authentication (pySHACL's importer has fixed Accept headers only); the guide says so. `base` maps IRI prefixes to folders; `allow` is an optional allow-list of address prefixes (and folders for files); a 404 or a missing file returns `None`, any other failure raises. It is never implicit: it is set as an `imports_loader`, and following imports with no loader set is an error. With `allow=None` it fetches any address the process can reach, as pySHACL does.

## Staged build

1. **Stage 1, the data graph layer.** `follow_imports` and the resolved copy on `StarGraph` and `StarDataset` (lazy build, kept documents, `refresh_imports()`, blank-node standardizing, dataset and named-graph behaviour, the plain-query path, `infer()`). The data graph's imports are no longer loaded for the reasoner when `follow_imports` is false. `StarEntailment.follow_imports` stops affecting the data graph.
2. **Stage 2, the ontology and the other imports.** `StarEntailment.follow_imports` governs the ontology's imports (default `True`) with `StarEntailment.imports_loader`; `follow_imports` on `StarShaclProcessor` and `StarRuleSet`; retire `ignore_imports` everywhere (including the W3C SHACL harness).
3. **Stage 3, the default loader** `StarLoader`, and Appendix F.

Guides follow each stage (Appendix F and G, 02.05, 02.06, 03.04, 04.02, 05.01, 05.04 and others that mention `ignore_imports`).

## Open items

- Whether `refresh_imports()` is a method on the graph only or also on a processor and a rule set.
- Whether the validation report should record `follow_imports` for the data graph (today it records `slopt:followImports` when in effect).
- The OWL 2 RDF-Based Semantics text on imports was not read.
