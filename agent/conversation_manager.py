import asyncio
from datetime import datetime

import shortuuid

from redis.asyncio import Redis

from agent.clients.openai_client import OpenAIClient
from agent.clients.storage.storage_client import StorageClient
from agent.models.message import UserMessage, Message, SystemMessage
from agent.prompts import SYSTEM_PROMPT


# TODO: create a function to create conversation, add new message and update stats.
# client = Redis(host="localhost", port=6379, decode_responses=True).client()
# "<userId>:<conversationId>:<chat|tool>:<?messageId>" -> message values
# client.fcall()
# {"id": conversation_id, "title": "custom title", created_at": self.current_datetime(), "message_count": 0}


class ConversationManager:
    def __init__(self, llm_client: OpenAIClient, storage_client: StorageClient):
        self.llm_client = llm_client
        self.storage_client = storage_client
        self.id_gen = AsyncThreadSafeIdGenerator()
        self.system_message = SystemMessage(content=SYSTEM_PROMPT)


    @property
    def conversation_key(self):
        return "ch:{user_id}:{conversation_id}"

    @property
    def message_key(self):
        return "cm:{user_id}:{conversation_id}"

    async def create_conversation(self, title: str | None, user_id: str):
        conversation_id = shortuuid.uuid()
        key = self.conversation_key.format(user_id=user_id, conversation_id=conversation_id)

        metadata = {"id": conversation_id, "created_at": self.current_datetime(), "message_count": 0}
        if title:
            metadata["title"] = title

        self.storage_client.store_conversation_metadata(key, metadata)

        return conversation_id

    def current_update_data(self, user_id: str, conversation_id: str):
        return {
            "updated_at": self.current_datetime(),
            "conversation_key": self.conversation_key.format(user_id=user_id, conversation_id=conversation_id)
        }

    async def process_message(self, message: str, user_id: str, conversation_id: str):
        user_message = UserMessage(content=message)
        previous_messages = await self.get_conversation_messages(user_id, conversation_id)

        key = self.message_key.format(user_id=user_id, conversation_id=conversation_id)
        self.storage_client.store_messages(key, [user_message], **self.current_update_data(user_id, conversation_id))

        # TODO: control how many messages to retrieve -> context window size
        messages = [self.system_message, *previous_messages, user_message]
        previous_messages_index = len(messages)

        async for response in self.llm_client.completion(messages):
            yield response

        new_messages = messages[previous_messages_index:]

        self.storage_client.store_messages(key, new_messages, **self.current_update_data(user_id, conversation_id))

    async def get_conversation_metadata(self, user_id: str):
        key = self.conversation_key.format(user_id=user_id, conversation_id="*")
        return self.storage_client.get_conversation_metadata(key)

    async def get_conversation_messages(self, user_id: str, conversation_id: str):
        key = self.message_key.format(user_id=user_id, conversation_id=conversation_id)
        return self.storage_client.get_messages(key)

    async def delete_conversation(self, user_id: str, conversation_id: str):
        conversation_key = self.conversation_key.format(user_id=user_id, conversation_id=conversation_id)
        message_key = self.message_key.format(user_id=user_id, conversation_id=conversation_id)

        self.storage_client.delete_conversation(conversation_key, message_key)

    # TODO: Finalize
    async def delete_message(self, user_id: str, conversation_id: str, message_id: str):
        key = self.message_key.format(user_id=user_id, conversation_id=conversation_id)
        self.storage_client.delete_messages(key)

    @staticmethod
    def current_millis():
        import time
        current_time_seconds = time.time()
        current_time_milliseconds = int(round(current_time_seconds * 1000))

        return current_time_milliseconds

    @staticmethod
    def current_datetime():
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class AsyncThreadSafeIdGenerator:
    def __init__(self, start_id=0):
        self._current_id = start_id
        self._lock = asyncio.Lock()

    async def get_next_id(self):
        # Acquire the lock to ensure only one thread/task modifies _current_id at a time
        # This is compatible with asyncio as it's a blocking operation that yields
        # control to the event loop if the lock is held by another thread.
        async with self._lock:
            next_id = self._current_id
            self._current_id += 1
            return next_id

