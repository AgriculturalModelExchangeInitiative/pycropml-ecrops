# PyCropML eCrops target

`pycropml-ecrops` is an external target-platform plugin for PyCropML. It
translates Crop2ML ModelUnits into eCrops `Step` classes and Crop2ML
compositions into eCrops Workflow XML files. The generated Link Steps make
the data flow between composition inputs and ModelUnits explicit.

## Crop2ML to eCrops mapping

| Crop2ML concept | eCrops representation |
| --- | --- |
| ModelUnit | Python `Step` class |
| Composition | Workflow XML |
| Composition input | Driving variable or parameter |
| InputLink | Assignment in a generated Link Step |
| InternalLink | Assignment in a generated Link Step |
| Composition output | Workflow output variable |
| ModelUnit dependency | Workflow Step order |

Each ModelUnit owns a namespace in the shared eCrops `status` object. A Link
Step is generated before each ModelUnit that receives composition or internal
links. This supports explicit mappings between ports with different names.

## Development installation

Install PyCropML first, then install this repository in editable mode:

```bash
python -m pip install -e .
```

To execute generated Steps, install the eCrops runtime as well:

```bash
python -m pip install -e ".[runtime]"
```

PyCropML discovers the target through the `pycropml.targets` entry-point
group. After installation, `ecrops` appears in `cyml --help`.

The plugin uses TargetPlatform API version 1.

## Current scope

- generation of a Python algorithm from the Crop2ML AST;
- generation of an `ecrops.Step` wrapper;
- parameter, input and output metadata;
- namespaced storage in the shared eCrops `status` object;
- Crop2ML initialization-function calls when present;
- generation of an eCrops Workflow XML from a Crop2ML composition;
- explicit Link Steps for composition inputs and internal links;
- stable topological ordering of dependent ModelUnits.

The license of this adapter package must be selected before publication. The
generated code also imports eCrops, which is distributed under EUPL 1.2.

## Tests

Run the unit tests against a PyCropML source checkout:

```bash
conda activate crop2ml
export PYCROPML_REPOSITORY=/path/to/PyCrop2ML
cd /path/to/pycropml-ecrops
python -m pip install -e "$PYCROPML_REPOSITORY"
python -m pip install pytest
python -m pip install -e . --no-deps
python -m pytest tests -v
```

The Monica integration test is skipped unless `PYCROPML_REPOSITORY` points to
a PyCropML source checkout containing `example/Monica_SoilTemp`:

```bash
export PYCROPML_REPOSITORY=/path/to/PyCrop2ML
python -m pytest tests/test_integration.py -v
```

The integration test copies Monica into pytest's temporary directory. It does
not write generated files into the PyCropML checkout. It checks that:

- all generated Python modules compile;
- the generated Workflow is well-formed XML;
- Link Steps precede the ModelUnits they feed;
- the ModelUnits follow their internal-link dependency order;
- a link can map source and target ports with different names.

## Manual generation

Use a temporary copy to inspect the complete generated package without making
the PyCropML working tree dirty:

```bash
export PYCROPML_REPOSITORY=/path/to/PyCrop2ML
ECROPS_TEST_DIR=$(mktemp -d)
cp -a "$PYCROPML_REPOSITORY/example/Monica_SoilTemp" \
  "$ECROPS_TEST_DIR/Monica_SoilTemp"

cyml -p "$ECROPS_TEST_DIR/Monica_SoilTemp" ecrops

find "$ECROPS_TEST_DIR/Monica_SoilTemp/src/ecrops" -type f -print
```

For the Monica example, the generated package contains files such as:

```text
SoilTemperatureCompComponent.xml
link_inputs_to_no_snow_soil_surface_temperature.py
link_inputs_to_with_snow_soil_surface_temperature.py
link_inputs_to_soil_temperature.py
nosnowsoilsurfacetemperature.py
withsnowsoilsurfacetemperature.py
soiltemperature.py
```

The XML file describes the Workflow and its ordered Steps. The
`link_inputs_to_*.py` modules contain the explicit assignments used to feed
each ModelUnit.

The Graphviz `dot` executable is needed by PyCropML when it renders the
composition diagram. In a conda environment it can be installed with:

```bash
conda install -c conda-forge graphviz
```

## Validation levels

The current automated tests validate generation by checking Python syntax,
XML well-formedness, Link Step ordering, ModelUnit dependency ordering,
composition outputs, and mappings between ports with different names.

Full execution of the generated Workflow in the eCrops runtime is a separate
validation level and is not yet covered by the automated integration test.

## Current limitations

- non-parameter composition inputs are currently mapped as eCrops driving
  variables;
- time-series weather integration still needs dedicated mapping rules;
- explicit transitions between previous and current state values remain to be
  implemented;
- numerical equivalence with the original Crop2ML models is not yet tested;
- end-to-end Workflow execution with the eCrops runtime is not yet automated.
