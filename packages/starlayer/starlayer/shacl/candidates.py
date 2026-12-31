"""``Candidates``: the answer of ``candidate_values()``, the values a property shape allows for its path.

How the shape's constraints give the values (``sh:in``, ``sh:hasValue``, ``sh:class``, ``sh:rootClass``, ``sh:or``, ``sh:and``) and
which ones only filter is explained in ``starlayer.shacl.engine.candidates``.
"""

from __future__ import annotations

from starlayer.help import has_help

from dataclasses import dataclass
from typing import Any

from starlayer.graph.show import showable


@has_help
@showable
@dataclass(frozen=True)
class Candidates:
    """What a property shape allows as values.

    ``kind`` is ``"list"`` (a closed list: ``sh:in`` or ``sh:hasValue``), ``"instances"`` (the nodes of ``sh:class`` or ``sh:rootClass``)
    or ``"open"`` (nothing to list: a datatype or node kind only). ``values`` are the terms in a stable order (IRIs by text, then
    blank nodes, then literals by lexical form and datatype), empty for ``"open"``. ``closed`` is True when only a member of ``values``
    is allowed. ``entry`` is what can be typed when it is not closed: the ``sh:datatype`` IRIs, else the ``sh:nodeKind`` IRIs.

    ``checked`` is True when each value has been tried on a node: the one rule of every entry point (``candidate_values()`` with a ``focus``, a field of a loaded
    form, a search once a node is loaded), so none would produce a validation result there. False means the values come from the property shape's own constraints alone: no node
    (a call without ``focus``, a form not loaded yet) or a path that cannot be written."""

    kind: str
    values: tuple[Any, ...]
    closed: bool
    entry: tuple[Any, ...]
    checked: bool = False
