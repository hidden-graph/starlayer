# Vendored snapshot: the W3C Data Shapes WG's SHACL-for-SHACL

`w3c-shacl-shacl.ttl` is a verbatim copy of the Working Group's meta-shapes for SHACL 1.2. It is the **base** of the
`shacl_shacl` graph (see `scripts/build_meta_shapes.py`). Never edit it: `build_meta_shapes.py` only *adds* to it, and a
test fails if the file changes without this record changing too.

- Source: https://github.com/w3c/data-shapes/blob/gh-pages/shacl12-vocabularies/shacl-shacl.ttl
- Upstream commit this copy matches: `a6ed26f` (2026-10-26, "Adding text for sh:dataGraph (#1366)", the latest commit that touches the file)
- Fetched: 2026-11-11
- SHA-256 of the file: `914051f59cec3d989fcd3f1f3f656357980f23b38dfb5c45df043d78877b2220`
- The file is headed "THIS VERSION IS UNDER DEVELOPMENT" and says it checks "a subset of the syntax rules". It is moving: from the
  2026-08-01 snapshot to the 2026-10-12 one it fixed `sh:closed sh:ByTypes` and gained `shsh:ValidationReportShape`; to this one it gained
  `shsh:DataGraphShape` (the object of `sh:dataGraph` is an IRI).

## Keeping it current

1. `python scripts/check_wg_shacl_shacl.py` fetches the upstream file and reports whether this copy is still the latest.
2. To update: replace the file, set the commit, date and SHA-256 above, run `python scripts/build.py --only starontology`, then run the
   tests. `test_wg_overrides.py` tells you which of our additions upstream has made unnecessary.


# Vendored snapshot: the W3C Data Shapes WG's SHACL 1.2 vocabulary

`w3c-shacl.ttl` is a verbatim copy of the Working Group's SHACL vocabulary (the `sh:` classes and properties, with their
`rdfs:domain`, `rdfs:range` and `rdfs:subClassOf`). It is the base of the `shacl_vocabulary` graph (`scripts/build_starontology.py`),
which anything that reasons about the types of SHACL terms reads (the graph workbench infers the type of each entity of a shapes file
from it). Never edit it; additions go in their own file. It replaces the SHACL 1.0 copy that ships with pySHACL, which lacks
`sh:ShapesGraph`, `sh:RulesGraph`, the node-expression classes and others.

- Source: https://github.com/w3c/data-shapes/blob/gh-pages/shacl12-vocabularies/shacl.ttl
- Upstream commit this copy matches: `4c9f7dd` (2026-11-18, "changing to shui:parentGroup", the latest commit that touches the file; checked against the branch tip `1ca8692` of 2026-11-23)
- Fetched: 2026-11-23
- SHA-256 of the file: `45b228e937a776b0debd5525e96bf588fdcde38dd9054fec77d6dc0b15611654`
- Since the 2026-11-11 copy: `sh:IRIExpression`, `sh:LiteralExpression` and `sh:TripleTermExpression` (node expression function names), `sh:values` (domain `sh:PropertyShape`), and the domain of two report properties is `sh:ValidationActivity` (was `sh:ValidationReport`).
- Since the 2026-10-14 copy: `sh:dataGraph` (domain `sh:ShapesGraph`, range `sh:DataGraph`) and the role-class wording ("graphs acting in the role of").
- Names this copy has that upstream renamed afterwards (checked 2026-12-29 against the branch tip `eca5c92` of 2026-12-03, which has the new names and also `sh:usedRulesGraph`): `sh:ValidationActivity` is `sh:ShaclActivity` and `sh:ValidationAgent` is `sh:ShaclAgent` (SHACL 1.2 Profiling Working Draft of 2026-12-15). The copy is kept as it is (upstream rewrote the whole file's layout, so a refresh is its own piece of work); `scripts/build_meta_shapes.py::RENAMED_SH_TERMS` maps the two names when the vocabulary and the unknown-term shape are built, so the shipped vocabulary has the new ones. Drop the map when the copy is refreshed.
- Terms this copy (and `w3c-shacl-shacl.ttl`) still has from an older draft that the Profiling Working Draft of 2026-12-15 does not define: `sh:ProcessorConfiguration` and `sh:usedConfiguration` (the shape `shsh:ValidationReportShape` limits the latter to one value). Both files stay verbatim; `scripts/build_meta_shapes.py::DROPPED_SH_TERMS` leaves the two terms out of the shipped vocabulary and the unknown-term list and removes the `sh:usedConfiguration` property shape from the generated `shacl_shacl`. StarLayer records the run's options as `slopt:` properties of the activity instead. Drop the entry when the copies are refreshed.
- Headed "THIS VERSION IS UNDER DEVELOPMENT"; it is moving.


# Vendored snapshot: the W3C Data Shapes WG's SHACL UI vocabulary

`w3c-shacl-ui.ttl` is a verbatim copy of the Working Group's SHACL UI vocabulary (the `shui:` classes and properties: widgets, widget
matchers and scores, property roles, `shui:suggestedValues`). It is a base of the `shacl_vocabulary` graph (`scripts/build_starontology.py`),
next to `w3c-shacl.ttl`. Never edit it. The namespace is `http://www.w3.org/ns/shacl-ui/` (slash), as in the published SHACL UI draft.

- Source: https://github.com/w3c/data-shapes/blob/gh-pages/shacl12-vocabularies/shacl-ui.ttl
- Upstream commit this copy matches: `4c9f7dd` (2026-11-18, "changing to shui:parentGroup", the latest commit that touches the file; checked against the branch tip `1ca8692` of 2026-11-23)
- Fetched: 2026-11-23
- SHA-256 of the file: `dae2e8876027344ae7d2faa68c7e02bb4871a70525d40702b61bbd2923bb908a`
- Since the 2026-11-11 copy: `shui:parentGroup` (a property group nested in another).


# Vendored snapshot: the W3C Data Shapes WG's SHACL UI widgets and their scores

`widgets/` holds verbatim copies of the Working Group's widget files: one Turtle file per widget in `editors/` and `viewers/` (the
widget class, its `shui:WidgetAcceptMatcher` and its `shui:WidgetScore` nodes), and the two top-level files `score-shapes.ttl` (the
`shui:is...` / `shui:has...` shapes the scores name as `shui:dataGraphShape` / `shui:shapesGraphShape`) and `score-validator.ttl` (shapes
that check the score nodes). They are the base of the `shacl_ui_widgets` graph (`scripts/build_starontology.py`, stored as
`shacl/shacl-ui-widgets.ttl`); the vocabulary `w3c-shacl-ui.ttl` is not part of it. Never edit them; additions go in their own file.

- Source: https://github.com/w3c/data-shapes/tree/gh-pages/shacl12-ui/widgets
- Upstream commit this copy matches: `8479565` (2026-11-06, "Remove the built-in scores for pinned widgets", the latest commit that touches the folder; branch tip `8263047` of 2026-12-15)
- Fetched: 2026-12-16 (28 files, all parse as Turtle)
- SHA-256 of each file (`tests/starontology/unit/test_vendored_widgets.py` compares each line with the file):
  - `editors/auto-complete-editor.ttl`: `d8799466ef1cdab85d90dec9ba0007fd13d4168475982c5ceae40eddd229f547`
  - `editors/blank-node-editor.ttl`: `0674878e7ac0fcd3b2bbb3aba87b8d830cf0b378b46a1a0fcc98e39575856afc`
  - `editors/boolean-editor.ttl`: `b6239078b6d2949d6c40004763a97b47749c0e5a06da36090c4bced981ece13c`
  - `editors/date-picker-editor.ttl`: `af9cc0d57be79bd9b5274d7d32a730943e36b0833899bfdd4cc11c3510064c6d`
  - `editors/date-time-picker-editor.ttl`: `035f9a6c120449506472647543cd7467bc8f1a01522cfd58938b991beb1a2d53`
  - `editors/details-editor.ttl`: `10a3195ccc1fbf5a0d64904abc13edef654b5ca205867ee7f710e68df628f6e2`
  - `editors/enum-select-editor.ttl`: `39a7b4dfff8815c40d8a29abfcf845412f26b29e84fb9e6382b34667d081f72c`
  - `editors/instances-select-editor.ttl`: `bb4914b1ad0dd7e6b054b17c908a2662df5f0292867bee355fd9cf3176326170`
  - `editors/iri-editor.ttl`: `116f01a1009ccc44161ce72068c03a75c669eae6855ed7fb06852034ea6cd56b`
  - `editors/number-field-editor.ttl`: `b42b0f963fc527379d68d1c02389b904a024cb012379e6e0b221e1e85c4b6f67`
  - `editors/rich-text-editor.ttl`: `1987bc21489777b829422bba5339d36ff5ada6088a6ca1df763d254b24df3a76`
  - `editors/sub-class-editor.ttl`: `ad2d541478b219a8b7737b0ca1bfd3709387088d6a051ccbc19d41f08bea8377`
  - `editors/text-area-editor.ttl`: `20ce2f1c9e8ec5aa321080e2d1d2331d5f1403ab3f46b3216b4ce78fb5a78bec`
  - `editors/text-area-with-lang-editor.ttl`: `aa90e54e8a767a7d58eb56bb132808da1cf9a92c31be39ef18051b2180944fc1`
  - `editors/text-field-editor.ttl`: `af65a6d592c8c41636e54275946a2baf183e881bfa9152503950090dcb11b177`
  - `editors/text-field-with-lang-editor.ttl`: `e5521452f108348647359c2849cd052ae72d3426901358b91159fe79fa627f2f`
  - `score-shapes.ttl`: `a4d0226a7feb3efeb33ab13070619ddcc27d8fe1d552c4d537f22e686aebf3da`
  - `score-validator.ttl`: `791df829ef4c7ce593194c843289b97fe082fe8be3176870b0c405853c74f35d`
  - `viewers/blank-node-viewer.ttl`: `a3e6a6ea8158dd8b4b159e9c551aa6c382a5789745723ba76c170156e760f41e`
  - `viewers/details-viewer.ttl`: `d5353bb271cfac41399fbadd594e2bf3ff356b5e369d88c5100789645abb2456`
  - `viewers/html-viewer.ttl`: `5cb73c58a530ca29ae3ca13f79c245164997d96782b92063df7f8f7f5b488db7`
  - `viewers/hyperlink-viewer.ttl`: `cca0f4008b20cb307f7bc01a16231e375f1fff7131c8c33b0ca1e4b887c3a93a`
  - `viewers/image-viewer.ttl`: `7c9beaef34696e3f273af3ec02d55dd4329fa2accdc71ac615ff5412e5b3ad15`
  - `viewers/iri-viewer.ttl`: `c9e1af826e516722b5c79e753ca9b4e9ed4ee4a5b177c4b6a8650234ffec7ac0`
  - `viewers/label-viewer.ttl`: `5bd312f470d11a80c90609eb266361a5558056b82883cbf9c4f982a569fbe8c4`
  - `viewers/lang-string-viewer.ttl`: `7aabe8359128c089894614725d274c3e8d0140279eed0dd434bfef5a889e9df4`
  - `viewers/literal-viewer.ttl`: `e0c0aabc52a800e4e89e1eb7fef4ec3424d6466f1613d68c0108481768793277`
  - `viewers/value-table-viewer.ttl`: `a187c2a93d7c25ab817d4520cce50083bc8aa3b7df47161d311371f92abe626c`

## Keeping the widgets current

1. `python scripts/check_wg_widgets.py` lists the upstream folder and reports files that are new, gone or changed against this record, and the latest upstream commit.
2. To update: replace the files, set the commit, date and every SHA-256 above, run `python scripts/build.py --only starontology`, then run the tests.
