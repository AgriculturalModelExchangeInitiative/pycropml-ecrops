# Repository guidance

This repository is an external target-platform plugin for PyCropML. Its scope
is the transformation from Crop2ML to eCrops; do not add eCrops-specific code
to PyCropML unless a change to the public plugin contract is explicitly
required.

## Architecture context

PyCropML remains the orchestration facade. It parses Crop2ML packages, builds
ModelUnit ASTs and composition topology objects, creates the generation
context, and discovers this package through the `pycropml.targets` Python
entry-point group.

The plugin declaration is `src/pycropml_ecrops/platform.py`. It uses
TargetPlatform API version 1 and registers:

- `EcropsGenerator` for ModelUnits;
- `EcropsComposer` for compositions;
- Python (`.py`) as the ModelUnit output extension;
- XML (`.xml`) as the composition output extension;
- `generate_link_steps` as the wrapper hook.

Keep this contract declarative. Do not import plugin classes into PyCropML's
`cyml.py` or edit a central target registry to register eCrops.

## Crop2ML to eCrops mapping

Use the following mapping as the baseline design:

| Crop2ML concept | eCrops representation |
| --- | --- |
| ModelUnit | Python class implementing `ecrops.Step` |
| Composition | eCrops Workflow XML |
| Composition input | Driving variable or parameter |
| InputLink | Explicit assignment in a generated Link Step |
| InternalLink | Explicit assignment in a generated Link Step |
| Composition output | Workflow output variable |
| Model dependency | Workflow Step ordering |

Do not infer links merely from matching input and output names. Crop2ML links
are semantic and may connect ports with different names. Generate the
assignment stated by each InputLink or InternalLink.

Each ModelUnit has a namespace in the shared eCrops `status` object, with the
sections `parameters`, `inputs`, `states`, `rates`, and `outputs`. Preserve
these paths consistently in Step metadata, algorithm calls, Link Steps, and
Workflow outputs.

## Generator responsibilities

`src/pycropml_ecrops/generator.py` contains the implementation:

- `EcropsGenerator` extends PyCropML's `PythonGenerator`, emits the translated
  Python algorithm, and appends an eCrops Step wrapper;
- `generate_link_steps` groups incoming links by target ModelUnit and writes
  one `LinkInputsTo<Model>` Step per linked target;
- `EcropsComposer` emits `<Composition>Component.xml` and inserts Link Steps
  immediately before the ModelUnits they feed;
- `_stable_execution_order` performs a stable topological sort. It preserves
  declaration order among independent models and must reject dependency
  cycles.

Generated Python must remain importable only when the eCrops runtime is
installed, but syntax validation must not require importing eCrops.

## eCrops lifecycle assumptions

The generated Steps implement `setparameters`, `initialize`, `integrate`, and
`runstep`. Link assignments for parameters happen in `setparameters`.
Assignments for variables happen in both `initialize` and `runstep`.

Workflow ordering is significant. For every dependency, place the source
ModelUnit before the Link Step that reads its value, and place that Link Step
before its target ModelUnit. Do not use the legacy composition `ord` value as
the only source of execution order; derive dependencies from InternalLinks.

Preserve explicit previous and current state variables when Crop2ML exposes
both. Do not silently collapse them into one status value. The general
previous/current transition policy is still follow-up work.

## Testing rules

Run targeted tests after every generator, composer, mapping, or platform
contract change:

```bash
export PYCROPML_REPOSITORY=/path/to/PyCrop2ML
python -m pip install -e "$PYCROPML_REPOSITORY"
python -m pip install pytest
python -m pip install -e . --no-deps
python -m pytest tests -v
```

`tests/test_generator.py` covers ModelUnit wrappers, Workflow XML, ordering,
and differently named link ports. `tests/test_platform.py` covers plugin
registration. `tests/test_integration.py` performs the Monica end-to-end
generation when `PYCROPML_REPOSITORY` is defined.

Integration tests must copy source examples into pytest's `tmp_path`. Never
generate into `example/Monica_SoilTemp` in the PyCropML checkout, because that
modifies tracked Python, Cython, notebook, and image artifacts. Diagram
rendering is unrelated to converter validation, so the integration test may
monkeypatch `Topology.write_png` rather than require the external Graphviz
`dot` executable.

For generated artifacts, validate at least:

- every Python file compiles;
- the Workflow is well-formed XML;
- each Link Step precedes its target ModelUnit;
- ModelUnits respect InternalLink dependencies;
- mappings with different source and target names are preserved;
- declared composition outputs point to the correct status paths.

Use editable installs in CI and install this plugin with `--no-deps` after
installing the intended PyCropML checkout. Do not add machine-specific paths
or `PYTHONPATH` values to published documentation or workflows.

## Known limitations and next work

The current implementation validates code generation, not numerical
equivalence or complete execution inside the eCrops runtime. The principal
follow-up tasks are:

- map time-series weather inputs to the appropriate eCrops facilities;
- define and implement previous/current state transitions;
- execute generated Workflows in an eCrops runtime integration test;
- compare generated-model results with the source Crop2ML models;
- select and document the package license before publication.

Keep the README synchronized whenever these capabilities or limitations
change.
