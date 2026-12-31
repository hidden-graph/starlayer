# StarLayer API Reference (generated)

Generated directly from `tools/kg/codekg/codekg.trig` - every PublicAccess entity's own full signature and docstring, nothing hand-curated. See [api-overview.generated.md](api-overview.generated.md) for the headline-only index this expands on.

## `starlayer`

[Back to overview](api-overview.generated.md#starlayer)

<a id="entity-starlayer-graph-core-StarDataset"></a>
### `StarDataset`  _(class)_

The whole store: the default graph and every named graph. ``default_union`` (default True) makes ``triples`` / ``len`` / ``iter`` / SPARQL's default graph the
union of all graphs, as the engine's graph view does; False restricts them to the default graph (rdflib's ``Dataset``). ``SETTINGS`` names its settings, as for ``StarGraph``.

**Source:** [starlayer.graph.core.StarDataset](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1750-L2004)

---

<a id="entity-starlayer-graph-core-StarDataset-add_graph"></a>
### `StarDataset.add_graph`  _(method)_

```python
def add_graph(self, identifier: Any) -> StarDataset
```

Create an empty named graph, so it is listed before it holds a triple. Oxigraph's own form: ``ox.add_graph(name)``.

**Parameters:**

- `identifier: Any`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.add_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1847-L1851)

---

<a id="entity-starlayer-graph-core-StarDataset-annotations"></a>
### `StarDataset.annotations`  _(method)_

```python
def annotations(self, tt: Any=None) -> StarDataset
```

A dataset of the annotation triples ``(reifier, predicate, value)`` of every reifier of ``tt`` (of any triple term, with none), per graph.

**Parameters:**

- `tt: Any = None`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.annotations](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1923-L1925)

---

<a id="entity-starlayer-graph-core-StarDataset-clear"></a>
### `StarDataset.clear`  _(method)_

```python
def clear(self) -> StarDataset
```

Remove every quad and every named graph.

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.clear](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1953-L1957)

---

<a id="entity-starlayer-graph-core-StarDataset-clear_graph"></a>
### `StarDataset.clear_graph`  _(method)_

```python
def clear_graph(self, identifier: Any=None) -> StarDataset
```

Remove the triples of one graph (the default graph when ``identifier`` is None) and keep the graph; ``remove_graph`` drops it. Oxigraph's own form: ``ox.clear_graph(name)``.

**Parameters:**

- `identifier: Any = None`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.clear_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1854-L1858)

---

<a id="entity-starlayer-graph-core-StarDataset-copy"></a>
### `StarDataset.copy`  _(method)_

```python
def copy(self) -> StarDataset
```

An independent in-memory copy of this dataset, including empty named graphs, prefixes and ``default_union``.

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1986-L1993)

---

<a id="entity-starlayer-graph-core-StarDataset-default_graph"></a>
### `StarDataset.default_graph`  _(method)_

```python
def default_graph(self) -> StarGraph
```

The dataset's default graph as a ``StarGraph`` (re-made on each access; it shares this dataset's ``prefixes``).

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarDataset.default_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1884-L1886)

---

<a id="entity-starlayer-graph-core-StarDataset-default_union"></a>
### `StarDataset.default_union`  _(method)_

```python
def default_union(self) -> bool
```

Whether the default graph is the union of all graphs.

**Returns:** `bool`

**Source:** [starlayer.graph.core.StarDataset.default_union](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1801-L1803)

---

<a id="entity-starlayer-graph-core-StarDataset-from_rdflib"></a>
### `StarDataset.from_rdflib`  _(method)_

```python
def from_rdflib(cls, dataset: Any) -> StarDataset
```

A new in-memory ``StarDataset`` from an rdflib ``Dataset`` / ``ConjunctiveGraph`` / ``StarDataset`` (every graph, empty
named graphs too, the prefixes its data uses, ``default_union``) or from a plain graph (its triples go to the default graph). Terms as in
``StarGraph.from_rdflib``. An ``StarDataset`` is copied.

**Parameters:**

- `dataset: Any`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.from_rdflib](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1784-L1790)

---

<a id="entity-starlayer-graph-core-StarDataset-graph"></a>
### `StarDataset.graph`  _(method)_

```python
def graph(self, identifier: Any=None) -> StarGraph
```

One graph of the dataset as a ``StarGraph`` (created, empty, if it does not exist yet); shares this dataset's ``prefixes`` dict.

**Parameters:**

- `identifier: Any = None`

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarDataset.graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1929-L1934)

---

<a id="entity-starlayer-graph-core-StarDataset-graph_names"></a>
### `StarDataset.graph_names`  _(method)_

```python
def graph_names(self) -> list[Any]
```

The names of the named graphs, empty ones included (the default graph is not listed).

**Returns:** `list[Any]`

**Source:** [starlayer.graph.core.StarDataset.graph_names](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1942-L1944)

---

<a id="entity-starlayer-graph-core-StarDataset-graphs"></a>
### `StarDataset.graphs`  _(method)_

```python
def graphs(self) -> list[StarGraph]
```

The default graph, then every named graph (empty ones included).

**Returns:** `list[StarGraph]`

**Source:** [starlayer.graph.core.StarDataset.graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1937-L1939)

---

<a id="entity-starlayer-graph-core-StarDataset-has_graph"></a>
### `StarDataset.has_graph`  _(method)_

```python
def has_graph(self, identifier: Any) -> bool
```

Whether ``identifier`` names a graph of the dataset; the default graph always exists.

**Parameters:**

- `identifier: Any`

**Returns:** `bool`

**Source:** [starlayer.graph.core.StarDataset.has_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1947-L1950)

---

<a id="entity-starlayer-graph-core-StarDataset-named_graphs"></a>
### `StarDataset.named_graphs`  _(method)_

```python
def named_graphs(self) -> Iterator[Any]
```

The names of the named graphs of the store, empty ones included (``graphs()`` makes a graph object of each). Oxigraph's own form: ``ox.named_graphs()``.

**Returns:** `Iterator[Any]`

**Source:** [starlayer.graph.core.StarDataset.named_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1842-L1844)

---

<a id="entity-starlayer-graph-core-StarDataset-quads"></a>
### `StarDataset.quads`  _(method)_

```python
def quads(self, pattern: tuple=(None, None, None, None)) -> Iterator[tuple[Any, Any, Any, Any]]
```

Quads matching ``(s, p, o[, graph])`` as ``(s, p, o, graph)`` 4-tuples; graph ``None`` is any graph (the default graph included).

**Parameters:**

- `pattern: tuple = (None, None, None, None)`

**Returns:** `Iterator[tuple[Any, Any, Any, Any]]`

**Source:** [starlayer.graph.core.StarDataset.quads](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1815-L1819)

---

<a id="entity-starlayer-graph-core-StarDataset-reified_triples"></a>
### `StarDataset.reified_triples`  _(method)_

```python
def reified_triples(self, reifier: Any=None) -> StarDataset
```

A dataset of the ``reifier rdf:reifies <triple term>`` triples of ``reifier`` (of every reifier, with none), per graph.

**Parameters:**

- `reifier: Any = None`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.reified_triples](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1913-L1920)

---

<a id="entity-starlayer-graph-core-StarDataset-reifiers"></a>
### `StarDataset.reifiers`  _(method)_

```python
def reifiers(self, tt: Any=None, predicate: Any=None, object: Any=None) -> StarDataset
```

A dataset of every matching reifier's triples (its ``rdf:reifies`` links and annotations), each kept in the graph it
came from. ``list(reification.reifiers(ds))`` gives the reifier nodes alone.

**Parameters:**

- `tt: Any = None`
- `predicate: Any = None`
- `object: Any = None`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.reifiers](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1907-L1910)

---

<a id="entity-starlayer-graph-core-StarDataset-remove"></a>
### `StarDataset.remove`  _(method)_

```python
def remove(self, pattern: tuple) -> StarDataset
```

Remove every quad matching ``(s, p, o[, graph])`` (``None`` is a wildcard).

Without a graph, a union dataset matches in every graph; otherwise only the default graph is searched.

**Parameters:**

- `pattern: tuple`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.remove](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1872-L1881)

---

<a id="entity-starlayer-graph-core-StarDataset-remove_graph"></a>
### `StarDataset.remove_graph`  _(method)_

```python
def remove_graph(self, identifier: Any) -> StarDataset
```

Remove a named graph with its triples (the default graph is emptied). ``ox.remove_graph(name)`` is Oxigraph's own form.

**Parameters:**

- `identifier: Any`

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.remove_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1861-L1869)

---

<a id="entity-starlayer-graph-core-StarDataset-stored"></a>
### `StarDataset.stored`  _(method)_

```python
def stored(self) -> StarDataset
```

This dataset as it is stored: a view of the same store (a write through either shows in both) with its ``default_union`` that follows no imports, has no loader and
holds no entailment, so a query, a rule set or a validation that targets it reads only the quads stored here. It shares this dataset's ``prefixes``.

**Returns:** `StarDataset`

**Source:** [starlayer.graph.core.StarDataset.stored](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1977-L1983)

---

<a id="entity-starlayer-graph-core-StarDataset-to_graph"></a>
### `StarDataset.to_graph`  _(method)_

```python
def to_graph(self) -> StarGraph
```

Every triple of every graph merged into one new in-memory ``StarGraph`` (provenance by graph is lost; equal triples
collapse). It is a copy: it can be queried or compared on its own.

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarDataset.to_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1889-L1894)

---

<a id="entity-starlayer-graph-core-StarGraph"></a>
### `StarGraph`  _(class)_

One graph of a store: the default graph (``identifier=None``) or the named graph ``identifier`` (a ``NamedNode``,
``BlankNode``, or an IRI string). ``SETTINGS`` names its settings: ``imports_loader``, ``follow_imports``, ``entailment`` and ``prefixes``.

**Source:** [starlayer.graph.core.StarGraph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1602-L1747)

---

<a id="entity-starlayer-graph-core-StarGraph-clear"></a>
### `StarGraph.clear`  _(method)_

```python
def clear(self) -> StarGraph
```

Remove every triple of this graph only; other graphs of the store are untouched.

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarGraph.clear](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1708-L1712)

---

<a id="entity-starlayer-graph-core-StarGraph-copy"></a>
### `StarGraph.copy`  _(method)_

```python
def copy(self) -> StarGraph
```

An independent in-memory copy of this graph (same identifier; it follows the map this graph follows, if any, else has its own bindings). ``copy.copy`` and
``copy.deepcopy`` do the same, also for a graph opened with ``path=``.

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarGraph.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1730-L1736)

---

<a id="entity-starlayer-graph-core-StarGraph-from_rdflib"></a>
### `StarGraph.from_rdflib`  _(method)_

```python
def from_rdflib(cls, graph: Any) -> StarGraph
```

A new in-memory ``StarGraph`` with the triples, the prefixes its data uses and (when it is an IRI) identifier of an rdflib ``Graph`` or an
old-style ``StarGraph``; a ``TripleTerm`` becomes a triple term, a directional literal in its datatype-IRI form
(what ``to_rdflib`` writes) is restored, and the basic encoding is left as triples (``interop.from_basic`` decodes it).
A term RDF does not allow raises ``ValueError``. An ``StarGraph`` is copied.
For an rdflib dataset's named graphs use ``StarDataset.from_rdflib``.

**Parameters:**

- `graph: Any`

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarGraph.from_rdflib](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1633-L1643)

---

<a id="entity-starlayer-graph-core-StarGraph-identifier"></a>
### `StarGraph.identifier`  _(method)_

```python
def identifier(self) -> Any
```

The name of the graph this ``StarGraph`` holds.

**Returns:** `Any`

**Source:** [starlayer.graph.core.StarGraph.identifier](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1646-L1648)

---

<a id="entity-starlayer-graph-core-StarGraph-named_graphs"></a>
### `StarGraph.named_graphs`  _(method)_

```python
def named_graphs(self) -> Iterator[Any]
```

The names of the named graphs of the whole store, this one and the others, empty ones included. Oxigraph's own form: ``ox.named_graphs()``.

**Returns:** `Iterator[Any]`

**Source:** [starlayer.graph.core.StarGraph.named_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1703-L1705)

---

<a id="entity-starlayer-graph-core-StarGraph-remove_graph"></a>
### `StarGraph.remove_graph`  _(method)_

```python
def remove_graph(self) -> StarGraph
```

Drop this graph from its store with its triples (the default graph is emptied). Oxigraph's own form: ``ox.remove_graph(name)``.

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarGraph.remove_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1693-L1700)

---

<a id="entity-starlayer-graph-core-StarGraph-stored"></a>
### `StarGraph.stored`  _(method)_

```python
def stored(self) -> StarGraph
```

This graph as it is stored: a view of the same store (a write through either shows in both) that follows no imports, has no loader and holds no entailment, so
a query, a rule set or a validation that targets it reads only the triples stored here. It shares this graph's ``prefixes``.

**Returns:** `StarGraph`

**Source:** [starlayer.graph.core.StarGraph.stored](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L1721-L1727)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet"></a>
### `StarPrefixSet`  _(class)_

A map of prefix name to namespace IRI that checks what it is given and writes and reads prefixed names. ``SETTINGS`` names its one setting, ``"prefixes"``,
the constructor argument (the bindings themselves: read them as the mapping). ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote.

**Source:** [starlayer.graph.prefixes.StarPrefixSet](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L66-L319)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-bind"></a>
### `StarPrefixSet.bind`  _(method)_

```python
def bind(self, prefix: str, namespace: Any, override: bool=True) -> None
```

Bind ``prefix`` to ``namespace`` (text, a ``Namespace`` or a ``NamedNode``); ``override=False`` keeps an existing binding.
A prefix that is not a Turtle ``PN_PREFIX`` (``''`` is the empty prefix) or a namespace that is not an absolute IRI raises ``ValueError``.

**Parameters:**

- `prefix: str`
- `namespace: Any`
- `override: bool = True`

**Returns:** `None`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.bind](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L178-L183)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-clear"></a>
### `StarPrefixSet.clear`  _(method)_

```python
def clear(self) -> None
```

Remove every binding.

**Returns:** `None`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.clear](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L146-L148)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-compute_qname"></a>
### `StarPrefixSet.compute_qname`  _(method)_

```python
def compute_qname(self, iri: Any, generate: bool=True) -> tuple[str, str, str]
```

``(prefix, namespace, local)`` for an IRI, from this map and then ``DEFAULT_PREFIX_SET`` (a default prefix is returned, never bound here). With ``generate`` true an
IRI no namespace fits gets a new ``ns1``, ``ns2``, ... prefix, bound here; with it false that is a ``KeyError``. ``FormatError`` when the IRI has no local name Turtle can write.

**Parameters:**

- `iri: Any`
- `generate: bool = True`

**Returns:** `tuple[str, str, str]`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.compute_qname](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L243-L251)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-copy"></a>
### `StarPrefixSet.copy`  _(method)_

```python
def copy(self) -> StarPrefixSet
```

An independent, changeable set with the same bindings (also of a read-only view).

**Returns:** `StarPrefixSet`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L194-L198)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-expand_curie"></a>
### `StarPrefixSet.expand_curie`  _(method)_

```python
def expand_curie(self, curie: str) -> ox.NamedNode
```

The IRI of ``prefix:local``, from this map and then ``DEFAULT_PREFIX_SET``; ``<iri>`` and a name whose prefix is not bound but looks like a scheme are taken as they are. ``FormatError`` for text that is not a CURIE.

**Parameters:**

- `curie: str`

**Returns:** `ox.NamedNode`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.expand_curie](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L254-L256)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-from_dict"></a>
### `StarPrefixSet.from_dict`  _(method)_

```python
def from_dict(cls, data: Any) -> StarPrefixSet
```

The set ``to_dict()`` described: ``{prefix: namespace}``. A value of the wrong type is the constructor's ``TypeError``.

**Parameters:**

- `data: Any`

**Returns:** `StarPrefixSet`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.from_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L291-L295)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-from_json"></a>
### `StarPrefixSet.from_json`  _(method)_

```python
def from_json(cls, text: str) -> StarPrefixSet
```

The set ``to_json()`` wrote. Text that is not JSON is ``FormatError`` kind ``"settings"``.

**Parameters:**

- `text: str`

**Returns:** `StarPrefixSet`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.from_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L298-L302)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-header"></a>
### `StarPrefixSet.header`  _(method)_

```python
def header(self, *, separator: str='\n') -> str
```

The ``PREFIX p: <namespace>`` lines of this map, each ending with ``separator``: what goes in front of SPARQL or SRL text so its prefixed names resolve.

**Parameters:**

- `separator: str = '\n'`

**Returns:** `str`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.header](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L275-L277)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-merged"></a>
### `StarPrefixSet.merged`  _(method)_

```python
def merged(self, *others: Mapping[str, Any] | None) -> StarPrefixSet
```

A new map of this one then each of ``others`` in turn; a later map wins a prefix both bind. ``None`` is skipped.

**Parameters:**

- `others: Mapping[str, Any] | None`

**Returns:** `StarPrefixSet`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.merged](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L201-L208)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-namespace"></a>
### `StarPrefixSet.namespace`  _(method)_

```python
def namespace(self, prefix: str) -> Any
```

The ``Namespace`` of ``prefix``, from this map and then ``DEFAULT_PREFIX_SET``: ``prefixes.namespace("ex").alice`` is the IRI that ``ex:alice`` stands for. ``KeyError`` when neither binds the prefix.

**Parameters:**

- `prefix: str`

**Returns:** `Any`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.namespace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L259-L266)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-namespaces"></a>
### `StarPrefixSet.namespaces`  _(method)_

```python
def namespaces(self) -> Iterator[tuple[str, str]]
```

``(prefix, namespace)`` pairs, both text, as rdflib's ``Graph.namespaces()`` gives them.

**Returns:** `Iterator[tuple[str, str]]`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.namespaces](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L212-L214)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-of_graphs"></a>
### `StarPrefixSet.of_graphs`  _(method)_

```python
def of_graphs(*graphs: Any) -> StarPrefixSet
```

One map from the prefixes of ``graphs`` (graphs, views with ``namespaces()``, or prefix maps), the first that binds a prefix winning it. A ``None`` or a value with no prefixes adds nothing.

**Parameters:**

- `graphs: Any`

**Returns:** `StarPrefixSet`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.of_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L218-L232)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-pop"></a>
### `StarPrefixSet.pop`  _(method)_

```python
def pop(self, prefix: str, *default: Any) -> Any
```

Remove a binding and return its namespace; ``default`` when there is none, else ``KeyError``.

**Parameters:**

- `prefix: str`
- `default: Any`

**Returns:** `Any`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.pop](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L161-L167)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-popitem"></a>
### `StarPrefixSet.popitem`  _(method)_

```python
def popitem(self) -> tuple[str, str]
```

Remove and return the last ``(prefix, namespace)``; ``KeyError`` when the map is empty.

**Returns:** `tuple[str, str]`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.popitem](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L170-L174)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-qname"></a>
### `StarPrefixSet.qname`  _(method)_

```python
def qname(self, iri: Any) -> str
```

``prefix:local`` for an IRI (``local`` alone for the empty prefix), by the longest namespace that leaves a local name Turtle can write: this map's, then
``DEFAULT_PREFIX_SET``'s for a prefix name the map does not bind. The map is never changed: ``KeyError`` when none fits (``compute_qname(generate=True)`` makes a prefix).

**Parameters:**

- `iri: Any`

**Returns:** `str`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.qname](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L236-L240)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-qname_term"></a>
### `StarPrefixSet.qname_term`  _(method)_

```python
def qname_term(self, term: Any) -> str
```

The Turtle form of any term with its IRIs abbreviated by this map and then ``DEFAULT_PREFIX_SET`` (``ex:alice``, ``"5"^^xsd:integer``, ``_:b0``); an IRI no namespace fits stays ``<iri>``. The map is never changed.

**Parameters:**

- `term: Any`

**Returns:** `str`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.qname_term](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L269-L271)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-readonly"></a>
### `StarPrefixSet.readonly`  _(method)_

```python
def readonly(self) -> bool
```

Whether this is the read-only view an object gives of a set it shares (every write raises), not a set that can be changed.

**Returns:** `bool`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.readonly](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L83-L85)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-set_prefixes"></a>
### `StarPrefixSet.set_prefixes`  _(method)_

```python
def set_prefixes(self, prefixes: Any=()) -> None
```

Make the set hold exactly these ``prefixes`` (a mapping or ``(prefix, namespace)`` pairs, a ``StarPrefixSet`` too) and nothing it held before. The new bindings are checked
first, so a refused one (``ValueError``) leaves the set as it was. It changes the set in place, so every object that shares it sees the new bindings; it is how a set
that has no name to assign to, such as ``DEFAULT_PREFIX_SET``, is given a whole mapping.

**Parameters:**

- `prefixes: Any = ()`

**Returns:** `None`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.set_prefixes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L151-L158)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-to_csv"></a>
### `StarPrefixSet.to_csv`  _(method)_

```python
def to_csv(self) -> str
```

The cells of ``to_table()`` as CSV text; namespaces are whole, so there is no ``iris=``.

**Returns:** `str`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.to_csv](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L312-L316)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-to_dict"></a>
### `StarPrefixSet.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, str]
```

The bindings as a plain ``{prefix: namespace}`` dict.

**Returns:** `dict[str, str]`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L281-L283)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-to_json"></a>
### `StarPrefixSet.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2) -> str
```

The bindings as JSON text.

**Parameters:**

- `indent: int | None = 2`

**Returns:** `str`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L286-L288)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-to_table"></a>
### `StarPrefixSet.to_table`  _(method)_

```python
def to_table(self) -> str
```

The bindings as aligned text, one line for each prefix in the map's order. Namespaces are written whole (they are the IRIs being defined), so there is no ``iris=``.

**Returns:** `str`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L305-L309)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-unbind"></a>
### `StarPrefixSet.unbind`  _(method)_

```python
def unbind(self, prefix: str) -> bool
```

Remove a binding; true when there was one.

**Parameters:**

- `prefix: str`

**Returns:** `bool`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.unbind](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L186-L191)

---

<a id="entity-starlayer-graph-prefixes-StarPrefixSet-update"></a>
### `StarPrefixSet.update`  _(method)_

```python
def update(self, other: Any=(), /, **kwargs: Any) -> None
```

Bind every ``(prefix, namespace)`` of a mapping, pairs or keywords. All are checked before any is written, so a refused binding (``ValueError``) changes nothing.

**Parameters:**

- `other: Any = ()`
- `kwargs: Any`

**Returns:** `None`

**Source:** [starlayer.graph.prefixes.StarPrefixSet.update](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/prefixes.py#L138-L143)

---

<a id="entity-starlayer-sparql-star_query-StarQuery"></a>
### `StarQuery`  _(class)_

A SPARQL request, prepared once, bound with the options ``StarGraph.query()`` or ``StarGraph.update()`` otherwise takes per
call. One object for either form, so a request is kept and reused the same way: :meth:`query` for query text, :meth:`update` for
update text, each refusing the other's. :attr:`is_update` says which the text is.

``to_dict()`` and ``to_json()`` report what is bound (every option, ``None`` when unset), to read or log, not to rebuild the query.

The text is fixed, since the syntax check and the form (query or update) belong to it: :attr:`source`, :attr:`base` and :attr:`is_update`
are read-only, and a different text is a new object, made by :meth:`copy`. ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote (a function is only named there, so it is given back as a keyword). ``SETTINGS`` names the settings (the constructor arguments, which are also what ``copy()`` accepts); those in ``SETTABLE`` can be assigned and are
checked on assignment as on construction, as ``StarEntailment`` checks its settings; any other name is an ``AttributeError``, so a
misspelt attribute does not pass silently.

**Source:** [starlayer.sparql.star_query.StarQuery](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L81-L470)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-base"></a>
### `StarQuery.base`  _(method)_

```python
def base(self) -> str | None
```

The base IRI as given, or ``None``.

**Returns:** `str | None`

**Source:** [starlayer.sparql.star_query.StarQuery.base](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L219-L221)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-check"></a>
### `StarQuery.check`  _(method)_

```python
def check(self, data_graph: Any=None) -> Any
```

``starlayer.sparql.check_query`` on this object's text with its own parameters, so a caller repeats none of them; never run on the data.

The prefixes that count as declared are the ones the object was created with (``found_prefixes``) and, when ``data_graph`` is given (data for its prefixes, not
a setting), those the graph binds. Nothing is run on it.

**Parameters:**

- `data_graph: Any = None`

**Returns:** `Any`

**Source:** [starlayer.sparql.star_query.StarQuery.check](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L422-L443)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-copy"></a>
### `StarQuery.copy`  _(method)_

```python
def copy(self, source: str | None=None, **changes: Any) -> StarQuery
```

A new, separately checked ``StarQuery`` with the same parameters but ``source`` and ``changes`` applied: the way to a different text,
which an object never takes by assignment. The mappings are copied shallowly, so the copy and the original do not share them; the
bound graph and the entailment object are shared by reference, as they are held by reference anyway. Text of the other form is
allowed (query to update and back), but a parameter the new text cannot take, an ``entailment`` carried to update
text, raises the constructor's ``TypeError`` and is not dropped silently: pass ``None`` for it in ``changes``.

**Parameters:**

- `source: str | None = None`
- `changes: Any`

**Returns:** `StarQuery`

**Source:** [starlayer.sparql.star_query.StarQuery.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L223-L239)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-found_prefixes"></a>
### `StarQuery.found_prefixes`  _(method)_

```python
def found_prefixes(self) -> StarPrefixSet
```

The prefixes looked up when the object was made: those the text uses that neither its ``PREFIX`` lines nor ``prefixes`` declare, as
found in the default prefixes (the graph a run reads is asked when it runs and is not recorded here). The ``prefixes`` given are not in it. A copy: changing it changes nothing.

**Returns:** `StarPrefixSet`

**Source:** [starlayer.sparql.star_query.StarQuery.found_prefixes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L280-L283)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-from_dict"></a>
### `StarQuery.from_dict`  _(method)_

```python
def from_dict(cls, data: Any, **objects: Any) -> StarQuery
```

The query ``to_dict()`` described. ``custom_functions`` and ``custom_aggregate_functions`` are shown only by name, and an ``entailment`` that holds an ``ont_graph`` or a
loader that is not a plain ``StarLoader`` only by description: pass them as keywords named as the settings (``custom_functions=``, ``entailment=``) when the dict says they
were set, else ``FormatError`` kind ``"settings"`` names the setting. An unknown key is the same error; a value of the wrong type is the constructor's error.

**Parameters:**

- `data: Any`
- `objects: Any`

**Returns:** `StarQuery`

**Source:** [starlayer.sparql.star_query.StarQuery.from_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L334-L357)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-from_json"></a>
### `StarQuery.from_json`  _(method)_

```python
def from_json(cls, text: str, **objects: Any) -> StarQuery
```

The query ``to_json()`` wrote (see :meth:`from_dict`).

**Parameters:**

- `text: str`
- `objects: Any`

**Returns:** `StarQuery`

**Source:** [starlayer.sparql.star_query.StarQuery.from_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L360-L364)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-is_update"></a>
### `StarQuery.is_update`  _(method)_

```python
def is_update(self) -> bool
```

``True`` for SPARQL Update text (run with :meth:`update`), ``False`` for a query (run with :meth:`query`).

**Returns:** `bool`

**Source:** [starlayer.sparql.star_query.StarQuery.is_update](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L275-L277)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-prefixes"></a>
### `StarQuery.prefixes`  _(method)_

```python
def prefixes(self) -> StarPrefixSet
```

The prefixes of the query, as ``StarGraph.prefixes`` are those of a graph. Given a dict, pairs or nothing (``prefixes=`` or by
assignment here), the object has a ``StarPrefixSet`` of its own (INTERNAL) and this is that set, fully editable; the ``PREFIX`` lines of the
text are added to it when the object is made and when it is assigned (a name the set binds already is kept, not replaced). Given a
``StarPrefixSet``, the object holds that very set (SHARED) and this is a read-only view of it (``readonly``) that sees every change made to
it; every write through it raises ``ExecutionError`` kind ``"shared"`` and the text's lines are not added. A run resolves a prefix in the
text's own ``PREFIX`` lines, then here, then in ``found_prefixes``. ``copy()`` holds a shared set as it is and copies an internal one.

**Returns:** `StarPrefixSet`

**Source:** [starlayer.sparql.star_query.StarQuery.prefixes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L192-L199)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-query"></a>
### `StarQuery.query`  _(method)_

```python
def query(self, data_graph: Any) -> Any
```

Run the bound query against ``data_graph``. Update text raises ``ExecutionError`` (kind ``"unsupported"``) naming :meth:`update`.

Every setting is the object's own (``prefixes``, ``base``, ``initBindings``, ``entailment``, ``custom_functions``, ``custom_aggregate_functions``):
to run with others, assign the property or make a ``copy(...)`` with the change. Naming one here is a ``TypeError``.

**Parameters:**

- `data_graph: Any` - The graph to query (required): a ``StarGraph``, a dataset or a bare store. The object holds no graph.

**Returns:** `Any` - Whatever ``data_graph.query()`` itself returns for this query. A ``Result`` writes IRIs (``to_table``, ``to_csv``, ``to_json``) and a CONSTRUCT or DESCRIBE ``graph`` serializes with the graph's prefixes and, for names it does not bind, this query's (its text's ``PREFIX`` lines, then the object's ``prefixes``). A ``Result`` is written with the graph's prefixes, then the defaults, then the query's.

**Source:** [starlayer.sparql.star_query.StarQuery.query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L376-L420)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-source"></a>
### `StarQuery.source`  _(method)_

```python
def source(self) -> str
```

The SPARQL text as given.

**Returns:** `str`

**Source:** [starlayer.sparql.star_query.StarQuery.source](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L214-L216)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-standard_query"></a>
### `StarQuery.standard_query`  _(method)_

```python
def standard_query(self) -> str
```

The text in standard form, to keep or send on its own: a ``PREFIX`` line for every prefix it uses (one it declares and does not use is left out), each with the namespace a run resolves it
to, then the body as ``tree_to_sparql`` writes it. It parses with no prefixes given and means what the object's text means. Standard text of
standard text is itself. Nothing is written to any prefix set. Works for update text too, whatever the name says.

Raises:
    FormatError: (kind ``"sparql"``) The text cannot be read by StarLayer's parser (a query that calls a custom aggregate).

**Returns:** `str`

**Source:** [starlayer.sparql.star_query.StarQuery.standard_query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L285-L295)

---

<a id="entity-starlayer-sparql-star_query-StarQuery-update"></a>
### `StarQuery.update`  _(method)_

```python
def update(self, data_graph: Any) -> None
```

Run the bound SPARQL Update text on ``data_graph``, changing it. Query text raises ``ExecutionError`` (kind
``"unsupported"``) naming :meth:`query`.

**Parameters:**

- `data_graph: Any` - The graph to change (required): a ``StarGraph``, a dataset or a bare store.

**Returns:** `None`

**Source:** [starlayer.sparql.star_query.StarQuery.update](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/star_query.py#L445-L470)

---

<a id="entity-starlayer-shacl-validator-StarShacl"></a>
### `StarShacl`  _(class)_

A shapes graph (and optionally a scoring graph and an entailment regime), bound once, to validate, run rules against, or evaluate node
expressions over any number of data graphs.

Construct one per shapes set (``person_processor = StarShacl(person_shapes)``), then call ``validate`` / ``apply_shacl_rules`` /
``evaluate`` with the data graph you are checking. The processor holds no data graph: every call that reads data takes it as an argument.
``select_widgets`` needs no data graph unless a node or value is given. Shape-driven subgraph extraction is also the plain function
``starlayer.shacl.extract_subgraph()``.

``SETTINGS`` names the settings: the constructor arguments, which are also what ``copy()`` accepts. ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()``
wrote; the shapes graph, the scoring graph and any other setting that is not plain data are given back as keywords named as the setting (``StarShacl.from_dict(d, source=shapes)``).

``check()`` says whether the shapes graph holds together (its imports resolve, the meta-SHACL check passes when ``meta_shacl`` is set, the shapes compile) and returns the
problems as a ``Check``, as ``StarQuery.check()`` does for a query, without validating any data.

Two processors are equal when they hold the same shapes graph object and equal settings (unhashable).

A processor pickles by its settings (the shapes graph and every option, rebuilt through the constructor on load); a callable that Python cannot pickle, such as a
lambda or local function in a setting, makes it unpicklable.

**Everything that says HOW the processor works is the processor's own** and is not repeated on a call. That is the ``entailment``
(a ``starlayer.graph.StarEntailment``, or a regime IRI or an iterable of them: the regimes, the ontology graph, the OWL-Direct ``engine`` and
``timeout`` and the ``imports_loader`` / ``follow_imports`` that resolve the ``owl:imports`` of the ONTOLOGY graph and nothing else), the
shapes graph's own ``imports_loader`` and ``follow_imports``, the ``scoring_graph`` and ``implemented`` widgets, and every option
listed below. Each is a constructor argument, a property that can be assigned (checked by the same function as the constructor, and read
at the next call) and a change of :meth:`copy`; a call takes only what it is ABOUT (the data graph, a node, a shape, a focus, a role, a
goal). A keyword a call does not take is a ``TypeError``. To run with other settings, assign the property or make a ``copy(...)``.
Precedence is simply: the built-in default, then the value of the constructor or the property.

**Imports of the processor's graphs (#226).** ``follow_imports`` (a bool, ``True`` by default: SHACL asks a processor to follow the ``owl:imports``
closure of the shapes graph) and ``imports_loader`` are separate from the entailment object's (the ontology) and from the data
graph's (its own ``follow_imports`` and loader). They govern every graph the processor holds that can import: the shapes graph, the ``scoring_graph``
and the ``meta_shapes_extra`` graphs, so one loader serves the whole configuration and the graphs' own loaders are not read. With ``follow_imports=True``
every ``owl:imports`` of those graphs is loaded by ``imports_loader`` and merged in, or the call raises ``ExecutionError`` kind ``"import"`` with the IRIs
on ``unresolved``; the built-in ontologies (``sh:``, SHACL UI, SHACL-SHACL, SKOS) need no loader. With ``follow_imports=False`` the imports are not read and nothing
is raised. The shapes graph's own ``sh:entailment`` applies in every case (SHACL 1.2 Core), on top of whatever regime the object selects, for
that run alone: it never changes the object. The entailed copy of the data is kept by the object per store and per set of regimes, so every
class and call given the same object (``query()``, ``StarRules``, another processor) shares it, and it stays until the data is written to.

**A bad shapes graph is refused when the processor is built.** With a ``source``, the constructor reads and compiles the
shapes (every ``ShapeError`` that reading them can raise, constraint parameters included) and, with ``meta_shacl=True``, runs the
meta-SHACL check (``ShapeError`` of kind ``"meta"``); ``validate()`` reuses the compiled plan and the check's result. See ``__init__`` for what
is still found only at evaluation time, for ``owl:imports``, and for a shapes graph that changes afterwards. This applies to every use of the processor; the module-level ``validate()`` and ``apply_shacl_rules()`` check per call.

The options (the defaults are in the signature of ``__init__``, and each option reads back its effective value: ``allow_warnings`` and ``allow_infos`` ``False``, ``max_iterations`` 1000, ``max_triples`` 5,000,000; ``None`` is a value only where it is said to be one: ``rules`` and ``max_triples``, where it means no cap):

- validation, ``validate()`` and ``validate_each()``: ``rules`` (``None``: run rules when the shapes declare ``sh:entailment``; ``True``: always; ``False``: never), ``abort_on_first``,
  ``allow_warnings``, ``allow_infos``, ``meta_shacl``, ``meta_shapes_extra``, ``subclass_of_in_shapes_graph``,
  ``data_graph_iri``, ``shapes_graph_iri``, ``shapes_graph_resource`` (a named ``sh:ShapesGraph`` module of the shapes graph, also read by the
  other calls that read the shapes), ``specification_graph``, ``provenance``.
  ``subclass_of_in_shapes_graph=True`` (built-in: ``False``) is the SHACL 1.2 Core parameter of that name: ``rdfs:subClassOf`` triples for
  ``sh:class``, ``sh:targetClass``, implicit class targets and ``sh:rootClass`` are read from the shapes graph as well as the data graph.
- rules, ``apply_shacl_rules()``: ``include_source_rule_provenance``, ``rule_set`` (only the rules of this ``sh:RuleSet``), ``max_iterations`` (built-in:
  1000; an ``int``, not negative, zero allowed; ``None`` is the default), ``max_triples`` (built-in: 5,000,000 inferred triples; ``None`` removes
  the cap), and ``meta_shacl``, ``meta_shapes_extra`` and ``subclass_of_in_shapes_graph`` as above. ``allow_warnings`` and the other
  options that only describe a validation do not apply to it.
- ``rules`` is read by every method that reads a data graph (``validate()``, ``validate_each()``, ``evaluate()``, ``target_nodes()``, ``target_shapes()``, ``extract_subgraph()``, ``build_form()``, ``select_widgets()`` and ``explain_widgets()`` with a node or value, ``candidate_values()``, ``validate_value()``), so they all see the same data: the data plus what the rules infer. ``apply_shacl_rules()`` ignores it, since that call is what runs the rules.
- forms and widgets: ``implemented`` (the widget IRIs the application draws; not given: every widget; ``None`` or empty: none), ``scoring_graph``,
  ``suggestions``, ``languages``, ``read_only_graphs``,
  ``label_preference``, ``default_order``, ``default_namespace``, ``time_zone``, ``max_candidates`` and ``write_graph``.

**Source:** [starlayer.shacl.validator.StarShacl](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L615-L1526)

---

<a id="entity-starlayer-shacl-validator-StarShacl-apply_shacl_rules"></a>
### `StarShacl.apply_shacl_rules`  _(method)_

```python
def apply_shacl_rules(self, data_graph: Any) -> Any
```

Runs the rules of the bound shapes graph over ``data_graph``; see :func:`apply_shacl_rules`. The processor's ``include_source_rule_provenance``,
``rule_set``, ``shapes_graph_resource``, ``meta_shacl``, ``meta_shapes_extra``, ``subclass_of_in_shapes_graph``, ``max_iterations`` and ``max_triples``
are used (``allow_warnings`` and the other options that only describe a validation do not apply), and its ``entailment`` is the one the rules match
over; the shapes graph's ``sh:entailment`` applies too. The rules run on the data, the object's ``ont_graph`` (with what its imports load) and, when
the data graph's own ``follow_imports`` is true, its resolved imports, and select their targets from that merged graph (an ontology node can become a
focus node, as when the graphs are merged by hand); the result holds only triples not in that base.

**Parameters:**

- `data_graph: Any`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.apply_shacl_rules](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1271-L1290)

---

<a id="entity-starlayer-shacl-validator-StarShacl-build_form"></a>
### `StarShacl.build_form`  _(method)_

```python
def build_form(self, node_shape: Any, *, role: str='editor', data_graph: Any | None=None, inferred_graph: Any | None=None) -> StarForm
```

The ``StarForm`` of ``node_shape`` by the bound shapes graph, with ``data_graph`` (optional) for ``load_data`` and ``inferred_graph`` (triples read as
inferred); see :func:`build_form`. Everything else is the processor's: ``scoring_graph``, ``implemented``, ``suggestions``,
``languages``, ``read_only_graphs``, ``label_preference``, ``default_order``, ``default_namespace``, ``time_zone``,
``max_candidates``, ``write_graph``, ``subclass_of_in_shapes_graph``, and ``allow_warnings`` / ``allow_infos`` for ``StarFormDataField.validate``. The processor's ``entailment`` and ``rules`` are used (the shapes graph's ``sh:entailment`` applies in addition; what the rules infer is read as inferred), and the closure of the data graph is
computed here, once, and read as ``inferred_graph`` is (``sh:values`` values are computed over the data, the closure, the ``ont_graph`` and the followed
imports, as for :meth:`evaluate`; an unresolved ``owl:imports`` raises ``ExecutionError`` of kind ``"import"`` from ``build_form``).

**Parameters:**

- `node_shape: Any`
- `role: str = 'editor'`
- `data_graph: Any | None = None`
- `inferred_graph: Any | None = None`

**Returns:** `StarForm`

**Source:** [starlayer.shacl.validator.StarShacl.build_form](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1204-L1235)

---

<a id="entity-starlayer-shacl-validator-StarShacl-candidate_values"></a>
### `StarShacl.candidate_values`  _(method)_

```python
def candidate_values(self, property_shape: Any, *, data_graph: Any, focus: Any | None=None) -> Candidates
```

The values ``property_shape`` of the bound shapes graph allows for its path, in ``data_graph``; see :func:`candidate_values`. The
processor's ``entailment``, ``rules`` and imports settings (see the class) and ``subclass_of_in_shapes_graph`` option are used, and its ``allow_warnings`` / ``allow_infos`` decide what is valid. An explicit call asks for candidates, so the processor's ``suggestions`` (whether a form fills them) is not read.

**Parameters:**

- `property_shape: Any`
- `data_graph: Any`
- `focus: Any | None = None`

**Returns:** `Candidates`

**Source:** [starlayer.shacl.validator.StarShacl.candidate_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1168-L1183)

---

<a id="entity-starlayer-shacl-validator-StarShacl-check"></a>
### `StarShacl.check`  _(method)_

```python
def check(self, data_graph: Any=None) -> Check
```

Says whether the shapes graph holds together, without validating any data, as ``StarQuery.check()`` does for a query: it reads the shapes graph, resolves its
``owl:imports`` and those of the scoring graph (as ``follow_imports`` and ``imports_loader`` say), runs the meta-SHACL check when ``meta_shacl`` is set and compiles the shapes, and RETURNS what
it finds instead of raising ``ShapeError`` or ``ExecutionError``. A processor already refused a malformed shapes graph at construction, so this finds what
happened since (the shapes graph edited in place, an import that cannot be loaded) and what construction leaves for the first ``validate()`` (an
unresolved ``owl:imports`` with no loader).

``data_graph`` is accepted only so that ``check()`` has the same signature on ``StarQuery``, ``StarRules`` and ``StarShacl``; it is not used.

**Parameters:**

- `data_graph: Any = None`

**Returns:** `Check` - A ``Check`` (the result class of the other two checks; ``form`` is ``"SHAPES"``). Each ``Problem`` has a ``kind``: ``"imports"`` (an ``owl:imports`` of the shapes graph, the scoring graph or ``meta_shapes_extra`` that is not resolved; an error, as ``validate()`` and ``select_widgets()`` raise it), ``"meta"`` (one problem for each result of the meta-SHACL check, found with ``meta_shacl``) or ``"compile"`` (a malformed or unsupported shape, path, constraint parameter, query or rule). The severity is ``"error"``. ``ok`` is true exactly when constructing a processor on these shapes and calling ``validate()`` would not raise for the shapes graph.

**Source:** [starlayer.shacl.validator.StarShacl.check](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1022-L1069)

---

<a id="entity-starlayer-shacl-validator-StarShacl-clear_cache"></a>
### `StarShacl.clear_cache`  _(method)_

```python
def clear_cache(self) -> StarShacl
```

Drop what this processor keeps: the compiled plan, the shapes check, the kept results of the rules and what widget selection keeps for the shapes graphs (made again by the next call, which also raises a fault the shapes have acquired) and the
documents the ``imports_loader`` kept for the closure of the imports of the shapes graph, the scoring graph and ``meta_shapes_extra`` (the loader is asked again; its other documents stay). Its settings are never changed. The entailed copies belong to the ``StarEntailment`` object, shared
with whatever else holds it: ``entailment.clear_cache()`` drops them. Returns this object.

**Returns:** `StarShacl`

**Source:** [starlayer.shacl.validator.StarShacl.clear_cache](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L972-L989)

---

<a id="entity-starlayer-shacl-validator-StarShacl-close_shape"></a>
### `StarShacl.close_shape`  _(method)_

```python
def close_shape(self, shape: Any) -> Any
```

A copy of the whole bound shapes graph (or its ``shapes_graph_resource``) in which ``shape`` and the shapes it reaches as a value node's complete
description (``sh:node``, ``sh:qualifiedValueShape``, the members of ``sh:and`` / ``sh:or`` / ``sh:xone``) are
``sh:closed true``: the strict form an ``extract_subgraph`` fragment is checked against. Shapes that are not reached stay as
they are; nothing is removed. See ``shacl.engine.shapes_graphs.close_shape`` for the exact rules. The shapes graph's ``owl:imports`` are
resolved first, by the processor's ``imports_loader`` / ``follow_imports``; no regime is applied, since
the shapes graph is read as it is, so there is no ``entailment`` involved.

**Parameters:**

- `shape: Any`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.close_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1438-L1446)

---

<a id="entity-starlayer-shacl-validator-StarShacl-copy"></a>
### `StarShacl.copy`  _(method)_

```python
def copy(self, **changes: Any) -> StarShacl
```

A new processor with the same shapes graph, scoring graph, entailment, imports settings and options, and ``changes`` applied. The graphs and the
entailment object are shared by reference, as they are held by reference anyway; the other settings are copied. A name that is not a setting is a
``TypeError``. The new processor reads and checks its shapes as a processor does when it is made.

**Parameters:**

- `changes: Any`

**Returns:** `StarShacl`

**Source:** [starlayer.shacl.validator.StarShacl.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L782-L801)

---

<a id="entity-starlayer-shacl-validator-StarShacl-entailment"></a>
### `StarShacl.entailment`  _(method)_

```python
def entailment(self) -> StarEntailment
```

The ``StarEntailment`` every call uses unless it is given its own: what was given at construction or assigned, or the shared default
object of the regime set it named (``None``: no regime).

**Returns:** `StarEntailment`

**Source:** [starlayer.shacl.validator.StarShacl.entailment](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L926-L929)

---

<a id="entity-starlayer-shacl-validator-StarShacl-evaluate"></a>
### `StarShacl.evaluate`  _(method)_

```python
def evaluate(self, data_graph: Any, *, focus_nodes: Any | None=None, properties: Any | None=None, validate: bool=False) -> Any
```

Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of the bound shapes graph over ``data_graph``; see :func:`evaluate`.
``focus_nodes`` and ``properties`` say which nodes and properties; ``validate`` gates the values on validation. The processor's ``entailment``,
``rules`` and ``shapes_graph_resource`` are used; the shapes graph's ``sh:entailment`` applies in addition. The graph evaluated holds the data,
the object's ``ont_graph`` (with what its imports load) and, when the data graph's own ``follow_imports`` is true, its imports, so a ``sh:values``
expression can reach into the ontology.

**Parameters:**

- `data_graph: Any`
- `focus_nodes: Any | None = None`
- `properties: Any | None = None`
- `validate: bool = False`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.evaluate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1293-L1309)

---

<a id="entity-starlayer-shacl-validator-StarShacl-evaluate_expression"></a>
### `StarShacl.evaluate_expression`  _(method)_

```python
def evaluate_expression(self, expression: Any, focus: Any=None, *, data_graph: Any, scope: Mapping[Any, Any] | None=None) -> list
```

The nodes ``expression`` of the bound shapes graph gives for ``focus`` over ``data_graph``, in order; see :func:`evaluate_expression`. The data graph is read as given: no
entailment or rules are applied.

**Parameters:**

- `expression: Any`
- `focus: Any = None`
- `data_graph: Any`
- `scope: Mapping[Any, Any] | None = None`

**Returns:** `list`

**Source:** [starlayer.shacl.validator.StarShacl.evaluate_expression](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1506-L1511)

---

<a id="entity-starlayer-shacl-validator-StarShacl-explain_widgets"></a>
### `StarShacl.explain_widgets`  _(method)_

```python
def explain_widgets(self, *, property_shape: Any | None=None, node_shape: Any | None=None, path: Any | None=None, role: str, value_node: Any | None=None, data_graph: Any | None=None, widget: Any | None=None) -> Any
```

How :meth:`select_widgets` reaches its answer for one field, a ``property_shape`` or a ``path`` of a ``node_shape`` (every property shape with that
path): the widgets that matched, in the order selection tries them, and what happened to each, using the bound shapes graph; see
:func:`starlayer.shacl.explain_widgets`. The processor's ``scoring_graph``, ``implemented``, ``entailment`` and ``rules`` (as for :meth:`select_widgets`) are used; ``data_graph`` is required when a
``value_node`` is given, and ``widget`` names the one to explain.

Raises:
    ValueError: a ``value_node`` is given with no data graph.

**Parameters:**

- `property_shape: Any | None = None`
- `node_shape: Any | None = None`
- `path: Any | None = None`
- `role: str`
- `value_node: Any | None = None`
- `data_graph: Any | None = None`
- `widget: Any | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.explain_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1396-L1435)

---

<a id="entity-starlayer-shacl-validator-StarShacl-extract_shapes_graph"></a>
### `StarShacl.extract_shapes_graph`  _(method)_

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

**Source:** [starlayer.shacl.validator.StarShacl.extract_shapes_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1449-L1456)

---

<a id="entity-starlayer-shacl-validator-StarShacl-extract_subgraph"></a>
### `StarShacl.extract_subgraph`  _(method)_

```python
def extract_subgraph(self, data_graph: Any, *, shape: Any | None=None, focus_node: Any | None=None) -> Any
```

The subgraph of ``data_graph`` that ``shape`` and ``focus_node`` cover, using the bound shapes graph and the
processor's ontology graph; see :func:`starlayer.shacl.extract_subgraph`. The processor's ``entailment``, ``rules``, ``imports_loader``, ``follow_imports``
and ``shapes_graph_resource`` are used.

**Parameters:**

- `data_graph: Any`
- `shape: Any | None = None`
- `focus_node: Any | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.extract_subgraph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1378-L1393)

---

<a id="entity-starlayer-shacl-validator-StarShacl-follow_imports"></a>
### `StarShacl.follow_imports`  _(method)_

```python
def follow_imports(self) -> bool
```

Whether the shapes graph's ``owl:imports`` closure is followed (``True``, the default: every import must be resolved by ``imports_loader`` or be a built-in
ontology, else ``ExecutionError`` kind ``"import"``) or not read at all (``False``: nothing is loaded and nothing is raised). A new value is read at the next call.

**Returns:** `bool`

**Source:** [starlayer.shacl.validator.StarShacl.follow_imports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L953-L956)

---

<a id="entity-starlayer-shacl-validator-StarShacl-from_dict"></a>
### `StarShacl.from_dict`  _(method)_

```python
def from_dict(cls, data: Any, **objects: Any) -> StarShacl
```

The processor ``to_dict()`` described. The shapes graph and the scoring graph (``to_dict()`` shows their sizes), ``meta_shapes_extra``, ``specification_graph``,
``write_graph`` (shown by size or name), an ``entailment`` that holds an ``ont_graph`` or a loader that is not a plain ``StarLoader`` and an
``imports_loader`` that is not a plain ``StarLoader`` are not plain data: when the dict says one was set, pass it as the keyword named as the setting
(``source=shapes``), else ``FormatError`` kind ``"settings"`` names it. An unknown key is the same error; a value of the wrong type is the constructor's
error. The processor reads and checks its shapes as a constructor does.

**Parameters:**

- `data: Any`
- `objects: Any`

**Returns:** `StarShacl`

**Source:** [starlayer.shacl.validator.StarShacl.from_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L860-L907)

---

<a id="entity-starlayer-shacl-validator-StarShacl-from_json"></a>
### `StarShacl.from_json`  _(method)_

```python
def from_json(cls, text: str, **objects: Any) -> StarShacl
```

The processor ``to_json()`` wrote (see :meth:`from_dict`).

**Parameters:**

- `text: str`
- `objects: Any`

**Returns:** `StarShacl`

**Source:** [starlayer.shacl.validator.StarShacl.from_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L910-L914)

---

<a id="entity-starlayer-shacl-validator-StarShacl-implemented"></a>
### `StarShacl.implemented`  _(method)_

```python
def implemented(self) -> Any
```

The widget IRIs the application draws (``EVERY_WIDGET``: every widget; ``None`` or empty: none); the default of the widget calls.

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.implemented](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L774-L776)

---

<a id="entity-starlayer-shacl-validator-StarShacl-imports_loader"></a>
### `StarShacl.imports_loader`  _(method)_

```python
def imports_loader(self) -> StarLoader | None
```

The loader of the shapes graph's ``owl:imports`` (the processor's own: not the ``entailment`` object's, which serves the ontology graph, and not the
data graph's). Called with the IRI as a ``NamedNode`` (and ``kind="graph"`` when it declares ``kind``); returns a graph or ``None``. A new value is read at
the next call.

**Returns:** `StarLoader | None`

**Source:** [starlayer.shacl.validator.StarShacl.imports_loader](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L937-L941)

---

<a id="entity-starlayer-shacl-validator-StarShacl-infer_shacl_types"></a>
### `StarShacl.infer_shacl_types`  _(method)_

```python
def infer_shacl_types(self) -> Any
```

The ``rdf:type`` triples the bound shapes graph entails but does not state, with the reasons for each, as an ``InferredTypes``; see :func:`infer_shacl_types`.

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.infer_shacl_types](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1469-L1473)

---

<a id="entity-starlayer-shacl-validator-StarShacl-meta_validate"></a>
### `StarShacl.meta_validate`  _(method)_

```python
def meta_validate(self, *, add: Iterable[Any]=(), remove: Iterable[Any]=(), full: bool=False) -> MetaReport
```

Checks the bound shapes graph against SHACL's own shapes, or a proposed edit to it (``add``, ``remove``, ``full``) before it is made; see
:func:`meta_validate`. The processor's ``meta_shapes_extra``, ``imports_loader`` and ``follow_imports`` are used. Raises ``ShapeError`` kind ``"meta"``
when the shapes do not conform.

**Parameters:**

- `add: Iterable[Any] = ()`
- `remove: Iterable[Any] = ()`
- `full: bool = False`

**Returns:** `MetaReport`

**Source:** [starlayer.shacl.validator.StarShacl.meta_validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1459-L1466)

---

<a id="entity-starlayer-shacl-validator-StarShacl-node_label"></a>
### `StarShacl.node_label`  _(method)_

```python
def node_label(self, node: Any, *, data_graph: Any | None=None) -> Any
```

The label of one node; see :func:`node_label` and :meth:`node_labels`.

**Parameters:**

- `node: Any`
- `data_graph: Any | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.node_label](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1524-L1526)

---

<a id="entity-starlayer-shacl-validator-StarShacl-node_labels"></a>
### `StarShacl.node_labels`  _(method)_

```python
def node_labels(self, nodes: Any, *, data_graph: Any | None=None) -> dict[Any, Any]
```

The label of each of ``nodes`` as the forms label a value; see :func:`node_labels`. The processor's ``languages``, ``label_preference`` and
``subclass_of_in_shapes_graph`` are used.

**Parameters:**

- `nodes: Any`
- `data_graph: Any | None = None`

**Returns:** `dict[Any, Any]`

**Source:** [starlayer.shacl.validator.StarShacl.node_labels](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1514-L1521)

---

<a id="entity-starlayer-shacl-validator-StarShacl-path_values"></a>
### `StarShacl.path_values`  _(method)_

```python
def path_values(self, focus: Any, path: Any, *, data_graph: Any) -> frozenset[Any]
```

The value nodes at the end of ``path`` (a predicate IRI or a path written in the bound shapes graph), followed from ``focus`` through ``data_graph``; see
:func:`path_values`. The data graph is read as :meth:`validate` reads it: the processor's ``entailment``, ``rules`` and imports settings apply, and so does the shapes graph's ``sh:entailment``.

**Parameters:**

- `focus: Any`
- `path: Any`
- `data_graph: Any`

**Returns:** `frozenset[Any]`

**Source:** [starlayer.shacl.validator.StarShacl.path_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1497-L1503)

---

<a id="entity-starlayer-shacl-validator-StarShacl-referenced_shapes"></a>
### `StarShacl.referenced_shapes`  _(method)_

```python
def referenced_shapes(self, starting_points: Any) -> set[Any]
```

The named shapes that ``starting_points`` (one shape or an iterable of them) of the bound shapes graph refer to; see :func:`referenced_shapes`.

**Parameters:**

- `starting_points: Any`

**Returns:** `set[Any]`

**Source:** [starlayer.shacl.validator.StarShacl.referenced_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1483-L1487)

---

<a id="entity-starlayer-shacl-validator-StarShacl-refresh_imports"></a>
### `StarShacl.refresh_imports`  _(method)_

```python
def refresh_imports(self) -> StarShacl
```

Load the imports of the shapes graph, the scoring graph and the ``meta_shapes_extra`` graphs again. They are fetched once and kept: a change to the shapes graph merges what was fetched again and asks the
loader only for an import that is new. Call this when you know the imported documents themselves have changed. It drops the compiled plan too (made again by
the next call); that is all ``clear_cache()`` does as well. Returns this object.

**Returns:** `StarShacl`

**Source:** [starlayer.shacl.validator.StarShacl.refresh_imports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L965-L969)

---

<a id="entity-starlayer-shacl-validator-StarShacl-rule_dependencies"></a>
### `StarShacl.rule_dependencies`  _(method)_

```python
def rule_dependencies(self, starting_points: Any) -> set[Any]
```

Everything ``starting_points`` (one shape or an iterable of them) and their rules need to be copied and still run; see :func:`rule_dependencies`.

**Parameters:**

- `starting_points: Any`

**Returns:** `set[Any]`

**Source:** [starlayer.shacl.validator.StarShacl.rule_dependencies](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1490-L1494)

---

<a id="entity-starlayer-shacl-validator-StarShacl-scoring_graph"></a>
### `StarShacl.scoring_graph`  _(method)_

```python
def scoring_graph(self) -> Any | None
```

The scoring graph of ``shui:WidgetScore`` entries, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``).

**Returns:** `Any | None`

**Source:** [starlayer.shacl.validator.StarShacl.scoring_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1115-L1117)

---

<a id="entity-starlayer-shacl-validator-StarShacl-select_widgets"></a>
### `StarShacl.select_widgets`  _(method)_

```python
def select_widgets(self, *, node_shape: Any | None=None, property_shape: Any | None=None, path: Any | None=None, focus_node: Any | None=None, value_node: Any | None=None, role: str, data_graph: Any | None=None) -> WidgetSelection
```

Chooses a SHACL 1.2 UI widget for each property of the node shape ``node_shape``, or for the one field of it named by ``path`` and/or
``property_shape``, using the bound shapes graph.

Delegates to :func:`starlayer.shacl.select_widgets`; this method supplies the processor's ``scoring_graph`` (a layer added to the W3C widget scores; with
none bound ``shacl_ui_baseline``), ``implemented`` (the widgets the application draws; default every widget) and ``shapes_graph_resource``. What does not depend on the node is kept
between calls (``clear_cache()`` drops it), so asking for many nodes of one shape is fast.

**Parameters:**

- `node_shape: Any | None = None` - A ``sh:NodeShape`` of the shapes graph; its ``sh:property`` values are walked. text, the same path in SPARQL, a ``sh:path`` term or a predicate IRI), or both when they agree. A property shape without a node shape is an error.
- `property_shape: Any | None = None`
- `path: Any | None = None`
- `focus_node: Any | None = None` - Optional node whose properties are shown (``ex:alice``). With it, the values it has at the end of each property's path are found in ``data_graph``, and a matcher's ``shui:dataGraphShape`` is checked against each value.
- `value_node: Any | None = None` - With a ``property_shape``, one value to answer for (it need not be in the data). Not with ``focus_node``.
- `role: str` - ``"editor"`` or ``"viewer"``.
- `data_graph: Any | None = None` - The graph holding ``focus_node`` or ``value_node``; required when one of them is given.

**Returns:** `WidgetSelection`

**Source:** [starlayer.shacl.validator.StarShacl.select_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1312-L1375)

---

<a id="entity-starlayer-shacl-validator-StarShacl-shapes_graph_members"></a>
### `StarShacl.shapes_graph_members`  _(method)_

```python
def shapes_graph_members(self, shapes_graph_iri: Any) -> Any
```

The shapes and other elements that belong to the ``sh:ShapesGraph`` named ``shapes_graph_iri`` in the bound shapes graph; see :func:`shapes_graph_members`.

**Parameters:**

- `shapes_graph_iri: Any`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.shapes_graph_members](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1476-L1480)

---

<a id="entity-starlayer-shacl-validator-StarShacl-source"></a>
### `StarShacl.source`  _(method)_

```python
def source(self) -> Any
```

The shapes graph, as an Oxigraph-backed graph (``StarGraph`` / ``StarDataset``).

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.StarShacl.source](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1097-L1099)

---

<a id="entity-starlayer-shacl-validator-StarShacl-target_nodes"></a>
### `StarShacl.target_nodes`  _(method)_

```python
def target_nodes(self, *, data_graph: Any, shape: Any) -> TargetNodes
```

The nodes ``shape`` targets in ``data_graph``, as ``validate()`` resolves them. The processor's ``entailment``, shapes-graph imports settings and
``subclass_of_in_shapes_graph`` option are used; the shapes graph's ``sh:entailment`` applies in addition, and so does the processor's ``rules`` (see the class).

**Parameters:**

- `data_graph: Any`
- `shape: Any`

**Returns:** `TargetNodes`

**Source:** [starlayer.shacl.validator.StarShacl.target_nodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1138-L1150)

---

<a id="entity-starlayer-shacl-validator-StarShacl-target_shapes"></a>
### `StarShacl.target_shapes`  _(method)_

```python
def target_shapes(self, *, node: Any, data_graph: Any) -> TargetShapes
```

The shapes of the bound shapes graph that target ``node`` in ``data_graph``; see :func:`target_shapes`. The settings are the processor's, as for
:meth:`target_nodes`.

**Parameters:**

- `node: Any`
- `data_graph: Any`

**Returns:** `TargetShapes`

**Source:** [starlayer.shacl.validator.StarShacl.target_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1153-L1165)

---

<a id="entity-starlayer-shacl-validator-StarShacl-validate"></a>
### `StarShacl.validate`  _(method)_

```python
def validate(self, data_graph: Any) -> ValidationReport
```

Validates ``data_graph`` against the bound shapes graph; see :func:`validate`. A ``StarDataset`` is read as one graph the way it says: its ``default_union``
(the union of all its graphs, the default, or its default graph only); ``validate_each()`` validates each graph on its own.

Every option is the processor's (``rules``, ``abort_on_first``, ``allow_warnings``, ``allow_infos``,
``meta_shacl``, ``meta_shapes_extra``, ``subclass_of_in_shapes_graph``, ``data_graph_iri``, ``shapes_graph_iri``, ``shapes_graph_resource``,
``specification_graph``, ``provenance``), and so are the ``entailment`` and the shapes graph's imports settings; the shapes
graph's ``sh:entailment`` applies in addition. A keyword here is a ``TypeError``: assign the property or make a ``copy()``.

**Parameters:**

- `data_graph: Any`

**Returns:** `ValidationReport`

**Source:** [starlayer.shacl.validator.StarShacl.validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1238-L1261)

---

<a id="entity-starlayer-shacl-validator-StarShacl-validate_each"></a>
### `StarShacl.validate_each`  _(method)_

```python
def validate_each(self, dataset: Any) -> dict[Any, ValidationReport]
```

Validates each graph of ``dataset`` (a dataset) with :meth:`validate`; the shapes are parsed once for the whole batch. ``dataset`` and the
result's keys are as for the module function :func:`validate_each`; every option is the processor's.

**Parameters:**

- `dataset: Any`

**Returns:** `dict[Any, ValidationReport]`

**Source:** [starlayer.shacl.validator.StarShacl.validate_each](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1264-L1268)

---

<a id="entity-starlayer-shacl-validator-StarShacl-validate_value"></a>
### `StarShacl.validate_value`  _(method)_

```python
def validate_value(self, property_shape: Any, focus: Any, value: Any, *, data_graph: Any) -> ValueValidation
```

Whether ``value`` would be accepted by ``property_shape`` of the bound shapes graph, for ``focus`` in
``data_graph``; see :func:`validate_value`. The processor's ``allow_warnings`` / ``allow_infos``, ``subclass_of_in_shapes_graph``, ``entailment``, ``rules`` and imports settings apply.

**Parameters:**

- `property_shape: Any`
- `focus: Any`
- `value: Any`
- `data_graph: Any`

**Returns:** `ValueValidation`

**Source:** [starlayer.shacl.validator.StarShacl.validate_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L1186-L1201)

---

<a id="entity-starlayer-help-help_index"></a>
### `help_index`  _(function)_

```python
def help_index() -> Help
```

What StarLayer exports, by area: each class and function with its one-line summary. ``cls.help()`` and ``function.help()`` say more.

**Returns:** `Help`

**Source:** [starlayer.help.help_index](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/help.py#L163-L183)

---

## `starlayer.graph`

[Back to overview](api-overview.generated.md#starlayergraph)

<a id="entity-starlayer-graph-bnode_align-Alignment"></a>
### `Alignment`  _(class)_

The result of aligning the blank nodes of a graph to a reference. ``graph``: a copy of the aligned graph whose blank nodes carry the reference's labels where they were paired and fresh labels elsewhere.
``pairs``: one ``BlankNodePair`` for each blank node of the original graph.

**Source:** [starlayer.graph.bnode_align.Alignment](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L61-L70)

---

<a id="entity-starlayer-graph-bnode_align-Alignment-of_kind"></a>
### `Alignment.of_kind`  _(method)_

```python
def of_kind(self, kind: str) -> list[BlankNodePair]
```

The pairs of one kind: ``"exact"``, ``"approximate"`` or ``"unmatched"``.

**Parameters:**

- `kind: str`

**Returns:** `list[BlankNodePair]`

**Source:** [starlayer.graph.bnode_align.Alignment.of_kind](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L68-L70)

---

<a id="entity-starlayer-graph-bnode_align-BlankNodePair"></a>
### `BlankNodePair`  _(class)_

A blank node of the graph, the blank node of the reference it was paired with (``None`` when ``kind`` is ``"unmatched"``), how it was paired
(``"exact"``, ``"approximate"`` or ``"unmatched"``) and, for a pair made by overlap, its overlap score and the number of edges of
the larger node that the other lacks (``changes``).

**Source:** [starlayer.graph.bnode_align.BlankNodePair](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L46-L55)

---

<a id="entity-starlayer-graph-endpoint-Endpoint"></a>
### `Endpoint`  _(class)_

A SPARQL endpoint: ``query_url`` for reads and ``update_url`` (omitted: read-only) for writes. ``auth`` is a
``(user, password)`` pair for HTTP Basic, ``headers`` any extra request headers.

**Source:** [starlayer.graph.endpoint.Endpoint](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L54-L152)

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

**Source:** [starlayer.graph.endpoint.Endpoint.ask](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L127-L129)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-pull"></a>
### `Endpoint.pull`  _(method)_

```python
def pull(self, graph: Any=None) -> list[tuple[Any, Any, Any]]
```

Every triple of one graph of the endpoint (``None`` / ``DefaultGraph``: the default graph), read whole.

**Parameters:**

- `graph: Any = None`

**Returns:** `list[tuple[Any, Any, Any]]`

**Source:** [starlayer.graph.endpoint.Endpoint.pull](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L137-L140)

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

**Source:** [starlayer.graph.endpoint.Endpoint.pull_quads](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L143-L152)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-query"></a>
### `Endpoint.query`  _(method)_

```python
def query(self, text: str) -> Any
```

Run a query: ``QuerySolutions`` for SELECT, ``QueryBoolean`` for ASK, a list of ``(s, p, o)`` tuples for CONSTRUCT / DESCRIBE (the
whole answer is read; ``stream()`` is for a large one).

**Parameters:**

- `text: str`

**Returns:** `Any`

**Source:** [starlayer.graph.endpoint.Endpoint.query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L117-L125)

---

<a id="entity-starlayer-graph-endpoint-Endpoint-stream"></a>
### `Endpoint.stream`  _(method)_

```python
def stream(self, text: str) -> Iterator[Any]
```

Run a query and yield its result as it arrives: ``QuerySolutions`` or ``QueryBoolean``, or an iterator of ``(s, p, o)`` tuples. The
result must be consumed inside the block.

**Parameters:**

- `text: str`

**Returns:** `Iterator[Any]`

**Source:** [starlayer.graph.endpoint.Endpoint.stream](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L106-L115)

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

**Source:** [starlayer.graph.endpoint.Endpoint.update](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/endpoint.py#L131-L135)

---

<a id="entity-starlayer-errors-EndpointError"></a>
### `EndpointError`  _(class)_

A SPARQL endpoint failed: it could not be reached, answered with an error status or answered in a form StarLayer cannot read.
Still an ``OSError`` (a network failure is an I/O error), so ``except OSError`` keeps working; one class, like the others.

``kind`` says what failed (a plain string, one of ``KINDS``: the mapping of every kind to its meaning). ``status`` (second
positional argument, default ``None``) is the HTTP status, set for kind ``"http"`` (kind ``"read-only"`` is refused before anything is sent, so it has none; a read-only
server that refuses an update is kind ``"http"`` with its 403 or 405). ``context`` (default ``None``) is the URL
involved, also in the message. Catch ``EndpointError`` and test ``error.kind``; ``reraise_unless`` does the test inside a clause.

**Source:** [starlayer.errors.EndpointError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L239-L265)

---

<a id="entity-starlayer-graph-delta-GraphDelta"></a>
### `GraphDelta`  _(class)_

The difference between two graphs: the ``added`` and ``removed`` triples. A delta that is not empty is true; the two sets do not overlap.

**Source:** [starlayer.graph.delta.GraphDelta](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L38-L83)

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

**Source:** [starlayer.graph.delta.GraphDelta.applied_to](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L80-L83)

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

**Source:** [starlayer.graph.delta.GraphDelta.apply](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L68-L74)

---

<a id="entity-starlayer-graph-delta-GraphDelta-inverse"></a>
### `GraphDelta.inverse`  _(method)_

```python
def inverse(self) -> GraphDelta
```

The delta that undoes this one: what was added is removed and what was removed is added.

**Returns:** `GraphDelta`

**Source:** [starlayer.graph.delta.GraphDelta.inverse](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L59-L61)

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

**Source:** [starlayer.graph.delta.GraphDelta.then](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L63-L66)

---

<a id="entity-starlayer-graph-delta-GraphDelta-undo"></a>
### `GraphDelta.undo`  _(method)_

```python
def undo(self, graph: Any) -> Any
```

Add ``removed`` back to ``graph`` and remove ``added``, in place; returns ``graph``. It is ``inverse().apply(graph)``, so it is an exact undo only if ``graph`` has not changed since the delta was applied.

**Parameters:**

- `graph: Any`

**Returns:** `Any`

**Source:** [starlayer.graph.delta.GraphDelta.undo](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L76-L78)

---

<a id="entity-starlayer-graph-profile-GraphProfile"></a>
### `GraphProfile`  _(class)_

The profile of a graph: ``classes``, ``properties``, ``subjects``, ``instances(cls)``, ``types_of(node)``, ``class_properties(cls)``,
``properties_of(nodes)`` and ``graphs``.

**Source:** [starlayer.graph.profile.GraphProfile](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L43-L129)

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

**Source:** [starlayer.graph.profile.GraphProfile.class_properties](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L127-L129)

---

<a id="entity-starlayer-graph-profile-GraphProfile-classes"></a>
### `GraphProfile.classes`  _(method)_

```python
def classes(self) -> dict[Any, int]
```

``{class: number of instances}`` for the classes the graph has instances of (exactly that class, not its subclasses).

**Returns:** `dict[Any, int]`

**Source:** [starlayer.graph.profile.GraphProfile.classes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L93-L95)

---

<a id="entity-starlayer-graph-profile-GraphProfile-graphs"></a>
### `GraphProfile.graphs`  _(method)_

```python
def graphs(self) -> dict[Any, GraphProfile]
```

``{graph name: the profile of that graph}`` for every graph of a dataset, the default graph (``DefaultGraph``) and empty named graphs
included. For a graph, its own name and this profile.

**Returns:** `dict[Any, GraphProfile]`

**Source:** [starlayer.graph.profile.GraphProfile.graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L87-L90)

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

**Source:** [starlayer.graph.profile.GraphProfile.instances](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L107-L109)

---

<a id="entity-starlayer-graph-profile-GraphProfile-properties"></a>
### `GraphProfile.properties`  _(method)_

```python
def properties(self) -> dict[Any, int]
```

``{property: number of triples}`` for every predicate of the graph.

**Returns:** `dict[Any, int]`

**Source:** [starlayer.graph.profile.GraphProfile.properties](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L98-L100)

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

**Source:** [starlayer.graph.profile.GraphProfile.properties_of](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L115-L125)

---

<a id="entity-starlayer-graph-profile-GraphProfile-subjects"></a>
### `GraphProfile.subjects`  _(method)_

```python
def subjects(self) -> frozenset
```

Every subject of the graph (typed or not).

**Returns:** `frozenset`

**Source:** [starlayer.graph.profile.GraphProfile.subjects](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L103-L105)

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

**Source:** [starlayer.graph.profile.GraphProfile.types_of](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L111-L113)

---

<a id="entity-starlayer-graph-namespaces-Namespace"></a>
### `Namespace`  _(class)_

A namespace of pyoxigraph ``NamedNode`` constants: ``SH.minCount``, ``SH["class"]``. Terms are created once.

**Source:** [starlayer.graph.namespaces.Namespace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L15-L71)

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

**Source:** [starlayer.graph.namespaces.Namespace.term](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L48-L50)

---

<a id="entity-starlayer-graph-namespaces-Namespace-to_dict"></a>
### `Namespace.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, str]
```

The namespace IRI, ``{"namespace": ...}``. (A term named ``to_dict`` is ``ns["to_dict"]``.)

**Returns:** `dict[str, str]`

**Source:** [starlayer.graph.namespaces.Namespace.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L38-L40)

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

**Source:** [starlayer.graph.namespaces.Namespace.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/namespaces.py#L42-L46)

---

<a id="entity-starlayer-graph-profile-PropertyUse"></a>
### `PropertyUse`  _(class)_

How a set of nodes uses one property.

**Source:** [starlayer.graph.profile.PropertyUse](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L31-L38)

---

<a id="entity-starlayer-graph-execution-result-Result"></a>
### `Result`  _(class)_

A pyoxigraph query result read like an rdflib one: rows, bindings, triples or a boolean, by query form.

**Source:** [starlayer.graph.execution.result.Result](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L186-L395)

---

<a id="entity-starlayer-graph-execution-result-Result-bindings"></a>
### `Result.bindings`  _(method)_

```python
def bindings(self) -> list[dict[str, Any]]
```

The SELECT solutions as ``{name: term}`` dicts, with unbound variables absent.

**Returns:** `list[dict[str, Any]]`

**Source:** [starlayer.graph.execution.result.Result.bindings](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L247-L249)

---

<a id="entity-starlayer-graph-execution-result-Result-from_answer"></a>
### `Result.from_answer`  _(method)_

```python
def from_answer(cls, answer: bool, prefixes: Any=None, blanks: Any=None) -> Result
```

An ASK result holding ``answer``, for a yes/no answer that did not come from a query on a store; built as ``from_solutions`` is.

**Parameters:**

- `answer: bool`
- `prefixes: Any = None`
- `blanks: Any = None`

**Returns:** `Result`

**Source:** [starlayer.graph.execution.result.Result.from_answer](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L222-L225)

---

<a id="entity-starlayer-graph-execution-result-Result-from_solutions"></a>
### `Result.from_solutions`  _(method)_

```python
def from_solutions(cls, names: Any, rows: Any, prefixes: Any=None, blanks: Any=None) -> Result
```

A SELECT result from solutions that did not come from a query on a store (the answers of an SRL goal): ``names`` are the variable names
in column order and each row is a sequence of terms in that order (``None`` for unbound). It is built the way ``serialize`` and the
remote endpoint do, through SPARQL Query Results JSON read by Oxigraph, so the result is the same kind of object as a queried one.

**Parameters:**

- `names: Any`
- `rows: Any`
- `prefixes: Any = None`
- `blanks: Any = None`

**Returns:** `Result`

**Source:** [starlayer.graph.execution.result.Result.from_solutions](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L210-L219)

---

<a id="entity-starlayer-graph-execution-result-Result-graph"></a>
### `Result.graph`  _(method)_

```python
def graph(self) -> Any
```

The CONSTRUCT or DESCRIBE triples as a new in-memory ``StarGraph``, built once. It carries the queried graph's prefixes and, for the names that graph does not bind, the
prefixes the query ran with, so Turtle abbreviates with them.

**Returns:** `Any`

**Source:** [starlayer.graph.execution.result.Result.graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L262-L272)

---

<a id="entity-starlayer-graph-execution-result-Result-rows"></a>
### `Result.rows`  _(method)_

```python
def rows(self) -> list[Row]
```

The SELECT solutions, read from the one-shot stream once; other query forms raise ``ValueError`` (the result is not in a state the read can use).

**Returns:** `list[Row]`

**Source:** [starlayer.graph.execution.result.Result.rows](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L242-L244)

---

<a id="entity-starlayer-graph-execution-result-Result-serialize"></a>
### `Result.serialize`  _(method)_

```python
def serialize(self, destination: Any=None, format: Any=None, **options: Any) -> str | None
```

Write the result in ``format``.

SELECT and ASK: SPARQL Query Results ``"json"`` (default), ``"xml"``, ``"csv"`` or ``"tsv"`` (a name, a media type such as
``"text/csv"``, a file extension or a ``pyoxigraph.QueryResultsFormat``); Oxigraph writes them. CONSTRUCT and DESCRIBE:
any RDF format of ``StarGraph.serialize`` (Turtle by default), and ``options`` are its options (``prefixes=``, ...).

``destination`` is a file path, a file object, or ``None``, which returns the text. A SELECT is read from the one-shot
stream first (the same rows as ``rows``), so this works before or after reading them.

**Parameters:**

- `destination: Any = None`
- `format: Any = None`
- `options: Any`

**Returns:** `str | None`

**Source:** [starlayer.graph.execution.result.Result.serialize](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L334-L368)

---

<a id="entity-starlayer-graph-execution-result-Result-to_csv"></a>
### `Result.to_csv`  _(method)_

```python
def to_csv(self, iris: str='short', skip_language: bool=False) -> str
```

The cells of ``to_table()`` as CSV text: a header line and one line for each SELECT row or CONSTRUCT or DESCRIBE triple, or a ``boolean`` column holding
``true`` or ``false`` for ASK. IRIs are abbreviated with the prefixes of the queried graph, then the default ones, then those of the query; ``iris="full"`` writes them whole; a language-tagged
literal is written ``"text"@lang`` unless ``skip_language=True``. ``serialize(format="csv")`` writes the standard SPARQL results CSV instead (whole IRIs).

**Parameters:**

- `iris: str = 'short'`
- `skip_language: bool = False`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Result.to_csv](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L325-L331)

---

<a id="entity-starlayer-graph-execution-result-Result-to_dict"></a>
### `Result.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole result as plain Python values, with whole IRIs and each literal as a dict with its datatype or language:
``{"variables", "rows"}`` for SELECT (see ``Row.to_dict``), ``{"boolean"}`` for ASK, ``{"triples"}`` (three terms each) for CONSTRUCT
and DESCRIBE. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.graph.execution.result.Result.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L275-L279)

---

<a id="entity-starlayer-graph-execution-result-Result-to_json"></a>
### `Result.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The result as JSON text for reading: a literal as its text, an IRI abbreviated with the prefixes of the queried graph, then the default ones, then those of the query for an IRI neither can abbreviate. ``prefix_map=True``
adds a ``"prefixes"`` entry saying what the ones used stand for; ``typed=True`` and ``iris="full"`` together write what ``to_dict``
returns. ``serialize(format="json")`` writes the standard SPARQL results JSON instead.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Result.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L293-L300)

---

<a id="entity-starlayer-graph-execution-result-Result-to_table"></a>
### `Result.to_table`  _(method)_

```python
def to_table(self, iris: str='short', skip_language: bool=False) -> str
```

The result as aligned text for reading: a header, a rule and one line for each SELECT row (an unbound variable is blank), the
subject, predicate and object of each CONSTRUCT or DESCRIBE triple, or ``true`` or ``false`` for ASK. IRIs are abbreviated with the
prefixes of the queried graph, then the default ones, then those of the query; ``iris="full"`` writes them whole. A language-tagged literal is written ``"text"@lang`` (with its
base direction, ``"text"@lang--dir``); ``skip_language=True`` writes its text alone.

**Parameters:**

- `iris: str = 'short'`
- `skip_language: bool = False`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Result.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L315-L323)

---

<a id="entity-starlayer-graph-execution-result-Result-triples"></a>
### `Result.triples`  _(method)_

```python
def triples(self) -> list[tuple[Any, Any, Any]]
```

The CONSTRUCT or DESCRIBE triples, read from the one-shot stream once; other forms raise ``ValueError`` (the result is not in a state the read can use).

**Returns:** `list[tuple[Any, Any, Any]]`

**Source:** [starlayer.graph.execution.result.Result.triples](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L253-L259)

---

<a id="entity-starlayer-graph-execution-result-Row"></a>
### `Row`  _(class)_

One solution: a tuple of terms in ``vars`` order (``None`` for an unbound variable) that can also be read by name:
``row["x"]``, ``row[Variable("x")]``, ``row.x``, ``row.get("x")``, ``row.asdict()``.

**Source:** [starlayer.graph.execution.result.Row](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L31-L100)

---

<a id="entity-starlayer-graph-execution-result-Row-asdict"></a>
### `Row.asdict`  _(method)_

```python
def asdict(self) -> dict[str, Any]
```

Map variable name to term, leaving unbound variables out.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.graph.execution.result.Row.asdict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L80-L82)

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

**Source:** [starlayer.graph.execution.result.Row.get](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L72-L78)

---

<a id="entity-starlayer-graph-execution-result-Row-to_dict"></a>
### `Row.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

Map variable name to the term, leaving unbound variables out: a whole IRI, and a literal as a dict with its value and its datatype
or language. What ``to_json(typed=True, iris="full")`` writes.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.graph.execution.result.Row.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L84-L89)

---

<a id="entity-starlayer-graph-execution-result-Row-to_json"></a>
### `Row.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, typed: bool=False, iris: str='short') -> str
```

The row as JSON text, with each literal as its text and each IRI abbreviated with the prefixes of the queried graph, then the default ones, then those of the query for an IRI neither can abbreviate. ``typed=True``
and ``iris="full"`` together write what ``to_dict`` returns. (A row has no place for a prefix map, so ``True`` is the same as ``False``.)

**Parameters:**

- `indent: int | None = 2`
- `typed: bool = False`
- `iris: str = 'short'`

**Returns:** `str`

**Source:** [starlayer.graph.execution.result.Row.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/execution/result.py#L94-L100)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment"></a>
### `StarEntailment`  _(class)_

The regimes to apply, the settings that shape the closure, and the entailed copies made under them. ``SETTINGS`` names the settings
(the constructor arguments, which are also what ``copy()`` accepts). ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote (``ont_graph`` is given back as a keyword).

Settings are mutable, and changing one discards the object's copies (they were made under the old value); ``timeout`` is the one
exception, since a kept copy does not depend on it. Equality compares the six settings (a graph or a loader by identity), never the
copies, and the object is unhashable: equal objects do not share copies, so a value hash would mislead. Sharing is by identity: give
the one object to every caller that should share a closure.

A bare regime or iterable of regimes is the shorthand for an object with no other setting (``resolve``), and is read-only and shared
per process, so ``query()`` and ``validate()`` on one graph still find one copy. ``engine`` and ``timeout`` apply to OWL-Direct only
and are ignored for another regime set, so ``regimes`` can be changed without clearing them. The cross-field check (``engine`` with OWL-Direct) run on construction as a whole and again when a view is made, not on each assignment.

``ont_graph`` is an ontology kept apart from the data and supplied with it. Its triples, and the triples of the ontologies its own
``owl:imports`` load (resolved by ``imports_loader``), are merged IN FULL into the base graph for every action: queries (``query()``,
``StarQuery``), rule sets (``StarRules``), SHACL rules, ``evaluate``, forms, and validation (``validate``, ``validate_each``,
``target_nodes``, ``target_shapes``, ``extract_subgraph``, ``select_widgets``). The actions run on the data, the ontology and what the regime
entails, as if the ontology had been merged into the data graph by hand before the regime was applied: a constraint can be satisfied by a
triple only the ontology holds, and an ontology node can be validated or targeted. (SHACL Core 6.2 expects the data graph to include the
ontology axioms; StarLayer reads the whole supplied ontology, not only its axioms.) ``infer()`` and ``apply_srl_rules()`` leave the
ontology out of what they return, since they return only triples that are not in the base. A change to the ontology graph discards the
copy at the next call: a kept copy is reused while the store's write count and the ontology's are unchanged, and made again otherwise (``clear_cache()`` drops the copies at once).

``follow_imports`` (a bool, ``True`` by default) and ``imports_loader`` govern the ``owl:imports`` of the ``ont_graph`` ONLY: with
``True`` the closure of the ontology's imports is loaded by this object's ``imports_loader`` and merged with the ontology (every import must be
found, else ``ExecutionError`` kind ``"import"``); with ``False`` none is read and no loader is needed. The ontology graph's own
``follow_imports`` and ``imports_loader`` are not read. They never affect the DATA graph: its imports are followed
when the data graph's own ``follow_imports`` is true (read with the graph's own ``imports_loader``), and not at all otherwise, with or
without a regime (#226; this reverses the reasoner-only loading of #224 and #225). Nor do they affect a shapes graph or a rule set's ``IMPORTS``:
those are the ``follow_imports`` and ``imports_loader`` of ``StarShacl`` and ``StarRules`` (and of the calls that take them), and this
object's loader is never asked for them.

A graph that follows its imports keeps its own resolved copy (``graph/followed.py``); the kept copy of this object is built on top of
it, so the base of every action is the data, the data graph's imports (when it follows them), the ontology and what the regime entails.
``infer()`` and ``apply_srl_rules()`` results leave all of them out.

``with_extra_regimes`` is how a shapes graph's ``sh:entailment`` applies for one run without changing the user's settings: a derived
read-only object whose copies live in the original's cache under their own key.

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L82-L399)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-adds_to"></a>
### `StarEntailment.adds_to`  _(method)_

```python
def adds_to(self, data_graph: Any) -> bool
```

Whether ``view(data_graph)`` can differ from ``data_graph``: a regime, an ``ont_graph``, or the graph's own ``follow_imports``. A caller
that must stay as it was with none of them (``query()``, a form) does not resolve any import then.

**Parameters:**

- `data_graph: Any`

**Returns:** `bool`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.adds_to](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L188-L193)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-clear_cache"></a>
### `StarEntailment.clear_cache`  _(method)_

```python
def clear_cache(self, data_graph: Any=None) -> StarEntailment
```

Drop what this object keeps: the entailed copies it holds for ``data_graph``'s store only, or, when none is given, for every store and the fetched imports of its
``ont_graph`` as well (as ``refresh_imports()`` does, the loader is asked again). Its settings are never changed and the object stays usable; the next use makes what it
needs again. On an object made by ``with_extra_regimes`` this clears the original's copies too, since they are held together. Returns the object.

**Parameters:**

- `data_graph: Any = None`

**Returns:** `StarEntailment`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.clear_cache](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L174-L186)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-copy"></a>
### `StarEntailment.copy`  _(method)_

```python
def copy(self, **changes: Any) -> StarEntailment
```

A new, writable object with the same settings but ``changes`` applied and no copies of its own (it never shares them).

**Parameters:**

- `changes: Any`

**Returns:** `StarEntailment`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L290-L295)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-from_dict"></a>
### `StarEntailment.from_dict`  _(method)_

```python
def from_dict(cls, data: Any, **objects: Any) -> StarEntailment
```

The object ``to_dict()`` described. ``ont_graph`` (a graph) and an ``imports_loader`` that is not a plain ``StarLoader`` are shown only as a description or a name: pass
them as the keywords ``ont_graph=`` and ``imports_loader=`` when the dict says they were set, else ``FormatError`` kind ``"settings"`` names the setting. An unknown key is
the same error; a value of the wrong type is the constructor's error.

**Parameters:**

- `data: Any`
- `objects: Any`

**Returns:** `StarEntailment`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.from_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L350-L354)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-from_json"></a>
### `StarEntailment.from_json`  _(method)_

```python
def from_json(cls, text: str, **objects: Any) -> StarEntailment
```

The object ``to_json()`` wrote (see :meth:`from_dict`).

**Parameters:**

- `text: str`
- `objects: Any`

**Returns:** `StarEntailment`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.from_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L357-L361)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-refresh_imports"></a>
### `StarEntailment.refresh_imports`  _(method)_

```python
def refresh_imports(self) -> StarEntailment
```

Load the imports of the ``ont_graph`` again. They are fetched once and kept: a change to the ontology graph merges what was fetched again and asks
the loader only for an import that is new. Call this when you know the imported documents themselves have changed. It drops the documents the ``imports_loader`` kept for the closure of the ontology's imports (the loader's other documents stay). The entailed copies that
depended on the old documents are made again by the next action (they are keyed by the ontology with its imports). Returns this object.

**Returns:** `StarEntailment`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.refresh_imports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L195-L202)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-view"></a>
### `StarEntailment.view`  _(method)_

```python
def view(self, data_graph: Any, *, _report_inconsistent: bool=False) -> Any
```

The graph an action reads as its base, with the entailment the data graph itself holds applied first: a graph that holds a
``StarEntailment`` (``StarGraph(entailment=)``, ``graph.entailment``) is only ever read as what that object makes of it (its imports,
its ontology, what its regimes entail), and this object then works over that result, so the base is the data graph's own, then this
object's. A caller cannot replace or drop what the graph holds; the graph's own ``infer(entailment=)`` is the one call that names another
for itself. When the graph holds this very object (or the one this was derived from) it is applied once.

What this object makes of the graph as it is read: ``data_graph`` itself when there is nothing to add, else the closed read-only copy of its store
that this object keeps (made, or found while the store has not been written to since). Every import is resolved first (the data graph's own,
when it follows them, with its own loader; the ontology's with this object's loader and flags), so an unresolved one raises before any reasoning. An OWL regime
that finds the data inconsistent raises ``ExecutionError`` of kind ``"inconsistent"``, also from a kept copy, unless
``_report_inconsistent`` is true (private: SHACL keeps the ``err:ErrorMessage`` node).

The base of every caller holds the data graph as it reads itself (``followed(data_graph)``: with its own ``follow_imports`` the
triples its ``owl:imports`` closure loads too, never because of this object), the triples of ``ont_graph`` and, when
``follow_imports`` is true, of the ontologies its ``owl:imports`` load; with a regime, what it entails is added. With no regime, no
``ont_graph`` and no followed import the result is ``data_graph`` itself.

**Parameters:**

- `data_graph: Any`
- `_report_inconsistent: bool = False`

**Returns:** `Any`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.view](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L204-L224)

---

<a id="entity-starlayer-graph-entailment-star_entailment-StarEntailment-with_extra_regimes"></a>
### `StarEntailment.with_extra_regimes`  _(method)_

```python
def with_extra_regimes(self, regimes: Any) -> StarEntailment
```

A read-only object with these regimes added to this one's, for one run that must not change the user's settings. Its settings are
a snapshot (a later change to this object does not reach it), and the copy it makes is held in this object's cache under its own
key (the regime set is part of the key), so it is found again, counted with this object's limit, and freed with it.

**Parameters:**

- `regimes: Any`

**Returns:** `StarEntailment`

**Source:** [starlayer.graph.entailment.star_entailment.StarEntailment.with_extra_regimes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/entailment/star_entailment.py#L302-L306)

---

<a id="entity-starlayer-graph-star_loader-StarLoader"></a>
### `StarLoader`  _(class)_

The built-in ``imports_loader``: reads an import from a local file, a ``file:`` URL or an ``http:`` / ``https:`` address.

``SETTINGS`` names the settings (the constructor arguments, which are also what ``copy()`` accepts). ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote.
Two loaders are equal when they are of the same class and have the same settings (unhashable, since the settings can be assigned).

It is never implicit. Nothing in StarLayer uses it unless it is set as the ``imports_loader`` of the object that owns the imports
(a graph, a ``StarEntailment``, a ``StarShacl`` or a ``StarRules``); following imports with no loader is the usual
``ExecutionError`` kind ``"import"``. The loader holds no connections and is safe to share between threads, and each call returns a fresh ``StarGraph``. It does keep the
documents it fetched for the resolver, by IRI, so every object given the same loader object shares them: two graphs that import one IRI fetch it once, and a
document that is kept has already passed this loader's rules (allow-list, timeout, size limit, scheme), so no rule is got round by loading through one loader and
reading through another (another loader object has its own documents). They are kept until ``clear_cache()`` (or a change of a setting, or a ``refresh_imports()`` of
the object that imported them), with no expiry and no bound, are not a setting (not in ``SETTINGS``, ``to_dict()`` or equality), and ``copy()``, pickling and
``from_dict()`` make a loader that holds none. The resolver fetches each document once.

Settings:

- ``allow``: ``None`` (the default) puts no restriction on what is read; otherwise a list of strings, and an import that matches none
  is not read and raises ``ExecutionError`` kind ``"import"`` that names the IRI and the list. A web address matches an entry that is a
  prefix of it (``"https://www.w3.org/"``); a local file matches an entry that is a ``file:`` URL or a path of a folder (or of the file) that contains
  it, compared after symbolic links are resolved. An IRI that ``base`` maps to a file also matches an entry that is a prefix of the IRI.
  Redirects are checked against the list as well. With no ``allow`` any address the process can reach is read, internal ones included:
  set ``allow`` when the imports come from a source that is not trusted.
- ``timeout``: seconds (default 30) for the whole of one web fetch, connecting and reading. ``None`` is no limit.
- ``max_bytes``: the largest document read (default 50 MiB, web or file); a larger one raises. ``None`` is no limit.
- ``max_depth``: how deep an import chain may go (default 10; ``None`` is no limit). The imports of the importing graph are depth 1, theirs 2, and so
  on, along the shortest way a document is reached. A document deeper than that raises ``ExecutionError`` kind ``"import"`` naming it; it is never
  skipped. The loader follows the chain itself: ``resolve()`` reads a document, then its own imports, fetching each once and ending cycles, and
  every owner of imports (a graph, an ontology, a shapes graph, a rule set) hands the loader its imports and gets the triples back or an error.
- ``base``: a mapping from an IRI prefix to a folder, ``{"http://example.org/lib/": "/data/lib/"}``. An import whose IRI starts with the longest
  matching prefix is read from that folder (the rest of the IRI is the file name, ``..`` is refused), never from the web, so an ontology
  IRI can be served from a local copy. A name with no file of that name is also tried with ``.ttl``, ``.rdf``, ``.owl``, ``.nt``,
  ``.trig``, ``.nq``, ``.jsonld`` and ``.omn`` added, and a trailing ``#`` or ``/`` of the IRI is dropped.
- ``formats``: a mapping that adds to or replaces how a format is chosen: a key is a file extension (``".ttl"``) or a media type
  (``"text/plain"``), the value a format name of ``StarGraph.parse`` (``"turtle"``, ``"trig"``, ``"nt"``, ``"nq"``, ``"xml"``, ``"json-ld"``,
  ``"manchester"``).

What it reads: a ``file:`` URL, a path (a ``str`` with no scheme; an IRI is never a bare path, so a path is passed to the loader as text, for instance
by a ``base`` mapping or by a caller), and ``http://`` and ``https://``. Any other scheme (``ftp:``, ``data:``, ``jar:``, ...) raises. A web
request asks for RDF media types, follows at most 10 redirects (to http or https only) and sends ``Accept-Encoding: identity``. The parser is
chosen from the response's media type when it is an RDF one, else from the extension of the address or file, else Turtle. A document of a
format with named graphs (TriG, N-Quads, JSON-LD) contributes the triples of all its graphs to the one graph returned. A document that does
not parse raises the ``FormatError`` of ``StarGraph.parse``.

``kind="rules"`` returns the text of the document (decoded as UTF-8, or the charset the server names) and parses nothing.

What the loader answers: ``None`` (the import is not supplied) when a web server answers 404 or 410, when a file or mapped path does not exist,
or when a folder is named. Everything else that goes wrong raises (a refusal, another HTTP status, a refused connection, a timeout, a
document over ``max_bytes``, a parse error); the resolver wraps it as ``ExecutionError`` kind ``"import"`` with the error as ``__cause__``.

Differences from pySHACL's importer, deliberately: it does not follow imports itself (the resolver does the closure, once per document, ends cycles and
treats the built-in ontologies as satisfied), so one call reads one document and ``resolve()`` follows the chain (limited by ``max_depth``); a blank-node import described with ``schema:url`` is not supported;
the allow-list, the timeout, the size limit and the scheme check are there.

**Source:** [starlayer.graph.star_loader.StarLoader](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/star_loader.py#L63-L468)

---

<a id="entity-starlayer-graph-star_loader-StarLoader-clear_cache"></a>
### `StarLoader.clear_cache`  _(method)_

```python
def clear_cache(self) -> StarLoader
```

Drop every document this loader kept (the next object that needs one fetches it again, and results built from them are made again at their next use). The
settings are never changed. Returns the loader.

**Returns:** `StarLoader`

**Source:** [starlayer.graph.star_loader.StarLoader.clear_cache](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/star_loader.py#L181-L187)

---

<a id="entity-starlayer-graph-star_loader-StarLoader-copy"></a>
### `StarLoader.copy`  _(method)_

```python
def copy(self, **changes: Any) -> StarLoader
```

A new loader with the same settings but ``changes`` applied (``allow``, ``timeout``, ``max_bytes``, ``max_depth``, ``base``, ``formats``); the
original is unchanged. A subclass keeps its class and what it adds. A name that is not a setting is a ``TypeError``, and a value is checked as the
constructor checks it.

**Parameters:**

- `changes: Any`

**Returns:** `StarLoader`

**Source:** [starlayer.graph.star_loader.StarLoader.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/star_loader.py#L211-L222)

---

<a id="entity-starlayer-graph-star_loader-StarLoader-from_dict"></a>
### `StarLoader.from_dict`  _(method)_

```python
def from_dict(cls, data: Any) -> StarLoader
```

The loader ``to_dict()`` described. A dict whose ``type`` is another class (a subclass shows its own name) is ``FormatError`` kind ``"settings"``: build the subclass
yourself, a dict cannot say what it adds. Unknown keys are the same error; a value of the wrong type is the constructor's error.

**Parameters:**

- `data: Any`

**Returns:** `StarLoader`

**Source:** [starlayer.graph.star_loader.StarLoader.from_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/star_loader.py#L227-L237)

---

<a id="entity-starlayer-graph-star_loader-StarLoader-from_json"></a>
### `StarLoader.from_json`  _(method)_

```python
def from_json(cls, text: str) -> StarLoader
```

The loader ``to_json()`` wrote (see :meth:`from_dict`).

**Parameters:**

- `text: str`

**Returns:** `StarLoader`

**Source:** [starlayer.graph.star_loader.StarLoader.from_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/star_loader.py#L240-L244)

---

<a id="entity-starlayer-graph-star_loader-StarLoader-resolve"></a>
### `StarLoader.resolve`  _(method)_

```python
def resolve(self, g: Any, *, view: Any=None, malformed: Any=None, loader_name: str='imports_loader', collect: Any=None) -> set
```

Follow ``g``'s ``owl:imports`` transitively with this loader and return the triples that were loaded (the caller merges them as it
needs), or raise ``ExecutionError`` kind ``"import"``. ``g`` is not changed. This is what an application gets by giving a loader to a graph,
an ontology, a shapes graph or (for ``IMPORTS``, which has its own walk in ``srl``) a rule set: it reads each document with ``self(iri)``,
reads that document's own imports in turn, fetches each document once, ends cycles, stops at ``max_depth`` (the importing graph's own imports
are depth 1, theirs 2, and so on, counted along the shortest way a document is reached; one deeper raises, it is never skipped) and leaves out
what is already satisfied (a subject of ``g`` or of what was loaded so far, a built-in ontology, the ``owl:versionIRI`` of a present ontology).
``view`` turns a loader's result into a graph with ``triples(pattern)``, ``malformed`` builds the error for an ``owl:imports`` object that
is not an IRI, ``loader_name`` is the name of the loader parameter in messages, and with ``collect`` an unresolved import is added there
(and what was loaded returned) instead of raising. A document this loader already fetched is not asked for again (see the class docstring), and what is
merged is the kept snapshot of it.

**Parameters:**

- `g: Any`
- `view: Any = None`
- `malformed: Any = None`
- `loader_name: str = 'imports_loader'`
- `collect: Any = None`

**Returns:** `set`

**Source:** [starlayer.graph.star_loader.StarLoader.resolve](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/star_loader.py#L278-L341)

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

``graph`` and ``to`` are ``StarGraph`` objects. The result's ``graph`` is a new ``StarGraph`` with the prefixes of ``graph``. A blank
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

**Source:** [starlayer.graph.bnode_align.align_blank_nodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/bnode_align.py#L198-L244)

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

**Source:** [starlayer.graph.core.as_store](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/core.py#L60-L69)

---

<a id="entity-starlayer-graph-imports-can_resolve_import"></a>
### `can_resolve_import`  _(function)_

```python
def can_resolve_import(iri: Any, *, imports_loader: StarLoader | None) -> bool
```

Whether ``imports_loader`` (a ``StarLoader``) returns a graph for ``iri`` (it is called once, as a graph import; there is no cheaper way to ask).

**Parameters:**

- `iri: Any`
- `imports_loader: StarLoader | None`

**Returns:** `bool`

**Source:** [starlayer.graph.imports.can_resolve_import](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/imports.py#L118-L120)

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

**Source:** [starlayer.graph.delta.diff](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/delta.py#L87-L91)

---

<a id="entity-starlayer-graph-compare-isomorphic"></a>
### `isomorphic`  _(function)_

```python
def isomorphic(graph1: Any, graph2: Any) -> bool
```

True if the two graphs or datasets (``StarGraph``, ``StarDataset``, ``pyoxigraph.Store``) are equal up to blank-node relabelling: equal canonical N-Quads (RDFC-1.0). Datasets are compared as datasets,
graph names included; a dataset against a plain graph compares the dataset's quads with the graph's triples in the default
graph.

Raises:
    ExecutionError: kind ``"limit"``, a highly symmetric blank-node structure that the canonicaliser could not
        finish (see ``rdfc_native``).

**Parameters:**

- `graph1: Any`
- `graph2: Any`

**Returns:** `bool`

**Source:** [starlayer.graph.compare.isomorphic](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/compare.py#L41-L52)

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

**Source:** [starlayer.graph.terms.literal](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/terms.py#L93-L133)

---

<a id="entity-starlayer-graph-terms-parse_term"></a>
### `parse_term`  _(function)_

```python
def parse_term(text: str, prefixes: Mapping[str, str] | None=None) -> Any
```

The term Turtle 1.2 text denotes: ``<http://e/x>``, ``"text"``, ``"text"@en``, ``"text"@ar--rtl``, ``"1"^^<...#integer>``, ``5``,
``true``, ``_:b0`` or a triple term ``<<( s p o )>>``. A prefixed name (``ex:alice``, ``xsd:integer`` inside a typed literal) is
resolved with ``prefixes`` (prefix to namespace IRI; a ``StarPrefixSet`` too), then with ``DEFAULT_PREFIX_SET`` for a name ``prefixes`` does not give, and is an
error when neither has it. Neither is changed.

A ``FormatError`` (kind ``"rdf"``, context says it is a term) for text that is not exactly one term; ``TypeError`` for a ``text`` that is not a ``str``.

**Parameters:**

- `text: str`
- `prefixes: Mapping[str, str] | None = None`

**Returns:** `Any`

**Source:** [starlayer.graph.terms.parse_term](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/terms.py#L191-L213)

---

<a id="entity-starlayer-graph-profile-profile"></a>
### `profile`  _(function)_

```python
def profile(graph: Any) -> GraphProfile
```

Profile ``graph`` (a ``StarGraph`` or ``StarDataset``) in one pass over its triples; a dataset's graphs are profiled one by one as well.

**Parameters:**

- `graph: Any`

**Returns:** `GraphProfile`

**Source:** [starlayer.graph.profile.profile](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/profile.py#L146-L171)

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

**Source:** [starlayer.graph.terms.to_python](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/terms.py#L141-L171)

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

**Source:** [starlayer.graph.imports.unresolved_imports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/graph/imports.py#L186-L191)

---

## `starlayer.sparql`

[Back to overview](api-overview.generated.md#starlayersparql)

<a id="entity-starlayer-sparql-check-Check"></a>
### `Check`  _(class)_

What a check found: the ``form`` and every ``problems`` entry, and ``ok`` when none is an error. ``StarQuery.check()`` and ``check_query`` give the form of the query
text (``"SELECT"``, ``"ASK"``, ``"CONSTRUCT"``, ``"DESCRIBE"`` or ``"UPDATE"``; ``None`` when the text does not parse), ``StarRules.check()`` gives ``"RULES"`` and
``StarShacl.check()`` gives ``"SHAPES"``.

**Source:** [starlayer.sparql.check.Check](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L60-L81)

---

<a id="entity-starlayer-sparql-check-Check-errors"></a>
### `Check.errors`  _(method)_

```python
def errors(self) -> tuple[Problem, ...]
```

The problems that make the text wrong.

**Returns:** `tuple[Problem, ...]`

**Source:** [starlayer.sparql.check.Check.errors](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L69-L71)

---

<a id="entity-starlayer-sparql-check-Check-ok"></a>
### `Check.ok`  _(method)_

```python
def ok(self) -> bool
```

True when there is no error; warnings do not count.

**Returns:** `bool`

**Source:** [starlayer.sparql.check.Check.ok](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L79-L81)

---

<a id="entity-starlayer-sparql-check-Check-warnings"></a>
### `Check.warnings`  _(method)_

```python
def warnings(self) -> tuple[Problem, ...]
```

The problems that leave the text legal.

**Returns:** `tuple[Problem, ...]`

**Source:** [starlayer.sparql.check.Check.warnings](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L74-L76)

---

<a id="entity-starlayer-sparql-check-Problem"></a>
### `Problem`  _(class)_

One finding of a check: about a query text, a rule set or a shapes graph.

``kind`` is ``"syntax"`` (outside the grammar), ``"prefix"`` (a prefix the text does not declare: a warning when no ``prefixes`` were given, else an error), ``"version"`` (a ``VERSION``
directive the text contradicts, or an unknown one), ``"engine"`` (Oxigraph rejected it) or ``"shape"``
(a finding of the ``sqe:`` shapes, such as a variable that is never bound). A rule set (``StarRules.check()``) adds ``"srl"`` (a §4.2
well-formedness condition), ``"plan"`` (the rules cannot be ordered) and ``"imports"`` (an ``IMPORTS`` that is not resolved, a warning). A shapes graph (``StarShacl.check()``) has ``"imports"`` (an ``owl:imports`` that is not resolved, an error), ``"meta"`` (a result of the
meta-SHACL check) and ``"compile"`` (a malformed or unsupported shape).
``severity`` is ``"error"`` or ``"warning"``: a warning is legal text that is probably a mistake. ``line`` and ``column`` (1-based) are known for syntax and prefix findings.

**Source:** [starlayer.sparql.check.Problem](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L39-L54)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules"></a>
### `StarRules`  _(class)_

§4.1 "Rule set" - ``rules`` + ``data`` blocks + ``imports`` (IRIs of
other rule sets to inline, §4.5 "Processing Imports"), made from SRL text and bound with the ``entailment`` object that
:meth:`apply_srl_rules`, :meth:`query`, :meth:`materialize` and :meth:`plan` otherwise take on every call. A "resolved rule
set" (§4.5) is one whose ``imports`` list is empty because every import
has already been recursively inlined - not modeled as a separate type
here, just a ``StarRules`` with ``imports == []``.

The text is fixed, as for ``StarQuery``: :attr:`text` and :attr:`base` are read-only, and a different text is a new object, made by
:meth:`copy`. ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote (an ontology graph or a loader that is not a plain ``StarLoader`` is given back as a keyword). ``SETTINGS`` names the settings (the constructor arguments, which are also what ``copy()`` accepts); those in ``SETTABLE`` can be assigned and are checked on assignment as on construction; any other name is an
``AttributeError``, so a misspelt attribute does not pass silently.

The ``entailment`` object, the graph and the imports settings are held beside the syntax tree and take no part in equality or in the RDF encoding of the tree
(``_ruleset_to_tree()``/``_tree_to_ruleset()``, ``srl.py``), so a rule set decoded from RDF carries none (it has the shared default object
of no regime, no loader and ``follow_imports=True``).

**``IMPORTS`` belong to the rule set (#226).** ``follow_imports`` (``True`` by default) and ``imports_loader`` are the rule set's own, separate from
the entailment object's (which serves the ontology graph) and from the data graph's. With ``follow_imports=True`` the rule set's ``IMPORTS`` are
resolved by ``imports_loader`` or the run raises ``ExecutionError`` kind ``"import"`` ("no imports_loader was given" with none); with
``follow_imports=False`` the ``IMPORTS`` statements are ignored and the rules written in the document run alone. :meth:`apply_srl_rules`, :meth:`query`,
:meth:`materialize`, :meth:`plan` and :meth:`check` use them as they are; to run with others, assign the property or make a ``copy(...)`` with the change.

Attributes:
    rules: The rule set's rules.
    data: The rule set's DATA blocks.
    imports: IRIs of other rule sets to inline.

**Source:** [starlayer.sparql._srl_ast.StarRules](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L494-L1217)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-apply_srl_rules"></a>
### `StarRules.apply_srl_rules`  _(method)_

```python
def apply_srl_rules(self, data_graph: Any, *, shapes: Any | None=None, **overrides: Any)
```

Runs this rule set against ``data_graph`` to a fixpoint and
returns the inferred-triples-only graph (§4.1's ``Infer``) - the
one real way to run a rule set; ``srl_eval._srl_infer`` is private
plumbing underneath this, not a second public path. Imported
locally since ``srl_eval.py`` itself imports this module, so a
top-level import here would be circular.

``shapes`` is per-call only: it is not bound with the other options, because a bound shapes graph
would make a plain ``apply_srl_rules()`` return a validated result without the call asking for one. ``entailment``
is the rule set's own. See
``docs/design/sparql_srl_object_model_design.md`` for the full design discussion.

The data the rules run on is the closed view of ``graph`` that ``query()`` and SHACL validation also use: with a regime
the copy the ``entailment`` object keeps (``StarEntailment.view``), so a second run on an unchanged graph does not close it again, and a
processor or another rule set given the same object finds the same copy.

Imports are all or nothing and are read before anything runs, each by its owner: this rule set's ``IMPORTS`` (``imports_loader``, when
``follow_imports`` is true), the ``owl:imports`` of ``graph`` (its own ``follow_imports`` and loader) and of the object's ``ont_graph`` (the
object's ``follow_imports`` and ``imports_loader``; none is in the result), or one ``ExecutionError`` of kind
``"import"`` lists every unresolved IRI.

**Parameters:**

- `data_graph: Any` - The graph to run the rule set against (required; the rule set holds none).
- `shapes: Any | None = None` - A ``starlayer.shacl.StarShacl`` instance, or a bare SHACL shapes graph, to validate the inferred result against. A bare shapes graph is wrapped in a throwaway ``StarShacl(source=shapes)`` first; an already- constructed ``StarShacl`` is used as-is, so its own bound ``entailment`` object is honored too. ``None`` (default) skips validation entirely. The entailment and the imports settings are the object's (``entailment``, ``imports_loader``, ``follow_imports``; set the property or use ``copy(...)``), not a call's. The regimes of the ``entailment`` are applied to ``graph`` before the rule set runs against it, and the object's ``ont_graph`` (an ontology kept apart from the data; its triples are never in the result; its own ``owl:imports`` are resolved too), ``engine``, ``timeout`` and ``cache`` work as for ``StarGraph.query()``. The rule set's ``IMPORTS`` are read with ``imports_loader`` (called with a ``NamedNode`` and ``kind="rules"`` when it declares ``kind``, returning rule-set text or a ``StarRules``; see :func:`starlayer.sparql.srl.resolve_imports`) when ``follow_imports`` is true. There is no default loader, because reading a document has security implications; without one, a rule set that has imports is rejected with an ``ExecutionError`` of kind ``"import"``, as is one whose loader returns ``None`` for an import (``error.unresolved`` lists the IRIs) or raises (wrapped).
- `overrides: Any`

**Source:** [starlayer.sparql._srl_ast.StarRules.apply_srl_rules](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L1019-L1108)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-base"></a>
### `StarRules.base`  _(method)_

```python
def base(self) -> str | None
```

The base IRI as given, or ``None``.

**Returns:** `str | None`

**Source:** [starlayer.sparql._srl_ast.StarRules.base](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L681-L683)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-check"></a>
### `StarRules.check`  _(method)_

```python
def check(self, data_graph: Any=None, **overrides: Any) -> Any
```

Checks this rule set the way :meth:`StarQuery.check` checks a query, never running its rules on data: the ``sqe:`` shapes, the §4.2
well-formedness conditions, whether the rules can be ordered (as :meth:`plan` does) and an ``IMPORTS`` that cannot be resolved. A rule set
loads any text the grammar accepts, so the text may well have problems; this is where they are listed.

The prefixes are the rule set's own (``prefixes``: its text's, ``prefixes`` and those found when it was made);
``data_graph`` (optional, data for its prefixes and not a setting) adds the prefixes it binds, so a prefix looked up in the graph when a run is given one counts as declared. With an ``imports_loader``
(the rule set's) the ``IMPORTS`` are resolved first, so the checks cover the imported rules too, and one the loader cannot
provide is a warning, as it is in ``validate_sparql_tree``; ``follow_imports=False`` leaves them out.

**Parameters:**

- `data_graph: Any = None`
- `overrides: Any`

**Returns:** `Any` - A :class:`~starlayer.sparql.Check`: ``form`` is ``"RULES"``, ``ok`` is false when there is an error, and each :class:`~starlayer.sparql.Problem` has a ``kind`` of ``"imports"``, ``"srl"`` (a §4.2 condition), ``"plan"`` (no evaluation order) or ``"shape"`` (any other finding of the ``sqe:`` shapes).

**Source:** [starlayer.sparql._srl_ast.StarRules.check](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L966-L989)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-clear_cache"></a>
### `StarRules.clear_cache`  _(method)_

```python
def clear_cache(self) -> StarRules
```

Drop what this rule set keeps: the resolved copies (its ``IMPORTS`` inlined, and its text read again with the prefixes a graph gave) and the rules its ``IMPORTS``
gave, which are read again with ``imports_loader`` (as ``refresh_imports()`` does; a rule set that does not follow its imports or has no loader keeps its rules). Its
settings and its own text are never changed. Returns this object.

**Returns:** `StarRules`

**Source:** [starlayer.sparql._srl_ast.StarRules.clear_cache](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L733-L739)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-copy"></a>
### `StarRules.copy`  _(method)_

```python
def copy(self, source: str | None=None, **changes: Any) -> StarRules
```

A new, separately parsed ``StarRules`` with the same parameters but ``source`` and ``changes`` applied: the way to a different text,
which an object never takes by assignment. ``base``, ``prefixes``, ``entailment``, ``imports_loader`` and ``follow_imports`` can be replaced by name. The ``prefixes``
mapping is copied shallowly; the entailment object is shared by reference, as it is held by reference anyway.
The prefixes found for the old text are carried over, so a copy resolves them as the original did; its imports are read again.

**Parameters:**

- `source: str | None = None`
- `changes: Any`

**Returns:** `StarRules`

**Source:** [starlayer.sparql._srl_ast.StarRules.copy](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L714-L728)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-entailment"></a>
### `StarRules.entailment`  _(method)_

```python
def entailment(self) -> Any
```

The ``StarEntailment`` every run uses unless it is given its own: what was given at construction or assigned, or the shared default
object of the regime set it named (``None``: no regime).

**Returns:** `Any`

**Source:** [starlayer.sparql._srl_ast.StarRules.entailment](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L671-L674)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-found_prefixes"></a>
### `StarRules.found_prefixes`  _(method)_

```python
def found_prefixes(self) -> StarPrefixSet
```

The prefixes looked up when the rule set was made: those the text uses that neither its ``PREFIX`` lines nor ``prefixes`` declare, as
found in the default prefixes (the graph a call is given is asked when it runs and is not recorded here). The ``prefixes`` given are not in it. A copy: changing it changes nothing.

**Returns:** `StarPrefixSet`

**Source:** [starlayer.sparql._srl_ast.StarRules.found_prefixes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L686-L689)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-from_dict"></a>
### `StarRules.from_dict`  _(method)_

```python
def from_dict(cls, data: Any, **objects: Any) -> StarRules
```

The rule set ``to_dict()`` described. An ``entailment`` that holds an ``ont_graph`` or a loader that is not a plain ``StarLoader`` and an ``imports_loader`` that is not a
plain ``StarLoader`` are shown only by description or name: pass them as the keywords ``entailment=`` and ``imports_loader=`` when the dict says they were set, else
``FormatError`` kind ``"settings"`` names the setting. An unknown key is the same error; a value of the wrong type is the constructor's error.

**Parameters:**

- `data: Any`
- `objects: Any`

**Returns:** `StarRules`

**Source:** [starlayer.sparql._srl_ast.StarRules.from_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L835-L858)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-from_json"></a>
### `StarRules.from_json`  _(method)_

```python
def from_json(cls, text: str, **objects: Any) -> StarRules
```

The rule set ``to_json()`` wrote (see :meth:`from_dict`).

**Parameters:**

- `text: str`
- `objects: Any`

**Returns:** `StarRules`

**Source:** [starlayer.sparql._srl_ast.StarRules.from_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L861-L865)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-is_resolved"></a>
### `StarRules.is_resolved`  _(method)_

```python
def is_resolved(self) -> bool
```

True when no ``IMPORTS`` are left to resolve (``imports`` is empty). A rule set with imports is incomplete: the checks made when
it was parsed covered only the rules in its own text, until :func:`~starlayer.sparql.srl.resolve_imports` resolves it.

**Returns:** `bool`

**Source:** [starlayer.sparql._srl_ast.StarRules.is_resolved](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L891-L894)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-materialize"></a>
### `StarRules.materialize`  _(method)_

```python
def materialize(self, data_graph: Any, **overrides: Any)
```

Runs this rule set on ``data_graph`` once and keeps what it derives, as a :class:`~starlayer.sparql.srl.Materialization`.

Where ``query()`` runs the rules each time, a materialization answers any number of goals from the kept triples
(``materialization.query(goal)``), and ``materialization.inferred`` is the derived graph, the same as ``apply_srl_rules()``. It does
not follow changes to ``data_graph`` or to ``ont_graph``: ``stale`` tells you it has gone out of date and ``refresh()`` runs the rules
again, on the same closed view of the graph that ``apply_srl_rules()`` uses.

**Parameters:**

- `data_graph: Any` - The graph to run the rule set against (required).
- `overrides: Any`

**Source:** [starlayer.sparql._srl_ast.StarRules.materialize](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L1143-L1173)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-plan"></a>
### `StarRules.plan`  _(method)_

```python
def plan(self, data_graph: Any=None, **overrides: Any) -> RulePlan
```

Shows how this rule set would be evaluated, without running it:
the strata in evaluation order and the rule dependency graph they
were computed from (§4.3.2 and §4.4.2 of the spec). Rules are
identified by their position in ``self.rules``.

Useful for seeing why a rule fires in a later stratum than another,
which matters with negation, and for checking that a rule set
stratifies before running it. ``IMPORTS`` are resolved first or the call raises, as for :meth:`apply_srl_rules`.

**Parameters:**

- `data_graph: Any = None` - A graph whose prefixes declare what the text does not (data for its prefixes, not a setting); optional. Nothing is run on it. The ``entailment`` object is not read (nothing is run, so no regime applies). ``imports_loader`` resolves ``IMPORTS`` first, as for :meth:`apply_srl_rules`, and the plan then covers the imported rules too; ``follow_imports=False`` plans the rules of the document alone. ``prefixes`` and ``base`` are as for :meth:`apply_srl_rules`.
- `overrides: Any`

**Returns:** `RulePlan` - The :class:`RulePlan`.

**Source:** [starlayer.sparql._srl_ast.StarRules.plan](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L914-L964)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-prefixes"></a>
### `StarRules.prefixes`  _(method)_

```python
def prefixes(self) -> StarPrefixSet
```

The prefixes of the rule set, as ``StarGraph.prefixes`` are those of a graph. Given a dict, pairs or nothing (``prefixes=`` or by
assignment here), the rule set has a ``StarPrefixSet`` of its own (INTERNAL) and this is that set, fully editable; the ``PREFIX`` lines of the
text are added to it when the rule set is made and when it is assigned (a name the set binds already is kept, not replaced). Given a
``StarPrefixSet``, the rule set holds that very set (SHARED) and this is a read-only view of it (``readonly``) that sees every change made to
it; every write through it raises ``ExecutionError`` kind ``"shared"`` and the text's lines are not added. The text is read with its own
``PREFIX`` lines first, then this, then ``found_prefixes``. ``copy()`` holds a shared set as it is and copies an internal one.

**Returns:** `StarPrefixSet`

**Source:** [starlayer.sparql._srl_ast.StarRules.prefixes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L629-L636)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-query"></a>
### `StarRules.query`  _(method)_

```python
def query(self, goal: str, data_graph: Any, **overrides: Any) -> Any
```

Runs :meth:`apply_srl_rules` then returns every match of
``goal`` against ``graph`` union the inferred triples
(§4.1's ``Query``).

**Parameters:**

- `goal: str` - One triple pattern in SPARQL syntax, such as ``"?who ex:ancestorOf ex:carol"``, to match against the union of ``graph`` and the inferred triples. A prefix is taken from the rule set's own ``PREFIX`` lines first, then ``prefixes``, then the graph's, as for the rules. (A ``TriplePattern`` is accepted too.)
- `data_graph: Any` - The graph to run the rule set against (required).
- `overrides: Any`

**Returns:** `Any` - The same kind of ``Result`` as ``StarGraph.query()``. A goal with variables gives a SELECT result: one row per distinct match, the columns the goal's variables in order of first appearance, the rows sorted by the N-Triples text of their terms (rules derive sets, so this is the one reproducible order). A goal with no variable gives an ASK result, true when the triple holds. Terms print with the prefixes the goal was resolved with.

**Source:** [starlayer.sparql._srl_ast.StarRules.query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L1175-L1217)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-refresh_imports"></a>
### `StarRules.refresh_imports`  _(method)_

```python
def refresh_imports(self) -> StarRules
```

Read the ``IMPORTS`` of this rule set again. They are read once, when the rule set is made, and kept; call this when you know that the imported
rule sets have changed. The text is parsed again with this rule set's own ``imports_loader``, and the rules, ``DATA`` and ``imports`` of THIS object
are replaced; the documents the loader kept for ``IMPORTS`` (all its rule documents: the nested ``IMPORTS`` of a document are not recorded) are dropped first, so the loader is asked again (a copy would be a second object, and whatever holds this one would keep the old rules). A rule set that does not follow its imports,
or has no loader, is left as it is. A ``Materialization`` that was already made keeps the rules it ran. Returns this object.

**Returns:** `StarRules`

**Source:** [starlayer.sparql._srl_ast.StarRules.refresh_imports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L741-L753)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-source"></a>
### `StarRules.source`  _(method)_

```python
def source(self) -> str
```

The text exactly as it was given to the constructor or to ``copy(source=...)``, as ``StarQuery.source`` is. A rule set not made from text
(one built by ``StarRules._of``, or decoded from an ``sqe:RuleSet`` tree) has none: the rules are written out from the parsed pieces
instead, with this rule set's ``PREFIX`` declarations and prefixed names, no ``BASE`` (names are already absolute), no comments or layout,
and the ``IMPORTS`` a loader already inlined as the rules they brought. That text reads back as an equal rule set.

**Returns:** `str`

**Source:** [starlayer.sparql._srl_ast.StarRules.source](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L692-L697)

---

<a id="entity-starlayer-sparql-_srl_ast-StarRules-standard_ruleset"></a>
### `StarRules.standard_ruleset`  _(method)_

```python
def standard_ruleset(self) -> str
```

The rules in standard form, to keep or send on its own: a ``PREFIX`` line for every prefix the text uses (one it declares and does not use is left out), each with the namespace
the rule set resolves it to (the text's own line, then ``prefixes``, then ``found_prefixes``), then the rules as ``ruleset_to_text`` writes
them, by the route ``StarQuery.standard_query()`` takes. It parses with no prefixes given and reads as the same rules; standard text of standard text is itself. Nothing is
written to any prefix set. Comments and layout are not kept; ``IMPORTS`` stay as the text writes them.

**Returns:** `str`

**Source:** [starlayer.sparql._srl_ast.StarRules.standard_ruleset](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/_srl_ast.py#L699-L706)

---

<a id="entity-starlayer-sparql-check-check_query"></a>
### `check_query`  _(function)_

```python
def check_query(text: str, prefixes: Mapping[str, str] | None=None, *, custom_functions: Mapping[Any, Any] | None=None, custom_aggregate_functions: Mapping[Any, Any] | None=None, base: str | None=None) -> Check
```

Check ``text`` as a SPARQL 1.2 query or update: the grammar, its ``VERSION`` directive, the ``sqe:`` shapes and, for a query,
Oxigraph, which has the last word on what it accepts.

``prefixes`` (prefix to namespace, such as ``graph.prefixes``) are taken as declared before the text. Without them an undeclared
prefix is a warning, since the graph the text runs against may declare it; with them it is an error. Oxigraph runs the query on an
empty graph, so ``custom_functions`` and ``custom_aggregate_functions`` (as for ``query()``) must name the functions the text calls.
``base`` resolves the relative IRIs of the text, as for ``query()``.
An update, a query with a ``SERVICE`` clause (which would send the request) and a text with an undeclared prefix are not run.

**Parameters:**

- `text: str`
- `prefixes: Mapping[str, str] | None = None`
- `custom_functions: Mapping[Any, Any] | None = None`
- `custom_aggregate_functions: Mapping[Any, Any] | None = None`
- `base: str | None = None`

**Returns:** `Check`

**Source:** [starlayer.sparql.check.check_query](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/check.py#L196-L227)

---

<a id="entity-starlayer-sparql-syntax_tree-sparql_to_tree"></a>
### `sparql_to_tree`  _(function)_

```python
def sparql_to_tree(text: str, tree_graph: Any=None, root: Any=None, *, base: str | None=None, prefixes: Any=None) -> tuple[Any, Any]
```

Encode SPARQL query text, SPARQL Update text or SRL rule-set text as RDF.

The kind of text is found by trying the SPARQL query grammar, then the update grammar (when the text starts, after its prologue,
with an update keyword, or holds only a prologue), then SRL (when it starts with ``RULE``, ``DATA`` or ``IMPORTS``). A query
gives an ``sqe:`` tree, an update an ``sqe:UpdateRequest`` tree and a rule set an ``sqe:RuleSet`` tree. Text that no grammar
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
- `tree_graph: Any = None` - The graph to add the tree to: a ``StarGraph`` (pyoxigraph terms), or an rdflib graph (filled with rdflib terms; rdflib is then needed). Defaults to a fresh ``StarGraph``. A graph may hold several trees; give each its own ``root`` to tell them apart.
- `root: Any = None` - The node to use as the root of the tree: any ``NamedNode`` or ``BlankNode``. Defaults to a fresh blank node. An IRI makes the tree findable by that identity later.
- `base: str | None = None` - The base IRI for relative IRIs in the text, whichever kind it is.
- `prefixes: Any = None` - A ``StarPrefixSet`` or a mapping of prefix to namespace, as ``StarQuery(prefixes=)`` takes. A prefix the text uses is read from its own ``PREFIX`` lines first, then from here, then from ``DEFAULT_PREFIX_SET``; neither is changed or bound. A query or update tree holds each prefix taken from here or the defaults as an ``sqe:PrefixDecl``, as if the text had declared it, so ``tree_to_sparql`` writes text that parses alone. A rule set tree holds no prefixes (it is written with full IRIs).

**Returns:** `tuple[Any, Any]`

**Source:** [starlayer.sparql.syntax_tree.sparql_to_tree](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/syntax_tree.py#L38-L84)

---

<a id="entity-starlayer-sparql-syntax_tree-tree_to_sparql"></a>
### `tree_to_sparql`  _(function)_

```python
def tree_to_sparql(tree_graph: Any, root: Any=None) -> str
```

Write a tree made by :func:`sparql_to_tree` back as text: SPARQL query text, SPARQL Update text or SRL rule-set text by the
class of ``root`` (``sqe:SelectQuery`` and the other query forms, ``sqe:UpdateRequest``, ``sqe:RuleSet``). A query is written
with the ``PREFIX`` declarations kept on its root wherever one matches. Run the text with ``StarGraph.query()`` or
``update()``.

**Parameters:**

- `tree_graph: Any` - The graph that holds the tree.
- `root: Any = None` - The root node to write. It may be left out only when the graph holds exactly one root (one ``sqe:Query``, ``sqe:UpdateRequest`` or ``sqe:RuleSet``).

**Returns:** `str` - The text.

**Source:** [starlayer.sparql.syntax_tree.tree_to_sparql](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/syntax_tree.py#L177-L218)

---

<a id="entity-starlayer-sparql-syntax_tree-validate_sparql_tree"></a>
### `validate_sparql_tree`  _(function)_

```python
def validate_sparql_tree(tree_graph: Any) -> ValidationReport
```

Validate a tree made by :func:`sparql_to_tree`, or an LLM- or UI-authored one not yet decoded, against the shapes of its
vocabulary, and run the checks the shapes cannot state.

One set of shapes (``sqe_shapes.ttl``) covers queries, updates and rule sets, and a graph may hold any of them. When the shapes
conform, each query and update is written out as text (:func:`tree_to_sparql`) and read back with the library's own parser: the
text must be in the grammar and agree with its ``VERSION``. Nothing is run, so a query that calls an extension function conforms, and
an update is never applied; ``check_query`` is the check that also asks Oxigraph, and takes ``custom_functions``. A structurally
broken tree may not write out, so it is left to the shapes.

For a rule set the shapes cover the structure and the spec's section 4.2 well-formedness conditions (an unbound head, filter or
assignment variable, a ``SET`` or aggregation variable that is already bound, and so on; each is an ``sh:Violation`` whose focus
node is the offending element). Two things shapes cannot say are added when the structure is sound: that the rules can be ordered
(section 4.4) is an ``sh:Violation`` with the ``sqe:RuleSet`` node as its focus node, and an ``IMPORTS`` entry that is not resolved
is an ``sh:Warning``, which does not make the report non-conforming.

Goes through ``starlayer.shacl`` (the native SHACL 1.2 engine): a tree may embed genuine RDF 1.2 content (a triple term).

**Parameters:**

- `tree_graph: Any` - The tree graph (a ``StarGraph``) to validate.

**Returns:** `ValidationReport` - The ``ValidationReport`` ``starlayer.shacl.validate()`` gives, with the engine and ordering findings added; it is not iterable, so read ``conforms``, ``report_text`` and the rest by name.

**Source:** [starlayer.sparql.syntax_tree.validate_sparql_tree](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/sparql/syntax_tree.py#L222-L249)

---

## `starlayer.shacl`

[Back to overview](api-overview.generated.md#starlayershacl)

<a id="entity-starlayer-shacl-candidates-Candidates"></a>
### `Candidates`  _(class)_

What a property shape allows as values.

``kind`` is ``"list"`` (a closed list: ``sh:in`` or ``sh:hasValue``), ``"instances"`` (the nodes of ``sh:class`` or ``sh:rootClass``)
or ``"open"`` (nothing to list: a datatype or node kind only). ``values`` are the terms in a stable order (IRIs by text, then
blank nodes, then literals by lexical form and datatype), empty for ``"open"``. ``closed`` is True when only a member of ``values``
is allowed. ``entry`` is what can be typed when it is not closed: the ``sh:datatype`` IRIs, else the ``sh:nodeKind`` IRIs.

``checked`` is True when each value has been tried on a node: the one rule of every entry point (``candidate_values()`` with a ``focus``, a field of a loaded
form, a search once a node is loaded), so none would produce a validation result there. False means the values come from the property shape's own constraints alone: no node
(a call without ``focus``, a form not loaded yet) or a path that cannot be written.

**Source:** [starlayer.shacl.candidates.Candidates](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/candidates.py#L20-L36)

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

**Source:** [starlayer.errors.ExecutionError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L140-L190)

---

<a id="entity-starlayer-errors-ExecutionError-report_url"></a>
### `ExecutionError.report_url`  _(method)_

```python
def report_url(self) -> str | None
```

``ISSUES_URL`` for kind ``"internal"`` (a bug in StarLayer: the message says so and an application can show the link), else ``None``.

**Returns:** `str | None`

**Source:** [starlayer.errors.ExecutionError.report_url](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L185-L187)

---

<a id="entity-starlayer-shacl-form-FormAlert"></a>
### `FormAlert`  _(class)_

An alert a shape declares with ``shui:alert`` (SHACL UI, Declaring Alerts): ``text`` is one literal of the alert's values, chosen as ``Form.languages``
says, ``severity`` its ``shui:alertSeverity`` (``sh:Info`` without one) and ``shape`` the shape that declares it. A field has the alerts of each of its
property shapes, and the form those of its node shape; an alert has no condition, it is shown whenever its field or form is.

**Source:** [starlayer.shacl.form.FormAlert](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L133-L140)

---

<a id="entity-starlayer-shacl-form-FormChoice"></a>
### `FormChoice`  _(class)_

One value a field offers: ``term`` and its ``label`` (one literal, chosen as the value labels of ``starlayer.shacl.ui.labels`` say). A field's ``choices`` are the members of
its ``sh:in`` (the field is limited to them) and its ``suggested`` the ``shui:suggestedValues`` (offered, not limiting); a member that the field's constraints would refuse is left out.

**Source:** [starlayer.shacl.form.FormChoice](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L122-L127)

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

``value_structure`` is ``"single"``, ``"list"`` or ``"single-or-list"`` (the engine's reading of the first shape). ``editable`` is true for
the role ``"editor"`` when the path is a predicate or an inverse predicate; a complex path (sequence, alternative, repeat, inverse
of one) is read through ``path_values`` and its field is included, with every value not editable and the reason ``"path"``, so an
app that cannot edit it filters on ``editable``. ``candidates`` is None unless the form was built with ``suggestions=True``, and then ``candidate_labels`` is ``{candidate: label}``; in the template (no node) they come from the field's own constraints and ``Candidates.checked`` is False;
``nested_form`` is the node shape of the nested form the field shows its values in (``sh:node``, when the field's widget is ``shui:DetailsEditor`` or ``shui:DetailsViewer``), else None, and
``multi_widget`` the widget that takes every value of the field at once (a multi widget such as ``shui:ValueTableViewer``: it is also the ``default_widget``), else None.
``choices`` are the members of the field's ``sh:in`` (None when it has none) and ``suggested`` the ``shui:suggestedValues`` of the shape, each a :class:`FormChoice` in list order with its label; a member that
the field's constraints would refuse is left out of both (a count such as ``sh:minCount 2`` is not about one value and is not held against it), and they are not candidates. ``errors`` are the report's
results for this node and path, None of them when no report was passed. ``secondary``: a property shape says ``stsh:secondary
true``.

**Source:** [starlayer.shacl.form.FormField](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L154-L227)

---

<a id="entity-starlayer-shacl-form-FormField-validate"></a>
### `FormField.validate`  _(method)_

```python
def validate(self, value: Any) -> ValueValidation
```

Whether ``value`` would be accepted for this field of the node: ``validate_value()`` on the first contributing property shape,
on demand (nothing is computed up front). A ``ValueError`` for a field with no property shape (one made by hand), and a
form with no focus node (``load_data`` first).

**Parameters:**

- `value: Any`

**Returns:** `ValueValidation`

**Source:** [starlayer.shacl.form.FormField.validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L207-L227)

---

<a id="entity-starlayer-shacl-form-FormGroup"></a>
### `FormGroup`  _(class)_

A group of the form (SHACL UI, Grouping, Ordering, and Layout Hints): ``group`` is the ``sh:PropertyGroup`` (None for the collapsed group of secondary
fields); ``label`` and ``description`` are one literal each, chosen as ``Form.languages`` says; ``order`` its ``sh:order`` (else ``shui:defaultOrder``);
``items`` its fields and the groups nested in it with ``shui:parentGroup``, in one sequence by order, then label. ``collapsed`` is True for the one
group that holds the ``stsh:secondary`` fields of the form, last, with no group and no label.

**Source:** [starlayer.shacl.form.FormGroup](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L233-L249)

---

<a id="entity-starlayer-shacl-form-FormGroup-fields"></a>
### `FormGroup.fields`  _(method)_

```python
def fields(self) -> tuple[FormField, ...]
```

The fields of the group and of the groups nested in it, in order.

**Returns:** `tuple[FormField, ...]`

**Source:** [starlayer.shacl.form.FormGroup.fields](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L247-L249)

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

**Source:** [starlayer.shacl.form.FormTemplate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L285-L328)

---

<a id="entity-starlayer-shacl-form-FormTemplate-fields"></a>
### `FormTemplate.fields`  _(method)_

```python
def fields(self) -> tuple[FormField, ...]
```

The fields of the form in order, those in groups too.

**Returns:** `tuple[FormField, ...]`

**Source:** [starlayer.shacl.form.FormTemplate.fields](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L312-L314)

---

<a id="entity-starlayer-shacl-form-FormTemplate-groups"></a>
### `FormTemplate.groups`  _(method)_

```python
def groups(self) -> tuple[FormGroup, ...]
```

Every group of the form, the nested ones too, in order.

**Returns:** `tuple[FormGroup, ...]`

**Source:** [starlayer.shacl.form.FormTemplate.groups](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L317-L328)

---

<a id="entity-starlayer-shacl-form-FormValue"></a>
### `FormValue`  _(class)_

One value of a field.

``source`` is ``"stored"`` (the data graph), ``"inferred"`` (found only in ``inferred_graph`` or in the closure ``build_form(entailment=)`` computed: an entailed value), ``"computed"`` (``sh:values``) or
``"default"`` (``sh:defaultValue``, only when the field has no stored value: a suggestion, never a stored value). ``editable`` is
True only for a stored value of an editable field. ``reason`` is None when editable, else the first that holds of ``"role"``
(the form is a viewer's), ``"path"`` (the field's path is not a predicate or an inverse predicate), or the value's own ``source`` for an inferred, computed or default value.

``members`` is for a field whose ``value_structure`` is ``"list"`` or ``"single-or-list"``: when ``term`` heads a well-formed RDF list
(``rdf:nil`` is the empty list) they are its members in the list's own order, else None. ``term`` stays the list head, one value. ``errors`` are the
results of a report passed to ``load_data`` that are about this value of the field (``sh:value`` is the term). ``label`` is the label to show for the value, one
literal (Value Node Labels, ``starlayer.shacl.ui.labels``): a literal is its own text, an IRI or a blank node is labelled from the data as the draft says.

``form_data`` is set when the value is a node the field shows as a nested form (``FormField.nested_form``): the :class:`StarFormData` of that node; the node itself (a term) when its data is
already in the form above (a loop, or the same node twice); ``DEPTH_LIMIT`` when ``load_data`` stopped at ``max_depth``. None for a value that is not shown nested.

**Source:** [starlayer.shacl.form.FormValue](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L93-L116)

---

<a id="entity-starlayer-errors-FormatError"></a>
### `FormatError`  _(class)_

Text or data is malformed: SPARQL text, an ``sqe:`` tree, a ``VERSION`` declaration, and in later stages SRL, RDF documents,
terms, Manchester syntax and OWL-in-RDF. Not a ``ValueError``, ``SyntaxError`` or ``SyntaxError`` subclass.

One class; ``kind`` says what is malformed (one of ``KINDS``) and never changes with the path the error travels. ``context`` is where
it was found (a short string, default ``None``). ``why`` is the reason without the position (default: the message); ``line`` and
``col`` (1-based) and ``pos`` (a 0-based offset) are ``None`` unless the code that raised it knew them: they are never read out of
an engine's message. ``message`` defaults to ``why``.

**Source:** [starlayer.errors.FormatError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L197-L231)

---

<a id="entity-starlayer-shacl-shape_types-InferredTypes"></a>
### `InferredTypes`  _(class)_

The result of ``infer_shacl_types()``: ``graph`` holds the new ``rdf:type`` triples, and ``reasons`` maps each of them, as a
``(node, rdf:type, class)`` tuple, to a list of ``TypeReason`` (all of them, in a fixed order: rules first, then domain, range and subclass reasons,
each by their terms). ``to_json()`` lists the types sorted, each with its reasons; the graph is shown with ``graph.serialize()``.

**Source:** [starlayer.shacl.shape_types.InferredTypes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shape_types.py#L165-L182)

---

<a id="entity-starlayer-shacl-meta_shapes-MetaReport"></a>
### `MetaReport`  _(class)_

The ``ValidationReport`` of a ``meta_validate()`` that passed, with ``scope``: the ``MetaScope`` of the check (``full``, the focus ``nodes`` it ran on and the ``reasons``),
the same object a ``ShapeError`` of kind ``"meta"`` carries as its ``scope``.

**Source:** [starlayer.shacl.meta_shapes.MetaReport](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/meta_shapes.py#L205-L217)

---

<a id="entity-starlayer-shacl-engine-meta_scope-MetaScope"></a>
### `MetaScope`  _(class)_

What a meta check covers. ``full``: the whole graph (``nodes`` is then empty); otherwise ``nodes`` are the focus nodes the
check ran on. ``reasons`` say why, in a stable order (for a full check, the triples that forced it; for a scoped one, the count
of nodes by origin; "new" are subjects the edit declares that the graph did not have, whose type triple is local).

**Source:** [starlayer.shacl.engine.meta_scope.MetaScope](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/engine/meta_scope.py#L27-L34)

---

<a id="entity-starlayer-shacl-provenance-ProvenanceReport"></a>
### `ProvenanceReport`  _(class)_

What a validation did, kept apart from its report: ``report`` (the ``ValidationReport`` it describes, ``report.provenance.report is report``), the names of the
graphs it used (``data_graph_iri``, ``shapes_graph_iri``; ``None`` when unknown), the ``agent`` (the processor), ``started`` and ``ended`` (timezone-aware UTC
``datetime``, to the second: when ``validate`` began and when the results were complete) and ``options``, the options in effect.

``graph`` is the results graph in the activity-centric form of the Profiling draft, built on first read: the report's triples and a blank ``sh:ShaclActivity`` that
``prov:generated`` the report, ``prov:wasAssociatedWith`` the ``sh:ShaclAgent``, ``sh:usedDataGraph`` and ``sh:usedShapesGraph`` for the known names (the inputs typed
``sh:DataGraph`` and ``sh:ShapesGraph``), ``prov:startedAtTime`` and ``prov:endedAtTime``, each option as a ``slopt:`` property of the activity
(``urn:starlayer:shacl-engine:option:``), and ``sh:conformsToShapesGraph`` when both names are known and the report conforms. A report is reproducible; the
record is not, since it holds the times of its run.

**Source:** [starlayer.shacl.provenance.ProvenanceReport](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/provenance.py#L38-L131)

---

<a id="entity-starlayer-shacl-provenance-ProvenanceReport-graph"></a>
### `ProvenanceReport.graph`  _(method)_

```python
def graph(self) -> Any
```

The results graph: a ``StarGraph`` with the report's triples and the activity (see the class docstring), built on first read and kept.

**Returns:** `Any`

**Source:** [starlayer.shacl.provenance.ProvenanceReport.graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/provenance.py#L71-L91)

---

<a id="entity-starlayer-shacl-provenance-ProvenanceReport-serialize"></a>
### `ProvenanceReport.serialize`  _(method)_

```python
def serialize(self, format: str='turtle', **kwargs: Any) -> str
```

The results graph (``graph``) as text in ``format``, as ``StarGraph.serialize`` writes it.

**Parameters:**

- `format: str = 'turtle'`
- `kwargs: Any`

**Returns:** `str`

**Source:** [starlayer.shacl.provenance.ProvenanceReport.serialize](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/provenance.py#L115-L117)

---

<a id="entity-starlayer-shacl-provenance-ProvenanceReport-to_dict"></a>
### `ProvenanceReport.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

``report`` (the report's own ``to_dict()``), ``data_graph`` and ``shapes_graph`` (IRI text or ``None``), ``agent`` (IRI text), ``started`` and ``ended``
(``2026-12-30T09:15:02Z``) and ``options`` as plain values.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.provenance.ProvenanceReport.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/provenance.py#L93-L105)

---

<a id="entity-starlayer-shacl-provenance-ProvenanceReport-to_json"></a>
### `ProvenanceReport.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The record as JSON text: what ``to_dict()`` returns, with the report written as ``ValidationReport.to_json`` writes it (``iris``, ``prefix_map`` and
``typed`` are its arguments).

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.provenance.ProvenanceReport.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/provenance.py#L107-L112)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff"></a>
### `ReportDiff`  _(class)_

The difference between two validations of the same data: ``added`` results are in the new report only, ``fixed`` ones in the old
report only, ``unchanged`` ones in both (taken from the new report).

**Source:** [starlayer.shacl.report_results.ReportDiff](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L341-L380)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_csv"></a>
### `ReportDiff.to_csv`  _(method)_

```python
def to_csv(self, iris: str='short', annotations: bool=True, skip_language: bool=False) -> str
```

The cells of ``to_table()`` as CSV text: a ``change`` column, then the columns of ``ValidationResults.to_csv()``.

**Parameters:**

- `iris: str = 'short'`
- `annotations: bool = True`
- `skip_language: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_csv](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L370-L372)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_dict"></a>
### `ReportDiff.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

``added``, ``fixed`` and ``unchanged``, each a list of results as ``ReportResult.to_dict`` writes them. ``to_json(typed=True,
iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L349-L352)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_json"></a>
### `ReportDiff.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The difference as JSON text for reading, IRIs abbreviated with the prefixes of the report graphs; ``prefix_map=True`` adds the
prefix map, and ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L360-L363)

---

<a id="entity-starlayer-shacl-report_results-ReportDiff-to_table"></a>
### `ReportDiff.to_table`  _(method)_

```python
def to_table(self, iris: str='short', annotations: bool=True, skip_language: bool=False) -> str
```

The results as aligned text for reading, one line each, with a first column ``change`` that says ``added``, ``fixed`` or ``unchanged``; the other columns are those of
``ValidationResults.to_table()``. IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole; ``skip_language=True`` writes a language-tagged value as its text alone.

**Parameters:**

- `iris: str = 'short'`
- `annotations: bool = True`
- `skip_language: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportDiff.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L365-L368)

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

**Source:** [starlayer.shacl.report_results.ReportResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L73-L157)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-identity"></a>
### `ReportResult.identity`  _(method)_

```python
def identity(self) -> tuple
```

What makes two results the same mistake: the node, field and value it is about, the constraint and the severity; not the
result node's label and not the message text.

**Returns:** `tuple`

**Source:** [starlayer.shacl.report_results.ReportResult.identity](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L139-L142)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-severity_name"></a>
### `ReportResult.severity_name`  _(method)_

```python
def severity_name(self) -> str
```

``"Violation"``, ``"Warning"``, ``"Info"``, ``"Debug"`` or ``"Trace"``; the IRI text for a user-defined severity.

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportResult.severity_name](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L135-L137)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-to_dict"></a>
### `ReportResult.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole result as plain Python values: whole IRIs, each literal as a dict with its datatype or language, and the blank-node
labels (the result's own node, and a blank source shape or constraint), which differ between runs. ``to_json(typed=True, iris="full")``
writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.report_results.ReportResult.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L97-L101)

---

<a id="entity-starlayer-shacl-report_results-ReportResult-to_json"></a>
### `ReportResult.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The result as JSON text for reading, IRIs abbreviated with the prefixes of the report graph. ``prefix_map=True`` adds a ``"prefixes"``
entry saying what the ones used stand for; ``typed=True`` and ``iris="full"`` together write what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ReportResult.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L129-L132)

---

<a id="entity-starlayer-shacl-save-SaveResult"></a>
### `SaveResult`  _(class)_

What ``StarForm.save()`` (and ``changes()``, which writes nothing) did: ``saved`` (the change was written), ``ok`` (the check allowed it), ``report`` (the validation report
of the check, None for ``check="none"``), and the triples ``deleted`` and ``inserted``, as ``(subject, predicate, object)`` terms.

**Source:** [starlayer.shacl.save.SaveResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/save.py#L42-L75)

---

<a id="entity-starlayer-shacl-save-SaveResult-to_dict"></a>
### `SaveResult.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

Everything above as plain Python values: whole IRIs and typed literals, the triples as ``[subject, predicate, object]`` and the
``report`` as ``ValidationReport.to_dict`` writes it (``None`` for ``check="none"``). ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.save.SaveResult.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/save.py#L53-L56)

---

<a id="entity-starlayer-shacl-save-SaveResult-to_json"></a>
### `SaveResult.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The result as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefix_map=True`` adds the prefix
map, and ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.save.SaveResult.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/save.py#L72-L75)

---

<a id="entity-starlayer-shacl-search-SearchResult"></a>
### `SearchResult`  _(class)_

One page of a search: ``values`` (the nodes of this page), ``more`` (another page follows), ``offset`` and ``limit`` (the page; the next one starts at ``offset + limit``),
``total`` (how many nodes match, None when that cannot be counted), ``too_many`` (more than ``max_candidates`` were left after the search text: no values, ask the user to narrow the
search) and ``too_short`` (the search reads a remote endpoint and the text is shorter than three characters: nothing was sent). ``search`` and ``language`` are what the result answers, so a front end can drop an answer that no
longer matches what the user typed.

**Source:** [starlayer.shacl.search.SearchResult](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L80-L119)

---

<a id="entity-starlayer-shacl-search-SearchResult-to_dict"></a>
### `SearchResult.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The result as plain Python values, with whole IRIs and typed literals. ``too_many`` and ``too_short`` are there only when true. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.search.SearchResult.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L97-L99)

---

<a id="entity-starlayer-shacl-search-SearchResult-to_json"></a>
### `SearchResult.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The result as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefix_map=True`` adds the prefixes used; ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.search.SearchResult.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L115-L119)

---

<a id="entity-starlayer-shacl-search-SearchValue"></a>
### `SearchValue`  _(class)_

One node a search returns: its ``term``, its ``label`` (one literal, chosen by the form's label and language rules) and, for a literal that has one, its ``language`` tag.

**Source:** [starlayer.shacl.search.SearchValue](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/search.py#L70-L75)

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

**Source:** [starlayer.errors.ShapeError](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/errors.py#L94-L131)

---

<a id="entity-starlayer-shacl-form-StarForm"></a>
### `StarForm`  _(class)_

The form of one node shape: the template (fields, groups, labels, alerts, widgets) and, once ``load_data`` has run, the data of one node.

``processor.build_form(node_shape, role=...)`` makes one. The template does not depend on a node and relies on the shapes graph not changing;
``refresh()`` builds it again after the shapes graph or the scoring graph changed. ``data`` is None until ``load_data(id)`` reads one node of the data
graph, and a later ``load_data`` replaces ``data`` (a :class:`StarFormData` already held is unchanged). The template is also read through ``node_shape``,
``role``, ``label``, ``alerts``, ``languages``, ``notes``, ``items`` (fields and groups in one sequence), ``fields``, ``groups`` and ``field(path)``; its
fields hold no values. The form keeps no entailment object: ``build_form(entailment=)`` computed the closure of its data graph once and the form holds the triples it adds
as inferred triples, as for ``inferred_graph``; a ``data_graph`` given to ``load_data`` that differs from the one the form was built on is read as it is, with the inferred triples the form was built with. ``to_json()`` is the whole form (template and data) as JSON text. With ``suggestions=True`` the candidates of a field are never a value the loaded node would refuse, so they are tried when ``load_data`` runs and, in ``search()``, for the page returned; the template and a search with no node load only know the field's own constraints.

**Source:** [starlayer.shacl.form.StarForm](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1376-L1752)

---

<a id="entity-starlayer-shacl-form-StarForm-alerts"></a>
### `StarForm.alerts`  _(method)_

```python
def alerts(self) -> tuple[FormAlert, ...]
```

The alerts the node shape declares with ``shui:alert``.

**Returns:** `tuple[FormAlert, ...]`

**Source:** [starlayer.shacl.form.StarForm.alerts](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1415-L1417)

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

**Source:** [starlayer.shacl.form.StarForm.changes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1650-L1655)

---

<a id="entity-starlayer-shacl-form-StarForm-default_namespace"></a>
### `StarForm.default_namespace`  _(method)_

```python
def default_namespace(self) -> str | None
```

The namespace for the IRIs of new nodes, for a front end to use: the call's, else the configuration's ``shui:defaultNamespace``.

**Returns:** `str | None`

**Source:** [starlayer.shacl.form.StarForm.default_namespace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1464-L1466)

---

<a id="entity-starlayer-shacl-form-StarForm-default_order"></a>
### `StarForm.default_order`  _(method)_

```python
def default_order(self) -> float | None
```

The order of the fields and groups that have no ``sh:order``: the call's, else the configuration's ``shui:defaultOrder``; None when neither says.

**Returns:** `float | None`

**Source:** [starlayer.shacl.form.StarForm.default_order](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1458-L1460)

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

**Source:** [starlayer.shacl.form.StarForm.field](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1499-L1501)

---

<a id="entity-starlayer-shacl-form-StarForm-fields"></a>
### `StarForm.fields`  _(method)_

```python
def fields(self) -> tuple[FormField, ...]
```

The fields of the template in order, those in groups too.

**Returns:** `tuple[FormField, ...]`

**Source:** [starlayer.shacl.form.StarForm.fields](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1488-L1490)

---

<a id="entity-starlayer-shacl-form-StarForm-groups"></a>
### `StarForm.groups`  _(method)_

```python
def groups(self) -> tuple[FormGroup, ...]
```

Every group of the template, the nested ones too, in order.

**Returns:** `tuple[FormGroup, ...]`

**Source:** [starlayer.shacl.form.StarForm.groups](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1494-L1496)

---

<a id="entity-starlayer-shacl-form-StarForm-items"></a>
### `StarForm.items`  _(method)_

```python
def items(self) -> tuple[FormField | FormGroup, ...]
```

The top level of the form in order: its fields and groups, the groups holding the rest.

**Returns:** `tuple[FormField | FormGroup, ...]`

**Source:** [starlayer.shacl.form.StarForm.items](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1482-L1484)

---

<a id="entity-starlayer-shacl-form-StarForm-label"></a>
### `StarForm.label`  _(method)_

```python
def label(self) -> Any | None
```

The label of the node shape.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarForm.label](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1409-L1411)

---

<a id="entity-starlayer-shacl-form-StarForm-label_preference"></a>
### `StarForm.label_preference`  _(method)_

```python
def label_preference(self) -> tuple[Any, ...] | None
```

The properties that label a field, a group or a value, in order of preference: the call's, else the ``shui:labelPreference`` of the configuration; None when neither says.

**Returns:** `tuple[Any, ...] | None`

**Source:** [starlayer.shacl.form.StarForm.label_preference](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1452-L1454)

---

<a id="entity-starlayer-shacl-form-StarForm-languages"></a>
### `StarForm.languages`  _(method)_

```python
def languages(self) -> tuple[str, ...]
```

The languages labels and texts are chosen in, in order of preference.

**Returns:** `tuple[str, ...]`

**Source:** [starlayer.shacl.form.StarForm.languages](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1421-L1423)

---

<a id="entity-starlayer-shacl-form-StarForm-load_data"></a>
### `StarForm.load_data`  _(method)_

```python
def load_data(self, focus_node: Any, *, data_graph: Any | None=None, report: Any | None=None, max_depth: int=DEFAULT_MAX_DEPTH) -> StarFormData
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

``inbound=True`` adds the same for the other direction: a field, after the others, for each predicate that has the node as a value and that no field of the template covers with an
inverse path (``sh:inversePath``). Its values are the subjects. It is an ``other`` field with ``inbound`` True, its path an inverse path, and it is read only: a triple that points at
the node belongs to its subject. It is in the form of the top node only. Together, ``other_properties`` and ``inbound`` show every triple the node is in.

**Parameters:**

- `focus_node: Any`
- `data_graph: Any | None = None`
- `report: Any | None = None`
- `max_depth: int = DEFAULT_MAX_DEPTH`

**Returns:** `StarFormData`

**Source:** [starlayer.shacl.form.StarForm.load_data](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1505-L1536)

---

<a id="entity-starlayer-shacl-form-StarForm-max_candidates"></a>
### `StarForm.max_candidates`  _(method)_

```python
def max_candidates(self) -> int
```

The most candidates a search considers once its text has narrowed the list; more is ``too_many``. The call's value of ``build_form``, default 10,000; ``search(max_candidates=)`` overrides it for one search.

**Returns:** `int`

**Source:** [starlayer.shacl.form.StarForm.max_candidates](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1440-L1442)

---

<a id="entity-starlayer-shacl-form-StarForm-nested_forms"></a>
### `StarForm.nested_forms`  _(method)_

```python
def nested_forms(self) -> dict[Any, FormTemplate]
```

The templates of the nested forms of the fields, each once, keyed by node shape: a ``sh:node`` that several fields share is one entry, a nested template can name further shapes
in the same map, and the form's own shape needs no entry (its template is this one).

**Returns:** `dict[Any, FormTemplate]`

**Source:** [starlayer.shacl.form.StarForm.nested_forms](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1433-L1436)

---

<a id="entity-starlayer-shacl-form-StarForm-node_shape"></a>
### `StarForm.node_shape`  _(method)_

```python
def node_shape(self) -> Any
```

The node shape the form is built for.

**Returns:** `Any`

**Source:** [starlayer.shacl.form.StarForm.node_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1397-L1399)

---

<a id="entity-starlayer-shacl-form-StarForm-notes"></a>
### `StarForm.notes`  _(method)_

```python
def notes(self) -> tuple[str, ...]
```

What was left out or ignored while the form was built (a note for each).

**Returns:** `tuple[str, ...]`

**Source:** [starlayer.shacl.form.StarForm.notes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1427-L1429)

---

<a id="entity-starlayer-shacl-form-StarForm-other_shape"></a>
### `StarForm.other_shape`  _(method)_

```python
def other_shape(self, focus_node: Any, *, data_graph: Any | None=None, inbound: bool=False) -> Any
```

The shape that gives ``focus_node``'s other properties their fields: a new ``StarGraph`` (the shapes graph's prefixes plus ``sh``) of triples that add, to this form's node shape,
one ``sh:property`` for each predicate the node has that no field of the form covers (a hidden field's predicate counts as covered). Each property shape holds only its ``sh:path`` and an
``sh:order`` after the form's own fields, so it has no constraints and takes the scoring's default widget. The graph is not applied: add its triples to the shapes graph (or a copy) and build the form
again, and the properties are ordinary fields. Nothing in the shapes graph or the form changes.
``inbound=True`` gives the predicates that have the node as a value instead, each as a read-only (``shui:readOnly``) property shape with an inverse path (``sh:inversePath``), unless the form
already covers it with one. Their values are the subjects, and a triple that points at the node belongs to its subject. Add both graphs to show every triple the node is in.
``data_graph`` is the data graph of ``build_form`` unless given.

**Parameters:**

- `focus_node: Any`
- `data_graph: Any | None = None`
- `inbound: bool = False`

**Returns:** `Any`

**Source:** [starlayer.shacl.form.StarForm.other_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1539-L1575)

---

<a id="entity-starlayer-shacl-form-StarForm-read_only_graphs"></a>
### `StarForm.read_only_graphs`  _(method)_

```python
def read_only_graphs(self) -> tuple[Any, ...]
```

The graphs whose triples cannot be edited: the call's, else the configuration's ``shui:readOnlyGraph``.

**Returns:** `tuple[Any, ...]`

**Source:** [starlayer.shacl.form.StarForm.read_only_graphs](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1476-L1478)

---

<a id="entity-starlayer-shacl-form-StarForm-refresh"></a>
### `StarForm.refresh`  _(method)_

```python
def refresh(self) -> None
```

Build the template again, widgets included, after the shapes graph or the scoring graph changed. The data held is read again for its node.

**Returns:** `None`

**Source:** [starlayer.shacl.form.StarForm.refresh](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1633-L1640)

---

<a id="entity-starlayer-shacl-form-StarForm-role"></a>
### `StarForm.role`  _(method)_

```python
def role(self) -> str
```

The role of the form: ``"editor"`` or ``"viewer"``.

**Returns:** `str`

**Source:** [starlayer.shacl.form.StarForm.role](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1403-L1405)

---

<a id="entity-starlayer-shacl-form-StarForm-roles"></a>
### `StarForm.roles`  _(method)_

```python
def roles(self) -> dict[Any, FormField]
```

Which field plays each role of ``shui:propertyRole``: ``{role: field}`` (``shui:LabelRole`` and the other four of the draft, or a role of your own). A form with no roles has ``{}``; two fields that claim one role: the first in field order.

**Returns:** `dict[Any, FormField]`

**Source:** [starlayer.shacl.form.StarForm.roles](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1446-L1448)

---

<a id="entity-starlayer-shacl-form-StarForm-save"></a>
### `StarForm.save`  _(method)_

```python
def save(self, data: Any | None=None, *, check: str='node') -> SaveResult
```

Check the changes of ``data`` and write them to the data graph; see ``starlayer.shacl.save`` for the steps. ``saved`` is False, with the report, when the check refuses the change (it adds a
result that blocks conformance); the check reads the stored data with the form's inferred triples, so a value valid only through entailment or a rule is accepted, and is then written as a stored triple like any other (only the data graph is ever written); a triple to delete that has gone since ``load_data`` is an ``ExecutionError`` of kind ``"conflict"``. Nothing is written for a refusal or a failure.

**Parameters:**

- `data: Any | None = None`
- `check: str = 'node'`

**Returns:** `SaveResult`

**Source:** [starlayer.shacl.form.StarForm.save](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1658-L1670)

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

**Source:** [starlayer.shacl.form.StarForm.search](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1689-L1708)

---

<a id="entity-starlayer-shacl-form-StarForm-time_zone"></a>
### `StarForm.time_zone`  _(method)_

```python
def time_zone(self) -> str | None
```

The time zone for new ``xsd:dateTime`` values: the call's, else the configuration's ``shui:timeZone``.

**Returns:** `str | None`

**Source:** [starlayer.shacl.form.StarForm.time_zone](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1470-L1472)

---

<a id="entity-starlayer-shacl-form-StarForm-to_dict"></a>
### `StarForm.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole form (template and data) as plain Python values, with whole IRIs and typed literals. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.form.StarForm.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1725-L1727)

---

<a id="entity-starlayer-shacl-form-StarForm-to_json"></a>
### `StarForm.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The whole form (template and data) as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefix_map=True`` adds the prefixes used; ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.form.StarForm.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1749-L1752)

---

<a id="entity-starlayer-shacl-form-StarForm-write_graph"></a>
### `StarForm.write_graph`  _(method)_

```python
def write_graph(self) -> Any | None
```

The graph a save writes new triples to: the call's ``write_graph`` of ``build_form``; None is the default graph.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarForm.write_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1644-L1646)

---

<a id="entity-starlayer-shacl-form-StarFormData"></a>
### `StarFormData`  _(class)_

The data of one node for a ``StarForm``: ``focus_node``, its ``label``, the ``shape``, one :class:`StarFormDataField` per field of the template (in the template's
order), ``node_errors`` (results about the node that no field takes), ``form_errors`` (results about any other focus node) and ``notes``. A later
``load_data`` does not change a data object already held: the StarForm replaces its ``data`` with a new one.

**Source:** [starlayer.shacl.form.StarFormData](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1287-L1332)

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

**Source:** [starlayer.shacl.form.StarFormData.field](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1302-L1304)

---

<a id="entity-starlayer-shacl-form-StarFormData-to_dict"></a>
### `StarFormData.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The data as plain Python values, with whole IRIs and typed literals. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.form.StarFormData.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1306-L1308)

---

<a id="entity-starlayer-shacl-form-StarFormData-to_json"></a>
### `StarFormData.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The data as JSON text for reading: IRIs abbreviated with the prefixes of the graphs, a literal as text. ``prefix_map=True`` adds the prefixes used; ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.form.StarFormData.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1330-L1332)

---

<a id="entity-starlayer-shacl-form-StarFormDataField"></a>
### `StarFormDataField`  _(class)_

What one node gives one field of a ``StarForm``: ``values`` (each a :class:`FormValue`, with its label, source, ``editable``, ``reason`` and ``errors``),
``multi`` (more than one value), ``errors`` (the report's results about this field), ``hidden`` (always False: a field that is not for the node is left out of the data; the key is there for the format of guide 05.07.1.4) and ``read_only`` (``shui:readOnly`` of the field's shapes or group, settled for this node). Everything that does not depend
on the node (name, description, order, group, counts, alerts, the default widget) stays in the template. ``widget_for(value)`` is the widget of one value
(the answer says whether it was listed or is the field's default) and ``check(value)`` whether a value would be accepted for this node, as
:meth:`FormField.validate` says. ``candidates`` (with ``suggestions=True``) have each been tried on the node, so none of them would produce a validation result (``Candidates.checked``; a value that replaces
the one already stored at ``sh:maxCount`` is valid and stays); a field whose path is not a predicate or an inverse predicate cannot be tried and is unchecked.

**Source:** [starlayer.shacl.form.StarFormDataField](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1131-L1282)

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

**Source:** [starlayer.shacl.form.StarFormDataField.add_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1218-L1226)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-choices"></a>
### `StarFormDataField.choices`  _(method)_

```python
def choices(self) -> tuple[FormChoice, ...] | None
```

``FormField.choices`` at this node: the members of ``sh:in``, an ``sh:in`` that is a node expression (Dynamic SHACL) evaluated here; None when there are none.

**Returns:** `tuple[FormChoice, ...] | None`

**Source:** [starlayer.shacl.form.StarFormDataField.choices](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1195-L1197)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-computed"></a>
### `StarFormDataField.computed`  _(method)_

```python
def computed(self) -> tuple[str, ...]
```

The parameters (``sh:minCount``, ``sh:maxCount``, ``sh:in``) that a node expression computes for this field, as prefixed names.

**Returns:** `tuple[str, ...]`

**Source:** [starlayer.shacl.form.StarFormDataField.computed](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1201-L1203)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-default_widget"></a>
### `StarFormDataField.default_widget`  _(method)_

```python
def default_widget(self) -> Any | None
```

The widget of the field when no value is consulted, as in the template.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarFormDataField.default_widget](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1159-L1161)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-max_count"></a>
### `StarFormDataField.max_count`  _(method)_

```python
def max_count(self) -> int | None
```

``FormField.max_count`` at this node (a computed ``sh:maxCount`` is evaluated here).

**Returns:** `int | None`

**Source:** [starlayer.shacl.form.StarFormDataField.max_count](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1183-L1185)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-min_count"></a>
### `StarFormDataField.min_count`  _(method)_

```python
def min_count(self) -> int | None
```

``FormField.min_count`` at this node: a ``sh:minCount`` that a node expression computes (Dynamic SHACL) is evaluated here.

**Returns:** `int | None`

**Source:** [starlayer.shacl.form.StarFormDataField.min_count](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1177-L1179)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-name"></a>
### `StarFormDataField.name`  _(method)_

```python
def name(self) -> Any | None
```

The label of the field, as in the template.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.form.StarFormDataField.name](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1153-L1155)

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

**Source:** [starlayer.shacl.form.StarFormDataField.remove_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1242-L1248)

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

**Source:** [starlayer.shacl.form.StarFormDataField.replace_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1251-L1259)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-required"></a>
### `StarFormDataField.required`  _(method)_

```python
def required(self) -> bool
```

``FormField.required`` at this node: ``min_count`` above 0.

**Returns:** `bool`

**Source:** [starlayer.shacl.form.StarFormDataField.required](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1189-L1191)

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

**Source:** [starlayer.shacl.form.StarFormDataField.set_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1262-L1268)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-validate"></a>
### `StarFormDataField.validate`  _(method)_

```python
def validate(self, value: Any) -> ValueValidation
```

Whether ``value`` would be accepted for this field of the node (``FormField.validate``).

**Parameters:**

- `value: Any`

**Returns:** `ValueValidation`

**Source:** [starlayer.shacl.form.StarFormDataField.validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1278-L1282)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-value_dependence"></a>
### `StarFormDataField.value_dependence`  _(method)_

```python
def value_dependence(self) -> str | None
```

``WidgetField.value_dependence`` once the values were checked (``"same"`` or ``"differs"``); None for a hidden field.

**Returns:** `str | None`

**Source:** [starlayer.shacl.form.StarFormDataField.value_dependence](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1165-L1167)

---

<a id="entity-starlayer-shacl-form-StarFormDataField-value_widgets"></a>
### `StarFormDataField.value_widgets`  _(method)_

```python
def value_widgets(self) -> dict
```

``WidgetField.value_widgets``: the widget of each value that differs from the field's default (empty when none does).

**Returns:** `dict`

**Source:** [starlayer.shacl.form.StarFormDataField.value_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1171-L1173)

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

**Source:** [starlayer.shacl.form.StarFormDataField.widget_for](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1271-L1275)

---

<a id="entity-starlayer-shacl-report_results-TargetNodes"></a>
### `TargetNodes`  _(class)_

The nodes a shape targets, as ``target_nodes()`` returns them; ``to_table()`` has one column, ``node``.

**Source:** [starlayer.shacl.report_results.TargetNodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L326-L329)

---

<a id="entity-starlayer-shacl-report_results-TargetShapes"></a>
### `TargetShapes`  _(class)_

The shapes that target a node, as ``target_shapes()`` returns them; ``to_table()`` has one column, ``shape``.

**Source:** [starlayer.shacl.report_results.TargetShapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L333-L336)

---

<a id="entity-starlayer-shacl-shape_types-TypeReason"></a>
### `TypeReason`  _(class)_

One reason a type is inferred. ``kind`` is one of:

- ``"rule"``: ``rule`` (an IRI or blank node of ``shacl_shacl_rules``) produces the triple; ``rule_shape`` is the shape that has it as a
  ``sh:rule`` (a rule is mostly a blank node, so this names it), ``None`` for a rule that belongs to no shape;
- ``"domain"``: ``triple`` ``(n, p, o)`` is in the shapes graph and ``axiom`` ``(q, rdfs:domain, D)`` types its subject, where ``q`` is ``predicate`` or
  a super-property of it; ``via_class`` is ``D`` when ``D`` is a proper subclass of the inferred class (``None`` when it is the class itself);
- ``"range"``: the same for ``axiom`` ``(q, rdfs:range, D)`` and the object of ``triple``;
- ``"subclass"``: the node already has the type ``via_class`` (stated, or inferred as another entry of the result) and that class is a proper
  subclass of the inferred one.

The sub-property and sub-class steps are named by ``axiom`` and ``via_class``, not listed as a chain.

**Source:** [starlayer.shacl.shape_types.TypeReason](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shape_types.py#L112-L160)

---

<a id="entity-starlayer-shacl-shape_types-TypeReason-text"></a>
### `TypeReason.text`  _(method)_

```python
def text(self) -> str
```

A readable one-line form of the reason.

**Returns:** `str`

**Source:** [starlayer.shacl.shape_types.TypeReason.text](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shape_types.py#L134-L144)

---

<a id="entity-starlayer-shacl-results-ValidationReport"></a>
### `ValidationReport`  _(class)_

StarLayer's object holding the whole outcome of ``validate()``: ``conforms``, the ``sh:ValidationReport`` as a graph
(``report_graph``) and as text (``report_text``), and ``diagnostics``. An individual result inside the report is an
``sh:ValidationResult`` node in ``report_graph``, not an instance of this class.

``data_graph_iri`` and ``shapes_graph_iri`` are the names of the graphs this validation used (an IRI, or ``None`` when unknown): for the shapes graph the IRI of the ``shapes_graph_resource`` module, else the ``shapes_graph_iri`` setting, else the graph's own identifier (the data graph: ``data_graph_iri``, else the identifier). They are attributes only: the report graph holds the Core
``sh:ValidationReport`` and nothing else. ``provenance`` is ``None`` unless the processor's ``provenance`` setting is on; then it is a ``ProvenanceReport`` (the activity-centric
record, whose ``report`` is this report).

``validate()`` never changes the data graph. ``diagnostics`` is an ``ExecutionDiagnostics``.

``report_text`` is built on first read (it costs about as much as the validation itself on small data, and most callers only read
``conforms`` or the report graph); it may be passed to the constructor as a string or as a function that returns one. A lazily
built text describes the graphs as they are when it is first read. ``report_graph`` and ``diagnostics`` may likewise be passed as a
function; ``validate()`` does, and writes the graph when it is first read, so a caller
that never reads it never pays for it. The report graph is the same either way and is written once.

**Source:** [starlayer.shacl.results.ValidationReport](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L52-L210)

---

<a id="entity-starlayer-shacl-results-ValidationReport-counts"></a>
### `ValidationReport.counts`  _(method)_

```python
def counts(self) -> dict[str, int]
```

Top-level results per severity name, in severity order and only for severities present, plus ``"total"``.

**Returns:** `dict[str, int]`

**Source:** [starlayer.shacl.results.ValidationReport.counts](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L196-L202)

---

<a id="entity-starlayer-shacl-results-ValidationReport-deduplicated"></a>
### `ValidationReport.deduplicated`  _(method)_

```python
def deduplicated(self) -> ValidationResults
```

``results`` without a result that repeats an earlier one (same focus, path, value, component, source shape, severity and
messages). A property shape that several shapes targeting the same node share is evaluated, and reported, once per
targeting shape; a mistake inside a nested ``sh:node`` / ``sh:memberShape`` is reported once, as ``sh:detail``, not as
a top-level result for each level.

**Returns:** `ValidationResults`

**Source:** [starlayer.shacl.results.ValidationReport.deduplicated](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L205-L210)

---

<a id="entity-starlayer-shacl-results-ValidationReport-diagnostics"></a>
### `ValidationReport.diagnostics`  _(method)_

```python
def diagnostics(self) -> ExecutionDiagnostics | None
```

The ``ExecutionDiagnostics`` of the run (``report_triples`` counts the report graph, so reading it writes the graph).

**Returns:** `ExecutionDiagnostics | None`

**Source:** [starlayer.shacl.results.ValidationReport.diagnostics](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L132-L138)

---

<a id="entity-starlayer-shacl-results-ValidationReport-for_field"></a>
### `ValidationReport.for_field`  _(method)_

```python
def for_field(self, node: Any, path: Any) -> ValidationResults
```

The results about ``node`` whose ``sh:resultPath`` is the term ``path`` (an IRI matches a result whose path is that IRI).

**Parameters:**

- `node: Any`
- `path: Any`

**Returns:** `ValidationResults`

**Source:** [starlayer.shacl.results.ValidationReport.for_field](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L184-L187)

---

<a id="entity-starlayer-shacl-results-ValidationReport-for_node"></a>
### `ValidationReport.for_node`  _(method)_

```python
def for_node(self, node: Any) -> ValidationResults
```

The results whose focus node is ``node``.

**Parameters:**

- `node: Any`

**Returns:** `ValidationResults`

**Source:** [starlayer.shacl.results.ValidationReport.for_node](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L178-L181)

---

<a id="entity-starlayer-shacl-results-ValidationReport-node_level"></a>
### `ValidationReport.node_level`  _(method)_

```python
def node_level(self, node: Any) -> ValidationResults
```

The results about ``node`` itself: its focus is ``node`` and they have no ``sh:resultPath``.

**Parameters:**

- `node: Any`

**Returns:** `ValidationResults`

**Source:** [starlayer.shacl.results.ValidationReport.node_level](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L190-L193)

---

<a id="entity-starlayer-shacl-results-ValidationReport-report_graph"></a>
### `ValidationReport.report_graph`  _(method)_

```python
def report_graph(self) -> Any
```

The ``sh:ValidationReport`` as a graph, written on first read and kept.

**Returns:** `Any`

**Source:** [starlayer.shacl.results.ValidationReport.report_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L122-L128)

---

<a id="entity-starlayer-shacl-results-ValidationReport-report_text"></a>
### `ValidationReport.report_text`  _(method)_

```python
def report_text(self) -> str
```

The validation report as text, built on first read and cached.

**Returns:** `str`

**Source:** [starlayer.shacl.results.ValidationReport.report_text](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L142-L148)

---

<a id="entity-starlayer-shacl-results-ValidationReport-results"></a>
### `ValidationReport.results`  _(method)_

```python
def results(self) -> ValidationResults
```

The top-level results of ``report_graph``, most severe first (see ``report_results``); read once. A ``ValidationResults`` (a tuple that writes itself as a table, CSV or
JSON: ``report.results.to_table()``).

**Returns:** `ValidationResults`

**Source:** [starlayer.shacl.results.ValidationReport.results](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L151-L154)

---

<a id="entity-starlayer-shacl-results-ValidationReport-to_dict"></a>
### `ValidationReport.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

The whole report as plain Python values: ``conforms``, the severities the report says count against conformance
(``conformance_disallows``, most severe first, left out when the report names none) and the ``results`` as ``ReportResult.to_dict``
writes them. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.results.ValidationReport.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L156-L160)

---

<a id="entity-starlayer-shacl-results-ValidationReport-to_json"></a>
### `ValidationReport.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The report as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefix_map=True`` adds the prefix map.
``typed=True`` and ``iris="full"`` together write what ``to_dict`` returns (see ``ReportResult.to_json``).

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.results.ValidationReport.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/results.py#L172-L175)

---

<a id="entity-starlayer-shacl-report_results-ValidationResults"></a>
### `ValidationResults`  _(class)_

The results of a validation as a ``tuple`` of ``ReportResult``, most severe first: what ``ValidationReport.results``, ``for_node()``, ``node_level()``,
``for_field()``, ``deduplicated()`` and ``report_results()`` return. Indexing, iteration, ``len``, equality and pickling are a tuple's (a slice is a plain
tuple). It writes itself as a table, CSV or JSON, so ``report.for_node(x).to_table()`` is the table of those results; a collection with no results gives the header
only. IRIs are abbreviated with the prefixes of the report graph the results were read from.

**Source:** [starlayer.shacl.report_results.ValidationResults](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L230-L274)

---

<a id="entity-starlayer-shacl-report_results-ValidationResults-to_csv"></a>
### `ValidationResults.to_csv`  _(method)_

```python
def to_csv(self, iris: str='short', annotations: bool=True, skip_language: bool=False) -> str
```

The cells of ``to_table()`` as CSV text: a header line, then one line for each result (several messages or annotation values in a cell are joined by ``;``).
IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole, and ``annotations=False`` leaves the annotation columns out;
a language-tagged value is written ``"text"@lang`` unless ``skip_language=True``.

**Parameters:**

- `iris: str = 'short'`
- `annotations: bool = True`
- `skip_language: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ValidationResults.to_csv](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L264-L268)

---

<a id="entity-starlayer-shacl-report_results-ValidationResults-to_dict"></a>
### `ValidationResults.to_dict`  _(method)_

```python
def to_dict(self) -> list[dict[str, Any]]
```

The results as a list of ``ReportResult.to_dict`` dicts. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `list[dict[str, Any]]`

**Source:** [starlayer.shacl.report_results.ValidationResults.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L241-L243)

---

<a id="entity-starlayer-shacl-report_results-ValidationResults-to_json"></a>
### `ValidationResults.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The results as a JSON list for reading, IRIs abbreviated with the prefixes of the report graph. With ``prefix_map=True`` the JSON is an object
``{"prefixes": ..., "results": [...]}`` (a list has no place for the map). ``typed=True`` and ``iris="full"`` together write what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ValidationResults.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L251-L255)

---

<a id="entity-starlayer-shacl-report_results-ValidationResults-to_table"></a>
### `ValidationResults.to_table`  _(method)_

```python
def to_table(self, iris: str='short', annotations: bool=True, skip_language: bool=False) -> str
```

The results as aligned text for reading, one line for each: its severity, focus node, path, value, constraint component and message, most
severe first (a blank cell where a result has no path or value), then a column for each property the results carry as a ``sh:resultAnnotation``
(``annotations=False`` leaves them out). IRIs are abbreviated with the prefixes of the report graph; ``iris="full"`` writes them whole. A language-tagged value is written ``"text"@lang``;
``skip_language=True`` writes its text alone. No results give the header only.

**Parameters:**

- `iris: str = 'short'`
- `annotations: bool = True`
- `skip_language: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.report_results.ValidationResults.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L257-L262)

---

<a id="entity-starlayer-shacl-value_validation-ValueValidation"></a>
### `ValueValidation`  _(class)_

What ``validate_value()`` found for one value of one property shape.

``conforms`` is the validation's own rule (the severity floor included). ``results`` are the top-level results of validating the
focus node against the property shape given, as a ``ValidationResults`` of ``ReportResult``, most severe first (``check.results.to_table()`` writes them).

This is that property shape only: its own constraints and what it reaches (``sh:node``, ``sh:or``, nested property shapes). It is
not the shapes-about-shapes layer, so a value this shape accepts but that is not, for example, a valid regular expression is
accepted here; the regex and SPARQL-text checks of ``meta_validate`` are separate shapes (``stsh:RegexShape``,
``stsh:SPARQLQueryTextShape``) and answer a different question, whether the shapes graph being edited is well formed.

**Source:** [starlayer.shacl.value_validation.ValueValidation](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_validation.py#L21-L48)

---

<a id="entity-starlayer-shacl-value_validation-ValueValidation-to_dict"></a>
### `ValueValidation.to_dict`  _(method)_

```python
def to_dict(self) -> dict[str, Any]
```

``conforms`` and the ``results`` as ``ReportResult.to_dict`` writes them. ``to_json(typed=True, iris="full")`` writes the same.

**Returns:** `dict[str, Any]`

**Source:** [starlayer.shacl.value_validation.ValueValidation.to_dict](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_validation.py#L35-L37)

---

<a id="entity-starlayer-shacl-value_validation-ValueValidation-to_json"></a>
### `ValueValidation.to_json`  _(method)_

```python
def to_json(self, indent: int | None=2, iris: str='short', prefix_map: bool=False, typed: bool=False) -> str
```

The check as JSON text for reading, IRIs abbreviated with the prefixes of the report graph; ``prefix_map=True`` adds the prefix
map, and ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns.

**Parameters:**

- `indent: int | None = 2`
- `iris: str = 'short'`
- `prefix_map: bool = False`
- `typed: bool = False`

**Returns:** `str`

**Source:** [starlayer.shacl.value_validation.ValueValidation.to_json](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/value_validation.py#L45-L48)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetAnswer"></a>
### `WidgetAnswer`  _(class)_

What :meth:`WidgetField.widget_for` returns: the ``widget`` and whether the value was ``listed`` in ``value_widgets`` (else it is the default).

**Source:** [starlayer.shacl.ui.widget_selection.WidgetAnswer](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L120-L124)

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

**Source:** [starlayer.shacl.ui.widget_selection.WidgetCondition](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1237-L1253)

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

**Source:** [starlayer.shacl.ui.widget_selection.WidgetField](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L130-L170)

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

**Source:** [starlayer.shacl.ui.widget_selection.WidgetField.widget_for](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L159-L165)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection"></a>
### `WidgetSelection`  _(class)_

What :func:`select_widgets` returns: ``{path text: WidgetField}`` in form order (``sh:order``,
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

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L880-L984)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection-get"></a>
### `WidgetSelection.get`  _(method)_

```python
def get(self, key: Any, default: Any=None) -> Any
```

The value for ``key``, or ``default`` when there is none.

**Parameters:**

- `key: Any`
- `default: Any = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection.get](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L958-L963)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection-to_csv"></a>
### `WidgetSelection.to_csv`  _(method)_

```python
def to_csv(self, iris: str='short') -> str
```

The cells of ``to_table()`` as CSV text (``(any value)`` is the marker for the widget that does not depend on a value, not a value; ``to_json()`` keeps
``default_widget`` and ``value_widgets`` apart).

**Parameters:**

- `iris: str = 'short'`

**Returns:** `str`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection.to_csv](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L910-L915)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetSelection-to_table"></a>
### `WidgetSelection.to_table`  _(method)_

```python
def to_table(self, iris: str='short') -> str
```

The widgets as aligned text for reading: one line for each field and value, ``(any value)`` for the widget that does not depend on a value
and a line for each value that has a widget of its own. IRIs are written with the prefixes of the shapes graph; ``iris="full"`` writes them whole.

**Parameters:**

- `iris: str = 'short'`

**Returns:** `str`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetSelection.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L917-L922)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace"></a>
### `WidgetTrace`  _(class)_

What selection did for one field: ``property_shapes`` are the property shapes of the path it traces (one, or every shape of the node shape with
that path), ``named`` the widgets they pin, ``value_node`` the value traced (``None``: the answer that does not depend on a value) and ``candidates``
the widgets that matched, in the order selection tries them. ``selected`` is the widget :func:`select_widgets` chooses for that value, ``None`` when
no candidate is selected.

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1286-L1323)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace-selected"></a>
### `WidgetTrace.selected`  _(method)_

```python
def selected(self) -> Any | None
```

The widget the selection chose, or ``None`` when no candidate was selected.

**Returns:** `Any | None`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace.selected](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1300-L1302)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace-to_csv"></a>
### `WidgetTrace.to_csv`  _(method)_

```python
def to_csv(self, iris: str='short') -> str
```

The cells of ``to_table()`` as CSV text.

**Parameters:**

- `iris: str = 'short'`

**Returns:** `str`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace.to_csv](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1304-L1308)

---

<a id="entity-starlayer-shacl-ui-widget_selection-WidgetTrace-to_table"></a>
### `WidgetTrace.to_table`  _(method)_

```python
def to_table(self, iris: str='short') -> str
```

The candidates as aligned text for reading, in the order selection tried them: the widget, its score (``pinned`` for a pin) and what happened to it.
IRIs are written with the prefixes of the shapes graph; ``iris="full"`` writes them whole.

**Parameters:**

- `iris: str = 'short'`

**Returns:** `str`

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTrace.to_table](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1310-L1315)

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

**Source:** [starlayer.shacl.ui.widget_selection.WidgetTraceCandidate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1259-L1280)

---

<a id="entity-starlayer-shacl-validator-apply_shacl_rules"></a>
### `apply_shacl_rules`  _(function)_

```python
def apply_shacl_rules(*, data_graph: Any, shacl_graph: Any | None=None, include_source_rule_provenance: bool=False, rule_set: Any | None=None, **kwargs: Any) -> Any
```

Executes the SHACL rules of ``shacl_graph`` over ``data_graph`` until nothing new is inferred, and returns what they inferred.

The rules run on an overlay over the data, so a rule sees what another inferred and ``data_graph`` is not copied or changed.
Nothing is validated: to check the outcome, call ``validate(data_graph=..., shacl_graph=..., rules=True)`` (the rules, then a
validation of the data with what they inferred, against the same shapes), or validate the data together with
the returned graph against any shapes you choose (they need not be the shapes that hold the rules).

Covers ``sh:TripleRule`` and ``sh:SPARQLRule`` (shape-attached, in rule sets, or global) and ``sh:sourceRule`` provenance.

**Parameters:**

- `data_graph: Any` - The data the rules run over: an Oxigraph-backed graph.
- `shacl_graph: Any | None = None` - The shapes graph holding the rules; ``None`` reads them from ``data_graph``.
- `include_source_rule_provenance: bool = False` - Record, for every inferred triple, a reifier ``_:r rdf:reifies <<( s p o )>>`` with ``_:r sh:sourceRule <rule>`` (Inference Rules section 9).
- `rule_set: Any | None = None` - Run only the rules of this ``sh:RuleSet`` (an IRI, or an iterable of IRIs). rules match over, together with the shapes graph's own ``sh:entailment``, and, in the same object, the ontology graph, the reasoner's ``engine`` and ``timeout`` and the ``imports_loader`` / ``follow_imports`` of the ontology's imports), ``imports_loader`` and ``follow_imports`` (the shapes graph's ``owl:imports``, as for :func:`validate`), ``subclass_of_in_shapes_graph`` (also for the rules' class targets), ``meta_shacl`` and the named ``meta_shapes_extra``, and the rule limits ``max_iterations`` (default 1000: more iterations than that without reaching a fixpoint raise an ``ExecutionError`` of kind ``"limit"``) and ``max_triples`` (default 5,000,000: more inferred triples than that raise an ``ExecutionError`` of kind ``"limit"``; an inferred triple costs about 1.3-1.9 KB, so a million is about 1.3 GB; ``None`` removes the cap; a non-int or negative value is refused). An option that only describes a validation (``allow_warnings``, ``allow_infos``, ``abort_on_first``, ``provenance``, ...) is a ``TypeError`` naming ``validate()``. ``rules`` is accepted and ignored: this call is what runs the rules, so there is nothing for the setting to switch (it is the processor setting the other methods use to decide whether to run them). On a ``StarShacl`` the constructor's values of the options above are the defaults, and a keyword here overrides them; its validation defaults are not applied.
- `kwargs: Any`

**Returns:** `Any` - The graph of inferred triples: only what the rules produced (and the ``sh:sourceRule`` reifiers), no base triples.

**Source:** [starlayer.shacl.validator.apply_shacl_rules](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L221-L267)

---

<a id="entity-starlayer-shacl-validator-build_form"></a>
### `build_form`  _(function)_

```python
def build_form(*, node_shape: Any, shacl_graph: Any, data_graph: Any | None=None, scoring_graph: Any | None=None, role: str='editor', implemented: Any=EVERY_WIDGET, suggestions: bool=False, inferred_graph: Any | None=None, subclass_of_in_shapes_graph: bool=False, languages: Any | None=None, read_only_graphs: Any | None=None, label_preference: Any | None=None, default_order: Any | None=None, default_namespace: str | None=None, time_zone: str | None=None, max_candidates: int=10000, write_graph: Any | None=None, entailment: Any=None, rules: bool | None=None, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> StarForm
```

The ``StarForm`` of ``node_shape``: its fields with widgets (the template), and, once ``load_data(node)`` has run, the values of a node and where each value comes from (``form.data``).

``node_shape``'s own ``sh:property`` values are the fields (property shapes with one path are one field), as for ``select_widgets``; the
application chooses the node shape. The template has every field in order and sections, with ``default_widget`` and
``value_dependence`` (whether the values of a node can change the widget), and no values. ``form.load_data(focus_node)`` reads a node of ``data_graph`` (given here, or to ``load_data``) into ``form.data``: values with their source and editability, the widget of
each value where they can differ and, with ``report=``, the ``errors``. A join of answers StarLayer already gives, with no
vocabulary of its own. The data graph may suggest (stored values, candidates) but never decides validity: ``errors`` come only from a
``report`` you pass (a ``ValidationReport`` or a report graph), and nothing is validated here; ``StarFormDataField.validate(value)`` validates one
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
``scoring_graph`` (a layer added to the W3C widget scores, as for ``select_widgets``; ``None``: ``shacl_ui_baseline``) and ``implemented`` (the widget IRIs the app can draw) are those of ``select_widgets``. ``suggestions=True`` fills
``FormField.candidates`` with ``candidate_values`` (never by default: it costs). Offering a value that would make the node fail is never wanted, so once a node is loaded every candidate has been
tried on it and ``Candidates.checked`` is True; in the blank form, and for a field whose path is not a predicate or an inverse predicate, the candidates come from the field's own constraints alone and ``checked`` is False.
``search()`` tries the nodes of the page it returns. ``shui:suggestedValues`` are always in ``suggested``. ``inferred_graph`` is a graph of derived triples
(what ``apply_shacl_rules()`` returns): a value found only there has source ``"inferred"``; stored values come from ``data_graph`` alone.
``entailment`` (a regime IRI such as ``ENTAILMENT.RDFS``, an iterable of them, a ``StarEntailment``, or None for none) lets the form view the entailed graph: the closure of ``data_graph``
(with the regimes its shapes graph declares with ``sh:entailment``) is computed once, here, and the triples it adds that ``data_graph`` does not store are handed to the form exactly as ``inferred_graph`` is
(merged with it when both are given): they select fields by class (an entailed ``rdf:type``, so ``rdfs:subClassOf`` is reasoned over), their values are shown with source ``"inferred"`` and are not editable, and ``sh:values`` /
``sh:defaultValue`` are computed over the data, the closure, the object's ``ont_graph`` (and what its imports load) and, when the data graph's own ``follow_imports`` is true, its imports, the way ``evaluate()`` computes them, so an expression can reach into the ontology; those triples are read as inferred ones (a value found only there is ``"inferred"``). Stored values stay ``"stored"`` and editable; editing writes the stored data only, never an entailed triple. The closure is the kept copy of the
``StarEntailment`` (shared with ``validate()`` and ``query()`` given the same object), and its ``owl:imports`` rules apply: an unresolved import raises ``ExecutionError`` of kind ``"import"`` from ``build_form()``.
``rules`` is the setting of :func:`validate`: the rules the shapes graph selects run over the data and the closure, and the triples they infer are handed to the form as the closure's are (source ``"inferred"``, not editable, read by ``sh:values`` and the widgets).
``imports_loader`` and ``follow_imports`` are those of the shapes graph's ``owl:imports`` when the closure is computed (``None``: followed, with the given loader; read only
when the data graph is entailed, as the closure is), as for :func:`validate`.
The form keeps no entailment: ``load_data()`` and ``search()`` read as they do for ``inferred_graph``, and a ``data_graph`` given to ``load_data()`` that differs from the one the form was built on is read as it is, with the inferred triples the form was built with.
With no ``entailment`` and no ``sh:entailment`` in the shapes graph, the form is what it was before this option.
The order is the Core rule: ungrouped fields first by their ``sh:order``, then
groups by the group's ``sh:order`` (``shui:defaultOrder`` when it has none, then last), then fields by their own order, ties by ``sh:name``
text then path text.

``sh:values`` outputs and, for a field with no other value, ``sh:defaultValue`` outputs are evaluated at the node over the data graph (the node
need not be a target of the shape). With an ``inferred_graph`` or an ``entailment`` everything is read from the data and the inferred triples together (values, computed values, the widgets, candidates, ``check()``); a value is ``stored`` when the data graph has it and ``inferred`` when only the inferred triples do. ``stsh:formHeldBy`` / ``stsh:formOnlyFor`` on a property shape are applied by ``populate_form`` (the blank form has every field). rdflib
graphs or terms are a ``TypeError`` naming ``StarGraph.from_rdflib``.

**Parameters:**

- `node_shape: Any`
- `shacl_graph: Any`
- `data_graph: Any | None = None`
- `scoring_graph: Any | None = None`
- `role: str = 'editor'`
- `implemented: Any = EVERY_WIDGET`
- `suggestions: bool = False`
- `inferred_graph: Any | None = None`
- `subclass_of_in_shapes_graph: bool = False`
- `languages: Any | None = None`
- `read_only_graphs: Any | None = None`
- `label_preference: Any | None = None`
- `default_order: Any | None = None`
- `default_namespace: str | None = None`
- `time_zone: str | None = None`
- `max_candidates: int = 10000`
- `write_graph: Any | None = None`
- `entailment: Any = None`
- `rules: bool | None = None`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `StarForm`

**Source:** [starlayer.shacl.validator.build_form](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L403-L498)

---

<a id="entity-starlayer-shacl-validator-candidate_values"></a>
### `candidate_values`  _(function)_

```python
def candidate_values(property_shape: Any, *, shacl_graph: Any, data_graph: Any, focus: Any | None=None, entailment: Any | None=None, rules: bool | None=None, subclass_of_in_shapes_graph: bool=False, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> Candidates
```

The values a property shape allows for its path: the values its constraints name (``sh:in``, ``sh:hasValue``) or the
nodes of its ``sh:class`` / ``sh:rootClass``, subclasses included, as a ``Candidates``. A form uses it to fill ``FormField.candidates``
and ``StarForm.search()`` to narrow them; any application can call it without a form. Constraints that name values intersect;
``sh:or`` unites its alternatives; ``subclass_of_in_shapes_graph`` is as for :func:`validate`. ``data_graph`` is read as :func:`target_nodes`
reads it (``entailment``, the shapes graph's ``sh:entailment``, ``rules``, ``imports_loader`` and ``follow_imports``), so the instances of a class include the entailed and inferred ones.

With a ``focus`` the candidates are tried on that node (``Candidates.checked``): a value that makes ``property_shape`` fail there is left out, so
the path must be a predicate or an inverse predicate. Without one they come from the shape's own constraints. A ``ValueError`` for a ``property_shape`` that is not a property shape of ``shacl_graph``.

**Parameters:**

- `property_shape: Any`
- `shacl_graph: Any`
- `data_graph: Any`
- `focus: Any | None = None`
- `entailment: Any | None = None`
- `rules: bool | None = None`
- `subclass_of_in_shapes_graph: bool = False`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `Candidates`

**Source:** [starlayer.shacl.validator.candidate_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L333-L364)

---

<a id="entity-starlayer-shacl-shapes_graphs-close_shape"></a>
### `close_shape`  _(function)_

```python
def close_shape(shape: Any, *, shacl_graph: Any, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> Any
```

A copy of the whole ``shacl_graph`` in which ``shape`` and the shapes it reaches as a value node's complete description
(``sh:node``, ``sh:qualifiedValueShape``, the members of ``sh:and`` / ``sh:or`` / ``sh:xone``) are ``sh:closed true``: the strict form
an ``extract_subgraph`` fragment is checked against. Shapes that are not reached stay as they are; nothing is removed. The method of the
same name of ``StarShacl`` does this on its bound shapes graph. The shapes graph's ``owl:imports`` are followed first when ``follow_imports`` is true
(``None``: true), with ``imports_loader`` (no other loader stands in for it), so the copy holds the imported shapes too; an import that is not
resolved raises ``ExecutionError`` kind ``"import"``, and with ``follow_imports=False`` none is read and nothing is raised. A shapes graph is read as it
is, so no regime applies and there is no ``entailment`` argument.

**Parameters:**

- `shape: Any`
- `shacl_graph: Any`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.shapes_graphs.close_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L110-L123)

---

<a id="entity-starlayer-shacl-profiling-profiles-declared_conformance_profiles"></a>
### `declared_conformance_profiles`  _(function)_

```python
def declared_conformance_profiles() -> tuple[str, ...]
```

The IRIs of the SHACL 1.2 profiles and specifications ``starlayer.shacl`` declares conformance to (``dcterms:conformsTo`` of its own resource in the library's
profiles document), sorted. ``starlayer.shacl.DECLARED_CONFORMANCE_PROFILES`` is this, read once. The document also holds the reasons (``rdfs:comment``),
which ``starontology.get_conformance_profiles()`` returns.

**Returns:** `tuple[str, ...]`

**Source:** [starlayer.shacl.profiling.profiles.declared_conformance_profiles](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/profiling/profiles.py#L102-L109)

---

<a id="entity-starlayer-shacl-derive-derive_shape"></a>
### `derive_shape`  _(function)_

```python
def derive_shape(graph: Any, *, cls: Any=None, node: Any=None, shape: Any=None, template_graph: Any=None, ignored_properties: Any=None, use_default_ignored_properties: bool=True, include_subclasses: bool=True, imports_loader: StarLoader | None=None, follow_imports: bool=True) -> Any
```

Derive one closed ``sh:NodeShape`` from the data: a StarLayer feature, not part of SHACL. It exists so that a shape can be
started from the data that is already there and then edited, instead of written from nothing. Returns a new
``StarGraph`` with ``graph``'s prefixes plus ``sh`` and nothing but that shape (and its property shapes); ``graph`` is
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

The ``owl:imports`` of ``template_graph`` (the shapes graph here) are followed when ``follow_imports`` is true (the default), with ``imports_loader``
(the template's own loader; no other loader stands in for it), so a template shape may reference shapes it imports; with ``follow_imports=False``
they are not read and raise nothing. Those of ``graph`` (the data) are its own: followed when its own ``follow_imports`` is true, with its own
loader. No regime applies, since the shape is derived from the data as it is. The data graph's imported triples are part of the data the shape is
derived from when the graph follows them.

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
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool = True`

**Returns:** `Any`

**Source:** [starlayer.shacl.derive.derive_shape](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/derive.py#L802-L927)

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

**Source:** [starlayer.shacl.report_results.diff_reports](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L453-L466)

---

<a id="entity-starlayer-shacl-validator-evaluate"></a>
### `evaluate`  _(function)_

```python
def evaluate(*, data_graph: Any, shacl_graph: Any | None=None, entailment: Any | None=None, focus_nodes: Any | None=None, properties: Any | None=None, rules: bool | None=None, validate: bool=False, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> Any
```

Computes the ``sh:values`` / ``sh:defaultValue`` virtual properties of ``shacl_graph`` and returns a shape-driven subgraph.

The returned graph holds, for each property shape with a simple ``sh:path``, its stored values for the shape's own focus nodes
with the computed values unioned in (``sh:defaultValue`` only when there is no stored value), never the whole of
``data_graph``. ``data_graph`` is not changed, and the result is not meant to be persisted: virtual values are computed on
demand.

**Parameters:**

- `data_graph: Any` - The RDF data to evaluate over.
- `shacl_graph: Any | None = None` - The shapes graph; ``None`` reads the shapes from ``data_graph``.
- `entailment: Any | None = None` - As for :func:`validate`: a ``StarEntailment`` (regimes, ontology graph, ``OWL-Direct`` engine and timeout, imports settings), or a regime IRI or an iterable of them. Applied together with the shapes graph's own ``sh:entailment`` before evaluating.
- `focus_nodes: Any | None = None` - Restrict evaluation to these focus nodes (``None``: every node the shapes target).
- `properties: Any | None = None` - Restrict evaluation to property shapes with one of these ``sh:path`` IRIs (``None``: all).
- `rules: bool | None = None` - As for :func:`validate`: whether the rules run first (``None``: when the shapes graph declares ``sh:entailment``).
- `validate: bool = False` - Make the evaluation conformance-gated, like ``extract_subgraph()``: the values for a focus node are computed only when the node conforms to the shape that targets it, checked as ``validate()`` does (computed ``sh:values`` values included; a deactivated shape is skipped). A node that does not conform contributes nothing; a node several shapes target contributes the values of the shapes it conforms to, a value computed twice once. Off by default: evaluation is then a lens that needs no conformance and costs no validation. To see why a node was left out, run ``validate()``; its report is the explanation.
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `Any`

**Source:** [starlayer.shacl.validator.evaluate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L166-L217)

---

<a id="entity-starlayer-shacl-node_expression_api-evaluate_expression"></a>
### `evaluate_expression`  _(function)_

```python
def evaluate_expression(expression: Any, focus: Any=None, *, shacl_graph: Any, data_graph: Any, scope: Mapping[Any, Any] | None=None) -> list
```

The nodes ``expression`` gives for ``focus`` over ``data_graph``, in order.

``shacl_graph`` holds the expression and what it refers to (shapes, declared functions). ``scope`` binds variables
(``shnex:var "name"``) by name to a term or a list of terms, and the arguments of a function call by position (``0``, ``1``,
...); ``focusNode`` is the focus node unless given. An expression that has an evaluation failure raises
an ``ExecutionError`` of kind ``"expression"`` (SHACL 1.2 Node Expressions 3.2). A ``sh:targetNode`` expression is evaluated with the shape as the focus node
(Core 3.1.3.1): pass the shape. The nodes come back as pyoxigraph terms when ``expression``, ``focus`` and the ``scope`` values
are all pyoxigraph terms (no rdflib needed), and as rdflib / StarLayer terms as soon as one of them is one.

**Parameters:**

- `expression: Any`
- `focus: Any = None`
- `shacl_graph: Any`
- `data_graph: Any`
- `scope: Mapping[Any, Any] | None = None`

**Returns:** `list`

**Source:** [starlayer.shacl.node_expression_api.evaluate_expression](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/node_expression_api.py#L22-L57)

---

<a id="entity-starlayer-shacl-ui-widget_selection-explain_widgets"></a>
### `explain_widgets`  _(function)_

```python
def explain_widgets(*, property_shape: Any | None=None, node_shape: Any | None=None, path: Any | None=None, shacl_graph: Any, scoring_graph: Any | None=None, role: Role, value_node: Any | None=None, data_graph: Any | None=None, implemented: Any=EVERY_WIDGET, widget: Any | None=None, entailment: Any=None, rules: bool | None=None, imports_loader: StarLoader | None=None, follow_imports: bool=True) -> WidgetTrace
```

How :func:`select_widgets` reaches its answer for one field in ``role``: the widgets that matched, in the order selection tries them, with what
happened to each, for a report or a debugging session. The field is a path of a node shape, named as for :func:`select_widgets`: ``node_shape=``
with ``path=`` (a result key, a field's ``path`` text, a ``sh:path`` term or a predicate IRI) or ``property_shape=`` (one of its ``sh:property``
values), or both when they agree; every property shape of the node shape with that ``sh:path`` is in the trace. ``value_node``,
``data_graph``, ``entailment``, ``rules`` and ``implemented`` mean what they mean for :func:`select_widgets` for that field and value (the data graph is read entailed, with what the rules infer), and ``WidgetTrace.selected`` is its answer.

Selection runs in three steps: a score's own conditions decide whether a widget *matches* (for each property shape of the field, and a widget that
matches more than one is listed once for each); a matched widget goes through its accept matcher (``"rejected"`` if not) and then the ``implemented``
list (``"unimplemented"`` if not); the first that passes both is ``"selected"``. A widget that matched but ranks below the selected one is
``"matched"``: its accept matcher and the implemented list were never tried. A widget that does not match is not listed. A pin comes first; when
the shapes of the path pin several widgets, only the first is the pin and the others are ``"dropped"``. ``widget=`` (an IRI) shows only the entries
for that widget, and, when none matched, one ``"not matched"`` entry with the conditions that failed, to answer "why not this one?". A widget known
only as the other role is not a candidate. The ``owl:imports`` of the shapes graph and the scoring graph are read as for :func:`select_widgets` (``imports_loader`` and ``follow_imports``; an import that is not
resolved is an ``ExecutionError`` kind ``"import"``). ``ValueError`` for a role that is not ``"editor"`` or ``"viewer"``, for a shape that is not in the shapes
graph, for a ``path`` no property shape of the ``node_shape`` has, for a ``property_shape`` that is not on the ``node_shape`` or whose path is not
``path``, for a call without a ``node_shape`` and a ``path`` or ``property_shape``, and for a ``value_node`` with no ``data_graph``.

**Parameters:**

- `property_shape: Any | None = None`
- `node_shape: Any | None = None`
- `path: Any | None = None`
- `shacl_graph: Any`
- `scoring_graph: Any | None = None`
- `role: Role`
- `value_node: Any | None = None`
- `data_graph: Any | None = None`
- `implemented: Any = EVERY_WIDGET`
- `widget: Any | None = None`
- `entailment: Any = None`
- `rules: bool | None = None`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool = True`

**Returns:** `WidgetTrace`

**Source:** [starlayer.shacl.ui.widget_selection.explain_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1327-L1434)

---

<a id="entity-starlayer-shacl-shapes_graphs-extract_shapes_graph"></a>
### `extract_shapes_graph`  _(function)_

```python
def extract_shapes_graph(shapes_graph_iri: Any, *, shacl_graph: Any, include_referenced: bool=False) -> Any | None
```

The ``sh:ShapesGraph`` named ``shapes_graph_iri`` as a standalone graph (its members, with their blank-node closures and the declared
prefixes), or ``None`` when ``shacl_graph`` has no such resource. With ``include_referenced=True`` the extract also holds every shape the
members reference, so it can be validated on its own. The method of the same name of ``StarShacl`` does this on its bound shapes
graph.

**Parameters:**

- `shapes_graph_iri: Any`
- `shacl_graph: Any`
- `include_referenced: bool = False`

**Returns:** `Any | None`

**Source:** [starlayer.shacl.shapes_graphs.extract_shapes_graph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L127-L137)

---

<a id="entity-starlayer-shacl-subgraph_extraction-extract_subgraph"></a>
### `extract_subgraph`  _(function)_

```python
def extract_subgraph(*, data_graph: Any, shacl_graph: Any | None=None, shape: Any | None=None, focus_node: Any | None=None, entailment: Any | None=None, imports_loader: StarLoader | None=None, follow_imports: bool | None=None, rules: bool | None=None) -> Any
```

Returns the subgraph covered by one shape+focus_node pair, or by
every real entry point a whole shapes graph declares.

Like ``StarGraph.cbd()``, but the reachability rule is a SHACL
shape's own constraints instead of blank-node adjacency. See the
module docstring for the full design this follows, including the
four filter combinations and the unified return contract.

``shacl_graph`` and ``data_graph`` are never changed.

``shacl_graph=None`` falls back to ``data_graph`` itself - matching
``validate()``'s own "data graph doubles as shapes graph" allowance,
for a data file carrying its own embedded shapes.

``entailment=``: entailment feeds the conformance re-check
and the extraction walk, but the returned triples are intersected back
against the real, pre-entailment ``data_graph`` before returning, so an
entailed-only triple never appears in the output - see the module
docstring's entailment section for the full design.

**Parameters:**

- `data_graph: Any` - The full data graph - not a pre-narrowed candidate, since multi-hop paths/nested shapes mean the traversal's real reach can't be known in advance.
- `shacl_graph: Any | None = None` - The shapes graph. Defaults to ``data_graph``.
- `shape: Any | None = None` - Restrict to this one shape's own entry point(s). Omit to consider every (non-deactivated) shape in ``shacl_graph``.
- `focus_node: Any | None = None` - Restrict to this one focus node. Omit to discover every real target of each candidate shape (declared and implicit targets).
- `entailment: Any | None = None` - A ``StarEntailment``, or an ``ENTAILMENT.*`` regime IRI or an iterable of them (the shared default object of that regime set). The object carries the ontology graph feeding entailment, the OWL-Direct reasoner and its time limit, when the kept entailed copy is made again, and the ``imports_loader`` / ``follow_imports`` that resolve the ontology graph's ``owl:imports`` only.
- `imports_loader: StarLoader | None = None` - The loader of the shapes graph's ``owl:imports`` (the data graph's when it is its own shapes graph); no other loader stands in for it. An import not resolved is ``ExecutionError`` kind ``"import"``.
- `follow_imports: bool | None = None` - Whether the shapes graph's ``owl:imports`` are followed (``None``: true, with ``imports_loader``); false reads none and raises nothing. The data graph's imports are its own (its ``follow_imports`` and ``imports_loader``).
- `rules: bool | None = None` - As for :func:`validate`: whether the rules run first (``None``: when the shapes graph declares ``sh:entailment``). What they infer is read, like an entailed triple, and never extracted.

**Returns:** `Any` - A new graph - the union of every conforming ``(shape, focus_node)`` pair's own extraction, with the triples that make each focus node a target of its shape (``sh:targetClass``: its ``rdf:type`` and ``rdfs:subClassOf`` triples; ``sh:targetSubjectsOf`` / ``sh:targetObjectsOf``: the triples with that predicate; ``sh:targetNode`` has none). The Shape Fragments paper includes them (the shape is conjoined with its target): without them the fragment no longer says why its nodes were chosen, and validating it against the same shapes passes vacuously. Empty (never ``None``) if nothing conforms.

**Source:** [starlayer.shacl.subgraph_extraction.extract_subgraph](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/subgraph_extraction.py#L121-L192)

---

<a id="entity-starlayer-shacl-shape_types-infer_shacl_types"></a>
### `infer_shacl_types`  _(function)_

```python
def infer_shacl_types(*, shacl_graph: Any) -> InferredTypes
```

The ``rdf:type`` triples the structure of ``shacl_graph`` entails and it does not already state, as an ``InferredTypes``: ``.graph`` holds the new triples (a
``StarGraph``) and ``.reasons`` maps each of them to every ``TypeReason`` found, never one picked among several. It types every construct SHACL
gives a class, not only shapes: rules, shapes graph modules, constraint components, node expressions and the cells of the lists in them.
``shacl_graph`` is read as data and left unchanged. Its ``owl:imports`` are not resolved, whatever the graph's own import settings: the types
of the file's own nodes do not depend on what it imports, and a file that names an import it cannot resolve is still typed.

- **Rules**: every rule of ``shacl_shacl_rules`` whose output, in the run that reached the fixpoint, contains the triple is a ``"rule"`` reason,
  also a rule that produced it after another had added it, and a rule that produced a type the RDFS step had already entailed. A rule that did
  not run again because nothing it reads changed did not derive anything new; its earlier output counts.
- **The vocabulary** (and any axiom in the file), found afterwards for each inferred type ``(n, rdf:type, C)``: a triple about ``n`` in the file (or, for a node the vocabulary also describes, in the vocabulary)
  whose predicate, or a super-property of it, has an ``rdfs:domain`` (``n`` the subject) or ``rdfs:range`` (``n`` the object) that is ``C`` or a
  subclass of ``C`` (``"domain"``, ``"range"``); and a type ``n`` already has, stated or inferred, that is a subclass of ``C`` (``"subclass"``).
  The domains of ``sh:name``, ``sh:description`` and ``sh:order`` are left out, as in ``infer_shacl_types()``.

A triple with no reason would be a gap in the explanation, not in the types: it stays in ``.graph`` with an empty list.

**Parameters:**

- `shacl_graph: Any`

**Returns:** `InferredTypes`

**Source:** [starlayer.shacl.shape_types.infer_shacl_types](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shape_types.py#L215-L247)

---

<a id="entity-starlayer-shacl-meta_shapes-meta_validate"></a>
### `meta_validate`  _(function)_

```python
def meta_validate(*, shacl_graph: Any, add: Iterable[Any]=(), remove: Iterable[Any]=(), full: bool=False, meta_shapes_extra: Iterable[Any]=(), imports_loader: Any=None, follow_imports: bool | None=None) -> ValidationReport
```

Validate ``shacl_graph`` against the meta-shapes graph (see ``load_meta_shapes_graph``) with the engine.

Returns a conforming ``ValidationReport`` (the object ``validate()`` returns, not iterable: read ``conforms``, ``report_graph``,
``report_text`` by name) and raises ``ShapeError`` (kind ``"meta"``) (message starting "The shapes graph is not valid SHACL",
then one line per problem naming the shape, the property and what is wrong; ``problems``, ``report_text`` and ``scope`` hold the same) when the
shapes graph does not conform. There is no way to tolerate a violation or a warning: the meta check is strict, whatever a
processor's ``allow_warnings`` / ``allow_infos`` say (those are for the data validation), because the W3C SHACL-for-SHACL says to deactivate
a Warning shape if a use case needs the construct, not to ignore it; pySHACL's meta check is strict too. An Info result is a note, not a
defect (for example, that StarLayer provides no custom rule processor): it never makes the shapes graph invalid and is in the report. The results of every severity are in the
error's ``report_graph``, so an editor can still show a warning on its own. ``meta_shapes_extra`` are added to the meta-shapes, and their ``owl:imports`` are followed (``follow_imports``, true when ``None``) with ``imports_loader``, as a
processor does for its own settings; an import that is not resolved is an ``ExecutionError`` of kind ``"import"``. The report graph is
a ``StarGraph``.

``add`` and ``remove`` (triples) propose an edit that is checked before it is made: the check runs on the graph as it would be
after the edit and ``shacl_graph`` is not changed. The library chooses the extent itself, a fraction of a second against seconds
for a large graph: the nodes the edit touches, their inline blank nodes and the shapes that refer to them, or the whole graph when
the edit can change what other nodes mean (prefix declarations, components, rule templates, the type of an existing node).
``full=True`` overrides that choice and checks the whole graph as it would be after the edit; a narrow check is for use between
edits, and the full check is the one to run before the shapes are saved or published. The report's ``scope`` (a ``MetaScope``) says what the check covered
and why: ``full``, the focus ``nodes`` and the ``reasons``; the ``scope`` of a ``ShapeError`` of kind ``"meta"`` says the same for a failed check.

**Parameters:**

- `shacl_graph: Any`
- `add: Iterable[Any] = ()`
- `remove: Iterable[Any] = ()`
- `full: bool = False`
- `meta_shapes_extra: Iterable[Any] = ()`
- `imports_loader: Any = None`
- `follow_imports: bool | None = None`

**Returns:** `ValidationReport`

**Source:** [starlayer.shacl.meta_shapes.meta_validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/meta_shapes.py#L225-L260)

---

<a id="entity-starlayer-shacl-form-node_label"></a>
### `node_label`  _(function)_

```python
def node_label(node: Any, *, shacl_graph: Any, data_graph: Any | None=None, **options: Any) -> Any
```

The label of one node: ``node_labels([node], shacl_graph=..., data_graph=..., **options)[node]``. Many nodes are cheaper through ``node_labels``.

**Parameters:**

- `node: Any`
- `shacl_graph: Any`
- `data_graph: Any | None = None`
- `options: Any`

**Returns:** `Any`

**Source:** [starlayer.shacl.form.node_label](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1090-L1092)

---

<a id="entity-starlayer-shacl-form-node_labels"></a>
### `node_labels`  _(function)_

```python
def node_labels(nodes: Any, *, shacl_graph: Any, data_graph: Any | None=None, languages: Any=None, label_preference: Any=None, subclass_of_in_shapes_graph: bool=False) -> dict[Any, Any]
```

The label of each of ``nodes`` as ``{node: Literal}``, by the SHACL UI Value Node Label rules the forms use for the value of a field: a literal is itself;
else the values of the path of a ``shui:LabelRole`` property shape of a node shape that targets the node (a computed ``sh:values`` too); else the label properties
(``rdfs:label``, or ``shui:labelPreference``) of the node in ``data_graph``, then in ``shacl_graph``; else the local name of an IRI; a blank node is its contents as
Turtle writes them. ONE literal each, in the language chosen as ``build_form`` chooses it (``languages=`` and ``label_preference=`` mean what they mean there, and
the ``shui:Configuration`` of the shapes graph is read the same way). It is for the nodes a list, a tree or a picker names with no form open for them;
the node a form is about and the values of its fields are labelled by the form (``StarFormData.label``, ``FormValue.label``). A node may be given as an
engine term or as text (a full IRI, ``<iri>`` or a prefixed name the graphs bind). Nothing is validated and nothing is written.

**Parameters:**

- `nodes: Any`
- `shacl_graph: Any`
- `data_graph: Any | None = None`
- `languages: Any = None`
- `label_preference: Any = None`
- `subclass_of_in_shapes_graph: bool = False`

**Returns:** `dict[Any, Any]`

**Source:** [starlayer.shacl.form.node_labels](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/form.py#L1026-L1086)

---

<a id="entity-starlayer-shacl-paths-path_values"></a>
### `path_values`  _(function)_

```python
def path_values(focus: Any, path: Any, *, data_graph: Any, shacl_graph: Any | None=None, entailment: Any=None, rules: bool | None=None, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> frozenset[Any]
```

The value nodes at the end of ``path``, followed from ``focus`` through ``data_graph``, as pyoxigraph terms.

``path`` is a predicate IRI or the root of a path expression written in ``shacl_graph`` (default: ``data_graph``). The data graph is read as
``validate()`` reads it: under ``entailment`` and the shapes graph's ``sh:entailment``, with what the shapes' rules infer when ``rules`` says so
and the ``owl:imports`` resolved (``imports_loader``, ``follow_imports``); with none of them it is read as it stands. Repetition paths stop on a
cycle. Raises ``ShapeError`` for a path expression that is malformed. The method of the same name of ``StarShacl`` uses the processor's own settings.

**Parameters:**

- `focus: Any`
- `path: Any`
- `data_graph: Any`
- `shacl_graph: Any | None = None`
- `entailment: Any = None`
- `rules: bool | None = None`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `frozenset[Any]`

**Source:** [starlayer.shacl.paths.path_values](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/paths.py#L24-L46)

---

<a id="entity-starlayer-shacl-shapes_graphs-referenced_shapes"></a>
### `referenced_shapes`  _(function)_

```python
def referenced_shapes(starting_points: Any, *, shacl_graph: Any) -> set[Any]
```

The named shapes that ``starting_points`` (one shape or an iterable of them) refer to, directly or through further shapes: what a
self-contained extract must also hold (GitHub issue #19).

Follows ``sh:node``, ``sh:property``, ``sh:not``, ``sh:qualifiedValueShape``, ``sh:reifierShape``, ``sh:someValue``,
``sh:memberShape`` and the shapes in the lists of ``sh:and``, ``sh:or`` and ``sh:xone``. Blank nodes are walked through
but not returned (they come with a shape's concise bounded description); a starting point is not part of the result.
Cycles are fine.

**Parameters:**

- `starting_points: Any`
- `shacl_graph: Any`

**Returns:** `set[Any]`

**Source:** [starlayer.shacl.shapes_graphs.referenced_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L85-L94)

---

<a id="entity-starlayer-shacl-report_results-report_results"></a>
### `report_results`  _(function)_

```python
def report_results(report_graph: Any) -> ValidationResults
```

The top-level results of every ``sh:ValidationReport`` in ``report_graph`` (its ``sh:result`` values), most severe first, then by
focus, path, component, value and source shape text, so the order never depends on how the store enumerates.

``report_graph`` is a ``StarGraph``, ``StarDataset`` or store, as for the other entry points (an rdflib graph is a
``TypeError`` naming ``StarGraph.from_rdflib``); it is not changed. Nested ``sh:detail`` results are in ``ReportResult.details``
and are not listed here.

**Parameters:**

- `report_graph: Any`

**Returns:** `ValidationResults`

**Source:** [starlayer.shacl.report_results.report_results](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/report_results.py#L195-L209)

---

<a id="entity-starlayer-shacl-shapes_graphs-rule_dependencies"></a>
### `rule_dependencies`  _(function)_

```python
def rule_dependencies(starting_points: Any, *, shacl_graph: Any) -> set[Any]
```

Everything ``starting_points`` (one shape or an iterable of them) and their rules need to be copied and still run: the shapes
``referenced_shapes`` returns (a rule's ``sh:condition`` included), plus the prefix declarations their SPARQL uses (``sh:prefixes``,
``sh:declare`` and the ``owl:imports`` of those, transitively) and, for an instance of a rule template, the template and the
classes it specialises. Those nodes' own references are followed too.

Named nodes only, starting points not included. It is a superset of ``referenced_shapes``: it is the set to copy to make shapes and
their rules self-contained.

**Parameters:**

- `starting_points: Any`
- `shacl_graph: Any`

**Returns:** `set[Any]`

**Source:** [starlayer.shacl.shapes_graphs.rule_dependencies](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L98-L106)

---

<a id="entity-starlayer-shacl-ui-widget_selection-select_widgets"></a>
### `select_widgets`  _(function)_

```python
def select_widgets(*, node_shape: Any | None=None, property_shape: Any | None=None, path: Any | None=None, focus_node: Any | None=None, value_node: Any | None=None, data_graph: Any | None=None, shacl_graph: Any, scoring_graph: Any | None=None, role: Role, implemented: Any=EVERY_WIDGET, entailment: Any=None, rules: bool | None=None, imports_loader: StarLoader | None=None, follow_imports: bool=True) -> WidgetSelection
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
data graph is entailed first when a ``focus_node`` or ``value_node`` is given and ``entailment`` names a regime (the shapes graph's own ``sh:entailment`` applies too, and ``rules`` is the setting of ``validate()``), so inferred values are values; otherwise it is read as given.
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
a ``shui:WidgetScore`` with only a data condition still rejects its widget (Matcher Function). ``data_graph``, ``shacl_graph`` and
``scoring_graph`` may be the same object: the draft asks for separate *roles*, not separate graphs. ``scoring_graph`` is optional: a graph or a list / tuple of graphs, merged in that order
as layers on top of the W3C scores: the W3C widgets and scores (``shacl_ui_widgets``) are always in the catalog, with no ``scoring_graph`` the layer is
``shacl_ui_baseline``, and an empty graph adds nothing (it does not turn scoring off; a ``shui:editor`` / ``shui:viewer`` a shape pins still wins).

**``role`` limits the candidates in the scoring catalog to that role.** The draft's Score Function lists every ``shui:WidgetScore`` without a
type, but an editor is chosen for ``shui:editor`` and a viewer for ``shui:viewer``. A widget counts as an editor if it is one of the draft's
built-in editors or the catalog or shapes graph types it ``shui:Editor`` (or ``shui:SingleEditor`` / ``shui:MultiEditor``), and as a viewer
likewise. A widget with no known role, such as a custom one, is a candidate for both. A widget the shape names itself is not checked. So a
property with only viewers in the catalog gets ``None`` for ``role="editor"`` (GitHub issue #9).

**``implemented``** is the widgets the application can render (an iterable of widget IRIs). "An implementation MUST NOT select or offer a
widget that it does not implement": a widget outside it is never chosen, and the walk goes on to the next-ranked one. Not giving it means
every widget is implemented; ``None`` or an empty collection means none is.

**Speed.** What does not depend on the node (the ``shui:shapesGraphShape`` conditions, the order of the candidates, the widgets that are not implemented) is kept with
the shapes graph's store for the scoring graph, the role and ``implemented`` it was made for, and used again by the next call, so a UI that asks for
many nodes of one shape pays for it once; a write to the shapes graph or the scoring graph made through the package drops it (``StarShacl.clear_cache()`` does too).
Only the conditions that read the node's data are checked for each node.

**Imports.** The ``owl:imports`` of the shapes graph and of the scoring graph are followed when ``follow_imports`` is true (the default), with
the one ``imports_loader`` for both (a processor's, so its whole configuration is read with one loader; the graphs' own loaders are not read; the imported triples count as part of each graph), and not read,
with nothing raised, when it is false. Those of ``data_graph`` are its own (checked when its own ``follow_imports`` is true, with its own
loader), and those of the ``entailment`` object's ontology graph its own (``StarEntailment.follow_imports`` / ``imports_loader``); an import
that is not resolved raises ``ExecutionError`` kind ``"import"``.

**Parameters:**

- `node_shape: Any | None = None`
- `property_shape: Any | None = None`
- `path: Any | None = None`
- `focus_node: Any | None = None`
- `value_node: Any | None = None`
- `data_graph: Any | None = None`
- `shacl_graph: Any`
- `scoring_graph: Any | None = None`
- `role: Role`
- `implemented: Any = EVERY_WIDGET`
- `entailment: Any = None`
- `rules: bool | None = None`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool = True`

**Returns:** `WidgetSelection`

**Source:** [starlayer.shacl.ui.widget_selection.select_widgets](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/ui/widget_selection.py#L1073-L1231)

---

<a id="entity-starlayer-shacl-shapes_graphs-shapes_graph_members"></a>
### `shapes_graph_members`  _(function)_

```python
def shapes_graph_members(shapes_graph_iri: Any, *, shacl_graph: Any) -> frozenset[Any] | None
```

The elements that belong to the ``sh:ShapesGraph`` ``shapes_graph_iri`` of ``shacl_graph`` by ``rdfs:member``, ``rdfs:isDefinedBy`` or ``owl:imports`` (see the module
docstring): every kind of element, not only shapes (a property group or a constraint component says ``rdfs:isDefinedBy`` too).

``None`` when ``shapes_graph_iri`` is not typed ``sh:Graph``, one of its roles or a declared subclass in ``shacl_graph``: not every graph
declares this optional metadata, and a mistyped IRI should not look like an empty module. The graph nodes themselves are not
members. Raises ``ValueError`` for an ``owl:imports`` target that is not such a graph in ``shacl_graph`` (see ``module_nodes``).

**Parameters:**

- `shapes_graph_iri: Any`
- `shacl_graph: Any`

**Returns:** `frozenset[Any] | None`

**Source:** [starlayer.shacl.shapes_graphs.shapes_graph_members](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/shapes_graphs.py#L64-L71)

---

<a id="entity-starlayer-shacl-validator-target_nodes"></a>
### `target_nodes`  _(function)_

```python
def target_nodes(*, data_graph: Any, shacl_graph: Any | None=None, shape: Any, entailment: Any | None=None, rules: bool | None=None, subclass_of_in_shapes_graph: bool=False, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> TargetNodes
```

The nodes ``shape`` targets in ``data_graph``, as a ``TargetNodes`` (a tuple that also writes itself as a table, CSV or JSON), in declaration order and without duplicates: the nodes ``validate()``
reports on for that shape (``sh:targetNode``, including a node expression, ``sh:targetClass`` with subclasses,
``sh:targetSubjectsOf``, ``sh:targetObjectsOf``, ``sh:targetWhere``, data-graph ``sh:shape`` and implicit class targets).

``shacl_graph=None`` reads the shapes from ``data_graph``. The shapes graph's own ``sh:entailment`` and ``entailment`` (as for
:func:`validate`: a ``StarEntailment``, or a regime IRI or an iterable of them) are applied first, over the data graph and the object's ontology
graph, without changing either. ``rules`` is the setting of :func:`validate` (the rules' inferred triples are read), so these are the nodes it reports on. ``imports_loader`` and ``follow_imports`` are those of the shapes graph's ``owl:imports`` as for :func:`validate`
(``None``: followed, with the given loader); the object's are the ontology's. ``subclass_of_in_shapes_graph=True``
reads the ``rdfs:subClassOf`` triples of ``sh:targetClass`` and implicit class targets from the shapes graph too, as the option of that name
does in :func:`validate`.

**Parameters:**

- `data_graph: Any`
- `shacl_graph: Any | None = None`
- `shape: Any`
- `entailment: Any | None = None`
- `rules: bool | None = None`
- `subclass_of_in_shapes_graph: bool = False`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `TargetNodes`

**Source:** [starlayer.shacl.validator.target_nodes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L271-L301)

---

<a id="entity-starlayer-shacl-validator-target_shapes"></a>
### `target_shapes`  _(function)_

```python
def target_shapes(*, data_graph: Any, shacl_graph: Any | None=None, node: Any, entailment: Any | None=None, rules: bool | None=None, subclass_of_in_shapes_graph: bool=False, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> TargetShapes
```

The shapes that target ``node`` in ``data_graph``, as a ``TargetShapes`` (a tuple that also writes itself as a table, CSV or JSON): the shapes ``validate()`` checks it against, so the reverse of
:func:`target_nodes` (``node in target_nodes(shape=s)`` exactly when ``s in target_shapes(node=node)``). A deactivated shape is not
included. ``shacl_graph=None`` reads the shapes from ``data_graph``, and the other options are those of :func:`target_nodes`. A
form-building application uses this to pick the shapes of a node.

**Parameters:**

- `data_graph: Any`
- `shacl_graph: Any | None = None`
- `node: Any`
- `entailment: Any | None = None`
- `rules: bool | None = None`
- `subclass_of_in_shapes_graph: bool = False`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `TargetShapes`

**Source:** [starlayer.shacl.validator.target_shapes](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L305-L329)

---

<a id="entity-starlayer-shacl-validator-validate"></a>
### `validate`  _(function)_

```python
def validate(*, data_graph: Any, shacl_graph: Any | None=None, meta_shapes_extra: Iterable[Any]=(), data_graph_iri: Any | None=None, shapes_graph_resource: Any | None=None, shapes_graph_iri: Any | None=None, specification_graph: Any | None=None, provenance: bool=False, **kwargs: Any) -> ValidationReport
```

Validates ``data_graph`` against ``shacl_graph`` per SHACL 1.2 and returns a ``ValidationReport``. Every argument is a keyword, so the data graph and the shapes graph
cannot be swapped or passed by position: ``validate(data_graph=data, shacl_graph=shapes)``; a positional argument is a ``TypeError``.

**Parameters:**

- `data_graph: Any` - The RDF data to validate: a ``StarGraph`` / ``StarDataset`` (used as it is) or a ``pyoxigraph.Store``. It is never changed. A dataset is read as ONE graph, the way it says: by its ``default_union`` (the union of all its graphs, the default, or its default graph only); a dataset given as ``shacl_graph`` or ``ont_graph`` is still its union.
- `shacl_graph: Any | None = None` - The shapes graph. ``None`` reads the shapes from ``data_graph`` itself.
- `meta_shapes_extra: Iterable[Any] = ()` - Extra graphs for the shapes-about-shapes check when ``meta_shacl=True``. to the graph's own identifier when that is an IRI; ``shapes_graph_iri`` is ignored when ``shapes_graph_resource`` is given.
- `data_graph_iri: Any | None = None`
- `shapes_graph_resource: Any | None = None` - Validate against a named ``sh:ShapesGraph`` module of ``shacl_graph``; an IRI that is not a module of it is a ``ValueError``, so a typo cannot validate against everything. The module's IRI names the shapes graph (``sh:usedShapesGraph``), ahead of ``shapes_graph_iri``.
- `shapes_graph_iri: Any | None = None`
- `specification_graph: Any | None = None` - Lets Profiling derive ``dcterms:conformsTo`` from the derived ``sh:conformsToShapesGraph``.
- `provenance: bool = False` - ``True`` also records what this validation did, apart from the report: ``report.provenance`` is then a ``ProvenanceReport`` (the graphs it used, the agent, the options in effect, the start and end times, and the activity-centric results graph of the Profiling draft). The report graph is the Core ``sh:ValidationReport`` either way. are overridden by the same keyword here): ``entailment``, ``meta_shacl``, ``rules`` (None: run rules when the shapes declare ``sh:entailment``; True: always; False: never; ``advanced`` is deprecated for it), ``allow_warnings``, ``allow_infos``, ``abort_on_first`` and ``subclass_of_in_shapes_graph`` (default ``False``: SHACL 1.2 Core's optional parameter; ``True`` reads ``rdfs:subClassOf`` for ``sh:class``, ``sh:targetClass``, implicit class targets, ``sh:rootClass`` and ``shnex:instancesOf`` from the shapes graph as well as the data graph, ``rdf:type`` from the data graph only), ``imports_loader`` and ``follow_imports`` (the shapes graph's ``owl:imports``, below). An unknown option is a ``TypeError``; ``engine``, ``timeout`` and ``ont_graph`` are unknown here, since they are settings of the ``entailment`` object. ``entailment`` is a ``starlayer.graph.StarEntailment``, or a regime IRI such as ``ENTAILMENT.RDFS`` or an iterable of them (the shared default object of that regime set). The object holds the regimes, the ontology graph (its triples, and those of the ontologies it imports, are part of the graph validated, as if merged into ``data_graph`` by hand: a constraint a triple only the ontology holds satisfies passes, and an ontology node can be targeted and validated; ``data_graph`` itself is not changed), the ``engine`` (``"hermit"`` or ``"rustdl"``) and ``timeout`` of the ``OWL-Direct`` regime and the ``imports_loader`` and ``follow_imports`` (``True`` by default) that govern the ``owl:imports`` of the ONTOLOGY graph only (see ``StarEntailment``). There are three owners of imports, each with its own switch and its own loader (the loader is called with the IRI as a ``NamedNode`` and, when it declares ``kind``, ``kind="graph"``), and no loader stands in for another. The SHAPES graph's imports (the data graph's, when ``shacl_graph`` is ``None``) are followed when the ``follow_imports`` keyword of this call is true (``None``: true; SHACL asks a processor to follow them) with its ``imports_loader`` keyword, and not read, with nothing raised, when it is false; the same pair reads the imports of the ``meta_shapes_extra`` graphs of the call. The ontology graph's are the ``entailment`` object's. The DATA graph's imports are its own: they are part of the graph validated when ``data_graph.follow_imports`` is true (read with the data graph's own ``imports_loader``) and are not read, with or without a regime, otherwise. Every import read is resolved before the run starts, and every one must end up a subject of the graph, or the call raises one error that lists them all: ``ExecutionError`` kind ``"import"`` (``error.unresolved`` lists the IRIs): no loader, a loader that returns ``None`` or a graph without the IRI, and a loader that raises (wrapped) are all that error. An import of an ontology StarLayer has built in (``sh:``, SHACL UI, SHACL-SHACL, SKOS) needs no loader; an ``owl:imports`` object that is not an IRI is a ``ShapeError``. The shapes graph and ontology graph are extended with what they import. The entailed copy is the one the object keeps for the store, shared with every call and class given that object. The ``sh:entailment`` of the shapes graph adds its regimes for the run alone and never changes the object.
- `kwargs: Any`

**Returns:** `ValidationReport` - A ``ValidationReport``: ``conforms``, ``report_graph`` (an ``StarGraph``), ``report_text`` and ``diagnostics``. The report graph and the text are written when first read.

**Source:** [starlayer.shacl.validator.validate](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L44-L118)

---

<a id="entity-starlayer-shacl-validator-validate_each"></a>
### `validate_each`  _(function)_

```python
def validate_each(*, dataset: Any, shacl_graph: Any | None=None, **kwargs: Any) -> dict[Any, ValidationReport]
```

Validates each graph of ``dataset`` on its own against the same ``shacl_graph``; the shapes are parsed once
for the whole batch. ``kwargs`` are those of :func:`validate`.

The result is keyed by graph name, plus ``None`` for the default graph when it holds any triples. Only a ``StarDataset``
(or a ``pyoxigraph.Store``) is taken, so every graph has a name to be reported under; validating the dataset *as a whole* is
:func:`validate`, which reads the dataset as one graph the way it says (its ``default_union``).

**Parameters:**

- `dataset: Any`
- `shacl_graph: Any | None = None`
- `kwargs: Any`

**Returns:** `dict[Any, ValidationReport]`

**Source:** [starlayer.shacl.validator.validate_each](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L148-L162)

---

<a id="entity-starlayer-shacl-validator-validate_value"></a>
### `validate_value`  _(function)_

```python
def validate_value(property_shape: Any, focus: Any, value: Any, *, shacl_graph: Any, data_graph: Any, entailment: Any | None=None, rules: bool | None=None, subclass_of_in_shapes_graph: bool=False, imports_loader: StarLoader | None=None, follow_imports: bool | None=None) -> ValueValidation
```

Whether ``value`` would be accepted by ``property_shape`` for ``focus``, as a ``ValueValidation``. A form's ``StarFormDataField.validate()`` uses it;
any application can validate one value this way without a form.

On a scratch copy of ``data_graph`` ``value`` replaces the current values of the property of ``focus``, and ``focus`` is validated
against ``property_shape`` only (as ``candidate_values()`` does with a ``focus``); ``data_graph`` is read as :func:`candidate_values` reads it, and is not changed. ``value`` is one
pyoxigraph term (a list is a term the caller built). The property's path must be a predicate or an inverse predicate, else a
``ValueError``; so it is for a ``property_shape`` that is not a property shape of ``shacl_graph``.

**Parameters:**

- `property_shape: Any`
- `focus: Any`
- `value: Any`
- `shacl_graph: Any`
- `data_graph: Any`
- `entailment: Any | None = None`
- `rules: bool | None = None`
- `subclass_of_in_shapes_graph: bool = False`
- `imports_loader: StarLoader | None = None`
- `follow_imports: bool | None = None`

**Returns:** `ValueValidation`

**Source:** [starlayer.shacl.validator.validate_value](https://github.com/hidden-graph/starlayer/blob/shacl-engine/packages/starlayer/starlayer/shacl/validator.py#L368-L399)

---
