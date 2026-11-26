"""Functional forms for the original frontend's management APIs."""
import json
from importlib.resources import files as resource_files
from copy import deepcopy

import streamlit as st

from ragflow_core.http import Download
from ragflow_core.operations import OPERATIONS, ManagementService
from ragflow_core.validation import InputError, json_object
from .common import json_text


GUIDES = {
    "Models & providers": "Setup order: list providers → add provider if needed → create provider instance with credentials → add model → inspect available model IDs → set default models.",
    "Connectors": "Create a source with its provider configuration, test it, then sync it to a dataset using the dataset ID. Use the logs to check sync progress.",
    "Workflows & pipelines": "Browse templates and components, create or edit a workflow, test it, then publish a version. For ingestion, bind its pipeline ID and published version ID in Dataset configuration.",
    "MCP servers": "Add a server URL, transport type, headers, and variables. Test the server to discover tools before using it in an agent.",
    "Files & versions": "Browse by parent folder ID. Upload or create folders, link files to datasets, and use folder changes to prepare version snapshots.",
    "Account & team": "Use Sign in for account actions if your server restricts API keys. Team invitations and permissions are enforced by RAGFlow.",
    "Administration": "Uses the separate RAGFlow admin service and an administrator login. Tenant credentials are never sent to this service automatically.",
}


def sensitive(name):
    return any(word in name.lower() for word in ("password", "api_key", "secret", "token", "credential", "authorization"))


def mask(value):
    if isinstance(value, dict):
        return {key: "••••••" if sensitive(key) and item else mask(item)
                for key, item in value.items()}
    if isinstance(value, list):
        return [mask(item) for item in value]
    return value


def fields(values, prefix):
    result = {}
    for name, default in values.items():
        title = name.replace("_", " ").title()
        key = prefix + ":" + name
        if isinstance(default, bool):
            result[name] = st.checkbox(title, default, key=key)
        elif isinstance(default, (int, float)):
            result[name] = st.number_input(title, value=default, key=key)
        elif isinstance(default, dict) and default:
            with st.expander(title):
                result[name] = ("__fields__", fields(default, key))
        elif isinstance(default, (dict, list)):
            result[name] = ("__json__", st.text_area(title + " (JSON)", json_text(default), key=key))
        else:
            result[name] = st.text_input(title, default or "", key=key,
                                         type="password" if sensitive(name) else "default")
    return result


def parse_fields(values):
    result = {}
    for key, value in values.items():
        if isinstance(value, tuple) and value[0] == "__fields__":
            result[key] = parse_fields(value[1])
        elif isinstance(value, tuple) and value[0] == "__json__":
            try:
                result[key] = json.loads(value[1])
            except ValueError as error:
                raise InputError(f"{key.replace('_', ' ').title()} must contain valid JSON.") from error
        else:
            result[key] = value
    return result


def show_result(result, key):
    if isinstance(result, Download):
        st.download_button("Download result", result.content, result.filename,
                           result.content_type, key=key + ":download")
        if result.content_type.startswith("image/"):
            st.image(result.content)
        elif result.content_type.startswith("audio/"):
            st.audio(result.content, format=result.content_type)
        elif result.content_type.startswith("text/"):
            st.code(result.content.decode("utf-8", errors="replace"))
        return
    reveal = st.checkbox("Reveal sensitive response fields", key=key + ":reveal")
    display = result if reveal else mask(result)
    st.json(display)
    st.download_button("Export result", json_text(display), "result.json", "application/json", key=key + ":export")
    if isinstance(result, dict):
        url = result.get("authorization_url")
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            st.link_button("Continue authorization in your browser", url)


def render(api, group):
    st.header(group)
    if group in GUIDES:
        st.info(GUIDES[group])
    operations = [op for op in OPERATIONS.values() if op.group == group]
    op_id = st.selectbox("Action", [op.id for op in operations],
                         format_func=lambda identifier: OPERATIONS[identifier].title,
                         key="management:action:" + group)
    operation = OPERATIONS[op_id]
    if operation.description:
        st.caption(operation.description)
    preset_body = deepcopy(operation.body)
    preset_name = "Custom"
    if op_id == "Connectors:create":
        presets = json.loads(resource_files("ragflow_core").joinpath("connector_presets.json").read_text())
        preset_name = st.selectbox("Source configuration preset", ["Custom", *presets])
        if preset_name != "Custom":
            preset_body.update(presets[preset_name])
    prefix = "operation:" + op_id + ":" + preset_name
    json_mode = st.checkbox("Edit complete request as JSON", key=prefix + ":json_mode") if operation.body is not None else False
    with st.form(prefix + ":form"):
        parameters = {}
        known = st.session_state.get("resource_ids:" + group, {})
        for name in operation.parameters:
            parameters[name] = st.text_input(name.replace("_", " ").title(), known.get(name, ""),
                                             type="password" if sensitive(name) else "default",
                                             key=prefix + ":path:" + name)
        query = fields(operation.query, prefix + ":query")
        body = None
        if operation.body is not None:
            if json_mode:
                body = st.text_area("Request JSON", json_text(preset_body), height=240, key=prefix + ":body")
            else:
                body = fields(preset_body, prefix + ":body")
        uploads = st.file_uploader("Files", accept_multiple_files=True, key=prefix + ":upload") if operation.upload else None
        confirmed = True
        if operation.method == "DELETE" or operation.destructive:
            confirmed = st.checkbox("Confirm " + operation.title.lower(), key=prefix + ":confirm")
        submit = st.form_submit_button(operation.title)
    if submit:
        if not confirmed:
            raise InputError("Confirm the selected action before applying it.")
        parsed_body = json_object(body) if json_mode else parse_fields(body) if body is not None else None
        parsed_query = {key: value for key, value in parse_fields(query).items() if value != ""}
        files = None
        if operation.upload:
            if not uploads:
                raise InputError("Select files to upload.")
            files = [("file", (file.name, file.getvalue())) for file in uploads]
        service = ManagementService(api)
        result_key = prefix + ":result"
        # Clear prior success before executing, so failure cannot display stale success.
        st.session_state.pop(result_key, None)
        with st.status(operation.title + "…", expanded=True) as status:
            result = service.execute(op_id, parameters=parameters, body=parsed_body,
                                     query=parsed_query, files=files)
            if operation.stream:
                output = st.empty()
                events = []
                for event in result:
                    events.append(event)
                    output.json(mask(event))
                result = events
            status.update(label="Completed", state="complete", expanded=False)
        st.session_state.setdefault("resource_ids:" + group, {}).update(
            {name: value for name, value in parameters.items() if not sensitive(name)}
        )
        st.session_state[result_key] = result
    result_key = prefix + ":result"
    if result_key in st.session_state:
        show_result(st.session_state[result_key], prefix)
