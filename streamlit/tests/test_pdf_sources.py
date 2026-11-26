from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from streamlit.testing.v1 import AppTest
from ragflow_sdk.modules.dataset import DataSet
from ragflow_sdk.modules.document import Document
from ragflow_sdk.modules.chunk import Chunk

from ragflow_ui.sources import pdf_annotations

ROOT = Path(__file__).resolve().parents[1]


def test_pdf_coordinates_preserve_pages_and_skip_invalid_rectangles():
    annotations = pdf_annotations([[1, 10, 110, 20, 45], [3, 15, 95, 5, 30],
        [0, 1, 2, 3, 4], [1, 10, 5, 20, 45], [1, float('nan'), 5, 20, 45],
        [True, 1, 2, 3, 4], 'invalid', [1, 2]])
    assert [(a['page'], a['x'], a['y'], a['width'], a['height']) for a in annotations] == [
        (1, 10, 20, 100, 25), (3, 15, 5, 80, 25)]
    assert pdf_annotations(None) == []


def test_authenticated_pdf_preview_and_cache_clear_on_server_switch(monkeypatch):
    monkeypatch.setenv('RAGFLOW_API_KEY', 'test-only')
    client = Mock()
    dataset = DataSet(client, {'id': 'dataset-1', 'name': 'Knowledge'})
    document = Document(client, {'id': 'document-1', 'name': 'copper-handbook.pdf'})
    content = (ROOT / 'tests/fixtures/copper-handbook.pdf').read_bytes()
    document.download = Mock(return_value=content)
    dataset.list_documents = Mock(return_value=[document])
    client.list_datasets.return_value = [dataset]
    client.retrieve.return_value = [Chunk(client, {
        'dataset_id': dataset.id, 'document_id': document.id, 'document_name': document.name,
        'content': 'COPPER-918', 'positions': [[1, 50, 550, 120, 180]], 'similarity': .8})]
    with patch('ragflow_ui.app.connect', return_value=client), patch('ragflow_ui.sources.pdf_viewer') as viewer:
        app = AppTest.from_file(str(ROOT / 'app.py')).run()
        app.radio(key='workspace').set_value('Retrieval').run()
        next(s for s in app.multiselect if s.label == 'Datasets').set_value([dataset.id])
        next(t for t in app.text_area if t.label == 'Question').set_value('Copper code')
        next(b for b in app.button if b.label == 'Search').click().run()
        next(b for b in app.button if b.label == 'View PDF').click().run()
        assert not app.exception and not app.error
        document.download.assert_called_once()
        assert viewer.call_args.args == (content,)
        assert viewer.call_args.kwargs['scroll_to_annotation'] == 1
        assert viewer.call_args.kwargs['annotations'][0]['width'] == 500
        app.run()
        document.download.assert_called_once()
        app.text_input(key='server_url').set_value('http://another-server:9380').run()
        with pytest.raises(KeyError):
            _ = app.session_state['source_bytes:dataset-1:document-1']
