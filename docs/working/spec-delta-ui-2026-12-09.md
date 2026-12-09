# SHACL UI: what moved since StarLayer's copy (2026-12-09)

A read-only comparison, made for the forms work (`shacl-ui-forms-build-plan-2026-12-08.md`, phase 0). Nothing was re-vendored or changed. `python scripts/check_spec_drift.py` says every SHACL 1.2 draft has moved since it was last reviewed, and the W3C test suite is 156 commits ahead (54 tests added, 14 modified); that wider pass is a separate task. This note is only about SHACL UI.

## The vocabulary file

Upstream `shacl12-vocabularies/shacl-ui.ttl` (tip 2026-12-01, `583cd6b`) against `starontology/_sources/vendor/w3c-shacl-ui.ttl` (copied 2026-11-23, `4c9f7dd`):

| Change | Upstream | StarLayer |
| --- | --- | --- |
| `shui:alert`, `shui:alertSeverity` added | in the vocabulary | read from the guide text since the first form work; not in the vendored file |
| `shui:hidden`, `shui:readOnly` added (under "Visibility vocabulary") | in the vocabulary, with the cascade to nested groups (commits of 2026-11-30, `#1334`) | implemented in phase 3 from the guide; not in the vendored file |
| `shui:defaultWidgetScore` | **removed** (not in the file, and not in the draft text) | still in the vendored file, in the overlay (`shacl12-shacl-ui-overlay.ttl`), in `stsh:ConfigurationShape`, and tested (`test_select_widgets_per_shape.py`, `test_meta_shapes_extensions.py`) |
| Comments of `shui:editor` and `shui:viewer` | "pinned" | "preferred" |
| OWL axioms | removed (2026-12-01) | not looked at |

## The draft text (widget pinning)

The draft now says: a pinned widget (`shui:editor` / `shui:viewer`) that works MUST be selected, and no widget score can rank above it; one that is not implemented or not accepted MUST NOT be used, the renderer SHOULD then select by scoring as if nothing were pinned, otherwise it MUST report that the value cannot be shown or edited with the pinned widget; the pinned widget stays selected until the end user chooses another. There is no default score for a pinned widget.

StarLayer's `select_widgets` already ranks a pinned widget above every score (`ui/widget_selection.py`: "a pinned widget ranks above every score") and reports `unimplemented_pinned`. Not checked: that an unimplemented or unaccepted pinned widget falls back to scoring as the draft now says.

## What a catch-up needs (not done)

1. Re-vendor `w3c-shacl-ui.ttl` and rebuild the generated `shacl_shacl_ui` ontology (`python scripts/build.py --only starontology`; the generated diff is large because blank nodes are relabelled).
2. Decide `shui:defaultWidgetScore`: keep it as a StarLayer extension (move its definition out of the "verbatim" vendored file into the overlay, say so in the guide) or remove it and its tests.
3. Check the fallback when a pinned widget is unimplemented or does not accept the value.
4. Run the widget tests and the W3C suite after the 54 added tests are synced (`scripts/sync_w3c_shacl12_suite.py`).
5. `python scripts/check_spec_drift.py --record` when that is done.
