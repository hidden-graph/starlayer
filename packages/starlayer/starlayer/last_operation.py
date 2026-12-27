"""``last_operation``: what the last basic method did, recorded for debugging (decided 2026-12-24).

Set ``starlayer.RECORD_LAST_OPERATION = True`` and each basic method (``query``, ``update``, ``apply_srl_rules``, ``apply_shacl_rules``, ``validate``)
and ``infer`` of a graph component or a processor component (``StarQuery``, ``StarRuleSet``, ``StarShacl``) records on the CALLING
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


_PROCESSOR_OF = {"query": "StarQuery", "update": "StarQuery", "apply_srl_rules": "StarRuleSet", "apply_shacl_rules": "StarShacl", "validate": "StarShacl"}


def _describe(obj: Any) -> Any:
    if obj is None:
        return None
    to_dict = getattr(obj, "to_dict", None)
    return to_dict() if callable(to_dict) else {"type": type(obj).__name__}


class LastOperation:
    """What one basic method did, built from references and described only when asked: ``method`` (the method's name), ``to_dict()`` and ``to_json()``."""

    __slots__ = ("method", "_caller", "_target")

    def __init__(self, caller: Any, method: str, target: Any) -> None:
        self.method = method
        self._caller = caller
        self._target = target

    def to_dict(self) -> dict[str, Any]:
        """Three keys, the same whichever side was called. ``method`` is the processor component's method (``"StarQuery.query"``; ``"StarGraph.infer"`` for
        ``infer``). ``settings`` is that processor component as its own ``to_dict()`` describes it (its source and every setting; for text, ``{"source": text}`` with the
        defaults; for ``infer``, the entailment it applied). ``target`` is the graph as its own description gives it (its size, its imports settings and the
        entailment it holds). Each carries its own entailment and imports settings, so nothing is said twice."""
        from starlayer.graph.entailment import star_entailment

        caller, other = self._caller, self._target
        graph_first = hasattr(caller, "stored")  # a graph component was called: the other side is the processor component, its source or an entailment
        graph, processor = (caller, other) if graph_first else (other, caller)
        if self.method == "infer":
            name = f"{type(caller).__name__}.infer"
            settings: Any = {"entailment": _describe(other if other is not None else star_entailment.resolve(getattr(caller, "entailment", None)))}
        elif isinstance(processor, str):
            name = f"{_PROCESSOR_OF[self.method]}.{self.method}"
            settings = {"source": processor}
        else:
            name = f"{type(processor).__name__}.{self.method}"
            settings = _describe(processor)
        return {"method": name, "settings": settings, "target": _describe(graph)}

    def to_json(self, indent: int | None = 2) -> str:
        """``to_dict()`` as JSON text."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False, default=str)

    def __repr__(self) -> str:
        return f"LastOperation({self.method!r})"
