import streamlit as st

from ragflow_core.validation import json_object, InputError, require_name
from ragflow_core.workflows import normalize_dsl, put_node, set_edges, remove_node
from ragflow_core.operations import OPERATIONS
from .common import json_text, object_input, confirm_delete
from .management import show_result


def render(api):
    st.header("Workflow editor")
    st.caption("Edit nodes, parameters, and connections; save, publish, or test the same workflow on RAGFlow.")
    with st.expander("Load a workflow or template", expanded="workflow_draft" not in st.session_state):
        source = st.selectbox("Load from", ["Existing workflow", "Builtin pipeline", "Import JSON", "New blank draft"])
        identifier = st.text_input("Workflow or pipeline ID") if source in {"Existing workflow", "Builtin pipeline"} else ""
        upload = st.file_uploader("Workflow JSON file", type=["json"]) if source == "Import JSON" else None
        if st.button("Load draft"):
            if source == "Existing workflow":
                definition = api.request("GET", OPERATIONS["Workflows & pipelines:get"].resource({"canvas_id": identifier}))
                draft = normalize_dsl(definition)
            elif source == "Builtin pipeline":
                draft = normalize_dsl(api.request("GET", OPERATIONS["Workflows & pipelines:pipeline"].resource({"pipeline_id": identifier})))
            elif source == "Import JSON":
                if not upload:
                    raise InputError("Select a workflow JSON file.")
                draft = normalize_dsl(json_object(upload.getvalue().decode("utf-8")))
            else:
                draft = {"components": {}, "graph": {"nodes": [], "edges": []}}
            st.session_state["workflow_draft"] = draft
            st.session_state["workflow_revision"] = st.session_state.get("workflow_revision", 0) + 1
            st.session_state["workflow_target"] = identifier if source == "Existing workflow" else ""
            st.rerun()
    if "workflow_draft" not in st.session_state:
        return
    draft = st.session_state["workflow_draft"]
    revision = st.session_state["workflow_revision"]
    if st.button("Load component catalog"):
        st.session_state["workflow_catalog"] = api.request("GET", "/components")
    if "workflow_catalog" in st.session_state:
        with st.expander("Available component inputs and outputs"):
            st.json(st.session_state["workflow_catalog"])
    nodes = draft["components"]
    st.dataframe([{"id": key, "component": value.get("obj", {}).get("component_name", ""),
                   "next": ", ".join(value.get("downstream", []))} for key, value in nodes.items()], width="stretch")
    selected = st.selectbox("Node to edit", ["Add new node", *nodes])
    existing = nodes.get(selected, {})
    with st.form(f"workflow_node:{revision}:{selected}"):
        node_id = st.text_input("Node ID", "" if selected == "Add new node" else selected,
                                disabled=selected != "Add new node")
        component_name = st.text_input("Component type", existing.get("obj", {}).get("component_name", ""))
        params = object_input("Component parameters (JSON)", existing.get("obj", {}).get("params", {}),
                              f"workflow_params:{revision}:{selected}")
        save_node = st.form_submit_button("Apply node to draft")
    if save_node:
        st.session_state["workflow_draft"] = put_node(draft, node_id, component_name, json_object(params))
        st.session_state["workflow_revision"] += 1
        st.rerun()
    if selected != "Add new node" and confirm_delete("Remove node from draft", "workflow_node:" + selected):
        st.session_state["workflow_draft"] = remove_node(draft, selected)
        st.session_state["workflow_revision"] += 1
        st.rerun()
    with st.expander("Connections", expanded=True):
        st.caption("Use node IDs above. Source/target handles preserve branches and tool connections.")
        edges = draft["graph"].get("edges", [])
        rows = [{key: edge.get(key, "") for key in ["id", "source", "target", "sourceHandle", "targetHandle"]}
                for edge in edges] or [{"id": "", "source": "", "target": "", "sourceHandle": "start", "targetHandle": "end"}]
        with st.form(f"workflow_edges:{revision}"):
            changes = st.data_editor(rows, num_rows="dynamic", key=f"workflow_edges_editor:{revision}")
            apply_edges = st.form_submit_button("Apply connections to draft")
        if apply_edges:
            # Merge edited columns into existing edges, preserving extra branch metadata.
            by_id = {edge.get("id"): edge for edge in edges}
            merged = [{**by_id.get(edge.get("id"), {}), **edge} for edge in changes]
            st.session_state["workflow_draft"] = set_edges(draft, merged)
            st.session_state["workflow_revision"] += 1
            st.rerun()
    with st.expander("Complete DSL / advanced variables"):
        with st.form(f"workflow_raw:{revision}"):
            raw = st.text_area("Complete DSL", json_text(draft), height=300)
            if st.form_submit_button("Apply complete DSL to draft"):
                st.session_state["workflow_draft"] = normalize_dsl(json_object(raw))
                st.session_state["workflow_revision"] += 1
                st.rerun()
    st.download_button("Export draft", json_text(draft), "workflow.json", "application/json")
    with st.form("save_workflow"):
        target = st.text_input("Existing workflow ID (blank creates a new one)", key="workflow_target")
        title = st.text_input("Workflow title")
        description = st.text_area("Description")
        category = st.selectbox("Workflow kind", ["agent_canvas", "dataflow_canvas"])
        save = st.form_submit_button("Save draft to RAGFlow")
    if save:
        if not draft["components"]:
            raise InputError("Add at least one component before saving.")
        body = {"title": require_name(title), "description": description, "dsl": draft}
        if target.strip():
            path = OPERATIONS["Workflows & pipelines:update"].resource({"canvas_id": target})
            result = api.request("PUT", path, body=body)
        else:
            result = api.request("POST", "/agents", body={**body, "canvas_category": category})
        st.success("Workflow saved. Use Workflows & pipelines to run it, publish versions, or bind it to a dataset.")
        show_result(result, "workflow_saved")
