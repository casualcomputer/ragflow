from .validation import InputError


class RetrievalService:
    def __init__(self, client):
        self.client = client

    def search(self, question, dataset_ids, *, limit=10, threshold=0.2,
               vector_weight=0.3, rerank_id=None, keyword=False, use_kg=False,
               document_ids=None, metadata_condition=None, cross_languages=None, top_k=1024):
        if not question.strip() or not dataset_ids:
            raise InputError("A question and at least one dataset are required")
        if not 1 <= limit <= 100:
            raise InputError("Result limit must be between 1 and 100")
        if not 0 <= threshold <= 1 or not 0 <= vector_weight <= 1:
            raise InputError("Similarity and vector weight must be between 0 and 1")
        options = {}
        if document_ids is not None:
            options["document_ids"] = document_ids
        if metadata_condition is not None:
            options["metadata_condition"] = metadata_condition
        if cross_languages:
            options["cross_languages"] = cross_languages
        if top_k != 1024:
            options["top_k"] = top_k
        return self.client.retrieve(
            question=question.strip(), dataset_ids=dataset_ids, page_size=limit,
            similarity_threshold=threshold, vector_similarity_weight=vector_weight,
            rerank_id=rerank_id or None, keyword=keyword, use_kg=use_kg, **options,
        )
