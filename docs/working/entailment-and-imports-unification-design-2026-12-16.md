# Entailment and imports: one set of options, one code path, one import contract (design, 2026-12-16)

Status: design only, no code changed. Method: read the code named below. The sandbox refused to run Python in this session, so
every behavioural claim is read from the source, not executed; the claims most worth running first are marked "(check)" and are
the first thing stage 1 of section (g) confirms with a test.

## (a) Summary and recommendation

**What is wrong today.** The regime option is `entailment=` everywhere, but nothing else is shared.
- `recompute`, `engine`, `timeout`, `ont_graph`, `imports_loader`, `ignore_imports` exist on `query()`, `StarQuery`, `validate()` and
  `StarShaclProcessor`. `infer()` has no `recompute` and does not use the kept copy. `StarRuleSet` has `entailment`, `imports_loader`,
  `ignore_imports` only, and applies the regime by calling `graph.infer(entailment=..., mode="full")` on every call: a full copy of
  the graph, a full closure, no cache, no engine, no timeout, no `ont_graph`.
- The loader contract differs: a graph's `imports_loader(iri: NamedNode) -> graph | None`; SRL's `imports_loader(iri: str) -> str | StarRuleSet | None`.
  A rule set given `entailment=` also reads the data graph's `owl:imports` through `graph.infer()` using the graph's own loader, not the rule set's
  (check); with `entailment=None` it reads none. That is the opposite of "all or nothing".
- `recompute` has three values and two of them are rarely right (`"always"` keeps no copy; `"never"` serves stale data).

**Recommendation.**
1. One private module, `starlayer/graph/entailment/closure.py`, with one function `closed_view(graph, options) -> view`, and one frozen
   keyword bundle `EntailmentOptions` used *internally* only. The public surface stays plain keywords with the same names everywhere.
   `query`, `StarQuery`, SHACL, `StarRuleSet`, widget selection and `infer()` all call it. Feasible: SHACL and `query()` already do
   (via `entailed_store_view`); SRL and `infer()` are the two that must be moved over. What stays special: the RDF/RDFS rewrite fast path (query only),
   `infer()` returning a new graph (it copies the view's triples out), and `mode="in-place"` (writes to the graph, so it cannot use a shared read-only copy).
2. Caching: drop the string `recompute=`. Default is automatic (a write to the store or the ontology graph rebuilds). Recommended is
   **Option B** of (d): `refresh=False` pins the kept copy ("no refresh": use what is kept, build only if none), and the existing
   `clear_entailment_cache()` is "discard". `"always"` is removed (it is `clear_entailment_cache()` then the call).
3. Imports: one loader signature `imports_loader(iri: NamedNode, *, kind: str)`: the loader receives the IRI and the importing context
   as `kind` in `{"graph", "rules"}`; it returns a graph for `"graph"` and rule-set text (or a `StarRuleSet`) for `"rules"`. One error (`ExecutionError`
   kind `"import"`, `.unresolved`); `ignore_imports=True` skips every kind; a call resolves everything first and fails before any
   reasoning or evaluation if anything is unresolved. The loader is bound on the graph (as today), on `StarShaclProcessor`, `StarRuleSet`, `StarQuery`,
   and may be overridden per call; the call's value wins, then the object's, then the data graph's.
4. Standard "entailment options": `entailment`, `ont_graph`, `engine`, `timeout`, `refresh`, `imports_loader`, `ignore_imports`. Every
   class that applies a regime takes all seven; those that cannot use one (rewrite fast path: `refresh`) accept and ignore it with no error.

**Breaking changes** (no aliases): `recompute=` removed everywhere; SRL loader signature changes; `StarRuleSet` gains
data-graph imports; `infer()` gets `refresh` (new), loses nothing. Details in (f). Order of work in (g): five stages, tree green after each.

## (b) Current state

Legend: K = uses the kept entailed copy (`graph/entailment/cache.py`). Options: E entailment, O ont_graph, G engine, T timeout,
R recompute, L imports_loader, I ignore_imports.

| Place | Options taken | Code path | K? | Differs |
|---|---|---|---|---|
| `StarLayerGraph.query` (`graph/core.py` ~819) | E O G T R L I | `rewrite_is_exact` -> RDF/RDFS rewrite in `execution/run.query`; else `cache.entailed_store_view([regime])`, then `copy.query`. One regime only. | yes (OWL always; RDF/RDFS only with imports, `ont_graph`, or an inexact rewrite) | `engine`/`timeout` `ValueError` unless OWL-Direct; `timeout` defaults `None` here, `120.0` in `infer` |
| `StarQuery` (`sparql/star_query.py`) | all of the above, bound at construction, per-run overrides (`_OVERRIDABLE`) | forwards to `graph.query` | via query | the only bound-options object with `timeout` sentinel `_TIMEOUT_NOT_BOUND` |
| `StarLayerGraph.infer` (`graph/core.py` 216 -> `entailment/infer.py`) | E, `mode`, `target_graph`, G, T, L, I, O (no R) | `_with_imports` + `_with_ontology` build a combined graph; `_delta_for`; `_check_delta` raises on inconsistency; in-place extends the graph | **no** (always recomputes, never reads or fills the cache) | one regime only for OWL-Direct (combinations rejected here, allowed in SHACL); `timeout` default `120.0` with a check that rejects any other value for non-Direct regimes |
| `entailed_store_view` (`entailment/cache.py`) | regimes (set), G, T, O, R | key = (view key, regime set, engine if Direct, ontology identity); build via `build_entailed_copy`; inconsistency texts kept in the entry | the cache itself | `_report_inconsistent` private flag: SHACL keeps OWL-RL error nodes as data |
| SHACL `entailed_view`/`resolve_data_view` (`shacl/engine/entailment.py`) | E (set, plus `sh:entailment` of the shapes), O, G, T, R | normalises regimes, `_check_run_options` (duplicates query's checks), `entailed_store_view(..., _report_inconsistent=not Direct)` | yes, shared with query | RDF/RDFS are a copy here, never the rewrite; imports are resolved earlier (below) and handed in as `ont_graph` triples |
| `validate`/`validate_each`/`apply_rules`/`evaluate`/`target_nodes` (`shacl/validator.py`, `_adapter.py`, `engine/api.py`) | E O G T R L I, plus many validate-only options | `resolve_inputs` (imports) then `resolve_data_view` | yes | `_adapter.VALIDATE_OPTIONS` is a closed set that repeats the names; `engine/api.py` has its own `_owl_direct_options` |
| `StarShaclProcessor` (`validator.py` ~584) | E O G T R L I bound; per-call override; `_entailment_options` | forwards to the functions above | yes | call-level `entailment=` REPLACES the bound one (not merged); `imports_loader=None` on a call drops the bound loader |
| `StarShaclProcessor.select_widgets` (`validator.py` 1240) | E (and the bound O, G, T, R) | `resolve_data_view` only when `focus_node`/`value_node` is given; then `ui.widget_selection.select_widgets` | yes | takes the processor's imports only through `widget_selection` (`resolve_imports` on shapes and scoring graph, `with_data_imports` for the data) |
| `StarForm` (`shacl/form.py`) / `search.py` / `save.py` | none of its own | takes data and `inferred_graph` as given | no | inference is the caller's: no regime option exists; correct as it is (see section h) |
| `derive_shape` (`shacl/derive.py`) | L, I | `with_data_imports` (check only) | no | calls `validate(..., ignore_imports=True)` internally |
| `shape_types` (`shacl/shape_types.py` 75, 84) | internal | `combined.infer(RDFS, mode="delta", ignore_imports=True)` and `apply_rules(..., ignore_imports=True)` | no | internal use: skips every kind, which the new contract must keep working |
| `StarRuleSet.infer/query/materialize/plan` (`sparql/_srl_ast.py` 690-900) | E, L, I (bound or per call, `_BOUND` sentinel); `schema=` | `flatten_dataset`, then `graph.infer(entailment=..., mode="full")`, then `srl_eval._srl_infer` with `_with_imports_resolved` | **no** | no O, G, T, R; a regime means a new full copy on every call; data graph's `owl:imports` are read only through that `infer` and with the graph's loader (check) |
| `srl_eval` kept result (`srl_eval.py` ~1373, `refresh`) | E, L, I | the same `base.infer(...)` at each `refresh()` | no | write-count watch of its own |
| `starontology.local_loader` | n/a | maps an IRI to a bundled shapes entry | n/a | a loader that returns graphs; knows only shapes entries |
| `manchester.validate_manchester_tree`, `sqe.validate_tree` | internal fixed `entailment=RDFS`, `ont_graph=` bundled | `validate_bounded` | yes (through SHACL) | `sqe.validate_tree` turns `sqe:UnresolvedImportsShape` (SRL `IMPORTS` not resolved) into a tolerated warning, contrary to all-or-nothing |
| `expr_validation` (`sparql/expr_validation.py`) | none | its own native RDFS closure (`rdfs_schema`, `rdfs_entailed_copy`) | no | a private closure; not a regime option (see h) |

### Imports: the contract of each kind

| Kind | Where declared | Resolved by | Loader gets / returns | On failure |
|---|---|---|---|---|
| Data / base graph `owl:imports` | triples of the graph | `graph_imports` -> `resolve_or_raise` (`graph/imports.py`), result kept per store (`ImportsCache`, 4 entries, write-count stamp) | `loader(iri: NamedNode) -> graph \| None`; `None`, or a graph without the IRI as subject, is unresolved | `ExecutionError` kind `"import"`, `.unresolved` sorted IRIs; loader exceptions wrapped with `__cause__` |
| `ont_graph=` imports | the ontology graph's own `owl:imports` | SHACL: `resolve_inputs` -> `resolve_imports(ont, ...)`; query/infer: **the ontology's imports are not resolved** (only `_ontology_triples` is read; an `owl:imports` in `ont_graph` is ignored) (check) | as above | as above (SHACL only) |
| Shapes graph `owl:imports` | shapes graph | `shacl/engine/imports.py::resolve_imports`, same `resolve_or_raise`, with `view=engine_view`; a non-IRI object is `ShapeError`; the shapes' import closure becomes part of the shapes | as above | as above |
| `sh:entailment` rule-set IRIs, `sh:includesRuleSet` | in the shapes graph | **not a fetch at all**: `rules.entailment_selection` and `_closure` read nodes already in the graph; a rule set in another file arrives only via the shapes graph's `owl:imports` | n/a | an IRI that is neither regime nor `sh:RuleSet` is `ExecutionError` kind `"unsupported"` |
| SRL `IMPORTS` | rule set text | `srl._resolve_imports`, at construction when a loader is bound, else per call (`_with_imports_resolved`) | `loader(iri: str) -> str \| StarRuleSet \| None` (str is parsed with `base=iri`) | `ExecutionError` kind `"import"` with `.unresolved`; invalid text is `FormatError` kind `"srl"` |
| Built-in ontologies (`starontology`, `sh:`) | registry | `is_builtin_import`: satisfied, never given to a loader | none | none |
| `owl:versionIRI` aliases | graph | `_satisfied` | none | none |

Differences that matter: (1) two loader signatures; (2) SRL does not read the data graph's imports, except by accident through `infer()` when a regime is set;
(3) `ont_graph` imports are resolved by SHACL and not by `query`/`infer`; (4) `ignore_imports` is a graph property plus a per-call
override (`None` = the graph's own) on graphs and SHACL, but a plain `bool` default `False` on `StarRuleSet` and on its own constructor; (5) `sqe.validate_tree` tolerates unresolved SRL `IMPORTS`.

### The cache today

- Location: `StoreVersion.entailed` (`graph/execution/union.py`), one `EntailmentCache` per store, shared by every wrapper of it.
- Key: `(view key, frozenset(regime IRIs), engine if OWL-Direct else None, ontology identity)`. The view key is `("graph", identifier)` or
  `("dataset", default_union)`. Ontology identity is `("ont", id(StoreVersion), view key)` for a graph, `("ont-triples", fingerprint)` for an iterable.
  The `timeout` is not in the key. Imports are folded into the ontology triples by `query()` (so they are part of the `("ont-triples", ...)` fingerprint).
- Size: `MAX_ENTRIES = 4` per store, least recently used dropped.
- Write detection: `StoreVersion.stamp()` taken before the reasoner runs; an entry stores the data stamp and the ontology graph's stamp; a mismatch
  rebuilds. A write on a raw `pyoxigraph.Store` is invisible unless `union.touch()` (`as_store()` calls it).
- `recompute="onChange"` (default): hit if stamps match, else rebuild and store. `"never"`: hit regardless of stamps (stale data included); rebuild
  only on a miss. `"always"`: rebuild now, **remove** any kept entry, keep nothing, so the copy lives for one call.
  `clear_entailment_cache()` (`core.py` 901): drops every entry of the store, all regimes, returns the graph.
- Inconsistency: the entry keeps the reasoner's texts; a raising caller raises them again from the kept copy.
- Cost: a copy holds the whole store (every graph) plus the entailed triples, in memory; four of them is up to four times the graph. OWL-Direct costs
  seconds per build (HermiT/rustdl; default timeout 120 s), RDFS/OWL-RL far less. A bound graph asked many questions: with `onChange` the first
  OWL question builds and later ones reuse until a write; a single write invalidates the copy, so an editing session that alternates writes and reads pays a
  full rebuild each time (for OWL-Direct, seconds each).

## (c) Proposed common code path

New private module `starlayer/graph/entailment/closure.py` (the only place that knows engine/timeout validation, the `refresh` rule, import folding and
ontology folding). Everything else becomes a thin adapter.

```python
@dataclass(frozen=True)                      # private; never in a public signature
class EntailmentOptions:
    entailment: frozenset[str]               # normalised regime IRIs ( empty = none )
    ont_graph: Any = None
    engine: str = "hermit"
    timeout: float | None = None             # None -> infer.DEFAULT_TIMEOUT for OWL-Direct only
    refresh: bool = True                     # False = pin the kept copy (section d)
    imports_loader: Callable | None = None
    ignore_imports: bool | None = None       # None = the graph's own

def normalise(entailment, *, engine, timeout, **rest) -> EntailmentOptions   # the ONE validation (ValueError texts, "unsupported")
def inputs(graph, opts, *, kinds=("graph",)) -> Closure                      # resolve ALL imports (graph, ont_graph, shapes if given) or raise
def closed_view(graph, opts, *, report_inconsistent=False) -> view          # the shared kept copy (wraps entailed_store_view)
def closed_graph(graph, opts, *, mode, target_graph=None) -> graph          # what infer() returns, built from closed_view's delta
```

What each entry point calls:

| Entry point | Calls | Notes |
|---|---|---|
| `StarLayerGraph.query` | `normalise`, then the rewrite fast path if `rewrite_is_exact`, else `closed_view(...).query(...)` | rewrite stays private to `sparql/sqe/entailment.py`; `inputs` still runs first, so a graph with unresolved imports fails identically with or without the fast path (today: `copy_needed` is decided after `resolved_imports`, equal) |
| `StarQuery` | forwards the seven options to `query()` | unchanged apart from names |
| SHACL (`engine/api.py`, `_adapter.py`) | `normalise`, `inputs(kinds=("graph",))` for data, ont, shapes; `closed_view(..., report_inconsistent=not Direct)` | `resolve_data_view` and `entailed_view` shrink to a union with `sh:entailment`; `_check_run_options` and `_owl_direct_options` are deleted |
| `StarRuleSet.infer/query/materialize` | `closed_view(graph, opts)` (read-only view) then `_srl_infer` on it | the first big win: no full copy per call, kept copy shared with query and SHACL; `inputs(kinds=("graph","rules"))` resolves data imports and `IMPORTS` together |
| `StarLayerGraph.infer` | `closed_graph(...)`: `mode="full"` copies view triples into the target; `"delta"` = view minus data; `"in-place"` computes delta and `g.extend` (does not use the kept copy: it writes, and the write moves the stamp) | stays public and keeps its `mode`/`target_graph` |
| `select_widgets`, `derive_shape` | `closed_view` via the processor options (derive: `inputs` only) | no behaviour change |

Is one path feasible? Yes for everything except the three special cases: (1) the **RDF/RDFS rewrite** returns no copy and never builds a closure; it is
chosen inside `query()` after `normalise`/`inputs` and falls back to `closed_view`; (2) **`infer()`** returns a graph, so it wraps `closed_view`'s output
(full) or its delta; (3) **in-place** cannot share the read-only copy. One genuine semantic wrinkle: SHACL accepts a *set* of regimes including OWL-Direct
(`_delta_for` combination) while `infer()` and `query()` take one; the common path accepts a set everywhere and `infer`/`query` simply keep
accepting what they accept now (a set with OWL-Direct plus another regime is allowed by the common path; whether to open it on `infer()` is question 5 in (h)).

## (d) Proposed caching surface

What is actually needed: (1) normal use, no thinking; (2) "do not rebuild, I know the data did not change (or I accept it)", for a large OWL-Direct
closure where a build costs seconds; (3) "drop it, memory is tight or I changed the data behind the library's back". `"always"` is (3) followed by a
call, and is the only way today to avoid keeping a copy at all, which a one-shot caller might want for memory.

**Option A: keep the string, drop nothing.** Simplest to ship, nothing breaks. Rejected: three values for two needs, and `"always"` quietly differs
from `clear_entailment_cache()` (it pops only its own key; the clear method drops all of the store's entries).

**Option B (recommended): one boolean to pin, the existing method to discard.**
- `refresh: bool = True` on every entailment-applying call. `True`: rebuild after a write (today's `"onChange"`). `False`: "no refresh": use the kept copy
  whatever the stamps say, build one if none (today's `"never"`). One boolean, one meaning.
- `graph.clear_entailment_cache()` discards (unchanged; returns the graph; I would add an optional `entailment=` argument to drop one regime's entries only, see h).
- `"always"` is removed. A one-shot caller who wants no copy kept uses the new keyword below, or calls `clear_entailment_cache()` after the call.
- A second boolean `keep` is not recommended: the memory case is served by `clear_entailment_cache()` after the call (see (h) question 2).

**Option C: boolean pair `refresh` and `keep`** (`keep=False` = today's `"always"` without the "drop what was kept" side effect). Most expressive, two flags to
document and three combinations meaningful (`refresh=False, keep=False` is contradictory and would have to raise). Not recommended.

**Bound-graph usage.** With B, a bound graph asked many questions (a `StarQuery`, a `StarShaclProcessor`, a `StarRuleSet(graph=...)`) pays one build and then reads;
a write to the graph invalidates (default). An editing workbench that writes between reads should either accept the rebuild (RDFS/OWL-RL: milliseconds
to a second) or set `refresh=False` plus an explicit `clear_entailment_cache()` at moments it chooses (OWL-Direct). Memory: document in one place that a kept copy is a whole-store
copy, at most four per store; the 4-entry bound stays, and I recommend it become a module constant users can read, not a parameter.

Rename note: `refresh` is also the name of `srl_eval`'s kept-result method (`refresh()`); both mean "make it again now", so the reuse is deliberate, but the
parameter default `True` there means "recompute when stale", while the method always recomputes. If that is confusing, `pin: bool = False`
(`pin=True` = no refresh) is the alternative; I recommend `refresh=False`. Decision in (h) question 1.

## (e) Proposed imports contract

**All or nothing.** A call that applies a regime, runs rules or validates first collects every import of every kind it will read: data graph `owl:imports`, `ont_graph` and its
imports, shapes graph `owl:imports` (which carry SHACL rule sets), SRL `IMPORTS`. Each is resolved or the call raises before any reasoning or evaluation starts.
`ignore_imports=True` skips ALL kinds in that call (graph, ontology, shapes, rules): nothing loaded, nothing checked. `ignore_imports=False` forces resolution even for a graph
whose own flag is set; `None` = the object's own setting. Built-in ontologies and `owl:versionIRI` aliases stay satisfied without a loader (unchanged).

**One loader signature.**

```python
imports_loader(iri: NamedNode, *, kind: str) -> graph | str | StarRuleSet | None
# kind == "graph": data, ontology and shapes imports. Return a StarLayerGraph/StarLayerDataset (or any object with triples(pattern)) that has iri as a subject, else None.
# kind == "rules": SRL IMPORTS. Return rule-set text (parsed with base=iri), a StarRuleSet, or None.
```

How the loader tells a rule-set request from a graph request: **by the importing context, passed as `kind`**, never by guessing from the return type. It is explicit, a loader
written for one kind simply returns `None` for the other (which is an unresolved import, the right error), and the library can check the return
(a `str` for `"graph"` is a `TypeError` naming the loader, not a silent parse). A loader that does not want to know the kind writes
`def loader(iri, **_)`. Rejected: return-type dispatch (a `str` could be Turtle or SRL text; ambiguity decided by parsing is a surprise); two separate parameters (`graph_loader`, `rules_loader`; the
user said all-or-nothing and one loader, and two parameters need two `ignore_*`). The loader receives an `iri` that is a `NamedNode` in both
cases (SRL's string is dropped; `iri.value` is the text). Backward compatibility is not kept (no aliases): a one-argument loader fails with
`TypeError` at the first call and the error is wrapped into the import error with `__cause__`, whose message says "the loader must accept kind=".

**Binding.** The loader and flag are properties of: `StarLayerGraph`/`StarLayerDataset` (as today), `StarShaclProcessor`, `StarRuleSet`, `StarQuery`. Precedence, highest first: the call's
keyword; the object's binding (processor/rule set/query); the graph's own setting (per graph read: data, shapes, ontology each use their own). The `_BOUND` sentinel pattern of
`StarRuleSet` and the "`imports_loader=None` on a call drops the bound loader" rule of the processor are unified on the sentinel: omitted = bound value, `None` = no loader.

**Errors.** `ExecutionError` kind `"import"`, `.unresolved` = every unresolved IRI of the call (one error listing all kinds, sorted by IRI, each `NamedNode`), message names the kind of each
("owl:imports of the data graph", "IMPORTS of the rule set"). Today SRL raises on the first loader failure and gathers the unresolved ones last; the unified resolver gathers
unresolved IRIs across kinds and raises once, except that a loader that *raises* is wrapped immediately (as now). Malformed objects stay kind-specific
(`FormatError` kind `"owl"` for graphs, `ShapeError` for shapes, `FormatError` kind `"srl"` for rule-set text). `sqe.validate_tree`'s tolerance of unresolved `IMPORTS` is the only exception and is a
*report* (advice during editing), not an application of a regime; it stays, and is documented as such.

**Examples.**

```python
def loader(iri, *, kind):
    path = LOCAL.get(iri.value)
    if path is None:
        return None
    return path.read_text() if kind == "rules" else StarLayerGraph().parse(path)

g = StarLayerGraph(imports_loader=loader)                     # data imports (kind="graph")
g.query(q, entailment=RDFS)                                    # data + ontology imports resolved first
StarShaclProcessor(shacl_graph=shapes, ont_graph=ont, imports_loader=loader).validate(data)   # shapes + ontology + data imports
StarRuleSet(text, imports_loader=loader).infer(g, entailment=RDFS)   # IMPORTS (rules) AND g's owl:imports (graph), one pass
rs.infer(g, ignore_imports=True)                               # skips both: no loader called, nothing checked
```

SHACL rule sets travel inside the shapes graph (`sh:includesRuleSet` and `sh:entailment` rule-set IRIs read nodes already present), so they are covered by the shapes graph's
`owl:imports` with `kind="graph"`; the loader never sees a `"rules"` request from SHACL. The starontology registry becomes `local_loader(iri, *, kind="graph")`, returning `None` for
`kind="rules"`.

## (f) Breaking changes (no aliases)

1. `recompute=` removed from `query`, `StarQuery`, `validate`, `validate_each`, `apply_rules`, `evaluate`, `target_nodes`, `StarShaclProcessor` (constructor and calls),
   `entailed_store_view`, `entailed_view`, `resolve_data_view`, `_adapter.VALIDATE_OPTIONS`, `StarQuery.to_json`. Replaced by `refresh: bool = True`. `"always"` has no
   replacement keyword (use `clear_entailment_cache()`). `cache.RECOMPUTE` deleted.
2. `imports_loader` signature gains the keyword `kind`; every existing loader in guides, tests and `starontology.local_loader` changes. SRL loaders receive a `NamedNode` instead of `str`.
3. `StarRuleSet.infer/query/materialize/plan` and constructor gain `ont_graph`, `engine`, `timeout`, `refresh`; `ignore_imports` becomes tri-state (`None` default) and its default
   `False` in the constructor changes to `None`.
4. Behaviour change: SRL resolves the data graph's `owl:imports` always (not only when a regime is set) and uses the rule set's loader for them. A rule set run on a graph with an
   unresolvable `owl:imports` and no loader now raises unless `ignore_imports=True`. This is the all-or-nothing rule applied; flagged as the largest behaviour change.
5. `query()` and `infer()` now resolve `ont_graph`'s own `owl:imports` (today ignored). Same reasoning.
6. `infer()` gains `refresh`. `infer(..., timeout=)` default changes from `120.0` to `None` (meaning the default for OWL-Direct) so that the sentinel check "timeout only for OWL-Direct" is the same as in query.
7. `clear_entailment_cache()` optionally takes `entailment=` (additive, not breaking).
8. `tests/repo/test_loader_names.py` style guard: add one that `recompute` is left nowhere in the package, tests, tools, guides.
9. `CLAUDE.md` rule in `sparql/CLAUDE.md` ("SRL `IMPORTS` and the graph's `owl:imports` are separate (2026-11-26)") is reversed and must be rewritten; `graph/CLAUDE.md` imports lines 11-12 and `shacl/CLAUDE.md` line 22 updated.

**Guides and docs to change** (`docs/guides`, by grep of the four names):
- `recompute`: `03.03-preparing-extending-and-checking-queries`, `03.04-sparql-entailment`, `05.01-validating-with-shacl-1.2`, `05.04-starlayer-shacl-engine`, `05.11-shacl-shape-scoped-subgraph-extraction`, plus `README.md`, `STATUS.md`.
- `imports_loader`: `02.05-combining-and-comparing-graphs`, `02.06-inferencing-using-rdf-rdfs-and-owl-2-rl`, `03.04-sparql-entailment`, `04.02-srl-how-a-rule-set-runs`, `05.01`, `05.04`, `STATUS.md`.
- `ignore_imports`: `02.05`, `03.04`, `04.02`, `05.01`, `05.04`, `05.10-shacl-profiling`, `STATUS.md`.
- `ont_graph`: `02.06`, `02.08-owl-2-manchester-syntax`, `03.04`, `05.01`, `05.04`, `STATUS.md`.
- `clear_entailment_cache`: `03.04`.
- Others: `docs/design/future_enhancements.md`, `docs/design/shacl/shacl12-gap-matrix.md`, `docs/generated/api-*.generated.md` (regenerate), notebook link checks (`scripts/check_notebook_links.py`; skill review-notebook-links). Guide edits go through staging (`docs/guides-staging`, `scripts/guide_staging.py`); no guide is edited by the stages below except as the user approves per batch.
- Tests that mention `recompute`: `sparql/unit/test_star_query.py`, `graph/unit/test_entailment*.py`, `graph/unit/test_store_methods.py`, `test_show.py`, `shacl/integration/test_shared_entailment_cache.py`, `test_used_graphs_and_configuration.py`, `test_report_text_provenance.py`, `test_extract_subgraph_values.py`, `test_apply_rules_does_not_validate.py`, `shacl/unit/test_derive_shape.py`. Tests that use loaders: the list under `tests/graph/unit/test_*import*`, `tests/sparql/unit/test_srl_imports.py`, `test_star_rule_set.py`, `tests/shacl/integration/test_*imports*`, `tests/starontology/unit/test_starontology.py`, `tests/shacl/w3c_shacl12/test_w3c_validate.py`.

## (g) Staged implementation plan

Each stage ends green on its targeted tests; the full suite only on the user's word.

1. **Characterise and add `closure.py` with `EntailmentOptions`, `normalise`, no caller changed.**
   Tests: new `tests/graph/unit/test_entailment_options.py` (every ValueError/ExecutionError text that `query`, `infer`, SHACL give today is given by `normalise`); also
   pin the "check" claims: SRL with `entailment=None` ignores data `owl:imports`; SRL with a regime reads them with the graph's loader; `query`/`infer` ignore `ont_graph`'s imports; `"always"` pops only its key.
   Run: that file, `tests/graph/unit/test_entailment.py`, `test_entailment_query.py`.
2. **Route `query`, `StarQuery`, SHACL through `normalise`/`closed_view`; replace `recompute` by `refresh`.** Delete `_check_run_options`, `_owl_direct_options`, `RECOMPUTE`; one `refresh` rule in `cache.py`.
   Tests: `tests/graph/unit/test_entailment_query.py`, `test_entailment_query_copy_fallback.py`, `test_entailment_ont_graph.py`, `test_entailment_inconsistent.py`, `tests/sparql/unit/test_star_query.py`, `tests/shacl/integration/test_shared_entailment_cache.py`, `test_used_graphs_and_configuration.py`, `tests/shacl/unit/test_processor_option_defaults.py`, `tests/repo/test_loader_names.py` (+ new guard for `recompute`).
3. **Imports: one resolver and the `kind` loader.** `graph/imports.py::resolve_or_raise` takes the loader with `kind`; `shacl/engine/imports.py` and `srl._resolve_imports` become adapters; `inputs()` gathers all kinds and raises once; `query`/`infer` resolve `ont_graph` imports; `local_loader` takes `kind`.
   Tests: `tests/graph/unit/test_resolve_imports.py`, `test_import_resolution.py`, `test_import_resolution_reasoning.py`, `test_graph_imports_setting.py`, `tests/sparql/unit/test_srl_imports.py`, `tests/shacl/integration/test_shapes_graph_imports.py`, `test_graph_imports_setting_shacl.py`, `test_shacl_vocabulary_import.py`, `tests/starontology/unit/test_starontology.py`; new `tests/graph/unit/test_imports_all_or_nothing.py` (one call, three kinds, one error listing all, `ignore_imports=True` skips all).
4. **`StarRuleSet` and `infer()` onto the common path.** `StarRuleSet` takes the seven options and runs on `closed_view`; `infer()` calls `closed_graph`; data imports resolved by the rule set's loader; `srl_eval` refresh uses the view.
   Tests: `tests/sparql/unit/test_star_rule_set.py`, `test_srl_imports.py`, `test_srl_semantic_checks.py`, `tests/graph/unit/test_entailment.py`, `test_import_resolution_reasoning.py`, `tests/shacl/integration/test_apply_rules_does_not_validate.py`, `tests/shacl/unit/test_shape_types*` (check name). Add a timing check that a second `StarRuleSet.infer` with OWL-RDF-Based does not rebuild (cache entry count).
5. **Cleanup and docs.** Update the three CLAUDE.md files, docstrings, `docs/generated` (regenerate), guides via staging (user approves per batch), `STATUS.md`; add the repo guards.
   Tests: `tests/repo/` guards, `scripts/check_notebook_links.py`, then (on request) the full suite once.

## (h) Risks and open questions (with recommended answers)

1. **Name of the pin flag: `refresh=False`, or `pin=True`?** Recommend `refresh` (default `True`): reads "do not refresh". Alternative `pin` avoids the clash with the `srl_eval` `refresh()` method.
2. **Does `"always"` need a keyword for "keep nothing"?** Recommend no. A one-shot caller uses `clear_entailment_cache()` afterwards. Revisit only if a memory complaint appears.
3. **SRL always reads the data graph's `owl:imports`** (behaviour change, section f.4). Recommend yes: it is the stated all-or-nothing rule, and `ignore_imports=True` is the opt-out. Risk: existing guide code with an unresolved import and no loader (04.x guides) must add `ignore_imports=True` or a loader.
4. **Loader signature `(iri, *, kind)`.** Recommend `kind` as a keyword with values `"graph"` and `"rules"`; a one-argument loader fails loudly. Alternative: pass kind positionally; rejected because loaders written `def f(iri)` are the common case and we want the failure to name the missing keyword.
5. **Should `infer()` and `query()` accept a *set* of regimes (SHACL does)?** Recommend yes on `query()` and `StarRuleSet` (the common path supports it, `entailment=[RDFS, OWL_RL]`), and no new rule on `infer()` until a use is shown; today OWL-Direct combos are SHACL-only.
6. **RDF/RDFS rewrite stays special.** Recommend yes; it is exact, needs no copy, and is query-only. Everything that cannot use it (imports, `ont_graph`, inexact rewrite, SHACL, SRL) takes the copy, as now.
7. **`timeout` default.** `None` in every signature meaning "default 120 s for OWL-Direct"; error for any non-`None` with a non-Direct regime. Recommend yes (removes the `infer` `120.0` special case).
8. **`clear_entailment_cache(entailment=...)`.** Recommend add the optional argument so "discard one regime" is possible without a new keyword; default unchanged.
9. **`sqe.validate_tree` tolerating unresolved `IMPORTS`.** Recommend keep (editor advice, not a regime application) and document it; the alternative (fail) would make a half-typed rule set in the editor non-conforming.
10. **Shared options object publicly?** Recommend plain keywords on every public signature (your preference), the frozen dataclass private. Cost: seven keywords repeated on about ten signatures; mitigated by the single `normalise()` and a `tests/repo` check that every public entailment-applying signature has the same seven names.
11. **A write invalidates the whole copy** (no incremental closure). Not changed by this design; for an editor that writes often with OWL-Direct this stays the dominant cost. Recommend filing it as a separate issue, not part of this work.
12. **Python was not run for this document.** The "(check)" items are read from code; stage 1 turns each into a test before anything changes. If one is wrong, sections (b) and (f.4/f.5) change, not the design.

## Stage 1 findings (2026-12-16)

Python was run this time. Code: `starlayer/graph/entailment/closure.py` (`EntailmentOptions`, `normalise`, nothing calls them yet); tests:
`tests/graph/unit/test_entailment_options.py`. Decisions of the user after this document was written apply: `cache=` (`"auto"`, `"no-refresh"`,
`"drop"`) replaces `refresh=`; one `imports_loader` with an optional `kind` keyword; SRL always reads the data graph's `owl:imports`.

**The four checks, all as the document claimed (no correction to (b) or (f)).**
1. SRL with `entailment=None` ignores the data graph's `owl:imports`: an unresolvable import raises nothing and the graph's loader is never called.
2. SRL with a regime reads them through `graph.infer()` using the GRAPH's loader. The rule set's own loader is not called; with no loader on the
   graph the call raises `ExecutionError` kind `"import"` naming the IRI.
3. `query()` and `infer()` ignore the `owl:imports` of `ont_graph`: an ontology importing an unresolvable IRI raises nothing and the loader is never called.
4. `recompute="always"` removes only its own key: other entries stay (the same copy object), nothing is kept for its own key, and a key that was
   never kept stays absent.

**Findings that shape stage 2 (the document did not say them).**
- The three entry points word the same checks differently (the `engine`/`timeout` messages; `infer` says "omit engine= for owlrl-backed regimes", SHACL
  "OWL-Direct entailment regime (got [...])", `query` shows the raw `entailment` value), so `normalise` takes `caller=` to reproduce each; stage 2 should
  decide whether to unify the wording (a text change, not a behaviour change).
- `infer()` treats its default `120.0` as "timeout unset" and rejects `None` for a non-Direct regime; `query()` and SHACL treat `None` as unset. Section f.6
  (default `None` for `infer`) removes this difference.
- `query()` checks `recompute` only when it takes the closed copy: with the RDF/RDFS rewrite a bad value is not noticed today. `normalise` checks `cache`
  always, so routing `query()` through it makes that bad value an error on the rewrite path too (the only behaviour change in stage 2 of this kind).
- SHACL checks engine, timeout and the cache value only when at least one regime is in effect; `normalise(caller="shacl")` does the same.
- The `cache` error text is the one text that is new: `cache must be one of ['auto', 'drop', 'no-refresh'], got ...`.
- `ENTAILMENT.*` values are `NamedNode`s; `EntailmentOptions.entailment` holds the IRIs as plain text.
