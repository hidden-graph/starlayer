"""``to_dict()`` and ``to_json()`` for the objects that only hold terms, numbers and text (appendix E): ``plain`` turns a value into plain Python values, and ``Showable`` is the
mixin that gives an object the two methods.

``to_dict()`` is the whole object with whole IRIs and each literal as a dict with its datatype or language; ``to_json()`` is the same for reading (IRIs abbreviated with the
prefixes of ``_show_prefixes()``, literals as text), and ``typed=True`` with ``iris="full"`` makes it equal to ``to_dict()``. A graph held by an object is left out: it is shown with ``serialize()``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

import pyoxigraph as ox

from starlayer.graph.config import DEFAULT_PREFIXES
from starlayer.graph.qnames import JsonTerms, iris_option

_OMIT = object()


def _is_graph(value: Any) -> bool:
    return hasattr(value, "serialize") and hasattr(value, "triples") and not isinstance(value, (str, bytes))


def plain(value: Any, terms: JsonTerms) -> Any:
    """``value`` as plain Python values: terms by ``terms``, a dataclass or named tuple as a dict of its public fields, a collection as a list (a set sorted), a graph as ``_OMIT``."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (ox.NamedNode, ox.BlankNode, ox.Literal, ox.Triple)):
        return terms(value)
    if isinstance(value, Enum):
        return plain(value.value, terms)
    if _is_graph(value):
        return _OMIT
    show = getattr(value, "_show", None)
    if callable(show):
        return show(terms)
    if callable(getattr(value, "to_dict", None)) and not getattr(type(value), "_showable", False) and not isinstance(value, type):
        return value.to_dict()  # an object with its own to_dict (a form's data, a report result)
    if is_dataclass(value) and not isinstance(value, type):
        return _record(((f.name, getattr(value, f.name)) for f in fields(value) if not f.name.startswith("_")), terms)
    if isinstance(value, tuple) and hasattr(value, "_fields"):
        return _record(zip(value._fields, value, strict=True), terms)
    if isinstance(value, Mapping):
        return {str(plain(k, terms)): v for k, v in ((k, plain(v, terms)) for k, v in value.items()) if v is not _OMIT}
    if isinstance(value, (set, frozenset)):
        return sorted((plain(v, terms) for v in value), key=lambda v: json.dumps(v, sort_keys=True, default=str))
    if isinstance(value, (list, tuple)):
        return [v for v in (plain(v, terms) for v in value) if v is not _OMIT]
    return str(value)


def _record(items: Any, terms: JsonTerms) -> dict[str, Any]:
    out = {name: plain(v, terms) for name, v in items}
    return {name: v for name, v in out.items() if v is not _OMIT}


def show_dict(obj: Any, iris: str, prefix_map: bool, typed: bool, base: Mapping[str, str] | None = None, blanks: Any = None) -> dict[str, Any]:
    """``obj`` as plain Python values, with the prefix map added when ``prefix_map`` is ``True``; ``blanks`` is the ``BlankLabels`` of the graph the object was read from."""
    full, with_map = iris_option(iris, prefix_map)
    terms = JsonTerms(DEFAULT_PREFIXES if base is None else base, typed, full, blanks)
    out = plain(obj, terms)
    return {"prefixes": terms.mapping(), **out} if with_map else out


class Showable:
    """Gives an object ``to_dict()`` and ``to_json()``: the public fields of a dataclass (or what ``_show(terms)`` returns), with the default prefixes unless ``_show_prefixes()`` says otherwise and fresh blank-node labels unless ``_show_blanks()`` gives the graph's."""

    def _show_prefixes(self) -> Mapping[str, str] | None:
        return None

    def _show_blanks(self) -> Any:
        return None

    def to_dict(self) -> dict[str, Any]:
        """The whole object as plain Python values, with whole IRIs and each literal as a dict with its datatype or language. ``to_json(typed=True, iris="full")`` writes the same."""
        return show_dict(self, "full", False, True, self._show_prefixes(), self._show_blanks())

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The object as JSON text for reading: IRIs abbreviated with the prefixes in use, literals as text. ``prefix_map=True`` adds the prefix map; ``typed=True`` with ``iris="full"`` writes what ``to_dict`` returns."""
        return json.dumps(show_dict(self, iris, prefix_map, typed, self._show_prefixes(), self._show_blanks()), indent=indent, ensure_ascii=False)


def table_text(header: list[str], body: list[list[str]]) -> str:
    """Aligned text: the ``header``, a rule and the ``body`` lines, the columns as wide as their widest cell (a line break in a cell is shown as ``\\n``)."""
    body = [[cell.replace("\n", "\\n") for cell in row] for row in body]
    widths = [max(len(cell) for cell in column) for column in zip(header, *body, strict=False)]
    lines = [header, ["-" * w for w in widths], *body]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(row, widths, strict=True)).rstrip() for row in lines)


def csv_text(header: list[str], body: list[list[str]]) -> str:
    """The ``header`` and the ``body`` as CSV text: one line for each row, a cell holding a comma, a quote or a line break quoted, every line ended by a line break."""
    import csv
    import io

    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(body)
    return out.getvalue()


def tabular_full(iris: str, what: str = "a table") -> bool:
    """Whether ``iris`` asks for whole IRIs in a table or CSV (``"full"``); a table or CSV has no place for the prefix map, so they take no ``prefix_map``."""
    return iris_option(iris)[0]


def showable(cls: Any) -> Any:
    """Class decorator for a class that cannot take ``Showable`` as a base (a ``NamedTuple``): it gets the same ``to_dict()`` and ``to_json()``."""
    cls._showable = True
    if "_show_prefixes" not in cls.__dict__:
        cls._show_prefixes = Showable._show_prefixes
    if "_show_blanks" not in cls.__dict__:
        cls._show_blanks = Showable._show_blanks
    cls.to_dict = Showable.to_dict
    cls.to_json = Showable.to_json
    return cls
