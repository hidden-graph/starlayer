"""Empty named graphs in a TriG document.

Oxigraph's parser yields quads, so a block with no triple (``GRAPH <g> {}``, ``<g> {}``, ``ex:g {}``) leaves no trace in what it
returns. :func:`empty_graph_names` finds the IRI-named ones in the text, so ``StarLayerDataset.parse`` can create the graphs. A graph
named by a blank node (``_:b {}``, ``[] {}``) is not reported (starlayer #219).
"""

from __future__ import annotations

import re
from urllib.parse import urljoin

_TOKEN = re.compile(
    r"""(?P<ws>\s+|\#[^\n]*)
    |(?P<iri><[^<>\s]*>)
    |(?P<str>\"\"\"(?:[^"\\]|\\.|"(?!""))*\"\"\"|'''(?:[^'\\]|\\.|'(?!''))*'''|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')
    |(?P<open>\{(?!\|))
    |(?P<close>\})
    |(?P<directive>@prefix|@base|(?i:PREFIX|BASE)(?=\s))
    |(?P<word>[^\s{}<>"'\#]+)
    """,
    re.VERBOSE,
)
_UNESCAPE = re.compile(r"\\u([0-9A-Fa-f]{4})|\\U([0-9A-Fa-f]{8})")


def _iri(text: str, base: str | None) -> str:
    value = _UNESCAPE.sub(lambda m: chr(int(m.group(1) or m.group(2), 16)), text[1:-1])
    return urljoin(base, value) if base and not re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", value) else value


def empty_graph_names(text: str, base: str | None = None) -> list[str]:
    """The IRIs of the graph blocks of ``text`` (a TriG document) that hold nothing, in order of appearance."""
    if not re.search(r"\{\s*(?:#|\})", text):
        return []
    prefixes: dict[str, str] = {}
    out: list[str] = []
    sig: list[tuple[str, str]] = []  # the last significant tokens (kind, text)
    pos = 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if m is None:
            pos += 1
            continue
        pos = m.end()
        kind = m.lastgroup
        if kind == "ws":
            continue
        tok = m.group()
        if kind == "directive":  # @prefix p: <ns> .  /  PREFIX p: <ns>  /  @base <iri> .  /  BASE <iri>
            rest = []
            for _ in range(2 if tok.lower().lstrip("@") == "prefix" else 1):
                while (n := _TOKEN.match(text, pos)) and n.lastgroup == "ws":
                    pos = n.end()
                n = _TOKEN.match(text, pos)
                if n is None:
                    break
                rest.append(n.group())
                pos = n.end()
            if tok.lower().lstrip("@") == "prefix" and len(rest) == 2 and rest[0].endswith(":") and rest[1].startswith("<"):
                prefixes[rest[0][:-1]] = _iri(rest[1], base)
            elif tok.lower().lstrip("@") == "base" and rest and rest[0].startswith("<"):
                base = _iri(rest[0], base)
            sig = []
            continue
        if kind == "open":  # the graph name in front, or None (the default graph, a blank node, an unknown prefix)
            label = sig[-1] if sig else None
            name = None
            if label and label[0] == "iri":
                name = _iri(label[1], base)
            elif label and label[0] == "word" and ":" in label[1] and not label[1].startswith("_:"):
                prefix, _, local = label[1].partition(":")
                name = prefixes[prefix] + re.sub(r"\\(.)", r"\1", local) if prefix in prefixes else None
            sig = [("open", name)]
            continue
        if kind == "close":
            if sig and sig[-1][0] == "open" and sig[-1][1]:
                out.append(sig[-1][1])
            sig = []
            continue
        sig = [*sig, (kind, tok)][-3:]
    return out
