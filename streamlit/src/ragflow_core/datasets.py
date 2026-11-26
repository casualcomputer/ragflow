from .validation import InputError


class DatasetService:
    """Dataset and ingestion operations delegated to the real RAGFlow backend."""

    def __init__(self, client):
        self.client = client

    def list(self, page=1, page_size=30):
        return self.client.list_datasets(page=page, page_size=page_size)

    def create(self, name, parser_id="general", embedding_model=None):
        if not name.strip():
            raise InputError("Dataset name is required")
        return self.client.create_dataset(
            name=name.strip(), parser_id=parser_id, embedding_model=embedding_model or None
        )

    def get(self, dataset_id):
        matches = self.client.list_datasets(id=dataset_id)
        if not matches:
            raise InputError("Dataset no longer exists")
        return matches[0]

    def documents(self, dataset_id, page=1, keywords=""):
        return self.get(dataset_id).list_documents(page=page, page_size=30, keywords=keywords)

    def upload(self, dataset_id, files):
        """files is an iterable of (filename, bytes); parsing is a separate action."""
        payload = [{"display_name": name, "blob": blob} for name, blob in files]
        if not payload or any(not item["blob"] for item in payload):
            raise InputError("Select nonempty files to upload")
        return self.get(dataset_id).upload_documents(payload)

    def parse(self, dataset_id, document_ids):
        if not document_ids:
            raise InputError("Select documents to parse")
        self.get(dataset_id).async_parse_documents(document_ids)

    def cancel(self, dataset_id, document_ids):
        if not document_ids:
            raise InputError("Select documents to cancel")
        self.get(dataset_id).async_cancel_parse_documents(document_ids)

    def chunks(self, dataset_id, document_id, page=1):
        documents = self.get(dataset_id).list_documents(id=document_id)
        if not documents:
            raise InputError("Document no longer exists")
        return documents[0].list_chunks(page=page, page_size=30)

    def update(self, dataset_id, settings):
        return self.get(dataset_id).update(settings)

    def delete(self, dataset_ids):
        from .validation import require_ids
        require_ids(dataset_ids)
        return self.client.delete_datasets(ids=dataset_ids)

    def metadata_config(self, dataset_id):
        return self.get(dataset_id).get_auto_metadata()

    def update_metadata_config(self, dataset_id, settings):
        return self.get(dataset_id).update_auto_metadata(**settings)
