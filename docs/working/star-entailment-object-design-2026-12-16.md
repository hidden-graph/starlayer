# StarEntailment: one settings object that owns the kept closure (design, 2026-12-16)

Design only; no code changed. Builds on stages 1 to 4 of `entailment-and-imports-unification-design-2026-12-16.md` (merged). Read: `graph/entailment/closure.py`, `cache.py`, `graph/imports.py`, `StarLayerGraph.query/infer/clear_entailment_cache` in `graph/core.py`, `sparql/star_query.py`, `shacl/validator.py` (`SLOPT_NAMES`, processor), `tests/repo/test_function_names.py`, the guide notebooks. No tests were run (nothing to run); `shacl/form.py` and `shacl/engine/report.py` were only grepped, not read in full (not verified).

## (a) Summary and recommendation

Replace the seven plain keywords by one public, mutable settings object `StarEntailment`. Every class and function that applies a regime keeps the keyword `entailment=` and loses the other six (`ont_graph`, `engine`, `timeout`, `cache`, `imports_loader`, `ignore_imports`), with no aliases. The object holds the regime set, the ontology graph, the engine, the timeout, the cache mode and the two imports settings, and it OWNS the kept entailed copies: a copy is stored on the object, per graph store, weakly. Objects given the same `StarEntailment` share the closure; `clear()` discards the copies and `close()` discards and retires the object. The store-level cache (`StoreVersion.entailed`) goes away.

Recommendations, in one line each:
1. Name `StarEntailment`, keyword `entailment=`; the first setting, the regimes, is also called `entailment` (renamed from `regimes` 2026-12-16; a frozenset of IRI strings inside, a sorted list in `to_dict()`).
2. `entailment=` ALSO accepts a bare regime or an iterable of regimes as shorthand. It resolves to a per-process, read-only, interned `StarEntailment` per regime set with default settings, so `query()` then `validate()` on one graph still share one copy, and the guides' `entailment=ENTAILMENT.RDFS` keeps working (about 40 cells untouched). Cost: the keyword has two accepted types, a small contradiction of "object only"; the six settings keywords are gone, which is the part the user's reason (simpler inputs, explicit lifetime) depends on. The alternative (object only) turns those cells into `StarEntailment(ENTAILMENT.RDFS)`; I judge that noise, not clarity.
3. A per-call `entailment=` replaces the whole object for that call; no per-field overrides (one exception: the two imports fields fall through when unset, see (e)). `o.copy(timeout=5)` makes a derived object with its own empty cache.
4. Equality by value, unhashable (mutable); sharing is by identity.
5. `StarEntailment` is a context manager (`with StarEntailment(...) as e:` closes on exit).
6. SHACL's `sh:entailment` in a shapes graph never creates or replaces the object: it adds regimes for that run only; the closure for the extended regime set is held by the same object under its own key.
7. Four stages: (1) the class with its own cache, beside the old path; (2) graph `query()`/`infer()`/`StarQuery`; (3) SHACL and `StarRuleSet`; (4) remove the old keywords and the store cache, update tests and 8 notebooks. Stages 2 and 3 may run in parallel.

## (b) The public API

```python
class StarEntailment:
    def __init__(self, entailment=None, *, ont_graph=None, engine="hermit", timeout=None,
                 cache="auto", imports_loader=None, ignore_imports=None): ...
```

`entailment` is one regime (IRI string or `NamedNode`, as `ENTAILMENT.RDFS`), an iterable of them, or `None` (no regime; the object then only carries imports settings and an ontology graph). Names go through `regime_name`, as now.

Attributes (all settable at any time, as the guides say settings can be changed):

| attribute | type | notes |
|---|---|---|
| `entailment` | `frozenset[str]` (set accepts one, an iterable or `None`) | changing it drops the kept copies |
| `ont_graph` | graph, iterable of triples, or `None` | assignment drops the copies; a write to a graph given as `ont_graph` is seen by `cache="auto"` through its write count, as today |
| `engine` | `"hermit"` or `"rustdl"` | drops the copies |
| `timeout` | number or `None` | no effect on kept copies (not in today's key) |
| `cache` | `"auto"`, `"no-refresh"`, `"drop"` | value checked on assignment |
| `imports_loader` | callable or `None` | the one contract of `graph/imports.py`; drops the copies |
| `ignore_imports` | `bool` or `None` | `None` defers to the next level (see (e)); drops the copies |
| `closed` (read-only) | `bool` | true after `close()` |

Validation. Each setter checks only its own value (type, membership). The cross-field rules that `normalise` checks today (engine and timeout only with OWL-Direct, OWL-Direct not combined in `infer()`, at most one regime for `query()`) are checked at construction (as a whole) and again at use, with the same error texts, because assigning field by field makes any order fail somewhere (`engine = "rustdl"` before `regimes = OWL-Direct`).

Methods: `copy(**changes)` (a new object, same settings with changes, EMPTY cache, never shares copies), `clear(graph=None)`, `close()`, `__enter__/__exit__`, `to_dict()`, `to_json(indent=2)`, `__eq__`, `__repr__`. No `__bool__`: an object with no regime is still an object; test `.entailment`.

**Shorthand.** `entailment=ENTAILMENT.RDFS`, `entailment=[A, B]`, `entailment=None` all remain valid on every signature. They go through one private function `StarEntailment.of(value)`: an object is returned as is; `None` means "no regime"; anything else becomes the interned default object for `frozenset(regimes)`. What it costs: every annotation reads `StarEntailment | str | NamedNode | Iterable | None`, but only `of()` ever sees the difference, so the common path in (d) is single. It lets a caller set none of the six settings through a bare regime, so no keyword creeps back. The interned objects are frozen: assignment raises `TypeError("this is the shared default for RDFS; make StarEntailment(...) to change settings")`; `clear()` on them is allowed (it drops the copies for every graph), `close()` is refused. If the user rules "object only", `of()` shrinks to a type check and the interned table disappears; nothing else here changes.

**to_dict() / to_json().** One shape, the regime ALWAYS a list (sorted IRI strings, empty list for none), so a reader never branches on string, list or null. Keys: `entailment`, `ont_graph` (`{"type", "triples"|"quads"}` or `null`, as `StarQuery.to_dict` does now), `engine`, `timeout`, `cache`, `imports_loader` (qualname or `null`), `ignore_imports`. It is a description, not a round trip (a graph or function cannot be written); there is no `from_dict`. `StarQuery.to_dict()` and the processor's replace their separate keys by `"entailment": <this dict>`.

**Equality, hash.** `==` compares the seven settings (graph and loader by identity, regimes as sets), never the kept copies. Because the object is mutable and equal objects do not share copies, `__hash__ = None` (unhashable), documented: nobody should use it as a dict key and expect the copies to follow. Sharing is by identity: one object, one closure.

**Copy semantics.** `copy.copy`, `copy.deepcopy` and `o.copy()` give an object with the same settings and no copies (ont graph and loader shared by reference). Pickling keeps settings and drops copies and the loader (as the graph's pickling drops its loader). A class given an object keeps a REFERENCE, so changing the object later changes the class's behaviour (the point of "mutable"); a class that wants a private one says `entailment=e.copy()`.

**Call versus class-bound object.** A per-call `entailment=` REPLACES the bound object for that call; it is not merged; `entailment=None` means no regime for the call, omitted means the bound one. This is today's rule for the regime, made uniform. No per-field overrides because (1) a per-field override of `cache`, `ont_graph` or `engine` changes which copy is meant, so it would need its own copy and the object would no longer be the owner; (2) the six keywords would return through the side door; (3) `e.copy(timeout=5)` says it plainly.

## (c) Cache ownership

**Shape.** `StarEntailment._kept: WeakKeyDictionary[StoreVersion, OrderedDict[key, _Entry]]` plus one `RLock`. `StoreVersion` is already one object per store held by every wrapper (`execution/union.py`, `__weakref__` in its slots), so when the last wrapper of a store goes, that store's entries vanish. `_Entry` is today's (`copy`, `errors`, `stamp`, `ont_stamp`, `ont_hold`). The key per store is `(view_key, effective_regimes, ont_identity)`; engine, loader and ignore are not in it because a change to them clears the object's copies at once. `effective_regimes` is the object's regimes plus any `sh:entailment` of the shapes graph for that run, so one object can hold the RDFS copy and the RDFS+OWL-RL copy of one store side by side. `MAX_ENTRIES = 4` per (object, store), least recently used out, as now. `ont_identity` is today's `_ont_identity` (a graph by its store and write count, triples by content fingerprint, imported triples by content, so a changed import is a new key).

**Back reference for `graph.clear_entailment_cache()`.** The store loses its cache but keeps one weak set, `StoreVersion.entailments: WeakSet[StarEntailment]`, added to when an object first keeps a copy for the store. `graph.clear_entailment_cache()` calls `e.clear(graph)` for each, so it still means "free this graph's copies, whoever owns them" (interned defaults included).

**Invalidation** is unchanged: the store write count (`StoreVersion.stamp()`, taken before the reasoner runs) and the ontology graph's. A raw `pyoxigraph.Store` write still needs `union.touch()`.

**Modes, with the object as owner.**
- `"auto"` (default): a kept copy is used while the write counts match; a write to the data or the ontology graph rebuilds it on next use. Copies stay until the object is cleared, closed or collected.
- `"no-refresh"`: use whatever copy the object has, stale or not; build one only when it has none for that key. To refresh, call `e.clear()`.
- `"drop"`: the object keeps nothing: a copy is built for the call and goes with it; a copy kept earlier for that key is removed on use. It is now a property of the object: `StarEntailment(RDFS, cache="drop")` is the "hold no memory" object, for every class bound to it.

**`clear(graph=None)`** drops the copies for that graph (or all) and leaves the object usable. **`close()`** is `clear()` plus `closed = True`; any later use raises `ExecutionError` kind `"closed"` (a new kind for Appendix D); a second `close()` is fine. Dropping the last reference does the same through the weak maps; `close()` is for when the object must go now and others still hold it.

**Shorthand and sharing: weighed.** Today `query(entailment=...)` then `validate(entailment=...)` on one graph reuse one copy because the cache is on the store; with the shorthand that must still work (a rebuild of an OWL-Direct closure is the expensive case). Option 1: keep the store cache for shorthand only: two caches, two code paths, two clear paths; rejected. Option 2: a per-process interned default object per regime set, its copies in its weak-keyed map: one code path (the shorthand is a pre-made object), the same sharing as today, memory freed with the graph. Costs of option 2: the interned table lives for the process (one small object per regime set seen), and `clear()` on one affects every user of that shorthand (matches today's `clear_entailment_cache`). Recommend option 2. The interned key is the regime set only, so `entailment=RDFS` and `entailment=[RDFS]` share.

**Thread safety.** One `RLock` per object guards its map; a build runs under it, so two threads asking for the same copy build once (as per store today). Two objects build independently. Settings assignment takes the lock, and a build records a settings generation and refuses to store its copy if it changed meanwhile. Copies are read-only and may be queried concurrently. Mutating a shared object while others use it is last-write-wins; documented, not locked further.

**Memory.** A copy holds the whole store, as today. New facts: (i) the same graph under two unshared objects holds two copies (the accepted consequence of ownership); (ii) a long-lived object bound to a processor keeps copies for every graph it validated until each graph is collected, up to 4 each; `cache="drop"`, `clear()` and the context manager are the controls; (iii) the object holds its `ont_graph` strongly (it is a setting).

## (d) The common path

`closure.py` stays the one place. `EntailmentOptions` (frozen, seven fields) is replaced by the object; the helpers become:
- `StarEntailment.of(value)`: the only conversion.
- `e.resolve(caller, *, extra_regimes=())` replaces `normalise(...)`: checks the cross-field rules for `caller` ("query", "infer", "shacl", texts unchanged) and returns the effective regime frozenset. Private.
- `e.closed_view(graph, *, extra_regimes=(), _report_inconsistent=False)` replaces `closure.closed_view`: `graph` itself for no regime, else the object's kept copy (build, hit or drop per the mode); the code of `cache.entailed_store_view` moves onto the object's map. `cache.py` keeps `build_entailed_copy`, `_view_key`, `_ont_identity`, `content_fingerprint`, `_share_prefixes` as functions; `EntailmentCache`, `cache_of`, `clear` go.
- `e.ontology(graph)`: the imports plus `ont_graph` merge (today's `ontology_for` and `reasoner_imports`, run before any reasoning).

Public entry points (all take `entailment=` and none of the other six; each starts with `of()`):

| entry point | does |
|---|---|
| `StarLayerGraph.query` | `resolve("query")`; imports; closed view if OWL, or an ontology/import is present, or the rewrite is inexact |
| `infer_module.infer`, `StarLayerGraph.infer` | `resolve("infer")`; imports; reasoner delta; never reads or writes a kept copy |
| `StarQuery(...)`, `.run(**overrides)` | stores the object; `run(entailment=...)` replaces it; calls `graph.query(entailment=e)` |
| `StarShaclProcessor(...)` and `.validate, .validate_each, .apply_rules, .evaluate, .target_nodes, .target_shapes, .extract_subgraph, .select_widgets` | bind or take the object; `resolve("shacl", extra_regimes=shapes' sh:entailment)`; `closed_view` in `shacl/engine/entailment.py` |
| `shacl.validate, validate_each, apply_rules, evaluate, target_nodes, target_shapes, extract_subgraph` | the same, with no bound object |
| `StarRuleSet(...)`, `.infer, .query, .materialize` | stores the object; calls the above |
| `shacl/form.py` | takes the processor's object (to check at stage 3; only grepped here) |

Private (not exported): `resolve`, `closed_view`, `ontology`, `of`, the interned table, `_Entry`.

**The RDF/RDFS rewrite fast path in `query()`** is unchanged in logic: it reads `e.entailment` (the single regime), runs the rewrite when no ontology graph or import is in play and `rewrite_is_exact` holds, and ignores `cache` completely (nothing is kept for a rewrite). When `copy_needed`, it asks the object for the closed view with the ontology from `e.ontology(graph)`.

**`infer()`** returns a new graph (`mode="full"`/`"delta"`) or adds to the graph (`"in-place"`), keeps no copy and does not read the object's cache. In place, the write moves the store's write count, so a copy kept by any object for that store is stale under `"auto"` and untouched under `"no-refresh"`. `mode` and `target_graph` stay as keywords: they are not entailment settings.

## (e) Imports with the object

`imports_loader` and `ignore_imports` live in the object. The contract is unchanged (loader called as `imports_loader(iri[, kind=...])`, all or nothing, `graph/imports.py`). Precedence, highest first: (1) the object given on the CALL; (2) the object bound to the class; (3) the data graph's own `imports_loader`/`ignore_imports` attributes (kept). At each level a `None` field means "not set" and defers down to the next level, one field at a time: a call object with `imports_loader=None` does not discard the class-bound object's loader; it falls through to it, then to the graph's. This is the single exception to "the whole object replaces", recommended for these two fields only because `None` already means "not set" for them today; under strict replacement a call object with no loader would mean "no loader" and break a notebook that sets the loader once on the processor. (Open question 6.)

`ont_graph` interaction: unchanged in meaning. The reasoner reads the data graph's imports, `ont_graph`'s own `owl:imports` (resolved by the same loader and `ignore_imports`), and `ont_graph`'s triples; imported triples are read, never added to the result. They are folded by `e.ontology(graph)` into one cache key (content fingerprint of what was read), so an import whose content changes makes a new copy. `ignore_imports=True` loads and checks nothing, the ontology graph's included.

Not touched: `StarLayerGraph(imports_loader=...)`, its attributes, `resolved_imports(imports_loader=, ignore_imports=)` and `resolve_imports(...)`. They apply no regime. Recommend leaving them (open question 7).

## (f) Breaking changes (no aliases)

Removed keywords `ont_graph`, `engine`, `timeout`, `cache`, `imports_loader`, `ignore_imports`, from every signature in `_applying_signatures()` of `tests/repo/test_function_names.py`:
- `StarLayerGraph.query`, `StarLayerGraph.infer` (via `**kw`), `infer_module.infer` (all six; `mode`, `target_graph` stay).
- `StarQuery(...)` and `StarQuery.run(**overrides)` (`_OVERRIDABLE` loses six names; `entailment` stays and takes the object).
- `StarShaclProcessor(...)` and its methods `validate, validate_each, apply_rules, evaluate, target_nodes, target_shapes, extract_subgraph, select_widgets`; module functions `shacl.validate, validate_each, apply_rules, evaluate, target_nodes, target_shapes, extract_subgraph`; the closed option sets in `_adapter.py` (`VALIDATE_OPTIONS`, `RULES_OPTIONS`), `_SETTINGS_OPTIONS` and `_CONSTRUCTOR_OPTIONS` in `validator.py`.
- `StarRuleSet(...)`, `.infer`, `.query`, `.materialize`.

Guard tests. `STANDARD_ENTAILMENT_OPTIONS` becomes `("entailment",)` and `test_every_entailment_applying_signature_has_the_seven_standard_names` is renamed. New guard: for every callable in `_applying_signatures()` none of the six removed names is accepted (mirror of the `recompute` test). `test_the_cache_option_exists_where_a_kept_copy_is_made` becomes a test that `StarEntailment` has `cache`. `test_infer_and_rule_set_timeout_none_...` moves to the object's constructor default. Other tests that pass the keywords (`test_star_rule_set_entailment_options.py`, `test_imports_all_or_nothing.py`, the cache tests under `tests/graph`, SHACL entailment tests) are rewritten to build the object; not counted here (list them at stage 4 by grepping `ont_graph=\|imports_loader=\|ignore_imports=\|cache=\|engine=\|timeout=`).

SHACL `include_used_configuration`. `SLOPT_NAMES` loses `ignore_imports`, `engine`, `timeout`, `cache`, `imports_loader` as separate entries (they become fields of the object) and keeps `meta_shacl`, `subclass_of_in_shapes_graph`, `meta_shapes_extra`; `entailment` now records the object as ONE settings node whose properties are `slopt:regime` (one per regime IRI), `slopt:ontGraph` (present as `true` when a graph is bound), `slopt:engine`, `slopt:timeout`, `slopt:cache`, `slopt:ignoreImports`, `slopt:importsLoader` (the qualname, replacing `shapesGraphLoader`). The test that checks every `SLOPT_NAMES` entry against a recorded run changes with it. (Needs a look at `shacl/engine/report.py` around lines 95 to 110 at stage 3; not read in full.)

`to_dict()`: `StarQuery.to_dict()` drops six keys and `entailment` becomes the nested dict of (b); the processor's settings view and `StarRuleSet.to_dict()` do the same.

Guide notebooks. Code cells (under `docs/guides`) that use a removed keyword:

| notebook | cells to change |
|---|---|
| 02.05-combining-and-comparing-graphs | 1 (imports_loader, ignore_imports) |
| 02.06-inferencing-using-rdf-rdfs-and-owl-2-rl | 2 (ont_graph, imports_loader) |
| 02.07-owl-2-dl-reasoning | 2 (engine) |
| 02.08-owl-2-manchester-syntax | 2 (ont_graph) |
| 03.04-sparql-entailment | 3 (cache, ont_graph, imports_loader, timeout, engine) |
| 04.02-srl-how-a-rule-set-runs | 3 (imports_loader) |
| 05.04-starlayer-shacl-engine | 1 (imports_loader, ignore_imports) |
| 05.10-shacl-profiling | 1 (ignore_imports) |

That is 8 notebooks, 15 code cells. Notebooks with only `entailment=<bare regime>` (valid under the shorthand): 03.03 (2 cells), 04.03 (1), 05.01 (2), appendix-b2 (4), appendix-d (1), plus the `entailment=` cells inside 02.06, 02.07, 02.08, 03.04. Markdown cells that name the removed keywords were not counted; grep at stage 4. The new object needs its own section, best in 03.04, with pointers from 02.06, 04.02 and 05.04. Guide edits go through staging (`scripts/guide_staging.py`) with the user's approval per batch, and `scripts/check_notebook_links.py` must be rerun.

## (g) Staged plan

1. **The class, beside the old path.** Add `starlayer/graph/entailment/settings.py` (class, `of()`, interning, `resolve`, `closed_view`, per-object map, `StoreVersion.entailments`), export `StarEntailment`; the old keywords still work. New `tests/graph/unit/test_star_entailment.py`: construct, setters and validation, equality, copy, pickle, to_dict/to_json, context manager, the three modes, weak release (collect the graph, copies gone), build-once under threads, interned defaults frozen. Green because nothing else uses it.
2. **Graph and SPARQL.** `StarLayerGraph.query`, `infer`, `infer_module.infer`, `StarQuery`, `StarQuery.run`, `clear_entailment_cache` take only `entailment=`; copies move to the object. `cache.entailed_store_view` stays as a thin shim over the interned object so SHACL (still old) and SPARQL keep sharing. Targeted: `tests/graph` entailment and imports files, `tests/sparql/unit/test_star_query*`.
3. **SHACL and rules.** `StarShaclProcessor`, module functions, `StarRuleSet`, `form.py`, `include_used_configuration`/`SLOPT_NAMES`, the `to_dict`s. Targeted: `tests/shacl` entailment and profile tests, `test_star_rule_set_entailment_options.py`.
4. **Remove the old path.** Delete `EntailmentCache`/`cache_of`/`clear`, the shim, `EntailmentOptions`, `normalise`; rewrite the guard tests and remaining tests per (f); edit the 8 notebooks through staging and add the 03.04 section; Appendix D gets kind `"closed"`; update `graph/CLAUDE.md` and `sparql/CLAUDE.md`. Targeted: `tests/repo/test_function_names.py`, `scripts/check_notebook_links.py`; then one agreed full run (ask the user first).

Order: 1, then 2 and 3 in parallel (different packages; `test_function_names.py` is edited only in stage 4, so they do not collide), then 4. Optional stage 5: a small benchmark that a shared object saves the copy between `query()` and `validate()` (the user's main gain).

## (h) Risks and open questions (each with my recommendation)

1. **Name and keyword.** `StarEntailment` (chosen), keyword `entailment=` (to confirm). Recommend: confirm both.
2. **Shorthand.** Do `entailment=ENTAILMENT.RDFS` and `entailment=[A, B]` stay valid as shorthand for `StarEntailment(...)`? It is a mild departure from "object only" (the keyword has two accepted types) but no settings keyword returns. Recommend: YES, with interned read-only default objects so `query()` and `validate()` still share one copy; the alternative means about 40 guide cells rewritten and two argument forms explained anyway.
3. **Context manager.** Should `with StarEntailment(...) as e:` discard on exit? Recommend: YES; `__exit__` is `close()`; cheap, and it makes the lifetime visible in the guides. A closed object raises `ExecutionError` kind `"closed"`.
4. **`sh:entailment` in a shapes graph.** Should a regime named by the shapes create or replace the object? Recommend: NEITHER; it adds regimes for that run only (`extra_regimes`), the closure goes in the same object under its own key, and the object's `entailment` is never changed by data. A shapes graph must not mutate a user's settings, and this keeps today's "on top of whatever regime the call or the constructor selects".
5. **Equality and hash.** Value equality with `__hash__ = None`. Recommend: yes (sharing is by identity, so hashing by value would mislead). Alternative: identity equality, hashable; simpler, but two identical-looking objects compare unequal.
6. **Imports fields fall through.** `imports_loader=None` / `ignore_imports=None` on a call object defer to the class-bound object and then the graph, field by field: the one exception to "the whole object replaces". Recommend: yes. Alternative: strict replacement, where a call object without a loader means "no loader".
7. **Graph-level import settings and `resolve_imports()`.** They apply no regime; keep their `imports_loader=`/`ignore_imports=` keywords. Recommend: keep, and say in the guides "set it on the graph for everything, on the object for the reasoner"; the graph's attribute stays the lowest-precedence level.
8. **Two objects, two copies.** Equal-valued but distinct objects hold separate closures (double memory for a large OWL-Direct closure). Recommend: accept and document; do not intern user-made objects.
9. **Mutating a shared object under another thread.** Settings changes are last-write-wins and clear the copies. Recommend: accept; do not freeze, since "settings can be changed at any time" is the guides' promise.
10. **`include_used_configuration` shape.** The nested settings node changes the report vocabulary use. Recommend: accept (no aliases wanted; the `slopt:` field names stay). Risk: saved reports compared as text change; regenerate fixtures at stage 3.
11. **Interned defaults live for the process.** Each costs a few hundred bytes and its weak map empties when graphs go. Recommend: accept.
12. **Dataset views.** `default_union` views share one store version but differ in `view_key` (as today), so one object holds at most 4 copies of a store across all its views. Recommend: keep the limit.
