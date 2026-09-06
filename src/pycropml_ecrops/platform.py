"""PyCropML target-platform declaration discovered through entry points."""

from pycropml.transpiler.target import TargetPlatform


target = TargetPlatform(
    name="ecrops",
    module="pycropml_ecrops.generator",
    generator="EcropsGenerator",
    composer="EcropsComposer",
    extension="py",
    composition_extension="xml",
    api_version="1",
    wrapper_factory="generate_link_steps",
)
