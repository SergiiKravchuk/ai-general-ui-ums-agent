from abc import ABC, abstractmethod

import redis

from agent.models.message import Message


class StorageClient(ABC):

    @abstractmethod
    def store_conversation_metadata(self, key: str, metadata: dict):
        pass

    @abstractmethod
    def get_conversation_metadata(self, key_pattern: str):
        pass

    @abstractmethod
    def delete_conversation(self, conversation_key: str, message_key: str):
        pass

    @abstractmethod
    def store_messages(self, key: str, messages: list[Message], **kwargs):
        pass

    @abstractmethod
    def get_messages(self, key: str):
        pass

    @abstractmethod
    def delete_messages(self, key: str):
        pass


class InMemoryStorageClient(StorageClient):

    def __init__(self):
        super().__init__()
        self.storage = {}

    def store_conversation_metadata(self, key: str, metadata: dict):
        self.storage[key] = metadata

    def get_conversation_metadata(self, key_pattern: str):
        conversation_key = key_pattern[:len(key_pattern) - 1]
        return [value for stored_key, value in self.storage.items() if stored_key.startswith(conversation_key)]

    def delete_conversation(self, conversation_key: str, message_key: str):
        self.storage = {
            k: v for k, v in self.storage.items()
            if not k.startswith(conversation_key) and not k.startswith(message_key)
        }

    def store_messages(self, key: str, messages: list[Message], **kwargs):
        conversation_key = kwargs["conversation_key"]
        updated_at = kwargs["updated_at"]

        stored_messages = self.storage.get(key)
        if not stored_messages:
            self.storage[key] = messages
        else:
            self.storage[key].extend(messages)

        self._update_conversation_stats(conversation_key, new_messages_count=len(messages), updated_at=updated_at)

    def _update_conversation_stats(self, conversation_key: str, new_messages_count: int, updated_at: str):
        self.storage[conversation_key]["updated_at"] = updated_at
        self.storage[conversation_key]["message_count"] += new_messages_count

    def get_messages(self, key: str):
        return self.storage.get(key, [])

    def delete_messages(self, key: str):
        self.storage.pop(key)


def create_default_storage():
    return RedisStorageClient()


class RedisStorageClient(StorageClient):

    def __init__(self):
        super().__init__()
        self.client = redis.Redis(host="localhost", port=6379, decode_responses=True)
        if not self.client.ping():
            raise Exception("Cannot reach Redis instance")
        self.load_functions()

    def load_functions(self):
        functions = ["add_messages.lua", "retrieve_hashes_by_pattern_key.lua"]

        for function in functions:
            with open(f"./clients/storage/{function}") as file:
                lua_function = file.read()
                self.client.function_load(lua_function, replace=True)

    def store_conversation_metadata(self, key: str, metadata: dict):
        self.client.hset(key, mapping=metadata)

    def get_conversation_metadata(self, key_pattern: str):
        raw_result = self.client.fcall("get_all_hashes_by_key", 1, key_pattern)
        return [dict(zip(res[::2], res[1::2])) for res in raw_result]

    def delete_conversation(self, conversation_key: str, message_key: str):
        self.client.delete(conversation_key, message_key)

    def store_messages(self, key: str, messages: list[Message], **kwargs):
        conversation_key = kwargs["conversation_key"]
        updated_at = kwargs["updated_at"]
        json_messages = [message.model_dump_json() for message in messages]

        self.client.fcall("add_messages", 2, conversation_key, key, updated_at, *json_messages)

    def get_messages(self, key: str):
        return [Message.validate_json(json) for json in self.client.lrange(key, 0, -1)]

    def delete_messages(self, key: str):
        pass


if __name__ == '__main__':
    RedisStorageClient()
