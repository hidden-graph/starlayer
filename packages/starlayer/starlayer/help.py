"""Help carried by the objects themselves: ``StarGraph.help()``, ``StarGraph.query.help()``.

The docstring is the one source. ``@documented(see=..., example=...)`` adds a guide link and an example to a method and gives it a ``help()``;
a method without it still has ``help()`` from its docstring. ``help()`` returns a ``Help`` value (it reads well when printed, and ``to_json()`` gives it as data)."""

from __future__ import annotations

import inspect
import json
import re
from dataclasses import dataclass, field, replace
from typing import Any, Callable


OTHER = "Other"
#: the order a class shows its groups in: what most callers want first
#: and the vocabulary every class takes its group names from, by what the caller wants to do: a class uses only the ones it needs, in this order,
#: and may add a few of its own (named by a verb phrase) to the ``groups`` of its ``@has_help``
GROUP_ORDER = ("Read", "Find and extract", "Change", "Parse and write", "Run a configuration", "Query and infer", "Prefixes", "Imports", "Settings", "As data")


@dataclass(frozen=True)
class Help:
    name: str
    summary: str
    signature: str = ""
    detail: str = ""
    see: str | None = None
    example: str | None = None
    group: str | None = None
    group_order: tuple[str, ...] = field(default=(), repr=False)
    members: tuple[Help, ...] = field(default=(), repr=False)

    @property
    def text(self) -> str:
        summary = _inline_code(self.summary)
        lines = [f"{self.name}{self.signature}", f"  {summary}"] if self.signature else [f"{self.name}: {summary}"]
        if self.see:
            lines.append(f"  Guide: {self.see}")
        if self.detail and not self.members:
            lines += ["", *("  " + ln if ln else "" for ln in _inline_code(self.detail).splitlines())]
        if self.example:
            lines += ["  Example:", *("      " + ln for ln in self.example.splitlines())]
        if self.members:
            width = max(len(_short(m.name)) for m in self.members)
            groups: dict[str, list[Help]] = {}
            for m in self.members:
                groups.setdefault(m.group or OTHER, []).append(m)
            if set(groups) == {OTHER}:
                lines += ["", *(f"  {_short(m.name):<{width}}  {_line(_inline_code(m.summary))}" for m in groups[OTHER])]
                groups = {}
            for name in sorted(groups, key=lambda g: (g == OTHER, self.group_order.index(g) if g in self.group_order else len(self.group_order), g)):
                lines += ["", f"  {name}", *(f"    {_short(m.name):<{width}}  {_line(_inline_code(m.summary))}" for m in groups[name])]
        return "\n".join(lines)

    def __repr__(self) -> str:
        return self.text

    def to_dict(self) -> dict[str, Any]:
        """The description as plain Python values; a class or the index gives its ``members`` as a list of the same dictionaries."""
        out: dict[str, Any] = {"name": self.name, "summary": self.summary, "signature": self.signature, "detail": self.detail, "see": self.see, "example": self.example, "group": self.group}
        if self.members:
            out["members"] = [m.to_dict() for m in self.members]
        return out

    def to_json(self, indent: int | None = 2) -> str:
        """The ``to_dict()`` data as JSON text."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


def _inline_code(text: str) -> str:
    """Docstrings mark code in reStructuredText (``name``); the printed help marks it as markdown does (`name`). ``to_dict()`` keeps the docstring as written."""
    return re.sub(r"``([^`\n]+)``", r"`\1`", text)


def _line(text: str, width: int = 110) -> str:
    """A summary cut to one line of a listing (the whole text stays on ``Help.summary``)."""
    return text if len(text) <= width else text[: width - 1].rsplit(" ", 1)[0].rstrip(",;:(") + "…"


def _short(name: str) -> str:
    return name.rsplit(".", 1)[-1]


def _split(doc: str | None) -> tuple[str, str]:
    """The first sentence of a docstring, and the rest of it."""
    doc = inspect.cleandoc(doc or "")
    flat = " ".join(doc.split("\n\n", 1)[0].split())
    match = re.search(r"(?<=[.!?])\s", flat)
    summary = flat[: match.start()] if match else flat
    rest = doc[doc.index(summary.split()[0]) + len(summary) :].strip() if summary else ""
    return summary, rest


def help_of(function: Callable[..., Any], owner: str = "") -> Help:
    """The ``Help`` of one function or method, from its docstring and what ``@documented`` stored on it."""
    function = getattr(function, "__func__", function)
    summary, detail = _split(function.__doc__)
    extra = getattr(function, "_help_extra", {})
    try:
        signature = str(inspect.signature(function)).replace("(self, ", "(").replace("(self)", "()")
    except (TypeError, ValueError):
        signature = "(...)"
    name = f"{owner}.{function.__name__}" if owner else function.__name__
    return Help(name, summary or "(no description yet)", signature, detail, extra.get("see"), extra.get("example"), extra.get("group"))


def documented(*, group: str | None = None, see: str | None = None, example: str | None = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Put a method in a ``group`` of its class's help, add a guide link (``see``: the guide's number, like ``"03.01"``, checked by ``tests/repo/test_help_guide_links.py``) and an example, and give it ``help()``. The method itself is unchanged."""

    def attach(function: Callable[..., Any]) -> Callable[..., Any]:
        function._help_extra = {"group": group, "see": see, "example": example}  # type: ignore[attr-defined]
        function.help = lambda: help_of(function)  # type: ignore[attr-defined]
        return function

    return attach


def has_help(cls: type | None = None, *, groups: tuple[str, ...] = (), default_groups: dict[str, str] | None = None) -> Any:
    """Class decorator: give a public class ``help()``, as ``StarGraph.help()`` (its methods and settings, in the ``groups`` they name with
    ``@documented(group=...)``, shown in the order of ``groups``). ``default_groups`` gives the group of a member (by name) that has no ``@documented(group=...)`` of its own,
    such as one a class inherits. ``@has_help`` alone gives a flat list."""

    def attach(target: type) -> type:
        target.help = classmethod(lambda cls, group=None: class_help(cls, group))  # type: ignore[attr-defined]
        target._help_groups = tuple(groups)  # type: ignore[attr-defined]
        target._help_default_groups = dict(default_groups or {})  # type: ignore[attr-defined]
        return target

    return attach(cls) if cls is not None else attach


#: ``to_dict`` and the like read the same on every class, so they need no ``group=``
DEFAULT_GROUPS = {"to_dict": "As data", "to_json": "As data", "from_dict": "As data", "from_json": "As data", "to_table": "As data", "to_csv": "As data"}


def class_help(cls: type, group: str | None = None) -> Help:
    """The ``Help`` of a class: its summary and one line for each public method and setting, in groups (``group`` shows just that one)."""
    summary, detail = _split(cls.__doc__)
    members = []
    defaults = {**DEFAULT_GROUPS, **getattr(cls, "_help_default_groups", {})}
    for name, member in inspect.getmembers(cls):
        if name.startswith("_") or name == "help":
            continue
        if inspect.isfunction(member) or inspect.ismethod(member):
            h = help_of(member, cls.__name__)
            members.append(h if h.group else replace(h, group=defaults.get(name)))
        elif isinstance(member, property):
            text, more = _split(member.fget.__doc__ if member.fget else None)
            members.append(Help(f"{cls.__name__}.{name}", text or "(no description yet)", "", more, group=getattr(member.fget, "_help_extra", {}).get("group") or defaults.get(name) or "Settings"))
    names = getattr(cls, "SETTINGS", None)
    if isinstance(names, tuple):  # the names of the settings, as a class attribute
        members.append(Help(f"{cls.__name__}.SETTINGS", "The names of this object's settings: " + ", ".join(names) + ".", group="Settings"))
    for kind, meaning in (getattr(cls, "KINDS", None) or {}).items():  # an error class: one line for each kind
        members.append(Help(f"{cls.__name__}.{kind}", _split(str(meaning))[0] or "(no description yet)", group="Kinds"))
    if group is not None:
        members = [m for m in members if (m.group or OTHER) == group]
        if not members:
            raise ValueError(f"{cls.__name__} has no group {group!r}; the groups are {sorted({m.group or OTHER for m in class_help(cls).members})}")
    return Help(cls.__name__, summary, "", detail, getattr(cls, "_help_see", None), None, None, getattr(cls, "_help_groups", ()) or GROUP_ORDER, tuple(members))


def help_index() -> Help:
    """What StarLayer exports, by area: each class and function with its one-line summary. ``cls.help()`` and ``function.help()`` say more."""
    import starlayer
    import starlayer.graph
    import starlayer.shacl
    import starlayer.sparql

    areas = (("Graphs and datasets", (starlayer, starlayer.graph)), ("SHACL", (starlayer.shacl,)), ("SPARQL", (starlayer.sparql,)))
    seen: set[int] = set()
    members = []
    for area, modules in areas:
        for module in modules:
            for name in getattr(module, "__all__", []):
                obj = getattr(module, name, None)
                owner = getattr(obj, "__module__", "") or ""
                if obj is help_index or id(obj) in seen or not owner.startswith("starlayer") or not (inspect.isclass(obj) or inspect.isfunction(obj)):
                    continue
                seen.add(id(obj))
                summary, _ = _split(obj.__doc__)
                members.append(Help(name, summary or "(no description yet)", group=_index_area(area, owner)))
    return Help("StarLayer", "The classes and functions StarLayer exports, by area.", members=tuple(members), group_order=tuple(dict.fromkeys(m.group for m in members if m.group)))


def _index_area(default: str, owner: str) -> str:
    if owner.startswith("starlayer.shacl"):
        return "SHACL"
    if owner.startswith("starlayer.sparql"):
        return "SPARQL"
    return default
