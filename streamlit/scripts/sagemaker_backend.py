"""Full backend inside a SageMaker Studio Code Editor space.

Requires domain Docker access to be enabled. Uses the supported `sagemaker`
network and persistent bind mounts; no host port mappings or named volumes.
Run `uv run python scripts/sagemaker_backend.py prepare` to inspect the config.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from local_backend import SECRET_KEYS, setup_account

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
API = "http://127.0.0.1:9380"


def build_config(storage):
    storage = Path(storage).resolve()
    config = deepcopy(json.loads((DEPLOY / "compose.json").read_text()))
    config["name"] = "ragflow-streamlit-studio"
    config.pop("networks", None)
    config.pop("volumes", None)
    for name, service in config["services"].items():
        service.pop("networks", None)
        service.pop("ports", None)
        service["network_mode"] = "sagemaker"
        for volume in service.get("volumes", []):
            if volume["type"] == "volume":
                volume["type"] = "bind"
                volume["source"] = str(storage / "data" / volume["source"])
            elif name == "ragflow-cpu":
                volume["source"] = str(storage / "logs")
            else:
                volume["source"] = str((DEPLOY / volume["source"]).resolve())
                volume["read_only"] = True
        environment = service.setdefault("environment", {})
        for key in ("MYSQL_HOST", "MINIO_HOST", "ES_HOST", "KVROCKS_HOST", "NATS_HOST", "CLICKHOUSE_HOST"):
            if key in environment:
                environment[key] = "127.0.0.1"
        if name == "ragflow-cpu":
            environment.update(RAGFLOW_HOST="127.0.0.1", CLICKHOUSE_TCP_PORT="9900")
            service["entrypoint"] = ["bash", "/ragflow/entrypoint-studio.sh"]
            service["volumes"].extend([
                {"type": "bind", "source": str(DEPLOY / "entrypoint-sagemaker.sh"),
                 "target": "/ragflow/entrypoint-studio.sh", "read_only": True},
                {"type": "bind", "source": str(DEPLOY / "service_conf.sagemaker.yaml.template"),
                 "target": "/ragflow/conf/service_conf.yaml.template", "read_only": True},
            ])
        elif name == "es01":
            environment.update({"network.host": "127.0.0.1", "node.store.allow_mmap": "false"})
            service.pop("ulimits", None)
        elif name == "mysql":
            service["command"].append("--bind-address=127.0.0.1")
        elif name == "minio":
            service["command"] = ["server", "--address", "127.0.0.1:9000",
                                  "--console-address", "127.0.0.1:9001", "/data"]
        elif name == "kvrocks":
            environment["KVROCKS_BIND"] = "127.0.0.1"
        elif name == "nats":
            service["command"] = ["-c", "/etc/nats/studio.conf"]
            service["volumes"].append({"type": "bind",
                "source": str(DEPLOY / "nats-sagemaker.conf"),
                "target": "/etc/nats/studio.conf", "read_only": True})
        elif name == "clickhouse":
            service["volumes"].append({"type": "bind",
                "source": str(DEPLOY / "clickhouse-sagemaker.xml"),
                "target": "/etc/clickhouse-server/config.d/zz-studio.xml", "read_only": True})
            check = service["healthcheck"]["test"]
            check.extend(["--port", "9900"])
        elif name == "ollama":
            environment["OLLAMA_HOST"] = "127.0.0.1:11434"
    return config


def prepare(storage):
    storage.mkdir(parents=True, exist_ok=True)
    env = storage / ".env"
    if not env.exists():
        descriptor = os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as output:
            output.write("\n".join(key + "=" + secrets.token_hex(24) for key in SECRET_KEYS) + "\n")
    config = build_config(storage)
    for service in config["services"].values():
        for volume in service.get("volumes", []):
            source = Path(volume["source"])
            if source.is_relative_to(storage):
                source.mkdir(parents=True, exist_ok=True)
    path = storage / "compose.json"
    path.write_text(json.dumps(config, indent=2) + "\n")
    return path


def compose(storage, *args):
    subprocess.run(["docker", "compose", "--env-file", str(storage / ".env"),
                    "-f", str(storage / "compose.json"), *args], check=True)


def healthy():
    try:
        with urlopen(API + "/api/v1/system/healthz", timeout=5) as response:
            return json.load(response).get("status") == "ok"
    except (URLError, OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "start", "stop", "status"])
    parser.add_argument("--storage-dir", type=Path, default=Path.home() / "ragflow-studio-data",
                        help="Persistent EBS directory in the Studio space")
    parser.add_argument("--no-models", action="store_true")
    args = parser.parse_args()
    storage = args.storage_dir.expanduser().resolve()
    if args.action == "stop":
        compose(storage, "stop")
        return
    if args.action == "status":
        compose(storage, "ps")
        print("Backend healthy:", healthy())
        return
    path = prepare(storage)
    print("Studio Compose configuration:", path)
    if args.action == "prepare":
        return
    compose(storage, "up", "-d")
    deadline = time.monotonic() + 240
    while not healthy():
        if time.monotonic() > deadline:
            raise SystemExit("Backend did not become healthy. Inspect the generated Compose project's logs.")
        time.sleep(2)
    if not args.no_models:
        for model in ("nomic-embed-text", "qwen3:0.6b"):
            print("Downloading local model:", model, flush=True)
            request = Request("http://127.0.0.1:11434/api/pull", method="POST",
                headers={"Content-Type": "application/json"},
                data=json.dumps({"name": model, "stream": False}).encode())
            with urlopen(request, timeout=1800) as response:
                result = json.load(response)
            if result.get("status") != "success":
                raise SystemExit("Ollama model download did not finish successfully.")
    setup_account(not args.no_models, url=API, runtime=storage,
                  ollama_url="http://127.0.0.1:11434")
    print("Backend ready at", API)
    print("Generated local account:", storage / "test-account.json")
    print("Start the frontend: uv run ragflow-studio --server.address 127.0.0.1 --server.port 8501")


if __name__ == "__main__":
    main()
