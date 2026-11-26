from unittest.mock import Mock, patch
import pytest

from streamlit.testing.v1 import AppTest
from ragflow_sdk.modules.dataset import DataSet
from ragflow_sdk.modules.document import Document
from ragflow_sdk.modules.chat import Chat
from ragflow_sdk.modules.session import Session, Message
from ragflow_sdk.modules.memory import Memory


def test_disconnected_app_starts(monkeypatch):
    monkeypatch.delenv("RAGFLOW_API_KEY", raising=False)
    app = AppTest.from_file("../app.py").run()
    assert not app.exception
    assert app.title[0].value == "RAGFlow Studio"
    assert "Enter your server" in app.info[0].value


def test_connected_navigation(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    client.list_chats.return_value = []
    client.list_agents.return_value = []
    client.list_memory.return_value = {"total_count": 0, "memory_list": []}
    with patch("ragflow_ui.app.connect", return_value=client):
        app = AppTest.from_file("../app.py").run()
        assert not app.exception
        for section in ["Retrieval", "Chat", "Agents", "Memory"]:
            app.radio[0].set_value(section).run()
            assert not app.exception
            assert not app.error


def test_upload_and_parse_flow(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    dataset = DataSet(Mock(), {"id": "dataset-1", "name": "Knowledge"})
    document = Document(Mock(), {"id": "document-1", "name": "paper.txt"})
    dataset.list_documents = Mock(return_value=[document])
    dataset.async_parse_documents = Mock()
    client = Mock()
    client.list_datasets.return_value = [dataset]
    with patch("ragflow_ui.app.connect", return_value=client):
        app = AppTest.from_file("../app.py").run()
        assert not app.exception
        assert not app.error
        app.multiselect[0].set_value([document.id]).run()
        assert not app.error
        next(b for b in app.button if b.label == "Start parsing").click().run()
        assert not app.exception
        assert not app.error
        dataset.async_parse_documents.assert_called_once_with(["document-1"])


def test_resume_stream_and_rename_conversation(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    assistant = Chat(client, {"id": "chat-1", "name": "Research"})
    session = Session(client, {"id": "session-1", "name": "History", "chat_id": "chat-1",
                               "messages": [{"role": "user", "content": "Earlier question"}]})
    session.ask = Mock(return_value=iter([
        Message(client, {"content": "First"}),
        Message(client, {"content": "First and final", "reference": [{"document_name": "notes.txt"}]}),
    ]))
    assistant.list_sessions = Mock(return_value=[session])
    client.list_chats.return_value = [assistant]
    with patch("ragflow_ui.app.connect", return_value=client):
        app = AppTest.from_file("../app.py").run()
        app.radio[0].set_value("Chat").run()
        assert not app.exception and not app.error
        next(b for b in app.button if b.label == "Resume conversation").click().run()
        assert not app.error
        assert any(m.value == "Earlier question" for m in app.markdown)
        app.chat_input[0].set_value("Follow up").run()
        assert not app.exception and not app.error
        history = app.session_state["conversations"][("chat", "chat-1")]["messages"]
        assert history[-1]["content"] == "First and final"
        assert history[-1]["reference"] == [{"document_name": "notes.txt"}]


def test_memory_screen_with_real_sdk_object(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    memory = Memory(client, {"id": "memory-1", "name": "Assistant memory"})
    memory.list_memory_messages = Mock(return_value={"messages": [], "total_count": 0})
    client.list_memory.return_value = {"total_count": 1, "memory_list": [memory]}
    with patch("ragflow_ui.app.connect", return_value=client):
        app = AppTest.from_file("../app.py").run()
        app.radio[0].set_value("Memory").run()
        assert not app.exception and not app.error
        next(b for b in app.button if b.label == "Load messages").click().run()
        assert not app.exception and not app.error
        assert app.header[0].value == "Memory"
        memory.list_memory_messages.assert_called_once()


def test_switch_backend_clears_private_data_and_preserves_connection(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    with patch("ragflow_ui.app.connect", return_value=client) as factory:
        app = AppTest.from_file("../app.py").run()
        app.session_state["retrieval_results"] = [{"content": "private"}]
        app.text_input(key="server_url").set_value("http://another-server:9380").run()
        with pytest.raises(KeyError):
            _ = app.session_state["retrieval_results"]
        app.run()
        assert app.text_input(key="server_url").value == "http://another-server:9380"
        factory.assert_called_with("http://another-server:9380", "test-only")


def test_every_management_action_renders_without_automatic_mutation(monkeypatch):
    from ragflow_core.operations import OPERATIONS, groups
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    with patch("ragflow_ui.app.connect", return_value=client), patch("requests.request") as request:
        app = AppTest.from_file("../app.py").run()
        for group in groups():
            if group == "Administration":
                continue
            app.radio(key="workspace").set_value(group).run()
            assert not app.exception and not app.error, group
            selector = "management:action:" + group
            for op in OPERATIONS.values():
                if op.group == group:
                    app.selectbox(key=selector).set_value(op.id).run()
                    assert not app.exception and not app.error, op.id
        request.assert_not_called()


def test_provider_setup_submits_real_http_contract(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    response = Mock(status_code=200, headers={})
    response.json.return_value = {"code": 0, "data": {"created": True}}
    with patch("ragflow_ui.app.connect", return_value=client), patch("requests.request", return_value=response) as request:
        app = AppTest.from_file("../app.py").run()
        app.radio(key="workspace").set_value("Models & providers").run()
        app.selectbox(key="management:action:Models & providers").set_value("Models & providers:create_instance").run()
        prefix = "operation:Models & providers:create_instance:Custom"
        app.text_input(key=prefix + ":path:provider").set_value("OpenAI")
        app.text_input(key=prefix + ":body:instance_name").set_value("production")
        app.text_input(key=prefix + ":body:api_key").set_value("provider-only-key")
        next(b for b in app.button if b.label == "Create provider instance").click().run()
        assert not app.exception and not app.error
        assert request.call_args.args == ("POST", "http://localhost:9380/api/v1/providers/OpenAI/instances")
        assert request.call_args.kwargs["json"]["api_key"] == "provider-only-key"
        assert request.call_args.kwargs["headers"]["Authorization"] == "Bearer test-only"
        assert len(app.success) == 0  # completion is shown through the status component


def test_connector_preset_produces_editable_credential_fields(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    with patch("ragflow_ui.app.connect", return_value=client):
        app = AppTest.from_file("../app.py").run()
        app.radio(key="workspace").set_value("Connectors").run()
        app.selectbox(key="management:action:Connectors").set_value("Connectors:create").run()
        next(s for s in app.selectbox if s.label == "Source configuration preset").set_value("s3").run()
        assert not app.exception and not app.error
        assert any(item.label == "Aws Secret Access Key" for item in app.text_input)
        assert any(item.label == "Bucket Name" for item in app.text_input)


def test_workflow_editor_can_build_node_without_network(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "test-only")
    client = Mock()
    client.list_datasets.return_value = []
    with patch("ragflow_ui.app.connect", return_value=client), patch("requests.request") as request:
        app = AppTest.from_file("../app.py").run()
        app.radio(key="workspace").set_value("Workflow editor").run()
        next(s for s in app.selectbox if s.label == "Load from").set_value("New blank draft").run()
        next(b for b in app.button if b.label == "Load draft").click().run()
        assert not app.exception and not app.error
        next(t for t in app.text_input if t.label == "Node ID").set_value("begin")
        next(t for t in app.text_input if t.label == "Component type").set_value("Begin")
        next(b for b in app.button if b.label == "Apply node to draft").click().run()
        assert not app.exception and not app.error
        assert app.session_state["workflow_draft"]["components"]["begin"]["obj"]["component_name"] == "Begin"
        request.assert_not_called()


def test_admin_forms_use_a_separate_connection(monkeypatch):
    monkeypatch.delenv("RAGFLOW_API_KEY", raising=False)
    response = Mock(status_code=200, headers={})
    response.json.return_value = {"code": 0, "data": {"ok": True}}
    with patch("requests.request", return_value=response) as request:
        app = AppTest.from_file("../app.py").run()
        app.radio(key="workspace").set_value("Administration").run()
        next(s for s in app.selectbox if s.label == "Administrator authentication").set_value("Token").run()
        app.text_input(key="admin_manual_token").set_value("admin-only-key").run()
        assert not app.exception and not app.error
        from ragflow_core.operations import OPERATIONS
        for op in OPERATIONS.values():
            if op.group == "Administration":
                app.selectbox(key="management:action:Administration").set_value(op.id).run()
                assert not app.exception and not app.error, op.id
        request.assert_not_called()
        app.selectbox(key="management:action:Administration").set_value("Administration:auth").run()
        next(b for b in app.button if b.label == "Check administrator access").click().run()
        assert not app.exception and not app.error
        assert request.call_args.args == ("GET", "http://localhost:9381/api/v1/admin/auth")
        assert request.call_args.kwargs["headers"]["Authorization"] == "Bearer admin-only-key"


def test_sign_in_updates_connection_without_storing_password(monkeypatch):
    monkeypatch.delenv("RAGFLOW_API_KEY", raising=False)
    client = Mock()
    client.list_datasets.return_value = []
    with patch("ragflow_ui.app.connect", return_value=client) as connect, patch(
        "ragflow_ui.authentication.sign_in", return_value=("user-token", {"id": "user-1"})
    ) as login:
        app = AppTest.from_file("../app.py").run()
        app.selectbox(key="auth_mode").set_value("Sign in").run()
        next(t for t in app.text_input if t.label == "Email").set_value("user@example.com")
        next(t for t in app.text_input if t.label == "Password").set_value("secret-password")
        next(b for b in app.button if b.label == "Sign in").click().run()
        assert not app.exception and not app.error
        assert app.session_state["login_token"] == "user-token"
        connect.assert_called_with("http://localhost:9380", "user-token")
        assert login.call_args.args[1:3] == ("user@example.com", "secret-password")
        assert "secret-password" not in repr(app.session_state)


def test_public_page_uses_beta_token_instead_of_private_session(monkeypatch):
    monkeypatch.setenv("RAGFLOW_API_KEY", "owner-api-key")
    stream = Mock(status_code=200, headers={"Content-Type": "text/event-stream"})
    stream.iter_lines.return_value = iter([
        'data: {"data":{"answer":"Shared answer","session_id":"public-session"}}', '',
        'data: [DONE]', '',
    ])
    with patch("requests.request", return_value=stream) as request:
        app = AppTest.from_file("../app.py")
        app.query_params.update({"shared_id": "chat-1", "kind": "chat", "backend": "http://localhost:9380", "auth": "beta-only"})
        app.run()
        app.chat_input[0].set_value("Question").run()
        assert not app.exception and not app.error
        assert request.call_args.kwargs["headers"]["Authorization"] == "Bearer beta-only"
        assert app.session_state["public_session_id"] == "public-session"
        assert app.session_state["public_history"][-1]["content"] == "Shared answer"
