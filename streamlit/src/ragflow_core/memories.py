from .validation import InputError, require_name


class MemoryService:
    def __init__(self, client):
        self.client = client

    def list(self, page=1, keywords=""):
        return self.client.list_memory(page=page, page_size=30, keywords=keywords)

    def create(self, name, memory_type, embedding_model, chat_model):
        if not memory_type or not embedding_model.strip() or not chat_model.strip():
            raise InputError("Memory types, embedding model, and chat model are required.")
        return self.client.create_memory(name=require_name(name), memory_type=memory_type,
                                        embd_id=embedding_model.strip(), llm_id=chat_model.strip())

    def delete(self, memory_id):
        return self.client.delete_memory(memory_id)

    @staticmethod
    def update(memory, settings):
        return memory.update(settings)

    @staticmethod
    def messages(memory, page=1, keywords=""):
        return memory.list_memory_messages(page=page, page_size=30, keywords=keywords)

    def search(self, memory_id, query):
        if not query.strip():
            raise InputError("A search query is required.")
        return self.client.search_message(query=query.strip(), memory_id=[memory_id])

    def append(self, memory_id, agent_id, session_id, user_input, agent_response):
        if not agent_id.strip() or not session_id.strip():
            raise InputError("Agent and session IDs are required.")
        return self.client.add_message(memory_id=[memory_id], agent_id=agent_id.strip(),
                                       session_id=session_id.strip(), user_input=user_input,
                                       agent_response=agent_response)
