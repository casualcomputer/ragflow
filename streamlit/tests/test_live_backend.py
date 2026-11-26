"""Opt-in tests against the real local deployment; no HTTP/model mocking.

RAGFLOW_LIVE=1 uv run pytest tests/test_live_backend.py -v
Requires `uv run python scripts/local_backend.py start` first.
"""
import json
import os
from pathlib import Path
import time
import uuid

import pytest

from ragflow_core import connect, DatasetService, DocumentService, RetrievalService, ConversationService
from ragflow_core.auth import sign_in
from ragflow_core.http import FrontendAPI
from ragflow_core.operations import ManagementService
from ragflow_core.workflows import put_node, set_edges

pytestmark = pytest.mark.skipif(os.getenv("RAGFLOW_LIVE") != "1", reason="Live backend tests require explicit opt-in")
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def backend():
    account_path = Path(os.getenv("RAGFLOW_LIVE_ACCOUNT", str(ROOT / ".runtime/ragflow/test-account.json")))
    account = json.loads(account_path.read_text())
    url = os.getenv("RAGFLOW_LIVE_URL", "http://127.0.0.1:9380")
    token, user = sign_in(FrontendAPI(url), account["email"], account["password"])
    assert user["email"] == account["email"]
    return FrontendAPI(url, token), connect(url, token)


def test_live_storage_health_and_models(backend):
    api, _ = backend
    assert api.request("GET", "/system/healthz")["status"] == "ok"
    models = api.request("GET", "/models")
    assert any("embedding" in m["model_type"] for m in models)
    assert any("chat" in m["model_type"] for m in models)


def test_live_workflow_run_and_publish(backend):
    api, client = backend
    management = ManagementService(api)
    dsl = put_node({}, "begin", "Begin", {"inputs": {}})
    dsl = put_node(dsl, "Message:reply", "Message", {"content": "ORCHID-742 workflow reply", "stream": True})
    dsl = set_edges(dsl, [{"source": "begin", "target": "Message:reply"}])
    created = management.execute("Workflows & pipelines:create", body={
        "title": "guide-workflow-" + uuid.uuid4().hex[:8], "canvas_category": "agent_canvas",
        "permission": "me", "dsl": dsl})
    identifier = created["id"]
    parameters = {"canvas_id": identifier}
    try:
        events = list(management.execute("Workflows & pipelines:run", parameters=parameters,
                                         body={"user_input": "hello"}))
        assert "ORCHID-742 workflow reply" in json.dumps(events)
        management.execute("Workflows & pipelines:publish", parameters=parameters,
                           body={"alias": "live-test", "description": "Live guide validation"})
        versions = management.execute("Workflows & pipelines:versions", parameters=parameters)
        assert "live-test" in json.dumps(versions)
        conversations = ConversationService(client)
        agent = client.get_agent(identifier)
        session = conversations.start(agent)
        messages = list(conversations.ask(session, "hello", release=True))
        assert any("ORCHID-742 workflow reply" in item.content for item in messages)
    finally:
        management.execute("Workflows & pipelines:delete", parameters=parameters)


def test_live_streamlit_datasets_and_chat_screens(backend, monkeypatch):
    from streamlit.testing.v1 import AppTest
    api, client = backend
    monkeypatch.setenv("RAGFLOW_BASE_URL", api.base_url)
    monkeypatch.setenv("RAGFLOW_API_KEY", api.token)
    datasets = DatasetService(client)
    conversations = ConversationService(client)
    dataset = datasets.create("ui-guide-test-" + uuid.uuid4().hex[:8])
    chat = None
    try:
        chat = conversations.create_chat("ui-guide-chat-" + uuid.uuid4().hex[:8])
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
        assert not app.exception
        assert not app.error
        picker = next(item for item in app.selectbox if item.label == "Dataset")
        picker.set_value(dataset.id).run(timeout=30)
        assert not app.error
        app.radio(key="workspace").set_value("Chat").run(timeout=30)
        picker = next(item for item in app.selectbox if item.label == "Assistant")
        picker.set_value(chat.id).run(timeout=30)
        assert not app.exception
        assert not app.error
        next(item for item in app.button if item.label == "New session").click().run(timeout=30)
        assert not app.exception
        assert not app.error
        assert any(item.label == "Thinking mode" for item in app.selectbox)
    finally:
        if chat:
            conversations.delete("chat", chat.id)
        datasets.delete([dataset.id])


def test_live_ingestion_retrieval_chat_and_persistence(backend):
    api, client = backend
    datasets = DatasetService(client)
    conversations = ConversationService(client)
    dataset = datasets.create("guide-test-" + uuid.uuid4().hex[:8], parser_id="general")
    chat = None
    content = b"The Lantern project code is ORCHID-742. Mira Chen maintains the Lantern project."
    try:
        document = datasets.upload(dataset.id, [("lantern.txt", content)])[0]
        assert DocumentService(datasets).download(dataset.id, document.id) == content
        datasets.parse(dataset.id, [document.id])
        deadline = time.monotonic() + 120
        while True:
            current = datasets.documents(dataset.id)[0]
            status = getattr(current, "ingestion_status", "")
            assert status not in {"FAILED", "CANCELED", "CANCELLED"}, status
            if status == "COMPLETED":
                break
            assert time.monotonic() < deadline, "Parsing did not finish within 120 seconds"
            time.sleep(1)
        chunks = datasets.chunks(dataset.id, document.id)
        assert any("ORCHID-742" in chunk.content for chunk in chunks)
        retrieved = RetrievalService(client).search("Lantern project code", [dataset.id], threshold=0)
        assert any("ORCHID-742" in chunk.content for chunk in retrieved)
        chat = conversations.create_chat("guide-chat-" + uuid.uuid4().hex[:8], [dataset.id])
        session = conversations.start(chat)
        messages = list(conversations.ask(session, "What is the Lantern project code? /no_think",
                                          thinking="disabled", generation={"max_tokens": 120}))
        assert messages, "The backend returned no answer events"
        assert "ORCHID-742" in messages[-1].content
        assert messages[-1].reference, "The answer should include its retrieved sources"
        persisted = api.request("GET", f"/chats/{chat.id}/sessions/{session.id}")
        assert any("ORCHID-742" in message.get("content", "")
                   for message in persisted["messages"] if message["role"] == "assistant")
    finally:
        if chat:
            conversations.delete("chat", chat.id)
        datasets.delete([dataset.id])


def test_live_pdf_ingestion_coordinates_and_original(backend):
    _, client = backend
    datasets = DatasetService(client)
    dataset = datasets.create("pdf-guide-test-" + uuid.uuid4().hex[:8], parser_id="general")
    content = (ROOT / "tests/fixtures/copper-handbook.pdf").read_bytes()
    try:
        document = datasets.upload(dataset.id, [("copper-handbook.pdf", content)])[0]
        assert DocumentService(datasets).download(dataset.id, document.id) == content
        datasets.parse(dataset.id, [document.id])
        deadline = time.monotonic() + 180
        while True:
            current = datasets.documents(dataset.id)[0]
            status = getattr(current, "ingestion_status", "")
            assert status not in {"FAILED", "CANCELED", "CANCELLED"}, status
            if status == "COMPLETED":
                break
            assert time.monotonic() < deadline, "PDF parsing did not finish within 180 seconds"
            time.sleep(1)
        retrieved = RetrievalService(client).search("Copper project authorization code", [dataset.id], threshold=0)
        matches = [chunk for chunk in retrieved if "COPPER-918" in chunk.content]
        assert matches
        from ragflow_ui.sources import pdf_annotations
        assert pdf_annotations(matches[0].positions), "Parser must return valid PDF passage coordinates"
    finally:
        datasets.delete([dataset.id])
