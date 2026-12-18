# Oxigraph Upstream Issues

*Last reviewed: 2026-10-16*

Bugs found in [Oxigraph](https://github.com/oxigraph/oxigraph), the engine behind this project's `rdf-1.2` Oxigraph backends (in-process through `pyoxigraph`, or remote through `oxigraph serve`). Each issue has two parts:

- **Upstream report** - a self-contained write-up that says nothing about this project, written to be pasted into a GitHub issue on `oxigraph/oxigraph` as-is.
- **In this project** - how it was found here, what it affects, how it is tested, and its status.

Same overall conventions as `rdflib-upstream-issues.md`.

## Status Summary

| # | Issue | Where the defect is | Reported upstream? |
| --- | --- | --- | --- |
| 1 | SPARQL `=` panics the whole engine on any `rdf:dirLangString` term | Oxigraph core (`spareval` crate) - affects both `pyoxigraph` and `oxigraph serve` | **Yes** - [oxigraph/oxigraph#1982](https://github.com/oxigraph/oxigraph/issues/1982), filed 2026-10-17; **fixed in pyoxigraph 0.5.13 (verified 2026-10-31); project guard removed 2026-10-31, 0.5.13 is the minimum supported version** |
| - | Literals are normalized on storage, so exact lexical forms are not preserved | Oxigraph storage layer - by design | **No report needed** - already tracked upstream as [oxigraph/oxigraph#526](https://github.com/oxigraph/oxigraph/issues/526) |
| - | The SPARQL parser rejects `DISTINCT` in a call to an extension function, which the SPARQL 1.2 grammar allows | Oxigraph SPARQL parser (`spargebra`) | **Not reported yet** - found 2026-11-17, tracked here as [starlayer#206](https://github.com/hidden-graph/starlayer/issues/206) |
| - | An empty named graph cannot be written to or read from a quad format: `serialize` and `dump` write nothing for it, and `parse` and `Store.load` do not create it from `GRAPH <g> {}` | Oxigraph / `pyoxigraph` parsers and serializers (quad streams) | **Not reported yet** - found 2026-12-16, tracked here as [starlayer#218](https://github.com/hidden-graph/starlayer/issues/218) |
| - | `Dataset.canonicalize` (RDFC-1.0) labels the blank nodes of a cycle through triple terms differently from call to call | Oxigraph / `pyoxigraph` canonicalisation | **Not reported yet** - found 2026-11-01 (see the last section) |
| - | `Store.update` has no `substitutions` argument, so a SPARQL Update cannot be given pre-bound variables, although `Store.query` can | Oxigraph / `pyoxigraph` API (`Store.update`, `Store.extend`-style update entry points) | **Not reported yet** - found 2026-12-18 (see the last section) |

---

## Issue 1 - SPARQL `=` panics on any `rdf:dirLangString` term (aborts the whole process)

### Upstream report

*(Everything in this subsection is project-neutral. This is the text filed as [oxigraph/oxigraph#1982](https://github.com/oxigraph/oxigraph/issues/1982).)*

#### Summary

Evaluating the SPARQL `=` operator on a term of datatype `rdf:dirLangString` (an RDF 1.2 base-direction literal such as `"hi"@en--ltr`) hits an `unreachable!()` in the `spareval` crate and panics. The panic is a hard process abort: the Python interpreter dies under `pyoxigraph`, and `oxigraph serve` exits, so the client sees only a dropped connection and no SPARQL error.

The operand does not matter. Comparing a single stored value with itself is enough.

#### Minimal reproduction

```python
import pyoxigraph as ox

store = ox.Store()
store.update('INSERT DATA { <http://example.org/a> <http://example.org/title> "hi"@en--ltr }')
list(store.query('SELECT ?s WHERE { ?s <http://example.org/title> ?t . FILTER(?t = ?t) }'))
```

The same defect through the server (the data loaded the same way into a graph):

```
curl -X POST http://localhost:7878/query \
     -H 'Content-Type: application/sparql-query' \
     --data 'SELECT ?s WHERE { ?s <http://example.org/title> ?t . FILTER(?t = ?t) }'
```

#### Observed

```
thread '<unnamed>' panicked at lib/spareval/src/dataset.rs:350:27:
internal error: entered unreachable code
```

then `SIGABRT`. Under the server the container exits with status 133 (`128 + SIGABRT`), and the client gets `ConnectionError` / `RemoteDisconnected` with no response body.

#### Expected

`=` over two `rdf:dirLangString` terms returns `true` when value, language and direction all match, `false` otherwise, as for the other literal datatypes.

#### Which operations are affected

Tested one at a time, so the trigger is not mistaken for a particular function:

| Scenario | Aborts? |
| --- | --- |
| Construct a `dirLangString` with `STRLANGDIR()`, no comparison | No |
| Read a stored `dirLangString` value, no comparison | No |
| `sameTerm(?t, ?t)` on a stored value | No |
| `FILTER(?t = ?t)` - one stored value against itself | **Yes** |
| `FILTER(?t1 = ?t2)` - two independently stored values | **Yes** |
| `STRLANGDIR(...) = STRLANGDIR(...)` - no stored data at all | **Yes** |
| A stored value `=` a `STRLANGDIR()`-built one | **Yes** |

So the trigger is `=` (value equality) applied to a `dirLangString`, unconditionally. `sameTerm()` is a different operator with no per-datatype value-equality dispatch, and is unaffected.

#### Root cause

In `lib/spareval/src/dataset.rs`, `impl PartialEq for ExpressionTerm` has an explicit match arm for every variant of the enum except `DirLangStringLiteral`, which falls through to the final `(_, _) => unreachable!()`. The sibling `impl Hash for ExpressionTerm` a few lines below does handle `DirLangStringLiteral` (`(value, language, direction).hash(state)`), so the variant was wired into `Hash` but the matching `PartialEq` arm was never added.

A one-arm fix:

```rust
(
    Self::DirLangStringLiteral { value: lv, language: ll, direction: ld },
    Self::DirLangStringLiteral { value: rv, language: rl, direction: rd },
) => lv == rv && ll == rl && ld == rd,
```

#### Where it lives

In Oxigraph itself, not in a language binding. `spareval` is part of the Oxigraph repository and is shared by every front end. The identical defect was confirmed through:

- `pyoxigraph` 0.5.11 (the Python package), and
- the official `ghcr.io/oxigraph/oxigraph` server image reporting `oxigraph 0.5.9`.

It was also checked directly against `main` through the GitHub API on 2026-10-16: the missing arm is still absent from current unreleased code, so it is not fixed and awaiting a release.

#### Not a spec ambiguity

Apache Jena Fuseki 6.1.0 (ARQ) returns correct results for every row of the table above, including `?t = ?t` and `?t = STRLANGDIR(...)`, with the server healthy throughout. So this is a gap in `spareval`, not a corner where engines reasonably disagree.

#### Duplicate check

Searched `oxigraph/oxigraph` issues and pull requests, open and closed, with `gh search issues` / `gh search prs`, for: `dirLangString`, `DirLangStringLiteral`, `BaseDirection`, `STRLANGDIR`, `spareval` + `dirLang`, `entered unreachable code`, `RDFterm-equal`, and `direction literal`. No existing report matches.

---

### In this project

#### How it was found

By answering the question "have we run all the tests with an Oxigraph?". A temporary diagnostic on an experimental branch (`oxigraph-wip-2026-10-16`; nothing like it remains on the working branches) redirected every bare `StarGraph()` / `StarDataset()` in the whole test suite onto an in-process Oxigraph. The suite aborted partway through (`Fatal Python error: Aborted`) at `tests/graph/unit/test_dirlangstring.py::TestSparqlFunctions::test_strlangdir_constructs_matching_value`, a query filtering on `?t = STRLANGDIR(...)`.

**That test is not an Oxigraph test.** It is a unit test of the `STRLANGDIR()` function that normally runs on the default in-memory store; it reached Oxigraph's engine only because the diagnostic redirected it. The Oxigraph-backed `dirLangString` coverage that did exist (cross-backend parity's write/read and function scenarios, the W3C `lang-basedir` fixtures) never compares two `dirLangString` values with `=`, the one operation that aborts. So the bug sat in a gap between tests that all passed.

The first write-up wrongly scoped the trigger to `STRLANGDIR()`; the narrower variants in the table above, run one at a time against bare `pyoxigraph`, corrected that the same day.

#### What it affects

`StarGraph(store=OxigraphStore(...), backend='rdf-1.2')` (the in-process route) and a remote Oxigraph `rdf-1.2` graph both hand SPARQL straight to the affected engine. Before 2026-10-17 a caller who used `=` over `dirLangString` data (not only via `STRLANGDIR()`) hit the abort.

**Worked around in this project from 2026-10-17 to 2026-10-31, then removed.** A process abort cannot be caught from Python, so the project used to rewrite the query before it reached the engine (`graph/backends/dirlang_equality.py`, applied in the `execute_*` seam). Once the engine was fixed (0.5.13) the owner decided that StarLayer targets only Oxigraph versions that do not abort, and the rewrite was deleted entirely on 2026-10-31. **Minimum supported Oxigraph version: 0.5.13.** In-process, `import`ing StarLayer's pyoxigraph-based modules raises `ImportError` on an older or unreadable pyoxigraph (`graph/_versions.py`). A remote `oxigraph serve` cannot be version-checked from the client, so running 0.5.13 or newer there is the operator's responsibility; an older server still aborts on this query shape. The default in-memory (`rdf-1.1`) representation was never affected.

#### How it is tested

`tests/graph/integration/test_oxigraph_store_rdf12.py` pins that the minimum version is safe, with no project guard in between:

- `TestDirLangStringEquality` confirms `sameTerm()` works over a `dirLangString` on the Oxigraph store route;
- `TestDirLangStringEqualityOnSupportedEngine` runs all 16 shapes (`=` self and two stored values, `STRLANGDIR` on both sides, stored vs literal, `!=`, `IN`, `NOT IN`, `<`, join, DISTINCT, GROUP BY, ORDER BY, MIN, MINUS, VALUES join) on raw `pyoxigraph`, each in its own subprocess, with the expected row counts;
- `TestDirLangStringEqualityThroughStarGraph` runs the equality queries through `StarGraph` in a subprocess and checks the rows.

`tests/graph/unit/test_pyoxigraph_version.py` tests the minimum-version check with monkeypatched version strings. On an engine older than 0.5.13 the subprocess tests would fail by aborting, which is why the version is enforced at import.

`oxigraph_dirlangstring_crash_repro.ipynb` (same folder) is a runnable version of the upstream report: the working baselines run live, and the crashing cases carry the real captured subprocess output (stderr panic trace and exit code), since executing them in the notebook's own kernel would kill it.

#### Status

**FIXED in pyoxigraph 0.5.13 (verified 2026-10-31).** Reported upstream as [oxigraph/oxigraph#1982](https://github.com/oxigraph/oxigraph/issues/1982) (filed 2026-10-17). On 0.5.13 all 16 shapes (`=` self and two stored values, `STRLANGDIR` on both sides, stored vs literal, `!=`, `IN`, `NOT IN`, `<`, join, DISTINCT, GROUP BY, ORDER BY, MIN, MINUS, VALUES join) run to completion on raw `pyoxigraph`, each in its own subprocess, with correct row counts (`tests/graph/integration/test_oxigraph_store_rdf12.py::TestDirLangStringEqualityOnSupportedEngine`). The text above describes 0.5.11 and server 0.5.9. The project guard was removed on 2026-10-31 and 0.5.13 is the minimum supported Oxigraph version (see "In this project"). Server versions older than 0.5.13 remain affected.

---

## Known limitation (tracked upstream, no report needed) - literals are normalized when stored

### Upstream status

Oxigraph rewrites some literals into a canonical form when it loads them, to store them compactly. The maintainer describes it in [oxigraph/oxigraph#526](https://github.com/oxigraph/oxigraph/issues/526) ("Allows to avoid literal normalization in Oxigraph", open, a feature request for an option to switch it off): *"Currently Oxigraph normalises some literals on data load to store them in a more compact form that is easier to process. For example `"+1"^^xsd:int` will be normalized as `"1"^^xsd:integer`."* Related: #524 (closed).

Observed directly against `pyoxigraph` 0.5.11, reading back what was inserted (9 distinct input terms became 6 stored terms):

| Inserted | Stored as |
| --- | --- |
| `"04"^^xsd:integer`, `"4"^^xsd:integer`, `"+4"^^xsd:integer` | one term, `"4"^^xsd:integer` |
| `"1.50"^^xsd:decimal` | `"1.5"^^xsd:decimal` |
| `"1"^^xsd:boolean`, `"true"^^xsd:boolean` | one term, `"true"^^xsd:boolean` |
| `"2011-01-01"^^xsd:dateTime` (ill-formed, no time part) | `"2011-01-01T00:00:00"^^xsd:dateTime` |
| `"300"^^xsd:byte` (ill-formed, out of range) | `"300"^^xsd:integer` - the datatype changes |
| `"hi"@EN`, `"hi"@en-US` | `"hi"@en`, `"hi"@en-us` |
| `"abc"^^xsd:integer` (ill-formed) | kept as written |

RDF Concepts identifies a literal by lexical form, datatype and language tag, so the values above that differ only in lexical form are distinct terms in the abstract model; an Oxigraph store holds one.

Not unique to Oxigraph: running the same W3C SHACL fixtures through Apache Jena (Fuseki 6.1.0) showed the same effect on the same three fixtures (`"1"^^xsd:boolean` becomes `"true"`, an ill-formed `"none"^^xsd:boolean` is dropped, `"2011-01-01"^^xsd:dateTime` gains a time part). Exact lexical forms should not be assumed to survive storage in either engine.

### In this project

Not worked around, and nothing to fix here: it is a property of the engines. It matters wherever exact lexical forms are significant, which is most visibly the W3C SHACL 1.2 suites, where six fixtures depend on it (`"01"` and `"04"` in the node-expression lists; ill-formed values in the `datatype` / `or-datatypes` / `uniqueLang` fixtures). Those six pass on the default in-memory store and are recorded as known failures for the Oxigraph stores (in-process, on-disk and server) in `tests/shacl/w3c_shacl12/known_failures.py` (`KNOWN_FAILURES_OXIGRAPH_STORE`), each checked against its own data; Fuseki's three are in `KNOWN_FAILURES_FUSEKI_HTTP`. Re-check them when #526 lands.


## Not yet reported - native canonicalisation is not deterministic when blank nodes sit inside triple terms

`pyoxigraph.Dataset.canonicalize(RDFC_1_0)` (pyoxigraph 0.5.x) returned two different labellings of the same input across 30 calls for

```
_:b0 <p> <<( _:b1 <p> _:b2 )>> .
_:b1 <p> <<( _:b2 <p> _:b0 )>> .
_:b2 <p> <<( _:b0 <p> _:b1 )>> .
```

so a graph was not isomorphic to itself about 40 percent of the time when compared through it. RDFC-1.0 itself defines no triple-term rule, so the result is implementation-defined, but a labelling must still be a function of the input. Data with no blank node inside a triple term canonicalised stably in every check made.

### In this project

Worked around in `starlayer/graph/rdfc_native.py`: data in which a triple term contains a blank node is canonicalised through the basic encoding (`interop.to_basic`), whose RDFC-1.0 input has no triple term, even with `basic=False`. Regression tests: `tests/graph/unit/hunt/test_hunt_interop.py`. To report upstream: minimise the case (it is already three quads) and file it; then add the issue number here and in `curated/upstream-issues.ttl`.

---

## Not yet reported - `DISTINCT` in a call to an extension function does not parse

Found 2026-11-17, tracked as [starlayer#206](https://github.com/hidden-graph/starlayer/issues/206).

SPARQL 1.2 grammar rules [76] and [77] (`FunctionCall ::= iri ArgList`, `ArgList ::= NIL | '(' 'DISTINCT'? Expression ( ',' Expression )* ')'`) allow `DISTINCT` in a call to any IRI function. Oxigraph 0.5.13 reads `DISTINCT` after an IRI as the start of a built-in call:

```python
import pyoxigraph as ox
list(ox.Store().query("SELECT (<http://x/f>(DISTINCT 1) AS ?x) {}"))   # error at 1:36: expected ENCODE_FOR_URI
list(ox.Store().query("SELECT (<http://x/f>(1) AS ?x) {}"))            # parses; fails only because f is not registered
```

**In this project.** `check_query` reports it as an `engine` problem (StarLayer's grammar accepts it, Oxigraph does not), and the `sqe:` shapes flag it as a warning (`sqe:FunctionDistinctShape`), which also covers an update, since `check_query` never runs one. `tests/graph/unit/test_oxigraph_deviations.py::test_extension_function_call_accepts_distinct` is a strict xfail: when it XPASSes, delete it and the shape.

---

## Not yet reported - an empty named graph is lost when writing or reading TriG

Found 2026-12-16, tracked as [starlayer#218](https://github.com/hidden-graph/starlayer/issues/218).

A `pyoxigraph.Store` keeps named graphs explicitly: after `store.add_graph(g)`, `store.named_graphs()` lists `g` although it holds no quad. TriG has syntax for it (`GRAPH <g> {}`, or `<g> {}`), but Oxigraph's readers and writers work on streams of quads, and an empty graph has no quad to carry it. So it is lost in both directions:

```python
import io
import pyoxigraph as ox

g = ox.NamedNode("http://e/g")
store = ox.Store()
store.add_graph(g)
list(store.named_graphs())                                              # [<NamedNode http://e/g>]
store.dump(format=ox.RdfFormat.TRIG)                                    # b''  (the graph is not written)
list(ox.parse(io.BytesIO(b"<http://e/g> {}\n"), format=ox.RdfFormat.TRIG))   # []   (no event for the empty graph)
other = ox.Store()
other.load(b"<http://e/g> {}\n", format=ox.RdfFormat.TRIG)
list(other.named_graphs())                                              # []   (the graph is not created)
```

Seen with pyoxigraph 0.5.14. N-Quads cannot express an empty graph at all, so that format is not a defect. Expected for TriG: `dump` and `serialize` write `<g> {}` for a graph of the store with no quad, and `Store.load` / `bulk_load` create the named graph for an empty block (the parser would need to report it, for example as an event for the graph name).

### In this project

Not worked around. A workaround was built and reverted (2026-12-16, decision in #218): the parser has to be given the TriG text scanned by hand to find empty blocks, which means reading the whole document into memory before parsing, and the code would be dead weight once Oxigraph supports it. An application that needs an empty named graph to survive keeps it in the store (or in its own record of graph names), not in a TriG file. Documented in `graph/CLAUDE.md`, "Parse and serialize".

---

## Not yet reported - `Store.update` has no `substitutions`, so a SPARQL Update cannot be given pre-bound variables

Found 2026-12-18. Not yet filed as a StarLayer issue.

`Store.query` takes `substitutions`, a dictionary from variable to term, following RDF-dev SEP-0007: the variables are bound before the query runs. `Store.update` takes `base_iri`, `prefixes`, `custom_functions` and `custom_aggregate_functions`, and no `substitutions`. A program that runs `INSERT { ?s ... } WHERE { ?s ... }` or `DELETE { ?s ... } WHERE { ... }` for one value of `?s` has to build the update text with the value written into it, which means escaping and serializing the term by hand. rdflib's `Graph.update` accepts `initBindings` for this.

```python
import pyoxigraph as ox

store = ox.Store()
store.add(ox.Quad(ox.NamedNode("urn:a"), ox.NamedNode("urn:p"), ox.Literal("1"), ox.DefaultGraph()))
store.add(ox.Quad(ox.NamedNode("urn:b"), ox.NamedNode("urn:p"), ox.Literal("2"), ox.DefaultGraph()))
s = {ox.Variable("s"): ox.NamedNode("urn:a")}

[str(r["o"]) for r in store.query("SELECT ?s ?o WHERE { ?s <urn:p> ?o }", substitutions=s)]   # ['"1"']: bound before the query runs
store.update("INSERT { ?s <urn:seen> true } WHERE { ?s <urn:p> ?o }", substitutions=s)
# TypeError: Store.update() got an unexpected keyword argument 'substitutions'
```

Seen with pyoxigraph 0.5.13. 0.5.14 was not checked. Expected: `Store.update(update, ..., substitutions=...)` binds the variables for the operations of the update that have a pattern, as `Store.query` does for a query. Whether the Rust API has the same split, and whether the current release changed it, is to be checked before filing.

### In this project

Closed in StarLayer (2026-12-18): `StarGraph.update`, `StarDataset.update` and `StarQuery.update()` take `initBindings`, which StarLayer applies by adding a single-row `VALUES` clause to the `WHERE` pattern of each operation that has one. Operations without a pattern (`INSERT DATA`, `DELETE DATA`, `CLEAR`, `DROP` and the like) are unchanged. See guide 03.03. If Oxigraph adds `substitutions` to `update`, the rewrite can be replaced by passing it through, as for queries (`graph/execution/run.py`).
