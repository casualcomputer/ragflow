# Real local RAGFlow deployment

```bash
uv run python scripts/local_backend.py start
uv run ragflow-studio --server.address 127.0.0.1 --server.port 8501
```

The first command starts an isolated Docker Compose project with RAGFlow v1.0.0,
Elasticsearch, MySQL, S3-compatible storage, Kvrocks, NATS, ClickHouse, and Ollama.
It downloads `nomic-embed-text` and `qwen3:0.6b`, creates a local test account, and
sets its default embedding and chat models. These are real local models; the small
chat model is intended for functional testing, not a quality benchmark.

| Service | Address |
| --- | --- |
| Streamlit | http://127.0.0.1:8501 |
| Original RAGFlow frontend | http://127.0.0.1:18080 |
| RAGFlow API | http://127.0.0.1:9380 |
| Administrator API | http://127.0.0.1:9381 |

Only these application ports are published, all on loopback. Storage and model
services are reached through the Docker network. Existing unrelated containers
are not changed. Docker images and model downloads require several GB of disk
space; CPU inference can take tens of seconds.

In Streamlit select **Sign in**, use server URL `http://127.0.0.1:9380`, and enter
the email and password from `.runtime/ragflow/test-account.json`. The same account
works in the original RAGFlow frontend. Generated infrastructure passwords and the
initial admin password are in `.runtime/ragflow/.env`; the admin email is
`admin@ragflow.io`. These files are ignored by Git and readable only by their owner.
The helper deliberately stores credentials for this local test deployment.

```bash
uv run python scripts/local_backend.py status
uv run python scripts/local_backend.py stop
```

Stopping preserves models, accounts, documents, and database volumes. `start` can
be run again. `start --no-models` skips model downloads and provider setup. The
Streamlit process is separate; stop it with Ctrl+C when started in a terminal.

For direct Compose commands:

```bash
docker compose --env-file .runtime/ragflow/.env -f deploy/compose.json ps
docker compose --env-file .runtime/ragflow/.env -f deploy/compose.json logs --tail 100 ragflow-cpu
```

## Live verification

```bash
RAGFLOW_LIVE=1 uv run pytest tests/test_live_backend.py -v
```

On 2026-11-25 four live tests passed against the official `infiniflow/ragflow:v1.0.0`
image, digest `sha256:ed8dff41a7530ed8fb037fe7479a7c535429d42fa8d00aec28b54bcbc056934d`.
They exercise real encrypted sign-in, dependency health, configured models,
dataset creation, original-file upload/download, asynchronous parsing, generated
chunks, hybrid retrieval, streaming chat, source references, persisted messages,
and cleanup of test-created chats and datasets. A real Streamlit AppTest checks
dataset selection and starting a new chat session. A workflow test creates a
Begin/Message graph, runs it, publishes it, lists its versions, and executes its
published agent through the SDK. HTTP and model responses are not mocked.
The ingestion/chat test completed with the local CPU models in about 20 seconds.

The run exposed two upstream SDK integration problems: its chat completion URL
does not match the server route, and its answer handling assumes cumulative
messages while the server emits deltas followed by a complete final answer.
`ragflow_core` now uses the frontend completion endpoint and assembles those
events correctly.

This is evidence for those workflows, not certification of every guide. The
current-main guides can describe features absent from the v1.0.0 image. Live PDF
OCR, external connector synchronization, MCP tools, the other workflow components,
knowledge compilation, channel providers, and multi-user permissions still need
their own acceptance tests and any required external configuration.

On 2026-11-26 a fifth live test was added for a real selectable-text PDF. It
uploads/downloads identical original bytes, waits for DeepDOC parsing, retrieves
the known fact `COPPER-918`, and validates parser-provided passage coordinates.
All five live tests passed in 28.54 seconds in the isolated shared-network
[Studio simulation](SAGEMAKER.md). No actual AWS deployment was exercised.

A browser test also uploaded/parsed the PDF in the ordinary local deployment,
searched it from Retrieval, and opened its original with text-aligned passage
outlines. The same flow worked at a nested authenticated Jupyter proxy path,
including the viewer's bundled JavaScript and PDF worker. Proof is saved at
`.runtime/ragflow/browser-tests/pdf-highlight-proxy.png`. These tests do not
establish scanned-page OCR, every PDF parser, arbitrary coordinate formats, or
all file formats. The parser must return coordinates for source highlighting.
