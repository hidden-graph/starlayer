"""``owl_imports``, ``has_import_locally``, ``unresolved_imports``, ``resolve_or_raise``, ``resolve_imports`` and ``can_resolve_import``: the
``owl:imports`` closure of a graph, and the one rule every path that resolves imports follows.

**The rule.** A graph (an ontology, a shapes graph, an ontology graph) that declares ``owl:imports`` must resolve them or raise. An import
is *satisfied* when, after resolution, its IRI is a subject of at least one triple in the resulting graph: already present, a built-in
ontology of the ``starontology`` registry (``builtin_import_keys``), loaded by the caller's loader, or named by an ``owl:versionIRI`` of an
ontology that is present. An import that is not satisfied raises ``ExecutionError`` kind ``"import"`` naming it, with the IRIs on
``error.unresolved``: there was no loader, it returned ``None``, or it returned a graph in which the IRI is not a subject. A loader that
raises is wrapped (kind ``"import"``, the loader's exception as ``__cause__``). An owner that does not follow its imports (``follow_imports=False``) loads nothing and checks nothing.
The library never retries: an application reads ``unresolved_imports(graph)`` and may call again with a loader that knows more. A graph
is fetched at most once in one resolution and cycles end.

**Who owns which imports (#226).** Four owners, each with its own ``follow_imports`` and its own loader, and no loader ever stands in for another: the
DATA graph (``StarGraph(follow_imports=..., imports_loader=...)``, default ``False``, read through ``followed()``), the ONTOLOGY
(``StarEntailment.follow_imports`` / ``imports_loader``, default ``True``), the SHAPES graph (``StarShaclProcessor``, default ``True``) and a rule
set's ``IMPORTS`` (``StarRuleSet``, default ``True``). Skipping imports is ``follow_imports=False`` of the owner (there is no separate ignore flag).

**On the graph.** The explicit accessor ``graph.resolved_imports()`` (``graph_imports`` for any graph object) returns the triples a graph's
``owl:imports`` closure loads, cached per store and kept until the store is written to or the loader changes; it is an explicit call, so the graph's
``follow_imports`` is not read, and a per-call ``imports_loader=`` overrides the graph's loader for that call. Resolution is lazy: nothing is loaded until an operation that reads imports asks, and a loader is called at most once per cached
result. A cached result is not kept when resolution raises. The imports of a graph are not copied into it (a graph holds only what was
added to it).

**One loader for every kind of import.** ``imports_loader(iri)`` is called with the IRI of the import as a ``NamedNode``, whatever kind of import
it is. A loader that declares a keyword parameter named ``kind`` (or ``**kwargs``) is also passed ``kind="graph"`` (``owl:imports`` of a data, ontology
or shapes graph) or ``kind="rules"`` (``IMPORTS`` of an SRL rule set), so one loader can serve both and work out what it needs; a loader with one
parameter gets only the IRI. It returns ``None`` (no document), and for ``"graph"`` a graph (a ``StarGraph`` / ``StarDataset`` or any object with
``triples(pattern)``), for ``"rules"`` rule-set text or a ``StarRuleSet``. Anything else is an ``ExecutionError`` kind ``"import"`` that says what
the import expected (``check_loaded``). The signature is read once per loader (``accepts_kind``).

**All or nothing.** A call that reads several kinds of import gathers every one into one ``ImportProblems`` first (the data graph's, the ontology
graph's, the shapes graph's, a rule set's ``IMPORTS``) and raises once (``ImportProblems.raise_if_any``) with every unresolved IRI on ``error.unresolved``,
before any reasoning or evaluation; an owner that does not follow its imports contributes none. The loader of each kind is its owner's alone (the call's
own keyword, else the processor's or rule set's for shapes and rules, the ``StarEntailment``'s for the ontology, the graph's for the data graph).
"""

from __future__ import annotations

from starlayer.help import documented

import inspect
import threading
from collections import OrderedDict
from collections.abc import Callable
from typing import Any

import pyoxigraph as ox

from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import terms

OWL = "http://www.w3.org/2002/07/owl#"
OWL_IMPORTS = ox.NamedNode(OWL + "imports")
OWL_VERSION_IRI = ox.NamedNode(OWL + "versionIRI")
VALID_MODES = frozenset({"full", "delta", "in-place"})

#: The SHACL vocabulary graph. SHACL 1.2 Core recommends ``owl:imports sh:`` for a graph that uses ``sh:ShapeClass``; StarLayer has that
#: vocabulary built in, so the import is satisfied without a loader.
SHACL_VOCABULARY = ox.NamedNode("http://www.w3.org/ns/shacl#")
_OWL_ONTOLOGY = OWL + "Ontology"
_RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
_BUILTIN_KEYS: frozenset[str] | None = None


def _import_key(iri: str) -> str:
    """An ontology IRI without one trailing ``#`` or ``/``: ``http://www.w3.org/ns/shacl#``, ``.../shacl``, ``.../shacl-ui/`` and ``.../shacl-ui`` name
    the same ontology, and an author writes whichever form the namespace was given in."""
    return iri[:-1] if iri.endswith(("#", "/")) else iri


def builtin_import_keys() -> frozenset[str]:
    """The ontology IRIs StarLayer has built in, each without a trailing ``#`` or ``/``: every ``owl:Ontology`` a registered ``starontology`` graph
    declares, read from the registry (no list is kept here, so a new registered ontology is covered by registering it) plus the SHACL vocabulary.
    Computed on first use and cached; ``starontology`` is imported then, not when this module is."""
    global _BUILTIN_KEYS
    if _BUILTIN_KEYS is None:
        from starlayer.starontology import get_ontology_graph, get_ontology_list

        keys = {_import_key(SHACL_VOCABULARY.value)}
        for info in get_ontology_list():
            for s, p, o in get_ontology_graph(info.name).triples((None, None, None)):
                if isinstance(s, ox.NamedNode) and p.value == _RDF_TYPE and isinstance(o, ox.NamedNode) and o.value == _OWL_ONTOLOGY:
                    keys.add(_import_key(s.value))
        _BUILTIN_KEYS = frozenset(keys)
    return _BUILTIN_KEYS


def is_builtin_import(iri: Any) -> bool:
    """Whether ``owl:imports iri`` names an ontology StarLayer already has (a registered ``starontology`` graph or the SHACL vocabulary): it is
    then satisfied, never passed to a loader and adds no triples."""
    return isinstance(iri, ox.NamedNode) and _import_key(iri.value) in builtin_import_keys()


_KIND_CACHE: dict[int, tuple[Any, bool]] = {}
_KIND_CACHE_MAX = 128


def accepts_kind(imports_loader: Callable[..., Any]) -> bool:
    """Whether the loader declares a keyword parameter named ``kind`` (or ``**kwargs``) and so is passed ``kind=``. Read from its signature once and
    kept per loader (the loader is held with the answer, so its ``id`` is not reused); a callable with no readable signature takes the IRI only."""
    hit = _KIND_CACHE.get(id(imports_loader))
    if hit is not None and hit[0] is imports_loader:
        return hit[1]
    try:
        params = inspect.signature(imports_loader).parameters.values()
    except (TypeError, ValueError):
        params = ()
    answer = any(p.kind is p.VAR_KEYWORD or (p.name == "kind" and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)) for p in params)
    if len(_KIND_CACHE) >= _KIND_CACHE_MAX:
        _KIND_CACHE.pop(next(iter(_KIND_CACHE)))
    _KIND_CACHE[id(imports_loader)] = (imports_loader, answer)
    return answer


def as_loader(imports_loader: Callable[..., Any] | None) -> Any:
    """The ``StarLoader`` that serves an owner's ``imports_loader``: ``None`` stays ``None`` (no loader); a ``StarLoader`` is used as it is; any
    other callable is the function that reads ONE document, and becomes ``StarLoader(fetch=it)``, so it gets the loader's safeguards (the depth
    limit, 10 by default) like the built-in one. The walk down the chain, the cycle check and the depth limit are the resolver's, which asks the
    loader for one document at a time; an owner never sees the depth."""
    if imports_loader is None:
        return None
    from starlayer.graph.star_loader import StarLoader

    return imports_loader if isinstance(imports_loader, StarLoader) else StarLoader(fetch=imports_loader)


def check_depth(iri: Any, depth: int, limit: int | None, context: str) -> None:
    """Raise ``ExecutionError`` kind ``"import"`` (``unresolved`` the IRI) when ``iri`` is reached at ``depth`` and the loader allows only ``limit``."""
    if limit is not None and depth > limit:
        raise ExecutionError(
            f"{context} is {depth} imports deep, past the loader's max_depth={limit}: it is not loaded. Raise max_depth, or set it to None for no limit.",
            kind="import", context=context, unresolved=(iri,),
        )


def call_loader(imports_loader: Callable[..., Any], iri: Any, kind: str) -> Any:
    """The loader's answer for ``iri`` (a ``NamedNode``), ``kind`` (``"graph"`` or ``"rules"``) passed only to a loader that declares it. What the
    loader raises is not caught here; ``check_loaded`` judges what it returns."""
    if accepts_kind(imports_loader):
        return imports_loader(iri, kind=kind)
    return imports_loader(iri)


_EXPECTED = {
    "graph": "a graph or None for a graph import",
    "rules": "rule-set text or a StarRuleSet (or None) for a rules import",
}


def check_loaded(result: Any, iri: Any, kind: str) -> Any:
    """``result`` when it is what a ``kind`` import accepts (``None``; for ``"graph"`` an object with ``triples``; for ``"rules"`` text or a
    ``StarRuleSet``), else ``ExecutionError`` kind ``"import"`` naming what was expected, so a loader that answers a graph import with rule text
    (or the reverse) is told rather than guessed at."""
    if result is None:
        return result
    if kind == "rules":
        from starlayer.sparql._srl_ast import StarRuleSet

        ok = isinstance(result, (str, StarRuleSet))
    else:
        ok = hasattr(result, "triples") and not isinstance(result, (str, bytes))
    if not ok:
        name = getattr(iri, "value", iri)
        raise ExecutionError(
            f"imports_loader returned {type(result).__name__} for the {kind} import <{name}>; expected {_EXPECTED[kind]}.",
            kind="import", context=f"{kind} import <{name}>", unresolved=(iri,),
        )
    return result


@documented(see="03.04")
def can_resolve_import(iri: Any, *, imports_loader: Callable[..., Any]) -> bool:
    """Whether ``imports_loader`` returns a graph for ``iri`` (it is called once, as a graph import; there is no cheaper way to ask)."""
    return check_loaded(call_loader(imports_loader, iri, "graph"), iri, "graph") is not None


class ImportProblems:
    """The unresolved imports of every kind a call read, gathered so that the call raises once (see the module docstring). Each ``add`` is the
    ``ExecutionError`` a single kind would have raised; ``raise_if_any`` raises that error when there is one, and a single error with all the
    IRIs on ``unresolved`` when there are several."""

    __slots__ = ("errors",)

    def __init__(self) -> None:
        self.errors: list[ExecutionError] = []

    def add(self, error: ExecutionError) -> None:
        self.errors.append(error)

    def __bool__(self) -> bool:
        return bool(self.errors)

    @property
    def unresolved(self) -> tuple[Any, ...]:
        found = {i for e in self.errors for i in (e.unresolved or ())}
        return tuple(sorted(found, key=lambda i: i.value))

    def raise_if_any(self) -> None:
        if not self.errors:
            return
        if len(self.errors) == 1:
            raise self.errors[0]
        iris = self.unresolved
        names = ", ".join(f"<{i.value}>" for i in iris)
        raise ExecutionError(
            f"{len(iris)} imports are not resolved ({names}). " + " ".join(str(e) for e in self.errors),
            kind="import", context=f"imports {names}", unresolved=iris,
        ) from self.errors[0]


def owl_imports(g: Any) -> tuple[Any, ...]:
    """The objects of the graph's own ``owl:imports`` triples, deduplicated, in first-seen order. Resolves nothing."""
    return tuple(dict.fromkeys(o for _, _, o in g.triples((None, OWL_IMPORTS, None))))


def has_import_locally(g: Any, iri: Any) -> bool:
    """True iff ``iri`` already has a triple as subject in the graph (its content is co-located, no loader needed)."""
    return next(iter(g.triples((terms.term(iri), None, None))), None) is not None


def _triples(x: Any, pattern: tuple = (None, None, None)) -> list[tuple[Any, Any, Any]]:
    return [(terms.term(s), terms.term(p), terms.term(o)) for s, p, o in x.triples(pattern)]


def _declared(g: Any, malformed: Callable[[Any], Exception] | None = None) -> tuple[Any, ...]:
    """The ``owl:imports`` objects of ``g`` (deduplicated, first seen first). One that is not an IRI is malformed: ``malformed(term)``
    gives the error to raise (a ``FormatError`` kind ``"owl"`` by default)."""
    out = owl_imports(g)
    for o in out:
        if not isinstance(o, ox.NamedNode):
            raise (malformed or _malformed_import)(o)
    return out


def _malformed_import(term: Any) -> Exception:
    return FormatError(f"owl:imports needs an IRI, not {term}", kind="owl", context=f"owl:imports {term}")


@documented(see="03.04")
def unresolved_imports(g: Any) -> tuple[ox.NamedNode, ...]:
    """The imports ``g`` declares that are not satisfied as it is: an ``owl:imports`` IRI that is not a subject of any triple in ``g``, not a
    built-in ontology (``is_builtin_import``) and not the ``owl:versionIRI`` of a present ontology. Deduplicated, sorted by IRI (the same order as ``ExecutionError.unresolved``), ``()``
    when every import is satisfied. Loads nothing; an application reads it after ``resolve_imports()`` raised (or before) to decide what to
    load, and may call again. ``FormatError`` kind ``"owl"`` for an ``owl:imports`` object that is not an IRI."""
    return tuple(sorted((iri for iri in _declared(g) if not _satisfied(g, iri, frozenset(), frozenset())), key=lambda i: i.value))


def _satisfied(g: Any, iri: Any, subjects: Any, versions: Any) -> bool:
    """``iri`` is a subject of ``g`` or of the imported triples (``subjects``), the ``owl:versionIRI`` of a present ontology, or built in."""
    if iri in subjects or iri in versions or has_import_locally(g, iri):
        return True
    if next(iter(g.triples((None, OWL_VERSION_IRI, terms.term(iri)))), None) is not None:
        return True
    return is_builtin_import(iri)


def _unresolved_error(iris: tuple[Any, ...], why: str, loader_name: str) -> ExecutionError:
    names = ", ".join(f"<{i.value}>" for i in iris)
    return ExecutionError(
        f"owl:imports {names} {'is' if len(iris) == 1 else 'are'} not resolved: {why}. Give the object that owns them an imports_loader "
        f"(the graph's, the StarShaclProcessor's or the StarEntailment's; or pass {loader_name}= to this call), a loader that returns a graph "
        "that has each of them as a subject, or set follow_imports=False on the object that owns them to skip them.",
        kind="import", context=f"owl:imports {names}", unresolved=iris,
    )


def resolve_or_raise(g: Any, imports_loader: Callable[[Any], Any | None] | None = None, *,
                     view: Callable[[Any], Any] | None = None, malformed: Callable[[Any], Exception] | None = None,
                     loader_name: str = "imports_loader", collect: ImportProblems | None = None,
                     documents: dict | None = None, snapshot: Callable[[Any, Any], Any] | None = None) -> set[tuple[Any, Any, Any]]:
    """The one resolution every path calls: follow ``g``'s ``owl:imports`` transitively with ``imports_loader`` and return the triples that were
    loaded (the caller merges them as it needs), or raise ``ExecutionError`` kind ``"import"`` (see the module docstring). ``g`` is not changed.

    An import that is already satisfied (a subject of ``g`` or of what was loaded so far, a built-in ontology, a ``owl:versionIRI`` of a
    present ontology) never reaches the loader; one fetched once is not fetched again, and a versioned and an unversioned name of one
    module are fetched once. Further imports are read from every ``owl:imports`` triple of a loaded graph. ``view`` turns a loader's result into a graph with ``triples(pattern)`` (default: as it is), ``malformed``
    builds the error for an ``owl:imports`` object that is not an IRI and ``loader_name`` is the name of the loader parameter in messages.
    With ``collect`` an unresolved import is added there (and what was loaded returned) instead of raising, so the caller can gather the other
    kinds of import before it raises once. ``imports_loader`` is a ``StarLoader`` or a function that reads one document (``as_loader`` wraps it): the
    loader's ``max_depth`` is the deepest import the closure may reach (``g``'s own imports are depth 1, theirs 2, and so on, counted along the
    shortest way a document is reached); one deeper raises, it is never skipped. With ``documents`` (a dict the caller keeps, import IRI to
    document) a document already there is not asked for again, and each one loaded is stored there through ``snapshot(document, iri)``."""
    loader = as_loader(imports_loader)
    limit = loader.max_depth if loader is not None else None
    fetched: set = set()
    canonical_seen: set = set()
    imported: set = set()
    subjects: set = set()
    versions: set = set()
    declared: list = list(_declared(g, malformed))
    pending = list(declared)
    depth: dict = {iri: 1 for iri in declared}
    while pending:
        iri = pending.pop(0)
        if iri in fetched:
            continue
        fetched.add(iri)
        if loader is None or _satisfied(g, iri, subjects, versions):
            continue
        check_depth(iri, depth[iri], limit, f"owl:imports <{iri.value}>")
        try:
            result = documents[iri] if documents is not None and iri in documents else loader(iri, "graph")
        except Exception as exc:
            raise ExecutionError(
                f"owl:imports <{iri.value}> cannot be loaded: {type(exc).__name__}: {exc}",
                kind="import", context=f"owl:imports <{iri.value}>", unresolved=(iri,),
            ) from exc
        if check_loaded(result, iri, "graph") is None:
            continue
        if documents is not None and iri not in documents:
            result = documents[iri] = snapshot(result, iri) if snapshot is not None else result
        triples = _triples(view(result) if view is not None else result)
        canonical = next((s for s, p, o in triples if p == OWL_VERSION_IRI and o == iri), iri)
        if canonical in canonical_seen:
            continue
        canonical_seen.add(canonical)
        fetched.add(canonical)
        imported.update(triples)
        for s, p, o in triples:
            subjects.add(s)
            if p == OWL_VERSION_IRI:
                versions.add(o)
            elif p == OWL_IMPORTS:
                if not isinstance(o, ox.NamedNode):
                    raise (malformed or _malformed_import)(o)
                if o not in declared:
                    declared.append(o)
                if o not in fetched:
                    pending.append(o)
                    depth.setdefault(o, depth.get(iri, 1) + 1)
    missing = tuple(sorted((iri for iri in declared if not _satisfied(g, iri, subjects, versions)), key=lambda i: i.value))
    if missing:
        why = (f"no loader was given (no {loader_name} for these imports)" if loader is None
               else f"{loader_name} returned no graph that has {'it' if len(missing) == 1 else 'them'} as a subject")
        error = _unresolved_error(missing, why, loader_name)
        if collect is None:
            raise error
        collect.add(error)
    return imported


#: resolved imports kept per store (the most recently used first dropped last)
MAX_CACHED = 4


class ImportsCache:
    """The resolved imports of the graphs of one store (``StoreVersion.imports``): one lock, so a loader runs at most once for a graph
    that two threads ask for at the same time (it is called with the lock held, so it must not wait on another thread that asks this
    store for its imports)."""

    __slots__ = ("entries", "lock")

    def __init__(self) -> None:
        self.entries: OrderedDict[tuple, tuple[Any, Any, frozenset]] = OrderedDict()
        self.lock = threading.RLock()

    def clear(self) -> None:
        with self.lock:
            self.entries.clear()


def _read_key(g: Any) -> tuple | None:
    """What a graph object reads of its store (the cache key part), or ``None`` for an object that is not cached."""
    from starlayer.graph.core import StarDataset, StarGraph

    if isinstance(g, StarDataset):
        return ("dataset", g.default_union)
    if isinstance(g, StarGraph):
        return ("graph", g.identifier)
    name = getattr(g, "graph_name", None)
    if name is not None and hasattr(g, "store"):
        try:
            hash(name)
        except TypeError:
            return None
        return ("view", name)
    return None


def _cache_of(version: Any) -> ImportsCache:
    from starlayer.graph.execution import union

    with union._lock:
        if version.imports is None:
            version.imports = ImportsCache()
        return version.imports


def clear_cached_imports(g: Any) -> None:
    """Drop the resolved imports kept for the store of ``g`` (the next consumer resolves again)."""
    version = getattr(g, "_version", None)
    if version is not None and version.imports is not None:
        version.imports.clear()


def graph_imports(g: Any, imports_loader: Callable[[Any], Any | None] | None = None, *,
                  view: Callable[[Any], Any] | None = None, malformed: Callable[[Any], Exception] | None = None,
                  loader_name: str = "imports_loader",
                  collect: ImportProblems | None = None, own_settings: bool = True) -> frozenset[tuple[Any, Any, Any]]:
    """The one accessor every consumer of ``g``'s ``owl:imports`` calls: the triples its import closure loads (``frozenset``, empty
    when nothing is imported; ``g`` itself is not changed and does not hold them), or ``ExecutionError`` kind ``"import"`` (see the
    module docstring). ``imports_loader`` overrides ``g.imports_loader`` for this call (``None``: the graph's own loader, when ``own_settings``; a graph
    object that has none, for instance an engine view, has no loader). This function never reads ``follow_imports``: a caller that does not follow
    its imports does not call it.

    A graph of a store (``StarGraph``, ``StarDataset``, an engine view) keeps the result per store, keyed by what it reads
    (its graph, or the dataset and ``default_union``) and the loader object, and valid while the store's write count
    (``execution/union.py``) is unchanged: a write made through this package, a ``parse``, ``clear`` or ``remove`` drops it; a write on a
    raw store reference does not (``union.touch()`` after it). A loader that returns different graphs later is not seen until then or
    ``clear_cached_imports``. ``view`` and ``malformed`` are the consumer's way of reading a loader's graph and of naming a malformed
    ``owl:imports`` object; they are not part of the key. With ``own_settings`` false the graph's own loader is not read (a shapes graph, an
    ontology graph: the owner of the imports gives its loader). With ``collect`` an unresolved import is added there and nothing is kept, so the caller raises once
    for every kind (``ImportProblems``); the result is then what could be loaded."""
    if imports_loader is None and own_settings:
        imports_loader = getattr(g, "imports_loader", None)
    version = getattr(g, "_version", None)
    read = _read_key(g) if version is not None else None
    if read is None:
        return frozenset(resolve_or_raise(g, imports_loader, view=view, malformed=malformed, loader_name=loader_name, collect=collect))
    key = (read, id(imports_loader) if imports_loader is not None else None)
    cache = _cache_of(version)
    with cache.lock:
        stamp = version.stamp()  # before the loader runs: a write that lands during it leaves the result stale
        hit = cache.entries.get(key)
        if hit is not None and hit[0] == stamp:
            cache.entries.move_to_end(key)
            return hit[2]
        problems = ImportProblems()
        result = frozenset(resolve_or_raise(g, imports_loader, view=view, malformed=malformed, loader_name=loader_name, collect=problems))
        if problems:
            if collect is None:
                problems.raise_if_any()
            for error in problems.errors:
                collect.add(error)
            return result  # not kept: an incomplete result must not be served later
        cache.entries[key] = (stamp, imports_loader, result)  # the loader is held, so its ``id`` in the key is not reused
        cache.entries.move_to_end(key)
        while len(cache.entries) > MAX_CACHED:
            cache.entries.popitem(last=False)
        return result


def ontology_imports(ont_graph: Any, imports_loader: Callable[..., Any] | None = None, *, follow: bool = True,
                     collect: ImportProblems | None = None) -> frozenset[tuple[Any, Any, Any]]:
    """The triples the ``owl:imports`` of an ``ont_graph`` load, read with ``imports_loader`` (``StarEntailment.imports_loader``; the ontology graph's own
    loader and ``follow_imports`` are not read, nor the data graph's). ``ont_graph`` is a graph or an iterable of triples, which counts only when it holds
    an ``owl:imports`` triple. ``frozenset()`` for ``None``, nothing imported, ``follow=False`` (``StarEntailment.follow_imports``); ``collect`` as for ``graph_imports``."""
    if ont_graph is None or not follow:
        return frozenset()
    if not hasattr(ont_graph, "triples"):
        try:
            declared = [t for t in ont_graph if isinstance(t, tuple) and len(t) == 3 and t[1] == OWL_IMPORTS]
        except TypeError:
            return frozenset()  # not triples at all: the caller says so when it reads them
        if not declared:
            return frozenset()
        from starlayer.graph import core

        ont_graph = core.StarGraph()
        ont_graph.extend(declared)
    return graph_imports(ont_graph, imports_loader, collect=collect, own_settings=False)


def resolve_imports(g: Any, *, imports_loader: Callable[[Any], Any | None] | None = None, mode: str = "full", target_graph: Any = None) -> Any:
    """Follow the graph's ``owl:imports`` transitively and merge the result. ``mode`` is "full" (a new graph: self plus the
    imports), "delta" (a new graph with only the triples self lacks) or "in-place" (add the delta to self). Cycles and a
    versioned/unversioned pair of the same module are fetched once.

    Every declared import must be resolved or the call raises (``resolve_or_raise``): ``ExecutionError`` kind ``"import"`` for an import
    that is not a subject of the graph after loading (no ``imports_loader``, one that returns ``None`` or a graph without it, with the IRIs on
    ``error.unresolved``), the same kind wrapping a loader's own exception. The call is explicit, so the graph's ``follow_imports`` is not read; ``imports_loader`` overrides the
    graph's own ``imports_loader`` for this call (``graph_imports``)."""
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {sorted(VALID_MODES)}, got {mode!r}")
    if mode == "in-place" and target_graph is not None:
        raise ValueError("target_graph is meaningless with mode='in-place' - it mutates self directly.")

    all_imported = graph_imports(g, imports_loader)

    delta = set(all_imported) - set(g.triples())
    if mode == "in-place":
        g.extend(delta)
        return g
    if mode == "delta":
        if target_graph is None:
            result = g.empty_like()
        elif hasattr(target_graph, "extend") and hasattr(target_graph, "store"):
            result = target_graph
        else:
            raise TypeError(f"resolve_imports() target_graph must be a StarGraph or StarDataset, not {type(target_graph).__name__}.")
        result.extend(delta)
        return result
    if target_graph is None:
        from starlayer.graph.core import StarGraph

        target_graph = StarGraph(prefixes=dict(g.prefixes), imports_loader=g.imports_loader, follow_imports=getattr(g, 'follow_imports', False))
    elif not (hasattr(target_graph, "extend") and hasattr(target_graph, "store")):
        raise TypeError(f"resolve_imports() target_graph must be a StarGraph or StarDataset, not {type(target_graph).__name__}.")
    target_graph.extend(list(g.triples()) + list(delta))
    return target_graph
