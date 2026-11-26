from .validation import InputError


class ConversationService:
    """Chat and agent sessions share the upstream session interface."""

    def __init__(self, client):
        self.client = client

    def list(self, kind="chat", page=1):
        if kind == "chat":
            return self.client.list_chats(page=page, page_size=30)
        if kind == "agent":
            return self.client.list_agents(page=page, page_size=30)
        raise InputError("Unknown conversation kind")

    def create_chat(self, name, dataset_ids=None):
        if not name.strip():
            raise InputError("A name is required")
        return self.client.create_chat(name=name.strip(), dataset_ids=dataset_ids or [])

    @staticmethod
    def start(assistant):
        return assistant.create_session()

    @staticmethod
    def ask(session, question, *, inputs=None, release=None, files=None,
            thinking=None, llm_id=None, generation=None):
        if not question.strip() and not inputs:
            raise InputError("A question is required")
        # The pinned SDK targets a chat completion route absent from the server.
        # Use the same endpoint as the upstream frontend for real chat sessions.
        api_url = getattr(getattr(session, "rag", None), "api_url", None)
        chat_id = getattr(session, "chat_id", None)
        if isinstance(api_url, str) and isinstance(chat_id, str) and chat_id:
            return ConversationService._chat_messages(
                session, question.strip(), files=files, thinking=thinking,
                llm_id=llm_id, generation=generation)
        options = {"release": release} if release is not None else {}
        if files:
            options["files"] = files
        return session.ask(question=question.strip(), stream=True, inputs=inputs, **options)

    @staticmethod
    def _chat_messages(session, question, *, files=None, thinking=None,
                       llm_id=None, generation=None):
        from types import SimpleNamespace
        from .http import FrontendAPI
        body = {"chat_id": session.chat_id, "session_id": session.id,
                "question": question, "stream": True}
        if thinking is not None:
            if thinking not in {"enabled", "disabled", "default"}:
                raise InputError("Unknown thinking mode")
            body["thinking"] = thinking
        if llm_id:
            body["llm_id"] = llm_id
        if files:
            body["files"] = files
        allowed = {"temperature", "top_p", "frequency_penalty", "presence_penalty", "max_tokens"}
        if generation:
            if set(generation) - allowed:
                raise InputError("Unsupported generation option")
            body.update(generation)
        api = FrontendAPI(session.rag.api_url.removesuffix("/api/v1"), session.rag.user_key)
        answer, reference = "", None
        for event in api.events("POST", "/chat/completions", body=body):
            data = event.get("data", event)
            if not isinstance(data, dict) or "answer" not in data:
                continue
            answer = data["answer"] if data.get("final") else answer + data["answer"]
            reference = data.get("reference") or reference
            yield SimpleNamespace(content=answer, reference=reference,
                                  id=data.get("id"), role="assistant")

    def update_chat(self, assistant, settings):
        return assistant.update(settings)

    def delete(self, kind, assistant_id):
        if kind == "chat":
            return self.client.delete_chats(ids=[assistant_id])
        if kind == "agent":
            return self.client.delete_agent(assistant_id)
        raise InputError("Unknown conversation kind")

    @staticmethod
    def sessions(assistant, page=1):
        return assistant.list_sessions(page=page, page_size=30)

    @staticmethod
    def delete_session(assistant, session_id):
        return assistant.delete_sessions(ids=[session_id])

    @staticmethod
    def rename_session(session, name):
        from .validation import require_name
        return session.update({"name": require_name(name)})

    def create_agent(self, title, dsl, description=""):
        from .validation import require_name, InputError
        if not isinstance(dsl, dict) or not dsl.get("components"):
            raise InputError("Agent DSL must be an object containing components.")
        return self.client.create_agent(title=require_name(title), dsl=dsl,
                                        description=description)

    def update_agent(self, agent_id, title, description, dsl):
        from .validation import require_name, InputError
        if not isinstance(dsl, dict) or not dsl.get("components"):
            raise InputError("Agent DSL must be an object containing components.")
        return self.client.update_agent(agent_id=agent_id, title=require_name(title),
                                        description=description, dsl=dsl)
