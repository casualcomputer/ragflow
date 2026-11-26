import streamlit as st

from ragflow_core import DocumentService
from ragflow_core.validation import json_object, require_name
from .common import record, object_input, json_text, confirm_delete, lines, choose, choose_many
from .sources import original_document


def dataset_settings(service, dataset):
    prefix = f"dataset:{dataset.id}"
    with st.expander("Dataset configuration"):
        with st.form(prefix):
            name = st.text_input("Dataset name", dataset.name)
            description = st.text_area("Description", getattr(dataset, "description", ""))
            permission = st.selectbox("Permission", ["me", "team"],
                                      index=int(getattr(dataset, "permission", "me") == "team"))
            parser = st.text_input("Parser ID", getattr(dataset, "parser_id", "") or "general")
            config = object_input("Parser configuration (JSON)",
                                  getattr(dataset, "parser_config", None) or {}, prefix + ":parser")
            if st.form_submit_button("Save dataset settings"):
                service.update(dataset.id, {"name": require_name(name), "description": description,
                                            "permission": permission, "parser_config": json_object(config),
                                            **({"parse_type": 1, "parser_id": parser}
                                               if not getattr(dataset, "pipeline_id", None) else {})})
                st.rerun()
        st.download_button("Export dataset configuration", json_text(dataset),
                           file_name=f"dataset-{dataset.id}.json", mime="application/json")
        with st.form(prefix + ":pipeline"):
            st.caption("Bind an existing published ingestion pipeline by its IDs.")
            pipeline = st.text_input("Pipeline ID")
            version = st.text_input("Pipeline version ID")
            if st.form_submit_button("Use ingestion pipeline"):
                service.update(dataset.id, {"parse_type": 2,
                                            "pipeline_id": require_name(pipeline),
                                            "pipeline_version_id": require_name(version)})
                st.rerun()
    with st.expander("Automatic metadata configuration"):
        metadata_key = prefix + ":metadata"
        if st.button("Load metadata configuration", key=prefix + ":load_metadata"):
            st.session_state[metadata_key] = json_text(service.metadata_config(dataset.id))
        if metadata_key in st.session_state:
            with st.form(prefix + ":metadata_form"):
                text = st.text_area("Metadata configuration (JSON)", key=metadata_key, height=180)
                if st.form_submit_button("Save metadata configuration"):
                    service.update_metadata_config(dataset.id, json_object(text))
                    st.success("Metadata configuration saved.")
    with st.expander("Delete dataset"):
        st.caption("Deletes the dataset and its documents from RAGFlow.")
        if confirm_delete("Delete dataset", prefix):
            service.delete([dataset.id])
            st.rerun()


def document_editor(service, dataset_id, document):
    prefix = f"document:{dataset_id}:{document.id}"
    with st.expander("Document settings and download"):
        with st.form(prefix + ":settings"):
            name = st.text_input("Document name", document.name)
            metadata = object_input("Document metadata (JSON)",
                                    getattr(document, "meta_fields", None) or {}, prefix + ":metadata")
            parser = object_input("Document parser configuration (JSON)",
                                  getattr(document, "parser_config", None) or {}, prefix + ":parser")
            if st.form_submit_button("Save document"):
                service.update(dataset_id, document.id, {"name": require_name(name),
                    "meta_fields": json_object(metadata), "parser_config": json_object(parser)})
                st.rerun()
        original_document(service, dataset_id, document.id, document.name, key=prefix + ":source")
    with st.expander("Chunks", expanded=True):
        page = st.number_input("Chunk page", 1, step=1, key=prefix + ":page")
        keywords = st.text_input("Filter chunks", key=prefix + ":filter")
        if not st.checkbox("Show chunk editor", key=prefix + ":show_chunks"):
            return
        chunks = service.chunks(dataset_id, document.id, page, keywords)
        st.caption(f"{len(chunks)} chunks on this page")
        if chunks:
            selected = choose("Chunk", chunks,
                                    formatter=lambda c: f"{c.id[:8]} · {c.content[:80]}",
                                    key=prefix + ":chunk")
            chunk_key = prefix + ":chunk:" + selected.id
            if document.name.lower().endswith(".pdf"):
                original_document(service, dataset_id, document.id, document.name,
                                  key=chunk_key + ":source", positions=getattr(selected, "positions", []))
            with st.form(chunk_key):
                content = st.text_area("Content", selected.content, height=220)
                keywords_text = st.text_area("Important keywords (one per line)",
                                            "\n".join(selected.important_keywords))
                questions = st.text_area("Questions (one per line)", "\n".join(selected.questions))
                available = st.checkbox("Available for retrieval", value=bool(selected.available))
                if st.form_submit_button("Save chunk"):
                    service.update_chunk(dataset_id, document.id, selected.id,
                        {"content": content, "important_keywords": lines(keywords_text),
                         "questions": lines(questions), "available": available})
                    st.rerun()
            st.json(record(selected), expanded=False)
            if confirm_delete("Delete chunk", chunk_key):
                service.delete_chunks(dataset_id, document.id, [selected.id])
                st.rerun()
        with st.form(prefix + ":add_chunk"):
            content = st.text_area("New chunk content")
            keywords_text = st.text_area("New chunk keywords (one per line)")
            questions = st.text_area("New chunk questions (one per line)")
            if st.form_submit_button("Add chunk"):
                service.add_chunk(dataset_id, document.id, content, lines(keywords_text), lines(questions))
                st.rerun()


def render(service):
    st.header("Knowledge datasets")
    st.caption("Upload PDFs, documents, spreadsheets, slides, images, email, or audio. "
               "Choose a compatible parser; OCR, vision, and audio may require additional models.")
    with st.expander("Create dataset"):
        with st.form("create_dataset"):
            name = st.text_input("Name")
            parser = st.text_input("Builtin parser ID", "general")
            embedding = st.text_input("Embedding model ID (optional)")
            if st.form_submit_button("Create"):
                service.create(name, parser, embedding)
                st.rerun()
    page = st.number_input("Dataset page", 1, step=1)
    items = service.list(page=page)
    if not items:
        st.info("No datasets on this page. Create one or change page.")
        return
    selected = choose("Dataset", items)
    prefix = f"knowledge:{selected.id}"
    files = st.file_uploader("Upload documents", accept_multiple_files=True, key=prefix + ":files")
    if st.button("Upload", disabled=not files):
        service.upload(selected.id, [(f.name, f.getvalue()) for f in files])
        st.success("Uploaded. Select documents below to start parsing.")
    doc_page = st.number_input("Document page", 1, step=1, key=prefix + ":page")
    keywords = st.text_input("Search documents", key=prefix + ":filter")
    docs = service.documents(selected.id, page=doc_page, keywords=keywords)
    st.dataframe([{
        "id": d.id, "name": d.name,
        "status": getattr(d, "ingestion_status", None) or getattr(d, "run", ""),
        "progress": getattr(d, "progress", 0), "chunks": getattr(d, "chunk_count", 0),
        "message": getattr(d, "progress_msg", ""),
    } for d in docs], width="stretch")
    chosen = choose_many("Documents", docs, key=prefix + ":chosen")
    left, middle, right = st.columns(3)
    if left.button("Start parsing", disabled=not chosen):
        service.parse(selected.id, [d.id for d in chosen])
        st.success("Parsing queued. Refresh to check progress.")
    if middle.button("Cancel parsing", disabled=not chosen):
        service.cancel(selected.id, [d.id for d in chosen])
        st.success("Cancellation requested.")
    if right.button("Refresh status"):
        st.rerun()
    documents = DocumentService(service)
    if not chosen:
        st.caption("Select one document above to preview/download its original and inspect its chunks.")
    if len(chosen) == 1:
        document_editor(documents, selected.id, chosen[0])
    if chosen:
        with st.expander("Delete selected documents"):
            if confirm_delete("Delete selected documents", prefix + ":documents"):
                documents.delete(selected.id, [d.id for d in chosen])
                st.rerun()
    dataset_settings(service, selected)
