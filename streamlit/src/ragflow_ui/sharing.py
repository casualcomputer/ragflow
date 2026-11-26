"""Shared chat/agent pages use beta tokens, never the owner's login/API key."""
import html
from urllib.parse import urlencode, quote

import streamlit as st

from ragflow_core.http import FrontendAPI, BackendError, validate_url
from ragflow_core.validation import InputError, require_name


def build_share_url(app_url, backend_url, resource_id, kind, beta, release=False):
    if kind not in {"chat", "agent"}:
        raise InputError("Choose chat or agent.")
    return validate_url(app_url) + "/?" + urlencode({
        "shared_id": require_name(resource_id), "kind": kind,
        "backend": validate_url(backend_url), "auth": require_name(beta),
        "release": "true" if release else "false",
    })


def render(api):
    st.header("Sharing & embeds")
    st.caption("Create a shared Streamlit chat or agent page, or embed it in another site.")
    if st.button("Load sharing keys"):
        st.session_state["sharing_keys"] = api.request("GET", "/system/tokens")
    with st.form("sharing_key"):
        name = st.text_input("New sharing key name")
        if st.form_submit_button("Create sharing key"):
            api.request("POST", "/system/tokens", body={"name": name})
            st.session_state["sharing_keys"] = api.request("GET", "/system/tokens")
    keys = st.session_state.get("sharing_keys", [])
    choices = {str(index): item for index, item in enumerate(keys) if item.get("beta")}
    if not choices:
        st.info("Load or create a key to generate a shared page.")
        return
    selected = st.selectbox("Sharing key", list(choices),
                            format_func=lambda index: choices[index].get("name") or "Key " + str(int(index) + 1))
    key = choices[selected]
    with st.form("sharing_link"):
        app_url = st.text_input("Public Streamlit app URL", "http://localhost:8501")
        kind = st.selectbox("Share", ["chat", "agent"])
        resource_id = st.text_input("Chat assistant or agent ID")
        release = st.checkbox("Use published agent version")
        if st.form_submit_button("Generate share link"):
            st.session_state["sharing_link"] = build_share_url(app_url, api.base_url, resource_id, kind, key["beta"], release)
    if "sharing_link" in st.session_state:
        link = st.session_state["sharing_link"]
        st.code(link, language=None)
        st.link_button("Open shared page", link)
        st.code(f'<iframe src="{html.escape(link, quote=True)}" width="100%" height="700" title="RAGFlow assistant"></iframe>', language="html")
    confirmed = st.checkbox("Confirm revoke selected sharing key")
    if st.button("Revoke selected sharing key", disabled=not confirmed):
        api.request("DELETE", "/system/tokens/" + quote(key["token"], safe=""))
        st.session_state.pop("sharing_link", None)
        st.session_state["sharing_keys"] = api.request("GET", "/system/tokens")
        st.rerun()


def public_page():
    st.set_page_config(page_title="Shared RAGFlow assistant", page_icon="💬")
    st.title("Shared RAGFlow assistant")
    params = st.query_params
    try:
        kind = params.get("kind", "chat")
        if kind not in {"chat", "agent"}:
            raise InputError("Invalid shared assistant type.")
        beta = require_name(params.get("auth", ""))
        backend = validate_url(params.get("backend", ""))
        resource = require_name(params.get("shared_id", ""))
        api = FrontendAPI(backend, beta)
        scope = (backend, resource, kind, beta, params.get("release"))
        if st.session_state.get("public_scope") != scope:
            st.session_state["public_history"] = []
            st.session_state["public_session_id"] = None
            st.session_state["public_scope"] = scope
        if st.button("New conversation"):
            st.session_state["public_history"] = []
            st.session_state["public_session_id"] = None
        history = st.session_state["public_history"]
        for message in history:
            with st.chat_message(message["role"]):
                st.write(message["content"])
                if message.get("reference"):
                    with st.expander("Sources"):
                        st.json(message["reference"])
        question = st.chat_input("Ask a question")
        if question:
            path = ("/chatbots/" if kind == "chat" else "/agentbots/") + quote(resource, safe="") + "/completions"
            body = {"question": question, "stream": True}
            if kind == "agent":
                body["query"] = question
                body["release"] = params.get("release") == "true"
            if st.session_state["public_session_id"]:
                body["session_id"] = st.session_state["public_session_id"]
            with st.chat_message("user"):
                st.write(question)
            with st.chat_message("assistant"):
                output = st.empty()
                answer = ""
                reference = None
                for event in api.events("POST", path, body=body):
                    data = event.get("data", event) if isinstance(event, dict) else {}
                    if not isinstance(data, dict):
                        continue
                    session_id = data.get("session_id")
                    if session_id:
                        st.session_state["public_session_id"] = session_id
                    reference = data.get("reference") or reference
                    content = data.get("answer") or data.get("content")
                    if content:
                        answer = content
                        output.write(answer)
                if reference:
                    with st.expander("Sources"):
                        st.json(reference)
                history.extend([{"role": "user", "content": question},
                                {"role": "assistant", "content": answer, "reference": reference}])
    except (BackendError, InputError) as error:
        st.error(str(error))
