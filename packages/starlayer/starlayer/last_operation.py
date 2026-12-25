"""``last_operation``: what the last basic method did, recorded for debugging (decided 2026-12-24).

Set ``starlayer.RECORD_LAST_OPERATION = True`` and each basic method (``query``, ``update``, ``apply_srl_rules``, ``apply_shacl_rules``, ``validate``,
``evaluate``) and ``infer`` of a graph or dataset or of a configuration (``StarQuery``, ``StarRuleSet``, ``StarShaclProcessor``) records on the CALLING
object, as ``obj.last_operation``: ``g.query(sq)`` records on ``g`` and ``sq.query(g)`` on ``sq``. A later call replaces it. With the switch off
(the default) ``last_operation`` is ``None`` and a call costs one read of the flag. The record holds references and builds its description only when
``to_dict()`` or ``to_json()`` is asked; it is attached to no result, and nothing is locked, so under threads it is the last call that finished writing it.
"""

from __future__ import annotations

import contextvars
import json
from typing import Any

import starlayer as _package


_quiet: contextvars.ContextVar[bool] = contextvars.ContextVar("starlayer_last_operation_quiet", default=False)


def hand_over(method: Any, *args: Any, **kwargs: Any) -> Any:
    """Call ``method`` (the other side's basic method: a graph handing over to a configuration, or the reverse) so that it records nothing: the calling object
    already did. With the switch off it is a plain call."""
    if not enabled():
        return method(*args, **kwargs)
    token = _quiet.set(True)
    try:
        return method(*args, **kwargs)
    finally:
        _quiet.reset(token)


def enabled() -> bool:
    """Whether the switch ``starlayer.RECORD_LAST_OPERATION`` is on (read at each call)."""
    return bool(_package.RECORD_LAST_OPERATION)


def record(caller: Any, method: str, target: Any) -> None:
    """Record on ``caller`` that ``method`` was called with ``target`` (a graph, a configuration, SPARQL or SRL text, an entailment, or ``None``)."""
    if _quiet.get():
        return
    object.__setattr__(caller, "last_operation", LastOperation(caller, method, target))


def _describe(obj: Any) -> Any:
    if obj is None:
        return None
    if isinstance(obj, str):
        return {"type": "text", "text": obj}
    to_dict = getattr(obj, "to_dict", None)
    return to_dict() if callable(to_dict) else {"type": type(obj).__name__}


def _settings(obj: Any) -> dict[str, Any] | None:
    """The entailment and imports settings an object brings to a call: a graph's held ones, a configuration's own."""
    if obj is None or isinstance(obj, str):
        return None
    from starlayer.graph.entailment import star_entailment

    out: dict[str, Any] = {}
    if isinstance(obj, star_entailment.StarEntailment):
        return {"entailment": obj.to_dict()}
    entailment = getattr(obj, "entailment", None)
    out["entailment"] = star_entailment.resolve(entailment).to_dict() if not callable(entailment) else None
    follow = getattr(obj, "follow_imports", None)
    if follow is not None:
        out["follow_imports"] = follow
    loader = getattr(obj, "imports_loader", None)
    out["imports_loader"] = None if loader is None else getattr(loader, "__qualname__", type(loader).__name__)
    return out


class LastOperation:
    """What one basic method did, built from references and described only when asked: ``method`` (the method's name), ``to_dict()`` and ``to_json()``."""

    __slots__ = ("method", "_caller", "_target")

    def __init__(self, caller: Any, method: str, target: Any) -> None:
        self.method = method
        self._caller = caller
        self._target = target

    def to_dict(self) -> dict[str, Any]:
        """``method``, the calling ``object`` as its own ``to_dict()`` describes it, the ``target`` (the graph's description when a configuration called, the
        configuration's ``to_dict()`` when a graph called, text as ``{"type": "text", ...}``) and the ``settings`` in effect: the entailment and imports settings of
        the caller and of the target (a graph's held ones, a configuration's own)."""
        return {
            "method": self.method,
            "object": _describe(self._caller),
            "target": _describe(self._target),
            "settings": {"object": _settings(self._caller), "target": _settings(self._target)},
        }

    def to_json(self, indent: int | None = 2) -> str:
        """``to_dict()`` as JSON text."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False, default=str)

    def __repr__(self) -> str:
        return f"LastOperation({self.method!r})"
