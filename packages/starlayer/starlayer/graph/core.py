"""``StarGraph`` (one graph of a store) and ``StarDataset`` (the whole store): composition wrappers over a ``pyoxigraph.Store``.

Terms are pyoxigraph terms. rdflib is not imported here; a caller may still pass rdflib / StarLayer terms, which are converted
on the way in (see ``terms.term``). These are the library's graph classes (``starlayer.graph.StarGraph`` / ``StarDataset``).
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import Any

import pyoxigraph as ox

from starlayer import help_examples as _examples
from starlayer.help import Help, class_help, documented
from starlayer.errors import ExecutionError, FormatError
from starlayer.graph import config, formats, lexical, ntversion, qnames, terms
from starlayer.graph._detached import detached
from starlayer.graph._versions import require_supported_pyoxigraph
from starlayer.graph.config import DEFAULT_PREFIX_SET
from starlayer.graph.prefixes import StarPrefixSet
from starlayer.sparql.prefix_resolution import explicit_map
from starlayer.graph.execution import run, union
from starlayer.graph.execution.result import Result
from starlayer.graph.ox_store import OxStore
from starlayer.graph.show import Showable
from starlayer import last_operation as _lo
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from starlayer.graph.star_loader import StarLoader


require_supported_pyoxigraph()

_ABSOLUTE_IRI = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*:")
_TURTLE_LIKE = (ox.RdfFormat.TURTLE, ox.RdfFormat.TRIG)
# The syntaxes that define a version declaration (RDF 1.2 Turtle, TriG, N-Triples, N-Quads): the line written for "1.2".
_VERSION_LINE = {
    ox.RdfFormat.TURTLE: b'@version "1.2" .\n',
    ox.RdfFormat.TRIG: b'@version "1.2" .\n',
    ox.RdfFormat.N_TRIPLES: b'VERSION "1.2"\n',
    ox.RdfFormat.N_QUADS: b'VERSION "1.2"\n',
}


def _uses_rdf12(items: Iterable[Any]) -> bool:
    """True when a triple or quad has a triple term as its object or a base-direction literal: what RDF 1.1 cannot say."""
    for i in items:
        o = i.object
        if isinstance(o, ox.Triple) or (isinstance(o, ox.Literal) and o.direction is not None):
            return True
    return False


@documented(see="07.01")
def as_store(x: Any) -> ox.Store:
    """The ``pyoxigraph.Store`` behind a wrapper, an ``OxigraphGraph`` view, or a bare store."""
    from starlayer.graph.endpoint import BackedStore

    if isinstance(x, (ox.Store, BackedStore)):
        return x
    s = getattr(x, "store", None)
    if isinstance(s, (ox.Store, BackedStore)):
        return s
    raise TypeError(f"expected a StarGraph, StarDataset or pyoxigraph.Store, not {type(x).__name__}")


_IRI_OR_STRING = re.compile(
    r"\\."  # an escaped character of a prefixed name's local part (``b:it\'s``): its quote does not open a string
    r'|"""(?:[^"\\]|\\.|"(?!""))*"""'  # long strings first
    r"|'''(?:[^'\\]|\\.|'(?!''))*'''"
    r'|"(?:[^"\\\n]|\\.)*"'
    r"|'(?:[^'\\\n]|\\.)*'"
    r'|<[^<>\s"{}|^`\\]*>',  # an IRI reference
    re.S,
)


def _strip_unused_prefixes(text: str, only: Iterable[str] | None = None) -> str:
    """Drop the ``@prefix`` header lines Oxigraph wrote for prefixes the body does not use (it declares every prefix it is given); with ``only``, just those
    of the named prefixes."""
    only = None if only is None else set(only)
    lines = text.split("\n")
    n = 0
    decl = re.compile(r"@prefix ([^\s:]*): <[^>]*> \.$")
    while n < len(lines) and (lines[n].startswith("@base ") or decl.match(lines[n])):
        n += 1
    head, body = lines[:n], "\n".join(lines[n:])
    # Look for prefixed names only outside IRIs and strings, but everywhere else: after ``^^`` (a datatype), inside ``<<( )>>``,
    # ``<< >>``, ``{| |}`` and after ``~``. (A lookbehind on ``^^`` here used to hide a prefix used only as a datatype.)
    names = _IRI_OR_STRING.sub(" ", body)
    keep = []
    for line in head:
        m = decl.match(line)
        if m is None:
            keep.append(line)
            continue
        p = m.group(1)
        used = (only is not None and p not in only) or re.search(r"(?<![\w.\-:%])" + re.escape(p) + r":", names)
        if used:
            keep.append(line)
    return "\n".join([*keep, body])


def _strip_unused_xmlns(text: str, names: Iterable[str]) -> str:
    """Drop the ``xmlns:name`` declarations of RDF/XML for the named prefixes that no element or attribute uses (Oxigraph declares every prefix it is given)."""
    for name in names:
        if not re.search(r"(?:<|</|\s)" + re.escape(name) + r":", text):
            text = re.sub(r'\s+xmlns:' + re.escape(name) + r'="[^"]*"', "", text, count=1)
    return text


_NCNAME = re.compile(r"[^\W\d][\w.\-]*")


def _xml_safe_blank_nodes(items: Iterable[Any]) -> Iterable[Any]:
    """The triples or quads with every blank node whose label is not an XML NCName (``1``, ``0a:b``) relabelled: RDF/XML
    writes the label as ``rdf:nodeID``, which must be an NCName. A graph with only valid labels is returned as it was."""
    items = list(items)
    labels: set[str] = set()

    def scan(t: Any) -> None:
        if isinstance(t, ox.BlankNode):
            labels.add(t.value)
        elif isinstance(t, ox.Triple):
            for x in (t.subject, t.predicate, t.object):
                scan(x)

    for i in items:
        for x in (i.subject, i.predicate, i.object, *([i.graph_name] if isinstance(i, ox.Quad) else [])):
            scan(x)
    bad = sorted(x for x in labels if not _NCNAME.fullmatch(x))
    if not bad:
        return items
    taken, new, n = set(labels), {}, 0
    for old in bad:
        while f"b{n}" in taken:
            n += 1
        new[old] = f"b{n}"
        taken.add(f"b{n}")

    def fix(t: Any) -> Any:
        if isinstance(t, ox.BlankNode):
            return ox.BlankNode(new[t.value]) if t.value in new else t
        if isinstance(t, ox.Triple):
            return ox.Triple(fix(t.subject), t.predicate, fix(t.object))
        return t

    if items and isinstance(items[0], ox.Quad):
        return [ox.Quad(fix(q.subject), q.predicate, fix(q.object), fix(q.graph_name)) for q in items]
    return [ox.Triple(fix(t.subject), t.predicate, fix(t.object)) for t in items]


def _no_backend(backend: Any) -> None:
    if backend is not None:
        raise TypeError(
            f"backend={backend!r} is not an option of the Oxigraph wrapper: it is always an Oxigraph store speaking RDF 1.2. "
            "Choose the storage with store= (a pyoxigraph.Store) or path= (an on-disk store), or hold a graph of a remote SPARQL "
            "endpoint with endpoint= (an Endpoint); a query can also read one with SERVICE"
        )


def _read_input(data: Any, source: Any, file: Any) -> tuple[dict[str, Any], str | None]:
    """The ``ox.parse`` keyword for the input, and a path hint for format guessing."""
    given = [x for x in (data, source, file) if x is not None]
    if len(given) != 1:
        raise ValueError("parse() needs exactly one of data=, source= or file=")
    obj = given[0]
    if data is not None:
        if not isinstance(obj, (str, bytes, bytearray)) and not hasattr(obj, "read"):
            raise TypeError(f"data= must be str or bytes, not {type(obj).__name__}")
        return {"input": obj}, None
    if hasattr(obj, "read"):
        return {"input": obj}, getattr(obj, "name", None)
    if isinstance(obj, (str, os.PathLike)):
        text = os.fspath(obj)
        if text.startswith(("http://", "https://")):
            import urllib.request

            req = urllib.request.Request(text, headers={"Accept": "text/turtle, application/rdf+xml;q=0.9, */*;q=0.1"})
            with urllib.request.urlopen(req) as resp:  # noqa: S310
                return {"input": resp.read()}, text
        if text[:5].lower() == "file:":  # a file: URL names a local path
            import urllib.parse
            import urllib.request

            text = urllib.request.url2pathname(urllib.parse.urlparse(text).path)
        return {"path": text}, text
    raise TypeError(f"cannot read RDF from {type(obj).__name__}")


_UNDECLARED_PREFIX = re.compile(r"The prefix (.*?): has not been declared")


def _parse_with_default_prefixes(kw: dict[str, Any], fmt: ox.RdfFormat, base: str | None, rename_blank_nodes: bool,
                                 defaults: Mapping[str, str]) -> tuple[list[Any], Any, lexical.Rewrites, dict[str, str]]:
    """Read a Turtle or TriG document whole; a prefix it uses without declaring, and ``defaults`` has, is declared in front of it and the document is
    read again (Oxigraph's parser takes no prefixes, so its error for an undeclared prefix is what finds them). Returns the quads, the parser that
    read them (its ``prefixes`` include the ones added), the literal rewrites of that read and the prefixes added. Any other error, and one for a prefix
    ``defaults`` lacks, is raised as it is (a first-line column is moved back by the declarations)."""
    if "path" in kw:
        with open(kw["path"], "rb") as handle:
            data = handle.read()
    else:
        raw = kw["input"].read() if hasattr(kw["input"], "read") else kw["input"]
        data = raw.encode("utf-8") if isinstance(raw, str) else bytes(raw)
    added: dict[str, str] = {}
    while True:
        header = "".join(f"@prefix {p}: <{n}> . " for p, n in added.items())  # on the first line, so no line number moves
        parser = ox.parse(header.encode("utf-8") + data, format=fmt, base_iri=base, rename_blank_nodes=rename_blank_nodes)
        rewrites = lexical.Rewrites()
        try:
            return list(lexical.watch(parser, rewrites)), parser, rewrites, added
        except SyntaxError as error:
            found = _UNDECLARED_PREFIX.search(str(error)) if type(error) is SyntaxError else None
            if found is None or found[1] in added or found[1] not in defaults:
                if added and error.lineno == 1 and error.offset:
                    error.offset = max(1, error.offset - len(header))
                raise
            added[found[1]] = str(defaults[found[1]])



#: ``infer()``'s ``entailment`` when it is not given (``None`` is a real value there: no regime)
class _NotGiven:
    def __repr__(self) -> str:
        return "<this graph's entailment>"


_NOT_GIVEN: Any = _NotGiven()


class _Description(Showable):
    """A graph or dataset described (``_Base._describe``), for ``to_dict()`` and ``to_json()``: it is not shown as the graph, which ``show`` leaves out."""

    def __init__(self, graph: Any) -> None:
        self._graph = graph

    def _show(self, terms: Any) -> dict[str, Any]:
        return self._graph._describe(terms)


class _Base:
    """What a single graph (``StarGraph``) and the dataset share. Subclasses define ``_pattern_graph`` and ``_union``.

    ``SETTINGS`` names the settings, the properties that can be assigned: ``imports_loader``, ``follow_imports``, ``entailment`` and ``prefixes``.

    ``to_dict()`` / ``to_json()`` DESCRIBE the object and never write its triples, so a graph or dataset has no ``from_dict()`` / ``from_json()`` (``serialize()`` and ``parse()`` move the triples)."""

    #: the names of this object's settings (the constructor arguments that are settings), in the order ``to_dict()`` lists them
    SETTINGS = ("imports_loader", "follow_imports", "entailment", "prefixes")

    #: what the last basic method did, when ``starlayer.RECORD_LAST_OPERATION`` is on (``None`` otherwise); see ``starlayer.last_operation``
    last_operation: Any = None
    #: the engine's term model is pyoxigraph's (the SHACL engine reads these)
    engine_terms = True
    preserves_lexical_forms = False
    native_sparql = True

    @classmethod
    def help(cls, group: str | None = None) -> Help:
        """What this class is and what its public methods and settings do, in groups, as a ``Help``; ``group`` shows one group
        (``StarGraph.help("Change")``), and ``StarGraph.query.help()`` is the help of one method."""
        return class_help(cls, group)

    store: ox.Store
    _prefixes: StarPrefixSet
    _prefix_owner: Any = None  # the dataset a view was taken from, which holds the one map they share
    _path: str | None = None
    _imports_loader: StarLoader | None = None
    _follow_imports: bool = False
    _entailment: Any = None  # a StarEntailment, or None while none was given (the property then reads as the object of no regime)

    @property
    @documented(group="Prefixes")
    def prefixes(self) -> StarPrefixSet:
        """The graph's prefixes. Given a dict, pairs or nothing (``prefixes=`` or by assignment here), the graph has a ``StarPrefixSet`` of its
        own (INTERNAL) and this is that set, fully editable (also through ``bind()`` and ``unbind()``). Given a ``StarPrefixSet``, the graph
        holds that very set (SHARED), so any number of graphs and datasets can hold one set and all see every change the caller makes to it;
        this is then a read-only view of it (``readonly``), and every write through it, ``bind()`` and ``unbind()`` raise ``ExecutionError``
        kind ``"shared"``. Assigning a view gives the same sharing. A graph taken from a dataset uses the dataset's prefixes (the view
        too, when the dataset shares a set), and it cannot be given another: assign them on the dataset. ``parse()`` records the prefixes its
        document declares in an internal set (never replacing a binding it has) and none in a shared one. ``copy()`` of a graph with a shared set holds the same set; any other
        copy gets its own bindings. A prefix or namespace that is not valid is a ``ValueError`` and changes nothing."""
        owner = self._prefix_owner
        return self._prefixes if owner is None else owner.prefixes

    @prefixes.setter
    def prefixes(self, value: Any) -> None:
        if self._prefix_owner is not None:
            raise AttributeError(f"{type(self).__name__}.prefixes cannot be assigned on a graph taken from a dataset: it uses the dataset's prefixes, "
                                 "so assign them on the dataset (dataset.prefixes = ...) or edit them in place")
        self._prefixes = _as_prefixes(value, type(self).__name__ + ".prefixes")

    def _carry_prefixes(self, target: Any) -> None:
        """Give ``target`` (a copy of this graph) the prefixes a copy has: the same shared set when this graph shares one, else a copy of the bindings."""
        held = self.prefixes
        target._prefixes = held._view() if held.readonly else held.copy()

    # ---- construction ------------------------------------------------------------------------------------------
    def _set_imports(self, loader: Callable[..., Any] | None, follow_imports: bool = False) -> None:
        self.imports_loader = loader
        self.follow_imports = follow_imports

    def _set_held_entailment(self, entailment: Any) -> None:
        """Hold ``entailment`` as given at construction or carried by a copy (the object itself, so a copy shares it); ``None`` holds nothing."""
        self._entailment = None if entailment is None else self._resolved_entailment(entailment)

    @staticmethod
    def _resolved_entailment(value: Any) -> Any:
        from starlayer.graph.entailment import star_entailment

        return star_entailment.resolve(value)

    def _init_store(self, store: Any, path: Any, prefixes: StarPrefixSet | Mapping[str, str] | None) -> None:
        if store is not None and path is not None:
            raise ValueError("give a store or a path, not both")
        self.store = as_store(store) if store is not None else ox.Store(os.fspath(path) if path is not None else None)
        self._path = os.fspath(path) if path is not None else None
        self._prefixes = _as_prefixes(prefixes)
        self._hold_version()

    def _hold_version(self) -> None:
        """Keep the write count (and the registry of the ``StarEntailment`` objects that hold copies of it) of this store alive as long as this wrapper is (``union._versions`` holds it weakly)."""
        self._version = union.version_of(self.store)

    # ---- a graph held by an endpoint (``StarGraph(endpoint=...)``) ---------------------------------------------
    @documented(group="Parse and write")
    def sync(self) -> Any:
        """Pull the graph from the endpoint again, replacing the local copy (a graph that has no endpoint is already in sync)."""
        if hasattr(self.store, "sync"):
            self.store.sync()
        return self

    @documented(group="Read")
    def as_store(self) -> ox.Store:
        """The underlying Oxigraph store; a caller that writes to it directly should know the graph's cached views go stale."""
        union.touch(self.store)  # the caller may write to it: a deduplicated copy of the union is stale from now on
        return self.store

    # ---- StarLayer helpers (thin delegates; the code lives in graph/) -------------------------------------
    # ---- describing the object (never its triples)
    def _describe(self, terms: Any) -> dict[str, Any]:
        """What ``to_dict()`` / ``to_json()`` write: the object described, not its content."""
        loader = self._imports_loader
        out: dict[str, Any] = {"type": type(self).__name__}
        if isinstance(self, StarDataset):
            out["default_union"] = self._union
            out["quads"] = len(self)
        else:
            identifier = self._g
            out["identifier"] = None if isinstance(identifier, ox.DefaultGraph) else terms(identifier)
            out["triples"] = len(self)
        out["follow_imports"] = self._follow_imports
        out["imports_loader"] = None if loader is None else getattr(loader, "__qualname__", type(loader).__name__)
        out["entailment"] = self.entailment._show(terms)
        out["prefixes"] = self.prefixes.to_dict()
        return out

    @documented(group="As data")
    def to_dict(self) -> dict[str, Any]:
        """The object described as plain Python values, and never its triples: the identifier (a graph) or ``default_union`` (a dataset), the number of triples
        or quads, ``follow_imports``, the imports loader by name, the entailment as ``StarEntailment.to_dict()`` writes it, and the prefixes."""
        return _Description(self).to_dict()

    @documented(group="As data")
    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The description of ``to_dict()`` as JSON text (never the triples: ``serialize()`` writes those); ``iris``, ``prefix_map`` and ``typed`` are those of
        the other ``to_json()`` methods."""
        return _Description(self).to_json(indent, iris, prefix_map, typed)

    # ---- the graph-first forms of the basic methods: the graph is the subject and a configuration the argument. The configuration's own method
    # ---- is the implementation and takes the graph, so the two always give the same answer (no recursion: they hand over, never back).
    @documented(group="Run a configuration", see="04.01")
    def apply_srl_rules(self, rules: Any) -> Any:
        """Run SRL rules on this graph: ``rules`` is a ``StarRuleSet`` or SRL text (the same as ``StarRuleSet(text)`` with its defaults), and nothing else is
        taken (a second argument or any keyword is a ``TypeError``). It is ``rules.apply_srl_rules(graph)`` and returns what that returns: a graph holding
        only the triples the rules derive. The rule set's own entailment and settings apply, over what this graph makes of itself (its imports, then its held
        ``entailment``)."""
        from starlayer.sparql import StarRuleSet

        if _lo.enabled():
            _lo.record(self, "apply_srl_rules", rules)
        if isinstance(rules, str):
            rules = StarRuleSet(rules)
        elif not isinstance(rules, StarRuleSet):
            raise TypeError(f"apply_srl_rules() takes SRL text or a StarRuleSet, not {type(rules).__name__}")
        return _lo.hand_over(rules.apply_srl_rules, self)

    @documented(group="Run a configuration", see="05.08")
    def apply_shacl_rules(self, shapes: Any) -> Any:
        """Run SHACL rules on this graph: ``shapes`` is a ``StarShacl`` or a shapes graph (the same as ``StarShacl(shapes)`` with its
        defaults), and nothing else is taken. It is ``processor.apply_shacl_rules(graph)`` and returns what that returns: a ``RulesResult`` holding only the
        triples the rules produced."""
        if _lo.enabled():
            _lo.record(self, "apply_shacl_rules", shapes)
        return _lo.hand_over(self._processor(shapes, "apply_shacl_rules").apply_shacl_rules, self)

    @documented(group="Run a configuration", see="05.01")
    def validate(self, shapes: Any) -> Any:
        """Validate this graph: ``shapes`` is a ``StarShacl`` or a shapes graph (the same as ``StarShacl(shapes)`` with its defaults), and
        nothing else is taken. It is ``processor.validate(graph)`` and returns what that returns: a ``ValidationReport``."""
        if _lo.enabled():
            _lo.record(self, "validate", shapes)
        return _lo.hand_over(self._processor(shapes, "validate").validate, self)

    @staticmethod
    def _processor(given: Any, method: str) -> Any:
        """``given`` as a ``StarShacl``: itself, or one made from a shapes graph with its defaults; ``TypeError`` for anything else."""
        from starlayer.shacl import StarShacl

        if isinstance(given, StarShacl):
            return given
        if isinstance(given, _Base):
            return StarShacl(given)
        raise TypeError(f"{method}() takes a StarShacl or a shapes graph, not {type(given).__name__}")

    @documented(group="Query and infer", see="02.06", example=_examples.INFER)
    def infer(self, entailment: Any = _NOT_GIVEN, *, mode: str = "full") -> Any:
        """``starlayer.graph.entailment.infer.infer`` on this graph: what an entailment entails, as a new graph (``mode="full"``, the default: this graph's own
        triples and the entailed ones) or only the entailed triples that are not in the base (``mode="delta"``); any other mode is a ``ValueError``. There
        is no in-place mode: ``g.extend(g.infer(mode="delta"))`` adds them.

        Not given an ``entailment``, the call uses this graph's own (``entailment``: what it holds, over the graph and its imports); a graph that holds none
        entails nothing ("full" returns a new graph equal to this one, "delta" an empty graph). Given one (a ``StarEntailment``, or the shorthand: a regime
        or an iterable of regimes), the call CHAINS as every object that targets the graph does: the entailment runs over what the graph makes of itself (its
        imports when it follows them, then its held entailment), and the result holds only what the given one adds beyond that base. The held entailment's
        triples, the imports and the ontology are in the base and in no result. ``g.infer(ENTAILMENT.RDFS)`` is the common case on a graph that holds
        none; ``g.stored().infer(E)`` runs ``E`` alone (no imports, no held entailment). With ``follow_imports`` true the base includes the graph's resolved
        imports, with it false no import of this graph is read."""
        from starlayer.graph.entailment import infer as m

        if _lo.enabled():
            from starlayer.graph.entailment import star_entailment as _se

            _lo.record(self, "infer", None if entailment is _NOT_GIVEN or entailment is None else _se.resolve(entailment))
        if entailment is _NOT_GIVEN:
            return m.infer(self, self._entailment, mode=mode)
        from starlayer.graph.entailment import star_entailment

        settings = None if entailment is None else star_entailment.resolve(entailment)  # None: no regime, nothing is entailed
        held = star_entailment.held_entailment(self)
        if held is None:
            return m.infer(self, settings, mode=mode)
        if mode not in m.VALID_INFER_RETURN_MODES:
            raise ValueError(f"mode must be one of {sorted(m.VALID_INFER_RETURN_MODES)}, got {mode!r}")
        delta = m.infer(held.view(self), settings, mode="delta")  # what the graph makes of itself is the base, and the given entailment adds to it
        if mode == "delta":
            return delta
        result = m._new_result(self)
        result.extend(list(self.triples()) + list(delta))
        return result

    @documented(group="Imports")
    def owl_imports(self) -> tuple[Any, ...]:
        """The objects of this graph's own ``owl:imports`` triples, without resolving any."""
        from starlayer.graph import imports
        return imports.owl_imports(self)

    @documented(group="Imports")
    def has_import_locally(self, iri: Any) -> bool:
        """True when ``iri`` already has a triple as subject in this graph, so its content is here and no loader is needed."""
        from starlayer.graph import imports
        return imports.has_import_locally(self, iri)

    @documented(group="Imports")
    def resolve_imports(self, **kw: Any) -> Any:
        """Follow this graph's ``owl:imports`` and merge them: ``mode`` is ``"full"``, ``"delta"`` or ``"in-place"``. The graph's own settings decide how: it
        needs ``follow_imports=True`` and an ``imports_loader``, and a graph that does not follow its imports raises ``ExecutionError`` kind ``"import"`` if it
        declares an import that is not already satisfied (a graph with none resolves to itself)."""
        from starlayer.graph import imports
        return imports.resolve_imports(self, **kw)

    # ---- the graph's own import settings (``graph/imports.py``) -------------------------------------------------
    @property
    @documented(group="Imports")
    def imports_loader(self) -> StarLoader | None:
        """How this graph's ``owl:imports`` are loaded: ``loader(iri)`` (a ``NamedNode``; ``loader(iri, *, kind)`` is also passed ``kind="graph"``) returns a
        graph or ``None`` (the one ``imports_loader`` contract of ``starlayer.graph.imports``; ``None`` as the loader: nothing is loaded; an import that is not
        a subject of the graph nor built in then raises when an operation needs it). The loader of the data graph's imports when
        ``follow_imports`` is true (every action then reads the resolved copy, see ``follow_imports``) and of ``resolve_imports()`` and ``resolved_imports()``
        (``resolved_imports()`` can be given another for a call); a ``StarEntailment``'s loader never replaces it (that one serves the ontology graph's imports, and a processor's or a rule set's loader serves the shapes graph's and the rule set's). Set at
        construction (``imports_loader=``) or here; a copy, a ``+`` result, a view of a dataset and pickling carry it (a ``StarLoader`` is plain
        settings; Python cannot pickle a loader subclass that holds a lambda or a local function). Changing it applies at the next consumption."""
        return self._imports_loader

    @imports_loader.setter
    def imports_loader(self, loader: StarLoader | None) -> None:
        from starlayer.graph.imports import check_imports_loader

        check_imports_loader(loader)
        self._imports_loader = loader

    @property
    def entailment(self) -> Any:
        """The ``StarEntailment`` this graph holds: what was given at construction or assigned (a ``StarEntailment`` is held as it is, shared by
        identity; a regime or an iterable of regimes is the shared default object of that set), else the object of no regime. A graph that holds
        one with a regime or an ``ont_graph`` is only ever read as what it makes of the graph: every action that targets the graph (``query()``,
        ``StarQuery``, ``StarRuleSet``, the SHACL processor, forms and the rest) reads the graph, its imports (when it follows them), the
        ontology and what the regimes entail, and keeps that copy. The entailment of another object that targets the graph (a ``StarQuery``,
        a rule set, the SHACL processor) works over that result (the graph's, then the caller's) and can neither replace nor drop it. The graph's own
        methods use it: ``query()`` takes no ``entailment`` (the entailment is this property), and ``infer()`` uses it when it is given none and chains a given one over it
        (see ``infer()``). To see another transformation of the same data, make a view with ``stored()`` (the same store, with no imports, loader or entailment) and set its ``entailment``
        (and ``follow_imports`` / ``imports_loader`` if imports are wanted); two such views compare two regimes. A copy, a ``+``
        result and a view of a dataset carry it (the same object); pickling carries it by its settings (a ``StarEntailment`` pickles; Python cannot pickle one
        that holds a lambda or a local function, in its ``imports_loader`` for instance)."""
        return self._resolved_entailment(self._entailment)

    @entailment.setter
    def entailment(self, value: Any) -> None:
        self._set_held_entailment(value)

    @property
    @documented(group="Imports")
    def follow_imports(self) -> bool:
        """Whether this graph owns its ``owl:imports`` closure (``False``, the default: none of its imports is loaded, for any action, with or
        without an entailment regime, and a missing or failing ``imports_loader`` raises nothing). ``True`` makes the graph keep a cached,
        imports-resolved copy of itself (its triples plus the transitive closure, each imported document's blank nodes standardized apart),
        built on first use with this graph's own ``imports_loader`` and read by every action: ``query()`` (with or without a regime), SPARQL and
        SHACL rules, ``evaluate``, ``build_form``, ``validate``, ``validate_each``, ``target_nodes``, ``target_shapes``, ``extract_subgraph``,
        ``select_widgets`` and the base graph of ``infer()`` / ``apply_srl_rules()``, which never return imported triples. ``len()``, iteration and
        ``serialize()`` show only the triples added to this graph. Nothing outside the graph can switch this on or off (not a
        ``StarEntailment``). A write to the store makes the copy stale and the next use merges it again from the documents the loader kept (shared with every
        object that uses that loader object); a document is fetched again only when the closure names an IRI that was not kept, or after ``refresh_imports()`` or
        ``clear_cache()`` (of this graph or of the loader). Built-in ontologies need no
        loader; any other import must be found or ``ExecutionError`` kind ``"import"`` is raised with every unresolved IRI on ``error.unresolved``
        (no loader is the same error). ``follow_imports=False`` (the default) is how a graph skips them. On a dataset the copy holds the triples the dataset
        reads (the union, or the default graph with ``default_union=False``) and the imports, which sit in its default graph; the copy of one
        named graph (``ds.graph(g)``) holds that graph's triples and the imports declared in that graph only. A graph made by
        ``dataset.graph()`` starts with the dataset's setting. Carried like ``imports_loader`` (a copy, a ``+`` result, a view of a dataset,
        ``empty_like()``) and kept by pickling. A shapes graph or a rule set has its own setting (``StarShacl.follow_imports``,
        ``StarRuleSet.follow_imports``): this one governs the graph as DATA."""
        return self._follow_imports

    @follow_imports.setter
    def follow_imports(self, value: bool) -> None:
        if not isinstance(value, bool):
            raise TypeError(f"follow_imports must be True or False, not {type(value).__name__}: {value!r}")
        self._follow_imports = value

    @documented(group="Imports")
    def resolved_imports(self, *, imports_loader: StarLoader | None = None) -> frozenset:
        """The triples this graph's ``owl:imports`` closure loads, as the one rule of ``starlayer.graph.imports`` resolves them: every
        import must be a subject of the graph, built in or loaded, or ``ExecutionError`` kind ``"import"`` is raised (``error.unresolved``
        lists the IRIs; a loader that raises is wrapped). The imported triples are not added to the graph; ``frozenset()`` when there are
        none. ``imports_loader=`` overrides the graph's own loader for this call; the call is explicit, so ``follow_imports`` is not read. The result is
        kept until the store is written to (``parse``, ``add``, ``remove``, ``clear`` ...) or the loader changes; see
        ``graph_imports``. ``unresolved_imports(graph)`` says what is missing without raising."""
        from starlayer.graph import imports

        return imports.graph_imports(self, imports_loader)

    @documented(group="Imports")
    def refresh_imports(self) -> Any:
        """Drop what this graph keeps of its imports (``follow_imports``): the merged copy, and the documents its ``imports_loader`` kept for the closure of this graph's
        imports (the loader's other documents stay; an object that shares the loader asks it again for these), so the next action calls the loader again. Without it a
        document is fetched once and kept across writes, in the loader. Returns this object."""
        from starlayer.graph import followed

        followed.refresh(self)
        return self

    @documented(group="Imports")
    def clear_cache(self) -> Any:
        """Drop everything this graph's store keeps that can be made again, for every wrapper of the store: the entailed copies that every ``StarEntailment`` object (the shared
        defaults included) holds for it, which hold the whole store in memory, the imports-resolved copy (``follow_imports``) and the documents this graph's ``imports_loader`` kept for its imports. Its settings and its
        triples are never changed. The next query, ``infer()`` or validation makes what it needs again, and a loader is asked again. ``refresh_imports()`` is the narrower call that
        reloads the imports only. Returns this object."""
        from starlayer.graph import followed, imports
        from starlayer.graph.entailment import cache

        cache.clear(self)
        followed.clear(self)
        imports.clear_cached_imports(self)  # and the documents this graph's loader kept for its imports
        return self

    @documented(group="Change")
    def skolemize(self, *a: Any, **kw: Any) -> Any:
        """Replace blank nodes by skolem IRIs, in a new graph (or only the one ``bnode``)."""
        from starlayer.graph import rewrite
        return rewrite.skolemize(self, *a, **kw)

    @documented(group="Change")
    def de_skolemize(self, *a: Any, **kw: Any) -> Any:
        """Turn skolem IRIs back into blank nodes (``skolemize`` reversed)."""
        from starlayer.graph import rewrite
        return rewrite.de_skolemize(self, *a, **kw)

    @documented(group="Find and extract")
    def cbd(self, resource: Any, **kw: Any) -> Any:
        """The Concise Bounded Description of ``resource``: its statements, and recursively those of its blank-node objects."""
        from starlayer.graph import rewrite
        return rewrite.cbd(self, resource, **kw)

    @documented(group="Change")
    def empty_like(self) -> Any:
        """A new, empty graph of the same kind, with this graph's prefixes, import settings and held entailment."""
        from starlayer.graph import rewrite
        return rewrite.empty_like(self)

    @documented(group="Prefixes")
    def qname(self, uri: Any) -> str:
        """The ``prefix:local`` form of an IRI, using this graph's prefixes and then ``DEFAULT_PREFIX_SET`` for a name the graph does not bind. The graph is
        never changed: ``KeyError`` when no prefix fits (``compute_qname()`` makes one)."""
        return self.prefixes.qname(uri)

    @documented(group="Prefixes")
    def compute_qname(self, uri: Any, generate: bool = True) -> tuple[str, str, str]:
        """``(prefix, namespace, local)`` for an IRI, from this graph's prefixes and then ``DEFAULT_PREFIX_SET`` (a default prefix is returned, never bound). When
        none fits a new ``ns1``, ``ns2``, ... prefix is bound to the graph if ``generate`` is true, else ``KeyError``."""
        return self.prefixes.compute_qname(uri, generate)

    @documented(group="Prefixes")
    def expand_curie(self, curie: str) -> Any:
        """The IRI of a ``prefix:local`` name, using this graph's prefixes and then ``DEFAULT_PREFIX_SET``."""
        return self.prefixes.expand_curie(curie)

    @documented(group="Prefixes")
    def namespace(self, prefix: str) -> Any:
        """The ``Namespace`` of ``prefix``, from this graph's prefixes and then ``DEFAULT_PREFIX_SET``; ``KeyError`` when neither binds it."""
        return self.prefixes.namespace(prefix)

    def _blank_labels(self) -> Any:
        """The short blank-node labels of this graph (``b0``, ``b1``, ...), shared by ``qname_term`` and by the results and reports read from the graph."""
        labels = self.__dict__.get("_blanks")
        if labels is None:
            from starlayer.graph import qnames

            labels = self.__dict__["_blanks"] = qnames.BlankLabels()
        return labels

    @documented(group="Prefixes")
    def qname_term(self, term: Any, bnode_labels: str | None = "short") -> str:
        """The prefixed N3 form of any term (IRI, blank node, literal, triple term) using this graph's prefixes and then ``DEFAULT_PREFIX_SET``; an IRI with no
        fitting prefix is ``<iri>``. A blank node is written with a short label (``_:b0``, ``_:b1``, ... in the order the graph first wrote them; the same
        node has the same label in ``to_table()`` and ``to_json()`` of results read from this graph); ``bnode_labels=None`` writes its real label. pyoxigraph
        terms have no ``n3()``: this replaces ``term.n3(namespace_manager)``, and ``str(term)`` replaces ``term.n3()``."""
        from starlayer.graph import qnames

        if bnode_labels == "short":
            term = self._blank_labels().relabel(term)
        elif bnode_labels is not None:
            raise ValueError(f"bnode_labels must be 'short' or None, not {bnode_labels!r}")
        return self.prefixes.qname_term(term)

    @documented(group="Prefixes")
    def namespaces(self) -> Iterator[tuple[str, str]]:
        """``(prefix, namespace)`` pairs of the bound prefixes; the namespace is a plain ``str`` (the ``prefixes`` dict's value)."""
        return iter(list(self.prefixes.items()))

    # ---- subclass hooks ----------------------------------------------------------------------------------------
    def _pattern_graph(self) -> Any: ...
    def _add_graph(self) -> Any: ...
    _union = False

    # ---- reading ------------------------------------------------------------------------------------------------
    def _quads(self, s: Any, p: Any, o: Any, g: Any = ...) -> Iterator[ox.Quad]:
        """The matching quads, safe to abandon or finish on another thread (see ``_detached``); ``_has_quad`` for an existence test."""
        pat = terms.in_pattern(s, p, o)
        if pat is None:
            return iter(())
        return detached(self.store.quads_for_pattern(*pat, self._pattern_graph() if g is ... else g))

    def _has_quad(self, s: Any, p: Any, o: Any, g: Any = ...) -> bool:
        pat = terms.in_pattern(s, p, o)
        if pat is None:
            return False
        return next(self.store.quads_for_pattern(*pat, self._pattern_graph() if g is ... else g), None) is not None  # (dropped here, on this thread)

    @documented(group="Read")
    def triples(self, pattern: tuple[Any, Any, Any] = (None, None, None)) -> Iterator[tuple[Any, Any, Any]]:
        """The ``(s, p, o)`` triples that match ``pattern``; ``None`` in a position matches anything."""
        s, p, o = pattern
        seen: set | None = set() if self._union else None
        for q in self._quads(s, p, o):
            key = (q.subject, q.predicate, q.object)
            if seen is not None:
                if key in seen:
                    continue
                seen.add(key)
            yield key

    @documented(group="Read")
    def quads(self, pattern: tuple = (None, None, None, None)) -> Iterator[tuple[Any, Any, Any, Any]]:
        """Quads matching ``(s, p, o)`` or ``(s, p, o, graph)``, as the 4-tuples ``add``, ``remove`` and ``in`` take back; ``None`` is a
        wildcard. On a ``StarGraph`` the graph is fixed. The fourth item is an ``ox.DefaultGraph`` for the default graph, so a
        quad is never a ``pyoxigraph.Quad`` (and a triple term, only ever an object, stays a ``pyoxigraph.Triple``)."""
        s, p, o = pattern[:3]
        g = terms.graph_name(pattern[3]) if len(pattern) > 3 and pattern[3] is not None else ...
        return ((q.subject, q.predicate, q.object, q.graph_name) for q in self._quads_in(s, p, o, g))

    def _quads_in(self, s: Any, p: Any, o: Any, g: Any) -> Iterator[ox.Quad]:
        return self._quads(s, p, o, ... if g is ... else g)

    def __iter__(self) -> Iterator[tuple[Any, Any, Any]]:
        return self.triples()

    def __len__(self) -> int:
        if self._union:
            return sum(1 for _ in self.triples())
        if isinstance(self.store, ox.Store) and self._pattern_graph() == ox.DefaultGraph() and next(iter(self.store.named_graphs()), None) is None:
            return len(self.store)  # the default graph is all the store has: the store counts them, without a Python object per quad
        return sum(1 for _ in self._quads(None, None, None))

    def __contains__(self, item: Any) -> bool:
        if isinstance(item, (ox.Triple, ox.Quad)):
            item = tuple(item)
        if len(item) == 4:  # a single graph contains nothing of another graph (``_quads_in`` is empty for a foreign graph)
            return next(self._quads_in(*item[:3], terms.graph_name(item[3])), None) is not None
        return self._has_quad(*item)

    def _terms(self, s: Any, p: Any, o: Any, pick: Any, unique: bool) -> Iterator[Any]:
        """The ``pick`` term of each matching triple. On a union a triple held by several graphs counts once (as ``triples()``
        does); ``unique`` also drops a repeated term."""
        seen_terms: set | None = set() if unique else None
        seen_triples: set | None = set() if self._union else None
        for q in self._quads(s, p, o):
            if seen_triples is not None:
                key = (q.subject, q.predicate, q.object)
                if key in seen_triples:
                    continue
                seen_triples.add(key)
            t = pick(q)
            if seen_terms is not None:
                if t in seen_terms:
                    continue
                seen_terms.add(t)
            yield t

    def _objects_list(self, subject: Any, predicate: Any) -> list[Any]:
        """``list(objects(subject, predicate))`` for a node and a predicate that are terms, for the SHACL engine, which reads one predicate of one node many times for each
        node it validates: without the generator and the wrapper of ``_quads``. The store's iterator is finished here, on this thread, so nothing is left to be dropped elsewhere
        (see ``_detached``). Anything that is not a plain node and predicate, and a union of graphs (a triple held by several counts once), takes the general path."""
        if not self._union and type(predicate) is ox.NamedNode and type(subject) in (ox.NamedNode, ox.BlankNode):
            return [q.object for q in self.store.quads_for_pattern(subject, predicate, None, self._pattern_graph())]
        return list(self.objects(subject, predicate))

    def _subjects_list(self, predicate: Any, object: Any) -> list[Any]:  # noqa: A002
        """``list(subjects(predicate, object))`` as ``_objects_list`` is for ``objects``."""
        if not self._union and type(predicate) is ox.NamedNode and type(object) in (ox.NamedNode, ox.BlankNode, ox.Literal):
            return [q.subject for q in self.store.quads_for_pattern(None, predicate, object, self._pattern_graph())]
        return list(self.subjects(predicate, object))

    @documented(group="Read")
    def objects(self, subject: Any = None, predicate: Any = None, unique: bool = False) -> Iterator[Any]:
        """The objects of the triples that match ``subject`` and ``predicate`` (``unique=True`` drops repeats)."""
        return self._terms(subject, predicate, None, lambda q: q.object, unique)

    @documented(group="Read")
    def subjects(self, predicate: Any = None, object: Any = None, unique: bool = False) -> Iterator[Any]:
        """The subjects of the triples that match ``predicate`` and ``object`` (``unique=True`` drops repeats)."""
        return self._terms(None, predicate, object, lambda q: q.subject, unique)

    @documented(group="Read")
    def predicates(self, subject: Any = None, object: Any = None, unique: bool = False) -> Iterator[Any]:
        """The predicates of the triples that match ``subject`` and ``object`` (``unique=True`` drops repeats)."""
        return self._terms(subject, None, object, lambda q: q.predicate, unique)

    @documented(group="Read")
    def predicate_objects(self, subject: Any = None) -> Iterator[tuple[Any, Any]]:
        """``(predicate, object)`` pairs of the triples of ``subject``."""
        for _s, p, o in self.triples((subject, None, None)):
            yield p, o

    @documented(group="Read")
    def subject_objects(self, predicate: Any = None) -> Iterator[tuple[Any, Any]]:
        """``(subject, object)`` pairs of the triples that have ``predicate``."""
        for s, _p, o in self.triples((None, predicate, None)):
            yield s, o

    @documented(group="Read")
    def subject_predicates(self, object: Any = None) -> Iterator[tuple[Any, Any]]:
        """``(subject, predicate)`` pairs of the triples that have ``object``."""
        for s, p, _o in self.triples((None, None, object)):
            yield s, p

    @documented(group="Read")
    def value(self, subject: Any = None, predicate: Any = terms.RDF_VALUE, object: Any = None, default: Any = None,
              any: bool = True) -> Any:  # noqa: A002
        """The one term completing ``(subject, predicate, object)`` (exactly one of the three is None; ``predicate`` defaults to
        ``rdf:value`` as in rdflib). ``default`` when nothing matches; with ``any=False`` more than one match raises ``ValueError``."""
        if (subject is None) + (predicate is None) + (object is None) != 1:
            raise ValueError("value() needs exactly one of subject, predicate, object to be None")
        slot = 0 if subject is None else 1 if predicate is None else 2
        it = (t[slot] for t in self.triples((subject, predicate, object)))
        first = next(it, None)
        if first is None:
            return default
        if not any and next(it, None) is not None:
            raise ValueError("more than one value")
        return first

    @documented(group="Read")
    def items(self, head: Any) -> Iterator[Any]:
        """The members of the RDF list starting at ``head`` (read-only). ``rdf:nil`` is the empty list. A cycle, a node with no
        ``rdf:first`` or with several ``rdf:first`` / ``rdf:rest`` raises a ``FormatError`` (kind ``"rdf"``)."""
        head = terms.term(head)
        seen: set = set()
        while head != terms.RDF_NIL:
            if head in seen:
                raise FormatError(f"cycle in the RDF list at {head}", kind="rdf", context=f"rdf:List at {head}")
            seen.add(head)
            firsts = list(self.objects(head, terms.RDF_FIRST, unique=True))
            rests = list(self.objects(head, terms.RDF_REST, unique=True))
            if len(firsts) != 1 or len(rests) != 1:
                raise FormatError(f"{head} is not a well-formed list node ({len(firsts)} rdf:first, {len(rests)} rdf:rest)", kind="rdf", context=f"rdf:List at {head}")
            yield firsts[0]
            head = rests[0]

    @documented(group="Find and extract", see="02.04")
    def profile(self) -> Any:
        """A snapshot of what the data says about itself (classes with counts, the properties their instances use); see ``profile.profile``."""
        from starlayer.graph.profile import profile

        return profile(self)

    @documented(group="Change")
    def add_list(self, items: Iterable[Any], head: Any = None) -> Any:
        """Write ``items`` as an RDF list and return its head (``rdf:nil`` for none); see ``rdflist.add_list``."""
        from starlayer.graph import rdflist

        return rdflist.add_list(self, items, head)

    @documented(group="Change")
    def remove_list(self, head: Any) -> Any:
        """Remove the list nodes of the list starting at ``head``; see ``rdflist.remove_list``."""
        from starlayer.graph import rdflist

        return rdflist.remove_list(self, head)

    @documented(group="Change")
    def set_list(self, subject: Any, predicate: Any, items: Iterable[Any]) -> Any:
        """Make ``items`` the one list ``subject`` has for ``predicate`` and return its head; see ``rdflist.set_list``."""
        from starlayer.graph import rdflist

        return rdflist.set_list(self, subject, predicate, items)

    @documented(group="Change")
    def set(self, triple: Any) -> Any:  # noqa: A003
        """Make ``triple`` the only one with its subject and predicate: remove the others, then add it (``rdflib.Graph.set``)."""
        subject, predicate, _object = triple
        self.remove((subject, predicate, None))
        return self.add(triple)

    @documented(group="Find and extract")
    def transitive_objects(self, subject: Any, predicate: Any) -> Iterator[Any]:
        """``subject`` and the nodes reached from it by repeating ``predicate``, each once; see ``rdflist.transitive_objects``."""
        from starlayer.graph import rdflist

        return rdflist.transitive_objects(self, subject, predicate)

    @documented(group="Find and extract")
    def transitive_subjects(self, predicate: Any, object: Any) -> Iterator[Any]:  # noqa: A002
        """``object`` and the nodes that reach it by repeating ``predicate``, each once; see ``rdflist.transitive_subjects``."""
        from starlayer.graph import rdflist

        return rdflist.transitive_subjects(self, predicate, object)

    # ---- writing ------------------------------------------------------------------------------------------------
    def _quad(self, triple: Any, g: Any, strict: bool = True) -> ox.Quad:
        """The quad for a triple (into graph ``g``) or a quad. With ``strict`` a quad that is not in this graph (a quad of
        another graph) raises ``ValueError``: a ``StarGraph`` never writes outside its own graph."""
        if isinstance(triple, ox.Quad):
            q = triple
        elif len(triple) == 4:
            q = ox.Quad(*(terms.term(t) for t in triple[:3]), terms.graph_name(triple[3]))
        else:
            s, p, o = triple
            return ox.Quad(terms.term(s), terms.term(p), terms.term(o), g)
        if strict and not self._accepts(q):
            raise ValueError(f"this StarGraph writes only to graph {self._add_graph()}; it cannot add a quad of graph {q.graph_name}")
        return q

    @documented(group="Change")
    def add(self, triple: Any) -> Any:
        """Add one ``(s, p, o)`` triple to this graph and return the graph."""
        rewrites = lexical.Rewrites()
        quad = self._quad(triple, self._add_graph())
        self.store.add(next(iter(lexical.watch((quad,), rewrites))))
        union.touch(self.store)
        rewrites.emit(self.store)
        return self

    @documented(group="Change")
    def extend(self, triples: Iterable[Any]) -> Any:
        """Add many triples (or quads on a dataset) in one transaction."""
        g = self._add_graph()
        rewrites = lexical.Rewrites()
        try:
            self.store.extend(lexical.watch((self._quad(t, g) for t in triples), rewrites))
        finally:
            union.touch(self.store)
            rewrites.emit(self.store)
        return self

    @documented(group="Change")
    def addN(self, quads: Iterable[Any]) -> Any:  # noqa: N802
        """rdflib's name: add ``(s, p, o, graph)`` quads. On a ``StarGraph`` only quads for its graph are added."""
        rewrites = lexical.Rewrites()
        try:
            self.store.extend(lexical.watch((q for q in (self._quad(q, self._add_graph(), False) for q in quads) if self._accepts(q)), rewrites))
        finally:
            union.touch(self.store)
            rewrites.emit(self.store)
        return self

    def _accepts(self, quad: ox.Quad) -> bool:
        return True

    @documented(group="Change")
    def remove(self, pattern: tuple[Any, Any, Any]) -> Any:
        """Remove every statement matching the pattern (``None`` is a wildcard), as rdflib's ``remove`` does. On a ``StarGraph`` a
        pattern naming another graph matches nothing and removes nothing (it never reaches into the other graph)."""
        doomed = list(self._quads_in(*pattern[:3], terms.graph_name(pattern[3]) if len(pattern) > 3 and pattern[3] is not None else ...))
        for q in doomed:
            self.store.remove(q)
        union.touch(self.store)
        return self

    # ---- Oxigraph's own store methods: ``g.ox.<method>(...)`` (``ox_store.py``); ``read_only`` makes a store ------------------------
    def _scope(self) -> Any:
        """The one graph this object may touch through ``.ox`` (a ``StarGraph``), or ``None`` (a dataset: any graph)."""
        return None

    @classmethod
    @documented(group="Parse and write")
    def read_only(cls, path: Any, **kw: Any) -> Any:
        """Oxigraph's ``Store.read_only``: open an existing on-disk store for reading (a write raises ``RuntimeError``). Close any writer of the path first.
        ``kw`` is what the class takes besides the store (``identifier=`` or ``prefixes=``; ``default_union=`` or ``prefixes=``)."""
        return cls(store=ox.Store.read_only(os.fspath(path)), **kw)

    # ---- parse / serialize --------------------------------------------------------------------------------------
    @documented(group="Parse and write", see="02.01", example='g.parse(data="<http://e/a> a <http://e/B> .", format="turtle")')
    def parse(self, source: Any = None, format: str | None = None, *, data: Any = None, file: Any = None,  # noqa: A002
              base: str | None = None, publicID: str | None = None, rename_blank_nodes: bool = True,  # noqa: N803
              rdf_version: str | None = None) -> Any:
        """Parse a document into this graph. ``source`` is a path, URL or file object; or give ``data=`` (str / bytes) or
        ``file=``. ``format`` is a name (``formats.py``) or an ``RdfFormat``; omitted it is guessed from the file name, else
        Turtle. Blank nodes are scoped to the document (renamed per parse unless ``rename_blank_nodes=False``). The prefixes the
        document declares are bound into ``self.prefixes`` when the graph has its own set, each one the graph does not bind already (a name it binds, to the same namespace or another, keeps its binding); a graph that shares a ``StarPrefixSet`` records
        none (the triples load all the same). In Turtle and TriG a prefix the document uses without declaring is taken from this graph's
        prefixes, then from ``DEFAULT_PREFIX_SET`` (else the error below), and is not bound to the graph by that. A triple format loads into the default graph of a dataset or into
        this graph; a quad format loads each quad into its graph, and into a single ``StarGraph`` only if it has no named graphs
        (otherwise ``ValueError``, decided from the parsed quads, and nothing is added: parse into a ``StarDataset``).
        ``rdf_version="1.1"`` reads a document written by ``serialize(rdf_version="1.1")``: the basic encoding of triple terms
        (``rdf:PropositionForm``, RDF 1.2 Interoperability section 3) is decoded back into triple terms and the datatype form of a
        base-direction literal back into ``@lang--dir`` (``interop.from_basic``, ``interop.decode_directions``); a malformed encoding
        is a ``FormatError`` and nothing is added. The default ``None`` reads the triples as written. A malformed document is a ``FormatError`` (kind ``"rdf"``) with
        ``line`` and ``col`` when the parser reports them; a file that cannot be read stays an ``OSError``; an unknown ``format`` name is a ``ValueError``."""
        kw, hint = _read_input(data, source, file)
        if formats.is_manchester(format) or (format is None and hint and str(hint).lower().endswith((".omn", ".manchester"))):
            return self._parse_manchester(kw, hint, base or publicID)
        if rdf_version not in (None, "1.1", "rdf-1.1", "1.2", "rdf-1.2"):
            raise ValueError(f"unknown rdf_version {rdf_version!r}")
        decode = rdf_version in ("1.1", "rdf-1.1")
        guessed = formats.format_from_path(hint) if hint else None
        fmt = formats.to_format(format, default=guessed or ox.RdfFormat.TURTLE)
        direct = isinstance(self._add_graph(), ox.DefaultGraph)  # quads can go to the store untouched (the fast path)
        # a single graph holds no named graphs: a quad document is read whole first and refused before anything is added
        # (decided by the format and the quads, never by the engine's message)
        refuse_named = fmt in formats.QUAD_FORMATS and not isinstance(self, StarDataset)
        whole = refuse_named or decode
        if base is None and publicID is None:  # the retrieval location is the base IRI (RFC 3986 5.1.3)
            if "path" in kw:
                base = Path(kw["path"]).resolve().as_uri()
            elif hint and str(hint).lower().startswith(("http://", "https://")):
                base = str(hint)
        known = qnames.writing_prefixes(self.prefixes) if fmt in (ox.RdfFormat.TURTLE, ox.RdfFormat.TRIG) else {}  # the graph's own, then the defaults
        defaults = known if known else None
        whole = whole or defaults is not None  # a document read again with the default prefixes must not have been partly added
        defaulted: dict[str, str] = {}
        rewrites = lexical.Rewrites()
        try:
            if defaults is not None:
                quads, parser, rewrites, defaulted = _parse_with_default_prefixes(
                    kw, fmt, base or publicID, rename_blank_nodes, defaults)
            else:
                parser = ox.parse(format=fmt, base_iri=base or publicID, rename_blank_nodes=rename_blank_nodes,
                                  **ntversion.accept_version_directive(kw, fmt))
                quads = list(lexical.watch(parser, rewrites)) if whole else None
            if decode:
                from starlayer.graph import interop

                quads = interop.decode_directions(interop.from_basic(quads))
            if refuse_named and any(not isinstance(q.graph_name, ox.DefaultGraph) for q in quads):
                raise ValueError("the document has named graphs; parse it into a StarDataset")
            try:
                if quads is not None and isinstance(self, StarDataset):
                    self.store.extend(quads)  # a dataset keeps each quad in its own graph
                elif quads is not None:
                    move = self._retarget(self._add_graph())
                    self.store.extend(move(q) for q in quads)
                elif direct:
                    self.store.extend(lexical.watch(parser, rewrites))
                else:
                    move = self._retarget(self._add_graph())
                    self.store.extend(move(q) for q in lexical.watch(parser, rewrites))
            finally:
                union.touch(self.store)
                rewrites.emit(self.store)
        except SyntaxError as e:
            if type(e) is not SyntaxError:
                raise
            raise FormatError(str(e), kind="rdf", context=str(hint) if hint else f"{fmt} document", line=e.lineno, col=e.offset) from e
        held = self.prefixes
        if not held.readonly:  # a shared set is changed through the StarPrefixSet the caller holds; the document's are not recorded
            for p, n in (parser.prefixes or {}).items():  # the document's own declarations are all added, a name the graph binds already is kept (rule (2))
                if defaulted.get(p) != n:
                    held.bind(p, n, override=False)
        return self

    _default_format = "turtle"
    _flat_format = ox.RdfFormat.TURTLE

    def _parse_manchester(self, kw: dict[str, Any], hint: str | None, base: str | None) -> Any:
        """OWL 2 Manchester Syntax: the parser (``parsers/manchester_parser.py``) is independent of the store and builds the
        triples, which are added here. It has no named graphs, so a dataset gets them in its default graph."""
        from starlayer.graph.manchester.parser import parse_manchester_declared

        if "path" in kw:
            with open(kw["path"], encoding="utf-8") as fh:
                text = fh.read()
            base = base or Path(kw["path"]).resolve().as_uri()
        else:
            raw = kw["input"].read() if hasattr(kw["input"], "read") else kw["input"]
            text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        triples, declared = parse_manchester_declared(text, base, self.prefixes)
        self.extend(triples)
        held = self.prefixes
        if not held.readonly:  # as for Turtle: every prefix the document declares is added, one the graph binds already is kept, a shared set is never written
            for p, n in declared.items():
                held.bind(p, n, override=False)
        return self

    @documented(group="Parse and write", see="07.01", example='g.serialize(format="turtle")')
    def serialize(self, destination: Any = None, format: str | ox.RdfFormat | None = None, base: str | None = None,  # noqa: A002
                  prefixes: Mapping[str, str] | None = None, *, only_used: bool = True, rdf_version: str | None = None,
                  encoding: str = "utf-8", bnode_labels: str | None = None) -> str | None:
        """Write the graph. ``destination`` None returns a ``str``; a path or file object is written and ``None`` returned.
        Prefixes are the graph's own plus ``prefixes`` (the per-call override), then, for a name neither binds, ``DEFAULT_PREFIX_SET`` (Turtle, TriG
        RDF/XML and Manchester; never bound onto the graph). Only the prefixes the output uses are declared (``only_used=False`` declares every prefix the graph
        binds, Turtle and TriG); a default prefix is declared only when the output uses it, after the own ones. ``rdf_version="1.1"`` exports through ``starlayer.graph.interop`` (the basic encoding of
        triple terms), so the output contains no triple term.

        Turtle and TriG are written grouped and folded by ``pretty`` (nested blank nodes, lists, annotations; see that module).
        ``format="flat"`` writes Oxigraph's flat layout instead, one statement at a time, with no folding: Turtle for a graph and
        TriG for a dataset. The flat writer streams, so it is the one to use on a large graph.

        A Turtle, TriG, N-Triples or N-Quads document that uses an RDF 1.2 feature (a triple term, a base-direction literal)
        starts with the version declaration (``@version "1.2" .`` / ``VERSION "1.2"``), as does any such document written with
        ``rdf_version="1.2"``; plain RDF 1.1 data gets none unless asked. ``rdf_version="1.1"`` never writes one. Oxigraph's
        writers do not write it, so the wrapper adds it.

        ``bnode_labels="short"`` writes the blank nodes as ``_:b0``, ``_:b1``, ... instead of their long ids (see ``bnodes.py``; the graph
        keeps its ids, and the labels and the order of the statements are the same every time for the same graph). The default
        ``None`` writes the ids as they are.

        JSON-LD cannot hold a triple term: that raises ``ExecutionError`` of kind ``"unsupported"`` (context ``"JSON-LD serialize"``),
        as valid data the chosen format cannot represent; any other ``OSError`` (a path that cannot be written) is left as it is."""
        if bnode_labels not in (None, "short"):
            raise ValueError(f"bnode_labels must be None or 'short', not {bnode_labels!r}")
        if formats.is_manchester(format):
            from starlayer.graph.manchester.serializer import serialize_manchester

            return self._write(serialize_manchester(self).encode("utf-8"), destination, encoding)
        flat = isinstance(format, str) and format.lower() == "flat"
        fmt = formats.to_format(self._flat_format if flat else format or self._default_format)
        pretty = fmt in _TURTLE_LIKE and not flat
        if rdf_version not in (None, "1.1", "rdf-1.1", "1.2", "rdf-1.2"):
            raise ValueError(f"unknown rdf_version {rdf_version!r}")
        pfx = {**self.prefixes, **{str(k): str(v) for k, v in (prefixes or {}).items()}}
        defaulted: frozenset[str] = frozenset()
        if fmt in _TURTLE_LIKE or fmt == ox.RdfFormat.RDF_XML:
            wide = qnames.writing_prefixes(pfx)
            if wide is not pfx:  # DEFAULT_PREFIX_SET adds names this write does not bind
                defaulted = wide.defaults
                if pretty:  # the pretty writer prefers an own prefix whatever the namespaces
                    pfx = wide
                else:  # Oxigraph picks by itself, so a default for a namespace an own prefix already has is left out
                    own_namespaces = set(pfx.values())
                    defaulted = frozenset(p for p in defaulted if wide[p] not in own_namespaces)
                    pfx = {**pfx, **{p: wide[p] for p in defaulted}}
        if not pretty and fmt in _TURTLE_LIKE:  # the pretty writer renames such a prefix; Oxigraph's would write Turtle that does not parse (N-Triples, N-Quads and JSON-LD write no prefixes)
            from starlayer.graph.pretty import _PN_PREFIX

            for name in pfx:
                if not _PN_PREFIX.fullmatch(name):
                    raise ValueError(f"{name!r} is not a valid prefix name")
        items = self._serial_items(fmt)
        if bnode_labels == "short":
            from starlayer.graph.bnodes import short_bnode_labels

            items = short_bnode_labels(items)
        if fmt == ox.RdfFormat.RDF_XML:
            items = _xml_safe_blank_nodes(items)
        if pretty:  # pretty Turtle / TriG (RDF 1.2): pretty.py
            from starlayer.graph.pretty import serialize_pretty

            source = self._pretty_source(fmt)
            if rdf_version in ("1.1", "rdf-1.1"):  # pretty-print the basic encoding, so the output has no triple term either
                from starlayer.graph import interop

                source = interop.encode_directions(interop.to_basic(self._serial_items(fmt)))
            if bnode_labels == "short":
                source = short_bnode_labels(list(source))
            raw = serialize_pretty(source, fmt, pfx or None, base, only_used, True).encode("utf-8")
        elif rdf_version in ("1.1", "rdf-1.1"):
            # Triple terms by the Interoperability draft's basic encoding, base-direction literals by the interop
            # policy (a datatype IRI form by default); the result contains neither.
            from starlayer.graph import interop

            raw = interop.export_rdf11(items, fmt, None, pfx or None, base, bnode_labels=bnode_labels)
        else:
            try:
                raw = ox.serialize(items, None, fmt, prefixes=pfx or None, base_iri=base)
            except OSError as exc:
                # Oxigraph's JSON-LD writer refuses a triple term: valid data the format cannot hold, not an I/O failure. Only that
                # refusal is converted; every other OSError is left alone.
                if fmt == ox.RdfFormat.JSON_LD and "does not support RDF 1.2" in str(exc):
                    raise ExecutionError(
                        f"{exc}: choose a format that holds triple terms (Turtle, TriG, N-Triples, N-Quads)",
                        kind="unsupported", context="JSON-LD serialize",
                    ) from exc
                raise
        if only_used and fmt in _TURTLE_LIKE and pfx:
            raw = _strip_unused_prefixes(raw.decode("utf-8")).encode("utf-8")
        elif defaulted and not pretty:
            text = raw.decode("utf-8")
            raw = (_strip_unused_prefixes(text, defaulted) if fmt in _TURTLE_LIKE else _strip_unused_xmlns(text, defaulted)).encode("utf-8")
        line = _VERSION_LINE.get(fmt)
        if line is not None and rdf_version not in ("1.1", "rdf-1.1") and not raw.startswith(line):
            # a quick byte test rules out most data; the exact test then reads the terms (a literal may contain "<<(")
            marked = rdf_version in ("1.2", "rdf-1.2") or (
                (b"<<(" in raw or b"--ltr" in raw or b"--rtl" in raw) and _uses_rdf12(self._serial_items(fmt))
            )
            if marked:
                raw = line + raw
        return self._write(raw, destination, encoding, fmt)

    @staticmethod
    def _write(raw: bytes, destination: Any, encoding: str, fmt: ox.RdfFormat | None = None) -> str | None:
        if destination is None:
            return raw.decode("utf-8")
        # ``raw`` is UTF-8. A path or a binary stream gets the bytes in ``encoding``; a text stream encodes for itself.
        if encoding.lower().replace("_", "-") in ("utf-8", "utf8"):
            data = raw
        elif fmt == ox.RdfFormat.RDF_XML:  # the XML declaration must name the encoding the bytes are in
            import codecs

            name = codecs.lookup(encoding).name
            name = "ISO-8859-" + name[len("iso8859-"):] if name.startswith("iso8859-") else name
            text = raw.decode("utf-8").replace('encoding="UTF-8"', f'encoding="{name}"', 1)
            data = text.encode(encoding, errors="xmlcharrefreplace")
        else:
            data = raw.decode("utf-8").encode(encoding)
        if isinstance(destination, (str, os.PathLike)):
            with open(destination, "wb") as fh:
                fh.write(data)
        else:
            try:
                destination.write(data)
            except TypeError:
                destination.write(raw.decode("utf-8"))
        return None

    def _pretty_source(self, fmt: ox.RdfFormat) -> Any:
        return self

    def _serial_items(self, fmt: ox.RdfFormat) -> Iterable[Any]:
        raise NotImplementedError

    # ---- prefixes -----------------------------------------------------------------------------------------------
    @documented(group="Prefixes")
    def bind(self, prefix: str, namespace: Any, override: bool = True) -> None:
        """Bind ``prefix`` to ``namespace`` (see ``StarPrefixSet.bind``). The prefix must be a valid Turtle PN_PREFIX (``''`` is the empty prefix) and the
        namespace an absolute IRI (text, a ``Namespace`` or a ``NamedNode``); anything else raises ``ValueError`` here, so a bad binding
        cannot make later ``serialize()`` calls fail."""
        self.prefixes.bind(prefix, namespace, override)

    @documented(group="Prefixes")
    def unbind(self, prefix: str) -> bool:
        """Remove a prefix binding; true when there was one."""
        return self.prefixes.unbind(prefix)

    @documented(group="Prefixes")
    def used_prefixes(self) -> list[tuple[str, str]]:
        """``(prefix, namespace)`` pairs, sorted by prefix, that the graph's Turtle (TriG for a dataset) output actually uses: Oxigraph's own choice, read
        back from what its writer declares. The candidates are the graph's prefixes and then ``DEFAULT_PREFIX_SET`` (a default whose name the graph binds,
        or whose namespace the graph already has under another prefix, is left out), so it lists what ``serialize()`` declares; nothing is bound."""
        own = dict(self.prefixes)
        wide = qnames.writing_prefixes(own)
        if wide is not own:  # DEFAULT_PREFIX_SET adds names that the graph does not bind
            own_namespaces = set(own.values())
            own = {**own, **{p: wide[p] for p in wide.defaults if wide[p] not in own_namespaces}}
        if not own:
            return []
        fmt = ox.RdfFormat.TRIG if isinstance(self, StarDataset) else ox.RdfFormat.TURTLE
        text = _strip_unused_prefixes(ox.serialize(self._serial_items(fmt), None, fmt, prefixes=own).decode("utf-8"))
        import re

        out = {m.group(1): m.group(2) for m in re.finditer(r"(?m)^@prefix ([^\s:]*): <([^>]*)> \.$", text)}
        return sorted(out.items())

    # ---- SPARQL -------------------------------------------------------------------------------------------------
    @documented(group="Run a configuration", see="03.01", example='g.query("SELECT ?s WHERE { ?s a <http://example.org/Person> }")')
    def query(self, query: Any) -> Result:
        """Run SPARQL ``query`` on Oxigraph as it is. ``query`` is the query text or a ``StarQuery``, and nothing else is taken (a second argument or any keyword is a
        ``TypeError``). Text is the same as ``StarQuery(text)`` with its defaults: a prefix the text uses is taken from its own ``PREFIX`` line, then from this
        graph's prefixes and then from ``DEFAULT_PREFIX_SET``, and a prefix none has raises ``FormatError``. A ``StarQuery`` is run on this graph exactly as
        ``query.query(graph)`` runs it (its ``prefixes``, ``base``, ``initBindings``, ``custom_functions``, ``custom_aggregate_functions`` and ``entailment``; the
        graph called is the target and the query's own ``data_graph`` does not win), so a query with other bindings is ``g.query(q.copy(initBindings=...))``.
        A StarGraph queries its own graph as the default graph; a dataset the default graph, or the union of all graphs when ``default_union``.

        The call reads the graph as it reads itself: its imports (when it follows them) and what the entailment it holds makes of it (``entailment``,
        a ``StarEntailment`` or the shorthand for one; every other setting, ``ont_graph``, ``engine``, ``timeout``, ``cache``, ``imports_loader`` and
        ``follow_imports``, is the object's). A call takes no ``entailment`` (a ``TypeError``): to query another transformation of the same data, make a view
        with ``stored()`` and set its ``entailment``. A ``StarQuery`` whose own ``entailment`` is set applies it when this graph holds none, and over what the
        graph's holds when it does.

        ``ENTAILMENT.RDF`` / ``ENTAILMENT.RDFS`` alone: the query is rewritten (see ``sparql/sqe/entailment.py``), the data is not touched or
        copied. Any other regime, a set of regimes, an ``ont_graph``, imports to read, or a query the rewrite cannot answer exactly run on the closed read-only
        copy the object keeps (``StarEntailment.view``; this graph is never modified). See ``StarEntailment`` for what each setting does and refuses; an OWL
        regime that finds the data inconsistent raises ``ExecutionError`` of kind ``"inconsistent"``.

        Returns:
            The ``Result`` of the query."""
        if _lo.enabled():
            _lo.record(self, "query", query)
        return _lo.hand_over(self._star_query(query, "query").query, self)

    @staticmethod
    def _star_query(given: Any, method: str) -> Any:
        """``given`` as a ``StarQuery``: text is ``StarQuery(text)`` with its defaults, so text and an object take one path and give the same errors and the same
        effects; ``TypeError`` for anything else (a graph's own SPARQL methods take text or a ``StarQuery``)."""
        from starlayer.sparql.star_query import StarQuery

        if isinstance(given, str):
            return StarQuery(given, _form="update" if method == "update" else None)
        if not isinstance(given, StarQuery):
            raise TypeError(f"{method}() takes SPARQL text or a StarQuery, not {type(given).__name__}")
        return given

    def _query_with(self, text: str, initNs: Mapping[str, str] | None = None, initBindings: Mapping[Any, Any] | None = None,  # noqa: N803
                    base: str | None = None, *, custom_functions: Mapping[Any, Any] | None = None,
                    custom_aggregate_functions: Mapping[Any, Any] | None = None) -> Result:
        """The body of ``query()``: text with the per-call parameters (``initNs``, ``initBindings``, ``base``, ``custom_functions``,
        ``custom_aggregate_functions``) that a ``StarQuery`` carries, run with this graph's own entailment."""
        from starlayer.graph.entailment import star_entailment

        return self._run_query(text, initNs, initBindings, base, star_entailment.resolve(self._entailment), custom_functions, custom_aggregate_functions)

    def _run_query(self, text: Any, initNs: Any, initBindings: Any, base: Any, settings: Any,  # noqa: N803
                   custom_functions: Any, custom_aggregate_functions: Any) -> Any:
        """``query()`` with the entailment object ``settings`` applied to this graph: the held one for ``query()``, a ``StarQuery``'s own for a graph that holds none."""
        from starlayer.graph.entailment import infer as ent

        regimes = settings.regimes
        copy_needed = False
        shown = explicit_map(initNs)  # what the call declares: with the text's PREFIX lines, the prefixes the result is written with first (the found ones are the graph's or the defaults')
        if regimes and isinstance(text, str):  # the rewrite reads the text, so its prefixes are settled first
            initNs = {**explicit_map(initNs), **self._text_prefixes(text, base, initNs).to_dict()}
        if regimes:
            from starlayer.graph.followed import base_and_ontology

            resolved, ont_imported = base_and_ontology(self, settings.ont_graph, settings.imports_loader, settings.follow_imports)  # all of them, before any reasoning
            # the OWL regimes and any set of regimes run on the closed copy; RDF and RDFS alone are the rewrite unless there is an ontology to
            # read besides this graph or the rewrite cannot give this query's answers exactly (a property path, a triple term, SELECT * with no variable)
            copy_needed = len(regimes) > 1 or bool(regimes & {ent.OWL_RL_REGIME, ent.OWL_DIRECT_REGIME}) or bool(ont_imported) or resolved is not self or settings.ont_graph is not None
            if not copy_needed and isinstance(text, str):
                from starlayer.sparql.sqe.entailment import rewrite_is_exact

                copy_needed = not rewrite_is_exact(text, next(iter(regimes)), prefixes=explicit_map(initNs), base=base)
        elif settings.adds_to(self):  # no regime: an ont_graph or this graph's own followed imports are still base data
            copy_needed = True
        target = settings._view_over(self) if copy_needed else self  # this graph's own call: the entailment it holds is this call's, or replaced by it  # the view is this graph itself when nothing is added (a following graph with nothing to load)
        if target is not self:
            result = target._query_with(text, initNs=initNs, initBindings=initBindings, base=base,
                                  custom_functions=custom_functions, custom_aggregate_functions=custom_aggregate_functions)
            return result._set_query_prefixes(self._query_prefix_layer(text, base, shown)) if isinstance(result, Result) else result
        result = self._with_text_prefixes(text, initNs, base, False, lambda ns: run.query(
            self._query_store(), text, blanks=self._blank_labels(), prefixes=self.prefixes, init_ns=ns, init_bindings=initBindings, base=base,
            default_graph=self._query_default_graph(), union=self._union and not self._merged(),
            entailment=next(iter(regimes)) if regimes else None,
            custom_functions=custom_functions, custom_aggregate_functions=custom_aggregate_functions))
        return result._set_query_prefixes(self._query_prefix_layer(text, base, shown))

    @staticmethod
    def _query_prefix_layer(text: Any, base: str | None, explicit: dict[str, str]) -> dict[str, str]:
        """The prefixes a query ran with, for how its result is written: the ``PREFIX`` lines of ``text`` (the engine reads those first), then ``explicit``."""
        from starlayer.sparql.parse_sparql import prologue_prefixes

        try:
            declared = prologue_prefixes(text, base) if isinstance(text, str) else {}
        except FormatError:
            declared = {}
        return {**explicit, **declared}

    def _query_store(self) -> ox.Store:
        return self.store

    def _merged(self) -> bool:
        return False

    def _query_default_graph(self) -> Any:
        return None

    def _text_prefixes(self, text: str, base: str | None, init_ns: Mapping[Any, Any] | None, update: bool = False) -> StarPrefixSet:
        """The prefixes SPARQL ``text`` uses that its own ``PREFIX`` lines and ``init_ns`` do not declare, with the namespaces this graph, then
        ``DEFAULT_PREFIX_SET``, gives them; ``FormatError`` for one nobody has."""
        from starlayer.sparql.parse_sparql import parse_sparql, parse_sparql_update
        from starlayer.sparql.prefix_resolution import resolve_prefixes

        return resolve_prefixes(parse_sparql_update if update else parse_sparql, text, base, init_ns, graph=self, parameter="prefixes")

    def _with_text_prefixes(self, text: Any, init_ns: Mapping[Any, Any] | None, base: str | None, update: bool, call: Callable[[Any], Any]) -> Any:
        """``call(prefixes)`` with the explicit ``init_ns``; when the engine refuses the text, the prefixes it uses that ``init_ns`` lacks are found in
        this graph and the defaults (``_text_prefixes``) and the call is made again, so text that declares everything is never parsed here."""
        explicit = explicit_map(init_ns)
        try:
            return call(explicit or None)
        except FormatError as error:
            if error.kind != "sparql" or not isinstance(text, str):
                raise
            try:
                found = self._text_prefixes(text, base, explicit, update)
            except FormatError as unresolved:
                if "undeclared prefix" in unresolved.why:
                    raise unresolved from None
                raise error
            if not found:
                raise error
            return call({**explicit, **found.to_dict()})

    @documented(group="Find and extract", see="03.03")
    def relevant_subgraph(self, query: Any) -> Any:
        """The triples of this graph that the answer of ``query`` depends on, as a new graph (for a dataset the quads, as a new dataset). ``query`` is the
        query text or a ``StarQuery`` and nothing else is taken (a second argument or any keyword is a ``TypeError``): the query's prefixes are resolved as
        for ``query()`` (see ``starlayer.sparql.relevant``), and a ``StarQuery`` brings its ``prefixes`` and ``initBindings``."""
        if isinstance(query, str):
            return self._relevant_with(query)
        given = self._star_query(query, "relevant_subgraph")
        return self._relevant_with(given.source, given.initBindings, given._prefixes_for(given.prefixes))

    def _relevant_with(self, query: str, initBindings: Mapping[Any, Any] | None = None, initNs: Mapping[str, str] | None = None) -> Any:  # noqa: N803
        """The body of ``relevant_subgraph()`` with the parameters a ``StarQuery`` carries."""
        from starlayer.sparql.relevant import relevant_subgraph

        explicit = explicit_map(initNs)
        return relevant_subgraph(self, query, initBindings, {**explicit, **self._text_prefixes(query, None, explicit).to_dict()})

    @documented(group="Query and infer")
    def check_query(self, query: Any) -> Any:
        """``starlayer.sparql.check_query`` for the query text that will run against this graph or dataset, so its prefixes count as declared; ``query`` is
        the text or a ``StarQuery`` and nothing else is taken (a second argument or any keyword is a ``TypeError``). A ``StarQuery`` is checked as its own
        ``check()`` checks it (its prefixes, ``base`` and functions; the graph's prefixes are not added)."""
        if isinstance(query, str):
            return self._check_with(query)
        return self._star_query(query, "check_query").check(self)

    def _check_with(self, text: str, *, custom_functions: Mapping[Any, Any] | None = None,
                    custom_aggregate_functions: Mapping[Any, Any] | None = None) -> Any:
        """The body of ``check_query()`` for text, with the functions a ``StarQuery`` carries."""
        from starlayer.sparql.check import check_query

        return check_query(
            text,
            prefixes=self.prefixes.to_dict(),
            custom_functions=custom_functions,
            custom_aggregate_functions=custom_aggregate_functions,
        )

    @documented(group="Run a configuration", see="03.01", example='g.update("INSERT DATA { <http://e/a> <http://e/p> <http://e/b> }")')
    def update(self, update: Any) -> None:
        """Run SPARQL Update on this graph: ``update`` is the update text or a ``StarQuery`` of update text, and nothing else is taken (a second argument or
        any keyword is a ``TypeError``). A ``StarQuery`` is run as ``update.update(graph)`` runs it, with its ``prefixes``, ``base``, ``initBindings`` and
        functions. ``initBindings`` pre-binds variables as a one-row ``VALUES`` joined into the ``WHERE`` of every operation that has one (Oxigraph's update has
        no such option, so the text is rewritten, ``execution/update_bindings.py``); a blank node value raises ``NotImplementedError``. On a ``StarGraph`` the
        update stays within its graph: what it leaves unqualified is aimed at the graph (``INSERT DATA`` triples, ``WITH`` / ``USING``, ``CLEAR ALL``) and an
        update that names another graph raises ``ValueError`` (``execution/update_scope.py``). On a dataset it acts on the whole store. On a ``default_union``
        dataset the ``WHERE`` of an ``INSERT`` / ``DELETE`` operation reads the union of all graphs, as ``query()`` does (done by adding ``USING`` clauses; see
        ``run.union_update_text`` for how, and its limits)."""
        if _lo.enabled():
            _lo.record(self, "update", update)
        return _lo.hand_over(self._star_query(update, "update").update, self)

    def _update_with(self, text: str, initNs: Mapping[str, str] | None = None, base: str | None = None, *,  # noqa: N803
                     initBindings: Mapping[Any, Any] | None = None,  # noqa: N803
                     custom_functions: Mapping[Any, Any] | None = None, custom_aggregate_functions: Mapping[Any, Any] | None = None) -> None:
        """The body of ``update()`` with the parameters a ``StarQuery`` carries."""
        try:
            self._with_text_prefixes(text, initNs, base, True, lambda ns: run.update(
                self.store, text, prefixes=None, init_ns=ns, base=base, union=self._union,
                overlap=self._overlap if self._union else None, custom_functions=custom_functions,
                custom_aggregate_functions=custom_aggregate_functions, scope=self._scope(), init_bindings=initBindings))
        finally:
            union.touch(self.store)

    # ---- RDF 1.2 reifiers (thin functions in reification.py) -----------------------------------------------------
    @documented(group="Change")
    def add_reification(self, reifier: Any, triple_term: Any) -> Any:
        """Add ``reifier rdf:reifies triple_term`` and return the graph."""
        from starlayer.graph import reification

        return reification.add_reification(self, reifier, triple_term)

    @documented(group="Read")
    def reifiers(self, tt: Any = None, predicate: Any = None, object: Any = None) -> Iterator[Any]:  # noqa: A002
        """The reifier nodes of ``tt`` (of every triple term when omitted), optionally narrowed by a ``(reifier, predicate, object)`` triple."""
        from starlayer.graph import reification

        return reification.reifiers(self, tt, predicate, object)

    @documented(group="Read")
    def reified_triples(self, reifier: Any = None) -> Iterator[ox.Triple]:
        """The triple terms that ``reifier`` reifies (every reified triple term when omitted)."""
        from starlayer.graph import reification

        return reification.reified_triples(self, reifier)

    @documented(group="Read")
    def annotations(self, tt: Any = None) -> Iterator[tuple[Any, Any, Any]]:
        """The ``(reifier, predicate, value)`` annotation triples of the reifiers of ``tt`` (of every triple term when omitted)."""
        from starlayer.graph import reification

        return reification.annotations(self, tt)

    @documented(group="Change")
    def remove_reification(self, reifier: Any, triple_term: Any = None) -> Any:
        """Remove ``reifier rdf:reifies triple_term`` (every link of the reifier when ``triple_term`` is omitted) and return the graph."""
        from starlayer.graph import reification

        return reification.remove_reification(self, reifier, triple_term)

    @documented(group="Read")
    def triple_terms(self, subject: Any = None, predicate: Any = None, object: Any = None) -> Iterator[ox.Triple]:  # noqa: A002
        """The distinct triple terms that occur as the object of a triple and match the pattern."""
        from starlayer.graph import reification

        return reification.triple_terms(self, subject, predicate, object)

    # ---- the SHACL engine's graph view -------------------------------------------------------------------------
    @documented(group="Read")
    def engine_view(self) -> Any:
        """This graph as the SHACL engine reads it (an ``OxigraphGraph`` over the same store)."""
        from starlayer.shacl.engine.oxigraph_view import DEFAULT, UNION, OxigraphGraph

        return OxigraphGraph(self.store, self._engine_graph_name(UNION, DEFAULT))

    @documented(group="Query and infer")
    def sparql_query(self, text: str, init_bindings: Mapping[str, Any] | None = None, custom_functions: Any = None) -> Any:
        """The engine's ``SparqlCapable`` hook (``custom_functions``: function IRI -> Python callable, as pyoxigraph takes them)."""
        return self._sparql_view().sparql_query(text, init_bindings, custom_functions)

    @documented(group="Query and infer")
    def sparql_query_batch(self, text: str, name: str, nodes: list, init_bindings: Mapping[str, Any] | None = None, custom_functions: Any = None) -> Any:
        """The engine's ``SparqlBatchCapable`` hook: one SELECT run for many values of the pre-bound variable ``name`` (see ``OxigraphGraph.sparql_query_batch``)."""
        return self._sparql_view().sparql_query_batch(text, name, nodes, init_bindings, custom_functions)

    def _sparql_view(self) -> Any:
        return self.engine_view()

    def _engine_graph_name(self, union: Any, default: Any) -> Any:
        raise NotImplementedError

    # ---- set operators ------------------------------------------------------------------------------------------
    def _op(self, name: str, other: Any) -> Any:
        if type(other) is not type(self):
            return NotImplemented
        from starlayer.graph import setops

        res = self._combine(getattr(setops, name), other)
        res.prefixes.update({**other.prefixes, **self.prefixes})
        return res

    def __add__(self, other: Any) -> Any:
        return self._op("union", other)

    def __sub__(self, other: Any) -> Any:
        return self._op("difference", other)

    def __and__(self, other: Any) -> Any:
        return self._op("intersection", other)

    def __xor__(self, other: Any) -> Any:
        return self._op("symmetric_difference", other)

    def __iadd__(self, other: Any) -> Any:
        if type(other) is not type(self):
            return NotImplemented
        self.extend(other.quads() if isinstance(self, StarDataset) else other.triples())
        return self

    def _items(self) -> list[Any]:
        return list(self.quads() if isinstance(self, StarDataset) else self.triples())

    def _discard(self, items: Iterable[Any]) -> None:
        g = self._add_graph()
        try:
            for item in list(items):  # a list: ``items`` may come from this very graph
                self.store.remove(self._quad(item, g))
        finally:
            union.touch(self.store)

    # The in-place forms change this graph itself, as ``+=`` does and as rdflib's ``-=`` and a Python set's ``-=``, ``&=``, ``^=`` do. Without
    # them Python would run ``a = a - b``, which makes a new in-memory graph and leaves every other reference to ``a`` (and a graph on disk) unchanged.
    def __isub__(self, other: Any) -> Any:
        if type(other) is not type(self):
            return NotImplemented
        self._discard(other._items())
        return self

    def __iand__(self, other: Any) -> Any:
        if type(other) is not type(self):
            return NotImplemented
        self._discard((self - other)._items())
        return self

    def __ixor__(self, other: Any) -> Any:
        if type(other) is not type(self):
            return NotImplemented
        common, only_other = self & other, other - self
        self._discard(common._items())
        self.extend(only_other._items())
        return self

    def _combine(self, fn: Any, other: Any) -> Any:
        raise NotImplementedError

    @documented(group="Change")
    def copy(self) -> Any:
        """An in-memory copy (new store) with a copy of the prefixes."""
        raise NotImplementedError

    def __copy__(self) -> Any:
        return self.copy()

    def __deepcopy__(self, memo: dict) -> Any:
        return self.copy()

    @documented(group="Parse and write")
    def to_rdflib(self, *, bnode_prefix: str | None = None, direction_policy: str = "datatype") -> Any:
        """A snapshot as plain rdflib (``rdflib.Graph`` for an ``StarGraph``, ``rdflib.Dataset`` for an ``StarDataset``), with
        RDF 1.2 presented as RDF 1.1 (``interop.to_rdf11``): each triple term becomes a blank node described by the
        ``rdf:PropositionForm`` basic encoding, each base-direction literal its datatype-IRI form (``direction_policy`` as in
        ``interop.encode_directions``). rdflib terms keep their lexical form as stored. Writes to the result do not reach
        this graph."""
        return _rdflib_bridge("to_rdflib()").to_rdflib_rdf11(self, bnode_prefix=bnode_prefix, direction_policy=direction_policy)

    def _refuse_path_pickle(self) -> None:
        if self._path is not None:
            raise TypeError(
                f"cannot pickle an {type(self).__name__} opened with path={self._path!r}: its data lives in an on-disk store. "
                "The unpickled object cannot reopen that path (a second opener of one RocksDB path is unsafe while this one is "
                "open, and the path may not exist where the pickle is read), and silently pickling the whole store would copy it "
                "into the pickle. Use .copy() for an in-memory copy, or serialize(format='nq') / parse() to move the data."
            )

    __hash__ = object.__hash__

    def __eq__(self, other: Any) -> bool:
        return self is other

    @property
    def ox(self) -> OxStore:
        """Oxigraph's own store methods, as Oxigraph defines them: ``g.ox.add(quad)``, ``g.ox.load(...)``, ``g.ox.flush()``. A method that
        writes keeps the write counter; on a ``StarGraph`` a call that would reach another graph raises ``ValueError``. See ``ox_store.py``."""
        return OxStore(self)


def _as_prefixes(value: Any, what: str = "prefixes") -> StarPrefixSet:
    """What a graph keeps for ``value``: a read-only view of it when it is a ``StarPrefixSet`` (or a view, which is unwrapped to its set), so the graph
    shares the caller's set and the caller's set is the only way to change it; else a new internal set made from a dict or pairs, which checks them."""
    if isinstance(value, StarPrefixSet):
        return value._view()
    if value is not None and not isinstance(value, (Mapping, Iterable)) or isinstance(value, str):
        raise TypeError(f"{what} takes a StarPrefixSet or a dict of prefix to namespace, not {type(value).__name__}")
    return StarPrefixSet(value)


def _sharing(graph: Any, owner: Any) -> Any:
    """``graph`` as a view of ``owner``: it reads and writes the dataset's one ``StarPrefixSet`` (so replacing the dataset's map reaches every view)
    and has, as made, the dataset's import settings."""
    graph._prefixes = owner._prefixes
    graph._prefix_owner = owner
    graph._set_imports(owner._imports_loader, owner._follow_imports)
    graph._set_held_entailment(owner._entailment)
    return graph


def _rdflib_bridge(what: str) -> Any:
    """The ``rdflib_bridge`` module, or an ``ImportError`` that says how to install rdflib (the core itself never imports it)."""
    from starlayer.graph import rdflib_bridge

    rdflib_bridge.require_rdflib(what)
    return rdflib_bridge


class StarGraph(_Base):
    """One graph of a store: the default graph (``identifier=None``) or the named graph ``identifier`` (a ``NamedNode``,
    ``BlankNode``, or an IRI string). ``SETTINGS`` names its settings: ``imports_loader``, ``follow_imports``, ``entailment`` and ``prefixes``."""

    def __init__(self, store: Any = None, path: Any = None, identifier: Any = None, *, prefixes: StarPrefixSet | Mapping[str, str] | None = None,
                 backend: str | None = None, endpoint: Any = None, max_age: float | None = None, pull: bool = True,
                 imports_loader: StarLoader | None = None, follow_imports: bool = False, entailment: Any = None) -> None:
        """``imports_loader`` / ``follow_imports`` are the graph's own ``owl:imports`` settings and ``entailment`` is the one its own ``infer()`` uses
        (see the properties of the same names).
        ``endpoint`` (an ``Endpoint``) holds this graph (the default graph, or the named graph ``identifier``) in a SPARQL endpoint;
        the graph keeps a full local copy, in memory or, with ``path``, on disk, in sync with the writes made through this object
        (``max_age`` seconds old at most, when given; ``pull=False`` opens an existing on-disk copy without asking the endpoint). See
        ``endpoint.py``."""
        _no_backend(backend)
        self._set_imports(imports_loader, follow_imports)
        self._set_held_entailment(entailment)
        self._g = terms.graph_name(identifier)
        if endpoint is not None:
            if store is not None:
                raise ValueError("give an endpoint, or a store")
            from starlayer.graph.endpoint import BackedStore

            self.store = BackedStore(endpoint, self._g, max_age=max_age, path=path, pull=pull)
            self._path = os.fspath(path) if path is not None else None
            self._prefixes = _as_prefixes(prefixes)
            self._hold_version()
        else:
            self._init_store(store, path, prefixes)

    @classmethod
    @documented(group="Parse and write")
    def from_rdflib(cls, graph: Any) -> StarGraph:
        """A new in-memory ``StarGraph`` with the triples, the prefixes its data uses and (when it is an IRI) identifier of an rdflib ``Graph`` or an
        old-style ``StarGraph``; a ``TripleTerm`` becomes a triple term, a directional literal in its datatype-IRI form
        (what ``to_rdflib`` writes) is restored, and the basic encoding is left as triples (``interop.from_basic`` decodes it).
        A term RDF does not allow raises ``ValueError``. An ``StarGraph`` is copied.
        For an rdflib dataset's named graphs use ``StarDataset.from_rdflib``."""
        if isinstance(graph, StarGraph):
            return graph.copy()
        if isinstance(graph, (StarDataset, ox.Store)):
            raise TypeError(f"StarGraph.from_rdflib takes an rdflib graph, not {type(graph).__name__}")
        return _rdflib_bridge("from_rdflib()").graph_from_rdflib(graph, restore_directions=True)

    @property
    def identifier(self) -> Any:
        """The name of the graph this ``StarGraph`` holds."""
        return self._g

    def _pattern_graph(self) -> Any:
        return self._g

    def _add_graph(self) -> Any:
        return self._g

    def _accepts(self, quad: ox.Quad) -> bool:
        return quad.graph_name == self._g

    def _quads_in(self, s: Any, p: Any, o: Any, g: Any) -> Iterator[ox.Quad]:
        if g is not ... and g != self._g:
            return iter(())
        return self._quads(s, p, o)

    def _retarget(self, target: Any) -> Any:
        def move(q: ox.Quad) -> ox.Quad:
            return ox.Quad(q.subject, q.predicate, q.object, target)

        return move

    def _serial_items(self, fmt: ox.RdfFormat) -> Iterable[Any]:
        if fmt in formats.QUAD_FORMATS:
            return self._quads(None, None, None)
        if isinstance(self._g, ox.DefaultGraph) and isinstance(self.store, ox.Store):
            # a triple format writes a default-graph quad as the triple it holds, so the quads go to the writer as they are (it is
            # about eight times faster than making a Triple of each one first); the writer reads them all within the call, on this thread
            return self.store.quads_for_pattern(None, None, None, self._g)
        return (ox.Triple(q.subject, q.predicate, q.object) for q in self._quads(None, None, None))

    def _pretty_source(self, fmt: ox.RdfFormat) -> Any:
        # a quad format keeps the graph name of a named graph (the pretty writer flattens one passed as such)
        return list(self._quads(None, None, None)) if fmt in formats.QUAD_FORMATS else self

    def _query_default_graph(self) -> Any:
        return self._g

    def _engine_graph_name(self, union: Any, default: Any) -> Any:
        return default if isinstance(self._g, ox.DefaultGraph) else self._g

    def _scope(self) -> Any:
        return self._g

    @documented(group="Change")
    def remove_graph(self) -> StarGraph:
        """Drop this graph from its store with its triples (the default graph is emptied). Oxigraph's own form: ``ox.remove_graph(name)``."""
        if isinstance(self._g, ox.DefaultGraph):
            self.store.clear_graph(self._g)
        else:
            self.store.remove_graph(self._g)
        union.touch(self.store)
        return self

    @documented(group="Read")
    def named_graphs(self) -> Iterator[Any]:
        """The names of the named graphs of the whole store, this one and the others, empty ones included. Oxigraph's own form: ``ox.named_graphs()``."""
        return iter(self.store.named_graphs())

    @documented(group="Change")
    def clear(self) -> StarGraph:
        """Remove every triple of this graph only; other graphs of the store are untouched."""
        self.store.clear_graph(self._g)
        union.touch(self.store)
        return self

    def _combine(self, fn: Any, other: StarGraph) -> StarGraph:
        a, b = ox.Store(), ox.Store()
        a.extend(ox.Quad(*t, ox.DefaultGraph()) for t in self.triples())
        b.extend(ox.Quad(*t, ox.DefaultGraph()) for t in other.triples())
        return StarGraph(store=fn(a, b), imports_loader=self._imports_loader, follow_imports=self._follow_imports, entailment=self._entailment)

    @documented(group="Read")
    def stored(self) -> StarGraph:
        """This graph as it is stored: a view of the same store (a write through either shows in both) that follows no imports, has no loader and holds no entailment, so
        a query, a rule set or a validation that targets it reads only the triples stored here. It shares this graph's ``prefixes``."""
        g = StarGraph(self.store, identifier=self._g)
        g._prefixes = self._prefixes
        g._prefix_owner = self
        return g

    @documented(group="Change")
    def copy(self) -> StarGraph:
        """An independent in-memory copy of this graph (same identifier; it follows the map this graph follows, if any, else has its own bindings). ``copy.copy`` and
        ``copy.deepcopy`` do the same, also for a graph opened with ``path=``."""
        g = StarGraph(identifier=self._g, imports_loader=self._imports_loader, follow_imports=self._follow_imports, entailment=self._entailment)
        g.store.extend(self._quads(None, None, None))
        self._carry_prefixes(g)
        return g

    def __reduce__(self) -> Any:
        """Pickle: the quads of this graph, its identifier and prefixes (``pyoxigraph.Store`` is not picklable), and its settings: ``imports_loader`` (a
        ``StarLoader``, which pickles by its settings), ``follow_imports`` and the held ``entailment`` (a ``StarEntailment``, pickled by its settings). A graph opened
        with ``path=`` is refused (``TypeError``), see ``_refuse_path_pickle``."""
        self._refuse_path_pickle()
        return (_rebuild_graph, (self._g, dict(self.prefixes), list(self._quads(None, None, None)), self._follow_imports, self._imports_loader, self._entailment))

    def __repr__(self) -> str:
        """A short form with the graph name and the triple count."""
        return f"<StarGraph {self._g} ({len(self)} triples)>"


class StarDataset(_Base):
    """The whole store: the default graph and every named graph. ``default_union`` (default True) makes ``triples`` / ``len`` / ``iter`` / SPARQL's default graph the
    union of all graphs, as the engine's graph view does; False restricts them to the default graph (rdflib's ``Dataset``). ``SETTINGS`` names its settings, as for ``StarGraph``."""

    _flat_format = ox.RdfFormat.TRIG
    _default_format = "trig"  # a dataset writes its graphs unless asked for a triple format

    def __init__(self, store: Any = None, path: Any = None, default_union: bool = True, *, prefixes: StarPrefixSet | Mapping[str, str] | None = None,
                 backend: str | None = None, endpoint: Any = None, max_age: float | None = None, pull: bool = True,
                 imports_loader: StarLoader | None = None, follow_imports: bool = False, entailment: Any = None) -> None:
        """``endpoint`` (an ``Endpoint``) holds the whole dataset in a SPARQL endpoint; ``path``, ``max_age`` and ``pull`` are as for
        ``StarGraph`` (see ``endpoint.py``). ``imports_loader`` / ``follow_imports`` are the dataset's own ``owl:imports`` settings: the
        dataset's imports are those of the triples it reads (the union of its graphs with ``default_union``, else its default graph), and
        ``graph()`` / ``default_graph`` / ``graphs()`` views carry the settings they had when made (a view's later change is its own).
        ``entailment`` is the one the dataset's own ``infer()`` uses (see the property)."""
        _no_backend(backend)
        self._set_imports(imports_loader, follow_imports)
        self._set_held_entailment(entailment)
        if endpoint is not None:
            if store is not None:
                raise ValueError("give an endpoint, or a store")
            from starlayer.graph.endpoint import BackedStore

            self.store = BackedStore(endpoint, dataset=True, max_age=max_age, path=path, pull=pull)
            self._path = os.fspath(path) if path is not None else None
            self._prefixes = _as_prefixes(prefixes)
            self._hold_version()
        else:
            self._init_store(store, path, prefixes)
        self._union = default_union
        self._overlap = union.Overlap()

    @classmethod
    @documented(group="Parse and write")
    def from_rdflib(cls, dataset: Any) -> StarDataset:
        """A new in-memory ``StarDataset`` from an rdflib ``Dataset`` / ``ConjunctiveGraph`` / ``StarDataset`` (every graph, empty
        named graphs too, the prefixes its data uses, ``default_union``) or from a plain graph (its triples go to the default graph). Terms as in
        ``StarGraph.from_rdflib``. An ``StarDataset`` is copied."""
        if isinstance(dataset, StarDataset):
            return dataset.copy()
        return _rdflib_bridge("from_rdflib()").dataset_from_rdflib(dataset)

    def _query_store(self) -> ox.Store:
        """The store SPARQL runs on: for a union default graph, one in which a triple held by several graphs is one triple
        (see ``union.py``)."""
        return self._overlap.store(self.store) if self._union else self.store

    def _merged(self) -> bool:
        return self._union and self._overlap.overlapping(self.store)

    @property
    def default_union(self) -> bool:
        """Whether the default graph is the union of all graphs."""
        return self._union

    def _pattern_graph(self) -> Any:
        return None if self._union else ox.DefaultGraph()

    def _add_graph(self) -> Any:
        return ox.DefaultGraph()

    def _quads_in(self, s: Any, p: Any, o: Any, g: Any) -> Iterator[ox.Quad]:
        return self._quads(s, p, o, None if g is ... else g)

    @documented(group="Read")
    def quads(self, pattern: tuple = (None, None, None, None)) -> Iterator[tuple[Any, Any, Any, Any]]:
        """Quads matching ``(s, p, o[, graph])`` as ``(s, p, o, graph)`` 4-tuples; graph ``None`` is any graph (the default graph included)."""
        s, p, o = pattern[:3]
        g = terms.graph_name(pattern[3]) if len(pattern) > 3 and pattern[3] is not None else None
        return ((q.subject, q.predicate, q.object, q.graph_name) for q in self._quads(s, p, o, g))

    def _serial_items(self, fmt: ox.RdfFormat) -> Iterable[Any]:
        if fmt in formats.QUAD_FORMATS:
            return self.store
        if next(self.store.quads_for_pattern(None, None, None, ox.DefaultGraph()), None) is not None and not any(True for _ in self.store.named_graphs()) \
                or len(self.store) == 0:
            return (ox.Triple(q.subject, q.predicate, q.object) for q in self.store)  # only the default graph has content
        # No multi-graph syntax in a triple format: flatten every graph into one, as the old class did. Which graph a triple
        # came from is not kept; a triple in several graphs is written once. Use trig or nquads to keep the graphs.
        seen: set[ox.Triple] = set()
        flat = []
        for q in self.store:
            t = ox.Triple(q.subject, q.predicate, q.object)
            if t not in seen:
                seen.add(t)
                flat.append(t)
        return flat

    def _pretty_source(self, fmt: ox.RdfFormat) -> Any:
        return self if fmt in formats.QUAD_FORMATS else list(self._serial_items(fmt))

    @documented(group="Read")
    def named_graphs(self) -> Iterator[Any]:
        """The names of the named graphs of the store, empty ones included (``graphs()`` makes a graph object of each). Oxigraph's own form: ``ox.named_graphs()``."""
        return iter(self.store.named_graphs())

    @documented(group="Change")
    def add_graph(self, identifier: Any) -> StarDataset:
        """Create an empty named graph, so it is listed before it holds a triple. Oxigraph's own form: ``ox.add_graph(name)``."""
        self.store.add_graph(terms.graph_name(identifier))
        union.touch(self.store)
        return self

    @documented(group="Change")
    def clear_graph(self, identifier: Any = None) -> StarDataset:
        """Remove the triples of one graph (the default graph when ``identifier`` is None) and keep the graph; ``remove_graph`` drops it. Oxigraph's own form: ``ox.clear_graph(name)``."""
        self.store.clear_graph(terms.graph_name(identifier))
        union.touch(self.store)
        return self

    @documented(group="Change")
    def remove_graph(self, identifier: Any) -> StarDataset:
        """Remove a named graph with its triples (the default graph is emptied). ``ox.remove_graph(name)`` is Oxigraph's own form."""
        name = terms.graph_name(identifier)
        if isinstance(name, ox.DefaultGraph):
            self.store.clear_graph(name)
        else:
            self.store.remove_graph(name)
        union.touch(self.store)
        return self

    @documented(group="Change")
    def remove(self, pattern: tuple) -> StarDataset:
        """Remove every quad matching ``(s, p, o[, graph])`` (``None`` is a wildcard).

        Without a graph, a union dataset matches in every graph; otherwise only the default graph is searched."""
        s, p, o = pattern[:3]
        g = terms.graph_name(pattern[3]) if len(pattern) > 3 and pattern[3] is not None else self._pattern_graph()
        for q in list(self._quads(s, p, o, g)):
            self.store.remove(q)
        union.touch(self.store)
        return self

    @property
    def default_graph(self) -> StarGraph:
        """The dataset's default graph as a ``StarGraph`` (re-made on each access; it shares this dataset's ``prefixes``)."""
        return _sharing(StarGraph(self.store), self)

    @documented(group="Parse and write")
    def to_graph(self) -> StarGraph:
        """Every triple of every graph merged into one new in-memory ``StarGraph`` (provenance by graph is lost; equal triples
        collapse). It is a copy: it can be queried or compared on its own."""
        g = StarGraph(prefixes=dict(self.prefixes), imports_loader=self._imports_loader, follow_imports=self._follow_imports, entailment=self._entailment)
        g.extend(ox.Triple(q.subject, q.predicate, q.object) for q in self.store)
        return g

    # The reifier methods keep provenance here: each returns a StarDataset whose graphs hold the matching reifier triples, as the
    # old StarDataset did (the ``reification.*`` functions on a dataset yield the flat terms).
    def _reifier_dataset(self, pick: Any) -> StarDataset:
        result = StarDataset(default_union=self._union, prefixes=dict(self.prefixes))
        for g in self.graphs():
            triples = list(pick(g))
            if triples:
                result.graph(g.identifier).extend(triples)
        return result

    @documented(group="Read")
    def reifiers(self, tt: Any = None, predicate: Any = None, object: Any = None) -> StarDataset:  # noqa: A002
        """A dataset of every matching reifier's triples (its ``rdf:reifies`` links and annotations), each kept in the graph it
        came from. ``list(reification.reifiers(ds))`` gives the reifier nodes alone."""
        return self._reifier_dataset(lambda g: (t for r in g.reifiers(tt, predicate, object) for t in g.triples((r, None, None))))

    @documented(group="Read")
    def reified_triples(self, reifier: Any = None) -> StarDataset:
        """A dataset of the ``reifier rdf:reifies <triple term>`` triples of ``reifier`` (of every reifier, with none), per graph."""
        def pick(g: Any) -> Any:
            if reifier is None:
                return ((r, terms.RDF_REIFIES, tt) for tt in g.reified_triples() for r in g.reifiers(tt))
            return ((terms.term(reifier), terms.RDF_REIFIES, tt) for tt in g.reified_triples(reifier))

        return self._reifier_dataset(pick)

    @documented(group="Read")
    def annotations(self, tt: Any = None) -> StarDataset:
        """A dataset of the annotation triples ``(reifier, predicate, value)`` of every reifier of ``tt`` (of any triple term, with none), per graph."""
        return self._reifier_dataset(lambda g: g.annotations(tt))

    # ---- graph management ---------------------------------------------------------------------------------------
    @documented(group="Read", see="02.02", example=_examples.DATASET_GRAPH)
    def graph(self, identifier: Any = None) -> StarGraph:
        """One graph of the dataset as a ``StarGraph`` (created, empty, if it does not exist yet); shares this dataset's ``prefixes`` dict."""
        name = terms.graph_name(identifier)
        if not isinstance(name, ox.DefaultGraph):
            self.store.add_graph(name)
        return _sharing(StarGraph(self.store, identifier=name), self)

    @documented(group="Read")
    def graphs(self) -> list[StarGraph]:
        """The default graph, then every named graph (empty ones included)."""
        return [self.graph(None), *(_sharing(StarGraph(self.store, identifier=n), self) for n in self.store.named_graphs())]

    @documented(group="Read")
    def graph_names(self) -> list[Any]:
        """The names of the named graphs, empty ones included (the default graph is not listed)."""
        return list(self.store.named_graphs())

    @documented(group="Read")
    def has_graph(self, identifier: Any) -> bool:
        """Whether ``identifier`` names a graph of the dataset; the default graph always exists."""
        name = terms.graph_name(identifier)
        return isinstance(name, ox.DefaultGraph) or name in set(self.store.named_graphs())

    @documented(group="Change")
    def clear(self) -> StarDataset:
        """Remove every quad and every named graph."""
        self.store.clear()
        union.touch(self.store)
        return self

    def _engine_graph_name(self, union: Any, default: Any) -> Any:
        return union if self._union else default

    def _sparql_view(self) -> Any:
        from starlayer.shacl.engine.oxigraph_view import DEFAULT, OxigraphGraph

        if self._merged():  # a triple in two graphs: its SPARQL runs on the merged copy, where it is one triple
            return OxigraphGraph(self._overlap.store(self.store), DEFAULT)
        return self.engine_view()

    def _query_default_graph(self) -> Any:
        return None

    def _combine(self, fn: Any, other: StarDataset) -> StarDataset:
        return StarDataset(store=fn(self.store, other.store), default_union=self._union,
                                imports_loader=self._imports_loader, follow_imports=self._follow_imports, entailment=self._entailment)

    @documented(group="Read")
    def stored(self) -> StarDataset:
        """This dataset as it is stored: a view of the same store (a write through either shows in both) with its ``default_union`` that follows no imports, has no loader and
        holds no entailment, so a query, a rule set or a validation that targets it reads only the quads stored here. It shares this dataset's ``prefixes``."""
        d = StarDataset(self.store, default_union=self._union)
        d._prefixes = self._prefixes
        d._prefix_owner = self
        return d

    @documented(group="Change")
    def copy(self) -> StarDataset:
        """An independent in-memory copy of this dataset, including empty named graphs, prefixes and ``default_union``."""
        d = StarDataset(default_union=self._union, imports_loader=self._imports_loader, follow_imports=self._follow_imports, entailment=self._entailment)
        d.store.extend(self.store)
        for name in self.store.named_graphs():  # empty named graphs have no quad to carry them
            d.store.add_graph(name)
        self._carry_prefixes(d)
        return d

    def __reduce__(self) -> Any:
        """Pickle: every quad, the named graphs (also empty ones), ``default_union``, the prefixes and the settings (``imports_loader``, ``follow_imports``
        and the held ``entailment``, as for a graph). A dataset opened with ``path=`` is refused (``TypeError``), see ``_refuse_path_pickle``."""
        self._refuse_path_pickle()
        return (_rebuild_dataset, (self._union, dict(self.prefixes), list(self.store), list(self.store.named_graphs()), self._follow_imports,
                                   self._imports_loader, self._entailment))

    def __repr__(self) -> str:
        """A short form with the quad count."""
        return f"<StarDataset ({len(self.store)} quads)>"


def _rebuild_graph(identifier: Any, prefixes: dict[str, str], quads: list[ox.Quad], follow_imports: bool = False,
                   imports_loader: StarLoader | None = None, entailment: Any = None) -> StarGraph:
    g = StarGraph(identifier=identifier, prefixes=prefixes, follow_imports=follow_imports, imports_loader=imports_loader, entailment=entailment)
    g.store.extend(quads)
    return g


def _rebuild_dataset(default_union: bool, prefixes: dict[str, str], quads: list[ox.Quad], names: list[Any], follow_imports: bool = False,
                     imports_loader: StarLoader | None = None, entailment: Any = None) -> StarDataset:
    d = StarDataset(default_union=default_union, prefixes=prefixes, follow_imports=follow_imports, imports_loader=imports_loader, entailment=entailment)
    d.store.extend(quads)
    for name in names:
        d.store.add_graph(name)
    return d
