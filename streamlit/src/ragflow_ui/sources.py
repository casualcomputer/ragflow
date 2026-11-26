"""Authenticated source downloads and PDF previews shared by knowledge/search."""
from pathlib import PurePosixPath
from math import isfinite

import streamlit as st
from streamlit_pdf_viewer import pdf_viewer


def pdf_annotations(positions):
    """Convert RAGFlow's 1-based page/x0/x1/y0/y1 PDF-point rectangles."""
    annotations = []
    for position in positions if isinstance(positions, (list, tuple)) else []:
        if not isinstance(position, (list, tuple)) or len(position) != 5:
            continue
        if any(isinstance(value, bool) or not isinstance(value, (int, float))
               or not isfinite(value) for value in position):
            continue
        page, x0, x1, y0, y1 = position
        if page < 1 or int(page) != page or x0 < 0 or y0 < 0 or x1 <= x0 or y1 <= y0:
            continue
        annotations.append({"page": int(page), "x": x0, "y": y0,
                            "width": x1 - x0, "height": y1 - y0,
                            "color": "#d97706", "border": "solid"})
    return annotations


def original_document(service, dataset_id, document_id, name, *, key, positions=None):
    """Fetch on request, keep bytes in this connection's session, never expose a token URL."""
    if not dataset_id or not document_id:
        return
    filename = PurePosixPath(name or "document").name
    is_pdf = filename.lower().endswith(".pdf")
    cache_key = f"source_bytes:{dataset_id}:{document_id}"
    if st.button("View PDF" if is_pdf else "Prepare original download", key=key + ":load"):
        st.session_state[cache_key] = service.download(dataset_id, document_id)
    if cache_key in st.session_state:
        content = st.session_state[cache_key]
        st.download_button("Download PDF" if is_pdf else "Download original", content,
                           file_name=filename, mime="application/pdf" if is_pdf else None,
                           key=key + ":download")
        if is_pdf:
            annotations = pdf_annotations(positions)
            target = None
            if annotations:
                target = st.selectbox("Highlighted passage", range(1, len(annotations) + 1),
                    format_func=lambda i: f"Passage {i} · page {annotations[i - 1]['page']}",
                    key=key + ":passage")
                st.caption("Outlined passages mark this source chunk. Select a passage to jump to it.")
            elif positions is not None:
                st.caption("This parser returned no usable page coordinates; passage highlighting is unavailable.")
            # Bundled JavaScript/worker assets use relative component URLs, including behind a proxy.
            # Original bytes arrive through the authenticated Python connection, never a token-bearing URL.
            pdf_viewer(content, width="100%", height=550, key=key + ":pdf",
                       annotations=annotations, render_text=True, zoom_level="auto",
                       scroll_to_annotation=target, scroll_behavior="instant")


def references(reference, documents, *, key):
    """Preview both SDK references and the frontend completion reference envelope."""
    from .common import record
    value = record(reference)
    chunks = value.get("chunks", []) if isinstance(value, dict) else value
    with st.expander("Sources"):
        if isinstance(chunks, list):
            for index, chunk in enumerate(chunks):
                if not isinstance(chunk, dict):
                    continue
                name = chunk.get("document_name") or chunk.get("docnm_kwd") or "Source"
                st.write(f"[{index + 1}] {name}")
                st.write(chunk.get("content") or chunk.get("content_with_weight") or "")
                original_document(documents, chunk.get("dataset_id") or chunk.get("kb_id"),
                    chunk.get("document_id") or chunk.get("doc_id"), name,
                    positions=chunk.get("positions", []), key=f"{key}:{index}")
        with st.expander("Reference details"):
            st.json(value)
