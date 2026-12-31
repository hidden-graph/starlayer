"""The public namespace for SHACL 1.2 Profiling - `from starlayer.shacl
import profiling` then `profiling.DECLARED_CONFORMANCE_PROFILES` (the constant is `starlayer.shacl.DECLARED_CONFORMANCE_PROFILES`).

A thin re-export of `profiling.py`'s own two functions - the real SHACL 1.2
Profiling spec (https://www.w3.org/TR/shacl12-profiling/) implementation.
The constant and the `CONFORMANCE` namespace are importable from `starlayer.shacl` itself, so an
application imports everything from one place; `profiling` stays as the dedicated submodule for this spec document, as
`starlayer.sparql.srl`/`sqe` are for theirs.
"""

from __future__ import annotations

from starlayer.shacl.profiling.profiles import (
    declared_conformance_profiles,
)

__all__ = [
    "declared_conformance_profiles",
]
