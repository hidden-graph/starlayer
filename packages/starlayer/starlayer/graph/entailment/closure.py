"""The options every call that applies an entailment regime takes, checked in one place, and the closed view they ask for.

``query()``, ``infer()`` and the SHACL processor word some errors differently, so :func:`normalise` takes ``caller`` to give each its
own text. ``query()``, ``StarQuery``, the SHACL engine and ``StarRuleSet`` take the closed read-only view through :func:`closed_view`; ``infer()``
checks its options with :func:`normalise` but returns a new graph, so it does not use the kept copy. Private to the package: the public signatures stay plain keywords.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pyoxigraph as ox

from starlayer.graph.entailment import (
    OWL_DIRECT_REGIME,
    regime_name,
    unsupported_regimes,
)

#: the values of ``cache``: rebuild the kept copy after a write (``"auto"``), use whatever is kept (``"no-refresh"``), keep none (``"drop"``)
CACHE_MODES = ("auto", "no-refresh", "drop")
#: the callers whose wording of an error :func:`normalise` reproduces
CALLERS = ("query", "infer", "shacl")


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
    caller: str = "query",
) -> EntailmentOptions:
    """Check the options and return them as :class:`EntailmentOptions`, raising what ``caller`` raises today for the same input.

    ``caller`` picks the rules and wording of the three that differ: ``"query"`` takes one regime (or ``None``) and ``timeout=None`` as unset,
    ``"infer"`` takes a regime or an iterable (no combining OWL-Direct, at least one), ``"shacl"`` takes
    ``None`` or an iterable and checks nothing when there is no regime. ``timeout=None`` is unset for every caller (OWL-Direct then runs for
    ``infer.DEFAULT_TIMEOUT``). The ``cache`` message is the one text that is new: it names the options that replace ``recompute``."""
    from starlayer.graph.entailment import infer as ent

    if caller not in CALLERS:
        raise ValueError(f"caller must be one of {list(CALLERS)}, got {caller!r}")
    if caller == "query":
        regimes = frozenset() if entailment is None else frozenset({regime_name(entailment)})
    elif caller == "infer":
        if isinstance(entailment, (str, ox.NamedNode)):
            regimes = frozenset({regime_name(entailment)})
        else:
            regimes = frozenset(regime_name(e) for e in ent._regime_items(entailment))
            if not regimes:
                raise ValueError("entailment must name at least one entailment regime IRI.")
    else:
        if entailment is None:
            regimes = frozenset()
        else:
            items = [entailment] if isinstance(entailment, str) or not hasattr(entailment, "__iter__") else entailment
            regimes = frozenset(regime_name(item) for item in items)
    error = unsupported_regimes(regimes)
    if error is not None:
        raise error
    direct = OWL_DIRECT_REGIME in regimes
    if caller == "infer" and direct and len(regimes) > 1:
        raise ValueError(
            f"Unsupported entailment regime combination {sorted(regimes)!r}: OWL-Direct cannot be combined with another regime in infer() (the SHACL engine combines them)."
        )
    if caller == "query":
        _check_engine_timeout(caller, regimes, direct, entailment, engine, timeout)
        if cache not in CACHE_MODES:
            raise ValueError(_cache_message(cache))
    else:
        if cache not in CACHE_MODES:
            raise ValueError(_cache_message(cache))
        if regimes:
            _check_engine_timeout("shacl", regimes, direct, entailment, engine, timeout)
    return EntailmentOptions(regimes, ont_graph, engine, timeout, cache, imports_loader, ignore_imports)


def _cache_message(cache: Any) -> str:
    return f"cache must be one of {sorted(CACHE_MODES)}, got {cache!r}"


def _check_engine_timeout(caller: str, regimes: frozenset[str], direct: bool, entailment: Any, engine: Any, timeout: Any) -> None:
    if caller == "shacl":
        if direct:
            if engine not in ("hermit", "rustdl"):
                raise ValueError(f"Unsupported engine {engine!r}; expected one of ['hermit', 'rustdl']")
            return
        got = sorted(regimes)
        if engine != "hermit":
            raise ValueError(f"engine={engine!r} is only meaningful for the OWL-Direct entailment regime (got {got!r}) - omit engine= otherwise.")
        if timeout is not None:
            raise ValueError(f"timeout={timeout!r} is only meaningful for the OWL-Direct entailment regime (got {got!r}) - omit timeout= otherwise.")
        return
    if not direct:
        if engine != "hermit":
            raise ValueError(f"engine={engine!r} is only meaningful for entailment=ENTAILMENT['OWL-Direct'] (got entailment={entailment!r}) - omit engine= otherwise.")
        if timeout is not None:
            raise ValueError(f"timeout={timeout!r} is only meaningful for entailment=ENTAILMENT['OWL-Direct'] (got entailment={entailment!r}) - omit timeout= otherwise.")
    elif engine not in ("hermit", "rustdl"):
        raise ValueError(f"Unsupported engine {engine!r}; expected one of ['hermit', 'rustdl']")


def closed_view(graph: Any, options: EntailmentOptions, *, _report_inconsistent: bool = False) -> Any:
    """``graph`` itself when ``options`` name no regime, else the read-only closed copy of its store (``cache.entailed_store_view``: the kept
    copy shared by SPARQL and SHACL, the ontology graph and ``cache`` handled there). ``_report_inconsistent`` is the private SHACL switch."""
    if not options.entailment:
        return graph
    from starlayer.graph.entailment import cache as kept

    return kept.entailed_store_view(
        graph,
        options.entailment,
        engine=options.engine,
        timeout=options.timeout,
        ont_graph=options.ont_graph,
        cache=options.cache,
        _report_inconsistent=_report_inconsistent,
    )


def ontology_for(ont_graph: Any, imported: Any) -> Any:
    """What the reasoner reads besides the data: the triples the imports loaded, with ``ont_graph``'s own when there are both. ``ont_graph``
    itself when there is nothing imported (a graph is kept as one, so ``cache="auto"`` sees a change to it); ``None`` when there is neither."""
    from starlayer.graph.entailment import infer as ent

    if ont_graph is None:
        return list(imported) if imported else None
    if imported:
        return list(imported) + ent._ontology_triples(ont_graph)
    return ont_graph
