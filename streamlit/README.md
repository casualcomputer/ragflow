# RAGFlow Streamlit

A modular Python application with a Streamlit frontend for RAGFlow. It retains the
real backend and makes its frontend workflows available through dedicated screens,
ordinary forms, node/connection editing, and JSON configuration.

## Run

Install [uv](https://docs.astral.sh/uv/) and Git:

```bash
uv sync --extra dev
uv run ragflow-studio
```

Alternatively: `uv run streamlit run app.py`.
Python 3.13 is selected automatically because the pinned upstream SDK requires it.
A built wheel includes the app launcher, public login key, and connector presets.

In the sidebar, enter your RAGFlow server URL and choose **Sign in** or **API key**.
The URL is the backend origin, without `/api/v1`. Environment defaults:

```bash
export RAGFLOW_BASE_URL=http://localhost:9380
export RAGFLOW_API_KEY=your-ragflow-api-key
export RAGFLOW_ADMIN_URL=http://localhost:9381
uv run ragflow-studio
```

The admin service has its own URL and credentials in **Administration**; no tenant
credentials are sent there automatically. Login/password encryption matches the
upstream web app. Deployments with a custom login public key can paste that PEM in
the authentication form. The app never writes credentials to disk or caches them
globally. Connection changes clear local results, configuration, and conversations.
Use HTTPS when connecting to a remote server.

Deploy RAGFlow using the instructions for your server revision:
<https://github.com/infiniflow/ragflow>. Backend storage, inference providers, and
parser infrastructure must be running. This application does not simulate results.

To start a real local backend with local embedding/chat models:
`uv run python scripts/local_backend.py start`.
See [local deployment and live testing](docs/LOCAL_BACKEND.md) for addresses,
generated login credentials, restart commands, and verified workflows.

For the full stack inside a **SageMaker Studio Code Editor space**, use the
[Studio deployment profile and proxy guidance](docs/SAGEMAKER.md). It avoids
Docker port mappings and keeps backend requests inside the space. Actual AWS
deployment remains to be verified.

## Start with the essential workflows

1. **Models & providers**: list/add a provider, create its instance with credentials,
   add models, view their configured IDs, and set default chat/embedding models.
2. **Datasets**: create a dataset, upload documents, start parsing, refresh status,
   inspect/edit chunks, and configure parser/metadata settings.
3. **Retrieval**: test hybrid search with thresholds, filters, reranker, and graph.
   PDF matches offer original-file download, selectable text, zoom, and passage
   outlines/navigation when the parser returns page coordinates. Chat sources use
   the same viewer. Scanned PDFs need a working OCR parser; not every parser or
   file format provides PDF coordinates.
4. **Chat / Agents**: create/configure assistants, run agents with Begin inputs and
   attachments, stream answers/references, and resume saved conversations.
5. **Workflow editor**: load a workflow/template or create a draft; edit nodes,
   parameters, and connections; save the draft. **Workflows & pipelines** provides
   publishing, version restore, execution/debugging, cancellation, and logs.
6. **Connectors / MCP servers**: configure/test sources or tool servers; sync data
   into a dataset and inspect logs. Connector creation offers 38 upstream presets.
7. **Sharing & embeds**: create a beta-token shared Streamlit page and iframe link.
   Set the public Streamlit URL to an address visitors can reach; the Streamlit
   server itself must be able to reach the RAGFlow backend.

Additional workspaces cover files/versioning, memory, knowledge graphs/logs,
search applications, skills/compilation, account/team management, chat channels,
tracing, speech/model tools, service status, and administrator operations.

Each management workspace has an **Action** selector. Simple request fields have
ordinary controls; nested/provider-specific objects and lists accept JSON. Use
**Edit complete request as JSON** to supply additional supported backend options.
Results, identifiers, logs, downloads, and exports appear below the form. Deletes
require confirmation. No API operation runs merely by opening a management screen.

[Functionality coverage and limits](docs/FEATURE_PARITY.md) ·
[Management action reference](docs/API_ACTIONS.md) ·
[Upstream guide acceptance tracker](docs/GUIDE_COVERAGE.md)

## Packages and backend boundary

- `ragflow_core`: SDK application services plus authenticated HTTP transport,
  source-backed operation definitions, login encryption, and canonical DSL editing.
- `ragflow_ui`: separate Streamlit modules for knowledge, retrieval, conversations,
  memory, workflows, management forms, authentication, and shared pages.

Both import packages ship in one installable distribution. The core has no
Streamlit imports and can be used independently:

```python
import os
from ragflow_core import connect, DatasetService, RetrievalService
from ragflow_core.http import FrontendAPI
from ragflow_core.operations import ManagementService

url, key = os.environ["RAGFLOW_BASE_URL"], os.environ["RAGFLOW_API_KEY"]
client = connect(url, key)
datasets = DatasetService(client).list()
models = ManagementService(FrontendAPI(url, key)).execute("Models & providers:models")
```

The inspected upstream server is Go; its Python SDK is a client. This project's
Python packages orchestrate that backend. OCR, chunking, embeddings, indexing,
inference, persistence, authorization, and workflow execution still run on RAGFlow.
This is not a Python rewrite or extraction of that server.

The interface exposes backend functionality; it does not reproduce every graphical
interaction of the original web UI. Enterprise/stubbed features still require the
appropriate backend edition. See the parity document for precise differences.

## Verify and build

```bash
uv run pytest
uv build
```

Default tests cover source route contracts, real SDK object handling, HTTP payloads,
uploads/downloads/streams, login encryption, frontend interactions, workflow edits,
and credential separation using mocked backend responses. Opt-in
`RAGFLOW_LIVE=1 uv run pytest tests/test_live_backend.py -v` verifies a real local
server, ingestion, retrieval, model inference, chat citations, and persistence.
The [live test report](docs/LOCAL_BACKEND.md) states the tested server version and
the workflows that remain unverified.

## Source and attribution

SDK/server reference: `bb7b3c28888c21e1610678d3d7b8c2094265a644`. The SDK is pinned
to that exact Git commit. Use a compatible RAGFlow server; API contracts can differ
on older releases. The bundled public login key and connector defaults originate
from that revision; see [NOTICE](NOTICE) and [LICENSE.upstream](LICENSE.upstream).
No private keys or backend implementation are bundled.

Implementation follows the requested
[Karpathy guidelines](https://github.com/multica-ai/andrej-karpathy-skills/blob/main/skills/karpathy-guidelines/SKILL.md):
explicit assumptions, modular changes, and verifiable behavior.
