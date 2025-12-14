from abc import ABC
from enum import StrEnum
from typing import Literal, Annotated, Union, Any

from pydantic import BaseModel, Field, TypeAdapter


class Role(StrEnum):
    USER = "user"
    SYSTEM = "system"
    ASSISTANT = "assistant"
    TOOL = "tool"


class Message(ABC, BaseModel):
    role: Role = Field(...)
    content: str = Field(...)
    tool_call_id: str | None = Field(default=None)
    name: str | None = Field(default=None)
    tool_calls: list[dict[str, Any]] | None = Field(default=None)

    @classmethod
    def validate_json(cls, json: str):
        return message_adapter.validate_json(json)


class UserMessage(Message):
    role: Literal[Role.USER] = Role.USER


class AssistantMessage(Message):
    role: Literal[Role.ASSISTANT] = Role.ASSISTANT


class SystemMessage(Message):
    role: Literal[Role.SYSTEM] = Role.SYSTEM


class ToolMessage(Message):
    role: Literal[Role.TOOL] = Role.TOOL


MessageUnion = Annotated[
    Union[UserMessage, AssistantMessage, SystemMessage, ToolMessage],
    Field(discriminator="role"),
]

message_adapter = TypeAdapter(MessageUnion)


if __name__ == '__main__':
    message = UserMessage(content="adada")
    print(message.model_dump_json(exclude_none=True))
