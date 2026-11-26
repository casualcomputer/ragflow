# Management actions

Routes target `/api/v1` on the configured backend. Complex fields accept JSON.
These are source-checked contracts, not proof that every server edition enables every action.

## Models & providers

| Action | Method and path | Body fields |
| --- | --- | --- |
| List providers | `GET /providers` | — |
| Browse all model definitions | `GET /all-models` | — |
| Add provider | `PUT /providers` | provider_name |
| Provider details | `GET /providers/{provider}` | — |
| Provider model catalog | `GET /providers/{provider}/models` | — |
| List provider instances | `GET /providers/{provider}/instances` | — |
| Create provider instance | `POST /providers/{provider}/instances` | instance_name, api_key, base_url, region, model_info |
| Provider instance details | `GET /providers/{provider}/instances/{instance}` | — |
| Update provider instance | `PUT /providers/{provider}/instances/{instance}` | instance_name, api_key, clear_api_key, base_url, region, model_info |
| Test saved provider connection | `GET /providers/{provider}/instances/{instance}/connection` | — |
| Provider balance | `GET /providers/{provider}/instances/{instance}/balance` | — |
| List configured models | `GET /providers/{provider}/instances/{instance}/models` | — |
| Add model to instance | `POST /providers/{provider}/instances/{instance}/models` | model_name, model_type, max_tokens, extra |
| Edit model or enable/disable | `PATCH /providers/{provider}/instances/{instance}/models/{model_name}` | status, max_tokens, model_type, extra |
| Available models and IDs | `GET /models` | — |
| Current default models | `GET /models/default` | — |
| Set default model | `PATCH /models/default` | model_type, model_id |
| Delete configured models | `DELETE /providers/{provider}/instances/{instance}/models` | model_name |
| Delete provider instances | `DELETE /providers/{provider}/instances` | instances |
| Delete provider | `DELETE /providers/{provider}` | — |
| Test chat model | `POST /chat/to-model` | model_id, messages, stream |
| List model groups | `GET /models/groups` | — |
| Create model group | `POST /models/groups` | name |
| Model group details | `GET /models/groups/{group_id}` | — |
| Delete model group | `DELETE /models/groups/{group_id}` | — |

## Connectors

| Action | Method and path | Body fields |
| --- | --- | --- |
| List data sources | `GET /connectors` | — |
| Create data source | `POST /connectors` | name, source, config, refresh_freq, prune_freq, timeout_secs |
| Data source details | `GET /connectors/{connector_id}` | — |
| Update or schedule data source | `PATCH /connectors/{connector_id}` | refresh_freq, prune_freq, timeout_secs, reschedule |
| Replace data source configuration | `PATCH /connectors/{connector_id}` | config |
| Test saved data source | `POST /connectors/{connector_id}/test` | — |
| Sync data source to dataset | `POST /connectors/{connector_id}/rebuild` | kb_id |
| Resume failed sync | `POST /connectors/{connector_id}/resume-failed-sync` | kb_id, task_id |
| Data source logs | `GET /connectors/{connector_id}/logs` | — |
| All sync logs | `GET /connectors/sync-logs` | — |
| Delete data source | `DELETE /connectors/{connector_id}` | — |
| Start Google OAuth | `POST /connectors/google/oauth/web/start` | credentials |
| Get Google OAuth result | `POST /connectors/google/oauth/web/result` | flow_id |
| Start Box OAuth | `POST /connectors/box/oauth/web/start` | client_id, client_secret |
| Get Box OAuth result | `POST /connectors/box/oauth/web/result` | flow_id |
| Pause connector | `PATCH /connectors/{connector_id}` | status |
| Schedule connector | `PATCH /connectors/{connector_id}` | status |

## MCP servers

| Action | Method and path | Body fields |
| --- | --- | --- |
| List MCP servers | `GET /mcp/servers` | — |
| Add MCP server | `POST /mcp/servers` | name, url, server_type, description, headers, variables, timeout |
| MCP server details / export | `GET /mcp/servers/{mcp_id}` | — |
| Update MCP server | `PUT /mcp/servers/{mcp_id}` | name, url, server_type, headers, variables |
| Test MCP server / list tools | `POST /mcp/servers/{mcp_id}/test` | url, server_type, headers, variables, timeout |
| Import MCP servers | `POST /mcp/servers/import` | mcpServers |
| Delete MCP server | `DELETE /mcp/servers/{mcp_id}` | — |
| Available LLM tools | `GET /plugin/tools` | — |

## Workflows & pipelines

| Action | Method and path | Body fields |
| --- | --- | --- |
| List workflows and pipelines | `GET /agents` | — |
| Agent templates | `GET /agents/templates` | — |
| Builtin ingestion templates | `GET /pipelines` | — |
| Ingestion template definition | `GET /pipelines/{pipeline_id}` | — |
| Component catalog and parameters | `GET /components` | — |
| Create workflow / ingestion pipeline | `POST /agents` | title, description, canvas_category, permission, dsl |
| Workflow definition | `GET /agents/{canvas_id}` | — |
| Save workflow definition | `PUT /agents/{canvas_id}` | title, dsl |
| Run workflow / debug | `POST /agents/{canvas_id}/run` | user_input |
| Publish workflow version | `POST /agents/{canvas_id}/publish` | alias, description |
| Workflow version history | `GET /agents/{canvas_id}/versions` | — |
| Inspect workflow version | `GET /agents/{canvas_id}/versions/{version_id}` | — |
| Edit version metadata | `PATCH /agents/{canvas_id}/versions/{version_id}` | title, description, alias |
| Restore version to draft | `POST /agents/{canvas_id}/versions/{version_id}/apply` | — |
| Delete workflow version | `DELETE /agents/{canvas_id}/versions/{version_id}` | — |
| Delete workflow / pipeline | `DELETE /agents/{canvas_id}` | — |
| Component input schema | `GET /agents/{canvas_id}/components/{component_id}/input-form` | — |
| Debug component | `POST /agents/{canvas_id}/components/{component_id}/debug` | params, include_model_inputs |
| Execution logs | `GET /agents/{canvas_id}/logs/{message_id}` | — |
| Cancel running session | `POST /tasks/{session_id}/cancel` | — |
| Update workflow tags | `PUT /agents/{canvas_id}/tags` | tags |
| Reset workflow runtime | `POST /agents/{canvas_id}/reset` | — |
| Webhook logs | `GET /agents/{canvas_id}/webhook/logs` | — |
| Create webhook credential | `POST /agents/{canvas_id}/webhook/credentials` | — |
| Revoke webhook credential | `DELETE /agents/{canvas_id}/webhook/credentials` | — |
| Debug pipeline with uploaded file references | `POST /agents/chat/completions` | agent_id, query, files, stream |

## Files & versions

| Action | Method and path | Body fields |
| --- | --- | --- |
| Browse files and folders | `GET /files` | — |
| Create folder | `POST /files` | name, parent_id, type |
| Upload files to folder | `POST /files` | multipart file |
| Download file | `GET /files/{file_id}` | — |
| Folder ancestors | `GET /files/{file_id}/ancestors` | — |
| Move or rename files | `POST /files/move` | src_file_ids, dest_file_id, new_name |
| Link files to datasets | `POST /files/link-to-datasets` | file_ids, kb_ids |
| Delete files or folders | `DELETE /files` | ids |
| Uncommitted folder changes | `GET /folders/{folder_id}/changes` | — |
| Folder version history | `GET /folders/{folder_id}/commits` | — |
| Create folder snapshot | `POST /folders/{folder_id}/commits` | message, files |
| Snapshot file tree | `GET /folders/{folder_id}/commits/{commit_id}/tree` | — |
| Compare snapshots | `GET /folders/{folder_id}/commits/diff` | — |
| Download file from snapshot | `GET /folders/{folder_id}/commits/{commit_id}/files/{file_id}/content` | — |
| File version history | `GET /workspace-files/{file_id}/versions` | — |

## Knowledge tools

| Action | Method and path | Body fields |
| --- | --- | --- |
| Inspect knowledge graph | `GET /datasets/{dataset_id}/graph` | — |
| Check embedding configuration | `POST /datasets/{dataset_id}/embedding/check` | — |
| Ingestion summary | `GET /datasets/{dataset_id}/ingestions/summary` | — |
| Ingestion history | `GET /datasets/{dataset_id}/ingestions` | — |
| Ingestion run details | `GET /datasets/{dataset_id}/ingestions/{log_id}` | — |
| Ingestion progress | `GET /datasets/{dataset_id}/ingestions/{log_id}/progress` | — |
| Ingestion messages | `GET /datasets/{dataset_id}/ingestions/{log_id}/messages` | — |
| All ingestion tasks | `GET /datasets/ingestion/tasks` | — |
| Stop ingestion tasks | `PUT /datasets/ingestion/tasks` | tasks |
| Remove ingestion tasks | `DELETE /datasets/ingestion/tasks` | tasks |
| Dataset metadata summary | `GET /datasets/{dataset_id}/metadata/summary` | — |
| Apply dataset parser configuration to documents | `POST /datasets/{dataset_id}/documents/apply-parser-config` | document_ids |
| Document structure graph | `GET /datasets/{dataset_id}/documents/{document_id}/structure/graph` | — |
| Document claims | `GET /datasets/{dataset_id}/documents/{document_id}/structure/claims` | — |
| Document preview | `GET /documents/{document_id}/preview` | — |
| Document thumbnail | `GET /documents/{document_id}/thumbnail` | — |
| Compilation status | `GET /datasets/{dataset_id}/compilation/status` | — |
| Compiled knowledge pages | `GET /datasets/{dataset_id}/artifacts` | — |
| Knowledge topics | `GET /datasets/{dataset_id}/artifacts/topics` | — |
| Compiled knowledge graph | `GET /datasets/{dataset_id}/artifacts/graph` | — |
| Knowledge navigation | `GET /datasets/{dataset_id}/navigation` | — |
| Compiled dataset skills | `GET /datasets/{dataset_id}/skills` | — |
| Read compiled skill | `GET /datasets/{dataset_id}/skills/{skill_kwd}` | — |
| Delete compiled skill | `DELETE /datasets/{dataset_id}/skills/{skill_kwd}` | — |

## Search applications

| Action | Method and path | Body fields |
| --- | --- | --- |
| List search applications | `GET /searches` | — |
| Create search application | `POST /searches` | name, description |
| Search application settings | `GET /searches/{search_id}` | — |
| Save search application settings | `PUT /searches/{search_id}` | name, description, search_config |
| Run search application | `POST /searches/{search_id}/completions` | question, kb_ids |
| Delete search application | `DELETE /searches/{search_id}` | — |

## Skills & compilation

| Action | Method and path | Body fields |
| --- | --- | --- |
| List skill spaces | `GET /skills/spaces` | — |
| Create skill space | `POST /skills/spaces` | name, description, embd_id, rerank_id |
| Skill space details | `GET /skills/spaces/{space_id}` | — |
| Update skill space | `PUT /skills/spaces/{space_id}` | name, description, embd_id, rerank_id, top_k |
| Delete skill space | `DELETE /skills/spaces/{space_id}` | — |
| Skill search configuration | `GET /skills/config` | — |
| Save skill search configuration | `POST /skills/config` | space_id, embd_id, rerank_id, top_k |
| Search skills | `POST /skills/search` | query, space_id, page, page_size |
| Index skills | `POST /skills/index` | space_id, embd_id, skills |
| Reindex skill space | `POST /skills/reindex` | space_id, embd_id |
| Builtin compilation templates | `GET /compilation-templates/builtins` | — |
| Wiki presets | `GET /compilation-templates/wiki-presets` | — |
| Compilation template groups | `GET /compilation-template-groups` | — |
| Template group details | `GET /compilation-template-groups/{group_id}` | — |
| Create template group | `POST /compilation-template-groups` | name, templates |
| Update template group | `PUT /compilation-template-groups/{group_id}` | name, templates |
| Delete template group | `DELETE /compilation-template-groups/{group_id}` | — |

## Account & team

| Action | Method and path | Body fields |
| --- | --- | --- |
| My profile | `GET /users/me` | — |
| Update profile | `PATCH /users/me` | nickname, language, timezone, color_schema |
| My teams and invitations | `GET /tenants` | — |
| Accept team invitation | `PATCH /tenants/{tenant_id}` | agree |
| Team members | `GET /tenants/{tenant_id}/users` | — |
| Invite team member | `POST /tenants/{tenant_id}/users` | email |
| Remove team member | `DELETE /tenants/{tenant_id}/users` | user_id |
| List API keys and share tokens | `GET /system/tokens` | — |
| Create API key / share token | `POST /system/tokens` | name |
| Revoke API key / share token | `DELETE /system/tokens/{token}` | — |

## System & channels

| Action | Method and path | Body fields |
| --- | --- | --- |
| Server version | `GET /system/version` | — |
| Service status | `GET /system/status` | — |
| Hardware | `GET /system/hardware` | — |
| Environment configuration | `GET /system/environments` | — |
| Chat usage | `GET /system/stats/chat` | — |
| Model usage | `GET /system/stats/model` | — |
| Group usage | `GET /system/stats/group` | — |
| Quota | `GET /system/quota` | — |
| Available document analyzers | `GET /system/doc-analyzers` | — |
| Logging configuration | `GET /system/config/log` | — |
| Chat channels | `GET /chat-channels` | — |
| Tracing configuration | `GET /langfuse/api-key` | — |
| Set logging level | `PUT /system/config/log` | pkg_name, level |
| Create chat channel | `POST /chat-channels` | name, channel, config, chat_id, agent_id |
| Chat channel details | `GET /chat-channels/{channel_id}` | — |
| Chat channel runtime | `GET /chat-channels/{channel_id}/runtime` | — |
| Update chat channel | `PATCH /chat-channels/{channel_id}` | name, config |
| Delete chat channel | `DELETE /chat-channels/{channel_id}` | — |
| Configure Langfuse tracing | `PUT /langfuse/api-key` | public_key, secret_key, host |
| Remove Langfuse configuration | `DELETE /langfuse/api-key` | — |

## Conversation tools

| Action | Method and path | Body fields |
| --- | --- | --- |
| Inspect saved conversation and message IDs | `GET /chats/{chat_id}/sessions/{session_id}` | — |
| Delete conversation message | `DELETE /chats/{chat_id}/sessions/{session_id}/messages/{msg_id}` | — |
| Save message feedback | `PUT /chats/{chat_id}/sessions/{session_id}/messages/{msg_id}/feedback` | thumbup |
| Agentic RAG configuration | `GET /chats/{chat_id}/agentic-rag` | — |
| Generate mind map | `POST /chat/mindmap` | question, kb_ids |
| Recommend questions | `POST /chat/recommendation` | question, kb_ids |
| Upload agent attachment | `POST /agents/{canvas_id}/upload` | multipart file |
| Download agent attachment | `GET /agents/attachments/{attachment_id}/download` | — |

## Administration

| Action | Method and path | Body fields |
| --- | --- | --- |
| Check administrator access | `GET /admin/auth` | — |
| List users | `GET /admin/users` | — |
| User details | `GET /admin/users/{username}` | — |
| Services | `GET /admin/services` | — |
| Service details | `GET /admin/services/{service_name}` | — |
| Runtime variables | `GET /admin/variables` | — |
| Server configuration | `GET /admin/configs` | — |
| Hardware | `GET /admin/hardware` | — |
| Environment | `GET /admin/environments` | — |
| Version | `GET /admin/version` | — |
| Ingestors | `GET /admin/ingestors` | — |
| Sandbox providers | `GET /admin/sandbox/providers` | — |
| Sandbox provider schema | `GET /admin/sandbox/providers/{provider_id}/schema` | — |
| Sandbox configuration | `GET /admin/sandbox/config` | — |
| Create user | `POST /admin/users` | username, password, nickname, role |
| Delete user | `DELETE /admin/users/{username}` | — |
| Change user password | `PUT /admin/users/{username}/password` | new_password |
| Activate / deactivate user | `PUT /admin/users/{username}/activate` | activate_status |
| Grant administrator role | `PUT /admin/users/{username}/admin` | — |
| Revoke administrator role | `DELETE /admin/users/{username}/admin` | — |
| Restart service | `PUT /admin/services/{service_name}` | — |
| Stop service | `DELETE /admin/services/{service_name}` | — |
| Start service | `POST /admin/services/{service_name}` | — |
| Save sandbox configuration | `POST /admin/sandbox/config` | provider_type, config, set_active |
| Test sandbox connection | `POST /admin/sandbox/test` | provider_type, config |
| Set runtime variable | `PUT /admin/variables` | var_name, var_value |
| Logging configuration | `GET /admin/config/log` | — |
| Set logging level | `PUT /admin/config/log` | level |

## Model tools & audio

| Action | Method and path | Body fields |
| --- | --- | --- |
| Test embeddings | `POST /embeddings` | model_id, texts, dimension |
| Test reranker | `POST /rerank` | model_id, query, documents, top_n |
| Read text aloud | `POST /chat/audio/speech` | text |
| Transcribe audio file | `POST /chat/audio/transcription` | multipart file |
| Speech with selected model | `POST /audio/speech` | model_id, text, stream, tts_config |
| OCR a file URL | `POST /file/ocr` | model_id, url |
| Parse a file URL | `POST /file/parse` | model_id, url |
