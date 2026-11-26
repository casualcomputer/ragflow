"""Start/stop this project's real, loopback-only RAGFlow Docker deployment.

Run with `uv run python scripts/local_backend.py start`.
State and generated credentials live in the ignored .runtime/ragflow directory.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.request import urlopen
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime/ragflow"
URL = "http://127.0.0.1:9380"
SECRET_KEYS = ("MYSQL_PASSWORD", "MINIO_PASSWORD", "REDIS_PASSWORD",
               "ELASTIC_PASSWORD", "CLICKHOUSE_PASSWORD", "ADMIN_DEFAULT_PASSWORD")


def compose(*args):
    subprocess.run(["docker", "compose", "--env-file", str(RUNTIME / ".env"),
                    "-f", str(ROOT / "deploy/compose.json"), *args], check=True)


def private_json(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as output:
        json.dump(value, output, indent=2)
    path.chmod(0o600)


def health():
    try:
        with urlopen(URL + "/api/v1/system/healthz", timeout=5) as response:
            return json.load(response)
    except (URLError, OSError, ValueError):
        return {}


def setup_account(models, *, url=URL, runtime=RUNTIME, ollama_url="http://ollama:11434"):
    from ragflow_core.auth import register, sign_in
    from ragflow_core.http import FrontendAPI
    path = runtime / "test-account.json"
    if path.exists():
        account = json.loads(path.read_text())
    else:
        account = {"email": "streamlit-local@example.test", "nickname": "Streamlit local",
                   "password": secrets.token_urlsafe(24)}
        register(FrontendAPI(url), **account)
        private_json(path, account)
    token, _ = sign_in(FrontendAPI(url), account["email"], account["password"])
    api = FrontendAPI(url, token)
    private_json(runtime / "connection.json", {"url": url, "token": token})
    if not models:
        return
    providers = api.request("GET", "/providers")
    if not any(item.get("name") == "Ollama" for item in providers):
        api.request("PUT", "/providers", body={"provider_name": "Ollama"})
    instances = api.request("GET", "/providers/Ollama/instances")
    if not any(item.get("name", item.get("instance_name")) == "local" for item in instances):
        api.request("POST", "/providers/Ollama/instances", body={
            "instance_name": "local", "base_url": ollama_url, "api_key": "",
            "model_info": [
                {"model_name": "nomic-embed-text:latest", "model_type": ["embedding"],
                 "max_tokens": 8192, "extra": {}},
                {"model_name": "qwen3:0.6b", "model_type": ["chat"],
                 "max_tokens": 4096, "extra": {}},
            ],
        })
    for model in api.request("GET", "/models"):
        if model["provider_name"] == "Ollama" and model["instance_name"] == "local":
            api.request("PATCH", "/models/default", body={
                "model_type": model["model_type"][0], "model_id": model["model_id"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop", "status"])
    parser.add_argument("--no-models", action="store_true", help="Skip model downloads and configuration")
    args = parser.parse_args()
    if args.action == "status":
        print(json.dumps(health(), indent=2))
        return
    if args.action == "stop":
        compose("stop")  # Keep the database, models, documents, and credentials.
        return
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "logs").mkdir(exist_ok=True)
    env = RUNTIME / ".env"
    if not env.exists():
        descriptor = os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as output:
            output.write("\n".join(key + "=" + secrets.token_hex(24) for key in SECRET_KEYS) + "\n")
    compose("up", "-d")
    deadline = time.monotonic() + 180
    while health().get("status") != "ok":
        if time.monotonic() >= deadline:
            raise SystemExit("Backend did not become healthy. Inspect docker compose logs.")
        time.sleep(2)
    if not args.no_models:
        for model in ("nomic-embed-text", "qwen3:0.6b"):
            compose("exec", "-T", "ollama", "ollama", "pull", model)
    setup_account(not args.no_models)
    print("RAGFlow ready: " + URL + "; original frontend: http://127.0.0.1:18080")
    print("Local login credentials: " + str(RUNTIME / "test-account.json"))


if __name__ == "__main__":
    main()
