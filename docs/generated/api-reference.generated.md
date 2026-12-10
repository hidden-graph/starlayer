# StarLayer API Reference (generated)

Generated directly from `tools/kg/codekg/codekg.trig` - every PublicAccess entity's own full signature and docstring, nothing hand-curated. See [api-overview.generated.md](api-overview.generated.md) for the headline-only index this expands on.

## `starlayer`

[Back to overview](api-overview.generated.md#starlayer)

<a id="entity-starlayer-graph-core-StarLayerDataset"></a>
### `StarLayerDataset`  _(class)_

The whole store. ``default_union`` (default True) makes ``triples`` / ``len`` / ``iter`` / SPARQL's default graph the
union of all graphs, as the engine's graph view does; False restricts them to the default graph (rdflib's ``Dataset``).

**Source:** [starlayer.graph.core.StarLayerDataset](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1214-L1439)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-add_graph"></a>
### `StarLayerDataset.add_graph`  _(method)_

```python
def add_graph(self, identifier: Any) -> StarLayerDataset
```

Create an empty named graph, so it is listed before it holds a triple. Oxigraph's own form: ``ox.add_graph(name)``.

**Parameters:**

- `identifier: Any`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.add_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1304-L1308)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-annotations"></a>
### `StarLayerDataset.annotations`  _(method)_

```python
def annotations(self, tt: Any=None) -> StarLayerDataset
```

A dataset of the annotation triples ``(reifier, predicate, value)`` of every reifier of ``tt`` (of any triple term, with none), per graph.

**Parameters:**

- `tt: Any = None`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.annotations](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1373-L1375)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-clear"></a>
### `StarLayerDataset.clear`  _(method)_

```python
def clear(self) -> StarLayerDataset
```

Remove every quad and every named graph.

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.clear](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1398-L1402)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-clear_graph"></a>
### `StarLayerDataset.clear_graph`  _(method)_

```python
def clear_graph(self, identifier: Any=None) -> StarLayerDataset
```

Remove the triples of one graph (the default graph when ``identifier`` is None) and keep the graph; ``remove_graph`` drops it. Oxigraph's own form: ``ox.clear_graph(name)``.

**Parameters:**

- `identifier: Any = None`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.clear_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1310-L1314)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-copy"></a>
### `StarLayerDataset.copy`  _(method)_

```python
def copy(self) -> StarLayerDataset
```

An independent in-memory copy of this dataset, including empty named graphs, prefixes and ``default_union``.

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1421-L1429)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-default_graph"></a>
### `StarLayerDataset.default_graph`  _(method)_

```python
def default_graph(self) -> StarLayerGraph
```

The dataset's default graph as a ``StarLayerGraph`` (re-made on each access; it shares this dataset's ``prefixes``).

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerDataset.default_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1338-L1340)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-default_union"></a>
### `StarLayerDataset.default_union`  _(method)_

```python
def default_union(self) -> bool
```

Whether the default graph is the union of all graphs.

**Returns:** `bool`

**Source:** [starlayer.graph.core.StarLayerDataset.default_union](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1261-L1263)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-from_rdflib"></a>
### `StarLayerDataset.from_rdflib`  _(method)_

```python
def from_rdflib(cls, dataset: Any) -> StarLayerDataset
```

A new in-memory ``StarLayerDataset`` from an rdflib ``Dataset`` / ``ConjunctiveGraph`` / ``StarLayerDataset`` (every graph, empty
named graphs too, the prefixes its data uses, ``default_union``) or from a plain graph (its triples go to the default graph). Terms as in
``StarLayerGraph.from_rdflib``. An ``StarLayerDataset`` is copied.

**Parameters:**

- `dataset: Any`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.from_rdflib](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1244-L1250)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-graph"></a>
### `StarLayerDataset.graph`  _(method)_

```python
def graph(self, identifier: Any=None) -> StarLayerGraph
```

One graph of the dataset as a ``StarLayerGraph`` (created, empty, if it does not exist yet); shares this dataset's ``prefixes`` dict.

**Parameters:**

- `identifier: Any = None`

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerDataset.graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1378-L1383)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-graph_names"></a>
### `StarLayerDataset.graph_names`  _(method)_

```python
def graph_names(self) -> list[Any]
```

The names of the named graphs, empty ones included (the default graph is not listed).

**Returns:** `list[Any]`

**Source:** [starlayer.graph.core.StarLayerDataset.graph_names](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1389-L1391)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-graphs"></a>
### `StarLayerDataset.graphs`  _(method)_

```python
def graphs(self) -> list[StarLayerGraph]
```

The default graph, then every named graph (empty ones included).

**Returns:** `list[StarLayerGraph]`

**Source:** [starlayer.graph.core.StarLayerDataset.graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1385-L1387)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-has_graph"></a>
### `StarLayerDataset.has_graph`  _(method)_

```python
def has_graph(self, identifier: Any) -> bool
```

Whether ``identifier`` names a graph of the dataset; the default graph always exists.

**Parameters:**

- `identifier: Any`

**Returns:** `bool`

**Source:** [starlayer.graph.core.StarLayerDataset.has_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1393-L1396)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-named_graphs"></a>
### `StarLayerDataset.named_graphs`  _(method)_

```python
def named_graphs(self) -> Iterator[Any]
```

The names of the named graphs of the store, empty ones included (``graphs()`` makes a graph object of each). Oxigraph's own form: ``ox.named_graphs()``.

**Returns:** `Iterator[Any]`

**Source:** [starlayer.graph.core.StarLayerDataset.named_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1300-L1302)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-quads"></a>
### `StarLayerDataset.quads`  _(method)_

```python
def quads(self, pattern: tuple=(None, None, None, None)) -> Iterator[ox.Quad]
```

Quads matching ``(s, p, o[, graph])``; graph ``None`` is any graph (the default graph included).

**Parameters:**

- `pattern: tuple = (None, None, None, None)`

**Returns:** `Iterator[ox.Quad]`

**Source:** [starlayer.graph.core.StarLayerDataset.quads](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1274-L1278)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-reified_triples"></a>
### `StarLayerDataset.reified_triples`  _(method)_

```python
def reified_triples(self, reifier: Any=None) -> StarLayerDataset
```

A dataset of the ``reifier rdf:reifies <triple term>`` triples of ``reifier`` (of every reifier, with none), per graph.

**Parameters:**

- `reifier: Any = None`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.reified_triples](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1364-L1371)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-reifiers"></a>
### `StarLayerDataset.reifiers`  _(method)_

```python
def reifiers(self, tt: Any=None, predicate: Any=None, object: Any=None) -> StarLayerDataset
```

A dataset of every matching reifier's triples (its ``rdf:reifies`` links and annotations), each kept in the graph it
came from. ``list(reification.reifiers(ds))`` gives the reifier nodes alone.

**Parameters:**

- `tt: Any = None`
- `predicate: Any = None`
- `object: Any = None`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.reifiers](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1359-L1362)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-remove"></a>
### `StarLayerDataset.remove`  _(method)_

```python
def remove(self, pattern: tuple) -> StarLayerDataset
```

Remove every quad matching ``(s, p, o[, graph])`` (``None`` is a wildcard).

Without a graph, a union dataset matches in every graph; otherwise only the default graph is searched.

**Parameters:**

- `pattern: tuple`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.remove](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1326-L1335)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-remove_graph"></a>
### `StarLayerDataset.remove_graph`  _(method)_

```python
def remove_graph(self, identifier: Any) -> StarLayerDataset
```

Remove a named graph with its triples (the default graph is emptied). ``ox.remove_graph(name)`` is Oxigraph's own form.

**Parameters:**

- `identifier: Any`

**Returns:** `StarLayerDataset`

**Source:** [starlayer.graph.core.StarLayerDataset.remove_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1316-L1324)

---

<a id="entity-starlayer-graph-core-StarLayerDataset-to_graph"></a>
### `StarLayerDataset.to_graph`  _(method)_

```python
def to_graph(self) -> StarLayerGraph
```

Every triple of every graph merged into one new in-memory ``StarLayerGraph`` (provenance by graph is lost; equal triples
collapse). It is a copy: it can be queried or compared on its own.

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerDataset.to_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1342-L1347)

---

<a id="entity-starlayer-graph-core-StarLayerGraph"></a>
### `StarLayerGraph`  _(class)_

One graph of a store: the default graph (``identifier=None``) or the named graph ``identifier`` (a ``NamedNode``,
``BlankNode``, or an IRI string).

**Source:** [starlayer.graph.core.StarLayerGraph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1082-L1211)

---

<a id="entity-starlayer-graph-core-StarLayerGraph-clear"></a>
### `StarLayerGraph.clear`  _(method)_

```python
def clear(self) -> StarLayerGraph
```

Remove every triple of this graph only; other graphs of the store are untouched.

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerGraph.clear](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1182-L1186)

---

<a id="entity-starlayer-graph-core-StarLayerGraph-copy"></a>
### `StarLayerGraph.copy`  _(method)_

```python
def copy(self) -> StarLayerGraph
```

An independent in-memory copy of this graph (same identifier, own copy of the prefixes). ``copy.copy`` and
``copy.deepcopy`` do the same, also for a graph opened with ``path=``.

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerGraph.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1194-L1201)

---

<a id="entity-starlayer-graph-core-StarLayerGraph-from_rdflib"></a>
### `StarLayerGraph.from_rdflib`  _(method)_

```python
def from_rdflib(cls, graph: Any) -> StarLayerGraph
```

A new in-memory ``StarLayerGraph`` with the triples, the prefixes its data uses and (when it is an IRI) identifier of an rdflib ``Graph`` or an
old-style ``StarLayerGraph``; a ``TripleTerm`` becomes a triple term, a directional literal in its datatype-IRI form
(what ``to_rdflib`` writes) is restored, and the basic encoding is left as triples (``interop.from_basic`` decodes it).
A term RDF does not allow raises ``ValueError``. An ``StarLayerGraph`` is copied.
For an rdflib dataset's named graphs use ``StarLayerDataset.from_rdflib``.

**Parameters:**

- `graph: Any`

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerGraph.from_rdflib](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1110-L1120)

---

<a id="entity-starlayer-graph-core-StarLayerGraph-identifier"></a>
### `StarLayerGraph.identifier`  _(method)_

```python
def identifier(self) -> Any
```

The name of the graph this ``StarLayerGraph`` holds.

**Returns:** `Any`

**Source:** [starlayer.graph.core.StarLayerGraph.identifier](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1123-L1125)

---

<a id="entity-starlayer-graph-core-StarLayerGraph-named_graphs"></a>
### `StarLayerGraph.named_graphs`  _(method)_

```python
def named_graphs(self) -> Iterator[Any]
```

The names of the named graphs of the whole store, this one and the others, empty ones included. Oxigraph's own form: ``ox.named_graphs()``.

**Returns:** `Iterator[Any]`

**Source:** [starlayer.graph.core.StarLayerGraph.named_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1178-L1180)

---

<a id="entity-starlayer-graph-core-StarLayerGraph-remove_graph"></a>
### `StarLayerGraph.remove_graph`  _(method)_

```python
def remove_graph(self) -> StarLayerGraph
```

Drop this graph from its store with its triples (the default graph is emptied). Oxigraph's own form: ``ox.remove_graph(name)``.

**Returns:** `StarLayerGraph`

**Source:** [starlayer.graph.core.StarLayerGraph.remove_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1169-L1176)

---

<a id="entity-starlayer-sparql-star_query-StarQuery"></a>
### `StarQuery`  _(class)_

A SPARQL query, prepared once, bound with the options
``StarLayerGraph.query()`` otherwise takes per call - run it against as
many graphs as you like via :meth:`run`.

**Source:** [starlayer.sparql.star_query.StarQuery](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L31-L134)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-run"></a>
### `StarQuery.run`  _(method)_

```python
def run(self, graph: Any, **overrides: Any) -> Any
```

Run the bound query against ``graph``.

Any option bound at construction can be overridden for just this
one call via ``**overrides`` - the bound value itself is never
changed.

**Parameters:**

- `graph: Any` - The graph to query (a ``StarLayerGraph``, or anything else ``StarLayerGraph.query()``'s own ``query_object`` parameter already accepts a prepared ``Query`` against). ``recompute``/``engine``/``timeout``/``base``, overriding the bound value (or ``StarLayerGraph.query()``'s own default) for this call only. Any other name raises ``TypeError``.
- `overrides: Any`

**Returns:** `Any` - Whatever ``graph.query()`` itself returns for this query.

**Source:** [starlayer.sparql.star_query.StarQuery.run](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L86-L134)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor"></a>
### `StarShaclProcessor`  _(class)_

A shapes graph (and optionally an ontology graph, a default data graph, a scoring graph and an entailment regime), bound once,
to validate, run rules against, or evaluate node expressions over any number of data graphs.

Construct one per shapes set (``person_processor = StarShaclProcessor(person_shapes)``), then call ``validate`` / ``apply_rules`` /
``evaluate`` with whatever data graph you are checking. ``select_widgets`` needs no data graph: it chooses SHACL 1.2 UI widgets
from the shapes graph alone. Shape-driven subgraph extraction is the plain function ``starlayer.shacl.extract_subgraph()``.

``inference`` is an entailment regime IRI (``ENTAILMENT.RDFS``) or an iterable of them, the default regime of every call. It is
applied to the data graph together with the shapes graph's own ``sh:entailment``. ``validate()``, ``validate_each()``,
``apply_rules()``, ``evaluate()`` and ``target_nodes()`` take ``inference=`` too: a value given on a call REPLACES the constructor's regime(s)
for that call only (they are not merged); ``inference=None`` or an empty iterable means no regime of the call's own, and not
giving it means the constructor's. The shapes graph's own ``sh:entailment`` applies in every case (SHACL 1.2 Core), on top of
whatever regime the call or the constructor selects. The entailed copy of the data is kept per store and per set of regimes (shared with ``query(entailment=...)`` for the OWL
regimes; SPARQL's RDF and RDFS are a query rewrite, SHACL's a copy), so a call with RDFS and a call with OWL-RDF-Based on the
same data each compute their closure once and both stay cached until the data is written to (``recompute=`` as for ``query()``).

**A bad shapes graph is refused when the processor is built.** With a ``shacl_graph``, the constructor reads and compiles the
shapes (every ``ShapeError`` that reading them can raise, constraint parameters included) and, with ``meta_shacl=True``, runs the
meta-SHACL check (``ShapeError`` of kind ``"meta"``); ``validate()`` reuses the compiled plan and the check's result. See ``__init__`` for what
is still found only at evaluation time, for ``owl:imports``, and for a shapes graph that changes afterwards. A processor with no
shapes graph is not checked. This applies to every use of the processor (``evaluate()``, ``apply_rules()`` and
``select_widgets()`` included); the module-level ``validate()`` and ``apply_rules()`` still check per call.

The options that describe the shapes graph, or are safety limits, are usually the same on every call, so they can be bound at
construction as defaults (``_CONSTRUCTOR_OPTIONS``); a call passing the same keyword overrides them, including with the value
that looks like the built-in default (``ignore_imports=False`` beats a constructor ``True``). Precedence, lowest first: built-in
default, constructor, ``mode=`` preset, call keyword. A preset names only what it changes, so it never undoes a constructor
value.

- ``allow_warnings``, ``allow_infos``: ``validate()`` only (``apply_rules()`` validates nothing and
  refuses them). ``meta_shacl``, ``subclass_of_in_shapes_graph``, ``engine``, ``timeout``, ``recompute``: ``validate()`` and
  ``apply_rules()``. ``subclass_of_in_shapes_graph=True`` (built-in: ``False``) is the SHACL 1.2 Core parameter of that name:
  ``rdfs:subClassOf`` triples for ``sh:class``, ``sh:targetClass``, implicit class targets and ``sh:rootClass`` are read from
  the shapes graph as well as the data graph (``rdf:type`` from the data graph only).
- ``meta_shapes_extra``, ``ignore_imports``, ``imports_loader``: how the shapes graph is read, for ``validate()`` and
  ``apply_rules()``. On a call, ``imports_loader=None`` drops a constructor loader.
- ``max_iterations``: ``apply_rules()`` only (built-in: 1000; an ``int``, not negative, zero allowed; ``None`` in the constructor is the default, ``None`` on a call is a ``TypeError``).
- ``max_triples``: ``apply_rules()`` only (built-in: 5,000,000 inferred triples; ``None`` removes the cap).

``target_nodes()`` takes ``subclass_of_in_shapes_graph`` (its default is the constructor's value, a keyword overrides it), since
it answers what ``validate()`` targets; ``evaluate()``, ``select_widgets()``, ``close_shape()`` and ``extract_shapes_graph()``
use none of them: they never took these options. An unset ``None`` default is the unbound state; where ``None`` is a real value the parameter's
default shows as ``<not set>`` (a call's ``imports_loader`` and ``inference``).

**Source:** [starlayer.shacl.validator.StarShaclProcessor](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L568-L1360)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-apply_rules"></a>
### `StarShaclProcessor.apply_rules`  _(method)_

```python
def apply_rules(self, data_graph: Any | None=None, include_source_rule_provenance: bool=False, rule_set: Any | None=None, shapes_graph_resource: Any | None=None, inference: Any | None=_UNSET, **kwargs: Any) -> RulesResult
```

Runs the rules of the bound shapes graph over ``data_graph`` (default: the bound one); see :func:`apply_rules`.
``shapes_graph_resource`` selects a named ``sh:ShapesGraph`` module of the bound shapes graph. The constructor's options
that rule execution uses are the defaults of the keywords of the same name here; ``allow_warnings`` and ``allow_infos``
stay defaults of ``validate()`` only. ``inference`` replaces the constructor's regime(s) for
this call (``None``: none of its own; ``<not set>``: the constructor's), for the entailment the rules match over; the
shapes graph's ``sh:entailment`` applies too.

**Parameters:**

- `data_graph: Any | None = None`
- `include_source_rule_provenance: bool = False`
- `rule_set: Any | None = None`
- `shapes_graph_resource: Any | None = None`
- `inference: Any | None = _UNSET`
- `kwargs: Any`

**Returns:** `RulesResult`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.apply_rules](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1102-L1128)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-build_form"></a>
### `StarShaclProcessor.build_form`  _(method)_

```python
def build_form(self, node_shape: Any, *, role: str='editor', data_graph: Any | None=None, scoring_graph: Any | None=None, implemented: Any | None=_UNSET, suggestions: bool=False, only_valid: bool=False, inferred_graph: Any | None=None, placement: Any | None=None, subclass_of_in_shapes_graph: bool | None=None, languages: Any | None=None, read_only_graphs: Any | None=None, label_preference: Any | None=None, default_order: Any | None=None, default_namespace: str | None=None, time_zone: str | None=None, max_candidates: int=10000, write_graph: Any | None=None) -> StarForm
```

The ``StarForm`` of ``node_shape`` by the bound shapes graph, with ``data_graph`` (default: the bound one, if there is one) for
``load_data``; see :func:`build_form`. ``scoring_graph`` defaults to the bound one, ``subclass_of_in_shapes_graph`` to the
constructor's value, and the constructor's ``allow_warnings`` / ``allow_infos`` apply to ``StarFormDataField.check`` and ``only_valid``;
``sh:values`` values are computed on the data graph without an entailment regime.

**Parameters:**

- `node_shape: Any`
- `role: str = 'editor'`
- `data_graph: Any | None = None`
- `scoring_graph: Any | None = None`
- `implemented: Any | None = _UNSET`
- `suggestions: bool = False`
- `only_valid: bool = False`
- `inferred_graph: Any | None = None`
- `placement: Any | None = None`
- `subclass_of_in_shapes_graph: bool | None = None`
- `languages: Any | None = None`
- `read_only_graphs: Any | None = None`
- `label_preference: Any | None = None`
- `default_order: Any | None = None`
- `default_namespace: str | None = None`
- `time_zone: str | None = None`
- `max_candidates: int = 10000`
- `write_graph: Any | None = None`

**Returns:** `StarForm`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.build_form](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L964-L1018)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-candidate_values"></a>
### `StarShaclProcessor.candidate_values`  _(method)_

```python
def candidate_values(self, property_shape: Any, *, data_graph: Any | None=None, focus: Any | None=None, only_valid: bool=False, subclass_of_in_shapes_graph: bool | None=None) -> Candidates
```

What a form can offer for the field of ``property_shape`` of the bound shapes graph, in ``data_graph`` (default: the bound one);
see :func:`candidate_values`. ``subclass_of_in_shapes_graph`` defaults to the constructor's value, and ``only_valid`` applies the
constructor's ``allow_warnings`` / ``allow_infos``.

**Parameters:**

- `property_shape: Any`
- `data_graph: Any | None = None`
- `focus: Any | None = None`
- `only_valid: bool = False`
- `subclass_of_in_shapes_graph: bool | None = None`

**Returns:** `Candidates`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.candidate_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L910-L933)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-check_value"></a>
### `StarShaclProcessor.check_value`  _(method)_

```python
def check_value(self, property_shape: Any, focus: Any, value: Any, *, data_graph: Any | None=None, subclass_of_in_shapes_graph: bool | None=None) -> ValueCheck
```

Whether ``value`` would be accepted for the field of ``property_shape`` of the bound shapes graph, for ``focus`` in
``data_graph`` (default: the bound one); see :func:`check_value`. The constructor's ``allow_warnings`` / ``allow_infos`` and
``subclass_of_in_shapes_graph`` apply.

**Parameters:**

- `property_shape: Any`
- `focus: Any`
- `value: Any`
- `data_graph: Any | None = None`
- `subclass_of_in_shapes_graph: bool | None = None`

**Returns:** `ValueCheck`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.check_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L939-L962)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-close_shape"></a>
### `StarShaclProcessor.close_shape`  _(method)_

```python
def close_shape(self, shape: Any, *, shapes_graph_resource: Any | None=None, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET) -> Any
```

A copy of the whole bound shapes graph in which ``shape`` and the shapes it reaches as a value node's complete
description (``sh:node``, ``sh:qualifiedValueShape``, the members of ``sh:and`` / ``sh:or`` / ``sh:xone``) are
``sh:closed true``: the strict form an ``extract_subgraph`` fragment is checked against. Shapes that are not reached stay as
they are; nothing is removed. See ``shacl.engine.shapes_graphs.close_shape`` for the exact rules. The shapes graph's ``owl:imports`` are
resolved first (the constructor's ``imports_loader`` / ``ignore_imports`` unless the call gives its own, else the graph's).

**Parameters:**

- `shape: Any`
- `shapes_graph_resource: Any | None = None`
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.close_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1329-L1347)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-data_graph"></a>
### `StarShaclProcessor.data_graph`  _(method)_

```python
def data_graph(self) -> Any | None
```

The default data graph, as an Oxigraph-backed graph (``StarLayerGraph`` / ``StarLayerDataset``).

**Returns:** `Any | None`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.data_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L798-L800)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-evaluate"></a>
### `StarShaclProcessor.evaluate`  _(method)_

```python
def evaluate(self, data_graph: Any | None=None, *, shapes_graph_resource: Any | None=None, focus_nodes: Any | None=None, properties: Any | None=None, rules_entailment: bool=False, validate: bool=False, inference: Any | None=_UNSET, engine: str | None=None, timeout: float | None=None, recompute: str | None=None, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET) -> Any
```

Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of the bound shapes graph over ``data_graph``
(default: the bound one); see :func:`evaluate`. ``inference`` replaces the constructor's regime(s) for this call
(``None``: no regime of its own; ``<not set>``: the constructor's); the shapes graph's ``sh:entailment`` applies either
way. ``engine``, ``timeout`` and ``recompute`` default to the constructor's values (see :func:`validate`). The other options of
:meth:`validate` (``allow_warnings`` and so on) are not taken.

**Parameters:**

- `data_graph: Any | None = None`
- `shapes_graph_resource: Any | None = None`
- `focus_nodes: Any | None = None`
- `properties: Any | None = None`
- `rules_entailment: bool = False`
- `validate: bool = False`
- `inference: Any | None = _UNSET`
- `engine: str | None = None`
- `timeout: float | None = None`
- `recompute: str | None = None`
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.evaluate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1130-L1166)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-explain_widgets"></a>
### `StarShaclProcessor.explain_widgets`  _(method)_

```python
def explain_widgets(self, *, property_shape: Any | None=None, node_shape: Any | None=None, path: Any | None=None, role: str, value_node: Any | None=None, data_graph: Any | None=None, implemented: Any | None=_UNSET, widget: Any | None=None, scoring_graph: Any | None=None, shapes_graph_resource: Any | None=None) -> Any
```

How :meth:`select_widgets` reaches its answer for one field, a ``property_shape`` or a ``path`` of a ``node_shape`` (every property shape with that
path): the widgets that matched, in the order selection tries them, and what happened to each, using the bound shapes graph; see
:func:`starlayer.shacl.explain_widgets`. The bound ``scoring_graph`` is used unless
one is given, and the bound ``data_graph`` when a ``value_node`` is given and no ``data_graph``.

Raises:
    ValueError: no shapes graph is bound, or a ``value_node`` is given with no data graph available.

**Parameters:**

- `property_shape: Any | None = None`
- `node_shape: Any | None = None`
- `path: Any | None = None`
- `role: str`
- `value_node: Any | None = None`
- `data_graph: Any | None = None`
- `implemented: Any | None = _UNSET`
- `widget: Any | None = None`
- `scoring_graph: Any | None = None`
- `shapes_graph_resource: Any | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.explain_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1285-L1327)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-extract_shapes_graph"></a>
### `StarShaclProcessor.extract_shapes_graph`  _(method)_

```python
def extract_shapes_graph(self, shapes_graph_iri: Any, *, include_referenced: bool=False) -> Any | None
```

Extracts the ``sh:ShapesGraph`` named ``shapes_graph_iri`` as a standalone graph (its members, with their blank-node
closures and the declared prefixes), or ``None`` when the bound shapes graph has no such resource.

With ``include_referenced=True`` the extract also holds every shape the members reference, so it can be validated on its
own; without it, the extract is exactly the module's members, and a ``sh:property`` link to a property shape left behind is
dangling.

**Parameters:**

- `shapes_graph_iri: Any`
- `include_referenced: bool = False`

**Returns:** `Any | None`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.extract_shapes_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1349-L1360)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-extract_subgraph"></a>
### `StarShaclProcessor.extract_subgraph`  _(method)_

```python
def extract_subgraph(self, data_graph: Any | None=None, *, shape: Any | None=None, focus_node: Any | None=None, shapes_graph_resource: Any | None=None, inference: Any | None=_UNSET, include_targets: bool=True, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET) -> Any
```

The subgraph of ``data_graph`` (default: the bound one) that ``shape`` and ``focus_node`` cover, using the bound shapes graph and
ontology graph; see :func:`starlayer.shacl.extract_subgraph`. ``inference`` replaces the constructor's regime(s) for this call
(``None``: no regime of its own; ``<not set>``: the constructor's).

**Parameters:**

- `data_graph: Any | None = None`
- `shape: Any | None = None`
- `focus_node: Any | None = None`
- `shapes_graph_resource: Any | None = None`
- `inference: Any | None = _UNSET`
- `include_targets: bool = True`
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.extract_subgraph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1255-L1283)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-ont_graph"></a>
### `StarShaclProcessor.ont_graph`  _(method)_

```python
def ont_graph(self) -> Any | None
```

The ontology graph, as an Oxigraph-backed graph (``StarLayerGraph`` / ``StarLayerDataset``).

**Returns:** `Any | None`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.ont_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L788-L790)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-scoring_graph"></a>
### `StarShaclProcessor.scoring_graph`  _(method)_

```python
def scoring_graph(self) -> Any | None
```

The scoring graph of ``shui:WidgetScore`` entries, as an Oxigraph-backed graph (``StarLayerGraph`` / ``StarLayerDataset``).

**Returns:** `Any | None`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.scoring_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L808-L810)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-select_widgets"></a>
### `StarShaclProcessor.select_widgets`  _(method)_

```python
def select_widgets(self, *, node_shape: Any | None=None, property_shape: Any | None=None, path: Any | None=None, focus_node: Any | None=None, value_node: Any | None=None, role: str, data_graph: Any | None=None, scoring_graph: Any | None=None, shapes_graph_resource: Any | None=None, per: str='node', implemented: Any | None=_UNSET, inference: Any | None=_UNSET, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET) -> WidgetSelection
```

Chooses a SHACL 1.2 UI widget for each property of the node shape ``node_shape``, or for the one field of it named by ``path`` and/or
``property_shape``, using the bound shapes graph.

Delegates to :func:`starlayer.shacl.select_widgets`; this method supplies the bound shapes graph, the bound
``scoring_graph``, the bound ``implemented`` and (when a ``focus_node`` or ``value_node`` is given) the bound ``data_graph``. Each
can be overridden per call.

**Parameters:**

- `node_shape: Any | None = None` - A ``sh:NodeShape`` of the shapes graph; its ``sh:property`` values are walked. text, the same path in SPARQL, a ``sh:path`` term or a predicate IRI), or both when they agree. A property shape without a node shape is an error.
- `property_shape: Any | None = None`
- `path: Any | None = None`
- `focus_node: Any | None = None` - Optional node whose properties are shown (``ex:alice``). With it, the values it has at the end of each property's path are found in ``data_graph``, and a matcher's ``shui:dataGraphShape`` is checked against each value.
- `value_node: Any | None = None` - With a ``property_shape``, one value to answer for (it need not be in the data). Not with ``focus_node``.
- `role: str` - ``"editor"`` or ``"viewer"``.
- `data_graph: Any | None = None` - The graph holding ``focus_node`` or ``value_node``; the bound one when one of them is given and this is not.
- `scoring_graph: Any | None = None` - Catalog of ``shui:WidgetScore`` / ``shui:WidgetAcceptMatcher`` entries (default: the bound one; pass an empty graph to ignore a bound catalog for one call).
- `shapes_graph_resource: Any | None = None` - A named ``sh:ShapesGraph`` module of the bound shapes graph.
- `per: str = 'node'` - ``"node"`` (the default) or ``"shape"``: with ``"shape"`` the answer is once per property shape, a ``WidgetChoice`` each, to finish for one node with ``choice.resolve_all(focus_node, data_graph)``.
- `implemented: Any | None = _UNSET` - The widgets the application draws (default: the constructor's, else every widget); see :func:`starlayer.shacl.select_widgets`.
- `inference: Any | None = _UNSET` - The entailment regime(s) the values are read under, as for :meth:`evaluate`: it replaces the constructor's for this call (``None``: no regime of its own, not given: the constructor's), and the shapes graph's ``sh:entailment`` applies either way. It matters only when a ``focus_node`` or ``value_node`` is given: the data graph is then the entailed one, so inferred values are values.
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`

**Returns:** `WidgetSelection` - A ``WidgetSelection``, ``{path text: WidgetField}`` in form order (or ``{path text: WidgetChoice}``). Each ``WidgetField`` has the ``path`` (as the shapes graph writes it), the ``property_shapes`` with it, ``multi`` (True when ``focus_node`` has more than one value for it, None without a ``focus_node``), ``default_widget`` (the widget that does not depend on a value: the one for a new value, ``None`` for a property that has no widget), ``value_widgets`` (``{value: widget}`` for every value when some value gets another widget) and ``value_dependence`` (``"none"``, ``"same"``, ``"differs"`` or ``"unchecked"``). ``.unimplemented`` and ``.unimplemented_pinned`` list the widgets that matched or were pinned and are not implemented.

**Source:** [starlayer.shacl.validator.StarShaclProcessor.select_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1168-L1253)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-shacl_graph"></a>
### `StarShaclProcessor.shacl_graph`  _(method)_

```python
def shacl_graph(self) -> Any | None
```

The shapes graph, as an Oxigraph-backed graph (``StarLayerGraph`` / ``StarLayerDataset``).

**Returns:** `Any | None`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.shacl_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L772-L774)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-target_nodes"></a>
### `StarShaclProcessor.target_nodes`  _(method)_

```python
def target_nodes(self, *, data_graph: Any | None=None, shape: Any, shapes_graph_resource: Any | None=None, subclass_of_in_shapes_graph: bool | None=None, inference: Any | None=_UNSET, engine: str | None=None, timeout: float | None=None, recompute: str | None=None, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET) -> tuple[Any, ...]
```

The nodes ``shape`` targets in ``data_graph`` (default: the bound one), as ``validate()`` resolves them.
``subclass_of_in_shapes_graph`` defaults to the constructor's value (``None``: that value, else ``False``).
``inference`` replaces the constructor's regime(s) for this call (``None``: no regime of its own; ``<not set>``: the
constructor's); the shapes graph's ``sh:entailment`` applies either way. ``engine``, ``timeout`` and ``recompute`` default to
the constructor's values (see :func:`validate`).

**Parameters:**

- `data_graph: Any | None = None`
- `shape: Any`
- `shapes_graph_resource: Any | None = None`
- `subclass_of_in_shapes_graph: bool | None = None`
- `inference: Any | None = _UNSET`
- `engine: str | None = None`
- `timeout: float | None = None`
- `recompute: str | None = None`
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`

**Returns:** `tuple[Any, ...]`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.target_nodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L843-L876)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-target_shapes"></a>
### `StarShaclProcessor.target_shapes`  _(method)_

```python
def target_shapes(self, *, node: Any, data_graph: Any | None=None, shapes_graph_resource: Any | None=None, subclass_of_in_shapes_graph: bool | None=None, inference: Any | None=_UNSET, engine: str | None=None, timeout: float | None=None, recompute: str | None=None, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET) -> tuple[Any, ...]
```

The shapes of the bound shapes graph that target ``node`` in ``data_graph`` (default: the bound one); see :func:`target_shapes`. The
options default to the constructor's values, as for :meth:`target_nodes`.

**Parameters:**

- `node: Any`
- `data_graph: Any | None = None`
- `shapes_graph_resource: Any | None = None`
- `subclass_of_in_shapes_graph: bool | None = None`
- `inference: Any | None = _UNSET`
- `engine: str | None = None`
- `timeout: float | None = None`
- `recompute: str | None = None`
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`

**Returns:** `tuple[Any, ...]`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.target_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L878-L908)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-validate"></a>
### `StarShaclProcessor.validate`  _(method)_

```python
def validate(self, data_graph: Any | None=None, *, mode: str | ValidationMode | None=None, imports_loader: Callable[[Any], Any | None] | None=_UNSET, ignore_imports: bool | None=_UNSET, meta_shapes_extra: Iterable[Any]=_UNSET, data_graph_iri: Any | None=None, shapes_graph_resource: Any | None=None, shapes_graph_iri: Any | None=None, specification_graph: Any | None=None, include_used_configuration: bool=False, build: str | None=None, inference: Any | None=_UNSET, **kwargs: Any) -> ValidationReport
```

Validates ``data_graph`` (default: the bound data graph) against the bound shapes graph; see :func:`validate`.

``inference`` (a regime IRI or an iterable of them) REPLACES the constructor's regime(s) for this call: ``None`` or an empty
iterable means no regime of the call's own, ``<not set>`` means the constructor's. The shapes graph's ``sh:entailment``
applies in every case, in addition. ``shapes_graph_resource`` validates against a
named ``sh:ShapesGraph`` module of the bound shapes graph. ``imports_loader``, ``ignore_imports`` and
``meta_shapes_extra`` default to the constructor's values (``<not set>``: the loader ``None``, ``None``, ``()`` when
none was bound; ``None`` for the loader and the flag means each graph's own ``imports_loader`` / ``ignore_imports``); any value given
here, ``None`` and ``False`` included, replaces them.

**Parameters:**

- `data_graph: Any | None = None`
- `mode: str | ValidationMode | None = None`
- `imports_loader: Callable[[Any], Any | None] | None = _UNSET`
- `ignore_imports: bool | None = _UNSET`
- `meta_shapes_extra: Iterable[Any] = _UNSET`
- `data_graph_iri: Any | None = None`
- `shapes_graph_resource: Any | None = None`
- `shapes_graph_iri: Any | None = None`
- `specification_graph: Any | None = None`
- `include_used_configuration: bool = False`
- `build: str | None = None`
- `inference: Any | None = _UNSET`
- `kwargs: Any`

**Returns:** `ValidationReport`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1037-L1091)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-validate_each"></a>
### `StarShaclProcessor.validate_each`  _(method)_

```python
def validate_each(self, dataset: Any | None=None, **kwargs: Any) -> dict[Any, ValidationReport]
```

Validates each graph of ``dataset`` (default: the bound data graph, which must then be a dataset) with :meth:`validate`; the
shapes are parsed once for the whole batch. ``dataset`` and the result's keys are as for the module function
:func:`validate_each`. The keywords of :meth:`validate`, ``inference`` included, apply to every graph.

**Parameters:**

- `dataset: Any | None = None`
- `kwargs: Any`

**Returns:** `dict[Any, ValidationReport]`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.validate_each](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1093-L1100)

---

<a id="entity-starlayer-shacl-validator-StarShaclProcessor-value_form"></a>
### `StarShaclProcessor.value_form`  _(method)_

```python
def value_form(self, property_shape: Any) -> str
```

How the value of the field of ``property_shape`` of the bound shapes graph is held; see :func:`value_form`.

**Parameters:**

- `property_shape: Any`

**Returns:** `str`

**Source:** [starlayer.shacl.validator.StarShaclProcessor.value_form](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L935-L937)

---

## `starlayer.graph`

[Back to overview](api-overview.generated.md#starlayergraph)

<a id="entity-starlayer-graph-bnode_align-Alignment"></a>
### `Alignment`  _(class)_

``graph``: a copy of the aligned graph whose blank nodes carry the reference's labels where they were paired and fresh labels elsewhere.
``pairs``: one ``BlankNodePair`` for each blank node of the original graph.

**Source:** [starlayer.graph.bnode_align.Alignment](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L57-L66)

---

<a id="entity-starlayer-graph-bnode_align-Alignment-of_kind"></a>
### `Alignment.of_kind`  _(method)_

```python
def of_kind(self, kind: str) -> list[BlankNodePair]
```

The pairs of one kind: ``"exact"``, ``"ambiguous"``, ``"approximate"`` or ``"unmatched"``.

**Parameters:**

- `kind: str`

**Returns:** `list[BlankNodePair]`

**Source:** [starlayer.graph.bnode_align.Alignment.of_kind](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L64-L66)

---

<a id="entity-starlayer-graph-bnode_align-BlankNodePair"></a>
### `BlankNodePair`  _(class)_

A blank node of the graph, the blank node of the reference it was paired with (``None`` when ``kind`` is ``"unmatched"``), how it was paired
(``"exact"``, ``"ambiguous"``, ``"approximate"`` or ``"unmatched"``) and, for a pair made by overlap, its overlap score and the number of edges of
the larger node that the other lacks (``changes``).

**Source:** [starlayer.graph.bnode_align.BlankNodePair](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L43-L52)

---

<a id="entity-starlayer-graph-endpoint-Endpoint"></a>
### `Endpoint`  _(class)_

A SPARQL endpoint: ``query_url`` for reads and ``update_url`` (omitted: read-only) for writes. ``auth`` is a
``(user, password)`` pair for HTTP Basic, ``headers`` any extra request headers.

**Source:** [starlayer.graph.endpoint.Endpoint](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L51-L149)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-ask"></a>
### `Endpoint.ask`  _(method)_

```python
def ask(self, text: str) -> bool
```

Run an ASK query and return its boolean answer.

**Parameters:**

- `text: str`

**Returns:** `bool`

**Source:** [starlayer.graph.endpoint.Endpoint.ask](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L124-L126)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-pull"></a>
### `Endpoint.pull`  _(method)_

```python
def pull(self, graph: Any=None) -> list[ox.Triple]
```

Every triple of one graph of the endpoint (``None`` / ``DefaultGraph``: the default graph), read whole.

**Parameters:**

- `graph: Any = None`

**Returns:** `list[ox.Triple]`

**Source:** [starlayer.graph.endpoint.Endpoint.pull](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L134-L137)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-pull_quads"></a>
### `Endpoint.pull_quads`  _(method)_

```python
def pull_quads(self, graph: Any=None, *, dataset: bool=False) -> Iterator[Iterator[ox.Quad]]
```

The quads of one graph (or of the whole dataset) as a stream, to be consumed inside the block.

**Parameters:**

- `graph: Any = None`
- `dataset: bool = False`

**Returns:** `Iterator[Iterator[ox.Quad]]`

**Source:** [starlayer.graph.endpoint.Endpoint.pull_quads](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L140-L149)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-query"></a>
### `Endpoint.query`  _(method)_

```python
def query(self, text: str) -> Any
```

Run a query: ``QuerySolutions`` for SELECT, ``QueryBoolean`` for ASK, a list of ``Triple`` for CONSTRUCT / DESCRIBE (the
whole answer is read; ``stream()`` is for a large one).

**Parameters:**

- `text: str`

**Returns:** `Any`

**Source:** [starlayer.graph.endpoint.Endpoint.query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L114-L122)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-stream"></a>
### `Endpoint.stream`  _(method)_

```python
def stream(self, text: str) -> Iterator[Any]
```

Run a query and yield its result as it arrives: ``QuerySolutions`` or ``QueryBoolean``, or an iterator of ``Triple``. The
result must be consumed inside the block.

**Parameters:**

- `text: str`

**Returns:** `Iterator[Any]`

**Source:** [starlayer.graph.endpoint.Endpoint.stream](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L103-L112)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-update"></a>
### `Endpoint.update`  _(method)_

```python
def update(self, text: str) -> None
```

Run a SPARQL Update on the endpoint; a read-only endpoint (no ``update_url``) raises ``EndpointError`` kind ``"read-only"`` before sending anything.

**Parameters:**

- `text: str`

**Returns:** `None`

**Source:** [starlayer.graph.endpoint.Endpoint.update](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L128-L132)

---

<a id="entity-starlayer-errors-EndpointError"></a>
### `EndpointError`  _(class)_

A SPARQL endpoint failed: it could not be reached, answered with an error status or answered in a form StarLayer cannot read.
Still an ``OSError`` (a network failure is an I/O error), so ``except OSError`` keeps working; one class, like the others.

``kind`` says what failed (a plain string, one of ``KINDS``: the mapping of every kind to its meaning). ``status`` (second
positional argument, default ``None``) is the HTTP status, set for kind ``"http"`` (kind ``"read-only"`` is refused before anything is sent, so it has none; a read-only
server that refuses an update is kind ``"http"`` with its 403 or 405). ``context`` (default ``None``) is the URL
involved, also in the message. Catch ``EndpointError`` and test ``error.kind``; ``reraise_unless`` does the test inside a clause.

**Source:** [starlayer.errors.EndpointError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L236-L262)

---

<a id="entity-starlayer-graph-delta-GraphDelta"></a>
### `GraphDelta`  _(class)_

``added`` and ``removed`` triples. A delta that is not empty is true; the two sets do not overlap.

**Source:** [starlayer.graph.delta.GraphDelta](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L35-L76)

---

<a id="entity-starlayer-graph-delta-GraphDelta-applied_to"></a>
### `GraphDelta.applied_to`  _(method)_

```python
def applied_to(self, graph: Any) -> Any
```

A copy of ``graph`` with the delta applied, to look at the result without changing ``graph``.

**Parameters:**

- `graph: Any`

**Returns:** `Any`

**Source:** [starlayer.graph.delta.GraphDelta.applied_to](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L73-L76)

---

<a id="entity-starlayer-graph-delta-GraphDelta-apply"></a>
### `GraphDelta.apply`  _(method)_

```python
def apply(self, graph: Any) -> Any
```

Remove ``removed`` from ``graph`` and add ``added``; returns ``graph``.

**Parameters:**

- `graph: Any`

**Returns:** `Any`

**Source:** [starlayer.graph.delta.GraphDelta.apply](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L65-L71)

---

<a id="entity-starlayer-graph-delta-GraphDelta-inverse"></a>
### `GraphDelta.inverse`  _(method)_

```python
def inverse(self) -> GraphDelta
```

The delta that undoes this one: what was added is removed and what was removed is added.

**Returns:** `GraphDelta`

**Source:** [starlayer.graph.delta.GraphDelta.inverse](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L56-L58)

---

<a id="entity-starlayer-graph-delta-GraphDelta-then"></a>
### `GraphDelta.then`  _(method)_

```python
def then(self, other: GraphDelta) -> GraphDelta
```

The net effect of this delta followed by ``other`` (a triple added and then removed, or removed and then added, is no change).

**Parameters:**

- `other: GraphDelta`

**Returns:** `GraphDelta`

**Source:** [starlayer.graph.delta.GraphDelta.then](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L60-L63)

---

<a id="entity-starlayer-graph-profile-GraphProfile"></a>
### `GraphProfile`  _(class)_

The profile of a graph: ``classes``, ``properties``, ``subjects``, ``instances(cls)``, ``types_of(node)``, ``class_properties(cls)``,
``properties_of(nodes)`` and ``graphs``.

**Source:** [starlayer.graph.profile.GraphProfile](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L34-L102)

---

<a id="entity-starlayer-graph-profile-GraphProfile-class_properties"></a>
### `GraphProfile.class_properties`  _(method)_

```python
def class_properties(self, cls: Any) -> list[PropertyUse]
```

The properties the instances of ``cls`` use (see ``properties_of``).

**Parameters:**

- `cls: Any`

**Returns:** `list[PropertyUse]`

**Source:** [starlayer.graph.profile.GraphProfile.class_properties](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L100-L102)

---

<a id="entity-starlayer-graph-profile-GraphProfile-classes"></a>
### `GraphProfile.classes`  _(method)_

```python
def classes(self) -> dict[Any, int]
```

``{class: number of instances}`` for the classes the graph has instances of (exactly that class, not its subclasses).

**Returns:** `dict[Any, int]`

**Source:** [starlayer.graph.profile.GraphProfile.classes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L66-L68)

---

<a id="entity-starlayer-graph-profile-GraphProfile-graphs"></a>
### `GraphProfile.graphs`  _(method)_

```python
def graphs(self) -> dict[Any, GraphProfile]
```

``{graph name: the profile of that graph}`` for every graph of a dataset, the default graph (``DefaultGraph``) and empty named graphs
included. For a graph, its own name and this profile.

**Returns:** `dict[Any, GraphProfile]`

**Source:** [starlayer.graph.profile.GraphProfile.graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L60-L63)

---

<a id="entity-starlayer-graph-profile-GraphProfile-instances"></a>
### `GraphProfile.instances`  _(method)_

```python
def instances(self, cls: Any) -> list[Any]
```

The nodes typed exactly ``cls``.

**Parameters:**

- `cls: Any`

**Returns:** `list[Any]`

**Source:** [starlayer.graph.profile.GraphProfile.instances](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L80-L82)

---

<a id="entity-starlayer-graph-profile-GraphProfile-properties"></a>
### `GraphProfile.properties`  _(method)_

```python
def properties(self) -> dict[Any, int]
```

``{property: number of triples}`` for every predicate of the graph.

**Returns:** `dict[Any, int]`

**Source:** [starlayer.graph.profile.GraphProfile.properties](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L71-L73)

---

<a id="entity-starlayer-graph-profile-GraphProfile-properties_of"></a>
### `GraphProfile.properties_of`  _(method)_

```python
def properties_of(self, nodes: Any) -> list[PropertyUse]
```

The properties ``nodes`` use, most used first (then by IRI text).

**Parameters:**

- `nodes: Any`

**Returns:** `list[PropertyUse]`

**Source:** [starlayer.graph.profile.GraphProfile.properties_of](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L88-L98)

---

<a id="entity-starlayer-graph-profile-GraphProfile-subjects"></a>
### `GraphProfile.subjects`  _(method)_

```python
def subjects(self) -> frozenset
```

Every subject of the graph (typed or not).

**Returns:** `frozenset`

**Source:** [starlayer.graph.profile.GraphProfile.subjects](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L76-L78)

---

<a id="entity-starlayer-graph-profile-GraphProfile-types_of"></a>
### `GraphProfile.types_of`  _(method)_

```python
def types_of(self, node: Any) -> frozenset
```

The IRIs ``node`` is typed with.

**Parameters:**

- `node: Any`

**Returns:** `frozenset`

**Source:** [starlayer.graph.profile.GraphProfile.types_of](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L84-L86)

---

<a id="entity-starlayer-graph-namespaces-Namespace"></a>
### `Namespace`  _(class)_

A namespace of pyoxigraph ``NamedNode`` constants: ``SH.minCount``, ``SH["class"]``. Terms are created once.

**Source:** [starlayer.graph.namespaces.Namespace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L12-L68)

---

<a id="entity-starlayer-graph-namespaces-Namespace-term"></a>
### `Namespace.term`  _(method)_

```python
def term(self, name: str) -> ox.NamedNode
```

The term for ``name`` (the same as ``ns[name]``).

**Parameters:**

- `name: str`

**Returns:** `ox.NamedNode`

**Source:** [starlayer.graph.namespaces.Namespace.term](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L45-L47)

---

<a id="entity-starlayer-graph-namespaces-Namespace-to_dict"></a>
### `Namespace.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, str]
```

The namespace IRI, ``{"namespace": ...}``. (A term named ``to_dict`` is ``ns["to_dict"]``.)

**Returns:** `dict[str, str]`

**Source:** [starlayer.graph.namespaces.Namespace.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L35-L37)

---

<a id="entity-starlayer-graph-namespaces-Namespace-to_json"></a>
### `Namespace.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2) -> str
```

The namespace as JSON text. (A term named ``to_json`` is ``ns["to_json"]``.)

**Parameters:**

- `indent: int | None = 2`

**Returns:** `str`

**Source:** [starlayer.graph.namespaces.Namespace.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L39-L43)

---

<a id="entity-starlayer-graph-profile-PropertyUse"></a>
### `PropertyUse`  _(class)_

How a set of nodes uses one property.

**Source:** [starlayer.graph.profile.PropertyUse](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L23-L30)

---

<a id="entity-starlayer-graph-execution-result-Result"></a>
### `Result`  _(class)_

A pyoxigraph query result read like an rdflib one: rows, bindings, triples or a boolean, by query form.

**Source:** [starlayer.graph.execution.result.Result](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L178-L350)

---

<a id="entity-starlayer-graph-execution-result-Result-bindings"></a>
### `Result.bindings`  _(method)_

```python
def bindings(self) -> list[dict[str, Any]]
```

The SELECT solutions as ``{name: term}`` dicts, with unbound variables absent.

**Returns:** `list[dict[str, Any]]`

**Source:** [starlayer.graph.execution.result.Result.bindings](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L212-L214)

---

<a id="entity-starlayer-graph-execution-result-Result-graph"></a>
### `Result.graph`  _(method)_

```python
def graph(self) -> Any
```

The CONSTRUCT or DESCRIBE triples as a new in-memory ``StarLayerGraph``, built once.

**Returns:** `Any`

**Source:** [starlayer.graph.execution.result.Result.graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L227-L235)

---

<a id="entity-starlayer-graph-execution-result-Result-rows"></a>
### `Result.rows`  _(method)_

```python
def rows(self) -> list[Row]
```

The SELECT solutions, read from the one-shot stream once; other query forms raise ``ValueError`` (the result is not in a state the read can use).

**Returns:** `list[Row]`

**Source:** [starlayer.graph.execution.result.Result.rows](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L207-L209)

---

<a id="entity-starlayer-graph-execution-result-Result-serialize"></a>
### `Result.serialize`  _(method)_

```python
def serialize(self, destination: Any=None, format: Any=None, **options: Any) -> str | None
```

Write the result in ``format``.

SELECT and ASK: SPARQL Query Results ``"json"`` (default), ``"xml"``, ``"csv"`` or ``"tsv"`` (a name, a media type such as
``"text/csv"``, a file extension or a ``pyoxigraph.QueryResultsFormat``); Oxigraph writes them. CONSTRUCT and DESCRIBE:
any RDF format of ``StarLayerGraph.serialize`` (Turtle by default), and ``options`` are its options (``prefixes=``, ...).

``destination`` is a file path, a file object, or ``None``, which returns the text. A SELECT is read from the one-shot
stream first (the same rows as ``rows``), so this works before or after reading them.

**Parameters:**

- `destination: Any = None`
- `format: Any = None`
- `options: Any`

**Returns:** `str | None`

**Source:** [starlayer.graph.execution.result.Result.serialize](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L289-L323)

---

<a id="entity-starlayer-graph-execution-result-Result-to_dict"></a>
### `Result.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole result as plain Python values, with whole IRIs and each literal as a dict with its datatype or language:
``{"variables", "rows"}`` for SELECT (see ``Row.to_dict``), ``{"boolean"}`` for ASK, ``{"triples"}`` (three terms each) for CONSTRUCT
and DESCRIBE. ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.graph.execution.result.Result.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L238-L242)

---

<a id="entity-starlayer-graph-execution-result-Result-to_json"></a>
### `Result.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The result as JSON text for reading: a literal as its text, an IRI abbreviated with the prefixes of the queried graph. ``prefixes=True``
adds a ``"prefixes"`` entry saying what the ones used stand for; ``typed=True`` and ``prefixes="full"`` together write what ``to_dict``
returns. ``serialize(format="json")`` writes the standard SPARQL results JSON instead.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Result.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L256-L263)

---

<a id="entity-starlayer-graph-execution-result-Result-to_table"></a>
### `Result.to_table`  _(method)_

```python
def to_table(self, prefixes: Any=False) -> str
```

The result as aligned text for reading: a header, a rule and one line for each SELECT row (an unbound variable is blank), the
subject, predicate and object of each CONSTRUCT or DESCRIBE triple, or ``true`` or ``false`` for ASK. IRIs are abbreviated with the
prefixes of the queried graph; ``prefixes="full"`` writes them whole.

**Parameters:**

- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Result.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L265-L286)

---

<a id="entity-starlayer-graph-execution-result-Result-triples"></a>
### `Result.triples`  _(method)_

```python
def triples(self) -> list[tuple[Any, Any, Any]]
```

The CONSTRUCT or DESCRIBE triples, read from the one-shot stream once; other forms raise ``ValueError`` (the result is not in a state the read can use).

**Returns:** `list[tuple[Any, Any, Any]]`

**Source:** [starlayer.graph.execution.result.Result.triples](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L218-L224)

---

<a id="entity-starlayer-graph-execution-result-Row"></a>
### `Row`  _(class)_

One solution: a tuple of terms in ``vars`` order (``None`` for an unbound variable) that can also be read by name:
``row["x"]``, ``row[Variable("x")]``, ``row.x``, ``row.get("x")``, ``row.asdict()``.

**Source:** [starlayer.graph.execution.result.Row](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L28-L95)

---

<a id="entity-starlayer-graph-execution-result-Row-asdict"></a>
### `Row.asdict`  _(method)_

```python
def asdict(self) -> dict[str, Any]
```

Map variable name to term, leaving unbound variables out.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.graph.execution.result.Row.asdict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L75-L77)

---

<a id="entity-starlayer-graph-execution-result-Row-get"></a>
### `Row.get`  _(method)_

```python
def get(self, key: Any, default: Any=None) -> Any
```

Value of a variable, or ``default`` when the name is unknown or the variable is unbound.

**Parameters:**

- `key: Any`
- `default: Any = None`

**Returns:** `Any`

**Source:** [starlayer.graph.execution.result.Row.get](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L67-L73)

---

<a id="entity-starlayer-graph-execution-result-Row-to_dict"></a>
### `Row.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

Map variable name to the term, leaving unbound variables out: a whole IRI, and a literal as a dict with its value and its datatype
or language. What ``to_json(typed=True, prefixes="full")`` writes.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.graph.execution.result.Row.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L79-L84)

---

<a id="entity-starlayer-graph-execution-result-Row-to_json"></a>
### `Row.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, typed: bool=False, prefixes: Any=False) -> str
```

The row as JSON text, with each literal as its text and each IRI abbreviated with the prefixes of the queried graph. ``typed=True``
and ``prefixes="full"`` together write what ``to_dict`` returns. (A row has no place for a prefix map, so ``True`` is the same as ``False``.)

**Parameters:**

- `indent: int | None = 2`
- `typed: bool = False`
- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Row.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L89-L95)

---

<a id="entity-starlayer-graph-bnode_align-align_blank_nodes"></a>
### `align_blank_nodes`  _(function)_

```python
def align_blank_nodes(graph: Any, to: Any, *, min_overlap: float=0.5, max_changes: int=1) -> Alignment
```

``graph`` with its blank nodes relabelled to match the blank nodes of ``to``, and the pairing that did it; see the module docstring.

``min_overlap`` (0 to 1) is how much two blank nodes that are not exactly alike must have in common to be treated as the same node: the
shared edges as a fraction of the edges of the node that has more of them. 1 pairs only nodes that are alike except for an unpaired
neighbour, and a lower value pairs more of the nodes that were edited. ``max_changes`` is how many of the larger node's edges the other may
lack, whatever the fraction: a node with three edges that loses one is 0.67 of itself, which a ``min_overlap`` of 0.75 would refuse, and
``max_changes=1`` still pairs. ``max_changes=0`` leaves it to ``min_overlap``. Nodes that are exactly alike are always paired.

``graph`` and ``to`` are ``StarLayerGraph`` objects. The result's ``graph`` is a new ``StarLayerGraph`` with the prefixes of ``graph``. A blank
node inside a triple term is handled through the RDF 1.1 basic encoding.

Raises:
    TypeError: a dataset or another kind of object.
    ValueError: ``min_overlap`` outside 0 to 1, or a negative ``max_changes``.

**Parameters:**

- `graph: Any`
- `to: Any`
- `min_overlap: float = 0.5`
- `max_changes: int = 1`

**Returns:** `Alignment`

**Source:** [starlayer.graph.bnode_align.align_blank_nodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L193-L239)

---

<a id="entity-starlayer-graph-core-as_store"></a>
### `as_store`  _(function)_

```python
def as_store(x: Any) -> ox.Store
```

The ``pyoxigraph.Store`` behind a wrapper, an ``OxigraphGraph`` view, or a bare store.

**Parameters:**

- `x: Any`

**Returns:** `ox.Store`

**Source:** [starlayer.graph.core.as_store](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L47-L56)

---

<a id="entity-starlayer-graph-imports-can_resolve_import"></a>
### `can_resolve_import`  _(function)_

```python
def can_resolve_import(iri: Any, *, imports_loader: Callable[[Any], Any | None]) -> bool
```

Whether ``imports_loader(iri)`` returns a graph (it is called once; there is no cheaper way to ask).

**Parameters:**

- `iri: Any`
- `imports_loader: Callable[[Any], Any | None]`

**Returns:** `bool`

**Source:** [starlayer.graph.imports.can_resolve_import](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/imports.py#L79-L81)

---

<a id="entity-starlayer-graph-delta-diff"></a>
### `diff`  _(function)_

```python
def diff(old: Any, new: Any) -> GraphDelta
```

The delta that turns ``old`` into ``new``: the triples only ``new`` has are added, the triples only ``old`` has are removed.

**Parameters:**

- `old: Any`
- `new: Any`

**Returns:** `GraphDelta`

**Source:** [starlayer.graph.delta.diff](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L79-L83)

---

<a id="entity-starlayer-graph-compare-isomorphic"></a>
### `isomorphic`  _(function)_

```python
def isomorphic(graph1: Any, graph2: Any) -> bool
```

True if the two graphs or datasets (``StarLayerGraph``, ``StarLayerDataset``, ``pyoxigraph.Store``) are equal up to blank-node relabelling: equal canonical N-Quads (RDFC-1.0). Datasets are compared as datasets,
graph names included; a dataset against a plain graph compares the dataset's quads with the graph's triples in the default
graph.

Raises:
    ExecutionError: kind ``"limit"``, a highly symmetric blank-node structure that the canonicaliser could not
        finish (see ``rdfc_native``).

**Parameters:**

- `graph1: Any`
- `graph2: Any`

**Returns:** `bool`

**Source:** [starlayer.graph.compare.isomorphic](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/compare.py#L37-L48)

---

<a id="entity-starlayer-graph-terms-literal"></a>
### `literal`  _(function)_

```python
def literal(value: Any, datatype: Any=None, *, lang: str | None=None, direction: str | None=None) -> ox.Literal
```

A literal from a Python value, or from text with a ``datatype`` (a ``NamedNode`` or IRI text), a language ``lang`` and a base
``direction`` (``"ltr"`` or ``"rtl"``, with ``lang``).

A ``bool`` is ``xsd:boolean``, an ``int`` ``xsd:integer``, a ``float`` ``xsd:double``, a ``Decimal`` ``xsd:decimal``, a ``datetime`` /
``date`` / ``time`` ``xsd:dateTime`` / ``xsd:date`` / ``xsd:time``, a ``str`` a plain string. A language-tagged literal has the datatype
``rdf:langString`` (``rdf:dirLangString`` with a ``direction``), so a ``datatype`` given with ``lang`` must be ``xsd:string`` or one of those;
any other raises ``ValueError``, as the datatype cannot be kept (so does a ``direction`` other than ``"ltr"`` / ``"rtl"`` or one given
without ``lang``: a wrong combination or choice of arguments). Text that is not a valid language tag or datatype IRI is a ``FormatError``
(kind ``"rdf"``, context says it is a term). A Python value with a ``datatype`` is written as its own lexical form (``literal(5, XSD.long)``).

**Parameters:**

- `value: Any`
- `datatype: Any = None`
- `lang: str | None = None`
- `direction: str | None = None`

**Returns:** `ox.Literal`

**Source:** [starlayer.graph.terms.literal](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/terms.py#L90-L130)

---

<a id="entity-starlayer-graph-terms-parse_term"></a>
### `parse_term`  _(function)_

```python
def parse_term(text: str, prefixes: Mapping[str, str] | None=None) -> Any
```

The term Turtle 1.2 text denotes: ``<http://e/x>``, ``"text"``, ``"text"@en``, ``"text"@ar--rtl``, ``"1"^^<...#integer>``, ``5``,
``true``, ``_:b0`` or a triple term ``<<( s p o )>>``. A prefixed name (``ex:alice``, ``xsd:integer`` inside a typed literal) is
resolved with ``prefixes`` (prefix to namespace IRI) and is an error without one.

A ``FormatError`` (kind ``"rdf"``, context says it is a term) for text that is not exactly one term; ``TypeError`` for a ``text`` that is not a ``str``.

**Parameters:**

- `text: str`
- `prefixes: Mapping[str, str] | None = None`

**Returns:** `Any`

**Source:** [starlayer.graph.terms.parse_term](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/terms.py#L186-L204)

---

<a id="entity-starlayer-graph-profile-profile"></a>
### `profile`  _(function)_

```python
def profile(graph: Any) -> GraphProfile
```

Profile ``graph`` (a ``StarLayerGraph`` or ``StarLayerDataset``) in one pass over its triples; a dataset's graphs are profiled one by one as well.

**Parameters:**

- `graph: Any`

**Returns:** `GraphProfile`

**Source:** [starlayer.graph.profile.profile](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L114-L137)

---

<a id="entity-starlayer-graph-rdfc-rdfc10_hash"></a>
### `rdfc10_hash`  _(function)_

```python
def rdfc10_hash(graph: Any, hash_algorithm: str='sha256') -> str
```

The hex digest of ``graph``'s canonical N-Quads text, stable under blank-node relabelling.

Raises:
    ValueError: a hash algorithm other than ``"sha256"`` or ``"sha384"``.
    ExecutionError: kind ``"limit"``, a highly symmetric blank-node structure.

**Parameters:**

- `graph: Any`
- `hash_algorithm: str = 'sha256'`

**Returns:** `str`

**Source:** [starlayer.graph.rdfc.rdfc10_hash](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/rdfc.py#L35-L42)

---

<a id="entity-starlayer-graph-config-set_default_prefixes"></a>
### `set_default_prefixes`  _(function)_

```python
def set_default_prefixes(mapping: Mapping[str, str] | None) -> None
```

Replace the global default prefixes (``None`` or an empty mapping clears them).

**Parameters:**

- `mapping: Mapping[str, str] | None`

**Returns:** `None`

**Source:** [starlayer.graph.config.set_default_prefixes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/config.py#L14-L17)

---

<a id="entity-starlayer-graph-rdfc-to_canonical_nquads"></a>
### `to_canonical_nquads`  _(function)_

```python
def to_canonical_nquads(graph: Any, hash_algorithm: str='sha256') -> str
```

The canonical N-Quads text of ``graph`` (RDFC-1.0 section 4.4.3 step 7): blank nodes labelled ``c14n0``, ``c14n1``, ...,
lines sorted. ``hash_algorithm`` is ``"sha256"`` or ``"sha384"`` (the two the specification names); it also drives the
canonical labelling.

Raises:
    ValueError: another hash algorithm.
    ExecutionError: kind ``"limit"``, a highly symmetric blank-node structure.

**Parameters:**

- `graph: Any`
- `hash_algorithm: str = 'sha256'`

**Returns:** `str`

**Source:** [starlayer.graph.rdfc.to_canonical_nquads](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/rdfc.py#L23-L32)

---

<a id="entity-starlayer-graph-terms-to_python"></a>
### `to_python`  _(function)_

```python
def to_python(term: Any) -> Any
```

The Python value of a literal: ``bool`` for ``xsd:boolean``, ``int`` for the integer types, ``Decimal`` for ``xsd:decimal``,
``float`` for ``xsd:double`` and ``xsd:float``, ``datetime`` / ``date`` / ``time`` for ``xsd:dateTime`` / ``xsd:date`` /
``xsd:time``, and the lexical form for any other datatype, a plain string and a language string.

``TypeError`` for a term that is not a literal; a ``FormatError`` (kind ``"rdf"``, context says it is a term) for a lexical form that is not valid for its
datatype (``"abc"^^xsd:integer``).

**Parameters:**

- `term: Any`

**Returns:** `Any`

**Source:** [starlayer.graph.terms.to_python](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/terms.py#L137-L167)

---

<a id="entity-starlayer-graph-imports-unresolved_imports"></a>
### `unresolved_imports`  _(function)_

```python
def unresolved_imports(g: Any) -> tuple[ox.NamedNode, ...]
```

The imports ``g`` declares that are not satisfied as it is: an ``owl:imports`` IRI that is not a subject of any triple in ``g``, not a
built-in ontology (``is_builtin_import``) and not the ``owl:versionIRI`` of a present ontology. Deduplicated, sorted by IRI (the same order as ``ExecutionError.unresolved``), ``()``
when every import is satisfied. Loads nothing; an application reads it after ``resolve_imports()`` raised (or before) to decide what to
load, and may call again. ``FormatError`` kind ``"owl"`` for an ``owl:imports`` object that is not an IRI.

**Parameters:**

- `g: Any`

**Returns:** `tuple[ox.NamedNode, ...]`

**Source:** [starlayer.graph.imports.unresolved_imports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/imports.py#L112-L117)

---

## `starlayer.sparql`

[Back to overview](api-overview.generated.md#starlayersparql)

<a id="entity-starlayer-sparql-check-QueryCheck"></a>
### `QueryCheck`  _(class)_

What ``check_query`` found: the query ``form`` (``None`` when the text does not parse) and every ``problems`` entry.

**Source:** [starlayer.sparql.check.QueryCheck](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L45-L64)

---

<a id="entity-starlayer-sparql-check-QueryCheck-errors"></a>
### `QueryCheck.errors`  _(method)_

```python
def errors(self) -> tuple[QueryProblem, ...]
```

The problems that make the text wrong.

**Returns:** `tuple[QueryProblem, ...]`

**Source:** [starlayer.sparql.check.QueryCheck.errors](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L52-L54)

---

<a id="entity-starlayer-sparql-check-QueryCheck-ok"></a>
### `QueryCheck.ok`  _(method)_

```python
def ok(self) -> bool
```

True when there is no error; warnings do not count.

**Returns:** `bool`

**Source:** [starlayer.sparql.check.QueryCheck.ok](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L62-L64)

---

<a id="entity-starlayer-sparql-check-QueryCheck-warnings"></a>
### `QueryCheck.warnings`  _(method)_

```python
def warnings(self) -> tuple[QueryProblem, ...]
```

The problems that leave the text legal.

**Returns:** `tuple[QueryProblem, ...]`

**Source:** [starlayer.sparql.check.QueryCheck.warnings](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L57-L59)

---

<a id="entity-starlayer-sparql-check-QueryProblem"></a>
### `QueryProblem`  _(class)_

One finding about a query text.

``kind`` is ``"syntax"`` (outside the grammar), ``"prefix"`` (a prefix the text does not declare: a warning when no ``prefixes`` were given, else an error), ``"version"`` (a ``VERSION``
directive the text contradicts, or an unknown one), ``"engine"`` (Oxigraph rejected it) or ``"shape"``
(a finding of the ``sqe:`` shapes, such as a variable that is never bound). ``severity`` is ``"error"`` or ``"warning"``: a
warning is legal SPARQL that is probably a mistake. ``line`` and ``column`` (1-based) are known for syntax and prefix findings.

**Source:** [starlayer.sparql.check.QueryProblem](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L27-L40)

---

<a id="entity-starlayer-sparql-check-check_query"></a>
### `check_query`  _(function)_

```python
def check_query(text: str, prefixes: Mapping[str, str] | None=None, *, custom_functions: Mapping[Any, Any] | None=None, custom_aggregate_functions: Mapping[Any, Any] | None=None) -> QueryCheck
```

Check ``text`` as a SPARQL 1.2 query or update: the grammar, its ``VERSION`` directive, the ``sqe:`` shapes and, for a query,
Oxigraph, which has the last word on what it accepts.

``prefixes`` (prefix to namespace, such as ``graph.prefixes``) are taken as declared before the text. Without them an undeclared
prefix is a warning, since the graph the text runs against may declare it; with them it is an error. Oxigraph runs the query on an
empty graph, so ``custom_functions`` and ``custom_aggregate_functions`` (as for ``query()``) must name the functions the text calls.
An update, a query with a ``SERVICE`` clause (which would send the request) and a text with an undeclared prefix are not run.

**Parameters:**

- `text: str`
- `prefixes: Mapping[str, str] | None = None`
- `custom_functions: Mapping[Any, Any] | None = None`
- `custom_aggregate_functions: Mapping[Any, Any] | None = None`

**Returns:** `QueryCheck`

**Source:** [starlayer.sparql.check.check_query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L178-L207)

---

<a id="entity-starlayer-sparql-syntax_tree-sparql_to_tree"></a>
### `sparql_to_tree`  _(function)_

```python
def sparql_to_tree(text: str, tree_graph: Any=None, root: Any=None, *, base: str | None=None) -> tuple[Any, Any]
```

Encode SPARQL query text, SPARQL Update text or SRL rule-set text as RDF.

The kind of text is found by trying the SPARQL query grammar, then the update grammar (when the text starts, after its prologue,
with an update keyword, or holds only a prologue), then SRL (when it starts with ``RULE``, ``DATA`` or ``IMPORTS``). A query
gives an ``sqe:`` tree, an update an ``sqe:UpdateRequest`` tree and a rule set an ``srl:RuleSet`` tree. Text that no grammar
reads is reported with the error of the grammar that read furthest into it.

Any text a grammar understands gives a tree, even one that breaks the shapes (an unbound projected variable, an unbound head
variable): nothing is validated here, so text with problems can still be loaded and fixed. Call :func:`validate_sparql_tree`
on the tree to report those problems, and again after editing a tree directly.

A query may hold IRIs that are not absolute (``<s>`` with no ``BASE``) or other text an RDF term cannot be: the tree
keeps each as an opaque stand-in IRI (``urn:starlayer:invalid-iri:...``) that :func:`tree_to_sparql` turns back into the
original text. A store rewrites some literal lexical forms (``"007"^^xsd:integer`` becomes ``"7"``).

Text that holds only a prologue (``PREFIX``, ``BASE``, ``VERSION``, comments) or nothing at all is an update request with no
operation: it loads as an empty ``sqe:UpdateRequest``, and :func:`tree_to_sparql` writes back its prologue (or an empty
string), which loads again as the same empty request.

**Parameters:**

- `text: str` - The SPARQL query, SPARQL Update or SRL text to encode.
- `tree_graph: Any = None` - The graph to add the tree to: a ``StarLayerGraph`` (pyoxigraph terms), or an rdflib graph (filled with rdflib terms; rdflib is then needed). Defaults to a fresh ``StarLayerGraph``. A graph may hold several trees; give each its own ``root`` to tell them apart.
- `root: Any = None` - The node to use as the root of the tree: any ``NamedNode`` or ``BlankNode``. Defaults to a fresh blank node. An IRI makes the tree findable by that identity later.
- `base: str | None = None` - The base IRI for relative IRIs in the text, whichever kind it is.

**Returns:** `tuple[Any, Any]` - A ``(tree_graph, root)`` tuple, the tree not checked against the shapes; with no ``tree_graph`` given, a ``StarLayerGraph`` and a pyoxigraph ``root``.

**Source:** [starlayer.sparql.syntax_tree.sparql_to_tree](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/syntax_tree.py#L35-L110)

---

<a id="entity-starlayer-sparql-syntax_tree-tree_to_sparql"></a>
### `tree_to_sparql`  _(function)_

```python
def tree_to_sparql(tree_graph: Any, root: Any=None) -> str
```

Write a tree made by :func:`sparql_to_tree` back as text: SPARQL query text, SPARQL Update text or SRL rule-set text by the
class of ``root`` (``sqe:SelectQuery`` and the other query forms, ``sqe:UpdateRequest``, ``srl:RuleSet``). A query is written
with the ``PREFIX`` declarations kept on its root wherever one matches. Run the text with ``StarLayerGraph.query()`` or
``update()``.

**Parameters:**

- `tree_graph: Any` - The graph that holds the tree.
- `root: Any = None` - The root node to write. It may be left out only when the graph holds exactly one root (one ``sqe:Query``, ``sqe:UpdateRequest`` or ``srl:RuleSet``).

**Returns:** `str` - The text.

**Source:** [starlayer.sparql.syntax_tree.tree_to_sparql](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/syntax_tree.py#L124-L164)

---

<a id="entity-starlayer-sparql-syntax_tree-validate_sparql_tree"></a>
### `validate_sparql_tree`  _(function)_

```python
def validate_sparql_tree(tree_graph: Any) -> ValidationReport
```

Validate a tree made by :func:`sparql_to_tree`, or an LLM- or UI-authored one not yet decoded, against the shapes of its
vocabulary, and run the checks the shapes cannot state.

A graph with ``sqe:`` trees (queries, updates) is checked against the ``sqe:`` shapes; when they conform, each query is
written out with :func:`tree_to_sparql` and checked as ``check_query`` does: the text must be in the grammar, agree with its
``VERSION`` and run on an empty graph in Oxigraph, which has the last word on what it accepts. A query with a ``SERVICE``
pattern (which would send the request) and an update are not run. A structurally broken tree may not write out, so it is left to
the shapes. Oxigraph runs the query without any custom function, so a query that calls an extension function is rejected here;
``check_query`` takes ``custom_functions`` for that.

A graph with ``srl:`` trees (rule sets) is checked against the ``srl:`` shapes, which cover the structure and the spec's
section 4.2 well-formedness conditions (an unbound head, filter or assignment variable, a ``SET`` or aggregation variable
that is already bound, and so on; each is an ``sh:Violation`` whose focus node is the offending element). Two things shapes
cannot say are added when the structure conforms: that the rules can be ordered (section 4.4) is an ``sh:Violation`` with the
``srl:RuleSet`` node as its focus node, and an ``IMPORTS`` entry that is not resolved is an ``sh:Warning``, which does not make
the report non-conforming.

A graph with both kinds is checked as each, and the results are merged in one report. A graph with neither is checked
as an ``sqe:`` graph.

Goes through ``starlayer.shacl`` (the native SHACL 1.2 engine): a tree may embed genuine RDF 1.2 content (a triple term).

**Parameters:**

- `tree_graph: Any` - The tree graph (a ``StarLayerGraph``) to validate.

**Returns:** `ValidationReport` - The ``ValidationReport`` ``starlayer.shacl.validate()`` gives, with the engine and ordering findings added; it is not iterable, so read ``conforms``, ``report_text`` and the rest by name.

**Source:** [starlayer.sparql.syntax_tree.validate_sparql_tree](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/syntax_tree.py#L167-L211)

---

## `starlayer.shacl`

[Back to overview](api-overview.generated.md#starlayershacl)

<a id="entity-starlayer-shacl-candidates-Candidates"></a>
### `Candidates`  _(class)_

What a field can be offered.

``kind`` is ``"list"`` (a closed list: ``sh:in`` or ``sh:hasValue``), ``"instances"`` (the nodes of ``sh:class`` or ``sh:rootClass``)
or ``"open"`` (nothing to list: a datatype or node kind only). ``values`` are the terms in a stable order (IRIs by text, then
blank nodes, then literals by lexical form and datatype), empty for ``"open"``. ``closed`` is True when only a member of ``values``
is allowed. ``entry`` is what can be typed when it is not closed: the ``sh:datatype`` IRIs, else the ``sh:nodeKind`` IRIs.

**Source:** [starlayer.shacl.candidates.Candidates](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/candidates.py#L17-L28)

---

<a id="entity-starlayer-errors-ExecutionError"></a>
### `ExecutionError`  _(class)_

Running failed: for SHACL the shapes graph is fine, for OWL-DL reasoning the input is fine and the reasoner timed out, found
the data inconsistent or could not run. Not a ``ShapeError`` and not a ``ValueError``: a handler for a wrong shapes graph (or a
bad argument) must not swallow it.

One class; ``kind`` says what failed (a plain string, one of ``KINDS``: the mapping of every kind to its meaning). ``kind`` names the cause
and never changes with the path the error travels: an expression that cannot be evaluated is ``"expression"`` whether
``validate()`` or a rule met it, and ``"rule"`` is only for a failure that is about the rule itself. Where it happened (which
rule, shape, focus node or call) is ``context`` (a short string, default ``None``) and is also in the message, so ``str(error)``
stays the whole text and a program reads ``context`` alone.

``unresolved`` (default ``()``, keyword-only) is the tuple of import IRIs (``NamedNode``) that were not resolved: set for kind ``"import"``
only, so an application can load them and call again (``starlayer.graph.unresolved_imports`` asks the same of a graph).

Catch ``ExecutionError`` and test ``error.kind``; ``reraise_unless`` does the test inside a clause.

**Source:** [starlayer.errors.ExecutionError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L139-L188)

---

<a id="entity-starlayer-errors-ExecutionError-report_url"></a>
### `ExecutionError.report_url`  _(method)_

```python
def report_url(self) -> str | None
```

``ISSUES_URL`` for kind ``"internal"`` (a bug in StarLayer: the message says so and an application can show the link), else ``None``.

**Returns:** `str | None`

**Source:** [starlayer.errors.ExecutionError.report_url](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L183-L185)

---

<a id="entity-starlayer-shacl-form-FormAlert"></a>
### `FormAlert`  _(class)_

An alert a shape declares with ``shui:alert`` (SHACL UI, Declaring Alerts): ``text`` is one literal of the alert's values, chosen as ``Form.languages``
says, ``severity`` its ``shui:alertSeverity`` (``sh:Info`` without one) and ``shape`` the shape that declares it. A field has the alerts of each of its
property shapes, and the form those of its node shape; an alert has no condition, it is shown whenever its field or form is.

**Source:** [starlayer.shacl.form.FormAlert](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L121-L128)

---

<a id="entity-starlayer-shacl-form-FormChoice"></a>
### `FormChoice`  _(class)_

One value a field offers: ``term`` and its ``label`` (one literal, chosen as the value labels of ``starlayer.shacl.ui.labels`` say). A field's ``choices`` are the members of
its ``sh:in`` (the field is limited to them) and its ``suggested`` the ``shui:suggestedValues`` (offered, not limiting); a member that the field's constraints would refuse is left out.

**Source:** [starlayer.shacl.form.FormChoice](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L111-L116)

---

<a id="entity-starlayer-shacl-form-FormField"></a>
### `FormField`  _(class)_

One field of a form: a :class:`WidgetField` (``path``, ``property_shapes``, ``multi``, ``default_widget``, ``value_dependence``,
``value_widgets`` and ``widget_for``, as ``select_widgets`` gives them) with what a form needs besides.

``path`` is the text of the path as the shapes graph writes it, in Turtle (``ex:name``, ``( ex:address ex:city )``), and ``path_term`` the
``sh:path`` term (a blank node for a complex path; ``editable`` is False then, see below). ``property_shapes`` are all the contributing
property shapes in the order described in the module docstring. ``name`` is the label of the
field and ``description`` its description, each one literal chosen as ``Form.languages`` says (label and language resolution: ``starlayer.shacl.ui.labels``); a
field always has a name, from its path when no shape names it. ``order`` is the
first shape's ``sh:order`` (else ``shui:defaultOrder``, else None) as a float; ``group`` and ``group_order`` are its ``sh:group`` and that
group's ``sh:order`` (else ``shui:defaultOrder``). ``default_widget`` and ``value_widgets`` are the widget for the form's role
(``select_widgets``): in a blank form (``build_form``) ``value_dependence`` says whether the values will matter (``"none"``: the default
is final; ``"unchecked"``: some value may get another widget), in a populated one the values were checked. ``multi`` is None in a blank
form, else True when the field has more than one value. ``values`` are in the order stored, inferred, computed, default; inside one
source IRIs by text, then blank nodes, then literals by lexical form and datatype, then triple terms; none in a blank form.

``value_form`` is ``"single"``, ``"list"`` or ``"single-or-list"`` (``value_form()`` of the first shape). ``editable`` is true for
the role ``"editor"`` when the path is a predicate or an inverse predicate; a complex path (sequence, alternative, repeat, inverse
of one) is read through ``path_values`` and its field is included, with every value not editable and the reason ``"path"``, so an
app that cannot edit it filters on ``editable``. ``candidates`` is None unless the form was built with ``suggestions=True``, and then ``candidate_labels`` is ``{candidate: label}``;
``nested_form`` is the node shape of the nested form the field shows its values in (``sh:node``, when the field's widget is ``shui:DetailsEditor`` or ``shui:DetailsViewer``), else None, and
``multi_widget`` the widget that takes every value of the field at once (a multi widget such as ``shui:ValueTableViewer``: it is also the ``default_widget``), else None.
``choices`` are the members of the field's ``sh:in`` (None when it has none) and ``suggested`` the ``shui:suggestedValues`` of the shape, each a :class:`FormChoice` in list order with its label; a member that
the field's constraints would refuse is left out of both (a count such as ``sh:minCount 2`` is not about one value and is not held against it), and they are not candidates. ``errors`` are the report's
results for this node and path, None of them when no report was passed. ``secondary``: a property shape says ``stsh:secondary
true``.

**Source:** [starlayer.shacl.form.FormField](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L141-L212)

---

<a id="entity-starlayer-shacl-form-FormField-check"></a>
### `FormField.check`  _(method)_

```python
def check(self, value: Any) -> ValueCheck
```

Whether ``value`` would be accepted for this field of the node: ``check_value()`` on the first contributing property shape,
on demand (nothing is computed up front). A ``ValueError`` for a field with no property shape (one made by hand), and a
form with no focus node (``load_data`` first).

**Parameters:**

- `value: Any`

**Returns:** `ValueCheck`

**Source:** [starlayer.shacl.form.FormField.check](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L193-L212)

---

<a id="entity-starlayer-shacl-form-FormGroup"></a>
### `FormGroup`  _(class)_

A group of the form (SHACL UI, Grouping, Ordering, and Layout Hints): ``group`` is the ``sh:PropertyGroup`` (None for the collapsed group of secondary
fields); ``label`` and ``description`` are one literal each, chosen as ``Form.languages`` says; ``order`` its ``sh:order`` (else ``shui:defaultOrder``);
``items`` its fields and the groups nested in it with ``shui:parentGroup``, in one sequence by order, then label. ``collapsed`` is True for the one
group that holds the ``stsh:secondary`` fields of the form, last, with no group and no label.

**Source:** [starlayer.shacl.form.FormGroup](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L217-L233)

---

<a id="entity-starlayer-shacl-form-FormGroup-fields"></a>
### `FormGroup.fields`  _(method)_

```python
def fields(self) -> tuple[FormField, ...]
```

The fields of the group and of the groups nested in it, in order.

**Returns:** `tuple[FormField, ...]`

**Source:** [starlayer.shacl.form.FormGroup.fields](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L231-L233)

---

<a id="entity-starlayer-shacl-form-FormTemplate"></a>
### `FormTemplate`  _(class)_

The form of one node shape as ``_assemble`` builds it (the template of a :class:`StarForm`, and each entry of its ``nested_forms``): ``items`` the fields its ``sh:property`` values describe and the groups they are in,
in one sequence by order (SHACL UI: groups and the fields that are in no group are ordered together, those with no order last, ties by label).
``label`` is the node shape's label, ``alerts`` its ``shui:alert`` values, ``node_label`` the label of the focus node and ``languages`` the language
list labels were chosen by. ``focus_node`` is None for the template (every field, no values, ``multi`` None) and the node for an assembly read for
``StarForm.load_data``. Predicates of the node that no property shape covers are not part of the form (the shapes decide what the form shows; a
``sh:closed`` violation is a ``node_errors`` result). ``notes`` say what was left out or ignored. The results of a report are on the field and the value
they are about; ``node_errors`` are those about the node that no field takes (no ``sh:resultPath``, or a path no field has) and ``form_errors`` those
about any other focus node.

**Source:** [starlayer.shacl.form.FormTemplate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L268-L310)

---

<a id="entity-starlayer-shacl-form-FormTemplate-fields"></a>
### `FormTemplate.fields`  _(method)_

```python
def fields(self) -> tuple[FormField, ...]
```

The fields of the form in order, those in groups too.

**Returns:** `tuple[FormField, ...]`

**Source:** [starlayer.shacl.form.FormTemplate.fields](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L294-L296)

---

<a id="entity-starlayer-shacl-form-FormTemplate-groups"></a>
### `FormTemplate.groups`  _(method)_

```python
def groups(self) -> tuple[FormGroup, ...]
```

Every group of the form, the nested ones too, in order.

**Returns:** `tuple[FormGroup, ...]`

**Source:** [starlayer.shacl.form.FormTemplate.groups](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L299-L310)

---

<a id="entity-starlayer-shacl-form-FormValue"></a>
### `FormValue`  _(class)_

One value of a field.

``source`` is ``"stored"`` (the data graph), ``"inferred"`` (found only in ``inferred_graph``), ``"computed"`` (``sh:values``) or
``"default"`` (``sh:defaultValue``, only when the field has no stored value: a suggestion, never a stored value). ``editable`` is
True only for a stored value of an editable field. ``reason`` is None when editable, else the first that holds of ``"role"``
(the form is a viewer's), ``"path"`` (the field's path is not a predicate or an inverse predicate), or the value's own ``source`` for an inferred, computed or default value.

``members`` is for a field whose ``value_form`` is ``"list"`` or ``"single-or-list"``: when ``term`` heads a well-formed RDF list
(``rdf:nil`` is the empty list) they are its members in the list's own order, else None. ``term`` stays the list head, one value. ``errors`` are the
results of a report passed to ``load_data`` that are about this value of the field (``sh:value`` is the term). ``label`` is the label to show for the value, one
literal (Value Node Labels, ``starlayer.shacl.ui.labels``): a literal is its own text, an IRI or a blank node is labelled from the data as the draft says.

``form_data`` is set when the value is a node the field shows as a nested form (``FormField.nested_form``): the :class:`StarFormData` of that node; the node itself (a term) when its data is
already in the form above (a loop, or the same node twice); ``DEPTH_LIMIT`` when ``load_data`` stopped at ``max_depth``. None for a value that is not shown nested.

**Source:** [starlayer.shacl.form.FormValue](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L83-L106)

---

<a id="entity-starlayer-errors-FormatError"></a>
### `FormatError`  _(class)_

Text or data is malformed: SPARQL text, an ``sqe:`` tree, a ``VERSION`` declaration, and in later stages SRL, RDF documents,
terms, Manchester syntax and OWL-in-RDF. Not a ``ValueError``, ``SyntaxError`` or ``SyntaxError`` subclass.

One class; ``kind`` says what is malformed (one of ``KINDS``) and never changes with the path the error travels. ``context`` is where
it was found (a short string, default ``None``). ``why`` is the reason without the position (default: the message); ``line`` and
``col`` (1-based) and ``pos`` (a 0-based offset) are ``None`` unless the code that raised it knew them: they are never read out of
an engine's message. ``message`` defaults to ``why``.

**Source:** [starlayer.errors.FormatError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L195-L228)

---

<a id="entity-starlayer-shacl-engine-meta_scope-MetaScope"></a>
### `MetaScope`  _(class)_

What a meta check covers. ``full``: the whole graph (``nodes`` is then empty); otherwise ``nodes`` are the focus nodes the
check ran on. ``reasons`` say why, in a stable order (for a full check, the triples that forced it; for a scoped one, the count
of nodes by origin; "new" are subjects the edit declares that the graph did not have, whose type triple is local).

**Source:** [starlayer.shacl.engine.meta_scope.MetaScope](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/engine/meta_scope.py#L29-L36)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff"></a>
### `ReportDiff`  _(class)_

The difference between two validations of the same data: ``added`` results are in the new report only, ``fixed`` ones in the old
report only, ``unchanged`` ones in both (taken from the new report).

**Source:** [starlayer.shacl.report_results.ReportDiff](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L215-L248)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_dict"></a>
### `ReportDiff.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

``added``, ``fixed`` and ``unchanged``, each a list of results as ``ReportResult.to_dict`` writes them. ``to_json(typed=True,
prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L223-L226)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_json"></a>
### `ReportDiff.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The difference as JSON text for reading, IRIs abbreviated with the prefixes of the report graphs; ``prefixes=True`` adds the
prefix map, and ``typed=True`` with ``prefixes="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L234-L237)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_table"></a>
### `ReportDiff.to_table`  _(method)_

```python
def to_table(self, prefixes: Any=False) -> str
```

The results as aligned text for reading, one line each, with a first column ``change`` that says ``added``, ``fixed`` or ``unchanged``; the other columns are those of
``ValidationReport.to_table()``. IRIs are abbreviated with the prefixes of the report graph; ``prefixes="full"`` writes them whole.

**Parameters:**

- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L239-L248)

---

<a id="entity-starlayer-shacl-report_results-ReportResult"></a>
### `ReportResult`  _(class)_

One ``sh:ValidationResult`` of a report, read into plain fields.

``node`` is the result node in the report graph. ``path`` is the ``sh:resultPath`` term as written (a blank node for a complex
path), ``None`` for a result about the node itself. ``value`` is only meaningful when ``has_value`` is true: a result such as
``sh:minCount`` has no value, which is different from a value that is ``None``. ``severity`` is ``sh:Violation`` when the result
names none. ``messages`` and ``annotations`` are in a stable order. ``details`` are the nested ``sh:detail`` results, which are
not results of the report on their own. ``focus``, ``component`` and ``source_shape`` are ``None`` only for a hand-written
result that lacks them.

**Source:** [starlayer.shacl.report_results.ReportResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L59-L143)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-identity"></a>
### `ReportResult.identity`  _(method)_

```python
def identity(self) -> tuple
```

What makes two results the same mistake: the node, field and value it is about, the constraint and the severity; not the
result node's label and not the message text.

**Returns:** `tuple`

**Source:** [starlayer.shacl.report_results.ReportResult.identity](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L125-L128)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-severity_name"></a>
### `ReportResult.severity_name`  _(method)_

```python
def severity_name(self) -> str
```

``"Violation"``, ``"Warning"``, ``"Info"``, ``"Debug"`` or ``"Trace"``; the IRI text for a user-defined severity.

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportResult.severity_name](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L121-L123)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-to_dict"></a>
### `ReportResult.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole result as plain Python values: whole IRIs, each literal as a dict with its datatype or language, and the blank-node
labels (the result's own node, and a blank source shape or constraint), which differ between runs. ``to_json(typed=True, prefixes="full")``
writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.report_results.ReportResult.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L83-L87)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-to_json"></a>
### `ReportResult.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The result as JSON text for reading, IRIs abbreviated with the prefixes of the report graph. ``prefixes=True`` adds a ``"prefixes"``
entry saying what the ones used stand for; ``typed=True`` and ``prefixes="full"`` together write what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportResult.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L115-L118)

---

<a id="entity-starlayer-shacl-results-RulesResult"></a>
### `RulesResult`  _(class)_

Result of ``apply_rules()``: what the rules produced, and nothing else (nothing is validated).

The rules run on an overlay over the caller's data, which is neither copied nor changed.

``inferred_graph`` is strictly the SHACL 1.2 Inference Rules spec's own "inference graph": only the triples rule execution
produced (shape-attached ``sh:rule``, global ``sh:SPARQLRule`` / ``sh:RuleSet``, and ``sh:sourceRule`` provenance reifiers when
asked for). It holds neither the base triples nor anything an entailment regime (``sh:entailment`` or ``inference=``) added:
entailment only lets the rules match correctly and is never persisted into the result.

**Source:** [starlayer.shacl.results.RulesResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L190-L201)

---

<a id="entity-starlayer-shacl-save-SaveResult"></a>
### `SaveResult`  _(class)_

What ``StarForm.save()`` (and ``changes()``, which writes nothing) did: ``saved`` (the change was written), ``ok`` (the check allowed it), ``report`` (the validation report
of the check, None for ``check="none"``), and the triples ``deleted`` and ``inserted``, as ``(subject, predicate, object)`` terms.

**Source:** [starlayer.shacl.save.SaveResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/save.py#L38-L71)

---

<a id="entity-starlayer-shacl-save-SaveResult-to_dict"></a>
### `SaveResult.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

Everything above as plain Python values: whole IRIs and typed literals, the triples as ``[subject, predicate, object]`` and the
``report`` as ``ValidationReport.to_dict`` writes it (``None`` for ``check="none"``). ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.save.SaveResult.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/save.py#L49-L52)

---

<a id="entity-starlayer-shacl-save-SaveResult-to_json"></a>
### `SaveResult.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The result as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefixes=True`` adds the prefix
map, and ``typed=True`` with ``prefixes="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.save.SaveResult.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/save.py#L68-L71)

---

<a id="entity-starlayer-shacl-search-SearchResult"></a>
### `SearchResult`  _(class)_

One page of a search: ``values`` (the nodes of this page), ``more`` (another page follows), ``offset`` and ``limit`` (the page; the next one starts at ``offset + limit``),
``total`` (how many nodes match, None when that cannot be counted), ``too_many`` (more than ``max_candidates`` were left after the search text: no values, ask the user to narrow the
search) and ``too_short`` (the search reads a remote endpoint and the text is shorter than three characters: nothing was sent). ``search`` and ``language`` are what the result answers, so a front end can drop an answer that no
longer matches what the user typed.

**Source:** [starlayer.shacl.search.SearchResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L74-L113)

---

<a id="entity-starlayer-shacl-search-SearchResult-to_dict"></a>
### `SearchResult.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The result as plain Python values, with whole IRIs and typed literals. ``too_many`` and ``too_short`` are there only when true. ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.search.SearchResult.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L91-L93)

---

<a id="entity-starlayer-shacl-search-SearchResult-to_json"></a>
### `SearchResult.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The result as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefixes=True`` adds the prefixes used; ``typed=True`` with ``prefixes="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.search.SearchResult.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L109-L113)

---

<a id="entity-starlayer-shacl-search-SearchValue"></a>
### `SearchValue`  _(class)_

One node a search returns: its ``term``, its ``label`` (one literal, chosen by the form's label and language rules) and, for a literal that has one, its ``language`` tag.

**Source:** [starlayer.shacl.search.SearchValue](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L65-L70)

---

<a id="entity-starlayer-errors-ShapeError"></a>
### `ShapeError`  _(class)_

The shapes graph (a shape, a rule, a rules graph) or its setup is wrong or asks for something unsupported (the W3C suite's
``sht:Failure`` cases), found by anyone.

One class; ``kind`` says who found it (a plain string, one of ``KINDS``: the mapping of every kind to its meaning) and never
changes with the path the error travels. ``context`` (default ``None``) is a short string for where it was found, such as
``"sh:rule ex:R1"``; a handler that knows the place sets it and keeps the class and kind. The message carries the same text, so
``str(error)`` is enough for a person and ``context`` is there for a program.

For kind ``"meta"`` (the meta check found the shapes graph invalid; the message says which shape and property each problem is
about) ``problems`` has one line per result, ``report_text`` is the full validation report of the check and ``report_graph`` the
same report as a graph, for a caller that shows each result next to its focus node. ``scope`` is the ``MetaScope`` the failed
check used (``None`` for an error raised elsewhere), so a caller can tell a narrow check from a full one. For kind ``"compile"``
these keep their defaults (``()``, ``""``, ``None``, ``None``).

Catch ``ShapeError`` and test ``error.kind``; ``reraise_unless`` does the test inside a clause.

**Source:** [starlayer.errors.ShapeError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L93-L130)

---

<a id="entity-starlayer-shacl-form-StarForm"></a>
### `StarForm`  _(class)_

The form of one node shape: the template (fields, groups, labels, alerts, widgets) and, once ``load_data`` has run, the data of one node.

``processor.build_form(node_shape, role=...)`` makes one. The template does not depend on a node and relies on the shapes graph not changing;
``refresh()`` builds it again after the shapes graph or the scoring graph changed. ``data`` is None until ``load_data(id)`` reads one node of the data
graph, and a later ``load_data`` replaces ``data`` (a :class:`StarFormData` already held is unchanged). The template is also read through ``node_shape``,
``role``, ``label``, ``alerts``, ``languages``, ``notes``, ``items`` (fields and groups in one sequence), ``fields``, ``groups`` and ``field(path)``; its
fields hold no values. ``to_json()`` is the whole form (template and data) as JSON text.

**Source:** [starlayer.shacl.form.StarForm](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1152-L1479)

---

<a id="entity-starlayer-shacl-form-StarForm-alerts"></a>
### `StarForm.alerts`  _(method)_

```python
def alerts(self) -> tuple[FormAlert, ...]
```

**Returns:** `tuple[FormAlert, ...]`

**Source:** [starlayer.shacl.form.StarForm.alerts](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1184-L1185)

---

<a id="entity-starlayer-shacl-form-StarForm-changes"></a>
### `StarForm.changes`  _(method)_

```python
def changes(self, data: Any | None=None, *, check: str='node') -> SaveResult
```

What ``save()`` would do, and whether the check allows it, without writing anything: the triples to delete and to insert, worked out from ``data`` (the working copy, or the JSON of it that
the front end hands back) against what ``load_data`` read, and the check at the level ``check`` says (``"node"``, ``"graph"`` or ``"none"``). ``saved`` is always False.

**Parameters:**

- `data: Any | None = None`
- `check: str = 'node'`

**Returns:** `SaveResult`

**Source:** [starlayer.shacl.form.StarForm.changes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1379-L1384)

---

<a id="entity-starlayer-shacl-form-StarForm-default_namespace"></a>
### `StarForm.default_namespace`  _(method)_

```python
def default_namespace(self) -> str | None
```

The namespace for the IRIs of new nodes, for a front end to use: the call's, else the configuration's ``shui:defaultNamespace``.

**Returns:** `str | None`

**Source:** [starlayer.shacl.form.StarForm.default_namespace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1222-L1224)

---

<a id="entity-starlayer-shacl-form-StarForm-default_order"></a>
### `StarForm.default_order`  _(method)_

```python
def default_order(self) -> float | None
```

The order of the fields and groups that have no ``sh:order``: the call's, else the configuration's ``shui:defaultOrder``; None when neither says.

**Returns:** `float | None`

**Source:** [starlayer.shacl.form.StarForm.default_order](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1217-L1219)

---

<a id="entity-starlayer-shacl-form-StarForm-field"></a>
### `StarForm.field`  _(method)_

```python
def field(self, path: Any) -> FormField | None
```

The field for ``path``: a ``sh:path`` term or predicate IRI, a field's ``path`` text (Turtle), its canonical key, or the same path in SPARQL; None when there is none.

**Parameters:**

- `path: Any`

**Returns:** `FormField | None`

**Source:** [starlayer.shacl.form.StarForm.field](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1250-L1252)

---

<a id="entity-starlayer-shacl-form-StarForm-fields"></a>
### `StarForm.fields`  _(method)_

```python
def fields(self) -> tuple[FormField, ...]
```

The fields of the template in order, those in groups too.

**Returns:** `tuple[FormField, ...]`

**Source:** [starlayer.shacl.form.StarForm.fields](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1241-L1243)

---

<a id="entity-starlayer-shacl-form-StarForm-groups"></a>
### `StarForm.groups`  _(method)_

```python
def groups(self) -> tuple[FormGroup, ...]
```

Every group of the template, the nested ones too, in order.

**Returns:** `tuple[FormGroup, ...]`

**Source:** [starlayer.shacl.form.StarForm.groups](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1246-L1248)

---

<a id="entity-starlayer-shacl-form-StarForm-items"></a>
### `StarForm.items`  _(method)_

```python
def items(self) -> tuple[FormField | FormGroup, ...]
```

**Returns:** `tuple[FormField | FormGroup, ...]`

**Source:** [starlayer.shacl.form.StarForm.items](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1237-L1238)

---

<a id="entity-starlayer-shacl-form-StarForm-label"></a>
### `StarForm.label`  _(method)_

```python
def label(self) -> Any | None
```

The label of the node shape.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarForm.label](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1179-L1181)

---

<a id="entity-starlayer-shacl-form-StarForm-label_preference"></a>
### `StarForm.label_preference`  _(method)_

```python
def label_preference(self) -> tuple[Any, ...] | None
```

The properties that label a field, a group or a value, in order of preference: the call's, else the ``shui:labelPreference`` of the configuration; None when neither says.

**Returns:** `tuple[Any, ...] | None`

**Source:** [starlayer.shacl.form.StarForm.label_preference](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1212-L1214)

---

<a id="entity-starlayer-shacl-form-StarForm-languages"></a>
### `StarForm.languages`  _(method)_

```python
def languages(self) -> tuple[str, ...]
```

**Returns:** `tuple[str, ...]`

**Source:** [starlayer.shacl.form.StarForm.languages](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1188-L1189)

---

<a id="entity-starlayer-shacl-form-StarForm-load_data"></a>
### `StarForm.load_data`  _(method)_

```python
def load_data(self, focus_node: Any, *, data_graph: Any | None=None, report: Any | None=None, max_depth: int=DEFAULT_MAX_DEPTH, other_properties: bool=False) -> StarFormData
```

Read ``focus_node`` from the data graph (the processor's, or ``data_graph``) into ``data``, replacing the data held, and return it.

The node shape works as if it targeted the node, so the form is the same whether or not the node conforms to it. ``report`` (a ``ValidationReport``
or a report graph; nothing is validated) puts its results on the node, a field or a value. A field of the template has an entry, in the template's order,
unless it is not for the node (a node expression of ``shui:hidden``, ``stsh:formHeldBy`` or ``stsh:formOnlyFor`` hides it): then it is left out.

A value that is a node shown as a nested form (``FormField.nested_form``) carries that node's data in ``FormValue.form_data``, down to ``max_depth`` forms (the top form is 1, the
default is 3): below it ``form_data`` is ``DEPTH_LIMIT``, and a node whose data is already in the form (a loop, or the same node twice) is just the node. Inside a read-only field
the whole nested form is read-only.

``other_properties=True`` adds a field, after the template's, for each predicate the node has that no field of the template covers (the shapes
still decide what the form is; this shows the rest of the node). Each is a field with no constraints, the default widget of the scoring, its values editable
as for any simple path, ``other`` True, and a ``name`` and ``default_widget`` of its own, since the template has no field to carry them. They are in the form of the top node only,
not of nested forms, in the order of the predicates' IRIs.

**Parameters:**

- `focus_node: Any`
- `data_graph: Any | None = None`
- `report: Any | None = None`
- `max_depth: int = DEFAULT_MAX_DEPTH`
- `other_properties: bool = False`

**Returns:** `StarFormData`

**Source:** [starlayer.shacl.form.StarForm.load_data](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1255-L1284)

---

<a id="entity-starlayer-shacl-form-StarForm-max_candidates"></a>
### `StarForm.max_candidates`  _(method)_

```python
def max_candidates(self) -> int
```

The most candidates a search considers once its text has narrowed the list; more is ``too_many``. The call's value of ``build_form``, default 10,000; ``search(max_candidates=)`` overrides it for one search.

**Returns:** `int`

**Source:** [starlayer.shacl.form.StarForm.max_candidates](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1202-L1204)

---

<a id="entity-starlayer-shacl-form-StarForm-nested_forms"></a>
### `StarForm.nested_forms`  _(method)_

```python
def nested_forms(self) -> dict[Any, FormTemplate]
```

The templates of the nested forms of the fields, each once, keyed by node shape: a ``sh:node`` that several fields share is one entry, a nested template can name further shapes
in the same map, and the form's own shape needs no entry (its template is this one).

**Returns:** `dict[Any, FormTemplate]`

**Source:** [starlayer.shacl.form.StarForm.nested_forms](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1196-L1199)

---

<a id="entity-starlayer-shacl-form-StarForm-node_shape"></a>
### `StarForm.node_shape`  _(method)_

```python
def node_shape(self) -> Any
```

**Returns:** `Any`

**Source:** [starlayer.shacl.form.StarForm.node_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1171-L1172)

---

<a id="entity-starlayer-shacl-form-StarForm-notes"></a>
### `StarForm.notes`  _(method)_

```python
def notes(self) -> tuple[str, ...]
```

**Returns:** `tuple[str, ...]`

**Source:** [starlayer.shacl.form.StarForm.notes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1192-L1193)

---

<a id="entity-starlayer-shacl-form-StarForm-read_only_graphs"></a>
### `StarForm.read_only_graphs`  _(method)_

```python
def read_only_graphs(self) -> tuple[Any, ...]
```

The graphs whose triples cannot be edited: the call's, else the configuration's ``shui:readOnlyGraph``.

**Returns:** `tuple[Any, ...]`

**Source:** [starlayer.shacl.form.StarForm.read_only_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1232-L1234)

---

<a id="entity-starlayer-shacl-form-StarForm-refresh"></a>
### `StarForm.refresh`  _(method)_

```python
def refresh(self) -> None
```

Build the template again, widgets included, after the shapes graph or the scoring graph changed. The data held is read again for its node.

**Returns:** `None`

**Source:** [starlayer.shacl.form.StarForm.refresh](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1364-L1371)

---

<a id="entity-starlayer-shacl-form-StarForm-role"></a>
### `StarForm.role`  _(method)_

```python
def role(self) -> str
```

**Returns:** `str`

**Source:** [starlayer.shacl.form.StarForm.role](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1175-L1176)

---

<a id="entity-starlayer-shacl-form-StarForm-roles"></a>
### `StarForm.roles`  _(method)_

```python
def roles(self) -> dict[Any, FormField]
```

Which field plays each role of ``shui:propertyRole``: ``{role: field}`` (``shui:LabelRole`` and the other four of the draft, or a role of your own). A form with no roles has ``{}``; two fields that claim one role: the first in field order.

**Returns:** `dict[Any, FormField]`

**Source:** [starlayer.shacl.form.StarForm.roles](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1207-L1209)

---

<a id="entity-starlayer-shacl-form-StarForm-save"></a>
### `StarForm.save`  _(method)_

```python
def save(self, data: Any | None=None, *, check: str='node') -> SaveResult
```

Check the changes of ``data`` and write them to the data graph; see ``starlayer.shacl.save`` for the steps. ``saved`` is False, with the report, when the check refuses the change (it adds a
result that blocks conformance); a triple to delete that has gone since ``load_data`` is an ``ExecutionError`` of kind ``"conflict"``. Nothing is written for a refusal or a failure.

**Parameters:**

- `data: Any | None = None`
- `check: str = 'node'`

**Returns:** `SaveResult`

**Source:** [starlayer.shacl.form.StarForm.save](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1386-L1398)

---

<a id="entity-starlayer-shacl-form-StarForm-search"></a>
### `StarForm.search`  _(method)_

```python
def search(self, path: Any, search: str='', *, limit: int=DEFAULT_LIMIT, offset: int=0, fresh: bool=False, max_candidates: int | None=None, language: str | None=None, nested_form: Any | None=None, nested_node: Any | None=None) -> SearchResult
```

The nodes that could be added as a value of the field ``path`` (its text in the template, or its IRI) on the loaded node, a page of ``limit`` from ``offset``, in label order.

``search`` keeps the nodes whose label contains the text (any case). ``fresh=True`` ignores a kept result. ``max_candidates`` replaces the form's for this search: with more candidates
than that left after the text, the result is ``too_many`` with no values. ``language`` limits literals to a tag (``"fr"``), to the untagged (``""``) or to none of that (``"*"``,
every language); without it the form's languages decide. ``nested_form`` (a shape named in ``nested_forms``) and ``nested_node`` (the focus node of that nested form) say which form the
field is in. A path that is not a field of the form is a ``ValueError``. See ``starlayer.shacl.search`` for how the list is built.

**Parameters:**

- `path: Any`
- `search: str = ''`
- `limit: int = DEFAULT_LIMIT`
- `offset: int = 0`
- `fresh: bool = False`
- `max_candidates: int | None = None`
- `language: str | None = None`
- `nested_form: Any | None = None`
- `nested_node: Any | None = None`

**Returns:** `SearchResult`

**Source:** [starlayer.shacl.form.StarForm.search](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1416-L1435)

---

<a id="entity-starlayer-shacl-form-StarForm-time_zone"></a>
### `StarForm.time_zone`  _(method)_

```python
def time_zone(self) -> str | None
```

The time zone for new ``xsd:dateTime`` values: the call's, else the configuration's ``shui:timeZone``.

**Returns:** `str | None`

**Source:** [starlayer.shacl.form.StarForm.time_zone](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1227-L1229)

---

<a id="entity-starlayer-shacl-form-StarForm-to_dict"></a>
### `StarForm.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole form (template and data) as plain Python values, with whole IRIs and typed literals. ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.form.StarForm.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1452-L1454)

---

<a id="entity-starlayer-shacl-form-StarForm-to_json"></a>
### `StarForm.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The whole form (template and data) as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefixes=True`` adds the prefixes used; ``typed=True`` with ``prefixes="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.form.StarForm.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1476-L1479)

---

<a id="entity-starlayer-shacl-form-StarForm-write_graph"></a>
### `StarForm.write_graph`  _(method)_

```python
def write_graph(self) -> Any | None
```

The graph a save writes new triples to: the call's ``write_graph`` of ``build_form``; None is the default graph.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarForm.write_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1374-L1376)

---

<a id="entity-starlayer-shacl-form-StarFormData"></a>
### `StarFormData`  _(class)_

The data of one node for a ``StarForm``: ``focus_node``, its ``label``, the ``shape``, one :class:`StarFormDataField` per field of the template (in the template's
order), ``node_errors`` (results about the node that no field takes), ``form_errors`` (results about any other focus node) and ``notes``. A later
``load_data`` does not change a data object already held: the StarForm replaces its ``data`` with a new one.

**Source:** [starlayer.shacl.form.StarFormData](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1063-L1109)

---

<a id="entity-starlayer-shacl-form-StarFormData-field"></a>
### `StarFormData.field`  _(method)_

```python
def field(self, path: Any) -> StarFormDataField | None
```

The data of the field for ``path`` (see :meth:`StarForm.field`); None when there is none.

**Parameters:**

- `path: Any`

**Returns:** `StarFormDataField | None`

**Source:** [starlayer.shacl.form.StarFormData.field](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1078-L1080)

---

<a id="entity-starlayer-shacl-form-StarFormData-to_dict"></a>
### `StarFormData.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The data as plain Python values, with whole IRIs and typed literals. ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.form.StarFormData.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1082-L1084)

---

<a id="entity-starlayer-shacl-form-StarFormData-to_json"></a>
### `StarFormData.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The data as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefixes=True`` adds the prefixes used; ``typed=True`` with ``prefixes="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.form.StarFormData.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1107-L1109)

---

<a id="entity-starlayer-shacl-form-StarFormDataField"></a>
### `StarFormDataField`  _(class)_

What one node gives one field of a ``StarForm``: ``values`` (each a :class:`FormValue`, with its label, source, ``editable``, ``reason`` and ``errors``),
``multi`` (more than one value), ``errors`` (the report's results about this field), ``hidden`` (always False: a field that is not for the node is left out of the data; the key is there for the format of guide 05.07.1.4) and ``read_only`` (``shui:readOnly`` of the field's shapes or group, settled for this node). Everything that does not depend
on the node (name, description, order, group, counts, alerts, the default widget) stays in the template. ``widget_for(value)`` is the widget of one value
(the answer says whether it was listed or is the field's default) and ``check(value)`` whether a value would be accepted for this node, as
:meth:`FormField.check` says.

**Source:** [starlayer.shacl.form.StarFormDataField](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L948-L1059)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-add_value"></a>
### `StarFormDataField.add_value`  _(method)_

```python
def add_value(self, value: Any, *, language: str | None=None) -> FormValue
```

Add a value to the field and return it: a term, or a number, a boolean or text made into a term for this field (``language`` makes a language-tagged literal). A value the field already has is not added again.

**Parameters:**

- `value: Any`
- `language: str | None = None`

**Returns:** `FormValue`

**Source:** [starlayer.shacl.form.StarFormDataField.add_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1000-L1008)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-check"></a>
### `StarFormDataField.check`  _(method)_

```python
def check(self, value: Any) -> ValueCheck
```

Whether ``value`` would be accepted for this field of the node (``FormField.check``).

**Parameters:**

- `value: Any`

**Returns:** `ValueCheck`

**Source:** [starlayer.shacl.form.StarFormDataField.check](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1055-L1059)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-default_widget"></a>
### `StarFormDataField.default_widget`  _(method)_

```python
def default_widget(self) -> Any | None
```

The widget of the field when no value is consulted, as in the template; here for ``other`` fields, which have no field in the template.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarFormDataField.default_widget](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L974-L976)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-name"></a>
### `StarFormDataField.name`  _(method)_

```python
def name(self) -> Any | None
```

The label of the field. Only a field of ``load_data(other_properties=True)`` (``other`` True) needs it here, as it has no field in the template to find it in.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarFormDataField.name](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L969-L971)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-remove_value"></a>
### `StarFormDataField.remove_value`  _(method)_

```python
def remove_value(self, value: Any) -> None
```

Take a value away (a ``FormValue``, its term, or the text or number it was made from). A value that is not editable cannot be taken away.

**Parameters:**

- `value: Any`

**Returns:** `None`

**Source:** [starlayer.shacl.form.StarFormDataField.remove_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1023-L1029)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-replace_value"></a>
### `StarFormDataField.replace_value`  _(method)_

```python
def replace_value(self, old: Any, new: Any, *, language: str | None=None) -> FormValue
```

Replace one value by another, in the same place, and return the new one.

**Parameters:**

- `old: Any`
- `new: Any`
- `language: str | None = None`

**Returns:** `FormValue`

**Source:** [starlayer.shacl.form.StarFormDataField.replace_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1031-L1039)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-set_values"></a>
### `StarFormDataField.set_values`  _(method)_

```python
def set_values(self, values: Any) -> None
```

Make the stored values of the field exactly ``values`` (terms, or numbers, booleans and text): a value that stays keeps its entry; the inferred, computed and default values are left as they are.

**Parameters:**

- `values: Any`

**Returns:** `None`

**Source:** [starlayer.shacl.form.StarFormDataField.set_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1041-L1047)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-value_dependence"></a>
### `StarFormDataField.value_dependence`  _(method)_

```python
def value_dependence(self) -> str | None
```

``WidgetField.value_dependence`` once the values were checked (``"same"`` or ``"differs"``); None for a hidden field.

**Returns:** `str | None`

**Source:** [starlayer.shacl.form.StarFormDataField.value_dependence](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L979-L981)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-value_widgets"></a>
### `StarFormDataField.value_widgets`  _(method)_

```python
def value_widgets(self) -> dict
```

``WidgetField.value_widgets``: the widget of each value that differs from the field's default (empty when none does).

**Returns:** `dict`

**Source:** [starlayer.shacl.form.StarFormDataField.value_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L984-L986)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-widget_for"></a>
### `StarFormDataField.widget_for`  _(method)_

```python
def widget_for(self, value: Any) -> Any
```

``WidgetField.widget_for`` of the field this data came from.

**Parameters:**

- `value: Any`

**Returns:** `Any`

**Source:** [starlayer.shacl.form.StarFormDataField.widget_for](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1049-L1053)

---

<a id="entity-starlayer-shacl-results-ValidationReport"></a>
### `ValidationReport`  _(class)_

StarLayer's object holding the whole outcome of ``validate()``: ``conforms``, the ``sh:ValidationReport`` as a graph
(``report_graph``) and as text (``report_text``), and ``diagnostics``. An individual result inside the report is an
``sh:ValidationResult`` node in ``report_graph``, not an instance of this class.

``data_graph`` is only populated when the call used ``inplace=True``
(the ``"rules"`` mode's own default) - the caller's own data graph,
mutated with any in-place changes decoded back; ``None`` otherwise,
not an error. ``diagnostics`` is an ``ExecutionDiagnostics``.

``report_text`` is built on first read (it costs about as much as the validation itself on small data, and most callers only read
``conforms`` or the report graph); it may be passed to the constructor as a string or as a function that returns one. A lazily
built text describes the graphs as they are when it is first read. ``report_graph`` and ``diagnostics`` may likewise be passed as a
function; ``validate()`` does, and writes the graph when it is first read (or in the call, with ``build="graph"``), so a caller
that never reads it never pays for it. The report graph is the same either way and is written once.

**Source:** [starlayer.shacl.results.ValidationReport](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L44-L186)

---

<a id="entity-starlayer-shacl-results-ValidationReport-counts"></a>
### `ValidationReport.counts`  _(method)_

```python
def counts(self) -> dict[str, int]
```

Top-level results per severity name, in severity order and only for severities present, plus ``"total"``.

**Returns:** `dict[str, int]`

**Source:** [starlayer.shacl.results.ValidationReport.counts](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L173-L179)

---

<a id="entity-starlayer-shacl-results-ValidationReport-deduplicated"></a>
### `ValidationReport.deduplicated`  _(method)_

```python
def deduplicated(self) -> tuple[ReportResult, ...]
```

``results`` without a result that repeats an earlier one (same focus, path, value, component, source shape, severity and
messages). A property shape that several shapes targeting the same node share is evaluated, and reported, once per
targeting shape; a mistake inside a nested ``sh:node`` / ``sh:memberShape`` is reported once, as ``sh:detail``, not as
a top-level result for each level.

**Returns:** `tuple[ReportResult, ...]`

**Source:** [starlayer.shacl.results.ValidationReport.deduplicated](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L181-L186)

---

<a id="entity-starlayer-shacl-results-ValidationReport-diagnostics"></a>
### `ValidationReport.diagnostics`  _(method)_

```python
def diagnostics(self) -> ExecutionDiagnostics | None
```

The ``ExecutionDiagnostics`` of the run (``report_triples`` counts the report graph, so reading it writes the graph).

**Returns:** `ExecutionDiagnostics | None`

**Source:** [starlayer.shacl.results.ValidationReport.diagnostics](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L105-L111)

---

<a id="entity-starlayer-shacl-results-ValidationReport-for_field"></a>
### `ValidationReport.for_field`  _(method)_

```python
def for_field(self, node: Any, path: Any) -> tuple[ReportResult, ...]
```

The results about ``node`` whose ``sh:resultPath`` is the term ``path`` (an IRI matches a result whose path is that IRI).

**Parameters:**

- `node: Any`
- `path: Any`

**Returns:** `tuple[ReportResult, ...]`

**Source:** [starlayer.shacl.results.ValidationReport.for_field](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L163-L166)

---

<a id="entity-starlayer-shacl-results-ValidationReport-for_node"></a>
### `ValidationReport.for_node`  _(method)_

```python
def for_node(self, node: Any) -> tuple[ReportResult, ...]
```

The results whose focus node is ``node``.

**Parameters:**

- `node: Any`

**Returns:** `tuple[ReportResult, ...]`

**Source:** [starlayer.shacl.results.ValidationReport.for_node](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L158-L161)

---

<a id="entity-starlayer-shacl-results-ValidationReport-node_level"></a>
### `ValidationReport.node_level`  _(method)_

```python
def node_level(self, node: Any) -> tuple[ReportResult, ...]
```

The results about ``node`` itself: its focus is ``node`` and they have no ``sh:resultPath``.

**Parameters:**

- `node: Any`

**Returns:** `tuple[ReportResult, ...]`

**Source:** [starlayer.shacl.results.ValidationReport.node_level](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L168-L171)

---

<a id="entity-starlayer-shacl-results-ValidationReport-report_graph"></a>
### `ValidationReport.report_graph`  _(method)_

```python
def report_graph(self) -> Any
```

The ``sh:ValidationReport`` as a graph, written on first read and kept.

**Returns:** `Any`

**Source:** [starlayer.shacl.results.ValidationReport.report_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L96-L102)

---

<a id="entity-starlayer-shacl-results-ValidationReport-report_text"></a>
### `ValidationReport.report_text`  _(method)_

```python
def report_text(self) -> str
```

The validation report as text, built on first read and cached.

**Returns:** `str`

**Source:** [starlayer.shacl.results.ValidationReport.report_text](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L114-L120)

---

<a id="entity-starlayer-shacl-results-ValidationReport-results"></a>
### `ValidationReport.results`  _(method)_

```python
def results(self) -> tuple[ReportResult, ...]
```

The top-level results of ``report_graph``, most severe first (see ``report_results``); read once.

**Returns:** `tuple[ReportResult, ...]`

**Source:** [starlayer.shacl.results.ValidationReport.results](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L123-L125)

---

<a id="entity-starlayer-shacl-results-ValidationReport-to_dict"></a>
### `ValidationReport.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole report as plain Python values: ``conforms``, the severities the report says count against conformance
(``conformance_disallows``, most severe first, left out when the report names none) and the ``results`` as ``ReportResult.to_dict``
writes them. ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.results.ValidationReport.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L127-L131)

---

<a id="entity-starlayer-shacl-results-ValidationReport-to_json"></a>
### `ValidationReport.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The report as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefixes=True`` adds the prefix map.
``typed=True`` and ``prefixes="full"`` together write what ``to_dict`` returns (see ``ReportResult.to_json``).

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.results.ValidationReport.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L143-L146)

---

<a id="entity-starlayer-shacl-results-ValidationReport-to_table"></a>
### `ValidationReport.to_table`  _(method)_

```python
def to_table(self, prefixes: Any=False) -> str
```

The results as aligned text for reading, one line for each: its severity, focus node, path, value, constraint component and message, most
severe first (a blank cell where a result has no path or value). IRIs are abbreviated with the prefixes of the report graph;
``prefixes="full"`` writes them whole.

**Parameters:**

- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.shacl.results.ValidationReport.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L148-L156)

---

<a id="entity-starlayer-shacl-value_check-ValueCheck"></a>
### `ValueCheck`  _(class)_

What ``check_value()`` found for one value of one field.

``conforms`` is the validation's own rule (the severity floor included). ``results`` are the top-level results of validating the
focus node against the property shape given, as ``ReportResult``s, most severe first.

This is that property shape only: its own constraints and what it reaches (``sh:node``, ``sh:or``, nested property shapes). It is
not the shapes-about-shapes layer, so a value this shape accepts but that is not, for example, a valid regular expression is
accepted here; the regex and SPARQL-text checks of ``meta_validate`` are separate shapes (``stsh:RegexShape``,
``stsh:SPARQLQueryTextShape``) and answer a different question, whether the shapes graph being edited is well formed.

**Source:** [starlayer.shacl.value_check.ValueCheck](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_check.py#L19-L54)

---

<a id="entity-starlayer-shacl-value_check-ValueCheck-to_dict"></a>
### `ValueCheck.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

``conforms`` and the ``results`` as ``ReportResult.to_dict`` writes them. ``to_json(typed=True, prefixes="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.value_check.ValueCheck.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_check.py#L33-L35)

---

<a id="entity-starlayer-shacl-value_check-ValueCheck-to_json"></a>
### `ValueCheck.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, prefixes: Any=False, typed: bool=False) -> str
```

The check as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefixes=True`` adds the prefix
map, and ``typed=True`` with ``prefixes="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `prefixes: Any = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.value_check.ValueCheck.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_check.py#L51-L54)

---

<a id="entity-starlayer-shacl-value_check-ValueCheck-to_table"></a>
### `ValueCheck.to_table`  _(method)_

```python
def to_table(self, prefixes: Any=False) -> str
```

The results as aligned text for reading, with the columns of ``ValidationReport.to_table()``; a check that conforms has only the header. IRIs are abbreviated with the
prefixes of the report graph; ``prefixes="full"`` writes them whole.

**Parameters:**

- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.shacl.value_check.ValueCheck.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_check.py#L43-L49)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetAnswer"></a>
### `WidgetAnswer`  _(class)_

What :meth:`WidgetField.widget_for` returns: the ``widget`` and whether the value was ``listed`` in ``value_widgets`` (else it is the default).

**Source:** [starlayer.shacl.ui.widget_selection.WidgetAnswer](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L107-L111)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetCondition"></a>
### `WidgetCondition`  _(class)_

One test a candidate meets in selection. ``rule_type`` is ``shui:WidgetScore`` for the score's own conditions (the draft's Matcher Function) or
``shui:WidgetAcceptMatcher`` for the widget's accept matcher (the Accept Function), as the terms (``SHUI.WidgetScore``, ``SHUI.WidgetAcceptMatcher``);
``node`` is the score or the matcher.

``shape`` is the node's ``shui:shapesGraphShape`` and ``shape_holds`` whether the property shape conforms to it (``None`` without one).
``data_shape`` is its ``shui:dataGraphShape`` and ``data_holds`` whether the traced value conforms to it (``None`` without a data shape or
without a value). ``holds`` is the result of the test as selection decides it (with no value, an accept matcher with no shape condition
holds, and a score whose only condition is a data shape does not).

**Source:** [starlayer.shacl.ui.widget_selection.WidgetCondition](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1034-L1050)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetField"></a>
### `WidgetField`  _(class)_

One field of the result of :func:`select_widgets`, the draft's property UI component, and what links it to the shapes it came from. The labels and
layout of a field (``sh:name``, ``sh:order``, ``sh:group``) are in the shapes graph and in ``build_form()``, which has everything a form needs; the
field does not repeat them.

A field is one ``sh:path``. ``property_shapes`` are the property shapes of the node shape that have that path, in order (``sh:order``, none last,
then IRI text); one property shape is the usual case. ``path`` is the text of the path as the shapes graph writes it, with that graph's prefixes
in Turtle (``ex:email``, ``( ex:address ex:city )``, ``[ sh:inversePath ex:knows ]``; ``<iri>`` for an IRI with no prefix): the full-IRI key read back to what the
shapes graph shows, so a complex path is not a blank node. The ``sh:path`` term is not kept: ``property_shapes`` lead to it. ``multi`` is a fact about the data:
True when the focus node has more than one value at the end of the path, False for one or none, None when no focus node and data graph were given,
so it is not known. It holds whatever the widget is and whether or not a data condition was consulted.

``default_widget`` is the widget selected when no value is consulted: for a value that is not there yet, and for every value that has no entry in
``value_widgets``. ``None`` when no widget matches. It is not ``sh:defaultValue``. ``value_dependence`` says whether the values can change it:
``"none"`` when no data condition applies to the field, so ``default_widget`` is final for every value; ``"same"`` when data conditions apply and the
values of the focus node (or the one ``value_node``) were checked and every one gets ``default_widget``; ``"differs"`` when some value gets another
widget, and then ``value_widgets`` is ``{value: widget}`` for every value checked; ``"unchecked"`` when data conditions apply and no value was given
to check. ``value_widgets`` is empty except for ``"differs"``. In ``"same"``, ``"differs"`` and ``"unchecked"`` ``default_widget`` is provisional for a
value that was not checked: it may be another widget once the value is known, which a ``value_node=`` call answers. :meth:`widget_for` reads one
value.

**Source:** [starlayer.shacl.ui.widget_selection.WidgetField](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L116-L156)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetField-widget_for"></a>
### `WidgetField.widget_for`  _(method)_

```python
def widget_for(self, value: Any) -> WidgetAnswer
```

The widget for ``value`` and whether it was listed: ``WidgetAnswer(widget, listed)`` where ``listed`` is True when ``value_widgets`` has an entry
for it, and False when ``default_widget`` is returned for it. With ``listed`` False, ``value_dependence`` says whether that is final (``"none"``) or
provisional (anything else: ask again with ``value_node=``).

**Parameters:**

- `value: Any`

**Returns:** `WidgetAnswer`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetField.widget_for](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L145-L151)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection"></a>
### `WidgetSelection`  _(class)_

What :func:`select_widgets` returns: ``{path text: WidgetField}`` (with ``per="shape"``, ``{path text: WidgetChoice}``) in form order (``sh:order``,
none last, then the first ``sh:name``, then the path), one entry for each ``sh:path`` of the node shape, and what the application is told.
The key is the canonical text of the path, the Turtle of the shapes graph with full IRIs: ``<http://example.org/name>``,
``( <http://example.org/address> <http://example.org/city> )`` or ``[ sh:inversePath <http://example.org/knows> ]``, so paths that are equal give one key, however their blank nodes
are labelled. ``result[x]`` also finds the entry for a property shape of it, whichever you hold.

``unimplemented`` is a tuple of widgets, in IRI order: the widgets whose score conditions match some property shape of the result and that are not
in ``implemented``. A widget counts when its score's ``shui:shapesGraphShape`` holds and, if the call knows the value nodes (a ``focus_node`` or a
``value_node``), its ``shui:dataGraphShape`` holds for at least one of them; without value nodes a data condition is not checked, so the widget may
match some value. The Accept Function is not run, so a widget its ``shui:WidgetAcceptMatcher`` would have refused can be listed, and so can one ranked
below the winner. ``unimplemented_pinned`` is the widgets a shape pins with ``shui:editor`` / ``shui:viewer`` that are not implemented. Both are empty
when every widget is implemented.

When the property shapes of one path pin more than one widget, the first (in the order of ``property_shapes``) is the pin and the others are dropped;
which pins were dropped, which property shape a widget matched for, and where in the decision it was passed over, is :func:`explain_widgets`.

This is the draft's "the implementation MUST report this to the application" for a widget that matches and is not implemented. A property for
which no implemented widget matches has ``None`` as its ``default_widget``; with ``unimplemented`` empty too, no widget matched it at all.

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L706-L803)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection-get"></a>
### `WidgetSelection.get`  _(method)_

```python
def get(self, key: Any, default: Any=None) -> Any
```

**Parameters:**

- `key: Any`
- `default: Any = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection.get](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L778-L782)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection-to_table"></a>
### `WidgetSelection.to_table`  _(method)_

```python
def to_table(self, prefixes: Any=False) -> str
```

The widgets as aligned text for reading: one line for each field and value, ``(any value)`` for the widget that does not depend on a value
and a line for each value that has a widget of its own. IRIs are written with the prefixes of the shapes graph; ``prefixes="full"`` writes them whole.
A ``per="shape"`` result is not rows of this kind (``ValueError``).

**Parameters:**

- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L736-L759)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace"></a>
### `WidgetTrace`  _(class)_

What selection did for one field: ``property_shapes`` are the property shapes of the path it traces (one, or every shape of the node shape with
that path), ``named`` the widgets they pin, ``value_node`` the value traced (``None``: the answer that does not depend on a value) and ``candidates``
the widgets that matched, in the order selection tries them. ``selected`` is the widget :func:`select_widgets` chooses for that value, ``None`` when
no candidate is selected.

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1081-L1110)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace-selected"></a>
### `WidgetTrace.selected`  _(method)_

```python
def selected(self) -> Any | None
```

**Returns:** `Any | None`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace.selected](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1095-L1096)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace-to_table"></a>
### `WidgetTrace.to_table`  _(method)_

```python
def to_table(self, prefixes: Any=False) -> str
```

The candidates as aligned text for reading, in the order selection tried them: the widget, its score (``pinned`` for a pin) and what happened to it.
IRIs are written with the prefixes of the shapes graph; ``prefixes="full"`` writes them whole.

**Parameters:**

- `prefixes: Any = False`

**Returns:** `str`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1098-L1110)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTraceCandidate"></a>
### `WidgetTraceCandidate`  _(class)_

A widget that matched, in the order selection tries it. A widget the shape pins comes first (``pinned`` True, ``score`` ``None``: no score
ranks above it); the scored widgets follow, highest score first. A scored widget matches when its score's own conditions hold (the draft's
Matcher Function); a widget that does not match is not listed.

``outcome``: ``"selected"`` (the winner: the first matched widget the accept matcher accepts and the application implements),
``"rejected"`` (its accept matcher does not accept it), ``"unimplemented"`` (the application's ``implemented=`` list lacks it) or
``"matched"`` (it matched, but a higher candidate was selected first, so its accept matcher and the implemented list were never tried).
``stopped_at`` is ``"accept"`` or ``"implemented"`` for the two failures, else ``None``; ``"matcher"`` and ``outcome`` ``"not matched"`` appear
only when ``widget=`` asks about a widget that did not match. ``conditions`` are the tests that were run.

``property_shape`` is the property shape the candidate comes from: the one that pins the widget, or the one whose score matched. When the property
shapes of a path pin more than one widget the first is the pin and the others are listed with ``outcome`` ``"dropped"``: another pin came first, so
nothing else was tried for them.

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTraceCandidate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1055-L1076)

---

<a id="entity-starlayer-shacl-validator-apply_rules"></a>
### `apply_rules`  _(function)_

```python
def apply_rules(data_graph: Any, shacl_graph: Any | None=None, ont_graph: Any | None=None, include_source_rule_provenance: bool=False, rule_set: Any | None=None, **kwargs: Any) -> RulesResult
```

Executes the SHACL rules of ``shacl_graph`` over ``data_graph`` until nothing new is inferred, and returns what they inferred.

The rules run on an overlay over the data, so a rule sees what another inferred and ``data_graph`` is not copied or changed.
Nothing is validated: to check the outcome, call ``validate(data_graph, shacl_graph, rules=True)`` (the rules, then a
validation of the data with what they inferred, against the same shapes), or validate the data together with
``result.inferred_graph`` against any shapes you choose (they need not be the shapes that hold the rules).

Covers ``sh:TripleRule`` and ``sh:SPARQLRule`` (shape-attached, in rule sets, or global) and ``sh:sourceRule`` provenance.

**Parameters:**

- `data_graph: Any` - The data the rules run over: an Oxigraph-backed graph.
- `shacl_graph: Any | None = None` - The shapes graph holding the rules; ``None`` reads them from ``data_graph``.
- `ont_graph: Any | None = None` - An optional ontology graph, visible to entailment only.
- `include_source_rule_provenance: bool = False` - Record, for every inferred triple, a reifier ``_:r rdf:reifies <<( s p o )>>`` with ``_:r sh:sourceRule <rule>`` (Inference Rules section 9).
- `rule_set: Any | None = None` - Run only the rules of this ``sh:RuleSet`` (an IRI, or an iterable of IRIs). to match over, together with the shapes graph's own ``sh:entailment``), ``engine``, ``timeout``, ``recompute``, ``subclass_of_in_shapes_graph`` (also for the rules' class targets), ``meta_shacl`` and the named ``meta_shapes_extra``, ``ignore_imports``, ``imports_loader`` (how the shapes graph is read and checked), and the rule limits ``max_iterations`` (default 1000: more iterations than that without reaching a fixpoint raise an ``ExecutionError`` of kind ``"limit"``) and ``max_triples`` (default 5,000,000: more inferred triples than that raise an ``ExecutionError`` of kind ``"limit"``; an inferred triple costs about 1.3-1.9 KB, so a million is about 1.3 GB; ``None`` removes the cap; a non-int or negative value is refused). An option that only describes a validation (``allow_warnings``, ``allow_infos``, ``abort_on_first``, ``include_used_configuration``, ``rules``, ...) is a ``TypeError`` naming ``validate()``. On a ``StarShaclProcessor`` the constructor's values of the options above are the defaults, and a keyword here overrides them; its validation defaults are not applied.
- `kwargs: Any`

**Returns:** `RulesResult` - A ``RulesResult``: ``inferred_graph`` holds only the triples the rules produced (and the ``sh:sourceRule`` reifiers).

**Source:** [starlayer.shacl.validator.apply_rules](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L214-L260)

---

<a id="entity-starlayer-shacl-validator-build_form"></a>
### `build_form`  _(function)_

```python
def build_form(*, node_shape: Any, shapes_graph: Any, data_graph: Any | None=None, scoring_graph: Any | None=None, role: str='editor', implemented: Any=EVERY_WIDGET, suggestions: bool=False, only_valid: bool=False, inferred_graph: Any | None=None, placement: Any | None=None, subclass_of_in_shapes_graph: bool=False, languages: Any | None=None, read_only_graphs: Any | None=None, label_preference: Any | None=None, default_order: Any | None=None, default_namespace: str | None=None, time_zone: str | None=None, max_candidates: int=10000, write_graph: Any | None=None) -> StarForm
```

The ``StarForm`` of ``node_shape``: its fields with widgets (the template), and, once ``load_data(node)`` has run, the values of a node and where each value comes from (``form.data``).

``node_shape``'s own ``sh:property`` values are the fields (property shapes with one path are one field), as for ``select_widgets``; the
application chooses the node shape. The template has every field in order and sections, with ``default_widget`` and
``value_dependence`` (whether the values of a node can change the widget), and no values. ``form.load_data(focus_node)`` reads a node of ``data_graph`` (given here, or to ``load_data``) into ``form.data``: values with their source and editability, the widget of
each value where they can differ and, with ``report=``, the ``errors``. A join of answers StarLayer already gives, with no
vocabulary of its own. The data graph may suggest (stored values, candidates) but never decides validity: ``errors`` come only from a
``report`` you pass (a ``ValidationReport`` or a report graph), and nothing is validated here; ``StarFormDataField.check(value)`` validates one
value on demand once data is loaded.

``role``: ``"editor"`` or ``"viewer"`` (SHACL UI). ``languages`` is a language tag or an ordered list of them for the labels, descriptions and alerts of the form (label and
language resolution, SHACL UI): else the ``shui:languagePreference`` of the ``shui:Configuration`` in the shapes graph; ``en`` and then the untagged literal (``""``)
are added at the end when the list lacks them, a tag matches as ``en`` matches ``en-US``, and when no literal matches the one with the smallest tag is
used. A field's label is found through ``shui:labelPreference`` (a list of property IRIs, default ``sh:name``) in the first property shape that has one, then
from its path; ``FormField.name``, ``description`` and ``alerts``, ``FormGroup.label`` and ``description`` and ``StarForm.label`` and ``alerts`` are one literal each. A value's label (``FormValue.label``, ``FormField.candidate_labels``, ``StarFormData.label``) is its own text for a
literal; for a node, the values of the ``shui:LabelRole`` property shape of the node shapes that apply to it, else its ``rdfs:label`` (or ``shui:labelPreference``) in the
data graph and then the shapes graph, else its local name.
``write_graph`` is the IRI of the graph of the data that ``StarForm.save`` writes new triples to (None: the default graph).
``max_candidates`` (default 10,000) is the most candidates ``StarForm.search`` considers once the search text has narrowed the list (more is ``too_many``).
The configuration settings of the guide (05.07.2.1) are each the call's value, else the ``shui:Configuration`` of the shapes graph, else unset: ``languages`` (above), ``label_preference``
(a property IRI or a list of them: ``shui:labelPreference``), ``default_order`` (a number: ``shui:defaultOrder``), ``default_namespace`` (an absolute IRI: ``shui:defaultNamespace``) and ``time_zone``
(an IANA time zone such as ``Europe/Vienna``: ``shui:timeZone``). A bad value in a call is a ``ValueError``; a bad one in the shapes graph is ignored and noted. The form reports the effective
values (``StarForm.label_preference``, ``default_order``, ``default_namespace``, ``time_zone``, ``read_only_graphs``, ``languages``).
``read_only_graphs`` is the IRIs of the graphs of the data whose triples cannot be edited (a list, or one IRI), else the ``shui:readOnlyGraph`` of the ``shui:Configuration`` in
the shapes graph: a stored value that only these graphs hold is not editable (reason ``"graph"``). ``shui:hidden`` and ``shui:readOnly`` of a property shape or group are read
as SHACL UI says: a hidden field is not in the form, a read-only one is, with ``read_only`` set and its values not editable (reason ``"read_only"``); a node expression is
settled when a node is loaded.
``scoring_graph`` (``None``: no scoring catalog, as for ``select_widgets``, so only widgets the
shapes name) and ``implemented`` (the widget IRIs the app can draw) are those of ``select_widgets``. ``suggestions=True`` fills
``FormField.candidates`` with ``candidate_values`` (never by default: it costs; with ``only_valid=True`` they are tried on the node, so they
come with ``load_data``); ``shui:suggestedValues`` are always in ``suggested``. ``inferred_graph`` is a graph of derived triples
(``RulesResult.inferred_graph``): a value found only there has source ``"inferred"``; stored values come from ``data_graph`` alone.
``placement`` is a callable ``field -> sort key`` that replaces the Core ordering of fields within a section and of the sections (the
section of the first field in key order comes first); the default is the Core rule: ungrouped fields first by their ``sh:order``, then
groups by the group's ``sh:order`` (``shui:defaultOrder`` when it has none, then last), then fields by their own order, ties by ``sh:name``
text then path text.

``sh:values`` outputs and, for a field with no other value, ``sh:defaultValue`` outputs are evaluated at the node over the data graph (the node
need not be a target of the shape). With an ``inferred_graph`` everything is read from the data and the inferred triples together (values, computed values, the widgets, candidates, ``check()``); a value is ``stored`` when the data graph has it and ``inferred`` when only the inferred triples do. ``stsh:formHeldBy`` / ``stsh:formOnlyFor`` on a property shape are applied by ``populate_form`` (the blank form has every field). rdflib
graphs or terms are a ``TypeError`` naming ``StarLayerGraph.from_rdflib``.

**Parameters:**

- `node_shape: Any`
- `shapes_graph: Any`
- `data_graph: Any | None = None`
- `scoring_graph: Any | None = None`
- `role: str = 'editor'`
- `implemented: Any = EVERY_WIDGET`
- `suggestions: bool = False`
- `only_valid: bool = False`
- `inferred_graph: Any | None = None`
- `placement: Any | None = None`
- `subclass_of_in_shapes_graph: bool = False`
- `languages: Any | None = None`
- `read_only_graphs: Any | None = None`
- `label_preference: Any | None = None`
- `default_order: Any | None = None`
- `default_namespace: str | None = None`
- `time_zone: str | None = None`
- `max_candidates: int = 10000`
- `write_graph: Any | None = None`

**Returns:** `StarForm`

**Source:** [starlayer.shacl.validator.build_form](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L393-L475)

---

<a id="entity-starlayer-shacl-validator-candidate_values"></a>
### `candidate_values`  _(function)_

```python
def candidate_values(shapes_graph: Any, property_shape: Any, data_graph: Any, *, focus: Any | None=None, only_valid: bool=False, subclass_of_in_shapes_graph: bool=False) -> Candidates
```

What a form can offer for the field of ``property_shape``: the values its constraints name (``sh:in``, ``sh:hasValue``) or the
nodes of its ``sh:class`` / ``sh:rootClass``, subclasses included, as a ``Candidates``. Constraints that name values intersect;
``sh:or`` unites its alternatives; ``subclass_of_in_shapes_graph`` is as for :func:`validate`.

With ``only_valid=True`` (it needs ``focus``) each candidate is tried as the only value of the property of ``focus``, on a
scratch copy of the data, and kept when ``property_shape`` then conforms; the property's path must be a predicate or an inverse
predicate. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shapes_graph``.

**Parameters:**

- `shapes_graph: Any`
- `property_shape: Any`
- `data_graph: Any`
- `focus: Any | None = None`
- `only_valid: bool = False`
- `subclass_of_in_shapes_graph: bool = False`

**Returns:** `Candidates`

**Source:** [starlayer.shacl.validator.candidate_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L334-L357)

---

<a id="entity-starlayer-shacl-validator-check_value"></a>
### `check_value`  _(function)_

```python
def check_value(shapes_graph: Any, property_shape: Any, focus: Any, value: Any, data_graph: Any, *, subclass_of_in_shapes_graph: bool=False) -> ValueCheck
```

Whether ``value`` would be accepted for the field of ``property_shape`` of ``focus``, as a ``ValueCheck``.

On a scratch copy of ``data_graph`` ``value`` replaces the current values of the property of ``focus``, and ``focus`` is validated
against ``property_shape`` only (as ``candidate_values(only_valid=True)`` does); ``data_graph`` is not changed. ``value`` is one
pyoxigraph term (a list is a term the caller built). The property's path must be a predicate or an inverse predicate, else a
``ValueError``; so it is for a ``property_shape`` that is not a property shape of ``shapes_graph``.

**Parameters:**

- `shapes_graph: Any`
- `property_shape: Any`
- `focus: Any`
- `value: Any`
- `data_graph: Any`
- `subclass_of_in_shapes_graph: bool = False`

**Returns:** `ValueCheck`

**Source:** [starlayer.shacl.validator.check_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L368-L390)

---

<a id="entity-starlayer-shacl-shapes_graphs-close_shape"></a>
### `close_shape`  _(function)_

```python
def close_shape(shapes_graph: Any, shape: Any, *, imports_loader: Any | None=None, ignore_imports: bool | None=None) -> Any
```

A copy of the whole ``shapes_graph`` in which ``shape`` and the shapes it reaches as a value node's complete description
(``sh:node``, ``sh:qualifiedValueShape``, the members of ``sh:and`` / ``sh:or`` / ``sh:xone``) are ``sh:closed true``: the strict form
an ``extract_subgraph`` fragment is checked against. Shapes that are not reached stay as they are; nothing is removed. The method of the
same name of ``StarShaclProcessor`` does this on its bound shapes graph. The shapes graph's ``owl:imports`` are resolved first (its own
``imports_loader`` / ``ignore_imports``, overridden for the call by ``imports_loader`` / ``ignore_imports``), so the copy holds the
imported shapes too; an import that is not resolved raises ``ExecutionError`` kind ``"import"``.

**Parameters:**

- `shapes_graph: Any`
- `shape: Any`
- `imports_loader: Any | None = None`
- `ignore_imports: bool | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.shapes_graphs.close_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L88-L100)

---

<a id="entity-starlayer-shacl-profiling-profiles-declared_conformance_profile"></a>
### `declared_conformance_profile`  _(function)_

```python
def declared_conformance_profile() -> Any
```

A fresh copy of starlayer.shacl's self-declared SHACL 1.2
conformance statement (S3) - the starlayer.shacl resource in the
library's one conformance file. Parses the bundled asset fresh on every
call rather than caching - matching this project's convention
elsewhere (see starontology/__init__.py::_file_graph) of never
sharing one mutable graph object across callers.

**Returns:** `Any` - A fresh ``StarLayerGraph`` containing the bundled conformance statement.

**Source:** [starlayer.shacl.profiling.profiles.declared_conformance_profile](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/profiling/profiles.py#L98-L114)

---

<a id="entity-starlayer-shacl-profiling-profiles-derive_conforms_to"></a>
### `derive_conforms_to`  _(function)_

```python
def derive_conforms_to(report_graph: Any, *, data_graph: Any | None=None, shapes_graph: Any | None=None, specification_graph: Any | None=None, conforms_only: bool=False) -> Any
```

Derive ``sh:conformsToShapesGraph`` triples from a validation report, per
SHACL 1.2 Profiling S5.7.

Only conforming reports (``sh:conforms true``) produce a
``sh:conformsToShapesGraph`` triple, matching the rule's own WHERE clause - a
non-conformant report derives nothing.

If ``specification_graph`` is given, the S5.8 rule also runs
once the first has fired, additionally deriving ``dcterms:conformsTo``
triples to whatever ``shapes_graph`` is declared a profile of (the S5.8
rule), and also - StarLayer's extension - to the ``prof:Profile`` that
lists ``shapes_graph`` as a ``role:validation`` resource and to every
specification or profile that profile ``prof:isProfileOf``, however
many steps up. This is not the same relationship
``declared_conformance_profile()`` records (that one is *this
library's* own conformance to named SHACL 1.2 feature profiles, a
different resource than ``shapes_graph``) - pass a graph relating
``shapes_graph`` itself to whatever it profiles.

**Parameters:**

- `report_graph: Any` - A plain SHACL validation report graph (e.g. ``ValidationReport.report_graph``). Read, never mutated.
- `data_graph: Any | None = None` - The data graph as an RDF resource - an IRI or IRI-like string, using whatever identity scheme the caller's application already uses (a dataset-catalog IRI, a named-graph IRI - there is no single right default). Optional: if the report was produced by ``validate(..., data_graph_iri=..., shapes_graph_resource=...)``, the matching ``sh:usedDataGraph`` triple is already on the report's ``sh:ValidationActivity`` and is read from there when this is omitted.
- `shapes_graph: Any | None = None` - The shapes graph as an RDF resource, same optionality and fallback as ``data_graph`` (read from the report's activity ``sh:usedShapesGraph`` when omitted).
- `specification_graph: Any | None = None` - A graph relating ``shapes_graph`` to what it profiles - either ``prof:isProfileOf`` on ``shapes_graph`` itself, or a ``prof:Profile`` that lists it as a ``role:validation`` ``prof:hasResource`` artifact (e.g. ``starontology.get_conformance_profiles()``) - to additionally derive ``dcterms:conformsTo`` triples via S5.8's second rule (see above). Read, never mutated. ``None`` (the default) skips this second rule entirely.
- `conforms_only: bool = False` - If ``True``, the returned graph contains *only* the ``sh:conformsToShapesGraph``/``dcterms:conformsTo`` triples themselves, not ``report_graph`` - useful when a caller only cares about the conformance claims, e.g. to merge into a dataset catalog entry that has no reason to reference a SHACL validation report at all. If ``False`` (the default), the returned graph is ``report_graph`` merged with whatever got newly derived - a self-contained, immediately printable/serializable result.

**Returns:** `Any` - A new ``StarLayerGraph``. ``report_graph``/``specification_graph`` are read, never mutated.

**Source:** [starlayer.shacl.profiling.profiles.derive_conforms_to](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/profiling/profiles.py#L144-L266)

---

<a id="entity-starlayer-shacl-derive-derive_shape"></a>
### `derive_shape`  _(function)_

```python
def derive_shape(graph: Any, *, cls: Any=None, node: Any=None, shape: Any=None, template_graph: Any=None, ignored_properties: Any=None, use_default_ignored_properties: bool=True, include_subclasses: bool=True, imports_loader: Any=None, ignore_imports: bool | None=None) -> Any
```

Derive one closed ``sh:NodeShape`` from the data: a StarLayer feature, not part of SHACL. It exists so that a shape can be
started from the data that is already there and then edited, instead of written from nothing. Returns a new
``StarLayerGraph`` with ``graph``'s prefixes plus ``sh`` and nothing but that shape (and its property shapes); ``graph`` is
never changed.

Without a template give exactly one of ``cls`` and ``node``. With ``cls`` the shape has ``sh:targetClass`` and describes all instances of the
class: the nodes typed with it and, unless ``include_subclasses`` is False, those typed with an ``rdfs:subClassOf`` subclass of
it in the data graph (SHACL's own reading of ``sh:targetClass``). With ``node`` it has ``sh:targetNode`` and describes that one
node from its own triples, so its counts are what that node has; a blank node is allowed. For each predicate the instances use
there is a property shape with the observed ``sh:minCount`` and ``sh:maxCount`` (the minimum is omitted when it is 0), and with
``sh:datatype``, ``sh:class`` (when every value shares one ``rdf:type``), ``sh:nodeKind`` (a list when the kinds are mixed;
triple terms included) or ``sh:languageIn``, whichever the values support. The shape is ``sh:closed`` and ignores ``rdf:type``
and, unless ``use_default_ignored_properties`` is False, ``rdfs:label``, ``rdfs:comment``, ``dcterms:created`` and
``dcterms:modified``, plus ``ignored_properties``. Those are left out of the property shapes.

In a fresh derivation the shape is named by ``shape`` (an IRI). Without it, the shape gets an IRI in the target's namespace: its local name (after the
last ``#`` or ``/``) with the first letter upper-cased, plus ``Shape``, so ``ex:Person`` gives ``ex:PersonShape`` and
``ex:alice`` gives ``ex:AliceShape``. A blank node target, or an IRI without a local name, gives a blank node shape.

``template_graph`` is a graph, not a node: a StarLayer graph that holds an earlier version of the shape to keep up to date, and
``shape`` (required with it) names that shape. The shape carries its own target, so ``cls`` and ``node`` are not passed: a
template shape stands for the class or node it targets, and one with none, several, or another kind of target (``sh:targetSubjectsOf``,
``sh:targetObjectsOf``, ``sh:target``, an implicit class target) would leave it unclear what to derive for. The shape is used
together with what it references (its property shapes, lists, ``sh:node`` and logical shapes); the other shapes of the template
graph are not copied. The result keeps the template shape's name: renaming is a separate step, not part of an update.

The template is brought up to date by loosening, never tightening: a constraint the data satisfies stays exactly as it is,
and so does a property the data lacks. A constraint the data breaks is recomputed from the data when there is a principled way
(counts, datatype, class, node kind, ranges, lengths, languages, ``sh:in`` widened). When there is none (``sh:pattern``,
``sh:hasValue``, pair comparisons) or it cannot be checked at all (``sh:sparql``, custom components) it is deactivated, not
dropped, with a reifier on that one triple (``{| sh:deactivated true |}``), so a reader still sees what was switched off and
the engine still skips it. The same holds whenever the recomputed constraint would be empty: ``sh:minCount`` when the fewest
count is 0 (set to 0 it would read as no constraint), ``sh:datatype`` and ``sh:class`` when the values share none,
``sh:languageIn`` when a value has no language tag, ``sh:nodeKind`` when all four kinds occur. A loosened constraint is never
removed, so the comment never says a constraint became none and the original value stays visible. Predicates the template does not cover are added, and its ignored properties are kept. The template's own setting of
``sh:closed`` stays: an open shape stays open (no ``sh:closed`` is added), ``sh:closed false`` stays, and only a shape that
was ``sh:closed true`` gets the default ignored properties merged into its list, because an update changes what the data
forces and the author's choice to leave a shape open is not altered silently. Shapes it merely references are never changed.
The declarations of the custom constraint components the shape uses
are copied along, or the parameter would be an ordinary triple that checks nothing.

Every change is written in one ``rdfs:comment`` on the node shape, one line each in a fixed order (properties added,
constraints loosened, constraints deactivated); no comment when nothing changed. A comment of an earlier derivation is
replaced, not added to.

The result is validated against ``graph``, for the shape's own targets only, before it is returned. With
``include_subclasses=False`` the shape still targets subclass instances under SHACL's rules, so validating it by hand reports
those that have other properties.

The ``owl:imports`` of ``template_graph`` (the shapes graph here) are resolved, so a template shape may reference shapes it imports, and
those of ``graph`` are checked, as for ``validate()`` (each graph's own ``imports_loader`` / ``ignore_imports``; ``imports_loader`` and
``ignore_imports`` override them for this call). The data graph's imported triples are not part of the data the shape is derived from.

Raises:
    ExecutionError: (kind ``"import"``) An ``owl:imports`` of ``graph`` or ``template_graph`` is not resolved.
    ValueError: without a template, neither or both of ``cls`` and ``node`` are given; with one, ``shape`` is missing,
        ``cls`` or ``node`` is also given, ``shape`` is not a shape of the template, or it does not have exactly one
        ``sh:targetClass`` / ``sh:targetNode``; the class has no instances, or the node no triples as subject.
    TypeError: a term is an rdflib term or of a kind the argument does not take, or a graph is not a StarLayer graph.

**Parameters:**

- `graph: Any`
- `cls: Any = None`
- `node: Any = None`
- `shape: Any = None`
- `template_graph: Any = None`
- `ignored_properties: Any = None`
- `use_default_ignored_properties: bool = True`
- `include_subclasses: bool = True`
- `imports_loader: Any = None`
- `ignore_imports: bool | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.derive.derive_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/derive.py#L793-L910)

---

<a id="entity-starlayer-shacl-report_results-diff_reports"></a>
### `diff_reports`  _(function)_

```python
def diff_reports(old: Any, new: Any) -> ReportDiff
```

Compare two validations by what each result is about (focus, path, value, component, source shape, severity), not by the
result node's label or the message text; a mistake reported twice counts once. ``old`` and ``new`` are each a ``ValidationReport``
or a report graph.

A focus node (or value) that is a blank node compares by its label, so two validations of different parses of the same data do not
line up on blank nodes: such results show as both ``fixed`` and ``added``. Compare validations of one loaded graph, or of graphs
whose blank nodes keep their labels.

**Parameters:**

- `old: Any`
- `new: Any`

**Returns:** `ReportDiff`

**Source:** [starlayer.shacl.report_results.diff_reports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L301-L314)

---

<a id="entity-starlayer-shacl-validator-evaluate"></a>
### `evaluate`  _(function)_

```python
def evaluate(data_graph: Any, shacl_graph: Any | None=None, ont_graph: Any | None=None, *, inference: Any | None=None, engine: str='hermit', timeout: Any | None=None, recompute: str='onChange', focus_nodes: Any | None=None, properties: Any | None=None, rules_entailment: bool=False, validate: bool=False, imports_loader: Callable[[Any], Any | None] | None=None, ignore_imports: bool | None=None) -> Any
```

Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of ``shacl_graph`` and returns a shape-driven subgraph.

The returned graph holds, for each property shape with a simple ``sh:path``, its stored values for the shape's own focus nodes
with the computed values unioned in (``sh:defaultValue`` only when there is no stored value), never the whole of
``data_graph``. ``data_graph`` is not changed, and the result is not meant to be persisted: virtual values are computed on
demand.

**Parameters:**

- `data_graph: Any` - The RDF data to evaluate over.
- `shacl_graph: Any | None = None` - The shapes graph; ``None`` reads the shapes from ``data_graph``.
- `ont_graph: Any | None = None` - An optional ontology graph, visible to entailment only.
- `inference: Any | None = None` - An entailment regime IRI (or an iterable of them), applied together with the shapes graph's own ``sh:entailment`` before evaluating.
- `engine: str = 'hermit'`
- `timeout: Any | None = None`
- `recompute: str = 'onChange'`
- `focus_nodes: Any | None = None` - Restrict evaluation to these focus nodes (``None``: every node the shapes target).
- `properties: Any | None = None` - Restrict evaluation to property shapes with one of these ``sh:path`` IRIs (``None``: all).
- `rules_entailment: bool = False` - Also run the rules the shapes graph names in ``sh:entailment`` first.
- `validate: bool = False` - Make the evaluation conformance-gated, like ``extract_subgraph()``: the values for a focus node are computed only when the node conforms to the shape that targets it, checked as ``validate()`` does (computed ``sh:values`` values included; a deactivated shape is skipped). A node that does not conform contributes nothing; a node several shapes target contributes the values of the shapes it conforms to, a value computed twice once. Off by default: evaluation is then a lens that needs no conformance and costs no validation. To see why a node was left out, run ``validate()``; its report is the explanation. resolved (or ``ExecutionError`` kind ``"import"``), by each graph's own settings unless the call overrides them.
- `imports_loader: Callable[[Any], Any | None] | None = None`
- `ignore_imports: bool | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.evaluate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L155-L211)

---

<a id="entity-starlayer-shacl-node_expression_api-evaluate_expression"></a>
### `evaluate_expression`  _(function)_

```python
def evaluate_expression(shapes_graph: Any, data_graph: Any, expression: Any, focus: Any=None, *, scope: Mapping[Any, Any] | None=None) -> list
```

The nodes ``expression`` gives for ``focus`` over ``data_graph``, in order.

``shapes_graph`` holds the expression and what it refers to (shapes, declared functions). ``scope`` binds variables
(``shnex:var "name"``) by name to a term or a list of terms, and the arguments of a function call by position (``0``, ``1``,
...); ``focusNode`` is the focus node unless given. An expression that has an evaluation failure raises
an ``ExecutionError`` of kind ``"expression"`` (SHACL 1.2 Node Expressions 3.2). A ``sh:targetNode`` expression is evaluated with the shape as the focus node
(Core 3.1.3.1): pass the shape. The nodes come back as pyoxigraph terms when ``expression``, ``focus`` and the ``scope`` values
are all pyoxigraph terms (no rdflib needed), and as rdflib / StarLayer terms as soon as one of them is one.

**Parameters:**

- `shapes_graph: Any`
- `data_graph: Any`
- `expression: Any`
- `focus: Any = None`
- `scope: Mapping[Any, Any] | None = None`

**Returns:** `list`

**Source:** [starlayer.shacl.node_expression_api.evaluate_expression](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/node_expression_api.py#L19-L54)

---

<a id="entity-starlayer-shacl-ui-widget_selection-explain_widgets"></a>
### `explain_widgets`  _(function)_

```python
def explain_widgets(*, property_shape: Any | None=None, node_shape: Any | None=None, path: Any | None=None, shapes_graph: Any, scoring_graph: Any | None=None, role: Role, value_node: Any | None=None, data_graph: Any | None=None, implemented: Any=EVERY_WIDGET, widget: Any | None=None) -> WidgetTrace
```

How :func:`select_widgets` reaches its answer for one field in ``role``: the widgets that matched, in the order selection tries them, with what
happened to each, for a report or a debugging session. The field is a path of a node shape, named as for :func:`select_widgets`: ``node_shape=``
with ``path=`` (a result key, a field's ``path`` text, a ``sh:path`` term or a predicate IRI) or ``property_shape=`` (one of its ``sh:property``
values), or both when they agree; every property shape of the node shape with that ``sh:path`` is in the trace. ``value_node``,
``data_graph`` and ``implemented`` mean what they mean for :func:`select_widgets` for that field and value, and ``WidgetTrace.selected`` is its answer.

Selection runs in three steps: a score's own conditions decide whether a widget *matches* (for each property shape of the field, and a widget that
matches more than one is listed once for each); a matched widget goes through its accept matcher (``"rejected"`` if not) and then the ``implemented``
list (``"unimplemented"`` if not); the first that passes both is ``"selected"``. A widget that matched but ranks below the selected one is
``"matched"``: its accept matcher and the implemented list were never tried. A widget that does not match is not listed. A pin comes first; when
the shapes of the path pin several widgets, only the first is the pin and the others are ``"dropped"``. ``widget=`` (an IRI) shows only the entries
for that widget, and, when none matched, one ``"not matched"`` entry with the conditions that failed, to answer "why not this one?". A widget known
only as the other role is not a candidate. ``ValueError`` for a role that is not ``"editor"`` or ``"viewer"``, for a shape that is not in the shapes
graph, for a ``path`` no property shape of the ``node_shape`` has, for a ``property_shape`` that is not on the ``node_shape`` or whose path is not
``path``, for a call without a ``node_shape`` and a ``path`` or ``property_shape``, and for a ``value_node`` with no ``data_graph``.

**Parameters:**

- `property_shape: Any | None = None`
- `node_shape: Any | None = None`
- `path: Any | None = None`
- `shapes_graph: Any`
- `scoring_graph: Any | None = None`
- `role: Role`
- `value_node: Any | None = None`
- `data_graph: Any | None = None`
- `implemented: Any = EVERY_WIDGET`
- `widget: Any | None = None`

**Returns:** `WidgetTrace`

**Source:** [starlayer.shacl.ui.widget_selection.explain_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1113-L1202)

---

<a id="entity-starlayer-shacl-shapes_graphs-extract_shapes_graph"></a>
### `extract_shapes_graph`  _(function)_

```python
def extract_shapes_graph(shapes_graph: Any, shapes_graph_iri: Any, *, include_referenced: bool=False) -> Any | None
```

The ``sh:ShapesGraph`` named ``shapes_graph_iri`` as a standalone graph (its members, with their blank-node closures and the declared
prefixes), or ``None`` when ``shapes_graph`` has no such resource. With ``include_referenced=True`` the extract also holds every shape the
members reference, so it can be validated on its own. The method of the same name of ``StarShaclProcessor`` does this on its bound shapes
graph.

**Parameters:**

- `shapes_graph: Any`
- `shapes_graph_iri: Any`
- `include_referenced: bool = False`

**Returns:** `Any | None`

**Source:** [starlayer.shacl.shapes_graphs.extract_shapes_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L103-L113)

---

<a id="entity-starlayer-shacl-subgraph_extraction-extract_subgraph"></a>
### `extract_subgraph`  _(function)_

```python
def extract_subgraph(data_graph: Any, shacl_graph: Any | None=None, ont_graph: Any | None=None, *, shape: Any | None=None, focus_node: Any | None=None, inference: Any | None=None, include_targets: bool=True, imports_loader: Any | None=None, ignore_imports: bool | None=None) -> Any
```

Returns the subgraph covered by one shape+focus_node pair, or by
every real entry point a whole shapes graph declares.

Like ``StarLayerGraph.cbd()``, but the reachability rule is a SHACL
shape's own constraints instead of blank-node adjacency. See the
module docstring for the full design this follows, including the
four filter combinations and the unified return contract.

``shacl_graph`` and ``data_graph`` are never changed.

``shacl_graph=None`` falls back to ``data_graph`` itself - matching
``validate()``'s own "data graph doubles as shapes graph" allowance,
for a data file carrying its own embedded shapes.

``ont_graph``/``inference=``: entailment feeds the conformance re-check
and the extraction walk, but the returned triples are intersected back
against the real, pre-entailment ``data_graph`` before returning, so an
entailed-only triple never appears in the output - see the module
docstring's entailment section for the full design.

**Parameters:**

- `data_graph: Any` - The full data graph - not a pre-narrowed candidate, since multi-hop paths/nested shapes mean the traversal's real reach can't be known in advance.
- `shacl_graph: Any | None = None` - The shapes graph. Defaults to ``data_graph``.
- `ont_graph: Any | None = None` - Optional ontology graph feeding entailment.
- `shape: Any | None = None` - Restrict to this one shape's own entry point(s). Omit to consider every (non-deactivated) shape in ``shacl_graph``.
- `focus_node: Any | None = None` - Restrict to this one focus node. Omit to discover every real target of each candidate shape (declared and implicit targets).
- `inference: Any | None = None` - An ``ENTAILMENT.*`` regime IRI, or an iterable of them. (or ``ExecutionError`` kind ``"import"``): each graph's own ``imports_loader`` / ``ignore_imports``, which these override for the call.
- `include_targets: bool = True` - Also return the triples that make each focus node a target of its shape (``sh:targetClass``: its ``rdf:type`` and ``rdfs:subClassOf`` triples; ``sh:targetSubjectsOf`` / ``sh:targetObjectsOf``: the triples with that predicate). The Shape Fragments paper includes them (the shape is conjoined with its target), and without them the fragment no longer says why its nodes were chosen: validating it against the same shapes treats those nodes as no longer targeted and passes vacuously. ``sh:targetNode`` has no such triple. Default ``True``.
- `imports_loader: Any | None = None`
- `ignore_imports: bool | None = None`

**Returns:** `Any` - A new graph - the union of every conforming ``(shape, focus_node)`` pair's own extraction. Empty (never ``None``) if nothing conforms.

**Source:** [starlayer.shacl.subgraph_extraction.extract_subgraph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/subgraph_extraction.py#L114-L184)

---

<a id="entity-starlayer-shacl-shape_types-infer_types"></a>
### `infer_types`  _(function)_

```python
def infer_types(shapes_graph: Any) -> Any
```

The ``rdf:type`` triples ``shapes_graph``'s structure entails and it does not already state, as an ``StarLayerGraph``.

``shapes_graph`` is read as data and left unchanged. Its ``owl:imports`` are not resolved, whatever the graph's own import settings: the types
of the file's own nodes do not depend on what it imports, and a file that names an import it cannot resolve is still typed.

**Parameters:**

- `shapes_graph: Any`

**Returns:** `Any`

**Source:** [starlayer.shacl.shape_types.infer_types](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shape_types.py#L50-L95)

---

<a id="entity-starlayer-shacl-paths-is_inverse"></a>
### `is_inverse`  _(function)_

```python
def is_inverse(shapes_graph: Any, path: Any) -> bool
```

Whether ``path`` is an inverse path (``[ sh:inversePath <p> ]``) at its top level. A sequence or alternative that contains
one is not.

**Parameters:**

- `shapes_graph: Any`
- `path: Any`

**Returns:** `bool`

**Source:** [starlayer.shacl.paths.is_inverse](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/paths.py#L30-L34)

---

<a id="entity-starlayer-shacl-meta_shapes-meta_scope"></a>
### `meta_scope`  _(function)_

```python
def meta_scope(shapes_graph: Any, *, add: Iterable[Any]=(), remove: Iterable[Any]=(), full: bool=False) -> MetaScope
```

What ``meta_validate`` with the same arguments covers and why, as a ``MetaScope``: ``full`` (the edit is one that other nodes
inherit from, ``full=True`` was passed, or no edit was given), the focus ``nodes`` and ``reasons``. It does not validate or copy
anything (a few milliseconds on thousands of shapes), so an editor can show it next to a valid result, which has no error to carry it.

**Parameters:**

- `shapes_graph: Any`
- `add: Iterable[Any] = ()`
- `remove: Iterable[Any] = ()`
- `full: bool = False`

**Returns:** `MetaScope`

**Source:** [starlayer.shacl.meta_shapes.meta_scope](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/meta_shapes.py#L232-L244)

---

<a id="entity-starlayer-shacl-meta_shapes-meta_validate"></a>
### `meta_validate`  _(function)_

```python
def meta_validate(shapes_graph: Any, *, add: Iterable[Any]=(), remove: Iterable[Any]=(), full: bool=False, meta_shapes_extra: Iterable[Any]=()) -> ValidationReport
```

Validate ``shapes_graph`` against the meta-shapes graph (see ``load_meta_shapes_graph``) with the engine.

Returns a conforming ``ValidationReport`` (the object ``validate()`` returns, not iterable: read ``conforms``, ``report_graph``,
``report_text`` by name) and raises ``ShapeError`` (kind ``"meta"``) (message starting "The shapes graph is not valid SHACL",
then one line per problem naming the shape, the property and what is wrong; ``problems``, ``report_text`` and ``scope`` hold the same) when the
shapes graph does not conform. There is no way to tolerate a violation or a warning: the meta check is strict, whatever a
processor's ``allow_warnings`` / ``allow_infos`` say (those are for the data validation), because the W3C SHACL-for-SHACL says to deactivate
a Warning shape if a use case needs the construct, not to ignore it; pySHACL's meta check is strict too. An Info result is a note, not a
defect (for example, that StarLayer provides no custom rule processor): it never makes the shapes graph invalid and is in the report. The results of every severity are in the
error's ``report_graph``, so an editor can still show a warning on its own. ``meta_shapes_extra`` are added to the meta-shapes. The report graph is
a ``StarLayerGraph``.

``add`` and ``remove`` (triples) propose an edit that is checked before it is made: the check runs on the graph as it would be
after the edit and ``shapes_graph`` is not changed. The library chooses the extent itself, a fraction of a second against seconds
for a large graph: the nodes the edit touches, their inline blank nodes and the shapes that refer to them, or the whole graph when
the edit can change what other nodes mean (prefix declarations, components, rule templates, the type of an existing node).
``full=True`` overrides that choice and checks the whole graph as it would be after the edit; a narrow check is for use between
edits, and the full check is the one to run before the shapes are saved or published. ``meta_scope`` says what an edit covers.

**Parameters:**

- `shapes_graph: Any`
- `add: Iterable[Any] = ()`
- `remove: Iterable[Any] = ()`
- `full: bool = False`
- `meta_shapes_extra: Iterable[Any] = ()`

**Returns:** `ValidationReport`

**Source:** [starlayer.shacl.meta_shapes.meta_validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/meta_shapes.py#L198-L229)

---

<a id="entity-starlayer-shacl-node_expression_api-node_expression_functions"></a>
### `node_expression_functions`  _(function)_

```python
def node_expression_functions() -> list[str]
```

The SPARQL functions and operators a node expression can call (``[ sparql:concat ( ... ) ]``), as IRIs, sorted.

**Returns:** `list[str]`

**Source:** [starlayer.shacl.node_expression_api.node_expression_functions](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/node_expression_api.py#L57-L61)

---

<a id="entity-starlayer-shacl-node_expression_api-node_expression_operators"></a>
### `node_expression_operators`  _(function)_

```python
def node_expression_operators() -> list[str]
```

The SHACL node expression operators (``shnex:filterShape``, ``shnex:pathValues``, ``shnex:if``, ...), as IRIs, sorted.

**Returns:** `list[str]`

**Source:** [starlayer.shacl.node_expression_api.node_expression_operators](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/node_expression_api.py#L64-L68)

---

<a id="entity-starlayer-shacl-paths-path_values"></a>
### `path_values`  _(function)_

```python
def path_values(data_graph: Any, focus: Any, path: Any, shapes_graph: Any | None=None) -> frozenset[Any]
```

The value nodes at the end of ``path``, followed from ``focus`` through ``data_graph``, as pyoxigraph terms.

``path`` is a predicate IRI or the root of a path expression written in ``shapes_graph`` (default: ``data_graph``).
Repetition paths stop on a cycle. Raises ``ShapeError`` for a path expression that is malformed.

**Parameters:**

- `data_graph: Any`
- `focus: Any`
- `path: Any`
- `shapes_graph: Any | None = None`

**Returns:** `frozenset[Any]`

**Source:** [starlayer.shacl.paths.path_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/paths.py#L18-L27)

---

<a id="entity-starlayer-shacl-shapes_graphs-referenced_shapes"></a>
### `referenced_shapes`  _(function)_

```python
def referenced_shapes(graph: Any, starting_points: Any) -> set[Any]
```

The named shapes that ``starting_points`` refer to, directly or through further shapes: what a self-contained
extract must also hold (GitHub issue #19).

Follows ``sh:node``, ``sh:property``, ``sh:not``, ``sh:qualifiedValueShape``, ``sh:reifierShape``, ``sh:someValue``,
``sh:memberShape`` and the shapes in the lists of ``sh:and``, ``sh:or`` and ``sh:xone``. Blank nodes are walked through
but not returned (they come with a shape's concise bounded description); a starting point is not part of the result.
Cycles are fine.

**Parameters:**

- `graph: Any`
- `starting_points: Any`

**Returns:** `set[Any]`

**Source:** [starlayer.shacl.shapes_graphs.referenced_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L66-L75)

---

<a id="entity-starlayer-shacl-report_results-report_results"></a>
### `report_results`  _(function)_

```python
def report_results(report_graph: Any) -> tuple[ReportResult, ...]
```

The top-level results of every ``sh:ValidationReport`` in ``report_graph`` (its ``sh:result`` values), most severe first, then by
focus, path, component, value and source shape text, so the order never depends on how the store enumerates.

``report_graph`` is a ``StarLayerGraph``, ``StarLayerDataset`` or store, as for the other entry points (an rdflib graph is a
``TypeError`` naming ``StarLayerGraph.from_rdflib``); it is not changed. Nested ``sh:detail`` results are in ``ReportResult.details``
and are not listed here.

**Parameters:**

- `report_graph: Any`

**Returns:** `tuple[ReportResult, ...]`

**Source:** [starlayer.shacl.report_results.report_results](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L180-L194)

---

<a id="entity-starlayer-shacl-shapes_graphs-rule_dependencies"></a>
### `rule_dependencies`  _(function)_

```python
def rule_dependencies(graph: Any, starting_points: Any) -> set[Any]
```

What the rules of ``starting_points`` need to run, beyond ``referenced_shapes``: the shapes in a list given to a rule's
``sh:condition``, the prefix declarations their SPARQL uses (``sh:prefixes``, ``sh:declare`` and the ``owl:imports`` of those, transitively),
and, for an instance of a rule template, the template and the classes it specialises. Those nodes' own references are followed too.

Named nodes only, starting points not included; with ``referenced_shapes`` it is the set to copy to make shapes and their rules
self-contained.

**Parameters:**

- `graph: Any`
- `starting_points: Any`

**Returns:** `set[Any]`

**Source:** [starlayer.shacl.shapes_graphs.rule_dependencies](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L78-L85)

---

<a id="entity-starlayer-shacl-ui-widget_selection-select_widgets"></a>
### `select_widgets`  _(function)_

```python
def select_widgets(*, node_shape: Any | None=None, property_shape: Any | None=None, path: Any | None=None, focus_node: Any | None=None, value_node: Any | None=None, data_graph: Any | None=None, shapes_graph: Any, scoring_graph: Any | None=None, role: Role, per: Literal['node', 'shape']='node', implemented: Any=EVERY_WIDGET, imports_loader: Any=None, ignore_imports: bool | None=None) -> WidgetSelection
```

Select the ``shui:editor`` / ``shui:viewer`` widget for each field of ``node_shape`` (its own ``sh:property`` list), or for one field of it, for
the given ``role`` (``"editor"`` or ``"viewer"``). ``node_shape`` is required. One field is named by ``path=`` (a result key, a field's ``path``
text, the same path in SPARQL, a ``sh:path`` term or a predicate IRI) or by ``property_shape=`` (one of the node shape's own ``sh:property`` values, which stands for its
path), or both when they agree; a ``property_shape`` that is not on the node shape, or a ``path`` that is not its path, is a ``ValueError``. The
result has the same form either way, with one key for one field.

**A field is a path.** The draft's property UI component is "a combination of constraints across multiple property shapes that share the same focus
node and property path", so the property shapes of ``node_shape`` that have the same ``sh:path`` are one field, whichever of them names it. A
property shape has no widget of its own without a node shape, so there is no call for one shape alone.

**The result** is a :class:`WidgetSelection`, ``{path text: WidgetField}`` in form order, each :class:`WidgetField` with the
field's ``property_shapes``, ``path`` and ``multi``, the ``default_widget`` (the one that does not depend on a value: the widget for entering a new
value and, when the values do not change the answer, the widget of every value), ``value_widgets`` and ``value_dependence``. A property for which no widget
matches has ``None`` as its ``default_widget``, so the dict always lists every path. ``result.unimplemented`` and ``result.unimplemented_pinned`` list the widgets that matched or were pinned
and are not in ``implemented``. Pins that lost to another pin of the same path are in :func:`explain_widgets` (see :class:`WidgetSelection`).

**Values.** ``focus_node`` is the node whose properties are shown (``ex:alice``) and ``data_graph`` the graph that holds it. With both, each
value node of the focus node at the end of a property's path is checked when its widget can depend on the value (a ``shui:dataGraphShape`` is
consulted); ``value_widgets`` is, when some value gets a widget other than ``default_widget``, ``{Literal("Alice"): w1, ...}`` for
every value, and otherwise it is empty and ``default_widget`` serves every value. The value node is the draft's
"focus node" for a data condition: for ``ex:alice ex:name "Alice"`` the literal ``"Alice"``, not ``ex:alice``. ``result[path].multi``
is True when the focus node has more than one value for the property, False for one or none, and None without a ``focus_node``.
A field's values are found as validation sees them (the path values, plus ``sh:values`` outputs, plus ``sh:defaultValue`` outputs when there are none). The
data graph is read as given: for entailed values pass an entailed graph, or use :meth:`StarShaclProcessor.select_widgets`, which applies its ``inference=``.
``value_node`` (with a ``path`` or ``property_shape`` and a ``data_graph``, and no ``focus_node``) asks about one value that need not be in the
data, for example one being typed; the answer is definite for that value: ``value_dependence`` is ``"differs"`` and ``value_widgets`` has it when its
widget is not ``default_widget``, ``"same"`` when it is, ``"none"`` when no data condition applies. ``focus_node`` or ``value_node`` without a ``data_graph`` raises
``ValueError``; ``data_graph`` alone is not used.

**How a widget is chosen** (SHACL UI draft, Widget Selection and Scoring System):

1. The first widget a property shape of the field pins with ``shui:editor`` / ``shui:viewer`` (in the order of ``property_shapes``) is the pin; the
   draft does not say what to do when shapes of one path pin different widgets, so StarLayer takes the first and drops the others (they show
   in :func:`explain_widgets` as ``"dropped"``). The pin is selected when the application implements it and the Accept Function accepts it (no ``shui:WidgetAcceptMatcher``
   for it, or one that holds), and no score ranks above it. A pin that is not implemented, or not accepted, is not used and selection goes on as
   if the shape pinned nothing.
2. Otherwise the scoring system: every ``shui:WidgetScore`` in ``scoring_graph`` with both a ``shui:widget`` and a ``shui:score``, ranked
   highest-score-first and then by widget IRI. Each property shape of the field is scored on its own and the candidates of all of them are
   pooled, so a widget a score makes a candidate for any of the shapes competes with its score.
3. The first entry whose conditions hold is chosen (for the shape it is a candidate for): the ``shui:shapesGraphShape`` / ``shui:dataGraphShape`` written on the score itself
   (none means it applies to everything), and then the Accept Function for its widget. Conditions on a score are local to it, so a catalog
   layered on top can add a score for a widget another layer conditioned without having to remove anything; a per-widget matcher is shared by
   every layer.

With no value a ``shui:WidgetAcceptMatcher`` is decided by its ``shui:shapesGraphShape`` alone, and accepts when it has none (Accept Function);
a ``shui:WidgetScore`` with only a data condition still rejects its widget (Matcher Function). ``data_graph``, ``shapes_graph`` and
``scoring_graph`` may be the same object: the draft asks for separate *roles*, not separate graphs. ``scoring_graph`` is optional: without it
widgets are fixed in the shapes graph, a pinned ``shui:editor`` / ``shui:viewer`` is selected (a matcher in the shapes graph is not read) and
a property with none gets ``None``.

**``role`` limits the candidates in the scoring catalog to that role.** The draft's Score Function lists every ``shui:WidgetScore`` without a
type, but an editor is chosen for ``shui:editor`` and a viewer for ``shui:viewer``. A widget counts as an editor if it is one of the draft's
built-in editors or the catalog or shapes graph types it ``shui:Editor`` (or ``shui:SingleEditor`` / ``shui:MultiEditor``), and as a viewer
likewise. A widget with no known role, such as a custom one, is a candidate for both. A widget the shape names itself is not checked. So a
property with only viewers in the catalog gets ``None`` for ``role="editor"`` (GitHub issue #9).

**``implemented``** is the widgets the application can render (an iterable of widget IRIs). "An implementation MUST NOT select or offer a
widget that it does not implement": a widget outside it is never chosen, and the walk goes on to the next-ranked one. Not giving it means
every widget is implemented; ``None`` or an empty collection means none is.

**``per="shape"``** (GitHub issue #14) answers once per property shape instead of once per node, for a UI that shows many nodes of the same
shape. The values of the result are :class:`WidgetChoice`; the expensive checks (a condition's ``shui:shapesGraphShape``) are done once,
and ``choice.resolve_all(focus_node, data_graph)`` gives the :class:`WidgetField` of one node (``choice.resolve(value_node, data_graph)``
the widget of one value). ``choice.needs_data`` False means one answer (``choice.widget_without_data``) serves every value. ``focus_node``,
``value_node`` and ``data_graph`` are not accepted with ``per="shape"``.

**Imports.** The ``owl:imports`` of the shapes graph and of the scoring graph are resolved (the imported triples count as part of each graph)
and those of ``data_graph`` are checked, as for ``validate()``: each graph's own ``imports_loader`` / ``ignore_imports``, which
``imports_loader`` and ``ignore_imports`` override for this call; an import that is not resolved raises ``ExecutionError`` kind ``"import"``.

**Parameters:**

- `node_shape: Any | None = None`
- `property_shape: Any | None = None`
- `path: Any | None = None`
- `focus_node: Any | None = None`
- `value_node: Any | None = None`
- `data_graph: Any | None = None`
- `shapes_graph: Any`
- `scoring_graph: Any | None = None`
- `role: Role`
- `per: Literal['node', 'shape'] = 'node'`
- `implemented: Any = EVERY_WIDGET`
- `imports_loader: Any = None`
- `ignore_imports: bool | None = None`

**Returns:** `WidgetSelection`

**Source:** [starlayer.shacl.ui.widget_selection.select_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L869-L1029)

---

<a id="entity-starlayer-shacl-shapes_graphs-shapes_graph_members"></a>
### `shapes_graph_members`  _(function)_

```python
def shapes_graph_members(graph: Any, shapes_graph: Any) -> frozenset[Any] | None
```

The elements that belong to ``shapes_graph`` by ``rdfs:member``, ``rdfs:isDefinedBy`` or ``owl:imports`` (see the module
docstring): every kind of element, not only shapes (a property group or a constraint component says ``rdfs:isDefinedBy`` too).

``None`` when ``shapes_graph`` is not typed ``sh:Graph``, one of its roles or a declared subclass in ``graph``: not every graph
declares this optional metadata, and a mistyped IRI should not look like an empty module. The graph nodes themselves are not
members. Raises ``ValueError`` for an ``owl:imports`` target that is not such a graph in ``graph`` (see ``module_nodes``).

**Parameters:**

- `graph: Any`
- `shapes_graph: Any`

**Returns:** `frozenset[Any] | None`

**Source:** [starlayer.shacl.shapes_graphs.shapes_graph_members](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L56-L63)

---

<a id="entity-starlayer-shacl-validator-target_nodes"></a>
### `target_nodes`  _(function)_

```python
def target_nodes(*, data_graph: Any, shacl_graph: Any | None=None, shape: Any, ont_graph: Any | None=None, inference: Any | None=None, engine: str='hermit', timeout: Any | None=None, recompute: str='onChange', subclass_of_in_shapes_graph: bool=False, imports_loader: Callable[[Any], Any | None] | None=None, ignore_imports: bool | None=None) -> tuple[Any, ...]
```

The nodes ``shape`` targets in ``data_graph``, in declaration order and without duplicates: the nodes ``validate()``
reports on for that shape (``sh:targetNode``, including a node expression, ``sh:targetClass`` with subclasses,
``sh:targetSubjectsOf``, ``sh:targetObjectsOf``, ``sh:targetWhere``, data-graph ``sh:shape`` and implicit class targets).

``shacl_graph=None`` reads the shapes from ``data_graph``. The shapes graph's own ``sh:entailment`` and ``inference`` (an
entailment regime IRI or an iterable of them) are applied first, over the data graph and ``ont_graph``, without changing
either. ``engine``, ``timeout`` and ``recompute`` are as for :func:`validate`. ``subclass_of_in_shapes_graph=True`` reads the ``rdfs:subClassOf`` triples of ``sh:targetClass`` and implicit class
targets from the shapes graph too, as the option of that name does in :func:`validate`. ``imports_loader`` and ``ignore_imports`` are
as for :func:`validate` (each graph's own import settings, overridden for the call).

**Parameters:**

- `data_graph: Any`
- `shacl_graph: Any | None = None`
- `shape: Any`
- `ont_graph: Any | None = None`
- `inference: Any | None = None`
- `engine: str = 'hermit'`
- `timeout: Any | None = None`
- `recompute: str = 'onChange'`
- `subclass_of_in_shapes_graph: bool = False`
- `imports_loader: Callable[[Any], Any | None] | None = None`
- `ignore_imports: bool | None = None`

**Returns:** `tuple[Any, ...]`

**Source:** [starlayer.shacl.validator.target_nodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L263-L298)

---

<a id="entity-starlayer-shacl-validator-target_shapes"></a>
### `target_shapes`  _(function)_

```python
def target_shapes(*, data_graph: Any, shacl_graph: Any | None=None, node: Any, ont_graph: Any | None=None, inference: Any | None=None, engine: str='hermit', timeout: Any | None=None, recompute: str='onChange', subclass_of_in_shapes_graph: bool=False, imports_loader: Callable[[Any], Any | None] | None=None, ignore_imports: bool | None=None) -> tuple[Any, ...]
```

The shapes that target ``node`` in ``data_graph``: the shapes ``validate()`` checks it against, so the reverse of
:func:`target_nodes` (``node in target_nodes(shape=s)`` exactly when ``s in target_shapes(node=node)``). A deactivated shape is not
included. ``shacl_graph=None`` reads the shapes from ``data_graph``, and the other options are those of :func:`target_nodes`. A
form-building application uses this to pick the shapes of a node.

**Parameters:**

- `data_graph: Any`
- `shacl_graph: Any | None = None`
- `node: Any`
- `ont_graph: Any | None = None`
- `inference: Any | None = None`
- `engine: str = 'hermit'`
- `timeout: Any | None = None`
- `recompute: str = 'onChange'`
- `subclass_of_in_shapes_graph: bool = False`
- `imports_loader: Callable[[Any], Any | None] | None = None`
- `ignore_imports: bool | None = None`

**Returns:** `tuple[Any, ...]`

**Source:** [starlayer.shacl.validator.target_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L301-L331)

---

<a id="entity-starlayer-shacl-validator-validate"></a>
### `validate`  _(function)_

```python
def validate(data_graph: Any, shacl_graph: Any | None=None, ont_graph: Any | None=None, *, mode: str | ValidationMode | None=None, imports_loader: Callable[[Any], Any | None] | None=None, ignore_imports: bool | None=None, meta_shapes_extra: Iterable[Any]=(), data_graph_iri: Any | None=None, shapes_graph_resource: Any | None=None, shapes_graph_iri: Any | None=None, specification_graph: Any | None=None, include_used_configuration: bool=False, build: str | None=None, **kwargs: Any) -> ValidationReport
```

Validates ``data_graph`` against ``shacl_graph`` per SHACL 1.2 and returns a ``ValidationReport``.

**Parameters:**

- `data_graph: Any` - The RDF data to validate: a ``StarLayerGraph`` / ``StarLayerDataset`` (used as it is) or a ``pyoxigraph.Store``. It is never changed unless ``inplace=True``.
- `shacl_graph: Any | None = None` - The shapes graph. ``None`` reads the shapes from ``data_graph`` itself.
- `ont_graph: Any | None = None` - An optional ontology graph. Its axioms (``rdfs:domain``, ``rdfs:subClassOf`` ...) are visible to entailment, but its triples are never copied into ``data_graph``.
- `mode: str | ValidationMode | None = None` - A named preset of options (``"validation"``, ``"rules"`` or ``"debug"``); any of its options can be overridden per call through ``**kwargs``.
- `imports_loader: Callable[[Any], Any | None] | None = None` - Resolves the ``owl:imports`` of the data graph, the shapes graph and ``ont_graph`` for this call, overriding the ``imports_loader`` each graph carries (``StarLayerGraph(imports_loader=...)``; with neither, no loader). Every import must end up a subject of the graph, or the call raises ``ExecutionError`` kind ``"import"`` (``error.unresolved`` lists the IRIs): no loader, a loader that returns ``None`` or a graph without the IRI, and a loader that raises (wrapped, the exception as ``__cause__``) are all that error. An import of an ontology StarLayer has built in (a registered ``starontology`` ontology, ``sh:`` among them) needs no loader and is never passed to one. An ``owl:imports`` object that is not an IRI is a ``ShapeError`` (kind ``"compile"``). The shapes graph and ontology graph are extended with what they import; the data graph's imports are visible to entailment only (like ``ont_graph``) and are never added to the data.
- `ignore_imports: bool | None = None` - ``True``: load nothing and check nothing, the graphs are used as they are; ``False``: resolve, even for a graph that has ``ignore_imports`` set; ``None`` (default): each graph's own setting.
- `meta_shapes_extra: Iterable[Any] = ()` - Extra graphs for the shapes-about-shapes check when ``meta_shacl=True``. to the graph's own identifier when that is an IRI.
- `data_graph_iri: Any | None = None`
- `shapes_graph_resource: Any | None = None` - Validate against a named ``sh:ShapesGraph`` module of ``shacl_graph`` (its IRI becomes ``sh:usedShapesGraph``), or, for an IRI that is not a module of it, only tag the report with that IRI.
- `shapes_graph_iri: Any | None = None`
- `specification_graph: Any | None = None` - Lets Profiling derive ``dcterms:conformsTo`` from the derived ``sh:conformsToShapesGraph``.
- `include_used_configuration: bool = False` - Also record the options in effect (``sh:usedConfiguration`` on that activity).
- `build: str | None = None` - What to write in this call. ``None`` (the default): the results only; the report graph is written when ``report_graph`` is first read, and the text when ``report_text`` is. ``"graph"``: write the graph now. ``"text"``: write the graph and the text now (the text's provenance lines come from the graph). Ask for what you know you will read; the graph and the text are the same either way. What the report holds is collected in this call whichever is asked for, so a graph written later never reads the shapes or the data graph again. are overridden by the same keyword here): ``inference`` (an entailment regime IRI such as ``ENTAILMENT.RDFS``, or an iterable of them), ``inplace``, ``meta_shacl``, ``rules`` (None: run rules when the shapes declare ``sh:entailment``; True: always; False: never; ``advanced`` is deprecated for it), ``allow_warnings``, ``allow_infos``, ``engine`` (``"hermit"``, the default, or ``"rustdl"``) and ``timeout`` (seconds, default 120) for the ``OWL-Direct`` regime (a ``ValueError`` for any other), ``recompute`` (``"onChange"``, the default, ``"never"``, ``"always"``: when the entailed copy of the data, which ``query(entailment=...)`` shares, is made again; see ``StarLayerGraph.query``), ``abort_on_first``, ``subclass_of_in_shapes_graph`` (default ``False``: SHACL 1.2 Core's optional parameter; ``True`` reads ``rdfs:subClassOf`` for ``sh:class``, ``sh:targetClass``, implicit class targets, ``sh:rootClass`` and ``shnex:instancesOf`` from the shapes graph as well as the data graph, ``rdf:type`` from the data graph only). An unknown option is a ``TypeError``.
- `kwargs: Any`

**Returns:** `ValidationReport` - A ``ValidationReport``: ``conforms``, ``report_graph`` (an ``StarLayerGraph``) and ``report_text``, ``data_graph`` (the caller's graph when ``inplace=True``, else ``None``) and ``diagnostics``.

**Source:** [starlayer.shacl.validator.validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L29-L109)

---

<a id="entity-starlayer-shacl-validator-validate_each"></a>
### `validate_each`  _(function)_

```python
def validate_each(dataset: Any, shacl_graph: Any | None=None, ont_graph: Any | None=None, **kwargs: Any) -> dict[Any, ValidationReport]
```

Validates each graph of ``dataset`` on its own against the same ``shacl_graph`` / ``ont_graph``; the shapes are parsed once
for the whole batch. ``kwargs`` are those of :func:`validate`.

The result is keyed by graph name, plus ``None`` for the default graph when it holds any triples. Only a ``StarLayerDataset``
(or a ``pyoxigraph.Store``) is taken, so every graph has a name to be reported under; validating the dataset *as a whole* is
:func:`validate`, which sees the union of its graphs.

**Parameters:**

- `dataset: Any`
- `shacl_graph: Any | None = None`
- `ont_graph: Any | None = None`
- `kwargs: Any`

**Returns:** `dict[Any, ValidationReport]`

**Source:** [starlayer.shacl.validator.validate_each](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L138-L152)

---

<a id="entity-starlayer-shacl-validator-value_form"></a>
### `value_form`  _(function)_

```python
def value_form(shapes_graph: Any, property_shape: Any) -> str
```

How the value of the field of ``property_shape`` is held: ``"single"`` (one term), ``"list"`` (the value must be an RDF list) or
``"single-or-list"`` (the shape allows either), read from the shape's own constraints: ``sh:node`` / ``sh:and`` to a shape that
describes a list (``shsh:ListShape``, ``sh:class rdf:List``, the SHACL 1.2 list constraints), ``sh:or`` / ``sh:xone`` with both kinds
of alternative. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shapes_graph``.

**Parameters:**

- `shapes_graph: Any`
- `property_shape: Any`

**Returns:** `str`

**Source:** [starlayer.shacl.validator.value_form](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L360-L365)

---
