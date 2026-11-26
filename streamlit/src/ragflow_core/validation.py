import json


class InputError(ValueError):
    """A safe, user-facing validation error raised before sending a request."""


def json_object(text):
    try:
        value = json.loads(text)
    except (TypeError, json.JSONDecodeError) as error:
        raise InputError("Enter valid JSON.") from error
    if not isinstance(value, dict):
        raise InputError("Enter a JSON object, enclosed in braces.")
    return value


def require_ids(ids):
    if not ids or any(not item for item in ids):
        raise InputError("Select at least one item.")


def require_name(name):
    if not name.strip():
        raise InputError("A name is required.")
    return name.strip()
