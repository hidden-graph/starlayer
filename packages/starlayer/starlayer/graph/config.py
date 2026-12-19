"""Global settings of the Oxigraph-backed graph wrapper.

``DEFAULT_PREFIX_SET`` is a ``StarPrefixSet`` that is empty: the library ships no prefixes. An application binds the ones it wants in place
(``DEFAULT_PREFIX_SET.bind(...)``, ``.unbind(...)``, ``.clear()``); the object is never rebound, so ``from starlayer.graph import DEFAULT_PREFIX_SET``
stays valid. It is read to RESOLVE the prefixes of text being read (SPARQL, SRL, Turtle and TriG), as the last place looked after the
text's own declarations and the object's own prefixes, and it is the fallback of the writers (``serialize``, ``to_json``, ``to_table``, ``to_csv``): a default is
used for a name the object does not bind, an own prefix wins, and a default is declared in Turtle and TriG only when the output uses it. It is never bound onto a
graph or a query, and the naming methods of a ``StarPrefixSet`` and of ``StarGraph`` (``qname``, ``qname_term``, ``compute_qname``, ``expand_curie``) use it too; ``used_prefixes`` lists what ``serialize()`` would declare, defaults included.
"""

from __future__ import annotations

from starlayer.graph.prefixes import StarPrefixSet

DEFAULT_PREFIX_SET: StarPrefixSet = StarPrefixSet()
