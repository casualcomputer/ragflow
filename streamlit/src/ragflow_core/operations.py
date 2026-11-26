"""Source-backed action definitions shared by the services and Streamlit forms.

Paths and payload presets correspond to the pinned upstream Go router/handlers.
Complex provider-specific or workflow-specific objects remain editable JSON.
"""
from dataclasses import dataclass, field
import re
from urllib.parse import quote

from .validation import InputError


@dataclass(frozen=True)
class Operation:
    id: str
    group: str
    title: str
    method: str
    path: str
    body: dict | None = None
    query: dict = field(default_factory=dict)
    description: str = ""
    upload: bool = False
    stream: bool = False
    destructive: bool = False

    @property
    def parameters(self):
        return re.findall(r"\{(\w+)\}", self.path)

    def resource(self, parameters):
        result = self.path
        for name in self.parameters:
            value = str(parameters.get(name, "")).strip()
            if not value or value in {".", ".."}:
                raise InputError(f"{name.replace('_', ' ').title()} is required.")
            result = result.replace("{" + name + "}", quote(value, safe=""))
        return result


OPERATIONS = {}


def action(group, key, title, method, path, body=None, query=None, **options):
    identifier = f"{group}:{key}"
    if identifier in OPERATIONS:
        raise RuntimeError("Duplicate operation: " + identifier)
    OPERATIONS[identifier] = Operation(identifier, group, title, method, path,
                                       body, query or {}, **options)


PAGING = {"page": 1, "page_size": 30}

# Model setup: discover provider -> create instance -> add model -> set defaults.
G = "Models & providers"
action(G, "providers", "List providers", "GET", "/providers")
action(G, "catalog", "Browse all model definitions", "GET", "/all-models")
action(G, "add_provider", "Add provider", "PUT", "/providers", {"provider_name": "OpenAI"})
action(G, "show_provider", "Provider details", "GET", "/providers/{provider}")
action(G, "catalog_models", "Provider model catalog", "GET", "/providers/{provider}/models")
action(G, "instances", "List provider instances", "GET", "/providers/{provider}/instances")
action(G, "create_instance", "Create provider instance", "POST", "/providers/{provider}/instances",
       {"instance_name": "default", "api_key": "", "base_url": "", "region": "", "model_info": []},
       description="Add a provider first. Model info is a list of model_name/model_type/max_tokens/extra objects. API key may be a string or a provider-specific object in JSON mode.")
action(G, "instance", "Provider instance details", "GET", "/providers/{provider}/instances/{instance}")
action(G, "edit_instance", "Update provider instance", "PUT", "/providers/{provider}/instances/{instance}",
       {"instance_name": "", "api_key": "", "clear_api_key": False, "base_url": "", "region": "", "model_info": []})
action(G, "test_instance", "Test saved provider connection", "GET", "/providers/{provider}/instances/{instance}/connection")
action(G, "balance", "Provider balance", "GET", "/providers/{provider}/instances/{instance}/balance")
action(G, "instance_models", "List configured models", "GET", "/providers/{provider}/instances/{instance}/models")
action(G, "add_model", "Add model to instance", "POST", "/providers/{provider}/instances/{instance}/models",
       {"model_name": "", "model_type": ["chat"], "max_tokens": 8192, "extra": {}})
action(G, "edit_model", "Edit model or enable/disable", "PATCH", "/providers/{provider}/instances/{instance}/models/{model_name}",
       {"status": "1", "max_tokens": 8192, "model_type": ["chat"], "extra": {}})
action(G, "models", "Available models and IDs", "GET", "/models")
action(G, "defaults", "Current default models", "GET", "/models/default")
action(G, "set_default", "Set default model", "PATCH", "/models/default", {"model_type": "chat", "model_id": ""},
       description="Use a configured model ID from Available models. Repeat for embedding, chat, rerank, image2text, speech2text, or tts as supported by your server.")
action(G, "delete_models", "Delete configured models", "DELETE", "/providers/{provider}/instances/{instance}/models", {"model_name": []})
action(G, "delete_instance", "Delete provider instances", "DELETE", "/providers/{provider}/instances", {"instances": []})
action(G, "delete_provider", "Delete provider", "DELETE", "/providers/{provider}")
action(G, "test_chat", "Test chat model", "POST", "/chat/to-model", {"model_id": "", "messages": [{"role": "user", "content": "Hello"}], "stream": False})
action(G, "model_groups", "List model groups", "GET", "/models/groups", description="Requires a server edition that implements model groups; the public backend returns Not Implemented.")
action(G, "create_model_group", "Create model group", "POST", "/models/groups", {"name": ""})
action(G, "model_group", "Model group details", "GET", "/models/groups/{group_id}")
action(G, "delete_model_group", "Delete model group", "DELETE", "/models/groups/{group_id}")

G = "Connectors"
action(G, "list", "List data sources", "GET", "/connectors", query=PAGING)
action(G, "create", "Create data source", "POST", "/connectors",
       {"name": "", "source": "", "config": {}, "refresh_freq": 60, "prune_freq": 0, "timeout_secs": 600},
       description="Source and config must match the connector type. Read the source configuration guide below; frequencies are minutes.")
action(G, "get", "Data source details", "GET", "/connectors/{connector_id}")
action(G, "update", "Update or schedule data source", "PATCH", "/connectors/{connector_id}",
       {"refresh_freq": 60, "prune_freq": 0, "timeout_secs": 600, "reschedule": True})
action(G, "credentials", "Replace data source configuration", "PATCH", "/connectors/{connector_id}", {"config": {}})
action(G, "test", "Test saved data source", "POST", "/connectors/{connector_id}/test", {})
action(G, "sync", "Sync data source to dataset", "POST", "/connectors/{connector_id}/rebuild", {"kb_id": ""})
action(G, "resume", "Resume failed sync", "POST", "/connectors/{connector_id}/resume-failed-sync", {"kb_id": "", "task_id": ""})
action(G, "logs", "Data source logs", "GET", "/connectors/{connector_id}/logs", query=PAGING)
action(G, "all_logs", "All sync logs", "GET", "/connectors/sync-logs", query=PAGING)
action(G, "delete", "Delete data source", "DELETE", "/connectors/{connector_id}")
action(G, "google_start", "Start Google OAuth", "POST", "/connectors/google/oauth/web/start", {"credentials": {}},
       description="Supply the Google OAuth client credentials. Open the returned authorization_url, then poll using its flow_id.")
action(G, "google_result", "Get Google OAuth result", "POST", "/connectors/google/oauth/web/result", {"flow_id": ""})
action(G, "box_start", "Start Box OAuth", "POST", "/connectors/box/oauth/web/start", {"client_id": "", "client_secret": ""})
action(G, "box_result", "Get Box OAuth result", "POST", "/connectors/box/oauth/web/result", {"flow_id": ""})

G = "MCP servers"
action(G, "list", "List MCP servers", "GET", "/mcp/servers", query=PAGING)
action(G, "create", "Add MCP server", "POST", "/mcp/servers",
       {"name": "", "url": "", "server_type": "streamable-http", "description": "", "headers": {}, "variables": {}, "timeout": 30.0})
action(G, "get", "MCP server details / export", "GET", "/mcp/servers/{mcp_id}")
action(G, "update", "Update MCP server", "PUT", "/mcp/servers/{mcp_id}", {"name": "", "url": "", "server_type": "streamable-http", "headers": {}, "variables": {}})
action(G, "test", "Test MCP server / list tools", "POST", "/mcp/servers/{mcp_id}/test", {"url": "", "server_type": "streamable-http", "headers": {}, "variables": {}, "timeout": 30.0})
action(G, "import", "Import MCP servers", "POST", "/mcp/servers/import", {"mcpServers": {}})
action(G, "delete", "Delete MCP server", "DELETE", "/mcp/servers/{mcp_id}")
action(G, "tools", "Available LLM tools", "GET", "/plugin/tools")

G = "Workflows & pipelines"
action(G, "list", "List workflows and pipelines", "GET", "/agents", query={**PAGING, "canvas_category": "dataflow_canvas"})
action(G, "templates", "Agent templates", "GET", "/agents/templates")
action(G, "pipelines", "Builtin ingestion templates", "GET", "/pipelines", query={"type": "builtin"})
action(G, "pipeline", "Ingestion template definition", "GET", "/pipelines/{pipeline_id}")
action(G, "components", "Component catalog and parameters", "GET", "/components")
action(G, "create", "Create workflow / ingestion pipeline", "POST", "/agents",
       {"title": "", "description": "", "canvas_category": "dataflow_canvas", "permission": "me", "dsl": {}},
       description="Use agent_canvas for an agent workflow or dataflow_canvas for ingestion. Load a template first, then paste its DSL or use the Workflow editor below.")
action(G, "get", "Workflow definition", "GET", "/agents/{canvas_id}")
action(G, "update", "Save workflow definition", "PUT", "/agents/{canvas_id}", {"title": "", "dsl": {}})
action(G, "run", "Run workflow / debug", "POST", "/agents/{canvas_id}/run", {"user_input": ""}, query={"session_id": "", "version": ""}, stream=True)
action(G, "publish", "Publish workflow version", "POST", "/agents/{canvas_id}/publish", {"alias": "", "description": ""})
action(G, "versions", "Workflow version history", "GET", "/agents/{canvas_id}/versions")
action(G, "version", "Inspect workflow version", "GET", "/agents/{canvas_id}/versions/{version_id}")
action(G, "version_update", "Edit version metadata", "PATCH", "/agents/{canvas_id}/versions/{version_id}", {"title": "", "description": "", "alias": ""})
action(G, "apply", "Restore version to draft", "POST", "/agents/{canvas_id}/versions/{version_id}/apply", {})
action(G, "delete_version", "Delete workflow version", "DELETE", "/agents/{canvas_id}/versions/{version_id}")
action(G, "delete", "Delete workflow / pipeline", "DELETE", "/agents/{canvas_id}")
action(G, "component_form", "Component input schema", "GET", "/agents/{canvas_id}/components/{component_id}/input-form")
action(G, "debug", "Debug component", "POST", "/agents/{canvas_id}/components/{component_id}/debug", {"params": {}, "include_model_inputs": False}, stream=True)
action(G, "logs", "Execution logs", "GET", "/agents/{canvas_id}/logs/{message_id}")
action(G, "cancel", "Cancel running session", "POST", "/tasks/{session_id}/cancel", {})
action(G, "tags", "Update workflow tags", "PUT", "/agents/{canvas_id}/tags", {"tags": []})
action(G, "reset", "Reset workflow runtime", "POST", "/agents/{canvas_id}/reset", {}, destructive=True)
action(G, "webhook_logs", "Webhook logs", "GET", "/agents/{canvas_id}/webhook/logs")
action(G, "webhook_create", "Create webhook credential", "POST", "/agents/{canvas_id}/webhook/credentials", {})
action(G, "webhook_revoke", "Revoke webhook credential", "DELETE", "/agents/{canvas_id}/webhook/credentials")

G = "Files & versions"
action(G, "list", "Browse files and folders", "GET", "/files", query={**PAGING, "parent_id": "", "keywords": ""})
action(G, "folder", "Create folder", "POST", "/files", {"name": "", "parent_id": "", "type": "folder"})
action(G, "upload", "Upload files to folder", "POST", "/files", query={"parent_id": ""}, upload=True)
action(G, "download", "Download file", "GET", "/files/{file_id}")
action(G, "ancestors", "Folder ancestors", "GET", "/files/{file_id}/ancestors")
action(G, "move", "Move or rename files", "POST", "/files/move", {"src_file_ids": [], "dest_file_id": "", "new_name": ""})
action(G, "link", "Link files to datasets", "POST", "/files/link-to-datasets", {"file_ids": [], "kb_ids": []})
action(G, "delete", "Delete files or folders", "DELETE", "/files", {"ids": []})
action(G, "changes", "Uncommitted folder changes", "GET", "/folders/{folder_id}/changes")
action(G, "commits", "Folder version history", "GET", "/folders/{folder_id}/commits", query=PAGING)
action(G, "commit", "Create folder snapshot", "POST", "/folders/{folder_id}/commits", {"message": "", "files": []})
action(G, "commit_tree", "Snapshot file tree", "GET", "/folders/{folder_id}/commits/{commit_id}/tree")
action(G, "diff", "Compare snapshots", "GET", "/folders/{folder_id}/commits/diff", query={"from": "", "to": ""})
action(G, "version_file", "Download file from snapshot", "GET", "/folders/{folder_id}/commits/{commit_id}/files/{file_id}/content")
action(G, "file_versions", "File version history", "GET", "/workspace-files/{file_id}/versions")

G = "Knowledge tools"
action(G, "graph", "Inspect knowledge graph", "GET", "/datasets/{dataset_id}/graph")
action(G, "embedding", "Check embedding configuration", "POST", "/datasets/{dataset_id}/embedding/check", {})
action(G, "ingestion_summary", "Ingestion summary", "GET", "/datasets/{dataset_id}/ingestions/summary")
action(G, "ingestions", "Ingestion history", "GET", "/datasets/{dataset_id}/ingestions", query=PAGING)
action(G, "ingestion_log", "Ingestion run details", "GET", "/datasets/{dataset_id}/ingestions/{log_id}")
action(G, "progress", "Ingestion progress", "GET", "/datasets/{dataset_id}/ingestions/{log_id}/progress")
action(G, "messages", "Ingestion messages", "GET", "/datasets/{dataset_id}/ingestions/{log_id}/messages", query=PAGING)
action(G, "tasks", "All ingestion tasks", "GET", "/datasets/ingestion/tasks", query=PAGING)
action(G, "stop", "Stop ingestion tasks", "PUT", "/datasets/ingestion/tasks", {"tasks": []})
action(G, "remove_tasks", "Remove ingestion tasks", "DELETE", "/datasets/ingestion/tasks", {"tasks": []})
action(G, "metadata", "Dataset metadata summary", "GET", "/datasets/{dataset_id}/metadata/summary")
action(G, "apply_parser", "Apply dataset parser configuration to documents", "POST", "/datasets/{dataset_id}/documents/apply-parser-config", {"document_ids": []})
action(G, "document_graph", "Document structure graph", "GET", "/datasets/{dataset_id}/documents/{document_id}/structure/graph")
action(G, "claims", "Document claims", "GET", "/datasets/{dataset_id}/documents/{document_id}/structure/claims")
action(G, "preview", "Document preview", "GET", "/documents/{document_id}/preview")
action(G, "thumbnail", "Document thumbnail", "GET", "/documents/{document_id}/thumbnail")
action(G, "compilation", "Compilation status", "GET", "/datasets/{dataset_id}/compilation/status")
action(G, "artifacts", "Compiled knowledge pages", "GET", "/datasets/{dataset_id}/artifacts", query=PAGING)
action(G, "topics", "Knowledge topics", "GET", "/datasets/{dataset_id}/artifacts/topics")
action(G, "artifact_graph", "Compiled knowledge graph", "GET", "/datasets/{dataset_id}/artifacts/graph")
action(G, "navigation", "Knowledge navigation", "GET", "/datasets/{dataset_id}/navigation")
action(G, "skills", "Compiled dataset skills", "GET", "/datasets/{dataset_id}/skills")
action(G, "skill_page", "Read compiled skill", "GET", "/datasets/{dataset_id}/skills/{skill_kwd}")
action(G, "delete_skill", "Delete compiled skill", "DELETE", "/datasets/{dataset_id}/skills/{skill_kwd}")

G = "Search applications"
action(G, "list", "List search applications", "GET", "/searches", query=PAGING)
action(G, "create", "Create search application", "POST", "/searches", {"name": "", "description": ""})
action(G, "get", "Search application settings", "GET", "/searches/{search_id}")
action(G, "update", "Save search application settings", "PUT", "/searches/{search_id}", {"name": "", "description": "", "search_config": {}})
action(G, "search", "Run search application", "POST", "/searches/{search_id}/completions", {"question": "", "kb_ids": []}, stream=True)
action(G, "delete", "Delete search application", "DELETE", "/searches/{search_id}")

G = "Skills & compilation"
action(G, "spaces", "List skill spaces", "GET", "/skills/spaces", query=PAGING)
action(G, "create_space", "Create skill space", "POST", "/skills/spaces", {"name": "", "description": "", "embd_id": "", "rerank_id": ""})
action(G, "space", "Skill space details", "GET", "/skills/spaces/{space_id}")
action(G, "update_space", "Update skill space", "PUT", "/skills/spaces/{space_id}", {"name": "", "description": "", "embd_id": "", "rerank_id": "", "top_k": 10})
action(G, "delete_space", "Delete skill space", "DELETE", "/skills/spaces/{space_id}")
action(G, "config", "Skill search configuration", "GET", "/skills/config", query={"space_id": ""})
action(G, "update_config", "Save skill search configuration", "POST", "/skills/config", {"space_id": "", "embd_id": "", "rerank_id": "", "top_k": 10})
action(G, "search", "Search skills", "POST", "/skills/search", {"query": "", "space_id": "", "page": 1, "page_size": 30})
action(G, "index", "Index skills", "POST", "/skills/index", {"space_id": "", "embd_id": "", "skills": []})
action(G, "reindex", "Reindex skill space", "POST", "/skills/reindex", {"space_id": "", "embd_id": ""})
action(G, "builtins", "Builtin compilation templates", "GET", "/compilation-templates/builtins")
action(G, "presets", "Wiki presets", "GET", "/compilation-templates/wiki-presets")
action(G, "groups", "Compilation template groups", "GET", "/compilation-template-groups", query=PAGING)
action(G, "group", "Template group details", "GET", "/compilation-template-groups/{group_id}")
action(G, "create_group", "Create template group", "POST", "/compilation-template-groups", {"name": "", "templates": []})
action(G, "update_group", "Update template group", "PUT", "/compilation-template-groups/{group_id}", {"name": "", "templates": []})
action(G, "delete_group", "Delete template group", "DELETE", "/compilation-template-groups/{group_id}")

G = "Account & team"
action(G, "me", "My profile", "GET", "/users/me")
action(G, "settings", "Update profile", "PATCH", "/users/me", {"nickname": "", "language": "English", "timezone": "America/Toronto", "color_schema": "light"})
action(G, "tenants", "My teams and invitations", "GET", "/tenants")
action(G, "invite_accept", "Accept team invitation", "PATCH", "/tenants/{tenant_id}", {"agree": True})
action(G, "members", "Team members", "GET", "/tenants/{tenant_id}/users")
action(G, "invite", "Invite team member", "POST", "/tenants/{tenant_id}/users", {"email": ""})
action(G, "remove", "Remove team member", "DELETE", "/tenants/{tenant_id}/users", {"user_id": ""})
action(G, "keys", "List API keys and share tokens", "GET", "/system/tokens")
action(G, "create_key", "Create API key / share token", "POST", "/system/tokens", {"name": ""})
action(G, "delete_key", "Revoke API key / share token", "DELETE", "/system/tokens/{token}")

G = "System & channels"
for key, title, path in [
    ("version", "Server version", "/system/version"), ("status", "Service status", "/system/status"),
    ("hardware", "Hardware", "/system/hardware"), ("environment", "Environment configuration", "/system/environments"),
    ("chat_stats", "Chat usage", "/system/stats/chat"), ("model_stats", "Model usage", "/system/stats/model"),
    ("group_stats", "Group usage", "/system/stats/group"), ("quota", "Quota", "/system/quota"),
    ("doc_analyzers", "Available document analyzers", "/system/doc-analyzers"),
    ("log_level", "Logging configuration", "/system/config/log"),
    ("channels", "Chat channels", "/chat-channels"), ("langfuse", "Tracing configuration", "/langfuse/api-key"),
]:
    action(G, key, title, "GET", path)
action(G, "set_log", "Set logging level", "PUT", "/system/config/log", {"pkg_name": "", "level": "INFO"})
action(G, "create_channel", "Create chat channel", "POST", "/chat-channels", {"name": "", "channel": "", "config": {}, "chat_id": "", "agent_id": ""})
action(G, "channel", "Chat channel details", "GET", "/chat-channels/{channel_id}")
action(G, "channel_runtime", "Chat channel runtime", "GET", "/chat-channels/{channel_id}/runtime")
action(G, "edit_channel", "Update chat channel", "PATCH", "/chat-channels/{channel_id}", {"name": "", "config": {}})
action(G, "delete_channel", "Delete chat channel", "DELETE", "/chat-channels/{channel_id}")
action(G, "set_langfuse", "Configure Langfuse tracing", "PUT", "/langfuse/api-key", {"public_key": "", "secret_key": "", "host": ""})
action(G, "remove_langfuse", "Remove Langfuse configuration", "DELETE", "/langfuse/api-key")

G = "Conversation tools"
action(G, "get", "Inspect saved conversation and message IDs", "GET", "/chats/{chat_id}/sessions/{session_id}")
action(G, "delete_message", "Delete conversation message", "DELETE", "/chats/{chat_id}/sessions/{session_id}/messages/{msg_id}")
action(G, "feedback", "Save message feedback", "PUT", "/chats/{chat_id}/sessions/{session_id}/messages/{msg_id}/feedback", {"thumbup": True})
action(G, "agentic", "Agentic RAG configuration", "GET", "/chats/{chat_id}/agentic-rag")
action(G, "mindmap", "Generate mind map", "POST", "/chat/mindmap", {"question": "", "kb_ids": []}, stream=True)
action(G, "recommendation", "Recommend questions", "POST", "/chat/recommendation", {"question": "", "kb_ids": []}, stream=True)
action(G, "upload", "Upload agent attachment", "POST", "/agents/{canvas_id}/upload", upload=True)
action(G, "attachment", "Download agent attachment", "GET", "/agents/attachments/{attachment_id}/download")

G = "Administration"
for key, title, path in [
    ("auth", "Check administrator access", "/admin/auth"), ("users", "List users", "/admin/users"),
    ("user", "User details", "/admin/users/{username}"), ("services", "Services", "/admin/services"),
    ("service", "Service details", "/admin/services/{service_name}"), ("variables", "Runtime variables", "/admin/variables"),
    ("configs", "Server configuration", "/admin/configs"), ("hardware", "Hardware", "/admin/hardware"),
    ("environment", "Environment", "/admin/environments"), ("version", "Version", "/admin/version"),
    ("ingestors", "Ingestors", "/admin/ingestors"), ("sandbox_providers", "Sandbox providers", "/admin/sandbox/providers"),
    ("sandbox_schema", "Sandbox provider schema", "/admin/sandbox/providers/{provider_id}/schema"),
    ("sandbox", "Sandbox configuration", "/admin/sandbox/config"),
]:
    action(G, key, title, "GET", path)
action(G, "create_user", "Create user", "POST", "/admin/users", {"username": "", "password": "", "nickname": "", "role": "user"})
action(G, "delete_user", "Delete user", "DELETE", "/admin/users/{username}")
action(G, "password", "Change user password", "PUT", "/admin/users/{username}/password", {"new_password": ""})
action(G, "activation", "Activate / deactivate user", "PUT", "/admin/users/{username}/activate", {"activate_status": "on"})
action(G, "grant", "Grant administrator role", "PUT", "/admin/users/{username}/admin", {})
action(G, "revoke", "Revoke administrator role", "DELETE", "/admin/users/{username}/admin")
action(G, "restart", "Restart service", "PUT", "/admin/services/{service_name}", {}, destructive=True)
action(G, "stop", "Stop service", "DELETE", "/admin/services/{service_name}")
action(G, "start", "Start service", "POST", "/admin/services/{service_name}", {})
action(G, "set_sandbox", "Save sandbox configuration", "POST", "/admin/sandbox/config", {"provider_type": "", "config": {}, "set_active": True})
action(G, "test_sandbox", "Test sandbox connection", "POST", "/admin/sandbox/test", {"provider_type": "", "config": {}})


# Model tools and speech are available without rebuilding the original audio UI.
G = "Model tools & audio"
action(G, "embedding", "Test embeddings", "POST", "/embeddings", {"model_id": "", "texts": ["Hello"], "dimension": 0})
action(G, "rerank", "Test reranker", "POST", "/rerank", {"model_id": "", "query": "", "documents": [], "top_n": 10})
action(G, "speech", "Read text aloud", "POST", "/chat/audio/speech", {"text": ""})
action(G, "transcribe", "Transcribe audio file", "POST", "/chat/audio/transcription", upload=True)
action(G, "custom_speech", "Speech with selected model", "POST", "/audio/speech", {"model_id": "", "text": "", "stream": False, "tts_config": {}})
action(G, "ocr", "OCR a file URL", "POST", "/file/ocr", {"model_id": "", "url": ""})
action(G, "parse", "Parse a file URL", "POST", "/file/parse", {"model_id": "", "url": ""})


action("Workflows & pipelines", "pipeline_debug", "Debug pipeline with uploaded file references", "POST", "/agents/chat/completions", {"agent_id": "", "query": "", "files": [], "stream": False}, description="Upload files using Conversation tools first; paste the returned file objects into files. The response includes chunks and a message_id for execution logs.")
action("Connectors", "pause", "Pause connector", "PATCH", "/connectors/{connector_id}", {"status": "cancel"})
action("Connectors", "schedule", "Schedule connector", "PATCH", "/connectors/{connector_id}", {"status": "schedule"})
action("Administration", "set_variable", "Set runtime variable", "PUT", "/admin/variables", {"var_name": "", "var_value": ""})
action("Administration", "log_config", "Logging configuration", "GET", "/admin/config/log")
action("Administration", "set_log", "Set logging level", "PUT", "/admin/config/log", {"level": "INFO"})

def groups():
    return list(dict.fromkeys(operation.group for operation in OPERATIONS.values()))


class ManagementService:
    def __init__(self, api):
        self.api = api

    def execute(self, operation_id, *, parameters=None, body=None, query=None, files=None):
        operation = OPERATIONS[operation_id]
        path = operation.resource(parameters or {})
        if operation_id in {"Administration:create_user", "Administration:password"} and body:
            from .auth import encrypt_password
            body = dict(body)
            for key in ("password", "new_password"):
                if key in body:
                    body[key] = encrypt_password(body[key], self.api.password_public_key)
        if operation.stream:
            return self.api.events(operation.method, path, params=query, body=body)
        return self.api.request(operation.method, path, params=query, body=body, files=files)
