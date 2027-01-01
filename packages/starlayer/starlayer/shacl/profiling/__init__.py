"""The SHACL 1.2 Profiling submodule (https://www.w3.org/TR/shacl12-profiling/).

It has no public names of its own: StarLayer's declared conformance is the graph from `starontology.get_conformance_profiles()` (its
`dcterms:conformsTo` triples), the `CONFORMANCE` namespace is importable from `starlayer.shacl`, and the conformance claims of a validation
are made by `StarShacl` with `provenance=True`.
"""

from __future__ import annotations

__all__: list[str] = []
