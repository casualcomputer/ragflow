"""Match upstream web login: RSA PKCS1v15 of the base64-encoded password."""
import base64
from importlib.resources import files

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

from .http import BackendError
from .validation import InputError


def encrypt_password(password, public_pem=None):
    if not password:
        raise InputError("Enter a password.")
    pem = public_pem or files("ragflow_core").joinpath("login_public.pem").read_bytes()
    if isinstance(pem, str):
        pem = pem.encode()
    try:
        key = serialization.load_pem_public_key(pem)
        encrypted = key.encrypt(base64.b64encode(password.encode()), padding.PKCS1v15())
    except (ValueError, TypeError, AttributeError) as error:
        raise InputError("Cannot encrypt the password. Check the login public key and password length.") from error
    return base64.b64encode(encrypted).decode()


def sign_in(api, email, password, *, admin=False, public_pem=None):
    if not email.strip():
        raise InputError("Enter your email.")
    body = {"email": email.strip(), "password": encrypt_password(password, public_pem)}
    response = api.response("POST", "/admin/login" if admin else "/auth/login", body=body)
    payload = response.json()
    if payload.get("code", 0) != 0:
        api._error(response, body)
    token = response.headers.get("Authorization")
    if not token:
        raise BackendError("The backend did not return a login token.")
    return token, payload.get("data", {})


def register(api, email, nickname, password, public_pem=None):
    return api.request("POST", "/users", body={
        "email": email.strip(), "nickname": nickname.strip(),
        "password": encrypt_password(password, public_pem),
    })
