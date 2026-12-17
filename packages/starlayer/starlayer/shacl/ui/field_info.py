"""What a property shape says about its own field, read the same way by ``select_widgets`` and ``build_form``: the ``sh:name`` literals, the order
(``sh:order``, else the global ``shui:defaultOrder``) and the sort key of a field."""

from __future__ import annotations

from typing import Any

from starlayer.graph.namespaces import SHUI
from starlayer.shacl.engine.candidates import ordered
from starlayer.shacl.engine.terms import SH, Literal, n3, text


def term_key(term: Any) -> tuple[str, str]:
    return (text(term), n3(term))


def number_of(term: Any) -> float | None:
    try:
        return float(term.value)
    except (AttributeError, ValueError):
        return None


def first_number(graph: Any, node: Any, predicate: Any) -> float | None:
    for value in sorted(graph.objects(node, predicate), key=term_key):
        number = number_of(value) if isinstance(value, Literal) else None
        if number is not None:
            return number
    return None


def default_order(shapes: Any) -> float | None:
    """The ``shui:defaultOrder`` of the global configuration: the first numeric one, nodes in IRI text order (SHACL UI: the effective order)."""
    for _node, value in sorted(shapes.subject_objects(SHUI.defaultOrder), key=lambda pair: (term_key(pair[0]), term_key(pair[1]))):
        number = number_of(value) if isinstance(value, Literal) else None
        if number is not None:
            return number
    return None


def names_of(shapes: Any, prop: Any) -> tuple:
    """The ``sh:name`` literals of ``prop``, in the order the library gives literals, so the application picks the language."""
    return ordered([o for o in shapes.objects(prop, SH.name) if isinstance(o, Literal)])


def order_of(shapes: Any, prop: Any, default: float | None) -> float | None:
    number = first_number(shapes, prop, SH.order)
    return default if number is None else number


def path_key(shapes: Any, prop: Any) -> str | None:
    """The key of ``prop``'s path: its canonical text (Turtle with full IRIs, ``( <http://example.org/address> <http://example.org/city> )``), equal for equal
    paths however their blank nodes are labelled. ``None`` for a shape with no ``sh:path``; the node's N-Triples text for a path that cannot be read."""
    node = path_of(shapes, prop)
    if node is None:
        return None
    from starlayer.shacl.engine.paths import canonical_path_text, parse_path

    try:
        return canonical_path_text(parse_path(shapes, node))
    except Exception:  # noqa: BLE001  (a malformed path is the shapes graph's problem, not a reason to fail here)
        return n3(node)


def prefixed_path(shapes: Any, node: Any, data: Any | None = None) -> str:
    """The path ``node`` (a ``sh:path`` term) as the shapes graph writes it in Turtle, with the prefixes of that graph, then those of the data graph
    for a namespace the shapes graph has no prefix for: ``ex:email``, ``( ex:address ex:city )``, ``[ sh:inversePath ex:knows ]``. An IRI neither graph has
    a prefix for stays ``<iri>``."""
    from starlayer.shacl.engine.paths import parse_path, path_turtle
    from starlayer.shacl.engine.text import Words

    words = Words(data if data is not None else shapes, shapes)
    try:
        return path_turtle(parse_path(shapes, node), words.shape)
    except Exception:  # noqa: BLE001  (a rendering is never worth failing for)
        return words.shape(node)


def path_forms(shapes: Any, node: Any, data: Any | None = None) -> set[str]:
    """Every text that names the path ``node``: the canonical key, the prefixed Turtle of :func:`prefixed_path` (with the prefixes of ``shapes`` alone,
    and with those of ``data`` as well), and the two SPARQL writings (full IRIs, prefixed), which a caller may give in place of Turtle."""
    from starlayer.shacl.engine.paths import (
        canonical_path_text,
        canonical_sparql_path_text,
        parse_path,
        path_text,
    )
    from starlayer.shacl.engine.text import Words

    try:
        path = parse_path(shapes, node)
    except Exception:  # noqa: BLE001
        return {n3(node)}
    words = Words(shapes, shapes)
    found = {canonical_path_text(path), prefixed_path(shapes, node), canonical_sparql_path_text(path), path_text(path, words.shape)}
    if data is not None:
        found |= {prefixed_path(shapes, node, data), path_text(path, Words(data, shapes).shape)}
    return found


def path_from_text(shapes: Any, given: str) -> str | None:
    """The canonical key of the path ``given`` writes in Turtle (with the prefixes of ``shapes``), or ``None`` when it is not a Turtle path."""
    from starlayer.graph import StarGraph
    from starlayer.shacl.engine.paths import canonical_path_text, parse_path

    prefixes = "".join(f"@prefix {prefix}: <{namespace}> .\n" for prefix, namespace in shapes.namespaces() if prefix)
    holder = StarGraph()
    try:
        holder.parse(data=f"{prefixes}@prefix sh: <http://www.w3.org/ns/shacl#> .\n[] sh:path {given} .", format="turtle")
        node = next(iter(holder.objects(None, SH.path)))
        return canonical_path_text(parse_path(holder, node))
    except Exception:  # noqa: BLE001  (text that is not a path is not an error here)
        return None


def path_of(shapes: Any, prop: Any) -> Any | None:
    """The ``sh:path`` term of ``prop`` (a blank node for a complex path)."""
    return next(iter(sorted(shapes.objects(prop, SH.path), key=term_key)), None)


def path_sort_key(path: Any) -> tuple:
    """A path sorts by its canonical text (a string, as :func:`path_key` gives it); a term, for a shape with no path, by its text."""
    if path is None:
        return ("", "")
    return (path, "") if isinstance(path, str) else term_key(path)


def sort_key(order: float | None, names: tuple, path: Any, prop: Any) -> tuple:
    """``sh:order`` first (none last), then the first name, then the path (its canonical text) and the property shape."""
    name = text(names[0]) if names else ""
    return (order is None, order or 0.0, name.casefold(), name, path_sort_key(path), term_key(prop))
