"""Canonical DSL editing without depending on a JavaScript graph editor."""
from copy import deepcopy
import json

from .validation import InputError


NODE_TYPES = {
    "Begin": "beginNode", "File": "fileNode", "Agent": "agentNode", "Tool": "toolNode",
    "Message": "messageNode", "Parser": "parserNode", "Tokenizer": "tokenizerNode",
    "GeneralChunker": "chunkerNode", "TokenChunker": "chunkerNode", "TitleChunker": "chunkerNode",
    "ManualChunker": "chunkerNode", "Extractor": "contextNode", "Compiler": "compilationNode",
    "Retrieval": "retrievalNode", "Categorize": "categorizeNode", "ScoredSwitch": "scoredSwitchNode",
    "Switch": "switchNode", "Note": "noteNode", "Iteration": "iterationNode",
    "IterationStart": "iterationStartNode", "Loop": "loopNode", "LoopStart": "loopStartNode",
    "ExitLoop": "exitLoopNode", "DataOperations": "dataOperationsNode", "ListOperations": "listOperationsNode",
    "VariableAssigner": "variableAssignerNode", "VariableAggregator": "variableAggregatorNode",
}


def normalize_dsl(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError as error:
            raise InputError("Workflow DSL must contain valid JSON.") from error
    if not isinstance(value, dict):
        raise InputError("Workflow DSL must be an object.")
    if "dsl" in value:
        return normalize_dsl(value["dsl"])
    result = deepcopy(value)
    graph = result.setdefault("graph", {"nodes": [], "edges": []})
    if not isinstance(graph, dict) or not isinstance(graph.get("nodes", []), list) or not isinstance(graph.get("edges", []), list):
        raise InputError("Workflow graph must contain node and edge lists.")
    components = result.setdefault("components", {})
    if not isinstance(components, dict):
        raise InputError("Workflow components must be an object.")
    # Canonical frontend exports may have graph metadata without execution components.
    for node in graph.get("nodes", []):
        identifier = node.get("id")
        data = node.get("data", {})
        if identifier and identifier not in components:
            components[identifier] = {"obj": {"component_name": data.get("label", ""),
                                               "params": data.get("form", {})},
                                      "upstream": [], "downstream": []}
    if graph.get("edges") and not value.get("components"):
        result = set_edges(result, graph["edges"])
    return result


def put_node(dsl, node_id, component_name, params):
    if not node_id.strip() or not component_name.strip():
        raise InputError("Node ID and component type are required.")
    result = normalize_dsl(dsl)
    component = result["components"].setdefault(node_id, {"upstream": [], "downstream": []})
    component.setdefault("obj", {}).update(component_name=component_name, params=params)
    nodes = result["graph"].setdefault("nodes", [])
    node = next((node for node in nodes if node.get("id") == node_id), None)
    if node is None:
        node = {"id": node_id, "type": NODE_TYPES.get(component_name, "ragNode"),
                "position": {"x": 50 + len(nodes) * 240, "y": 200}}
        nodes.append(node)
    node.setdefault("data", {}).update(label=component_name, name=node_id, form=params)
    return result


def set_edges(dsl, edges):
    # Do not normalize recursively: normalization itself can call set_edges.
    result = deepcopy(dsl)
    components = result.setdefault("components", {})
    prepared = []
    for index, edge in enumerate(edges):
        source, target = edge.get("source"), edge.get("target")
        if not source and not target:
            continue
        if source not in components or target not in components:
            raise InputError("Every connection must reference existing node IDs.")
        prepared.append({**edge, "id": edge.get("id") or f"edge-{index}-{source}-{target}",
                         "sourceHandle": edge.get("sourceHandle") or "start",
                         "targetHandle": edge.get("targetHandle") or "end"})
    for component in components.values():
        component["upstream"], component["downstream"] = [], []
    for edge in prepared:
        upstream = components[edge["target"]]["upstream"]
        downstream = components[edge["source"]]["downstream"]
        if edge["source"] not in upstream:
            upstream.append(edge["source"])
        if edge["target"] not in downstream:
            downstream.append(edge["target"])
    result.setdefault("graph", {})["edges"] = prepared
    return result


def remove_node(dsl, node_id):
    result = normalize_dsl(dsl)
    result["components"].pop(node_id, None)
    result["graph"]["nodes"] = [node for node in result["graph"].get("nodes", []) if node.get("id") != node_id]
    edges = [edge for edge in result["graph"].get("edges", [])
             if node_id not in {edge.get("source"), edge.get("target")}]
    return set_edges(result, edges)
