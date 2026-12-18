"""How a form, its data or a search writes its terms for ``to_dict()`` / ``to_json()`` (appendix E): whole IRIs, or abbreviated with the prefixes of the data and shapes graphs, and a literal as text or as a dict.

``to_dict()`` is the whole object: whole IRIs and typed literals. ``to_json(iris="short", prefix_map=False, typed=False)`` abbreviates and writes a literal as its text; ``prefix_map=True`` adds the prefixes the output uses;
``typed=True`` with ``iris="full"`` writes what ``to_dict()`` returns.
"""

from __future__ import annotations

import json
import re
from typing import Any

import pyoxigraph as ox

from starlayer.graph.qnames import iris_option
from starlayer.shacl.engine.terms import Literal, text

_NAME = re.compile(r"([A-Za-z][\w-]*):(?!//)\S*")


def whole(node: Any) -> str:
    """A term as text with its IRI whole: an IRI is its text, a blank node ``_:label``, a literal its lexical form."""
    if isinstance(node, ox.NamedNode):
        return node.value
    if isinstance(node, ox.BlankNode):
        return "_:" + node.value
    if isinstance(node, Literal):
        return node.value
    return text(node)


class Shown:
    """The wording of one dump: ``base`` is a ``Words`` (IRIs abbreviated) or None (IRIs whole), ``typed`` writes a literal as a dict with its datatype or language."""

    def __init__(self, base: Any, typed: bool) -> None:
        self.base = base
        self.typed = typed

    def data(self, node: Any) -> str:
        """A data term as text."""
        return whole(node) if self.base is None else self.base.data(node)

    def shape(self, node: Any) -> str:
        """A shapes-graph term as text."""
        return whole(node) if self.base is None else self.base.shape(node)

    def rebased(self, base: Any) -> Shown:
        """The same wording over another ``Words`` (a nested form's data is worded with its own graphs); whole IRIs stay whole."""
        return Shown(None if self.base is None else base, self.typed)

    def literal(self, term: Any) -> Any:
        """A literal as its text, or with ``typed`` as ``{"value", "datatype" | "language", "direction"}`` (a plain string has only a value)."""
        if not self.typed:
            return term.value
        out: dict[str, Any] = {"value": term.value}
        if term.language:
            out["language"] = term.language
            if term.direction is not None:
                out["direction"] = "rtl" if term.direction == ox.BaseDirection.RTL else "ltr"
        elif term.datatype.value != "http://www.w3.org/2001/XMLSchema#string":
            out["datatype"] = self.shape(term.datatype)
        return out


def used_prefixes(out: Any, prefixes: dict[str, str]) -> dict[str, str]:
    """The prefixes of ``prefixes`` that a name in ``out`` (``ex:alice``) starts with, in prefix order."""
    found: set[str] = set()

    def walk(value: Any) -> None:
        if isinstance(value, str):
            m = _NAME.fullmatch(value)
            if m and m.group(1) in prefixes:
                found.add(m.group(1))
        elif isinstance(value, dict):
            for k, v in value.items():
                walk(k)
                walk(v)
        elif isinstance(value, (list, tuple)):
            for v in value:
                walk(v)

    walk(out)
    return {p: str(prefixes[p]) for p in sorted(found)}


def dump(build: Any, words: Any, prefix_source: Any, indent: int | None, iris: str, prefix_map: bool, typed: bool) -> str:
    """JSON text of ``build(shown)``: ``words`` is the abbreviating ``Words`` and ``prefix_source()`` the prefixes it reads from."""
    full, with_map = iris_option(iris, prefix_map)
    out = build(Shown(None if full else words, typed))
    if with_map:
        out = {"prefixes": used_prefixes(out, prefix_source()), **out}
    return json.dumps(out, indent=indent, ensure_ascii=False)
