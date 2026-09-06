"""End-to-end tests using a Crop2ML package from a PyCropML checkout."""

import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import pytest


def _pycropml_repository():
    value = os.environ.get("PYCROPML_REPOSITORY")
    if not value:
        pytest.skip("set PYCROPML_REPOSITORY to run the Monica integration test")
    repository = Path(value).resolve()
    if not (repository / "src" / "pycropml").is_dir():
        pytest.fail(f"not a PyCropML source checkout: {repository}")
    return repository


def test_monica_package_generates_ecrops_workflow(tmp_path, monkeypatch):
    repository = _pycropml_repository()
    source = repository / "example" / "Monica_SoilTemp"
    if not source.is_dir():
        pytest.fail(f"missing integration fixture: {source}")

    package = tmp_path / "Monica_SoilTemp"
    shutil.copytree(source, package)

    # Diagram rendering is independent from target-code generation and would
    # otherwise make this test depend on the external Graphviz executable.
    from pycropml.topology import Topology

    monkeypatch.setattr(Topology, "write_png", lambda self, directory: None)

    from pycropml.cyml import transpile_package

    transpile_package(package, "ecrops")

    generated = package / "src" / "ecrops" / "Monica_SoilTemp"
    python_files = sorted(generated.glob("*.py"))
    assert len(python_files) == 6
    for path in python_files:
        compile(path.read_text(encoding="utf-8"), str(path), "exec")

    workflow_path = generated / "SoilTemperatureCompComponent.xml"
    root = ET.parse(workflow_path).getroot()
    steps = [element.text for element in root.findall(".//Workflow/Step")]

    assert steps == [
        "Monica_SoilTemp.link_inputs_to_no_snow_soil_surface_temperature"
        "|LinkInputsToNoSnowSoilSurfaceTemperature",
        "Monica_SoilTemp.nosnowsoilsurfacetemperature"
        "|NoSnowSoilSurfaceTemperature",
        "Monica_SoilTemp.link_inputs_to_with_snow_soil_surface_temperature"
        "|LinkInputsToWithSnowSoilSurfaceTemperature",
        "Monica_SoilTemp.withsnowsoilsurfacetemperature"
        "|WithSnowSoilSurfaceTemperature",
        "Monica_SoilTemp.link_inputs_to_soil_temperature"
        "|LinkInputsToSoilTemperature",
        "Monica_SoilTemp.soiltemperature|SoilTemperature",
    ]

    with_snow_link = (
        generated / "link_inputs_to_with_snow_soil_surface_temperature.py"
    ).read_text(encoding="utf-8")
    assert (
        "status.with_snow_soil_surface_temperature.states."
        "noSnowSoilSurfaceTemperature = "
        "status.no_snow_soil_surface_temperature.states."
        "soilSurfaceTemperature"
    ) in with_snow_link

    outputs = {
        element.get("name"): element.get("source")
        for element in root.findall(".//Workflow/Output/Variable")
    }
    assert outputs["soilSurfaceTemperature"] == (
        "status.with_snow_soil_surface_temperature.states."
        "soilSurfaceTemperature"
    )
    assert outputs["soilTemperature"] == (
        "status.soil_temperature.states.soilTemperature"
    )
