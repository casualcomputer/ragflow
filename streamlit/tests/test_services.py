from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from ragflow_core import DatasetService, RetrievalService, ConversationService, connect


def test_chat_can_be_created_before_datasets_are_selected():
    client = Mock()
    ConversationService(client).create_chat(" Draft ")
    client.create_chat.assert_called_once_with(name="Draft", dataset_ids=[])


def test_upload_preserves_binary_and_parse_is_nonblocking():
    dataset = Mock()
    client = Mock()
    client.list_datasets.return_value = [dataset]
    service = DatasetService(client)
    service.upload("kb", [("paper.pdf", b"\x00\xff")])
    dataset.upload_documents.assert_called_once_with([
        {"display_name": "paper.pdf", "blob": b"\x00\xff"}
    ])
    service.parse("kb", ["doc"])
    dataset.async_parse_documents.assert_called_once_with(["doc"])
    dataset.parse_documents.assert_not_called()


def test_missing_dataset_and_empty_upload():
    client = Mock()
    client.list_datasets.return_value = []
    service = DatasetService(client)
    with pytest.raises(ValueError, match="no longer exists"):
        service.documents("missing")
    with pytest.raises(ValueError, match="nonempty"):
        service.upload("kb", [("empty", b"")])
    with pytest.raises(ValueError):
        service.parse("kb", [])


def test_retrieval_forwards_hybrid_and_graph_options():
    client = Mock()
    service = RetrievalService(client)
    service.search(" question ", ["kb"], limit=7, threshold=0.4,
                   vector_weight=0.6, rerank_id="reranker", keyword=True, use_kg=True)
    client.retrieve.assert_called_once_with(
        question="question", dataset_ids=["kb"], page_size=7,
        similarity_threshold=0.4, vector_similarity_weight=0.6,
        rerank_id="reranker", keyword=True, use_kg=True,
    )
    for question, ids, options in [("", ["kb"], {}), ("q", [], {}),
                                    ("q", ["kb"], {"threshold": 2})]:
        with pytest.raises(ValueError):
            service.search(question, ids, **options)


def test_conversation_preserves_cumulative_messages_and_agent_inputs():
    session = Mock()
    messages = [SimpleNamespace(content="Hi"), SimpleNamespace(content="Hi there")]
    session.ask.return_value = iter(messages)
    inputs = {"topic": {"value": "RAG"}}
    assert list(ConversationService.ask(session, " hello ", inputs=inputs)) == messages
    session.ask.assert_called_once_with(question="hello", stream=True, inputs=inputs)


def test_connection_validation_before_network():
    for url, key in [("file:///tmp/x", "key"), ("https://host", ""),
                     ("https://user:pass@host", "key")]:
        with pytest.raises(ValueError):
            connect(url, key)


def test_pinned_sdk_retrieval_contract(monkeypatch):
    """Exercise the installed SDK's real serialization, with HTTP mocked only."""
    import requests
    client = connect("http://localhost:9380", "test-only")
    response = Mock()
    response.json.return_value = {"code": 0, "data": {"chunks": [
        {"id": "chunk-1", "content": "source text", "document_name": "notes.txt"}
    ]}}
    post = Mock(return_value=response)
    monkeypatch.setattr(requests, "post", post)
    chunks = RetrievalService(client).search("source?", ["dataset-1"])
    assert chunks[0].content == "source text"
    assert chunks[0].to_json()["document_name"] == "notes.txt"
    assert post.call_args.kwargs["json"]["dataset_ids"] == ["dataset-1"]


def test_chunk_edit_supplies_parent_scope_and_delete_is_explicit():
    from ragflow_core import DocumentService
    from ragflow_sdk.modules.chunk import Chunk
    chunk = Chunk(Mock(), {"id": "chunk-1", "content": "old"})
    chunk.update = Mock()
    document = Mock()
    document.list_chunks.return_value = [chunk]
    dataset = Mock()
    dataset.list_documents.return_value = [document]
    datasets = Mock()
    datasets.get.return_value = dataset
    service = DocumentService(datasets)
    service.update_chunk("kb-1", "doc-1", "chunk-1", {"content": "new"})
    assert (chunk.dataset_id, chunk.document_id) == ("kb-1", "doc-1")
    chunk.update.assert_called_once_with({"content": "new"})
    service.delete_chunks("kb-1", "doc-1", ["chunk-1"])
    document.delete_chunks.assert_called_once_with(ids=["chunk-1"])
    with pytest.raises(ValueError):
        service.delete_chunks("kb-1", "doc-1", [])
    assert document.delete_chunks.call_count == 1


def test_invalid_agent_import_does_not_mutate_backend():
    client = Mock()
    service = ConversationService(client)
    with pytest.raises(ValueError):
        service.create_agent("Agent", {"graph": {}})
    client.create_agent.assert_not_called()
    dsl = {"components": {"begin": {}}}
    service.create_agent(" Agent ", dsl, "Description")
    client.create_agent.assert_called_once_with(title="Agent", dsl=dsl, description="Description")


def test_agent_can_run_with_begin_inputs_and_release_selection():
    session = Mock()
    inputs = {"topic": {"type": "line", "value": "RAG"}}
    ConversationService.ask(session, "", inputs=inputs, release=True)
    session.ask.assert_called_once_with(question="", stream=True, inputs=inputs, release=True)


def test_memory_search_and_append_target_only_selected_memory():
    from ragflow_core import MemoryService
    client = Mock()
    service = MemoryService(client)
    service.search("mem-1", " facts ")
    client.search_message.assert_called_once_with(query="facts", memory_id=["mem-1"])
    service.append("mem-1", "agent-1", "session-1", "question", "answer")
    client.add_message.assert_called_once_with(memory_id=["mem-1"], agent_id="agent-1",
        session_id="session-1", user_input="question", agent_response="answer")
    with pytest.raises(ValueError):
        service.create("Test", [], "", "")
    client.create_memory.assert_not_called()
