# StarLayer in one page (draft, 2026-12-24)

A draft to check that we agree on the model. Your original is `docs/guides/simple explanation` and is unchanged. Items marked **pending** are decided and not yet built. How individual objects are configured, and what is unique to each, is left to the detailed guides.

StarLayer is built around three kinds of object: the Star graph objects, the Star processor objects, and the Star parameter objects. Six basic methods connect the first two, and they are symmetrical.

## 1. Star graph objects

`StarGraph` and `StarDataset` are the things you work on. Both are wrappers over one Oxigraph store.

| Object | What it is |
|---|---|
| `StarGraph` | One graph of the store (the default graph or a named one), so an application knows it holds exactly one graph. |
| `StarDataset` | The whole store: the default graph and every named graph. |

## 2. Star processor objects

A processor object is a configured call. Each holds what it runs and the settings it runs with. None holds a data graph: the graph is given to the call, and a call takes only the graph and what it runs on. To change a setting, assign the property or make `copy(**changes)`.

| Processor object | What it does |
|---|---|
| `StarQuery` | Holds a SPARQL query or update and runs it on a graph, returning a result. |
| `StarRuleSet` | Holds SPARQL Rules (SRL) and derives new triples from a graph by applying them. |
| `StarShaclProcessor` | Holds a shapes graph and uses it to validate graphs, apply SHACL rules, evaluate node expressions and build forms. |

## 3. Basic methods

There are six basic methods. Each exists on a graph object, taking a processor object, and on a processor object, taking the graph. A graph runs a processor object, and a processor object is applied to a graph, and the two read the same: the signatures are the same, except that one expects a processor object and the other a graph.

| Basic method | Graph first | Processor object first | State |
|---|---|---|---|
| query | `g.query(x)` | `sq.query(g)` | built; `x` is text or a `StarQuery` |
| update | `g.update(x)` | `sq.update(g)` | built; `x` is text or a `StarQuery` |
| apply SRL rules | `g.apply_srl_rules(x)` | `rules.apply_srl_rules(g)` | **pending**; `x` is a `StarRuleSet` or rule text |
| apply SHACL rules | `g.apply_shacl_rules(x)` | `processor.apply_shacl_rules(g)` | **pending**; `x` is a `StarShaclProcessor` or a shapes graph |
| validate | `g.validate(x)` | `processor.validate(g)` | **pending**; same `x` |
| evaluate | `g.evaluate(x)` | `processor.evaluate(g)` | **pending**; same `x`; the method itself is to be reviewed |

The names are the same on both sides: the rule set's and the processor's own method is renamed to match. A text, or a shapes graph, given where a processor object is expected is the same as the processor object made from it with its defaults. The processor objects have more methods than these six; they live on the processor object only.

## 4. Star parameter objects

A parameter object is a value that a graph object or a processor object holds as one of its settings. It is not itself a graph or a processor object, and has no graph-first form.

| Parameter object | What it does |
|---|---|
| `StarEntailment` | Says which entailment regimes (RDF, RDFS, OWL RL, OWL Direct) to apply, with an optional ontology graph and the reasoner's settings, and keeps the entailed copy. |
| `StarPrefixSet` | Holds the prefixes that read and write names, either the object's own or one shared with others. |
| `StarLoader` | Fetches the documents that `owl:imports` and `IMPORTS` name, from files or the web, within limits it enforces. |

## 5. What the objects have in common

All eight objects have these methods:

- **`help()`** describes the object and its methods, as text or as data.
- **`copy()`** makes a new object; on a processor object or a parameter object `copy(**changes)` changes settings on the way (**pending** for `StarLoader`).
- **`to_dict()`** gives the object as plain Python values (**pending** for `StarLoader` and the graph objects, where it is a description and never the triples).
- **`to_json()`** gives the same as JSON text (**pending** for the same two).
- **`repr`** names the object and its main settings.

The graph objects and the processor objects also have **`last_operation`** (**pending**): a record, as JSON, of the settings used by the last method call that ran something (the six basic methods and `infer`): the calling object, the target object and the settings in effect. Only the calling side records it. It is for debugging, so a global switch, off by default, turns it on; with the switch off `last_operation` is `None`.

Objects that own imports also have `refresh_imports()`: the graph objects, the rule set, the processor and the entailment.

## 6. Built and pending

| Built (committed, not pushed) | Pending |
|---|---|
| `g.query(x)` and `g.update(x)` take text or a `StarQuery` | `apply_srl_rules` and `apply_shacl_rules` on the graph and on the processor objects, `g.validate`, `g.evaluate` (made symmetrical first, then reviewed), `g.infer(E)` |
| No per-call settings on the three processor objects; the processor's options are its own, with `copy()` | The common-method additions above |
| No bound `data_graph` on the processor objects | A review of `evaluate`, after it is symmetrical |
| A graph's held entailment applies to every action on it | Guides re-staged for the final model |
