"""The public SHACL 1.2 API: validation, rules, node expressions, shape fragments and SHACL UI helpers.

Applications import from here rather than from submodules; a need that only a submodule meets is a missing public
component, except for the items the comment below the imports lists as still submodule-only.
"""

from starlayer.shacl.candidates import Candidates
from starlayer.shacl.derive import derive_shape
from starlayer.shacl.engine.terms import SH
from starlayer.shacl.errors import (
    ExecutionError,
    FormatError,
    ShapeError,
)
from starlayer.shacl.form import (
    DEPTH_LIMIT,
    FormAlert,
    FormChoice,
    FormField,
    FormGroup,
    FormTemplate,
    FormValue,
    StarForm,
    StarFormData,
    StarFormDataField,
    node_label,
    node_labels,
)
from starlayer.shacl.meta_shapes import MetaReport, MetaScope, meta_validate
from starlayer.shacl.node_expression_api import (
    NODE_EXPRESSION_FUNCTIONS,
    NODE_EXPRESSION_OPERATORS,
    evaluate_expression,
)
from starlayer.shacl.paths import path_values
from starlayer.shacl.profiling.conformance import CONFORMANCE
from starlayer.shacl.report_results import (
    ReportDiff,
    ReportResult,
    TargetNodes,
    TargetShapes,
    ValidationResults,
    diff_reports,
    report_results,
)
from starlayer.shacl.provenance import ProvenanceReport
from starlayer.shacl.results import ValidationReport
from starlayer.shacl.save import SaveResult
from starlayer.shacl.search import SearchResult, SearchValue
from starlayer.shacl.shape_types import (
    InferredTypes,
    TypeReason,
    infer_shacl_types,
)
from starlayer.shacl.shapes_graphs import (
    close_shape,
    extract_shapes_graph,
    referenced_shapes,
    rule_dependencies,
    shapes_graph_members,
)
from starlayer.shacl.subgraph_extraction import extract_subgraph
from starlayer.shacl.ui.widget_selection import (
    EVERY_WIDGET,
    WidgetAnswer,
    WidgetCondition,
    WidgetField,
    WidgetSelection,
    WidgetTrace,
    WidgetTraceCandidate,
    explain_widgets,
    select_widgets,
)
from starlayer.shacl.validator import (
    StarShacl,
    apply_shacl_rules,
    build_form,
    candidate_values,
    validate_value,
    evaluate,
    target_nodes,
    target_shapes,
    validate,
    validate_each,
)
from starlayer.shacl.value_validation import ValueValidation


def __getattr__(name: str):
    """``DECLARED_CONFORMANCE_PROFILES``, read from the profiles document on first use; ``StarShaclSchema``, the old name of ``StarShacl``: the same class, with a DeprecationWarning."""
    if name == "DECLARED_CONFORMANCE_PROFILES":
        from starlayer.shacl.profiling.profiles import declared_conformance_profiles

        value = declared_conformance_profiles()
        globals()[name] = value
        return value
    if name == "StarShaclSchema":
        import warnings

        warnings.warn(
            "StarShaclSchema is renamed StarShacl; the old name will be removed",
            DeprecationWarning,
            stacklevel=2,
        )
        return StarShacl
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# Everything an application needs is importable from here: apps do not reach into submodules (a need to is a missing
# public component). Processing modes: validate / validate_each / apply_shacl_rules / evaluate / extract_subgraph, with the
# result classes (ValidationReport), StarShacl and target_nodes. Shapes graphs: close_shape, extract_shapes_graph. Shapes graph
# introspection: infer_shacl_types, shapes_graph_members, path_values.
# Node expressions: evaluate_expression, NODE_EXPRESSION_FUNCTIONS, NODE_EXPRESSION_OPERATORS (constants). SHACL UI: select_widgets.
# Deriving a shape from data (a StarLayer feature, not SHACL): derive_shape.
#
# Profiling (SHACL 1.2 Profiling): the constant DECLARED_CONFORMANCE_PROFILES (read once, on first use) and the CONFORMANCE namespace (the conformance claims of a validation come from the processor: `provenance=True`, `specification_graph=`); `profiling` is still importable as a
# submodule. Checking shapes: meta_validate (its MetaReport has the scope).
#
# Still reached only through a submodule: `engine` (evaluate_component() and friends, deprecated); `starontology.get_raw_url(name)`.

__all__ = [
    "SH",
    "StarShacl",
    "validate",
    "validate_each",
    "apply_shacl_rules",
    "evaluate",
    "extract_subgraph",
    "close_shape",
    "extract_shapes_graph",
    "derive_shape",
    "meta_validate",
    "MetaReport",
    "MetaScope",
    "DECLARED_CONFORMANCE_PROFILES",
    "CONFORMANCE",
    "ValidationReport",
    "ReportResult",
    "ValidationResults",
    "TargetNodes",
    "TargetShapes",
    "ProvenanceReport",
    "ReportDiff",
    "report_results",
    "diff_reports",
    "target_nodes",
    "target_shapes",
    "candidate_values",
    "Candidates",
    "validate_value",
    "ValueValidation",
    "build_form",
    "SaveResult",
    "SearchResult",
    "SearchValue",
    "StarForm",
    "node_label",
    "node_labels",
    "StarFormData",
    "StarFormDataField",
    "FormGroup",
    "DEPTH_LIMIT",
    "FormAlert",
    "FormChoice",
    "FormTemplate",
    "FormField",
    "FormValue",
    "select_widgets",
    "EVERY_WIDGET",
    "WidgetAnswer",
    "WidgetField",
    "WidgetSelection",
    "WidgetCondition",
    "WidgetTrace",
    "WidgetTraceCandidate",
    "explain_widgets",
    "evaluate_expression",
    "NODE_EXPRESSION_FUNCTIONS",
    "NODE_EXPRESSION_OPERATORS",
    "infer_shacl_types",
    "InferredTypes",
    "TypeReason",
    "shapes_graph_members",
    "referenced_shapes",
    "rule_dependencies",
    "path_values",
    "ShapeError",
    "ExecutionError",
    "FormatError",
]
