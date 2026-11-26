import json

import streamlit as st


def record(item):
    if hasattr(item, "to_json"):
        return record(item.to_json())
    if isinstance(item, dict):
        return {key: record(value) for key, value in item.items()}
    if isinstance(item, (list, tuple)):
        return [record(value) for value in item]
    return item


def label(item):
    return f"{getattr(item, 'name', None) or getattr(item, 'title', None) or item.id} · {item.id[:8]}"


def json_text(value):
    return json.dumps(record(value), indent=2, ensure_ascii=False)


def object_input(label, value, key):
    # Parse only on submit so an incomplete edit does not stop the entire page.
    return st.text_area(label, json_text(value), height=180, key=key)


def lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def confirm_delete(label, key):
    confirmed = st.checkbox(f"Confirm {label.lower()}", key=f"{key}:confirm")
    return st.button(label, disabled=not confirmed, key=f"{key}:delete")


def saved_messages(session):
    result = []
    for message in record(getattr(session, "messages", [])) or []:
        if not isinstance(message, dict):
            continue
        result.append({"role": message.get("role", "assistant"),
                       "content": message.get("content", ""),
                       "reference": message.get("reference")})
    return result


def choose(title, items, *, key=None, formatter=label):
    by_id = {item.id: item for item in items}
    selected = st.selectbox(title, list(by_id), key=key,
                            format_func=lambda item_id: formatter(by_id[item_id]))
    return by_id[selected] if selected is not None else None


def choose_many(title, items, *, key=None):
    by_id = {item.id: item for item in items}
    selected = st.multiselect(title, list(by_id), key=key,
                              format_func=lambda item_id: label(by_id[item_id]))
    return [by_id[item_id] for item_id in selected]
