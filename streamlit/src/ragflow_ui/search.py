import streamlit as st

from ragflow_core import DocumentService
from ragflow_core.validation import json_object
from .common import record, object_input, lines, json_text, choose_many
from .sources import original_document


def render(service, dataset_service):
    st.header("Retrieval testing")
    st.caption("Search the indexed content of your datasets, including PDFs. "
               "Upload and parse files in Datasets first; PDF matches include an original-document viewer.")
    page = st.number_input("Dataset page", 1, step=1, key="retrieval_page")
    selected = choose_many("Datasets", dataset_service.list(page=page))
    with st.form("retrieve"):
        question = st.text_area("Question")
        limit = st.slider("Results", 1, 100, 10)
        threshold = st.slider("Similarity threshold", 0.0, 1.0, 0.2)
        weight = st.slider("Vector similarity weight", 0.0, 1.0, 0.3)
        rerank = st.text_input("Reranker model ID (optional)")
        keyword = st.checkbox("Keyword matching")
        graph = st.checkbox("Use knowledge graph (requires graph indexing)")
        with st.expander("Advanced filters"):
            documents = st.text_area("Document IDs (one per line, optional)")
            languages = st.text_area("Cross-language search languages (one per line)")
            metadata = object_input("Metadata condition (JSON)", {}, "retrieval:metadata")
            top_k = st.number_input("Candidate chunks (top K)", 1, 10000, 1024)
        submit = st.form_submit_button("Search")
    if submit:
        chunks = service.search(question, [d.id for d in selected], limit=limit,
                                threshold=threshold, vector_weight=weight,
                                rerank_id=rerank, keyword=keyword, use_kg=graph,
                                document_ids=lines(documents) or None,
                                cross_languages=lines(languages), top_k=top_k,
                                metadata_condition=json_object(metadata) or None)
        st.session_state["retrieval_results"] = record(chunks)
    chunks = st.session_state.get("retrieval_results")
    if chunks is not None:
        if not chunks:
            st.info("No matching chunks. Try lowering the threshold.")
        st.download_button("Export retrieval results", json_text(chunks),
                           "retrieval.json", "application/json")
        documents = DocumentService(dataset_service)
        for index, chunk in enumerate(chunks):
            with st.expander(chunk.get("document_name") or "Source chunk", expanded=True):
                st.caption(f"Similarity: {chunk.get('similarity', 0):.3f} · "
                           f"Vector: {chunk.get('vector_similarity', 0):.3f} · "
                           f"Term: {chunk.get('term_similarity', 0):.3f}")
                st.write(chunk.get("content", ""))
                original_document(documents, chunk.get("dataset_id"), chunk.get("document_id"),
                                  chunk.get("document_name"), key=f"retrieval:source:{index}",
                                  positions=chunk.get("positions", []))
                with st.expander("Chunk details"):
                    st.json(chunk, expanded=False)
