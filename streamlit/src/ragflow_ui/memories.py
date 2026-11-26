import streamlit as st

from .common import record, json_text, object_input, confirm_delete, choose
from ragflow_core.validation import json_object


def render(service):
    st.header("Memory")
    with st.expander("Create memory"):
        with st.form("create_memory"):
            name = st.text_input("Memory name")
            st.caption("Raw memory is always included.")
            types = st.multiselect("Additional memory types", ["semantic", "episodic", "procedural"])
            embedding = st.text_input("Embedding model ID")
            model = st.text_input("Chat model ID")
            if st.form_submit_button("Create memory"):
                service.create(name, ["raw", *types], embedding, model)
                st.rerun()
    page = st.number_input("Memory page", 1, step=1)
    keywords = st.text_input("Search memories")
    result = service.list(page, keywords)
    st.caption(f"{result['total_count']} memories")
    memories = result["memory_list"]
    if not memories:
        st.info("No memories on this page.")
        return
    memory = choose("Memory", memories)
    prefix = f"memory:{memory.id}"
    with st.expander("Memory configuration"):
        if st.checkbox("Load full configuration", key=prefix + ":load"):
            config = record(memory.get_config())
            fields = {key: config[key] for key in [
                "name", "description", "permissions", "memory_size", "forgetting_policy",
                "temperature", "system_prompt", "user_prompt"
            ] if key in config}
            with st.form(prefix + ":config"):
                text = object_input("Memory settings (JSON)", fields, prefix + ":settings")
                if st.form_submit_button("Save memory settings"):
                    service.update(memory, json_object(text))
                    st.rerun()
            st.download_button("Export memory configuration", json_text(config),
                               f"memory-{memory.id}.json", "application/json")
    with st.expander("Messages", expanded=True):
        messages_page = st.number_input("Message page", 1, step=1, key=prefix + ":message_page")
        filter_text = st.text_input("Filter memory messages", key=prefix + ":filter")
        if st.button("Load messages", key=prefix + ":messages"):
            st.json(record(service.messages(memory, messages_page, filter_text)))
        with st.form(prefix + ":search"):
            query = st.text_input("Semantic search query")
            search = st.form_submit_button("Search memory")
        if search:
            st.json(record(service.search(memory.id, query)))
        with st.form(prefix + ":append"):
            agent_id = st.text_input("Agent ID")
            session_id = st.text_input("Session ID")
            user_input = st.text_area("User input")
            response = st.text_area("Agent response")
            if st.form_submit_button("Append memory message"):
                service.append(memory.id, agent_id, session_id, user_input, response)
                st.success("Message appended.")
        message_id = st.number_input("Message ID", min_value=0, step=1, key=prefix + ":message_id")
        if st.button("Inspect message content", key=prefix + ":inspect"):
            st.json(memory.get_message_content(message_id))
        enabled = st.checkbox("Message enabled", True, key=prefix + ":enabled")
        if st.button("Save message status", key=prefix + ":status"):
            memory.update_message_status(message_id, enabled)
            st.success("Message status saved.")
        if confirm_delete("Forget message", prefix + ":message:" + str(message_id)):
            memory.forget_message(message_id)
            st.success("Message forgotten.")
    with st.expander("Delete memory"):
        if confirm_delete("Delete memory", prefix):
            service.delete(memory.id)
            st.rerun()
