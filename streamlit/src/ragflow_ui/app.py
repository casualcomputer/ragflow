import logging
import traceback

import streamlit as st

from ragflow_core import (connect, DatasetService, RetrievalService,
                          ConversationService, MemoryService)
from ragflow_core.http import FrontendAPI, BackendError
from ragflow_core.operations import groups
from ragflow_core.validation import InputError
from . import knowledge, search, conversations, memories, management, authentication, workflows, sharing


CONNECTION_KEYS = {"server_url", "api_key", "workspace", "auth_mode", "login_server",
                   "login_token", "login_user", "login_public_key"}


def clear_data():
    for key in list(st.session_state):
        if key not in CONNECTION_KEYS:
            del st.session_state[key]


def main():
    if st.query_params.get("shared_id"):
        sharing.public_page()
        return
    st.set_page_config(page_title="RAGFlow Studio", page_icon="📚", layout="wide")
    st.title("RAGFlow Studio")
    try:
        with st.sidebar:
            st.caption("Connect to your RAGFlow server")
            url, key = authentication.sidebar()
            section = st.radio("Workspace", ["Datasets", "Retrieval", "Chat", "Agents", "Memory",
                                             "Workflow editor", "Sharing & embeds", *groups()], key="workspace")
            if st.button("Clear session data"):
                clear_data()
                st.rerun()
        identity = (url, key)
        if st.session_state.get("connection") != identity:
            clear_data()
            st.session_state["connection"] = identity
        if section == "Administration":
            api = authentication.admin_connection()
            if api:
                management.render(api, section)
            return
        if not key:
            st.info("Enter your server URL and RAGFlow API key in the sidebar, or select Sign in.")
            return
        api = FrontendAPI(url, key)
        if section == "Sharing & embeds":
            sharing.render(api)
        elif section == "Workflow editor":
            workflows.render(api)
        elif section in groups():
            if section == "Account & team":
                authentication.password_settings(api)
            management.render(api, section)
        else:
            client = connect(url, key)
            datasets = DatasetService(client)
            if section == "Datasets":
                knowledge.render(datasets)
            elif section == "Retrieval":
                search.render(RetrievalService(client), datasets)
            elif section == "Memory":
                memories.render(MemoryService(client))
            else:
                conversations.render(ConversationService(client), datasets,
                                     "chat" if section == "Chat" else "agent", api=api)
    except (InputError, BackendError) as error:
        st.error(str(error))
    except Exception as error:
        # SDK exceptions may include raw request details; do not expose credentials.
        logging.getLogger(__name__).error("Unexpected %s at %s", type(error).__name__,
            " -> ".join(f"{frame.filename}:{frame.lineno} ({frame.name})"
                        for frame in traceback.extract_tb(error.__traceback__)))
        st.error("Operation failed. Check the server connection, API permissions, model configuration, and inputs. Inspect the RAGFlow server logs for details.")
