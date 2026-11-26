import os

import streamlit as st

from ragflow_core.auth import sign_in, register, encrypt_password
from ragflow_core.http import FrontendAPI
from ragflow_core.validation import InputError


def sidebar():
    url = st.text_input("Server URL", os.getenv("RAGFLOW_BASE_URL", "http://localhost:9380"), key="server_url")
    mode = st.selectbox("Authentication", ["API key", "Sign in"], key="auth_mode")
    scope = (url, mode)
    if st.session_state.get("login_server") != scope:
        st.session_state.pop("login_token", None)
        st.session_state.pop("login_user", None)
        st.session_state["login_server"] = scope
    if mode == "API key":
        return url, st.text_input("API key", os.getenv("RAGFLOW_API_KEY", ""), type="password", key="api_key")
    if st.session_state.get("login_token"):
        st.caption("Signed in")
        if st.button("Sign out"):
            try:
                FrontendAPI(url, st.session_state["login_token"]).request("POST", "/auth/logout", body={})
            finally:
                st.session_state.pop("login_token", None)
                st.session_state.pop("login_user", None)
            st.rerun()
        return url, st.session_state["login_token"]
    with st.expander("Custom login public key"):
        public_pem = st.text_area("Public key PEM (optional)", key="login_public_key")
    with st.form("login", clear_on_submit=True):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submit = st.form_submit_button("Sign in")
    if submit:
        token, user = sign_in(FrontendAPI(url), email, password, public_pem=public_pem or None)
        st.session_state["login_token"] = token
        st.session_state["login_user"] = user
        st.rerun()
    with st.expander("Create account"):
        with st.form("register", clear_on_submit=True):
            email = st.text_input("Registration email")
            nickname = st.text_input("Display name")
            password = st.text_input("New account password", type="password")
            if st.form_submit_button("Register"):
                register(FrontendAPI(url), email, nickname, password, public_pem or None)
                st.success("Account created. Sign in above.")
    return url, ""


def admin_connection():
    st.caption("Connect to the separate RAGFlow administrator service.")
    url = st.text_input("Admin server URL", os.getenv("RAGFLOW_ADMIN_URL", "http://localhost:9381"), key="admin_url")
    if st.session_state.get("admin_origin") != url:
        st.session_state.pop("admin_token", None)
        st.session_state.pop("admin_manual_token", None)
        st.session_state["admin_origin"] = url
    mode = st.selectbox("Administrator authentication", ["Sign in", "Token"])
    if mode == "Token":
        token = st.text_input("Admin access token", type="password", key="admin_manual_token")
    else:
        with st.form("admin_login", clear_on_submit=True):
            email = st.text_input("Administrator email")
            password = st.text_input("Administrator password", type="password")
            public_pem = st.text_area("Admin login public key PEM (optional)")
            submit = st.form_submit_button("Sign in as administrator")
        if submit:
            token, _ = sign_in(FrontendAPI(url), email, password, admin=True, public_pem=public_pem or None)
            st.session_state["admin_token"] = token
            st.session_state["admin_password_public_key"] = public_pem or None
        token = st.session_state.get("admin_token", "")
    if not token:
        st.info("Sign in to use administrator functions.")
        return None
    identity = (url, token)
    if st.session_state.get("admin_identity") != identity:
        for key in list(st.session_state):
            if key.startswith("operation:Administration:") or key == "resource_ids:Administration":
                del st.session_state[key]
        st.session_state["admin_identity"] = identity
    api = FrontendAPI(url, token)
    api.password_public_key = st.session_state.get("admin_password_public_key")
    return api


def password_settings(api):
    with st.expander("Change my password"):
        with st.form("change_password", clear_on_submit=True):
            old = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password")
            confirm = st.text_input("Confirm new password", type="password")
            public_pem = st.text_area("Password public key PEM (optional)")
            submit = st.form_submit_button("Change password")
        if submit:
            if new != confirm:
                raise InputError("New passwords do not match.")
            api.request("PATCH", "/users/me", body={
                "password": encrypt_password(old, public_pem or None),
                "new_password": encrypt_password(new, public_pem or None),
            })
            st.success("Password changed. Sign in again if your session was invalidated.")
