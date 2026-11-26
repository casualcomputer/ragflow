from .validation import InputError, require_ids


class DocumentService:
    """Document and chunk management, independent of the frontend."""

    def __init__(self, datasets):
        self.datasets = datasets

    def get(self, dataset_id, document_id):
        documents = self.datasets.get(dataset_id).list_documents(id=document_id)
        if not documents:
            raise InputError("Document no longer exists.")
        return documents[0]

    def update(self, dataset_id, document_id, settings):
        return self.get(dataset_id, document_id).update(settings)

    def delete(self, dataset_id, document_ids):
        require_ids(document_ids)
        return self.datasets.get(dataset_id).delete_documents(ids=document_ids)

    def download(self, dataset_id, document_id):
        return self.get(dataset_id, document_id).download()

    def chunks(self, dataset_id, document_id, page=1, keywords=""):
        return self.get(dataset_id, document_id).list_chunks(
            page=page, page_size=30, keywords=keywords
        )

    def add_chunk(self, dataset_id, document_id, content, keywords, questions):
        if not content.strip():
            raise InputError("Chunk content is required.")
        return self.get(dataset_id, document_id).add_chunk(
            content=content, important_keywords=keywords, questions=questions
        )

    def update_chunk(self, dataset_id, document_id, chunk_id, settings):
        document = self.get(dataset_id, document_id)
        chunks = document.list_chunks(id=chunk_id)
        if not chunks:
            raise InputError("Chunk no longer exists.")
        chunk = chunks[0]
        # Some list responses omit parent identifiers required by SDK update().
        chunk.dataset_id = dataset_id
        chunk.document_id = document_id
        return chunk.update(settings)

    def delete_chunks(self, dataset_id, document_id, chunk_ids):
        require_ids(chunk_ids)
        return self.get(dataset_id, document_id).delete_chunks(ids=chunk_ids)
