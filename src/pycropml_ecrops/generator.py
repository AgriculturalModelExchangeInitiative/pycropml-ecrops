"""Generate eCrops Step classes from Crop2ML ModelUnits."""

import ast
import re
from pathlib import Path
from xml.dom import minidom
import xml.etree.ElementTree as ET

from pycropml.render_cyml import signature
from pycropml.transpiler.codeGenerator import CodeGenerator
from pycropml.transpiler.generators.pythonGenerator import PythonGenerator


TYPE_MAP = {
    "BOOLEAN": "Boolean",
    "BOOL": "Boolean",
    "DATE": "Date",
    "DATETIME": "Date",
    "DOUBLEARRAY": "Array",
    "FLOATARRAY": "Array",
    "INTARRAY": "Array",
    "INTEGERARRAY": "Array",
    "STRINGARRAY": "Array",
    "LIST": "Array",
    "STRING": "String",
}


def _safe_identifier(value):
    """Return a valid Python identifier derived from a Crop2ML name."""
    identifier = re.sub(r"\W+", "_", str(value)).strip("_")
    if not identifier:
        return "model_unit"
    if identifier[0].isdigit():
        identifier = "model_" + identifier
    return identifier


def _namespace(value):
    value = re.sub(r"(?<!^)(?=[A-Z])", "_", _safe_identifier(value))
    return value.lower()


def _attribute(variable, name, default=""):
    value = getattr(variable, name, default)
    return default if value is None else value


def _ecrops_type(variable):
    datatype = str(_attribute(variable, "datatype", "")).upper()
    if datatype in TYPE_MAP:
        return TYPE_MAP[datatype]
    if "ARRAY" in datatype:
        return "Array"
    if datatype in {"DOUBLE", "FLOAT", "INT", "INTEGER", "NUMBER"}:
        return "Number"
    return "Object"


def _default_literal(variable):
    value = _attribute(variable, "default", None)
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        return repr(value)
    normalized = {"true": "True", "false": "False", "none": "None"}
    if value.lower() in normalized:
        return normalized[value.lower()]
    try:
        return repr(ast.literal_eval(value))
    except (ValueError, SyntaxError):
        return repr(value)


class EcropsGenerator(PythonGenerator):
    """Render the algorithm as Python and expose it through ``ecrops.Step``."""

    def visit_module(self, node):
        super().visit_module(node)
        self.result.append("\n\n" + self.render_step_class(node))

    def render_step_class(self, tree=None):
        """Return the eCrops Step wrapper for the current ModelUnit."""
        if self.model is None:
            raise ValueError("EcropsGenerator requires a Crop2ML ModelUnit")

        model_name = _safe_identifier(self.model.name)
        namespace = _namespace(self.model.name)
        parameters = list(self.model.parameters)
        inputs = [item for item in self.model.inputs if item not in parameters]
        outputs = list(self.model.outputs)
        init_function = self._find_function(tree, "init_")

        lines = [
            "from ecrops.Printable import Printable",
            "from ecrops.Step import Step",
            "",
            "",
            f"class {model_name}(Step):",
            f"    \"\"\"Generated from Crop2ML ModelUnit {self.model.name}.\"\"\"",
            "",
            f"    namespace = {namespace!r}",
            "",
            "    def _model(self, status):",
            "        if not hasattr(status, self.namespace):",
            "            setattr(status, self.namespace, Printable())",
            "        model = getattr(status, self.namespace)",
            "        for section in ('parameters', 'inputs', 'states', 'rates', 'outputs'):",
            "            if not hasattr(model, section):",
            "                setattr(model, section, Printable())",
            "        return model",
            "",
        ]
        lines.extend(self._metadata_method("getparameterslist", parameters, True))
        lines.extend(self._metadata_method("getinputslist", inputs, False))
        lines.extend(self._metadata_method("getoutputslist", outputs, False, True))
        lines.extend(self._setparameters(parameters))
        lines.extend(self._initialize(init_function, inputs, outputs))
        lines.extend([
            "    def integrate(self, status):",
            "        # State transitions will be generated from explicit mapping rules.",
            "        return status",
            "",
        ])
        lines.extend(self._runstep(outputs))
        return "\n".join(lines) + "\n"

    def _metadata_method(self, method, variables, parameters=False, outputs=False):
        lines = [f"    def {method}(self):", "        return {"]
        for variable in variables:
            metadata = {
                "Description": str(_attribute(variable, "description", "")),
                "Type": _ecrops_type(variable),
                "UnitOfMeasure": str(_attribute(variable, "unit", "")),
            }
            if parameters:
                metadata["Mandatory"] = str(
                    _default_literal(variable) is None
                )
            else:
                metadata["StatusVariable"] = self._status_path(
                    variable,
                    outputs=outputs,
                )
            lines.append(f"            {variable.name!r}: {metadata!r},")
        lines.extend(["        }", ""])
        return lines

    def _setparameters(self, parameters):
        lines = [
            "    def setparameters(self, status):",
            "        model = self._model(status)",
        ]
        for variable in parameters:
            default = _default_literal(variable)
            if default is None:
                expression = f"status.allparameters[{variable.name!r}]"
            else:
                expression = (
                    f"status.allparameters.get({variable.name!r}, {default})"
                )
            lines.append(
                f"        model.parameters.{variable.name} = {expression}"
            )
        lines.extend(["        return status", ""])
        return lines

    def _initialize(self, function, inputs, outputs):
        lines = [
            "    def initialize(self, status):",
            "        model = self._model(status)",
        ]
        if function is not None:
            arguments = [
                self._value_expression(parameter.name, inputs, outputs)
                for parameter in function.params
            ]
            return_names = self._return_names(function)
            if return_names:
                targets = [
                    self._target_expression(name, outputs)
                    for name in return_names
                ]
                lines.append(
                    "        " + ", ".join(targets) + " = "
                    + function.name + "(" + ", ".join(arguments) + ")"
                )
        else:
            for variable in outputs:
                default = _default_literal(variable)
                if default is not None:
                    path = self._target_expression(variable.name, outputs)
                    lines.extend([
                        f"        if not hasattr(model.{self._section(variable, True)}, {variable.name!r}):",
                        f"            {path} = {default}",
                    ])
        lines.extend(["        return status", ""])
        return lines

    def _runstep(self, outputs):
        arguments = [
            self._value_expression(variable.name, self.model.inputs, outputs)
            for variable in self.model.inputs
        ]
        targets = [
            self._target_expression(variable.name, outputs)
            for variable in outputs
        ]
        call = f"model_{signature(self.model)}(" + ", ".join(arguments) + ")"
        lines = [
            "    def runstep(self, status):",
            "        model = self._model(status)",
        ]
        if targets:
            lines.append("        " + ", ".join(targets) + " = " + call)
        else:
            lines.append("        " + call)
        lines.extend(["        return status", ""])
        return lines

    def _status_path(self, variable, outputs=False):
        section = self._section(variable, outputs)
        return f"status.{_namespace(self.model.name)}.{section}.{variable.name}"

    @staticmethod
    def _section(variable, outputs=False):
        if hasattr(variable, "parametercategory"):
            return "parameters"
        category = str(_attribute(variable, "variablecategory", "")).lower()
        if category == "state":
            return "states"
        if category == "rate":
            return "rates"
        return "outputs" if outputs else "inputs"

    def _value_expression(self, name, inputs, outputs):
        variables = list(self.model.inputs) + list(outputs) + list(inputs)
        variable = next((item for item in variables if item.name == name), None)
        if variable is None:
            return f"model.inputs.{name}"
        return f"model.{self._section(variable)}.{name}"

    def _target_expression(self, name, outputs):
        variable = next((item for item in outputs if item.name == name), None)
        section = self._section(variable, True) if variable else "states"
        return f"model.{section}.{name}"

    @staticmethod
    def _find_function(tree, prefix):
        if tree is None:
            return None
        for node in getattr(tree, "body", []):
            if (
                getattr(node, "type", None) == "function_definition"
                and node.name.startswith(prefix)
            ):
                return node
        return None

    @staticmethod
    def _return_names(function):
        block = getattr(function, "block", [])
        if not block:
            return []
        value = getattr(block[-1], "value", None)
        if value is None:
            return []
        elements = getattr(value, "elements", None)
        if elements is not None:
            return [element.name for element in elements]
        name = getattr(value, "name", None)
        return [name] if name else []


def _model_map(composition):
    return {model.name: model for model in composition.model}


def _port(model, name, outputs=False):
    collection = model.outputs if outputs else model.inputs
    return next(item for item in collection if item.name == name)


def _split_port(reference):
    return reference.split(".", 1)


def _stable_execution_order(composition):
    """Order ModelUnits by dependencies while preserving declaration order."""
    declared = [model.name for model in composition.model]
    position = {name: index for index, name in enumerate(declared)}
    successors = {name: set() for name in declared}
    indegree = {name: 0 for name in declared}
    for link in composition.internallink:
        source, _ = _split_port(link["source"])
        target, _ = _split_port(link["target"])
        if target not in successors[source]:
            successors[source].add(target)
            indegree[target] += 1

    ready = [name for name in declared if indegree[name] == 0]
    order = []
    while ready:
        ready.sort(key=position.get)
        model = ready.pop(0)
        order.append(model)
        for target in sorted(successors[model], key=position.get):
            indegree[target] -= 1
            if indegree[target] == 0:
                ready.append(target)

    if len(order) != len(declared):
        raise ValueError("The Crop2ML composition contains a dependency cycle")
    return order


def _links_by_target(composition):
    result = {model.name: [] for model in composition.model}
    for link in composition.inputlink:
        target_model, _ = _split_port(link["target"])
        result[target_model].append(("composition", link))
    for link in composition.internallink:
        target_model, _ = _split_port(link["target"])
        result[target_model].append(("internal", link))
    return result


def _link_names(target_model):
    class_name = f"LinkInputsTo{_safe_identifier(target_model)}"
    return _namespace(class_name), class_name


def _composition_input_path(composition, port):
    return f"status.{_namespace(composition.name)}.inputs.{port}"


def _model_port_path(model, variable, outputs=False):
    section = EcropsGenerator._section(variable, outputs)
    return f"status.{_namespace(model.name)}.{section}.{variable.name}"


def _link_assignments(composition, target_model, links):
    models = _model_map(composition)
    target = models[target_model]
    assignments = []
    for kind, link in links:
        _, target_port = _split_port(link["target"])
        target_variable = _port(target, target_port)
        target_path = _model_port_path(target, target_variable)
        if kind == "composition":
            source_port = link["source"]
            if hasattr(target_variable, "parametercategory"):
                source_path = f"status.allparameters[{source_port!r}]"
                target_path = f"status.allparameters[{target_port!r}]"
                phase = "parameters"
            else:
                source_path = _composition_input_path(composition, source_port)
                phase = "variables"
        else:
            source_model, source_port = _split_port(link["source"])
            source = models[source_model]
            source_variable = _port(source, source_port, outputs=True)
            source_path = _model_port_path(source, source_variable, outputs=True)
            phase = "variables"
        assignments.append({
            "source_name": link["source"],
            "source_path": source_path,
            "target_name": link["target"],
            "target_path": target_path,
            "type": _ecrops_type(target_variable),
            "unit": str(_attribute(target_variable, "unit", "")),
            "description": str(
                _attribute(target_variable, "description", target_port)
            ),
            "phase": phase,
        })
    return assignments


def render_link_step(composition, target_model, links):
    """Return one eCrops adapter Step for links entering a ModelUnit."""
    _, class_name = _link_names(target_model)
    assignments = _link_assignments(composition, target_model, links)
    inputs = {
        item["source_name"]: {
            "Description": item["description"],
            "Type": item["type"],
            "UnitOfMeasure": item["unit"],
            "StatusVariable": item["source_path"],
        }
        for item in assignments
    }
    outputs = {
        item["target_name"]: {
            "Description": item["description"],
            "Type": item["type"],
            "UnitOfMeasure": item["unit"],
            "StatusVariable": item["target_path"],
        }
        for item in assignments
    }
    parameter_assignments = [
        item for item in assignments if item["phase"] == "parameters"
    ]
    variable_assignments = [
        item for item in assignments if item["phase"] == "variables"
    ]
    lines = [
        "\"\"\"Generated Crop2ML-to-eCrops variable mappings.\"\"\"",
        "",
        "from ecrops.Printable import Printable",
        "from ecrops.Step import Step",
        "",
        "",
        f"class {class_name}(Step):",
        f"    \"\"\"Map inputs required by {target_model}.\"\"\"",
        "",
        "    def getparameterslist(self):",
        "        return {}",
        "",
        "    def getinputslist(self):",
        f"        return {inputs!r}",
        "",
        "    def getoutputslist(self):",
        f"        return {outputs!r}",
        "",
        "    def _ensure_namespaces(self, status):",
    ]
    namespaces = {_namespace(composition.name), _namespace(target_model)}
    for kind, link in links:
        if kind == "internal":
            source_model, _ = _split_port(link["source"])
            namespaces.add(_namespace(source_model))
    for namespace in sorted(namespaces):
        lines.extend([
            f"        if not hasattr(status, {namespace!r}):",
            f"            status.{namespace} = Printable()",
            f"        model = status.{namespace}",
            "        for section in ('parameters', 'inputs', 'states', 'rates', 'outputs'):",
            "            if not hasattr(model, section):",
            "                setattr(model, section, Printable())",
        ])
    lines.extend(["        return status", ""])
    lines.extend([
        "    def setparameters(self, status):",
        "        self._ensure_namespaces(status)",
    ])
    for item in parameter_assignments:
        lines.append(f"        {item['target_path']} = {item['source_path']}")
    lines.extend(["        return status", ""])
    lines.extend([
        "    def initialize(self, status):",
        "        self._ensure_namespaces(status)",
    ])
    for item in variable_assignments:
        lines.append(f"        {item['target_path']} = {item['source_path']}")
    lines.extend(["        return status", ""])
    lines.extend([
        "    def integrate(self, status):",
        "        return status",
        "",
        "    def runstep(self, status):",
        "        self._ensure_namespaces(status)",
    ])
    for item in variable_assignments:
        lines.append(f"        {item['target_path']} = {item['source_path']}")
    lines.extend(["        return status", ""])
    return "\n".join(lines)


def generate_link_steps(composition, target_package, component_name):
    """Target hook writing adapter Steps required by the composition."""
    destination = Path(target_package)
    for target_model, links in _links_by_target(composition).items():
        if not links:
            continue
        module_name, _ = _link_names(target_model)
        (destination / f"{module_name}.py").write_text(
            render_link_step(composition, target_model, links),
            encoding="utf-8",
        )


class EcropsComposer(CodeGenerator):
    """Generate an eCrops Workflow XML from a Crop2ML composition."""

    def __init__(self, tree, model=None, name=None):
        super().__init__()
        self.tree = tree
        self.model = model
        self.name = name

    def visit_module(self, node):
        self.write(self.build_workflow())

    def build_workflow(self):
        if self.model is None:
            raise ValueError("EcropsComposer requires a Crop2ML composition")
        composition = self.model
        package = Path(composition.path).name.replace("-", "_")
        root = ET.Element("Workflows")
        driving = ET.SubElement(root, "DrivingVariables")
        parameters = [
            item for item in composition.inputs
            if hasattr(item, "parametercategory")
        ]
        variables = [item for item in composition.inputs if item not in parameters]
        for variable in variables:
            ET.SubElement(driving, "DrivingVariable", {
                "name": variable.name,
                "description": str(_attribute(variable, "description", "")),
                "unitofmeasure": str(_attribute(variable, "unit", "")),
                "type": _ecrops_type(variable).lower(),
            })

        init = ET.SubElement(root, "Init")
        namespace = _namespace(composition.name)
        ET.SubElement(init, "Variable", {
            "name": namespace, "env": "locals", "source": "Printable()",
        })
        ET.SubElement(init, "Variable", {
            "name": f"{namespace}.inputs",
            "env": "locals",
            "source": "Printable()",
        })
        ET.SubElement(init, "Variable", {
            "name": "allparameters", "env": "locals", "source": "allparameters",
        })
        for variable in variables:
            ET.SubElement(init, "Variable", {
                "name": f"{namespace}.inputs.{variable.name}",
                "source": f"drivingVariables[{variable.name!r}]",
            })

        workflow = ET.SubElement(root, "Workflow", {
            "name": composition.name, "run": "ON",
        })
        links_by_target = _links_by_target(composition)
        models = _model_map(composition)
        for model_name in _stable_execution_order(composition):
            links = links_by_target[model_name]
            if links:
                module_name, class_name = _link_names(model_name)
                ET.SubElement(workflow, "Step").text = (
                    f"{package}.{module_name}|{class_name}"
                )
            model = models[model_name]
            ET.SubElement(workflow, "Step").text = (
                f"{package}.{signature(model)}|{_safe_identifier(model.name)}"
            )

        output = ET.SubElement(workflow, "Output")
        for link in composition.outputlink:
            source_model, source_port = _split_port(link["source"])
            model = models[source_model]
            variable = _port(model, source_port, outputs=True)
            ET.SubElement(output, "Variable", {
                "name": link["target"],
                "source": _model_port_path(model, variable, outputs=True),
                "description": str(_attribute(variable, "description", "")),
            })

        rough = ET.tostring(root, encoding="utf-8")
        return minidom.parseString(rough).toprettyxml(indent="    ")
