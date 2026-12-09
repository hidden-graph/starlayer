"""Label and language resolution of SHACL UI, for the labels of a form (``build_form``).

The draft of 30 November 2026 (Label and Language Resolution) says how an application picks the language-tagged literal to show and how it finds the
label of a field. This module follows it, and where the draft is silent says what StarLayer does:

- **Languages.** An ordered list of language tags: the application's own (``languages=``), else ``shui:languagePreference`` of the ``shui:Configuration`` in the
  shapes graph, with ``"en"`` and then the untagged literal (``""``) added when they are not in it, so a list never has to name English. A tag matches by
  RFC 4647 basic filtering (``en`` matches ``en`` and ``en-US``); ``""`` matches only a literal with no tag. A literal is the first one that matches the
  first language of the list that any literal matches. When none matches, the literal with the smallest tag, so the same language is shown wherever this
  happens.
- **Label properties.** ``shui:labelPreference`` of the configuration, an ordered list of property IRIs (a member that is not an IRI is ignored and noted);
  without it ``sh:name`` for a field, and ``sh:name`` then ``rdfs:label`` for a group or a node shape.
- **A field's label.** Through the label properties in order, the first property that any of the field's property shapes has, in the order of the
  property shapes, and then the language among that shape's values (a later shape with a better language is not searched). If no shape has one, and the
  path is a predicate, the label properties of the predicate in the data graph, then in the shapes graph, then the predicate's local name, split into
  words; a complex path is written from the labels of its steps.
- **A value's label** (Value Node Labels): a literal is its own text; otherwise the values of the path of the ``shui:LabelRole`` property shape of the node
  shape that applies to the value (the ``sh:node`` shapes of its field, and the shapes that target it), in the order of the roles; then the label properties
  (``rdfs:label`` by default) of the value in the data graph, then in the shapes graph; then the local name of an IRI; for a blank node its contents as Turtle writes them (``[ ex:city "London" ]``), or for the node of a nested form the label of its shape in brackets (``(Address)``, set by the form).
"""

from __future__ import annotations

import re
from typing import Any

from starlayer.graph.namespaces import SHUI
from starlayer.shacl.engine.candidates import ordered
from starlayer.shacl.engine.components.core_value import rdf_list
from starlayer.shacl.engine.paths import eval_path, parse_path
from starlayer.shacl.engine.plan import SH, Path
from starlayer.shacl.engine.terms import RDFS, BlankNode, Literal, NamedNode
from starlayer.shacl.engine.text import stringify_node
from starlayer.shacl.ui.field_info import path_of, term_key
from starlayer.shacl.ui.property_roles import LABEL_ROLE, property_shapes_for_role

DEFAULT_LANGUAGES = ("en", "")

_WORDS = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])|(?<=[A-Za-z])(?=[0-9])|[_\-\s]+")


def local_name(iri: Any) -> str:
    """The last part of an IRI, split into words (``firstName`` is ``first name``, ``author1`` is ``author 1``); words that are all capitals stay."""
    text = iri.value.rstrip("/#")
    tail = re.split(r"[#/]", text)[-1] or text
    words = [w for w in _WORDS.split(tail) if w]
    return " ".join(w if w.isupper() and len(w) > 1 else w.lower() for w in words) or tail


def _label_properties(value: Any) -> tuple[Any, ...] | None:
    """The application's label properties: one IRI or an ordered list of them (text or ``NamedNode``); None when not given."""
    if value is None:
        return None
    try:
        members = (value,) if isinstance(value, (str, NamedNode)) else tuple(value)
    except TypeError:
        members = (value,)
    found = tuple(NamedNode(m) if isinstance(m, str) else m for m in members)
    if not all(isinstance(m, NamedNode) for m in found):
        raise ValueError("label_preference must be a property IRI or a list of them, got " + repr(value))
    return found


def _language_list(value: Any) -> tuple[str, ...] | None:
    """The application's languages as lower-case tags: a tag or a list of them; ``""`` is the literal with no tag."""
    if value is None:
        return None
    try:
        members = (value,) if isinstance(value, str) else tuple(value)
    except TypeError:
        members = (value,)
    if not all(isinstance(m, str) for m in members):
        raise ValueError("languages must be a language tag or a list of them, got " + repr(value))
    return tuple(m.lower() for m in members)


class Labels:
    """Language and label resolution over a shapes graph and a data graph (``None``: no data graph)."""

    def __init__(self, shapes: Any, data: Any | None, languages: Any = None, label_preference: Any = None) -> None:
        self.shapes, self.data = shapes, data
        self.notes: list[str] = []
        configured_languages, self.label_properties = self._configuration()
        given_properties = _label_properties(label_preference)
        if given_properties is not None:
            self.label_properties = given_properties  # the call replaces the configuration
        #: ``(property shape, node) -> terms``: the outputs of the ``sh:values`` of a label role property shape at a node, set by the form (a computed label)
        self.compute: Any = None
        given = _language_list(languages)
        chosen = given if given is not None else (configured_languages or ())
        self.languages: tuple[str, ...] = tuple(dict.fromkeys([*chosen, *DEFAULT_LANGUAGES]))
        #: whether any property shape has a ``shui:propertyRole``: without one a value's node shapes need not be looked for
        self.roles_used = any(True for _ in shapes.subject_objects(SHUI.propertyRole))

    # ---- the configuration

    def _configuration(self) -> tuple[tuple[str, ...] | None, tuple[Any, ...] | None]:
        languages = labels = None
        for _node, head in sorted(self.shapes.subject_objects(SHUI.languagePreference), key=lambda pair: (term_key(pair[0]), term_key(pair[1]))):
            members = rdf_list(self.shapes, head) if not isinstance(head, Literal) else None
            if members is not None:
                languages = tuple(m.value.lower() for m in members if isinstance(m, Literal))
                break
        for _node, head in sorted(self.shapes.subject_objects(SHUI.labelPreference), key=lambda pair: (term_key(pair[0]), term_key(pair[1]))):
            members = rdf_list(self.shapes, head) if not isinstance(head, Literal) else None
            if members is not None:
                labels = tuple(m for m in members if isinstance(m, NamedNode))
                if len(labels) != len(members):
                    self.notes.append("a shui:labelPreference member that is not an IRI was ignored")
                break
        return languages, labels

    # ---- language resolution

    def choose(self, literals: Any) -> Literal | None:
        """The literal to show among ``literals``: see the module docstring. None when there are none."""
        found = ordered(list(literals))
        if not found:
            return None
        for wanted in self.languages:
            matches = [lit for lit in found if _matches((lit.language or "").lower(), wanted)]
            if matches:
                return sorted(matches, key=lambda lit: ((lit.language or "").lower() != wanted,))[0]
        return sorted(found, key=lambda lit: (lit.language or "").lower())[0]

    @staticmethod
    def literals(graph: Any, node: Any, predicate: Any) -> tuple:
        return ordered([o for o in graph.objects(node, predicate) if isinstance(o, Literal)])

    # ---- labels

    def _properties(self, default: tuple) -> tuple:
        return self.label_properties or default

    def field_label(self, property_shapes: list[Any], path: Path | None) -> Literal | None:
        """The label of a field: its property shapes' label property, else the label of its path (see the module docstring)."""
        for predicate in self._properties((SH.name,)):
            for prop in property_shapes:
                found = self.literals(self.shapes, prop, predicate)
                if found:
                    return self.choose(found)
        return self.path_label(path) if path is not None else None

    def path_label(self, path: Path) -> Literal:
        if path.kind == "pred":
            return self.predicate_label(path.iri)
        steps = [self.path_label(a).value for a in path.args]
        words = {
            "seq": " / ".join(steps),
            "alt": " or ".join(steps),
            "inverse": steps[0] + " (inverse)" if steps else "",
            "zero_or_more": steps[0] + " (zero or more)" if steps else "",
            "one_or_more": steps[0] + " (one or more)" if steps else "",
            "zero_or_one": steps[0] + " (optional)" if steps else "",
        }[path.kind]
        return Literal(words)

    def predicate_label(self, iri: Any) -> Literal:
        """The label of a predicate: its label properties in the data graph, then in the shapes graph, then its local name."""
        for graph in (self.data, self.shapes):
            if graph is None:
                continue
            for predicate in self._properties((SH.name,)):
                found = self.literals(graph, iri, predicate)
                if found:
                    return self.choose(found)
        return Literal(local_name(iri))

    def resource_label(self, node: Any) -> Literal | None:
        """The label of a group or a node shape in the shapes graph: ``sh:name`` then ``rdfs:label`` unless ``shui:labelPreference`` says otherwise, then
        the local name of an IRI; None for a blank node with no label."""
        for predicate in self._properties((SH.name, RDFS.label)):
            found = self.literals(self.shapes, node, predicate)
            if found:
                return self.choose(found)
        return Literal(local_name(node)) if isinstance(node, NamedNode) else None

    def value_label(self, value: Any, node_shapes: Any = ()) -> Literal:
        """The label of a value: see the module docstring. ``node_shapes`` are the node shapes that apply to it, for ``shui:LabelRole``."""
        if isinstance(value, Literal):
            return value
        if self.roles_used:
            for node_shape in node_shapes:
                for prop in property_shapes_for_role(node_shape=node_shape, role=LABEL_ROLE, shapes_graph=self.shapes):
                    node = path_of(self.shapes, prop)
                    if node is None:
                        continue
                    try:
                        reached = eval_path(self.data if self.data is not None else self.shapes, parse_path(self.shapes, node), value)
                    except Exception:  # noqa: BLE001  (a path that cannot be read gives no label, it does not stop the form)
                        continue
                    found = [o for o in reached if isinstance(o, Literal)]
                    if not found and self.compute is not None:
                        found = [o for o in self.compute(prop, value) if isinstance(o, Literal)]  # a computed label: sh:values on the label role property shape
                    if found:
                        return self.choose(found)
        for graph in (self.data, self.shapes):
            if graph is None:
                continue
            for predicate in self._properties((RDFS.label,)):
                found = self.literals(graph, value, predicate)
                if found:
                    return self.choose(found)
        if isinstance(value, NamedNode):
            return Literal(local_name(value))
        graph = self.data if self.data is not None else self.shapes
        return Literal(stringify_node(graph, value))  # a blank node: its contents as Turtle writes them, ``[ ex:city "London" ; ... ]

    def description(self, property_shapes: list[Any], predicate: Any = SH.description) -> Literal | None:
        """The description: the first property shape that has one, in the language chosen among its values."""
        for prop in property_shapes:
            found = self.literals(self.shapes, prop, predicate)
            if found:
                return self.choose(found)
        return None


def _matches(tag: str, wanted: str) -> bool:
    """RFC 4647 basic filtering of one language range: ``""`` is the literal with no tag, ``en`` is ``en`` and ``en-US``."""
    if wanted == "":
        return tag == ""
    return tag == wanted or tag.startswith(wanted + "-")
