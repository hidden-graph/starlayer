"""The reading half of ``to_dict()`` / ``to_json()``: what ``from_dict`` and ``from_json`` of the configuration objects share.

``from_dict(data, **objects)`` makes the object that ``to_dict()`` described. A setting that is plain data is read from ``data``; one that is not (a graph, a loader that is
not a plain ``StarLoader``, a function, a callable) is shown by ``to_dict()`` only as a description or a name, so it is never guessed: the caller gives it back as a keyword
argument named as the setting (a name in the class's ``SETTINGS``), and a dict that says the setting was set with no object given is a ``FormatError`` of kind ``"settings"``
that names the setting and the keyword. An unknown key in ``data`` is the same error; a value of the wrong type is the constructor's ``TypeError``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import pyoxigraph as ox

from starlayer.errors import FormatError
from starlayer.graph.qnames import JsonTerms


def settings_terms(terms: Any) -> JsonTerms:
    """The terms a settings description writes with: whole IRIs and typed literals in ``to_json()`` as in ``to_dict()``, so ``from_json`` reads what ``to_json`` writes."""
    return JsonTerms(None, typed=True, full=True, blanks=getattr(terms, "blanks", None))


def error(cls: type, message: str, setting: str | None = None) -> FormatError:
    return FormatError(f"{cls.__name__}.from_dict: {message}", kind="settings", context=setting)


def mapping(cls: type, data: Any) -> Mapping[str, Any]:
    """``data`` as a mapping (``TypeError`` for any other type)."""
    if not isinstance(data, Mapping):
        raise TypeError(f"{cls.__name__}.from_dict takes the dict that to_dict() returns, not {type(data).__name__}")
    return data


def keys(cls: type, data: Mapping[str, Any], allowed: Any) -> None:
    """``FormatError`` for a key of ``data`` that is not among ``allowed``."""
    unknown = [k for k in data if k not in allowed]
    if unknown:
        raise error(cls, f"unknown key {unknown[0]!r}; the keys are {list(allowed)!r}", str(unknown[0]))


def keywords(cls: type, objects: Mapping[str, Any]) -> None:
    """``TypeError`` for a keyword that is not the name of a setting of ``cls``."""
    unknown = sorted(set(objects) - set(cls.SETTINGS))  # type: ignore[attr-defined]
    if unknown:
        raise TypeError(f"{cls.__name__}.from_dict has no setting {unknown[0]!r}; the settings are {list(cls.SETTINGS)!r}")  # type: ignore[attr-defined]


def needs_object(cls: type, name: str, what: str, keyword: str | None = None) -> FormatError:
    """The error for a setting the dict says was set (``what``) that only the caller can supply."""
    keyword = keyword or name
    return error(cls, f"the dict says {name} was set ({what}), which a dict cannot hold; pass the object as the keyword {keyword}=", name)


def parse_json(cls: type, text: Any) -> Any:
    """The value of JSON ``text`` (``TypeError`` for another type, ``FormatError`` kind ``"settings"`` for text that is not JSON)."""
    if not isinstance(text, (str, bytes, bytearray)):
        raise TypeError(f"{cls.__name__}.from_json takes the text that to_json() returns, not {type(text).__name__}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise FormatError(f"{cls.__name__}.from_json: the text is not JSON: {exc.msg}", kind="settings", line=exc.lineno, col=exc.colno, pos=exc.pos) from exc


def term(value: Any) -> Any:
    """The term a settings value stands for: a string is an IRI (``_:label`` a blank node), a dict a literal (``value`` with ``datatype``, or ``language`` and ``direction``)."""
    if isinstance(value, str):
        return ox.BlankNode(value[2:]) if value.startswith("_:") else ox.NamedNode(value)
    if isinstance(value, Mapping):
        text = value["value"]
        if "language" in value:
            direction = {"ltr": ox.BaseDirection.LTR, "rtl": ox.BaseDirection.RTL}.get(value.get("direction")) if value.get("direction") else None
            return ox.Literal(text, language=value["language"], direction=direction)
        if "datatype" in value:
            return ox.Literal(text, datatype=ox.NamedNode(value["datatype"]))
        return ox.Literal(text)
    return value


def iris(value: Any) -> Any:
    """A list of IRI strings as IRIs (anything else as it is)."""
    if isinstance(value, str):
        return ox.NamedNode(value)
    if isinstance(value, (list, tuple)):
        return [ox.NamedNode(v) if isinstance(v, str) else v for v in value]
    return value
