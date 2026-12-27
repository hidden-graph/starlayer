"""``StarEntailment``: the settings of an entailment regime in one object that also owns the entailed copies they make.

The six plain keywords (``regimes``, ``ont_graph``, ``engine``, ``timeout``, ``imports_loader``, ``follow_imports``)
travel together through every call that applies a regime, and the copy a regime makes is kept per store, so lifetime is decided by
the store and not by the caller. One object that holds both makes the lifetime visible: whoever keeps the object keeps the copies, a
graph that goes away frees its own, ``clear_cache()`` frees the rest, and two callers that want to share a closure share the object.

``cache.py`` holds what the object builds its copies from (the build, the keys, the entry); every caller of ``query()``, ``infer()``,
``StarQuery``, SHACL and ``StarRuleSet`` takes the object, and the checks of its settings live here.
"""

from __future__ import annotations

from starlayer.help import has_help

import threading
import weakref
from collections import OrderedDict
from collections.abc import Mapping
from typing import Any

from starlayer.graph.entailment import (
    OWL_DIRECT_REGIME,
    regime_name,
    unsupported_regimes,
)
from starlayer.graph.entailment import cache as _cache
from starlayer.graph.execution import union
from starlayer.graph.show import Showable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


_ENGINES = ("hermit", "rustdl")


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


def _check_combination(regimes: frozenset[str], engine: Any, timeout: Any) -> None:
    """The rule that needs more than one setting: with OWL-Direct in the set ``engine`` is a known engine.
    ``engine`` and ``timeout`` set with a regime set that has no OWL-Direct are ignored, not an error, so a regime can be switched on an
    object without clearing them first (``timeout=None`` is unset)."""
    if OWL_DIRECT_REGIME in regimes and engine not in _ENGINES:
        raise ValueError(f"Unsupported engine {engine!r}; expected one of {list(_ENGINES)}")


def _check_value(name: str, value: Any) -> Any:
    """The setting ``name`` checked on its own (what fields can be checked without the others) and returned in its stored form."""
    if name == "regimes":
        return _regimes_of(value)
    if name == "engine":
        if value not in _ENGINES:
            raise ValueError(f"Unsupported engine {value!r}; expected one of {list(_ENGINES)!r}")
    elif name == "timeout":
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise TypeError(f"timeout must be a number of seconds or None, not {type(value).__name__}: {value!r}")
    elif name == "imports_loader":
        from starlayer.graph.imports import check_imports_loader

        check_imports_loader(value)
    elif name == "follow_imports":
        if not isinstance(value, bool):
            raise TypeError(f"follow_imports must be True or False, not {type(value).__name__}: {value!r}")
    return value


@has_help(groups=("Read", "Change", "Settings", "As data"),
          default_groups={"adds_to": "Read", "view": "Read", "clear_cache": "Change", "copy": "Change", "with_extra_regimes": "Change", "refresh_imports": "Change"})
class StarEntailment(Showable):
    """The regimes to apply, the settings that shape the closure, and the entailed copies made under them. ``SETTINGS`` names the settings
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
    ``StarQuery``), rule sets (``StarRuleSet``), SHACL rules, ``evaluate``, forms, and validation (``validate``, ``validate_each``,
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
    those are the ``follow_imports`` and ``imports_loader`` of ``StarShacl`` and ``StarRuleSet`` (and of the calls that take them), and this
    object's loader is never asked for them.

    A graph that follows its imports keeps its own resolved copy (``graph/followed.py``); the kept copy of this object is built on top of
    it, so the base of every action is the data, the data graph's imports (when it follows them), the ontology and what the regime entails.
    ``infer()`` and ``apply_srl_rules()`` results leave all of them out.

    ``with_extra_regimes`` is how a shapes graph's ``sh:entailment`` applies for one run without changing the user's settings: a derived
    read-only object whose copies live in the original's cache under their own key."""

    #: the names of this object's settings (the constructor arguments that are settings), in the order ``to_dict()`` lists them
    SETTINGS = ("regimes", "ont_graph", "engine", "timeout", "imports_loader", "follow_imports")

    __hash__ = None  # type: ignore[assignment]

    def __init__(
        self,
        regimes: Any = None,
        *,
        ont_graph: Any = None,
        engine: str = "hermit",
        timeout: float | None = None,
        imports_loader: StarLoader | None = None,
        follow_imports: bool = True,
    ) -> None:
        given = dict(regimes=regimes, ont_graph=ont_graph, engine=engine, timeout=timeout, imports_loader=imports_loader, follow_imports=follow_imports)
        values = {name: _check_value(name, value) for name, value in given.items()}
        self._init(values)

    def _init(self, values: dict[str, Any], *, frozen: str | None = None, owner: StarEntailment | None = None) -> None:
        _check_combination(values["regimes"], values["engine"], values["timeout"])
        object.__setattr__(self, "_values", values)
        object.__setattr__(self, "_frozen", frozen)
        object.__setattr__(self, "_owner", owner)
        object.__setattr__(self, "_lock", owner._lock if owner is not None else threading.RLock())
        object.__setattr__(self, "_kept", None if owner is not None else weakref.WeakKeyDictionary())

    def __getattr__(self, name: str) -> Any:
        if name in StarEntailment.SETTINGS:
            return self._values[name]
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name not in StarEntailment.SETTINGS:
            raise AttributeError(f"StarEntailment has no setting {name!r}; the settings are {list(StarEntailment.SETTINGS)!r}")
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

    def clear_cache(self, data_graph: Any = None) -> StarEntailment:
        """Drop what this object keeps: the entailed copies it holds for ``data_graph``'s store only, or, when none is given, for every store and the fetched imports of its
        ``ont_graph`` as well (as ``refresh_imports()`` does, the loader is asked again). Its settings are never changed and the object stays usable; the next use makes what it
        needs again. On an object made by ``with_extra_regimes`` this clears the original's copies too, since they are held together. Returns the object."""
        root = self._root()
        with root._lock:
            if data_graph is None:
                root._kept.clear()
            else:
                root._kept.pop(union.version_of(data_graph.store), None)
        if data_graph is None:
            self.refresh_imports()
        return self

    def adds_to(self, data_graph: Any) -> bool:
        """Whether ``view(data_graph)`` can differ from ``data_graph``: a regime, an ``ont_graph``, or the graph's own ``follow_imports``. A caller
        that must stay as it was with none of them (``query()``, a form) does not resolve any import then."""
        from starlayer.graph.followed import follows

        return bool(self.regimes) or self._values["ont_graph"] is not None or follows(data_graph) or held_entailment(data_graph) is not None

    def refresh_imports(self) -> StarEntailment:
        """Load the imports of the ``ont_graph`` again. They are fetched once and kept: a change to the ontology graph merges what was fetched again and asks
        the loader only for an import that is new. Call this when you know the imported documents themselves have changed. It drops the documents the ``imports_loader`` kept for the closure of the ontology's imports (the loader's other documents stay). The entailed copies that
        depended on the old documents are made again by the next action (they are keyed by the ontology with its imports). Returns this object."""
        from starlayer.graph.imports import clear_cached_imports

        clear_cached_imports(self.ont_graph, self.imports_loader)
        return self

    def view(self, data_graph: Any, *, _report_inconsistent: bool = False) -> Any:
        """The graph an action reads as its base, with the entailment the data graph itself holds applied first: a graph that holds a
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
        ``ont_graph`` and no followed import the result is ``data_graph`` itself."""
        held = held_entailment(data_graph)
        if held is not None and held._root() is not self._root():
            data_graph = held.view(data_graph, _report_inconsistent=_report_inconsistent)  # what the graph is: the base this object works over
        return self._view_over(data_graph, _report_inconsistent=_report_inconsistent)

    def _view_over(self, data_graph: Any, *, _report_inconsistent: bool = False) -> Any:
        """``view`` of ``data_graph`` as it is: this object's own imports, ontology and regimes over ``followed(data_graph)``, nothing held by the graph applied."""
        regimes = self.regimes
        v = self._values
        from starlayer.graph.entailment import infer as ent
        from starlayer.graph.followed import base_and_ontology

        if regimes:
            _check_combination(regimes, v["engine"], v["timeout"])
        base, ont_imported = base_and_ontology(data_graph, v["ont_graph"], v["imports_loader"], v["follow_imports"])
        if not regimes and v["ont_graph"] is None:
            return base
        ontology = _cache.ontology_for(v["ont_graph"], ont_imported)
        engine = v["engine"]
        timeout = ent.DEFAULT_TIMEOUT if v["timeout"] is None else v["timeout"]
        direct = OWL_DIRECT_REGIME in regimes
        merged = []
        if v["ont_graph"] is not None:
            merged += ent._ontology_triples(v["ont_graph"]) + list(ont_imported)
        follow = base is not data_graph  # the graph's own resolved copy: its own entries, never mixed with the unfollowed ones
        held = base if follow else None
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
            if hit is not None and hit.stamp == stamp and hit.ont_stamp == ont_stamp and hit.base is held:
                entries.move_to_end(key)
                _cache._share_prefixes(hit.copy, data_graph)
                if hit.errors and not _report_inconsistent:
                    ent.raise_inconsistent(list(hit.errors), regimes, engine)
                return hit.copy
            errors: list[str] = []
            copy = _cache.build_entailed_copy(
                base, regimes, engine=engine, timeout=timeout, ont=None if ontology is None or not regimes else _cache._ont_triples(ontology, ont_held), merge=merged, errors=errors
            )
            entries[key] = _cache._Entry(copy, stamp, ont_stamp, ont_version, tuple(errors), held)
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
        unknown = sorted(set(changes) - set(StarEntailment.SETTINGS))
        if unknown:
            raise TypeError(f"StarEntailment has no setting {unknown[0]!r}; the settings are {list(StarEntailment.SETTINGS)!r}")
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
        unknown = sorted(set(changes) - set(StarEntailment.SETTINGS))
        if unknown:
            raise TypeError(f"StarEntailment has no setting {unknown[0]!r}; the settings are {list(StarEntailment.SETTINGS)!r}")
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
        from starlayer.graph.star_loader import StarLoader

        loader = v["imports_loader"]
        return {
            "regimes": sorted(self.regimes),
            "ont_graph": ont,
            "engine": v["engine"],
            "timeout": v["timeout"],
            "imports_loader": loader.to_dict() if type(loader) is StarLoader else None if loader is None else getattr(loader, "__qualname__", type(loader).__name__),
            "follow_imports": v["follow_imports"],
        }

    @classmethod
    def from_dict(cls, data: Any, **objects: Any) -> StarEntailment:
        """The object ``to_dict()`` described. ``ont_graph`` (a graph) and an ``imports_loader`` that is not a plain ``StarLoader`` are shown only as a description or a name: pass
        them as the keywords ``ont_graph=`` and ``imports_loader=`` when the dict says they were set, else ``FormatError`` kind ``"settings"`` names the setting. An unknown key is
        the same error; a value of the wrong type is the constructor's error."""
        return cls._read(data, objects, None)

    @classmethod
    def from_json(cls, text: str, **objects: Any) -> StarEntailment:
        """The object ``to_json()`` wrote (see :meth:`from_dict`)."""
        from starlayer.graph import from_data

        return cls.from_dict(from_data.parse_json(cls, text), **objects)

    @classmethod
    def _read(cls, data: Any, objects: Mapping[str, Any], keyword: str | None) -> StarEntailment:
        """``from_dict``; ``keyword`` is the name of the keyword that stands for the WHOLE object when this one is nested in another object's dict (``None``: its own settings)."""
        from starlayer.graph import from_data
        from starlayer.graph.star_loader import StarLoader

        data = from_data.mapping(cls, data)
        from_data.keys(cls, data, cls.SETTINGS)
        from_data.keywords(cls, objects)
        values = {name: data[name] for name in cls.SETTINGS if name in data and name not in ("ont_graph", "imports_loader")}
        if data.get("ont_graph") is not None and "ont_graph" not in objects:
            raise from_data.needs_object(cls, "ont_graph", "a graph", keyword)
        loader = data.get("imports_loader")
        if isinstance(loader, Mapping):
            if loader.get("type", "StarLoader") != "StarLoader":
                raise from_data.needs_object(cls, "imports_loader", f"a {loader['type']}", keyword)
            values["imports_loader"] = StarLoader.from_dict(loader)
        elif loader is not None and "imports_loader" not in objects:
            raise from_data.needs_object(cls, "imports_loader", f"a loader named {loader}", keyword)
        return cls(**{**values, **objects})

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, StarEntailment):
            return NotImplemented
        a, b = self._values, other._values
        return (
            a["regimes"] == b["regimes"]
            and a["ont_graph"] is b["ont_graph"]
            and a["imports_loader"] == b["imports_loader"]
            and all(a[n] == b[n] for n in ("engine", "timeout", "follow_imports"))
        )

    def __repr__(self) -> str:
        shown = [f"regimes={sorted(self.regimes)!r}"]
        defaults = {"ont_graph": None, "engine": "hermit", "timeout": None, "imports_loader": None, "follow_imports": True}
        shown += [f"{n}={self._values[n]!r}" for n, d in defaults.items() if self._values[n] != d]
        return f"StarEntailment({', '.join(shown)})"


_defaults: dict[frozenset[str], StarEntailment] = {}
_defaults_lock = threading.Lock()



def held_entailment(graph: Any) -> StarEntailment | None:
    """The ``StarEntailment`` ``graph`` holds when it makes the graph read as something other than itself (a regime or an ``ont_graph``), else ``None``."""
    held = getattr(graph, "_entailment", None)
    if held is None or not (held.regimes or held._values["ont_graph"] is not None):
        return None
    return held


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
                {"regimes": regimes, "ont_graph": None, "engine": "hermit", "timeout": None, "imports_loader": None, "follow_imports": True},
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
            entailment.clear_cache(graph)


__all__ = ["StarEntailment", "clear_in", "resolve"]
