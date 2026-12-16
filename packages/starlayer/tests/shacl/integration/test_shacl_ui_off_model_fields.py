"""GitHub issue #191: the form fields for rdfs:label, rdfs:comment and rdfs:seeAlso are not part of the SHACL model, so each is
``stsh:secondary`` (a form may collapse it), except a property group's rdfs:label, which the meta-shapes check."""

import pytest
from starlayer import starontology
from starlayer.graph import StarLayerGraph as Graph
from starlayer.shacl.engine.terms import NS

STSH = NS("https://github.com/hidden-graph/starlayer/ns/shacl#")
SH = NS("http://www.w3.org/ns/shacl#")
RDFS = NS("http://www.w3.org/2000/01/rdf-schema#")
OFF_MODEL = {RDFS.label, RDFS.comment, RDFS.seeAlso}
MODEL = {"PropertyGroupForm": {RDFS.label}}


def _fields():
    ui = starontology.get_ontology_graph("shacl_shacl_ui")
    out = []
    for form in ui.subjects(STSH.formFor, None):
        for field in ui.objects(form, SH.property):
            for path in ui.objects(field, SH.path):
                if path in OFF_MODEL:
                    secondary = any(o.value == "true" for o in ui.objects(field, STSH.secondary))
                    out.append((form.value.rsplit("#", 1)[-1], path, secondary))
    return out


def test_there_are_off_model_fields():
    assert len(_fields()) > 40


@pytest.mark.parametrize("form,path,secondary", _fields())
def test_an_off_model_field_is_secondary_unless_the_kind_has_it_in_its_model(form, path, secondary):
    assert secondary == (path not in MODEL.get(form, set()))
