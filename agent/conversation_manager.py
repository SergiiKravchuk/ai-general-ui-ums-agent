import asyncio

from redis.asyncio import Redis

from agent.clients.openai_client import OpenAIClient
from agent.models.message import UserMessage, Message, SystemMessage
from agent.prompts import SYSTEM_PROMPT


# TODO: create a function to create conversation, add new message and update stats.
# client = Redis(host="localhost", port=6379, decode_responses=True).client()
# "<userId>:<conversationId>:<chat|tool>:<?messageId>" -> message values
# client.fcall()



class ConversationManager:
    def __init__(self, llm_client: OpenAIClient):
        self.storage = {}
        self.llm_client = llm_client
        self.id_gen = AsyncThreadSafeIdGenerator()
        self.system_message = SystemMessage(content=SYSTEM_PROMPT)


    @property
    def conversation_key(self):
        return "ch:{user_id}:{conversation_id}"

    @property
    def message_key(self):
        return "cm:{user_id}:{conversation_id}:{message_id}"

    async def create_conversation(self, user_id: str):
        conversation_id = await self.id_gen.get_next_id()
        key = self.conversation_key.format(user_id=user_id, conversation_id=conversation_id)

        self.storage[key] = {"created_at": self.current_millis(), "message_count": 0}

        return conversation_id

    async def store_message(self, message: Message, user_id: str, conversation_id: str):
        message_id = await self.id_gen.get_next_id()
        key = self.message_key.format(user_id=user_id, conversation_id=conversation_id, message_id=message_id)
        self.storage[key] = message

    async def update_conversation_stats(self, user_id: str, conversation_id: str, new_messages_count: int):
        # TODO: update conversation stats, increase message count
        pass

    async def process_message(self, message: str, user_id: str, conversation_id: str):
        user_message = UserMessage(content=message)
        await self.store_message(user_message, user_id, conversation_id)

        # TODO: control how many messages to retrieve -> context window size
        previous_messages = await self.get_conversation_messages(user_id, conversation_id)
        messages = [self.system_message, *previous_messages, user_message]
        previous_messages_index = len(messages)

        async for response in self.llm_client.completion(messages):
            yield response

        new_messages = messages[previous_messages_index:]

        await asyncio.gather(*[self.store_message(new_message, user_id, conversation_id) for new_message in new_messages])

    async def get_conversation_titles(self, user_id: str):
        key = self.conversation_key.format(user_id=user_id, conversation_id="")
        return [value for stored_key, value in self.storage.items() if stored_key.startswith(key)]

    async def get_conversation_messages(self, user_id: str, conversation_id: str):
        key = self.message_key.format(user_id=user_id, conversation_id=conversation_id, message_id="")
        return [value for stored_key, value in self.storage.items() if stored_key.startswith(key)]

    async def delete_conversation(self, user_id: str, conversation_id: str):
        key = self.conversation_key.format(user_id=user_id, conversation_id=conversation_id)
        for stored_key in self.storage.keys():
            if stored_key.startswith(key):
                self.storage.pop(key)
            # TODO: delete all messages for the deleted conversation as well

    async def delete_message(self, user_id: str, conversation_id: str, message_id: str):
        key = self.message_key.format(user_id=user_id, conversation_id=conversation_id, message_id=message_id)
        self.storage.pop(key)

    @staticmethod
    def current_millis():
        import time
        current_time_seconds = time.time()
        current_time_milliseconds = int(round(current_time_seconds * 1000))

        return current_time_milliseconds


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

