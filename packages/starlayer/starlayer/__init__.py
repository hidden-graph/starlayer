"""starlayer - the full StarLayer RDF 1.2 stack in one import.

**Deliberately minimal top-level surface.** This top level exists only to pick which subpackage you want:
`StarGraph`/`StarDataset` from `starlayer.graph` (Oxigraph-backed graphs and datasets over pyoxigraph terms),
`StarShaclProcessor` from `starlayer.shacl`, `StarQuery` from `starlayer.sparql`. Every name here is the exact same object as its
source subpackage's own export; nothing is redefined, wrapped, or copied.

For anything not re-exported here, import from the owning subpackage directly (e.g. ``starlayer.graph.TripleTerm``,
``starlayer.sparql.StarRuleSet``, ``starlayer.shacl.apply_shacl_rules``).
"""

#: debugging switch: when True each basic method records ``obj.last_operation`` (see ``starlayer.last_operation``); read at each call, so assigning it works
RECORD_LAST_OPERATION = False

from .graph import StarDataset, StarGraph, StarPrefixSet
from .help import has_help as _has_help
from .help import help_index
from .shacl import StarShaclProcessor
from .sparql import StarQuery


def __getattr__(name: str):
    """``StarShaclSchema``, the old name of ``StarShaclProcessor``: the same class, with a DeprecationWarning."""
    if name == "StarShaclSchema":
        import warnings

        warnings.warn(
            "StarShaclSchema is renamed StarShaclProcessor; the old name will be removed",
            DeprecationWarning,
            stacklevel=2,
        )
        return StarShaclProcessor
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# errors.py imports only the standard library (a test holds it to that), so the error classes get help() here
from . import errors as _errors  # noqa: E402

for _cls in (_errors.ShapeError, _errors.ExecutionError, _errors.FormatError, _errors.EndpointError):
    _has_help(groups=("Kinds", "Settings", "As data"))(_cls)

__all__ = [
    "RECORD_LAST_OPERATION",
    "StarDataset",
    "StarGraph",
    "StarPrefixSet",
    "help_index",
    "StarQuery",
    "StarShaclProcessor",
]
