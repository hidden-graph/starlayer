"""``StarLoader``: the built-in ``imports_loader`` that reads local files, ``file:`` URLs and web addresses (#226, stage 3)."""

from __future__ import annotations

import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import pyoxigraph as ox

from starlayer.errors import ExecutionError
from starlayer.graph import formats as formats_module
from starlayer.graph.imports import (
    OWL_IMPORTS,
    OWL_VERSION_IRI,
    _declared,
    _malformed_import,
    _satisfied,
    _triples,
    _unresolved_error,
    check_depth,
)
from starlayer.graph.show import Showable
from starlayer.help import documented, has_help

_ACCEPT = ("text/turtle, application/rdf+xml;q=0.9, application/ld+json;q=0.9, application/n-triples, application/trig, "
           "application/n-quads, text/n3;q=0.5, text/plain;q=0.5, */*;q=0.1")
_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.\-]*):")
_GUESS_SUFFIXES = (".ttl", ".rdf", ".owl", ".nt", ".trig", ".nq", ".jsonld", ".omn")
_MISSING_STATUS = (404, 410)
_MAX_REDIRECTS = 10


def _fail(message: str, iri: str, cause: BaseException | None = None) -> ExecutionError:
    error = ExecutionError(message, kind="import", context=f"owl:imports <{iri}>")
    error.__cause__ = cause
    return error


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Follows at most ``max_redirections`` redirects, to http or https only, each target checked by ``check``."""

    max_redirections = _MAX_REDIRECTS

    def __init__(self, check: Any, iri: str) -> None:
        self._check = check
        self._iri = iri

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> Any:
        if urllib.parse.urlsplit(newurl).scheme.lower() not in ("http", "https"):
            raise _fail(f"<{self._iri}> redirects to <{newurl}>, which is not an http or https address", self._iri)
        self._check(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@has_help(groups=("Settings", "As data"), default_groups={"copy": "Settings", "to_dict": "As data", "to_json": "As data", "resolve": "Settings"})
class StarLoader(Showable):
    """The built-in ``imports_loader``: reads an import from a local file, a ``file:`` URL or an ``http:`` / ``https:`` address.

    ``SETTINGS`` names the settings (the constructor arguments, which are also what ``copy()`` accepts). ``from_dict()`` / ``from_json()`` read what ``to_dict()`` / ``to_json()`` wrote.
    Two loaders are equal when they are of the same class and have the same settings (unhashable, since the settings can be assigned).

    It is never implicit. Nothing in StarLayer uses it unless it is set as the ``imports_loader`` of the object that owns the imports
    (a graph, a ``StarEntailment``, a ``StarShacl`` or a ``StarRuleSet``); following imports with no loader is the usual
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
    the allow-list, the timeout, the size limit and the scheme check are there."""

    def __init__(self, allow: Iterable[str] | None = None, timeout: float | None = 30, max_bytes: int | None = 50 * 1024 * 1024,
                 base: Mapping[str, Any] | None = None, formats: Mapping[str, str] | None = None,
                 max_depth: int | None = 10) -> None:
        if isinstance(allow, str):
            raise TypeError("allow is a list of address prefixes, not one string")
        if timeout is not None and (isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0):
            raise ValueError(f"timeout must be a positive number of seconds or None, not {timeout!r}")
        if max_bytes is not None and (isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1):
            raise ValueError(f"max_bytes must be a positive integer or None, not {max_bytes!r}")
        if max_depth is not None and (isinstance(max_depth, bool) or not isinstance(max_depth, int) or max_depth < 1):
            raise ValueError(f"max_depth must be a positive integer or None, not {max_depth!r}")
        self._documents: dict[tuple[str, Any], Any] = {}
        self._epoch = 0
        self._lock = threading.RLock()
        self.max_depth = max_depth
        self.allow: tuple[str, ...] | None = None if allow is None else tuple(str(a) for a in allow)
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.base: dict[str, Path] = {str(k): Path(v) for k, v in (base or {}).items()}
        self.formats: dict[str, str] = {str(k).lower(): str(v) for k, v in (formats or {}).items()}
        for name in self.formats.values():
            if not (formats_module.is_manchester(name) or _known(name)):
                raise ValueError(f"unknown RDF format {name!r} in formats")

    #: the names of this object's settings (the constructor arguments that are settings), in the order ``to_dict()`` lists them
    SETTINGS = ("allow", "timeout", "max_bytes", "max_depth", "base", "formats")
    #: what a loader keeps and is not a setting: the fetched documents, the count of drops (``_epoch``) and the lock; never copied, pickled or compared
    _KEPT = ("_documents", "_epoch", "_lock")

    def __setattr__(self, name: str, value: Any) -> None:
        super().__setattr__(name, value)
        if name in self.SETTINGS and "_documents" in self.__dict__:
            self.clear_cache()  # the documents kept passed the old rules

    def _state(self) -> dict[str, Any]:
        return {k: v for k, v in self.__dict__.items() if k not in self._KEPT}

    def __getstate__(self) -> dict[str, Any]:
        return self._state()

    def __setstate__(self, state: dict[str, Any]) -> None:
        self.__dict__.update(state)
        self._documents, self._epoch, self._lock = {}, 0, threading.RLock()

    # ---- the fetched documents (shared by every object given this loader) ----------------------------------------
    def _document(self, iri: Any, kind: str = "graph", view: Any = None) -> Any:
        """What this loader answered for ``iri`` (``kind`` ``"graph"`` or ``"rules"``): the kept document, else fetched now, kept and returned (``None``, an unsupplied
        import, is never kept). A graph document is a read-only snapshot with its blank nodes renamed for ``iri``; the lock is held across the fetch, so two threads asking
        for one IRI fetch it once."""
        key = (kind, iri)
        with self._lock:
            if key in self._documents:
                return self._documents[key]
            result = self(iri, kind)
            if result is None:
                return None
            if kind == "graph":
                from starlayer.graph.followed import _snapshot

                result = _snapshot(view(result) if view is not None else result, iri)
            self._documents[key] = result
            return result

    @documented(group="Settings")
    def clear_cache(self) -> StarLoader:
        """Drop every document this loader kept (the next object that needs one fetches it again, and results built from them are made again at their next use). The
        settings are never changed. Returns the loader."""
        with self._lock:
            self._documents.clear()
            self._epoch += 1
        return self

    def _forget(self, iris: Any, kind: str | None = None) -> None:
        """Drop the documents kept for these import IRIs (all kinds, or only ``kind``): what ``refresh_imports()`` of an object does for the imports it reads. ``_epoch``
        counts the drops, so a result built from the documents is stale when it has changed."""
        with self._lock:
            dropped = [k for k in self._documents if (kind is None or k[0] == kind) and (iris is None or k[1] in iris)]
            for k in dropped:
                del self._documents[k]
            if dropped:
                self._epoch += 1

    def _show(self, terms: Any) -> dict[str, Any]:
        """The settings as plain values (a subclass such as ``starontology.local_loader`` reports its class under ``"type"``)."""
        return {
            "type": type(self).__name__,
            "allow": None if self.allow is None else list(self.allow),
            "timeout": self.timeout,
            "max_bytes": self.max_bytes,
            "max_depth": self.max_depth,
            "base": {k: str(v) for k, v in self.base.items()},
            "formats": dict(self.formats),
        }

    def copy(self, **changes: Any) -> StarLoader:
        """A new loader with the same settings but ``changes`` applied (``allow``, ``timeout``, ``max_bytes``, ``max_depth``, ``base``, ``formats``); the
        original is unchanged. A subclass keeps its class and what it adds. A name that is not a setting is a ``TypeError``, and a value is checked as the
        constructor checks it."""
        unknown = sorted(set(changes) - set(self.SETTINGS))
        if unknown:
            raise TypeError(f"StarLoader has no setting {unknown[0]!r}; the settings are {list(self.SETTINGS)!r}")
        made = object.__new__(type(self))
        made.__dict__.update(self._state())  # no documents: the copy fetches its own
        current = {"allow": self.allow, "timeout": self.timeout, "max_bytes": self.max_bytes, "max_depth": self.max_depth, "base": self.base, "formats": self.formats}
        StarLoader.__init__(made, **{**current, **changes})
        return made

    __copy__ = copy

    @classmethod
    def from_dict(cls, data: Any) -> StarLoader:
        """The loader ``to_dict()`` described. A dict whose ``type`` is another class (a subclass shows its own name) is ``FormatError`` kind ``"settings"``: build the subclass
        yourself, a dict cannot say what it adds. Unknown keys are the same error; a value of the wrong type is the constructor's error."""
        from starlayer.graph import from_data

        data = from_data.mapping(cls, data)
        from_data.keys(cls, data, ("type", *cls.SETTINGS))
        kind = data.get("type", cls.__name__)
        if kind != cls.__name__:
            raise from_data.error(cls, f"the dict describes a {kind}, which a dict cannot rebuild; make it with its own constructor", "type")
        return cls(**{name: data[name] for name in cls.SETTINGS if name in data})

    @classmethod
    def from_json(cls, text: str) -> StarLoader:
        """The loader ``to_json()`` wrote (see :meth:`from_dict`)."""
        from starlayer.graph import from_data

        return cls.from_dict(from_data.parse_json(cls, text))

    def __eq__(self, other: object) -> bool:
        """Equal by value: the same class and the same settings (``allow``, ``timeout``, ``max_bytes``, ``max_depth``, ``base``, ``formats`` and any attribute a subclass
        adds). Unhashable, since the settings can be assigned."""
        if not isinstance(other, StarLoader):
            return NotImplemented
        return type(self) is type(other) and self._state() == other._state()

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return (f"StarLoader(allow={self.allow!r}, timeout={self.timeout!r}, max_bytes={self.max_bytes!r}, max_depth={self.max_depth!r}, "
                f"base={ {k: str(v) for k, v in self.base.items()}!r}, formats={self.formats!r})")

    def __call__(self, iri: Any, kind: str = "graph") -> Any:
        if kind not in ("graph", "rules"):
            raise ValueError(f"kind must be 'graph' or 'rules', not {kind!r}")
        text = getattr(iri, "value", iri)
        if not isinstance(text, str):
            raise TypeError(f"an import is a NamedNode or text, not {type(iri).__name__}")
        mapped = self._mapped(text)
        if mapped is not None:
            return self._from_file(mapped, text, kind, via_iri=True)
        scheme = _SCHEME.match(text)
        if scheme is None or (len(scheme.group(1)) == 1 and text[1:3] in (":\\", ":/")):  # a path (a Windows drive letter is not a scheme)
            return self._from_file(Path(text), text, kind)
        name = scheme.group(1).lower()
        if name == "file":
            return self._from_file(_file_url_path(text), text, kind)
        if name in ("http", "https"):
            return self._from_web(text, kind)
        raise _fail(f"<{text}> is not read: the {name}: scheme is not supported (only file:, a local path, http: and https:)", text)

    def resolve(self, g: Any, *, view: Any = None, malformed: Any = None, loader_name: str = "imports_loader", collect: Any = None) -> set:
        """Follow ``g``'s ``owl:imports`` transitively with this loader and return the triples that were loaded (the caller merges them as it
        needs), or raise ``ExecutionError`` kind ``"import"``. ``g`` is not changed. This is what an application gets by giving a loader to a graph,
        an ontology, a shapes graph or (for ``IMPORTS``, which has its own walk in ``srl``) a rule set: it reads each document with ``self(iri)``,
        reads that document's own imports in turn, fetches each document once, ends cycles, stops at ``max_depth`` (the importing graph's own imports
        are depth 1, theirs 2, and so on, counted along the shortest way a document is reached; one deeper raises, it is never skipped) and leaves out
        what is already satisfied (a subject of ``g`` or of what was loaded so far, a built-in ontology, the ``owl:versionIRI`` of a present ontology).
        ``view`` turns a loader's result into a graph with ``triples(pattern)``, ``malformed`` builds the error for an ``owl:imports`` object that
        is not an IRI, ``loader_name`` is the name of the loader parameter in messages, and with ``collect`` an unresolved import is added there
        (and what was loaded returned) instead of raising. A document this loader already fetched is not asked for again (see the class docstring), and what is
        merged is the kept snapshot of it."""
        limit = self.max_depth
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
            if _satisfied(g, iri, subjects, versions):
                continue
            check_depth(iri, depth[iri], limit, f"owl:imports <{iri.value}>")
            try:
                result = self._document(iri, "graph", view)
            except Exception as exc:
                raise ExecutionError(
                    f"owl:imports <{iri.value}> cannot be loaded: {type(exc).__name__}: {exc}",
                    kind="import", context=f"owl:imports <{iri.value}>", unresolved=(iri,),
                ) from exc
            if result is None:
                continue
            triples = _triples(result)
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
            why = f"{loader_name} returned no graph that has {'it' if len(missing) == 1 else 'them'} as a subject"
            error = _unresolved_error(missing, why, loader_name)
            if collect is None:
                raise error
            collect.add(error)
        return imported

    # ---- allow-list -----------------------------------------------------------------------------------------------
    def _check_web(self, url: str, iri: str) -> None:
        if self.allow is not None and not any(url.startswith(a) for a in self.allow):
            raise _fail(f"<{url}> is not read: it matches none of the allowed address prefixes {list(self.allow)!r}"
                        + ("" if url == iri else f" (reached by a redirect from <{iri}>)"), iri)

    def _check_file(self, path: Path, iri: str, via_iri: bool) -> None:
        if self.allow is None:
            return
        resolved = path.resolve()
        for entry in self.allow:
            if via_iri and iri.startswith(entry):
                return
            scheme = _SCHEME.match(entry)
            if scheme is not None and scheme.group(1).lower() in ("http", "https"):
                continue
            try:
                allowed = _file_url_path(entry) if entry.lower().startswith("file:") else Path(entry)
                resolved.relative_to(allowed.resolve())
                return
            except (ValueError, ExecutionError):
                continue
        raise _fail(f"<{iri}> is not read: {resolved} is in none of the allowed folders or address prefixes {list(self.allow)!r}", iri)

    # ---- sources ---------------------------------------------------------------------------------------------------
    def _mapped(self, text: str) -> Path | None:
        best = max((p for p in self.base if text.startswith(p)), key=len, default=None)
        if best is None:
            return None
        rest = urllib.parse.unquote(text[len(best):].split("#", 1)[0]).rstrip("/")
        folder = self.base[best]
        if not rest:
            return folder
        if any(part == ".." for part in re.split(r"[\\/]", rest)) or rest.startswith(("/", "\\")):
            raise _fail(f"<{text}> is not read: its name below {best} leaves the folder {folder}", text)
        target = folder / rest
        if not target.is_file():
            for suffix in _GUESS_SUFFIXES:
                if (folder / (rest + suffix)).is_file():
                    target = folder / (rest + suffix)
                    break
        return target

    def _from_file(self, path: Path, iri: str, kind: str, *, via_iri: bool = False) -> Any:
        self._check_file(path, iri, via_iri)
        try:
            if not path.is_file():
                return None
            with open(path, "rb") as fh:
                body = self._read(fh, iri)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise _fail(f"<{iri}> cannot be read from {path}: {exc}", iri, exc) from exc
        return self._finish(body, kind, iri, media=None, name=str(path), charset=None, base=iri if via_iri else path.resolve().as_uri())

    def _from_web(self, url: str, kind: str) -> Any:
        self._check_web(url, url)
        deadline = None if self.timeout is None else time.monotonic() + self.timeout
        opener = urllib.request.build_opener(_Redirects(lambda target: self._check_web(target, url), url))
        request = urllib.request.Request(url, headers={"Accept": _ACCEPT, "Accept-Encoding": "identity", "User-Agent": "starlayer-imports"})
        try:
            with opener.open(request, timeout=self.timeout) as response:
                body = self._read(response, url, deadline)
                media = response.headers.get_content_type() if response.headers.get("Content-Type") else None
                charset = response.headers.get_content_charset()
                final = response.geturl()
        except urllib.error.HTTPError as exc:
            if exc.code in _MISSING_STATUS:
                return None
            raise _fail(f"<{url}> cannot be fetched: HTTP {exc.code} {exc.reason}", url, exc) from exc
        except urllib.error.URLError as exc:
            raise _fail(f"<{url}> cannot be fetched: {exc.reason}", url, exc) from exc
        except TimeoutError as exc:
            raise _fail(f"<{url}> cannot be fetched: no answer within {self.timeout} seconds", url, exc) from exc
        except OSError as exc:  # a reset connection, an incomplete read
            raise _fail(f"<{url}> cannot be fetched: {exc}", url, exc) from exc
        return self._finish(body, kind, url, media=media, name=urllib.parse.urlsplit(final).path, charset=charset, base=final)

    def _read(self, source: Any, iri: str, deadline: float | None = None) -> bytes:
        chunks: list[bytes] = []
        size = 0
        while True:
            chunk = source.read(65536)
            if not chunk:
                return b"".join(chunks)
            size += len(chunk)
            if self.max_bytes is not None and size > self.max_bytes:
                raise _fail(f"<{iri}> is not read: the document is larger than max_bytes ({self.max_bytes})", iri)
            if deadline is not None and time.monotonic() > deadline:
                raise _fail(f"<{iri}> cannot be fetched: not complete within {self.timeout} seconds", iri)
            chunks.append(chunk)

    # ---- result ----------------------------------------------------------------------------------------------------
    def _format(self, media: str | None, name: str) -> str:
        if media is not None:
            hit = self.formats.get(media.lower())
            if hit is not None:
                return hit
            if media.lower() in formats_module._NAMES:
                return media.lower()
        suffix = "." + name.rsplit(".", 1)[-1].lower() if "." in name.rsplit("/", 1)[-1] else ""
        hit = self.formats.get(suffix)
        if hit is not None:
            return hit
        if suffix in (".omn", ".manchester"):
            return "manchester"
        guessed = formats_module.format_from_path(name)
        return "turtle" if guessed is None else _name_of(guessed)

    def _finish(self, body: bytes, kind: str, iri: str, *, media: str | None, name: str, charset: str | None, base: str) -> Any:
        if kind == "rules":
            try:
                return body.decode(charset or "utf-8")
            except (UnicodeDecodeError, LookupError) as exc:
                raise _fail(f"<{iri}> is not text in {charset or 'utf-8'}: {exc}", iri, exc) from exc
        from starlayer.graph.core import StarDataset, StarGraph

        fmt = self._format(media, name)
        if formats_module.is_manchester(fmt) or formats_module.to_format(fmt) not in formats_module.QUAD_FORMATS:
            return StarGraph().parse(data=body, format=fmt, base=base)
        dataset = StarDataset(default_union=True)
        dataset.parse(data=body, format=fmt, base=base)
        graph = StarGraph()
        graph.extend(dataset.triples((None, None, None)))
        return graph


def _file_url_path(url: str) -> Path:
    parts = urllib.parse.urlsplit(url)
    if parts.netloc not in ("", "localhost"):
        raise _fail(f"<{url}> is not read: a file: URL names a file on this machine only", url)
    return Path(urllib.request.url2pathname(parts.path))


def _known(name: str) -> bool:
    try:
        formats_module.to_format(name)
    except ValueError:
        return False
    return True


def _name_of(fmt: Any) -> str:
    for name, value in formats_module._NAMES.items():
        if value == fmt and "/" not in name:
            return name
    raise ValueError(f"no name for {fmt!r}")  # pragma: no cover

