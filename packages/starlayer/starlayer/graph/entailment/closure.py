"""The options every call that applies an entailment regime takes, checked in one place.

Since stage 3 of the star-entailment design every caller (``query()``, ``infer()``, ``StarQuery``, SHACL and ``StarRuleSet``) takes a
``StarEntailment``, which checks its own settings with :func:`normalise` (the ``"shacl"`` rules) and keeps the closed copy itself
(``star_entailment.py``); ``closed_view`` is gone. What is left here, ``EntailmentOptions`` with :func:`normalise`, and the store-level cache of
``cache.py`` (``entailed_store_view``, ``StoreVersion.entailed``) that only a test still uses, go in stage 4. Private to the package.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from starlayer.graph.entailment import (
    OWL_DIRECT_REGIME,
    regime_name,
    unsupported_regimes,
)

#: the values of ``cache``: rebuild the kept copy after a write (``"auto"``), use whatever is kept (``"no-refresh"``), keep none (``"drop"``)
CACHE_MODES = ("auto", "no-refresh", "drop")
#: the callers whose wording of an error :func:`normalise` reproduces
CALLERS = ("shacl",)


@dataclass(frozen=True)
class EntailmentOptions:
    """The seven standard entailment options after checking: ``entailment`` is the set of regime IRIs (empty for none)."""

    entailment: frozenset[str] = frozenset()
    ont_graph: Any = None
    engine: str = "hermit"
    timeout: Any = None
    cache: str = "auto"
    imports_loader: Callable | None = None
    ignore_imports: bool | None = None


def normalise(
    entailment: Any = None,
    *,
    ont_graph: Any = None,
    engine: str = "hermit",
    timeout: Any = None,
    cache: str = "auto",
    imports_loader: Callable | None = None,
    ignore_imports: bool | None = None,
    caller: str = "shacl",
) -> EntailmentOptions:
    """Check the options and return them as :class:`EntailmentOptions`.

    ``entailment`` is ``None`` or a regime or an iterable of regimes; with no regime nothing else is checked. ``timeout=None`` is unset (OWL-Direct
    then runs for ``infer.DEFAULT_TIMEOUT``). ``caller`` is kept for the two remaining callers' sake and only ``"shacl"`` is known: the ``"query"`` and
    ``"infer"`` wordings went with the keywords of ``query()`` and ``infer()``, whose settings the ``StarEntailment`` object checks with these rules."""
    if caller not in CALLERS:
        raise ValueError(f"caller must be one of {list(CALLERS)}, got {caller!r}")
    if entailment is None:
        regimes = frozenset()
    else:
        items = [entailment] if isinstance(entailment, str) or not hasattr(entailment, "__iter__") else entailment
        regimes = frozenset(regime_name(item) for item in items)
    error = unsupported_regimes(regimes)
    if error is not None:
        raise error
    direct = OWL_DIRECT_REGIME in regimes
    if cache not in CACHE_MODES:
        raise ValueError(_cache_message(cache))
    if regimes:
        _check_engine_timeout(regimes, direct, engine, timeout)
    return EntailmentOptions(regimes, ont_graph, engine, timeout, cache, imports_loader, ignore_imports)


def _cache_message(cache: Any) -> str:
    return f"cache must be one of {sorted(CACHE_MODES)}, got {cache!r}"


def _check_engine_timeout(regimes: frozenset[str], direct: bool, engine: Any, timeout: Any) -> None:
    if direct:
        if engine not in ("hermit", "rustdl"):
            raise ValueError(f"Unsupported engine {engine!r}; expected one of ['hermit', 'rustdl']")
        return
    got = sorted(regimes)
    if engine != "hermit":
        raise ValueError(f"engine={engine!r} is only meaningful for the OWL-Direct entailment regime (got {got!r}) - omit engine= otherwise.")
    if timeout is not None:
        raise ValueError(f"timeout={timeout!r} is only meaningful for the OWL-Direct entailment regime (got {got!r}) - omit timeout= otherwise.")


def ontology_for(ont_graph: Any, imported: Any) -> Any:
    """What the reasoner reads besides the data: the triples the imports loaded, with ``ont_graph``'s own when there are both. ``ont_graph``
    itself when there is nothing imported (a graph is kept as one, so ``cache="auto"`` sees a change to it); ``None`` when there is neither."""
    from starlayer.graph.entailment import infer as ent

    if ont_graph is None:
        return list(imported) if imported else None
    if imported:
        return list(imported) + ent._ontology_triples(ont_graph)
    return ont_graph
