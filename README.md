# PyCropML eCrops target

`pycropml-ecrops` is an external target-platform plugin for PyCropML. Its
first development stage translates a Crop2ML ModelUnit into an `ecrops.Step`
class while reusing PyCropML's Python algorithm generator.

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

## Current scope

- generation of a Python algorithm from the Crop2ML AST;
- generation of an `ecrops.Step` wrapper;
- parameter, input and output metadata;
- namespaced storage in the shared eCrops `status` object;
- Crop2ML initialization-function calls when present;
- generation of an eCrops Workflow XML from a Crop2ML composition;
- explicit Link Steps for composition inputs and internal links;
- stable topological ordering of dependent ModelUnits.

The first mapping treats non-parameter composition inputs as eCrops driving
variables. Time-series weather mapping and explicit previous/current state
transitions will be refined in subsequent versions.

The license of this adapter package must be selected before publication. The
generated code also imports eCrops, which is distributed under EUPL 1.2.

## Tests

Run the unit tests against a PyCropML source checkout:

```bash
conda activate crop2ml
cd /mnt/d/Docs/pycropml-ecrops
python -m pip install -e . --no-deps
PYTHONPATH="/mnt/d/Docs/PyCropML_Old/src:$PWD/src" \
  python -m pytest tests -v
```

The Monica integration test is skipped unless `PYCROPML_REPOSITORY` points to
a PyCropML source checkout containing `example/Monica_SoilTemp`:

```bash
PYCROPML_REPOSITORY=/mnt/d/Docs/PyCropML_Old \
PYTHONPATH="/mnt/d/Docs/PyCropML_Old/src:$PWD/src" \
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
ECROPS_TEST_DIR=$(mktemp -d)
cp -a /mnt/d/Docs/PyCropML_Old/example/Monica_SoilTemp \
  "$ECROPS_TEST_DIR/Monica_SoilTemp"

PYTHONPATH="/mnt/d/Docs/PyCropML_Old/src:/mnt/d/Docs/pycropml-ecrops/src" \
  cyml -p "$ECROPS_TEST_DIR/Monica_SoilTemp" ecrops

find "$ECROPS_TEST_DIR/Monica_SoilTemp/src/ecrops" -type f -print
```

The Graphviz `dot` executable is needed by PyCropML when it renders the
composition diagram. In a conda environment it can be installed with:

```bash
conda install -c conda-forge graphviz
```
