import streamlit as st

from ragflow_core import DocumentService
from ragflow_core.validation import json_object, require_name
from .sources import references
from .common import ( record, json_text, object_input, confirm_delete,
                     saved_messages, lines, choose, choose_many)


def create_assistant(service, datasets, kind):
    if kind == "chat":
        with st.expander("Create chat assistant"):
            dataset_page = st.number_input("Knowledge dataset page", 1, step=1)
            choices = datasets.list(page=dataset_page)
            with st.form("create_chat"):
                name = st.text_input("Assistant name")
                selected = choose_many("Knowledge datasets", choices)
                if st.form_submit_button("Create assistant"):
                    service.create_chat(name, [d.id for d in selected])
                    st.rerun()
    else:
        with st.expander("Import agent"):
            st.caption("Import the DSL from a RAGFlow agent export. The backend validates its components.")
            uploaded = st.file_uploader("Agent JSON", type=["json"])
            with st.form("create_agent"):
                title = st.text_input("Agent title")
                description = st.text_area("Agent description")
                text = st.text_area("Agent DSL (JSON)", "{}", height=180)
                if st.form_submit_button("Import agent"):
                    data = json_object(uploaded.getvalue().decode("utf-8") if uploaded else text)
                    dsl = data.get("dsl", data)
                    service.create_agent(title or data.get("title", ""), dsl, description)
                    st.rerun()


def chat_settings(service, assistant):
    prefix = f"chat:{assistant.id}"
    prompt_values = record(assistant.prompt_config) or {}
    prompt_keys = {"system", "prologue", "empty_response", "quote", "refine_multiturn", "keyword"}
    with st.expander("Assistant configuration"):
        with st.form(prefix + ":settings"):
            name = st.text_input("Name", assistant.name)
            datasets = st.text_area("Dataset IDs (one per line)", "\n".join(assistant.dataset_ids))
            model = st.text_input("Chat model ID", assistant.llm_id or "")
            llm = object_input("Model parameters (JSON)", assistant.llm_setting, prefix + ":llm")
            system = st.text_area("System prompt", prompt_values.get("system", ""), height=180)
            prologue = st.text_area("Opening message", prompt_values.get("prologue", ""))
            empty = st.text_input("Response when no knowledge is found", prompt_values.get("empty_response", ""))
            quote = st.checkbox("Show source citations", value=bool(prompt_values.get("quote", True)))
            refine = st.checkbox("Refine multi-turn questions", value=bool(prompt_values.get("refine_multiturn", True)))
            keyword = st.checkbox("Extract keywords", value=bool(prompt_values.get("keyword", False)))
            prompt = object_input("Additional prompt options (JSON)",
                                  {key: value for key, value in prompt_values.items() if key not in prompt_keys},
                                  prefix + ":prompt")
            threshold = st.slider("Assistant similarity threshold", 0.0, 1.0,
                                  float(assistant.similarity_threshold))
            weight = st.slider("Assistant vector weight", 0.0, 1.0,
                               float(assistant.vector_similarity_weight))
            top_n = st.number_input("Context chunks", 1, 100, int(assistant.top_n))
            top_k = st.number_input("Retrieval candidates", 1, 10000, int(assistant.top_k))
            rerank = st.text_input("Assistant reranker ID", assistant.rerank_id or "")
            if st.form_submit_button("Save assistant"):
                service.update_chat(assistant, {"name": require_name(name),
                    "dataset_ids": lines(datasets), "llm_id": model or None,
                    "llm_setting": json_object(llm), "prompt_config": {
                        **json_object(prompt), "system": system, "prologue": prologue,
                        "empty_response": empty, "quote": quote,
                        "refine_multiturn": refine, "keyword": keyword},
                    "similarity_threshold": threshold, "vector_similarity_weight": weight,
                    "top_n": top_n, "top_k": top_k, "rerank_id": rerank})
                st.rerun()
        st.download_button("Export assistant configuration", json_text(assistant),
                           f"chat-{assistant.id}.json", "application/json")


def agent_settings(service, assistant):
    prefix = f"agent:{assistant.id}"
    with st.expander("Agent configuration"):
        if not st.checkbox("Load agent definition", key=prefix + ":load"):
            return
        agent = service.client.get_agent(assistant.id)
        st.caption("Edit and export the original agent DSL. Visual graph authoring remains in RAGFlow.")
        with st.form(prefix + ":settings"):
            title = st.text_input("Agent title", getattr(agent, "title", "") or "")
            description = st.text_area("Description", agent.description or "")
            dsl = object_input("Workflow DSL (JSON)", agent.dsl, prefix + ":dsl")
            if st.form_submit_button("Save agent definition"):
                service.update_agent(agent.id, title, description, json_object(dsl))
                st.rerun()
        st.download_button("Export agent", json_text(agent), f"agent-{agent.id}.json", "application/json")


def session_controls(service, assistant, kind, local, key):
    prefix = f"sessions:{kind}:{assistant.id}"
    left, right = st.columns([1, 3])
    if left.button("New session"):
        local[key] = {"session": service.start(assistant), "messages": []}
    with st.expander("Saved conversations"):
        page = st.number_input("Conversation page", 1, step=1, key=prefix + ":page")
        sessions = service.sessions(assistant, page)
        if sessions:
            selected = choose("Saved session", sessions, key=prefix + ":selected")
            if st.button("Resume conversation", key=prefix + ":resume"):
                local[key] = {"session": selected, "messages": saved_messages(selected)}
            if confirm_delete("Delete saved conversation", prefix + ":" + selected.id):
                service.delete_session(assistant, selected.id)
                if key in local and local[key]["session"].id == selected.id:
                    del local[key]
                st.rerun()
        else:
            st.caption("No saved conversations on this page.")
    state = local.get(key)
    if state:
        right.caption("Session: " + state["session"].id)
        with st.expander("Current conversation"):
            st.download_button("Export conversation", json_text(state["messages"]),
                               f"conversation-{state['session'].id}.json", "application/json")
            if kind == "chat":
                with st.form(prefix + ":rename:" + state["session"].id):
                    name = st.text_input("Conversation name", state["session"].name)
                    if st.form_submit_button("Rename conversation"):
                        service.rename_session(state["session"], name)
                        st.rerun()
    return state


def render(service, datasets, kind, api=None):
    st.header("Chat" if kind == "chat" else "Agents")
    create_assistant(service, datasets, kind)
    page = st.number_input("Assistant page", 1, step=1)
    assistants = service.list(kind, page)
    if not assistants:
        st.info("No assistants on this page. Create or import one to get started.")
        return
    assistant = choose("Assistant", assistants)
    key = (kind, assistant.id)
    local = st.session_state.setdefault("conversations", {})
    if kind == "chat":
        chat_settings(service, assistant)
    else:
        agent_settings(service, assistant)
    with st.expander("Delete assistant" if kind == "chat" else "Delete agent"):
        if confirm_delete("Delete assistant" if kind == "chat" else "Delete agent",
                          f"{kind}:{assistant.id}"):
            service.delete(kind, assistant.id)
            local.pop(key, None)
            st.rerun()
    state = session_controls(service, assistant, kind, local, key)
    if state is None:
        st.info("Start a new session or resume a saved conversation.")
        return
    attachments = state.setdefault("attachments", [])
    if kind == "agent" and api is not None:
        with st.expander("Attachments"):
            uploads = st.file_uploader("Agent input files", accept_multiple_files=True,
                                       key=f"agent_attachments:{assistant.id}:{state['session'].id}")
            if st.button("Upload input files", disabled=not uploads):
                from ragflow_core.operations import OPERATIONS
                path = OPERATIONS["Conversation tools:upload"].resource({"canvas_id": assistant.id})
                result = api.request("POST", path, files=[("file", (file.name, file.getvalue())) for file in uploads])
                attachments.extend(result if isinstance(result, list) else [result])
            if attachments:
                st.json(attachments)
                if st.button("Clear input files"):
                    attachments.clear()
                    st.rerun()
    inputs_text = st.text_area("Begin inputs (JSON)", "{}", key=f"agent_inputs:{assistant.id}") if kind == "agent" else "{}"
    release = st.checkbox("Use published agent version", key=f"agent_release:{assistant.id}") if kind == "agent" else None
    run_inputs = st.button("Run agent with Begin inputs") if kind == "agent" else False
    thinking = None
    if kind == "chat":
        mode = st.selectbox("Thinking mode", ["Naive", "Agentic"], key=f"thinking:{assistant.id}")
        thinking = "enabled" if mode == "Agentic" else "disabled"
    documents = DocumentService(datasets)
    for index, message in enumerate(state["messages"]):
        with st.chat_message(message["role"]):
            st.write(message["content"])
            if message.get("reference"):
                references(message["reference"], documents,
                           key=f"conversation:{kind}:{state['session'].id}:{index}")
    question = st.chat_input("Ask a question")
    if question or run_inputs:
        inputs = json_object(inputs_text)
        with st.chat_message("user"):
            st.write(question or "Run with Begin inputs")
        with st.chat_message("assistant"):
            output = st.empty()
            answer, reference = "", None
            for message in service.ask(state["session"], question or "", inputs=inputs or None,
                                       release=release, files=attachments or None, thinking=thinking):
                answer = getattr(message, "content", "") or answer
                reference = record(getattr(message, "reference", None)) or reference
                output.write(answer)
            if reference:
                references(reference, documents,
                           key=f"conversation:{kind}:{state['session'].id}:{len(state['messages']) + 1}")
        state["messages"].extend([
            {"role": "user", "content": question or "Run with Begin inputs"},
            {"role": "assistant", "content": answer, "reference": reference},
        ])
