from urllib.parse import urlsplit


def connect(base_url: str, api_key: str):
    """Create an SDK client without storing credentials globally."""
    parsed = urlsplit(base_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("RAGFlow URL must be an absolute HTTP or HTTPS URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("RAGFlow URL must not contain credentials, query, or fragment")
    if not api_key.strip():
        raise ValueError("A RAGFlow API key is required")
    from ragflow_sdk import RAGFlow
    token = api_key.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    return RAGFlow(api_key=token, base_url=base_url.strip().rstrip("/"))
