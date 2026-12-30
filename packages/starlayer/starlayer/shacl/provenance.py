"""``ProvenanceReport``: the optional provenance record of a validation (``StarShacl(provenance=True)``), as the SHACL 1.2 Profiling draft's section "Persisting processing results"
describes it: the validation report is the entity, and a separate, activity-centric record, a ``sh:ShaclActivity`` that ``prov:generated`` it, says which graphs were used, by which
agent, with which options and when. The whole, the report triples and the activity, is the *results graph* (``ProvenanceReport.graph``)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import pyoxigraph as ox

from starlayer.help import documented, has_help


def _blank(cls: type) -> Any:
    return object.__new__(cls)


def _plain(value: Any) -> Any:
    """An option as a plain Python value: an IRI as its text, a list as a list, a literal as its Python value."""
    if isinstance(value, ox.NamedNode):
        return value.value
    if isinstance(value, ox.Literal):
        return value.value
    if isinstance(value, (list, tuple, set, frozenset)):
        return sorted((_plain(v) for v in value), key=str)
    return value


def _utc_text(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@has_help(groups=("Read", "As data"), default_groups={"serialize": "As data"})
@dataclass(frozen=True, init=False, eq=False)
class ProvenanceReport:
    """What a validation did, kept apart from its report: ``report`` (the ``ValidationReport`` it describes, ``report.provenance.report is report``), the names of the
    graphs it used (``data_graph_iri``, ``shapes_graph_iri``; ``None`` when unknown), the ``agent`` (the processor), ``started`` and ``ended`` (timezone-aware UTC
    ``datetime``, to the second: when ``validate`` began and when the results were complete) and ``options``, the options in effect.

    ``graph`` is the results graph in the activity-centric form of the Profiling draft, built on first read: the report's triples and a blank ``sh:ShaclActivity`` that
    ``prov:generated`` the report, ``prov:wasAssociatedWith`` the ``sh:ShaclAgent``, ``sh:usedDataGraph`` and ``sh:usedShapesGraph`` for the known names (the inputs typed
    ``sh:DataGraph`` and ``sh:ShapesGraph``), ``prov:startedAtTime`` and ``prov:endedAtTime``, each option as a ``slopt:`` property of the activity
    (``urn:starlayer:shacl-engine:option:``), and ``sh:conformsToShapesGraph`` when both names are known and the report conforms. A report is reproducible; the
    record is not, since it holds the times of its run."""

    report: Any
    data_graph_iri: Any
    shapes_graph_iri: Any
    agent: Any
    started: datetime
    ended: datetime
    options: dict[str, Any]

    def __init__(self, report: Any, *, data_graph_iri: Any = None, shapes_graph_iri: Any = None, agent: Any = None, started: datetime, ended: datetime,
                 configuration: dict[str, Any] | None = None, specification_graph: Any = None) -> None:
        from starlayer.shacl.engine.report import PROCESSOR_IRI

        configuration = dict(configuration or {})
        for name, value in (
            ("report", report), ("data_graph_iri", data_graph_iri), ("shapes_graph_iri", shapes_graph_iri), ("agent", agent if agent is not None else PROCESSOR_IRI),
            ("started", started), ("ended", ended), ("options", {k: _plain(v) for k, v in sorted(configuration.items()) if v is not None}),
            ("_configuration", configuration), ("_specification_graph", specification_graph), ("_graph", None),
        ):
            object.__setattr__(self, name, value)

    @property
    @documented(group="Read")
    def graph(self) -> Any:
        """The results graph: a ``StarGraph`` with the report's triples and the activity (see the class docstring), built on first read and kept."""
        built = self._graph
        if built is None:
            from starlayer.graph import StarGraph
            from starlayer.shacl.engine.report import annotate_provenance

            source = self.report.report_graph
            built = StarGraph(prefixes=dict(getattr(source, "prefixes", None) or {}))
            built.extend(list(source.triples((None, None, None))))
            annotate_provenance(
                built,
                data_graph_iri=self.data_graph_iri,
                shapes_graph_iri=self.shapes_graph_iri,
                configuration=self._configuration,
                specification_graph=self._specification_graph,
                started_at=self.started,
                ended_at=self.ended,
            )
            object.__setattr__(self, "_graph", built)
        return built

    def to_dict(self) -> dict[str, Any]:
        """``report`` (the report's own ``to_dict()``), ``data_graph`` and ``shapes_graph`` (IRI text or ``None``), ``agent`` (IRI text), ``started`` and ``ended``
        (``2026-12-30T09:15:02Z``) and ``options`` as plain values."""
        text = lambda term: None if term is None else getattr(term, "value", str(term))  # noqa: E731
        return {
            "report": self.report.to_dict(),
            "data_graph": text(self.data_graph_iri),
            "shapes_graph": text(self.shapes_graph_iri),
            "agent": text(self.agent),
            "started": _utc_text(self.started),
            "ended": _utc_text(self.ended),
            "options": dict(self.options),
        }

    def to_json(self, indent: int | None = 2, iris: str = "short", prefix_map: bool = False, typed: bool = False) -> str:
        """The record as JSON text: what ``to_dict()`` returns, with the report written as ``ValidationReport.to_json`` writes it (``iris``, ``prefix_map`` and
        ``typed`` are its arguments)."""
        out = self.to_dict()
        out["report"] = json.loads(self.report.to_json(indent=None, iris=iris, prefix_map=prefix_map, typed=typed))
        return json.dumps(out, indent=indent, ensure_ascii=False)

    @documented(group="As data")
    def serialize(self, format: str = "turtle", **kwargs: Any) -> str:
        """The results graph (``graph``) as text in ``format``, as ``StarGraph.serialize`` writes it."""
        return self.graph.serialize(format=format, **kwargs)

    def __repr__(self) -> str:
        return (f"ProvenanceReport(data_graph_iri={self.data_graph_iri.value if self.data_graph_iri is not None else None!r}, "
                f"shapes_graph_iri={self.shapes_graph_iri.value if self.shapes_graph_iri is not None else None!r}, started={_utc_text(self.started)!r}, "
                f"ended={_utc_text(self.ended)!r}, options={len(self.options)})")

    def __reduce__(self) -> Any:
        state = {k: v for k, v in self.__dict__.items() if k != "_graph"}
        return (_blank, (ProvenanceReport,), state)

    def __setstate__(self, state: dict[str, Any]) -> None:
        for name, value in state.items():
            object.__setattr__(self, name, value)
        object.__setattr__(self, "_graph", None)
