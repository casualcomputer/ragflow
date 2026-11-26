import base64
import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding

from ragflow_core.auth import encrypt_password, sign_in
from ragflow_core.http import BackendError, Download, FrontendAPI
from ragflow_core.operations import OPERATIONS, ManagementService, Operation
from ragflow_core.workflows import normalize_dsl, put_node, set_edges, remove_node


def response(payload=None, *, status=200, headers=None, content=b""):
    result = Mock(status_code=status, headers=headers or {}, content=content)
    result.json.return_value = payload
    return result


def test_all_configured_operations_match_pinned_backend_routes():
    import re
    def shape(path):
        return re.sub(r'\{\w+\}', '{}', re.sub(r'[:*][A-Za-z_]\w*', '{}', path))
    rows = json.loads((Path(__file__).parent / "fixtures/upstream_routes.json").read_text())
    available = {(row["method"], shape(row["path"])) for row in rows}
    missing = [(op.id, op.path) for op in OPERATIONS.values()
               if (op.method, shape(op.path)) not in available]
    assert missing == []


def test_http_transport_authorization_query_body_and_timeouts():
    api = FrontendAPI("https://rag.example", "secret")
    with patch.object(requests, "request", return_value=response({"code": 0, "data": [1]})) as request:
        assert api.request("GET", "/providers", params={"page": 2}) == [1]
        assert request.call_args.kwargs["headers"] == {"Authorization": "Bearer secret"}
        assert request.call_args.kwargs["params"] == {"page": 2}
        assert request.call_args.kwargs["allow_redirects"] is False
        assert request.call_args.kwargs["timeout"] == (10, 300)


def test_operations_quote_ids_and_target_the_correct_resource():
    api = Mock()
    service = ManagementService(api)
    service.execute("Models & providers:add_model", parameters={"provider": "OpenAI", "instance": "mine"},
                    body={"model_name": "org/model", "model_type": ["chat"]})
    api.request.assert_called_once_with("POST", "/providers/OpenAI/instances/mine/models",
        params=None, body={"model_name": "org/model", "model_type": ["chat"]}, files=None)
    op = Operation("test", "test", "test", "GET", "/files/{file_id}")
    assert op.resource({"file_id": "a/b ?"}) == "/files/a%2Fb%20%3F"
    with pytest.raises(ValueError):
        op.resource({"file_id": ".."})


def test_errors_include_backend_context_and_redact_credentials():
    api = FrontendAPI("https://rag.example", "tenant-secret")
    failure = response({"code": 102, "message": "bad key provider-secret tenant-secret"})
    with patch.object(requests, "request", return_value=failure):
        with pytest.raises(BackendError) as error:
            api.request("POST", "/providers/OpenAI/instances", body={"api_key": "provider-secret"})
    assert "102" in str(error.value)
    assert "provider-secret" not in str(error.value)
    assert "tenant-secret" not in str(error.value)
    with patch.object(requests, "request", side_effect=requests.Timeout):
        with pytest.raises(BackendError, match="timed out"):
            api.request("GET", "/providers")


def test_multipart_upload_and_binary_download():
    api = FrontendAPI("http://localhost:9380", "key")
    files = [("file", ("binary.pdf", b"\x00\xff"))]
    with patch.object(requests, "request", return_value=response({"code": 0, "data": []})) as request:
        api.request("POST", "/files", params={"parent_id": "folder"}, files=files)
        assert request.call_args.kwargs["files"] == files
        assert request.call_args.kwargs["json"] is None
    download = response(headers={"Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="paper.pdf"'}, content=b"%PDF")
    download.json.side_effect = ValueError
    with patch.object(requests, "request", return_value=download):
        result = api.request("GET", "/files/id")
        assert result == Download(b"%PDF", "application/pdf", "paper.pdf")


def test_stream_events_and_error_propagation():
    api = FrontendAPI("http://localhost:9380", "key")
    stream = response(headers={"Content-Type": "text/event-stream"})
    stream.iter_lines.return_value = iter(['data: {"answer":', 'data: "hello"}', '', 'data: [DONE]', ''])
    with patch.object(requests, "request", return_value=stream):
        assert list(api.events("POST", "/agents/a/run", body={"user_input": "hi"})) == [{"answer": "hello"}]
    stream.close.assert_called_once()
    stream.iter_lines.return_value = iter(['data: {"code": 102}', ''])
    with patch.object(requests, "request", return_value=stream):
        with pytest.raises(BackendError):
            list(api.events("POST", "/agents/a/run"))


def test_login_encryption_matches_frontend_and_token_is_not_in_output():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    encrypted = encrypt_password("pässword", public)
    assert private.decrypt(base64.b64decode(encrypted), padding.PKCS1v15()) == base64.b64encode("pässword".encode())
    api = Mock()
    api.response.return_value = response({"code": 0, "data": {"id": "user"}}, headers={"Authorization": "login-token"})
    token, user = sign_in(api, "user@example.com", "password", public_pem=public)
    assert token == "login-token" and user == {"id": "user"}
    assert api.response.call_args.args == ("POST", "/auth/login")
    assert api.response.call_args.kwargs["body"]["password"] != "password"


def test_real_sdk_chat_uses_frontend_route_and_accumulates_deltas():
    from ragflow_core import connect, ConversationService
    from ragflow_sdk.modules.session import Session
    session = Session(connect("http://localhost:9380", "test-token"),
                      {"id": "session-1", "chat_id": "chat-1"})
    stream = response(headers={"Content-Type": "text/event-stream"})
    chunks = [
        {"answer": "ORCHID", "final": False},
        {"answer": "-742", "final": False},
        {"answer": "ORCHID-742", "final": True, "reference": {"chunks": [{"id": "source"}]}},
    ]
    stream.iter_lines.return_value = iter(line for chunk in chunks
        for line in ("data: " + json.dumps({"code": 0, "data": chunk}), ""))
    with patch.object(requests, "request", return_value=stream) as request:
        result = list(ConversationService.ask(session, " code? ", thinking="disabled",
                                              llm_id="other-model", generation={"max_tokens": 100}))
    assert [item.content for item in result] == ["ORCHID", "ORCHID-742", "ORCHID-742"]
    assert result[-1].reference["chunks"][0]["id"] == "source"
    assert request.call_args.args == ("POST", "http://localhost:9380/api/v1/chat/completions")
    assert request.call_args.kwargs["json"] == {
        "question": "code?", "chat_id": "chat-1", "session_id": "session-1", "stream": True,
        "thinking": "disabled", "llm_id": "other-model", "max_tokens": 100}
    stream.close.assert_called_once()


def test_workflow_edit_preserves_branches_and_other_parameters():
    dsl = put_node({"globals": {"keep": 1}}, "begin", "Begin", {})
    dsl = put_node(dsl, "llm", "Agent", {"llm_id": "model-id"})
    dsl = put_node(dsl, "tool", "Tool", {"tools": []})
    dsl = set_edges(dsl, [{"source": "begin", "target": "llm"},
                          {"source": "llm", "target": "tool", "sourceHandle": "tool", "data": {"keep": True}}])
    edited = put_node(dsl, "llm", "Agent", {"llm_id": "new-model"})
    assert edited["graph"]["edges"][1]["sourceHandle"] == "tool"
    assert edited["globals"] == {"keep": 1}
    assert dsl["components"]["llm"]["obj"]["params"]["llm_id"] == "model-id"
    removed = remove_node(edited, "tool")
    assert removed["components"]["llm"]["downstream"] == []
    assert len(removed["graph"]["edges"]) == 1
    with pytest.raises(ValueError):
        set_edges(dsl, [{"source": "missing", "target": "llm"}])


def test_graph_only_import_builds_execution_topology():
    result = normalize_dsl({"graph": {"nodes": [
        {"id": "begin", "data": {"label": "Begin", "form": {}}},
        {"id": "reply", "data": {"label": "Message", "form": {"content": "hello"}}},
    ], "edges": [{"source": "begin", "target": "reply"}]}})
    assert result["components"]["begin"]["downstream"] == ["reply"]
    assert result["components"]["reply"]["upstream"] == ["begin"]


def test_admin_password_changes_are_encrypted_for_the_login_contract():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    api = Mock()
    api.password_public_key = private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    ManagementService(api).execute("Administration:password", parameters={"username": "user@example.com"},
                                   body={"new_password": "new-password"})
    encrypted = api.request.call_args.kwargs["body"]["new_password"]
    assert private.decrypt(base64.b64decode(encrypted), padding.PKCS1v15()) == base64.b64encode(b"new-password")


def test_share_links_contain_only_beta_credentials():
    from urllib.parse import urlsplit, parse_qs
    from ragflow_ui.sharing import build_share_url
    link = build_share_url("https://studio.example", "https://rag.example", "agent-1", "agent", "beta-only", True)
    query = parse_qs(urlsplit(link).query)
    assert query["auth"] == ["beta-only"]
    assert query["shared_id"] == ["agent-1"]
    assert query["release"] == ["true"]
    assert "api_key" not in query


def test_json_attachment_is_preserved_as_a_download():
    result = response({"code": 0, "data": {"hello": "world"}},
                      headers={"Content-Type": "application/json", "Content-Disposition": 'attachment; filename="agent.json"'},
                      content=b'{"hello":"world"}')
    with patch.object(requests, "request", return_value=result):
        download = FrontendAPI("http://localhost:9380", "key").request("GET", "/agents/download")
        assert isinstance(download, Download)
        assert download.filename == "agent.json"


def test_named_sse_error_never_reports_a_successful_run():
    api = FrontendAPI("http://localhost:9380", "key")
    stream = response(headers={"Content-Type": "text/event-stream"})
    stream.iter_lines.return_value = iter(['event: error', 'data: {"message":"failed"}', ''])
    with patch.object(requests, "request", return_value=stream):
        with pytest.raises(BackendError, match="run error"):
            list(api.events("POST", "/agents/a/run"))


def test_added_workflow_nodes_use_original_frontend_rendering_types():
    draft = put_node({}, "parser-1", "Parser", {})
    assert draft["graph"]["nodes"][0]["type"] == "parserNode"
    draft = put_node(draft, "agent-1", "Agent", {})
    assert draft["graph"]["nodes"][1]["type"] == "agentNode"
