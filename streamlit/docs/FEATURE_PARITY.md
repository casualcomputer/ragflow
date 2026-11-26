# Frontend functionality coverage

Reference: RAGFlow commit `bb7b3c28888c21e1610678d3d7b8c2094265a644`.

The application combines dedicated Streamlit screens with functional management
forms for upstream HTTP APIs absent from the Python SDK. Backend inference,
parsing, storage, permissions, and execution still run in RAGFlow. A form-based
editor replaces drag-and-drop authoring; complex settings remain editable JSON.

## Available workflows

| Original frontend area | Available in Streamlit |
| --- | --- |
| Knowledge datasets | Create/configure/delete, parser and pipeline binding, automatic metadata |
| Documents and chunks | Upload, parsing status/start/cancel, metadata/parser settings, original download, chunk search/add/edit/enable/delete |
| PDF source inspection | Authenticated original preview/download, selectable text, zoom, parser-coordinate passage outlines and navigation in retrieval/chat sources |
| Ingestion operations | Histories, progress/messages, task stop/removal, parser configuration propagation, compilation status |
| Knowledge graph / compiled knowledge | Graph inspection, document graphs/claims, artifacts/topics/navigation, dataset skills |
| Models/providers | Provider catalog, add/remove, instance credentials/configuration, connection checks, configured models, enable/disable, default models |
| Data sources | Create/configure/test/sync, 38 upstream configuration presets, schedules/pause, failed-task resume, logs, Google/Box OAuth start/result |
| MCP | Server CRUD/import/export, configuration, connection/tool tests, available LLM tools |
| Workflow authoring | Load/import/template/new draft, node parameter forms, connection table/handles, complete DSL editing, export/save |
| Workflow lifecycle | Agent and ingestion templates, create/update/delete, publishing, versions/restore, component schema/debug, runs/cancel/logs, pipeline file debug, webhook credentials/logs |
| Chat | Name-only drafts, assistant settings, prompts/citations, model/retrieval configuration, Naive/Agentic mode selection, streaming answers/references, saved sessions/new/resume/rename/delete/export |
| Chat utilities | Message inspection/deletion/feedback, agentic RAG settings, recommendations/mindmap, agent attachments |
| Sharing | Shared Streamlit chat/agent page, beta-token links, iframe snippets, key creation/revocation |
| Search apps | Create/configure/delete, list/read, run search |
| Files | Upload/create folders, browse/download/move/rename/delete, link to datasets, history/snapshots/diff/file versions |
| Memory | Create/configure/delete, message list/search/append/content/status/forget |
| Skills and compilation | Skill space CRUD, search/index/reindex/configuration, builtin templates/presets, template group CRUD |
| User accounts | Login, registration when enabled, profile, password change, API keys |
| Teams | Membership/invitations, accept invite, list/invite/remove members |
| Channels and tracing | Chat channel configuration/runtime, Langfuse configuration |
| Model/audio tools | Embedding and reranker tests, speech playback/download, transcription upload, OCR/parse by URL |
| Operations/admin | Service health/stats/configuration, separate admin login, users/activation/password/admin roles, service control, runtime variables, sandbox configuration/testing |

The [action reference](API_ACTIONS.md) lists every management form's route and
request fields. These complement the dedicated dataset/retrieval/chat/agent/memory,
workflow editor, authentication, and shared-page screens.

## Actual remaining differences

- PDF passage outlines require valid parser-provided page coordinates. They are
  source-location overlays, not saved user annotations. The original viewer also
  consumes parser coordinates; parser/OCR failures cannot be fixed by the UI.
  Our source previews are opened from the Sources panel rather than inline
  clickable citation markers in the answer text.

- Specialized visual editors, graph diagrams/overlays, drag-and-drop canvas,
  side-by-side chat, and widget appearance customization are not reproduced.
  Underlying configuration remains accessible through node/connection forms and
  JSON where provided by the backend. Some actions require copying a resource ID
  from a listing into another form.
- SSO configuration, granular enterprise RBAC, billing/subscriptions, and
  enterprise-only connectors depend on APIs/features supplied by the deployed
  server edition. The pinned public backend has **Not Implemented** handlers for
  model groups; those actions are exposed for compatible editions and will show
  the backend's error on the public edition. Frontend code cannot enable a missing
  backend implementation.
- Existing message text cannot be patched through the pinned server's session
  API: it explicitly rejects `messages` updates. Inspection, deletion, feedback,
  and asking another question are available.
- Provider/connector-specific configuration is supported as JSON or source
  presets. Each external service still requires real credentials and compatible
  backend infrastructure. Registration and administrative actions remain subject
  to the backend's own permissions and configuration.
- The form editor preserves existing component/branch metadata but does not
  implement a complete semantic validator for all component types, loops, tools,
  or variable references. RAGFlow validates saved/executed workflows.

## Verification and limits

All configured management method/path pairs are checked against a snapshot of
routes extracted from the pinned Go routers. Streamlit tests render the management
forms, exercise provider creation, connector presets, login/admin isolation, saved
chat, local workflow authoring, and shared beta-token pages. Transport tests cover
multipart files, binary/JSON downloads, streaming, backend error handling, and
password encryption matching the upstream frontend.

The default tests mock backend responses. A real local RAGFlow v1.0.0 deployment
with local Ollama models is now available. Five opt-in live tests passed for
sign-in, storage/model health, document upload/download/parsing, chunks, retrieval,
grounded chat with citations, persisted messages, Streamlit dataset/chat screens,
and a simple workflow's execution, publishing, versions, and published agent session.
The PDF test validates DeepDOC passage coordinates and the original file; a browser
check confirms text-aligned outlines through a nested path proxy. See the
[deployment and test report](LOCAL_BACKEND.md).

Live OCR, external connector sync, advanced workflow components, multi-user authorization,
and the remaining guide workflows are not yet verified. The
[69-guide acceptance tracker](GUIDE_COVERAGE.md) records those limits. Route presence and JSON
configuration support alone do not establish functional guide coverage.

## Live acceptance sequence

1. Sign in, add a provider instance and embedding/chat models, then set defaults.
2. Create a dataset, upload a known document, parse it, inspect/edit chunks, and retrieve known text.
3. Create/configure an assistant; ask a grounded question; verify references and resume its saved session.
4. Load a workflow template, configure its nodes/models/datasets, save, test, publish, and inspect logs/versions.
5. Create/test a connector, sync it into the dataset, inspect logs, and pause/resume its schedule.
6. Add/test an MCP server; use its tools in a configured agent.
7. Exercise file operations, memory, skill/search applications, speech, and a shared page with disposable records.
8. Connect separately as an administrator and verify only permitted user/service operations.

## Refresh source contracts

```bash
uv run python scripts/audit_upstream_routes.py /path/to/pinned/ragflow
uv run python scripts/generate_action_reference.py
uv run pytest
```
