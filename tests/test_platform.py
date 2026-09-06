from pycropml.transpiler.target import TargetPlatform

from pycropml_ecrops.platform import target


def test_entry_point_exposes_versioned_ecrops_target():
    assert isinstance(target, TargetPlatform)
    assert target.name == "ecrops"
    assert target.api_version == "1"
    assert target.extension == "py"
    assert target.composition_extension == "xml"
    assert target.effective_composition_extension == "xml"
    assert target.load_generator().__name__ == "EcropsGenerator"
    assert target.load_composer().__name__ == "EcropsComposer"
    assert target.wrapper_factory == "generate_link_steps"
