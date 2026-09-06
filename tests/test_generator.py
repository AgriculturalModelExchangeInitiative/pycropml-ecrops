from types import SimpleNamespace

from pycropml_ecrops.generator import (
    EcropsComposer,
    EcropsGenerator,
    generate_link_steps,
)


def render_wrapper(model):
    generator = object.__new__(EcropsGenerator)
    generator.model = model
    return generator.render_step_class()


def variable(name, datatype="DOUBLE", category="exogenous", **metadata):
    values = {
        "name": name,
        "datatype": datatype,
        "variablecategory": category,
        "description": metadata.pop("description", name),
        "unit": metadata.pop("unit", "unitless"),
    }
    values.update(metadata)
    return SimpleNamespace(**values)


def parameter(name, default=""):
    return SimpleNamespace(
        name=name,
        datatype="DOUBLE",
        parametercategory="constant",
        description=name,
        unit="unitless",
        default=default,
    )


def test_modelunit_wrapper_maps_contract_to_ecrops_step():
    damping = parameter("dampingFactor", "0.8")
    air = variable("airTemperature", unit="degree C")
    previous = variable(
        "previousSurfaceTemperature",
        category="state",
        unit="degree C",
    )
    surface = variable(
        "surfaceTemperature",
        category="state",
        unit="degree C",
        default="10.0",
    )
    model = SimpleNamespace(
        name="SoilTemperature",
        modelid="SoilTemperature.ModelUnit",
        inputs=[air, damping, previous],
        outputs=[surface],
        parameters=[damping],
    )

    code = render_wrapper(model)

    assert "class SoilTemperature(Step):" in code
    assert "namespace = 'soil_temperature'" in code
    assert "def getparameterslist(self):" in code
    assert "status.soil_temperature.inputs.airTemperature" in code
    assert "status.soil_temperature.states.surfaceTemperature" in code
    assert "status.allparameters.get('dampingFactor', 0.8)" in code
    assert "model_states_surfaceTemperature" not in code
    assert "model.states.surfaceTemperature = model_soiltemperature(" in code


def test_generated_wrapper_is_valid_python():
    value = variable("value")
    result = variable("result", category="auxiliary")
    model = SimpleNamespace(
        name="Example",
        modelid="Example.ModelUnit",
        inputs=[value],
        outputs=[result],
        parameters=[],
    )

    code = render_wrapper(model)

    compile(code, "generated_ecrops_step.py", "exec")


def composition_fixture(tmp_path):
    external = variable("temperature", unit="degree C")
    first_input = variable("airTemperature", unit="degree C")
    first_output = variable(
        "surfaceTemperature", category="state", unit="degree C"
    )
    second_input = variable(
        "soilTemperature", category="state", unit="degree C"
    )
    second_output = variable(
        "result", category="auxiliary", unit="degree C"
    )
    first = SimpleNamespace(
        name="ModelA", inputs=[first_input], outputs=[first_output]
    )
    second = SimpleNamespace(
        name="ModelB", inputs=[second_input], outputs=[second_output]
    )
    return SimpleNamespace(
        name="Composite",
        path=str(tmp_path / "crop-package"),
        model=[second, first],
        inputs=[external],
        outputs=[second_output],
        inputlink=[
            {"source": "temperature", "target": "ModelA.airTemperature"},
        ],
        internallink=[{
            "source": "ModelA.surfaceTemperature",
            "target": "ModelB.soilTemperature",
        }],
        outputlink=[
            {"source": "ModelB.result", "target": "compositeResult"},
        ],
    )


def test_composer_generates_ordered_ecrops_workflow(tmp_path):
    composition = composition_fixture(tmp_path)

    xml = EcropsComposer(None, composition).build_workflow()

    assert '<Workflow name="Composite" run="ON">' in xml
    assert "drivingVariables['temperature']" in xml
    assert xml.index("LinkInputsToModelA") < xml.index("|ModelA")
    assert xml.index("|ModelA") < xml.index("LinkInputsToModelB")
    assert xml.index("LinkInputsToModelB") < xml.index("|ModelB")
    assert 'name="compositeResult"' in xml
    assert 'source="status.model_b.outputs.result"' in xml


def test_link_steps_map_different_port_names(tmp_path):
    composition = composition_fixture(tmp_path)
    destination = tmp_path / "generated"
    destination.mkdir()

    generate_link_steps(composition, destination, composition.name)

    model_a_link = (destination / "link_inputs_to_model_a.py").read_text()
    model_b_link = (destination / "link_inputs_to_model_b.py").read_text()
    compile(model_a_link, "link_inputs_to_model_a.py", "exec")
    compile(model_b_link, "link_inputs_to_model_b.py", "exec")
    assert (
        "status.model_a.inputs.airTemperature = "
        "status.composite.inputs.temperature"
    ) in model_a_link
    assert (
        "status.model_b.states.soilTemperature = "
        "status.model_a.states.surfaceTemperature"
    ) in model_b_link
