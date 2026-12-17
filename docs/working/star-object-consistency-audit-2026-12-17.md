# Design consistency of StarLayer's user-facing objects (audit, 2026-12-17)

Read-only audit; current names (StarLayerGraph / StarLayerDataset). Paths are under `packages/starlayer/starlayer/` (abbreviated `P/`). Runtime claims marked "(run)" were checked by executing a probe against this worktree's code; the rest by reading. Guide notebooks were scanned by script (code and markdown cells), not executed.

## 1. Matrix

Legend: Y = has it, - = lacks it, "mut" = mutable public attribute, "ro" = read-only.

### 1.1 Constructor, settings, binding

| Object | Constructor (settings = options that shape behaviour) | Settings as attributes | Validated on assignment | Graph binding / per-call override |
|---|---|---|---|---|
| StarLayerGraph `P/graph/core.py:1111` | `store, path, identifier, *, prefixes, backend, endpoint, max_age, pull, imports_loader, ignore_imports`; settings = the two imports ones | `imports_loader`, `ignore_imports` properties with setters (`core.py:236-260`); `prefixes` mut dict; `identifier` ro | loader: TypeError if not callable (run); ignore_imports: `bool(value)` coerces, `"no"` becomes True (run) | is the data; `query(text, ...)` / `infer(entailment=None, *, mode, target_graph)`; `resolved_imports(imports_loader=, ignore_imports=)` takes the two keywords itself (`core.py:262`) |
| StarLayerDataset `core.py:1246` | as graph plus `default_union` | same two; `default_union` ro property (`core.py:1286`) | same | same |
| StarQuery `P/sparql/star_query.py:42` | `text, *, base, initNs, initBindings, entailment, custom_functions, custom_aggregate_functions, graph`; all but `text` are settings or binding | `initNs initBindings entailment graph custom_*` plain mut attributes (`:89-95`); `text`, `base` private (`_text`, `_base`), no property (run: `q.text` AttributeError) | none; `q.entailmnt = 1` silently creates an attribute (run); `entailment="nope"` accepted at construction and assignment (run), fails only in `run()` | `graph=` held by reference; `run(graph=None, **overrides)` (`:135`), overrides allow-list `_OVERRIDABLE` (`:30`), unknown name -> TypeError |
| StarRuleSet `P/sparql/_srl_ast.py:444` | `text, base=None, *, entailment, graph` (`:472`) | `entailment` property (resolves to a `StarEntailment`, `:532`), `text` property read/write with re-parse (`:542-557`), `graph` mut attr, `base` mut attr, `rules data imports prefixes` mut | `entailment` setter calls `resolve()` -> ExecutionError "unsupported" for a bad regime (run, at construction too); `text` setter: TypeError / FormatError, old rules kept; `graph` none | `graph=` by reference; `infer(graph=None, *, entailment, schema)`, `query(goal, graph=None, *, entailment)`, `materialize(graph=None, *, entailment)`, `plan(*, entailment)`; sentinel `_BOUND = object()` (`:438`) |
| StarEntailment `P/graph/entailment/star_entailment.py:89` | `regimes=None, *, ont_graph, engine, timeout, cache, imports_loader, ignore_imports`; all are settings | seven names in `SETTINGS`, mut via `__setattr__` (`:135`), unknown name -> AttributeError, frozen derived/shared defaults -> TypeError | yes, every assignment (`_check_value`); cross-field rules at construction and in `view()`; assignment clears kept copies except `timeout` | no graph; `view(graph)` |
| StarShaclProcessor `P/shacl/validator.py:535` | `shacl_graph, *, data_graph, scoring_graph, implemented, entailment, allow_warnings, allow_infos, meta_shacl, meta_shapes_extra, max_iterations, max_triples, subclass_of_in_shapes_graph` (`:582`) | the options are plain mut attributes; `entailment`, `shacl_graph`, `data_graph`, `scoring_graph` are properties with setters (`:673`) | `entailment` yes (resolve); `shacl_graph` yes (re-checked, rolled back on failure); the options NO: `p.max_iterations = -5`, `p.allow_warnings = "x"`, typo attribute all accepted (run). At construction only `max_iterations`/`max_triples` are checked (`_adapter.py:127,137`); `allow_warnings="x"` constructs (run) | `data_graph=` property (getter returns the normalised graph); every method takes `data_graph=` per call; `entailment=_UNSET` per call (`validator.py:475`) replaces the object as a whole |
| StarForm `P/shacl/form.py:1296` | made by `processor.build_form(...)` only (`_Setup`) | template facts ro properties (`role`, `languages`, `label_preference`, ...); `data` mut; `refresh()` rebuilds | n/a (no settings to assign) | `load_data(focus_node, *, data_graph=None, ...)`; `write_graph` ro property |
| StarFormData `form.py:1208` | frozen dataclass, made by `load_data` | ro | n/a | - |
| StarFormDataField `form.py:1069` | mutable dataclass, made by `load_data` | `values` mut through `add_value` etc. | `ValueError` for a field that cannot be edited | - |
| Materialization `P/sparql/srl_eval.py:1364` | `(ruleset, base_graph, *, entailment=None)`; direct call ignores the rule set's bound `entailment` (`None` = no regime), `materialize()` passes it explicitly | `ruleset` public mut; graph kept as `_source`, settings as `_settings`, neither public | n/a | `refresh()`, `close()`; a closed one raises ValueError (matches the ladder) |
| Result / Row / ValidationReport / ReportResult / WidgetField | results, not configured | Result: `raw`, `type`, `vars`, `askAnswer` public mut; ValidationReport and ReportResult frozen dataclasses; WidgetField mutable dataclass | - | - |

### 1.2 Run verb and `entailment=`

| Object | Verb and signature | `entailment=` accepts | Per-call default marker |
|---|---|---|---|
| StarLayerGraph | `query(text, initNs, initBindings, base, *, entailment=None, custom_functions, custom_aggregate_functions)` (`core.py:823`); `infer(entailment=None, *, mode, target_graph)` (`:216`) | object or shorthand; **`None` in `query` = no regime, `None` in `infer` = RDFS** (`core.py:221`) | `None` |
| StarQuery | `run(graph=None, **overrides)` | object or shorthand, stored as given (not resolved) | key absent from `**overrides` |
| StarRuleSet | `infer`, `query`, `materialize`, `plan` | object or shorthand; `None` = switch off for the call | `_BOUND = object()` (signature shows `<object object at 0x...>`) |
| StarShaclProcessor | `validate, validate_each, apply_rules, evaluate, target_nodes, target_shapes, extract_subgraph, select_widgets, close_shape`; `build_form`, `explain_widgets`, `candidate_values`, `check_value` take none | object or shorthand; `None` = no regime and no setting | `_UNSET` (repr `<not set>`) |
| StarEntailment | `view(graph)`, `clear(graph)` | - | - |
| StarForm | `load_data`, `search`, `changes`, `save`, `refresh` | none | - |
| Materialization | `query(goal)`, `refresh()`, `close()`, `stale`, `inferred` | fixed at construction | - |

### 1.3 Serialisation and value semantics

| Object | to_dict / to_json (indent default) | to_table / to_csv | mechanism | `__repr__` | `__eq__` / hash | copy | pickle |
|---|---|---|---|---|---|---|---|
| StarLayerGraph / Dataset | - / - | - | - (`serialize()`) | `<StarLayerGraph DEFAULT (0 triples)>` (`core.py:1234`) | identity / hashable (`core.py:1079-1082`) | `copy()` + `copy.copy` + deepcopy; loader and flag kept | Y, drops the loader, keeps the flag; path-backed refused with TypeError |
| StarQuery | Y / Y (2) | - | `@showable` | default (`<...StarQuery object at 0x...>`, run) | identity / hashable (run) | `copy.copy` works (shallow); no `copy()` | Y (run) |
| StarRuleSet | Y / Y (2) | - (`RulePlan` has them) | `@showable` + dataclass | dataclass repr of the whole tree (long, run) | value / unhashable (run) | `_copy` private; `copy.copy` is shallow (shares `rules` list) | Y (run) |
| StarEntailment | Y / Y (2) | - | `Showable` mixin | `StarEntailment(regimes=[...], ...)` | value (graph and loader by identity) / unhashable (`:293`) | `copy(**changes)` | Y, settings only |
| StarShaclProcessor | Y / Y (2) | - | `@showable` | default (run) | identity / hashable (run) | `copy.copy` shallow only | **PicklingError** (run: local function in `_refs_check`) |
| StarForm | Y / Y (2), own code (`form.py:1613,1637`) | - | hand-written | default | identity | - | not checked |
| StarFormData | Y / Y (2), own code (`:1227,1251`) | - | hand-written | dataclass | value (frozen dataclass) | - | not checked |
| StarFormDataField | Y / Y (2) | - | `@showable` | dataclass | dataclass (value, mutable, so unhashable) | - | not checked |
| Result | Y / Y (2) (`result.py:270,288`) | Y / Y (`:310`) | hand-written | `<Result SELECT>` | identity | - | not checked |
| Row | Y / Y (**`indent, typed, prefixes`**, `result.py:89`) | - | hand-written | tuple repr | tuple value | - | tuple |
| ValidationReport | Y / Y (2) (`results.py:128,144`) | Y / Y | hand-written | dataclass (graph hidden) | frozen dataclass value | - | not checked |
| ReportResult / ReportDiff | Y / Y (2) | ReportDiff only | hand-written | dataclass | value | - | - |
| Materialization | **- / -** (run) | - | none | default | identity | - | - |
| WidgetField | Y / Y (2) | - (`WidgetSelection` has) | `@showable` | readable multi-line `__repr__` (`widget_selection.py:153`) | dataclass value | - | - |

`Showable` mixin (`P/graph/show.py`) is a base class of only `StarEntailment`, `TypeReason`, `TypesExplanation`. `@showable` (decorator) is on `StarQuery`, `StarRuleSet`, `StarShaclProcessor`, `StarFormDataField`, `WidgetField` and others. `Result`, `Row`, `ValidationReport`, `ReportResult`, `ReportDiff`, `StarForm`, `StarFormData` each re-implement the two methods by hand. No test mentions `Showable` or `showable` (grep over `packages/starlayer/tests`), and none pins the `to_json` signature.

### 1.4 `to_json` keys (run for the first four)

| Object | Top-level keys | Nested objects |
|---|---|---|
| StarEntailment | `regimes, ont_graph, engine, timeout, cache, imports_loader, ignore_imports` | `ont_graph` = `{"type", "triples"|"quads"}`; loader by `__qualname__` |
| StarQuery | `text, base, initNs, initBindings, entailment, custom_functions, custom_aggregate_functions, graph` | `entailment`: dict when an object is bound, **list of IRIs** when a shorthand is bound (`star_query.py:122-129`); `graph` = `{"type","triples"}` |
| StarRuleSet | `imports, rules, data, entailment, graph` (no `base`) | `entailment` always a dict (`_srl_ast.py:587`); `graph` as StarQuery |
| StarShaclProcessor | `graphs {shacl_graph, data_graph, scoring_graph}, entailment, implemented, allow_warnings, allow_infos, meta_shacl, max_iterations, max_triples, subclass_of_in_shapes_graph, meta_shapes_extra` | `entailment` always a dict; **graphs shown as bare integers** (triple counts, `validator.py:656`); `meta_shapes_extra` a count; `max_triples` can be the string `"no cap"` |
| Result, ValidationReport, ReportResult, ReportDiff | content, not settings | consistent among themselves: `prefixes, typed` options, `indent=2` |

### 1.5 Errors raised for bad settings

| Object | Bad value | Raised |
|---|---|---|
| StarEntailment | engine/cache not allowed; engine or timeout with a non-OWL-Direct regime | ValueError |
|  | timeout, loader, ignore_imports of the wrong type | TypeError |
|  | unknown regime | ExecutionError kind "unsupported" |
|  | unknown setting name | AttributeError |
| StarQuery | bad text | FormatError (run) |
|  | bad `entailment` | ExecutionError "unsupported", at `run()` only |
|  | unknown override name | TypeError |
| StarRuleSet | bad text | FormatError "srl" |
|  | bad regime | ExecutionError "unsupported", at construction |
|  | no graph bound or given | TypeError |
| StarShaclProcessor | `max_iterations` wrong type / negative | TypeError / ValueError (construction only) |
|  | bad regime / bad shapes / unknown call option | ExecutionError / ShapeError / TypeError |
| Graph | non-callable loader / store and path together | TypeError / ValueError |

All of these follow the ladder in `AGENTS.md`; the divergence is *when* (construction vs assignment vs run), not *which class*.

### 1.6 Guards and docs

`tests/repo/test_function_names.py`: `_applying_signatures()` (`:330`) lists `StarLayerGraph.query/infer`, `infer_module.infer`, `StarQuery` (the constructor), the processor and 9 methods, the SHACL functions, `StarRuleSet` and `infer/query/materialize/plan`. It checks `entailment` is present and the six settings, `recompute`, `inference` are absent. Not in the list: `StarQuery.run` (takes `**overrides`, so the check cannot see it), `Materialization.__init__`, `StarLayerGraph.resolved_imports` and `resolve_imports`, `StarEntailment.view`. Nothing guards `to_json`, `indent`, or which objects have them.

| Object | Guide | Shows settings | Shows `to_json` |
|---|---|---|---|
| Graph / Dataset | 02.01, 02.02, 07.02 | imports settings in 02.06-02.08 and 03.04 | n/a |
| StarQuery | 03.03 (03.03.2), 03.04 | Y | Y (9 calls in 03.03) |
| StarRuleSet | 04.01, 04.02 | Y (`entailment=`, loader) | **no cell in 04.* calls it** |
| StarEntailment | 03.04 (explained once), 02.06, 02.07, 02.08, 04.02, 05.04, 05.10 | Y | **no** |
| StarShaclProcessor | 05.01, 05.04 | Y | Y (05.01) |
| StarForm / StarFormData | 05.09, 05.12 | n/a | not verified (05.12 calls `to_json(indent=None, prefixes="full")` three times on objects I did not identify; 05.09: none) |
| Materialization | 04.02.8 | - | **no** |
| Appendix E (objects as dicts/JSON) | says "All StarLayer objects that are not a graph have `to_dict()` and `to_json()`" | - | false for `Materialization` and `ExecutionDiagnostics` |

## 2. Inconsistencies, most surprising first

1. **Setting validation differs by object.** `StarEntailment` rejects every bad assignment and every typo. `StarQuery` and `StarShaclProcessor` take any value for any option and silently create typo attributes (run). `StarQuery(entailment="nope")` constructs, while `StarRuleSet(entailment="nope")` and the processor raise at construction. `p.max_iterations = -5` is accepted though the constructor refuses it. Graph `ignore_imports = "no"` is coerced to True (`core.py:259`).
   Fix: resolve `entailment` in `StarQuery.__init__` and in a setter (as `StarRuleSet` does); give `StarQuery` and the processor properties (or `__setattr__` with a name allow-list) that reuse `_adapter.check_max_iterations/check_max_triples` and bool checks; make the graph's `ignore_imports` setter raise TypeError for a non-bool. Breaking only for code that assigns invalid values or reads the unresolved `q.entailment`.

2. **`entailment=None` means different things.** `graph.infer(None)` applies RDFS (`core.py:221`, docstring "RDFS when `None`"); `graph.query(None)`, `StarRuleSet.*(None)`, processor calls `(None)` mean no regime. Fix: keep the behaviour but make the default visible (`entailment=ENTAILMENT.RDFS` in the signature, and decide what `None` does); or require the argument. Breaking if `None` changes meaning.

3. **`to_json` is missing on some objects, and Appendix E says otherwise.** `Materialization` has neither `to_dict` nor `to_json` (run); `ExecutionDiagnostics` has none. Fix: `Materialization(Showable)` writing `ruleset` (text), `stale`, `closed`, `entailment`, graph size, triple count. Non-breaking; or correct the Appendix E sentence.

4. **A stale guide paragraph.** 03.04 (the cell starting "A `StarQuery` (section 03.03.2) is a reusable query object") says it "accepts the same options as `query()`: `entailment=`, `cache=`, `engine=` and `timeout=`, and ... `ont_graph=`, `imports_loader=` and `ignore_imports=`". `StarQuery.__init__` takes none of the six (they live on the `StarEntailment`), and a guard test pins that. Fix: rewrite that paragraph (guide edits go through staging, and need an explicit go-ahead). Docs only.

5. **`Row.to_json(indent, typed, prefixes)` vs every other `to_json(indent, prefixes, typed)`** (`result.py:89` vs `show.py` Showable, `result.py:288`, `results.py:144`, `report_results.py:115,234`, `form.py:1251,1637`). A positional `row.to_json(2, "full", True)` swaps the meaning. Fix: reorder `Row` (or make both keyword-only everywhere). Breaking only for positional use of `Row.to_json`.

6. **The bound-graph name and the call name differ.** `graph=` on `StarQuery` and `StarRuleSet` (and the first positional of `run`, `infer`, `materialize`; `query(goal, graph)`), `data_graph=` on the processor, `build_form`, `load_data`. The processor also binds `shacl_graph` and `scoring_graph`. The attribute behaves differently too: `processor.data_graph` returns a normalised graph and re-validates on assignment, `StarQuery.graph` and `StarRuleSet.graph` hold the raw object. `Materialization` exposes no graph. Fix: pick one name for "the data graph a thing runs on" (`data_graph`) and apply it; or document the split. Breaking (the repo has a no-alias rule, so a rename is a hard cut).

7. **Three override mechanisms for one idea.** `StarQuery.run(**overrides)` allow-list (not visible in `help()`, not seen by the guard); `StarRuleSet` `_BOUND = object()` whose signature prints as `<object object at ...>`; processor `_UNSET` with repr `<not set>`; the processor also has `max_triples` special-casing. Fix: one shared sentinel (e.g. `starlayer.UNSET`, repr `<not set>`), explicit keyword parameters on `StarQuery.run`, add `StarQuery.run` and `Materialization` to `_applying_signatures`. Non-breaking (the `TypeError` for an unknown name stays).

8. **`to_json` shows the same things differently.** Graph sizes: integers under `graphs` (processor), `{"type","triples"}` under `graph` (`StarQuery`, `StarRuleSet`, `ont_graph`); the same `graph_size` helper is copied in `star_query.py:112`, `_srl_ast.py:593` and `star_entailment.py` `_show`. `StarQuery` shows a shorthand `entailment` as a list of IRIs but an object as a dict; the others always show the dict. `StarRuleSet` omits `base`, `StarQuery` shows it. Fix: one `describe_graph()` in `graph/show.py`; resolve `entailment` (item 1) so the nested shape is constant; decide on `base`. The output is for reading, so low risk, but it is a visible format change.

9. **No readable `__repr__`, no `copy()` on most.** `StarQuery`, `StarShaclProcessor`, `StarForm`, `Materialization` print an address (run); `StarRuleSet` prints the full tree. `StarEntailment.copy(**changes)` is the only public copy among the configured objects; `copy.copy(StarRuleSet)` shares the `rules` list (the private `_copy` does too, `_srl_ast.py` `_copy` uses `__dict__.update`). `StarShaclProcessor` cannot be pickled (PicklingError, run) while `StarQuery`, `StarRuleSet` and graphs can. Fix: short reprs; `copy(**changes)` on `StarQuery`, `StarRuleSet`, processor; for the processor a clean TypeError, like the path-backed graph (`core.py:1070`), or support. Non-breaking additions.

10. **Query text is not readable on `StarQuery`.** `StarRuleSet.text` is a read/write property and appears in `to_json`; `StarQuery._text` and `_base` are private though `to_json` shows both. Fix: read-only `text` and `base` properties (a setter that re-parses would match `StarRuleSet.text`). Non-breaking.

11. **Imports settings spelled on the graph differ in type from the object's.** Graph `ignore_imports` is a bool, default False; `StarEntailment.ignore_imports` is tri-state (`None` = the graph's). The graph's `imports_loader` annotation is `Callable[[Any], Any]` while the contract also passes `kind` (`StarEntailment`: `Callable[..., Any]`). `graph.resolved_imports(imports_loader=, ignore_imports=)` and `resolve_imports(**kw)` take the two settings as keywords, the pattern the rest of the library moved to `StarEntailment` (they are not entailment-applying calls, so the guard allows it). Fix: annotate alike; decide whether those two calls should take `entailment=`. Mostly documentation; the signature change would be breaking.

12. **Three serialisation mechanisms for one pair of methods** (`Showable` mixin on three classes, `@showable` decorator, hand-written code on seven). New objects have no rule to follow, and nothing tests that `to_json` has the same signature across them. Fix: use the mixin on plain classes (`StarQuery`, `StarShaclProcessor`, `StarRuleSet` via the decorator only where a dataclass or NamedTuple forces it), and add one signature test over all objects. Non-breaking.

13. **Verbs are not parallel** (`graph.query(text)`, `StarQuery.run(graph)`, `StarRuleSet.query(goal, graph)`, `processor.validate(data_graph)`, `StarRuleSet.infer(graph)`, `graph.infer(entailment)`). Each reads naturally alone, so this ranks low; the one real trap is the argument order of `query(goal, graph)` against `query(text)`. Not worth changing without item 6.

Things checked and consistent: `to_json` `indent` default is 2 everywhere (Showable, Result, Row, ValidationReport, ReportResult, ReportDiff, StarFormData, StarForm); `ignore_imports` / `imports_loader` / `entailment` key names are spelled the same wherever they appear; error classes match the ladder; the six settings are absent from every entailment-applying signature (guard passes by reading, I did not run the test file).

## 3. Not verified

- Whether the guard tests currently pass; I did not run pytest.
- Pickling and `copy` of `StarForm`, `StarFormData`, `Result`, `ValidationReport`.
- What the three 05.12 `to_json` cells print; whether guide cells run.
- Whether assigning `processor.meta_shacl = True` after construction re-checks the shapes (the docstring says a call's `meta_shacl=True` does and is remembered).
- `infer()` behaviour when given a `StarEntailment` with no regimes (the call path substitutes RDFS only for `None`).

## 4. Recommended order

1. Docs only, on the user's go-ahead: fix the 03.04 StarQuery paragraph (item 4) and the Appendix E "all objects" sentence (item 3).
2. Non-breaking additions: `repr`s, read-only `StarQuery.text` / `base`, `copy(**changes)`, `Materialization.to_json`, one `describe_graph()` helper, signature test for `to_json` across objects (items 3, 8-10, 12).
3. Validation on construction and assignment: resolve `StarQuery.entailment`, validated setters and name allow-list on `StarQuery` and the processor, strict `ignore_imports` on graphs (item 1). Small behavioural break; do it before the object set grows.
4. One shared `UNSET` sentinel, explicit `StarQuery.run` keywords, and guard coverage for `StarQuery.run` and `Materialization` (item 7).
5. `Row.to_json` argument order (item 5).
6. Decisions for the maintainer, each breaking: what `graph.infer(None)` means (item 2); `graph=` against `data_graph=` (item 6); `entailment=` on `resolved_imports` (item 11).
