"""HTTP transport for RAGFlow frontend APIs absent from its Python SDK."""
from dataclasses import dataclass
import json
import re
from urllib.parse import urlsplit

import requests

from .validation import InputError


class BackendError(RuntimeError):
    pass


@dataclass
class Download:
    content: bytes
    content_type: str
    filename: str


def validate_url(url):
    parsed = urlsplit(url.strip())
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise InputError("Enter a server URL using HTTP or HTTPS, without credentials or a query.")
    return url.strip().rstrip("/")


def authorization(token):
    return token if token.lower().startswith("bearer ") else f"Bearer {token}"


class FrontendAPI:
    def __init__(self, base_url, token="", *, timeout=(10, 300)):
        self.base_url = validate_url(base_url)
        self.token = token.strip()
        self.timeout = timeout
        self.password_public_key = None

    def response(self, method, path, *, params=None, body=None, files=None, stream=False):
        if not path.startswith("/") or "?" in path or "#" in path or ".." in path.split("/"):
            raise InputError("Invalid API resource path.")
        headers = {"Authorization": authorization(self.token)} if self.token else {}
        try:
            response = requests.request(
                method, self.base_url + "/api/v1" + path, headers=headers,
                params=params, json=body if files is None else None,
                data=body if files is not None else None, files=files,
                timeout=self.timeout, stream=stream, allow_redirects=False,
            )
        except requests.Timeout as error:
            raise BackendError("The backend timed out. Check the operation status before retrying a write.") from error
        except requests.RequestException as error:
            raise BackendError("Cannot reach the backend. Check its URL and network connection.") from error
        if not 200 <= response.status_code < 300:
            self._error(response, body)
        return response

    def _error(self, response, body=None):
        try:
            payload = response.json()
            message = str(payload.get("message", "Request failed"))
            code = payload.get("code", response.status_code)
        except (ValueError, AttributeError):
            message, code = "Request failed", response.status_code
        secrets = [self.token]
        def collect(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if any(part in key.lower() for part in ("key", "password", "secret", "token", "credential")):
                        if isinstance(item, str):
                            secrets.append(item)
                    collect(item)
            elif isinstance(value, list):
                for item in value:
                    collect(item)
        collect(body)
        for secret in secrets:
            if secret:
                message = message.replace(secret, "[redacted]")
        raise BackendError(f"Backend error {code}: {message[:1000]}")

    def request(self, method, path, *, params=None, body=None, files=None):
        response = self.response(method, path, params=params, body=body, files=files)
        try:
            if "attachment" in response.headers.get("Content-Disposition", "").lower():
                raise ValueError("attachment")
            payload = response.json()
        except ValueError:
            disposition = response.headers.get("Content-Disposition", "")
            match = re.search(r'filename="?([^";]+)', disposition)
            return Download(response.content, response.headers.get("Content-Type", "application/octet-stream"),
                            match.group(1) if match else "download")
        if isinstance(payload, dict) and payload.get("code", 0) != 0:
            self._error(response, body)
        return payload.get("data", payload) if isinstance(payload, dict) else payload

    def events(self, method, path, *, params=None, body=None):
        """Parse complete SSE events, including multiline data and JSON errors."""
        response = self.response(method, path, params=params, body=body, stream=True)
        try:
            if "text/event-stream" not in response.headers.get("Content-Type", ""):
                payload = response.json()
                if isinstance(payload, dict) and payload.get("code", 0) != 0:
                    self._error(response, body)
                yield payload
                return
            data = []
            event_name = None
            for line in response.iter_lines(decode_unicode=True):
                if isinstance(line, bytes):
                    line = line.decode("utf-8")
                if line.startswith("event:"):
                    event_name = line[6:].strip()
                elif line.startswith("data:"):
                    data.append(line[5:].lstrip())
                elif not line and data:
                    raw = "\n".join(data)
                    data.clear()
                    if raw == "[DONE]":
                        return
                    yield self._event(raw, event_name)
                    event_name = None
            if data and "\n".join(data) != "[DONE]":
                yield self._event("\n".join(data), event_name)
        except requests.RequestException as error:
            raise BackendError("The response stream was interrupted. Check run status before retrying.") from error
        finally:
            response.close()

    def _event(self, raw, event_name=None):
        try:
            value = json.loads(raw)
        except ValueError:
            return {"content": raw}
        if event_name == "error" or (isinstance(value, dict) and value.get("event") == "error"):
            raise BackendError("The backend reported a run error. Check the execution logs.")
        if isinstance(value, dict) and value.get("code", 0) != 0:
            # Do not echo arbitrary streamed payloads or secrets in an exception.
            raise BackendError(f"The backend run failed (code {value['code']}). Check its logs.")
        return value
