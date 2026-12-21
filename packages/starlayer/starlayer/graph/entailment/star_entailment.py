"""``StarEntailment``: the settings of an entailment regime in one object that also owns the entailed copies they make.

The eight plain keywords (``regimes``, ``ont_graph``, ``engine``, ``timeout``, ``cache``, ``imports_loader``, ``ignore_imports``, ``follow_imports``)
travel together through every call that applies a regime, and the copy a regime makes is kept per store, so lifetime is decided by
the store and not by the caller. One object that holds both makes the lifetime visible: whoever keeps the object keeps the copies, a
graph that goes away frees its own, ``clear()`` frees the rest, and two callers that want to share a closure share the object.

``cache.py`` holds what the object builds its copies from (the build, the keys, the entry); every caller of ``query()``, ``infer()``,
``StarQuery``, SHACL and ``StarRuleSet`` takes the object, and the checks of its settings live here.
"""

from __future__ import annotations

from starlayer.help import has_help

import threading
import weakref
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

from starlayer.graph.entailment import (
    OWL_DIRECT_REGIME,
    regime_name,
    unsupported_regimes,
)
from starlayer.graph.entailment import cache as _cache
from starlayer.graph.execution import union
from starlayer.graph.show import Showable

#: the names of the settings, in the order ``to_dict()`` lists them
SETTINGS = ("regimes", "ont_graph", "engine", "timeout", "cache", "imports_loader", "ignore_imports", "follow_imports")
_ENGINES = ("hermit", "rustdl")
#: the values of ``cache``: rebuild the kept copy after a write (``"auto"``), use whatever is kept (``"no-refresh"``), keep none (``"drop"``)
CACHE_MODES = ("auto", "no-refresh", "drop")


def _regimes_of(value: Any) -> frozenset[str]:
    """The set of regime IRIs ``value`` names (``None``: none); a regime that is not supported raises what ``unsupported_regimes`` says."""
    if value is None:
        regimes: frozenset[str] = frozenset()
    else:
        items = [value] if isinstance(value, str) or not hasattr(value, "__iter__") else value
        regimes = frozenset(regime_name(item) for item in items)
    error = unsupported_regimes(regimes)
    if error is not None:
        raise error
    return regimes


def _cache_message(cache: Any) -> str:
    return f"cache must be one of {sorted(CACHE_MODES)}, got {cache!r}"


def _check_combination(regimes: frozenset[str], engine: Any, timeout: Any, cache: Any) -> None:
    """The rules that need more than one setting: ``cache`` is a known mode, and with OWL-Direct in the set ``engine`` is a known engine.
    ``engine`` and ``timeout`` set with a regime set that has no OWL-Direct are ignored, not an error, so a regime can be switched on an
    object without clearing them first (``timeout=None`` is unset)."""
    if cache not in CACHE_MODES:
        raise ValueError(_cache_message(cache))
    if OWL_DIRECT_REGIME in regimes and engine not in _ENGINES:
        raise ValueError(f"Unsupported engine {engine!r}; expected one of {list(_ENGINES)}")


def _check_value(name: str, value: Any) -> Any:
    """The setting ``name`` checked on its own (what fields can be checked without the others) and returned in its stored form."""
    if name == "regimes":
        return _regimes_of(value)
    if name == "engine":
        if value not in _ENGINES:
            raise ValueError(f"Unsupported engine {value!r}; expected one of {list(_ENGINES)!r}")
    elif name == "cache":
        if value not in CACHE_MODES:
            raise ValueError(_cache_message(value))
    elif name == "timeout":
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise TypeError(f"timeout must be a number of seconds or None, not {type(value).__name__}: {value!r}")
    elif name == "imports_loader":
        if value is not None and not callable(value):
            raise TypeError(f"imports_loader must be a callable or None, not {type(value).__name__}: {value!r}")
    elif name == "ignore_imports":
        if value is not None and not isinstance(value, bool):
            raise TypeError(f"ignore_imports must be True, False or None, not {type(value).__name__}: {value!r}")
    elif name == "follow_imports":
        if value is not None and not isinstance(value, bool):
            raise TypeError(f"follow_imports must be True, False or None, not {type(value).__name__}: {value!r}")
    return value


@has_help
class StarEntailment(Showable):
    """The regimes to apply, the settings that shape the closure, and the entailed copies made under them.

    Settings are mutable, and changing one discards the object's copies (they were made under the old value); ``timeout`` is the one
    exception, since a kept copy does not depend on it. Equality compares the eight settings (a graph or a loader by identity), never the
    copies, and the object is unhashable: equal objects do not share copies, so a value hash would mislead. Sharing is by identity: give
    the one object to every caller that should share a closure.

    A bare regime or iterable of regimes is the shorthand for an object with no other setting (``resolve``), and is read-only and shared
    per process, so ``query()`` and ``validate()`` on one graph still find one copy. ``engine`` and ``timeout`` apply to OWL-Direct only
    and are ignored for another regime set, so ``regimes`` can be changed without clearing them. The cross-field checks (``cache``, and
    ``engine`` with OWL-Direct) run on construction as a whole and again when a view is made, not on each assignment.

    ``ont_graph`` is an ontology kept apart from the data and supplied with it. Its triples, and the triples of the ontologies its own
    ``owl:imports`` load (resolved by ``imports_loader``), are merged IN FULL into the base graph for every action: queries (``query()``,
    ``StarQuery``), rule sets (``StarRuleSet``), SHACL rules, ``evaluate``, forms, and validation (``validate``, ``validate_each``,
    ``target_nodes``, ``target_shapes``, ``extract_subgraph``, ``select_widgets``). The actions run on the data, the ontology and what the regime
    entails, as if the ontology had been merged into the data graph by hand before the regime was applied: a constraint can be satisfied by a
    triple only the ontology holds, and an ontology node can be validated or targeted. (SHACL Core 6.2 expects the data graph to include the
    ontology axioms; StarLayer reads the whole supplied ontology, not only its axioms.) ``infer()`` and ``apply_rules()`` leave the
    ontology out of what they return, since they return only triples that are not in the base. A change to the ontology graph discards the
    copy at the next call (``cache="auto"``).

    ``imports_loader`` resolves every ``owl:imports`` the call reads (the data graph's, the ontology graph's, the shapes graph's). The triples
    the DATA graph's imports load are input to the reasoner when a regime is applied, but not base data by default: no action reads them or
    returns them, and with no regime they are not read at all. ``follow_imports`` changes that. ``ignore_imports=True`` loads and checks
    nothing (and wins over ``follow_imports``); an unresolved import raises ``ExecutionError`` of kind ``"import"``.

    ``follow_imports`` is ``True``, ``False`` or ``None`` (the default: use the graph's ``follow_imports``; a value that is not ``None``
    wins over the graph's, the effective value being the object's, else the graph's, else ``False``). When effective, the ``owl:imports``
    closure of the data graph (every import must be found) is base data for every action, with or without a regime, as the ontology is;
    ``infer()`` and ``apply_rules()`` results leave it out and the data graph itself is not changed.

    ``with_extra_regimes`` is how a shapes graph's ``sh:entailment`` applies for one run without changing the user's settings: a derived
    read-only object whose copies live in the original's cache under their own key."""

    __hash__ = None  # type: ignore[assignment]

    def __init__(
        self,
        regimes: Any = None,
        *,
        ont_graph: Any = None,
        engine: str = "hermit",
        timeout: float | None = None,
        cache: str = "auto",
        imports_loader: Callable[..., Any] | None = None,
        ignore_imports: bool | None = None,
        follow_imports: bool | None = None,
    ) -> None:
        given = dict(regimes=regimes, ont_graph=ont_graph, engine=engine, timeout=timeout, cache=cache, imports_loader=imports_loader, ignore_imports=ignore_imports, follow_imports=follow_imports)
        values = {name: _check_value(name, value) for name, value in given.items()}
        self._init(values)

    def _init(self, values: dict[str, Any], *, frozen: str | None = None, owner: StarEntailment | None = None) -> None:
        _check_combination(values["regimes"], values["engine"], values["timeout"], values["cache"])
        object.__setattr__(self, "_values", values)
        object.__setattr__(self, "_frozen", frozen)
        object.__setattr__(self, "_owner", owner)
        object.__setattr__(self, "_lock", owner._lock if owner is not None else threading.RLock())
        object.__setattr__(self, "_kept", None if owner is not None else weakref.WeakKeyDictionary())

    def __getattr__(self, name: str) -> Any:
        if name in SETTINGS:
            return self._values[name]
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name not in SETTINGS:
            raise AttributeError(f"StarEntailment has no setting {name!r}; the settings are {list(SETTINGS)!r}")
        if self._frozen is not None:
            raise TypeError(self._frozen)
        value = _check_value(name, value)
        with self._lock:
            self._values[name] = value
            if name != "timeout":
                self._clear_all()

    # --- the copies ----------------------------------------------------------------------------------------------------------

    def _root(self) -> StarEntailment:
        return self._owner if self._owner is not None else self

    def _clear_all(self) -> None:
        root = self._root()
        with root._lock:
            root._kept.clear()

    def clear(self, data_graph: Any = None) -> StarEntailment:
        """Discard the copies this object holds for ``data_graph``'s store, or for every store when none is given; the object stays usable. On an
        object made by ``with_extra_regimes`` this clears the original's copies too, since they are held together. Returns the object."""
        root = self._root()
        with root._lock:
            if data_graph is None:
                root._kept.clear()
            else:
                root._kept.pop(union.version_of(data_graph.store), None)
        return self

    def effective_follow_imports(self, data_graph: Any) -> bool:
        """Whether the ``owl:imports`` closure of ``data_graph`` is base data for this object: its ``follow_imports`` when that is not ``None``,
        else the graph's (a graph object that has none, such as an engine view, does not follow), else ``False``. ``ignore_imports`` is not
        considered here: it wins when the imports are resolved."""
        value = self._values["follow_imports"]
        return bool(value if value is not None else getattr(data_graph, "follow_imports", False))

    def adds_to(self, data_graph: Any) -> bool:
        """Whether ``view(data_graph)`` can differ from ``data_graph``: a regime, an ``ont_graph`` or a followed import. A caller that must stay
        as it was with none of them (``query()``, a form) does not resolve any import then."""
        return bool(self.regimes) or self._values["ont_graph"] is not None or self.effective_follow_imports(data_graph)

    def view(self, data_graph: Any, *, _report_inconsistent: bool = False) -> Any:
        """The graph an action reads as its base: ``data_graph`` itself when there is nothing to add, else the closed read-only copy of its store
        that this object keeps (made, found or built for this call alone as ``cache`` says). Every import is resolved first, with this object's loader
        and flag only (a graph's own are the fallback ``graph_imports`` applies), so an unresolved one raises before any reasoning. An OWL regime
        that finds the data inconsistent raises ``ExecutionError`` of kind ``"inconsistent"``, also from a kept copy, unless
        ``_report_inconsistent`` is true (private: SHACL keeps the ``err:ErrorMessage`` node).

        The base of every caller holds the data, the triples of ``ont_graph`` and of the ontologies its ``owl:imports`` load, and, when
        ``follow_imports`` is effective (``effective_follow_imports``), the triples the ``owl:imports`` of ``data_graph`` load; with a regime,
        what it entails is added. The data graph's imports are otherwise input to the reasoner of a regime only (read by none of the actions, and
        not read at all with no regime). With no regime, no ``ont_graph`` and no followed import the result is ``data_graph`` itself."""
        regimes = self.regimes
        v = self._values
        from starlayer.graph.entailment import infer as ent
        from starlayer.graph.imports import graph_imports, ontology_imports, reasoner_imports

        follow = self.effective_follow_imports(data_graph)
        if regimes:
            _check_combination(regimes, v["engine"], v["timeout"], v["cache"])
            data_imported, ont_imported = reasoner_imports(data_graph, v["ont_graph"], v["imports_loader"], v["ignore_imports"])
        else:
            if v["ont_graph"] is None and not follow:
                return data_graph
            data_imported = graph_imports(data_graph, v["imports_loader"], v["ignore_imports"]) if follow else frozenset()
            ont_imported = ontology_imports(v["ont_graph"], v["imports_loader"], v["ignore_imports"], data_graph=data_graph)
            if v["ont_graph"] is None and not data_imported:
                return data_graph
        ontology = _cache.ontology_for(v["ont_graph"], data_imported | ont_imported)
        engine, mode = v["engine"], v["cache"]
        timeout = ent.DEFAULT_TIMEOUT if v["timeout"] is None else v["timeout"]
        direct = OWL_DIRECT_REGIME in regimes
        merged = list(data_imported) if follow else []
        if v["ont_graph"] is not None:
            merged += ent._ontology_triples(v["ont_graph"]) + list(ont_imported)
        key = (_cache._view_key(data_graph), regimes, engine if direct else None, follow)
        ont_key, ont_stamp, ont_version, ont_held = _cache._ont_identity(ontology)
        key += ont_key
        root = self._root()
        version = union.version_of(data_graph.store)
        with root._lock:
            entries = root._kept.get(version)
            if entries is None:
                entries = root._kept[version] = OrderedDict()
                with union._lock:
                    if version.entailments is None:
                        version.entailments = weakref.WeakValueDictionary()
                    version.entailments[id(root)] = root
            hit = entries.get(key)
            stamp = version.stamp()  # taken before the reasoner runs: a write that lands during it leaves the copy stale
            if hit is not None and (mode == "no-refresh" or (hit.stamp == stamp and hit.ont_stamp == ont_stamp)):
                if mode == "drop":
                    entries.pop(key)
                else:
                    entries.move_to_end(key)
                _cache._share_prefixes(hit.copy, data_graph)
                if hit.errors and not _report_inconsistent:
                    ent.raise_inconsistent(list(hit.errors), regimes, engine)
                return hit.copy
            errors: list[str] = []
            copy = _cache.build_entailed_copy(
                data_graph, regimes, engine=engine, timeout=timeout, ont=None if ontology is None or not regimes else _cache._ont_triples(ontology, ont_held), merge=merged, errors=errors
            )
            if mode == "drop":
                entries.pop(key, None)  # a stale kept copy goes too; this one lives for the one call
            else:
                entries[key] = _cache._Entry(copy, stamp, ont_stamp, ont_version, tuple(errors))
                entries.move_to_end(key)
                while len(entries) > _cache.MAX_ENTRIES:
                    entries.popitem(last=False)
            if errors and not _report_inconsistent:
                ent.raise_inconsistent(errors, regimes, engine)
            return copy

    def __reduce__(self) -> Any:
        """Pickled by its settings alone: the kept copies, the lock and the weak maps are not carried, so the loaded object starts with none.
        A shared default loads as that default again; a ``with_extra_regimes`` snapshot loads read-only, on its own."""
        regimes = self.regimes
        if _defaults.get(regimes) is self:
            return (resolve, (sorted(regimes),))
        return (_rebuild, (dict(self._values), self._frozen))

    # --- derived objects and copies --------------------------------------------------------------------------------------------

    def copy(self, **changes: Any) -> StarEntailment:
        """A new, writable object with the same settings but ``changes`` applied and no copies of its own (it never shares them)."""
        unknown = sorted(set(changes) - set(SETTINGS))
        if unknown:
            raise TypeError(f"StarEntailment has no setting {unknown[0]!r}; the settings are {list(SETTINGS)!r}")
        return StarEntailment(**{**self._values, **changes})

    __copy__ = copy

    def __deepcopy__(self, memo: Any) -> StarEntailment:
        return self.copy()

    def with_extra_regimes(self, regimes: Any) -> StarEntailment:
        """A read-only object with these regimes added to this one's, for one run that must not change the user's settings. Its settings are
        a snapshot (a later change to this object does not reach it), and the copy it makes is held in this object's cache under its own
        key (the regime set is part of the key), so it is found again, counted with this object's limit, and freed with it."""
        return self._derive(extra=regimes)

    def _derive(self, *, extra: Any = (), **changes: Any) -> StarEntailment:
        """The read-only snapshot ``with_extra_regimes`` makes, with ``changes`` (setting names) applied as well: what a run needs when the
        engine has to read a setting in another form (an ontology graph as a union view, imports settings resolved against the data graph)
        without touching the user's object. Its copies live in the root object's cache."""
        unknown = sorted(set(changes) - set(SETTINGS))
        if unknown:
            raise TypeError(f"StarEntailment has no setting {unknown[0]!r}; the settings are {list(SETTINGS)!r}")
        values = {**self._values, **changes}
        if extra:
            values["regimes"] = values["regimes"] | _regimes_of(extra)
        root = self._root()
        derived = object.__new__(StarEntailment)
        derived._init(
            values,
            frozen="this object was made for one run (with_extra_regimes) and is read-only; change the original or use copy()",
            owner=root,
        )
        return derived

    # --- description -------------------------------------------------------------------------------------------------------------

    def _show(self, terms: Any) -> dict[str, Any]:
        v = self._values
        graph = v["ont_graph"]
        if graph is None:
            ont: Any = None
        else:
            kind = type(graph).__name__
            ont = {"type": kind, "quads" if "Dataset" in kind else "triples": len(graph)} if hasattr(graph, "__len__") else {"type": kind}
        loader = v["imports_loader"]
        return {
            "regimes": sorted(self.regimes),
            "ont_graph": ont,
            "engine": v["engine"],
            "timeout": v["timeout"],
            "cache": v["cache"],
            "imports_loader": None if loader is None else getattr(loader, "__qualname__", type(loader).__name__),
            "ignore_imports": v["ignore_imports"],
            "follow_imports": v["follow_imports"],
        }

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, StarEntailment):
            return NotImplemented
        a, b = self._values, other._values
        return (
            a["regimes"] == b["regimes"]
            and a["ont_graph"] is b["ont_graph"]
            and a["imports_loader"] is b["imports_loader"]
            and all(a[n] == b[n] for n in ("engine", "timeout", "cache", "ignore_imports", "follow_imports"))
        )

    def __repr__(self) -> str:
        shown = [f"regimes={sorted(self.regimes)!r}"]
        defaults = {"ont_graph": None, "engine": "hermit", "timeout": None, "cache": "auto", "imports_loader": None, "ignore_imports": None, "follow_imports": None}
        shown += [f"{n}={self._values[n]!r}" for n, d in defaults.items() if self._values[n] != d]
        return f"StarEntailment({', '.join(shown)})"


_defaults: dict[frozenset[str], StarEntailment] = {}
_defaults_lock = threading.Lock()


def resolve(value: Any) -> StarEntailment:
    """The object an ``entailment=`` value stands for: a ``StarEntailment`` as it is, ``None`` or a regime (text or IRI) or an iterable of
    them as the read-only default object of that regime set, made once per process so every caller that names the same regimes shares its
    copies. A bad regime raises what ``unsupported_regimes`` raises."""
    if isinstance(value, StarEntailment):
        return value
    regimes = _regimes_of(value)
    with _defaults_lock:
        found = _defaults.get(regimes)
        if found is None:
            found = object.__new__(StarEntailment)
            names = ", ".join(sorted(r.rsplit("/", 1)[-1] for r in regimes)) or "no regime"
            found._init(
                {"regimes": regimes, "ont_graph": None, "engine": "hermit", "timeout": None, "cache": "auto", "imports_loader": None, "ignore_imports": None, "follow_imports": None},
                frozen=f"this is the shared default for {names}; make StarEntailment(...) to change settings",
            )
            _defaults[regimes] = found
        return found


def _rebuild(values: dict[str, Any], frozen: str | None) -> StarEntailment:
    """What unpickling a ``StarEntailment`` calls: an object with these settings and no copies."""
    made = object.__new__(StarEntailment)
    made._init(values, frozen=frozen)
    return made


def clear_in(graph: Any) -> None:
    """Discard, for ``graph``'s store, the copies of every object that holds any (the interned defaults included)."""
    version = union.version_of(graph.store)
    holders = version.entailments
    if holders is not None:
        for entailment in list(holders.values()):
            entailment.clear(graph)


__all__ = ["SETTINGS", "StarEntailment", "clear_in", "resolve"]
