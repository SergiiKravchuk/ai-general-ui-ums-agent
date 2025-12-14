import json
from collections import defaultdict
from typing import Any

from mcp.types import Tool
from openai import AsyncOpenAI
from openai.types.chat.chat_completion_chunk import ChoiceDeltaToolCall

from agent.clients.mcp_client.base_client import BaseMcpClient
from agent.models.message import Message, Role, AssistantMessage, ToolMessage


class OpenAIClient:
    def __init__(
            self,
            api_key: str,
            model: str,
            tools: list[Tool],
            tool_name_client_map: dict[str, BaseMcpClient]
    ):
        self.openai = AsyncOpenAI(api_key=api_key)
        self.model = model
        self.tools = [self._make_tool_schema(tool) for tool in tools]
        self.tool_name_client_map = tool_name_client_map

    @staticmethod
    def _make_tool_schema(tool: Tool) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.inputSchema
            }
        }

    def _collect_tool_calls(self, tool_deltas: list[ChoiceDeltaToolCall]):
        """Convert streaming tool call deltas to complete tool calls"""
        tool_dict = defaultdict(lambda: {"id": None, "function": {"arguments": "", "name": None}, "type": None})

        for delta in tool_deltas:
            idx = delta.index
            if delta.id:
                tool_dict[idx]["id"] = delta.id
            if delta.function.name:
                tool_dict[idx]["function"]["name"] = delta.function.name
            if delta.function.arguments:
                tool_dict[idx]["function"]["arguments"] += delta.function.arguments
            if delta.type:
                tool_dict[idx]["type"] = delta.type

        return list(tool_dict.values())

    def _completion_body(self, messages: list[Message]):
        return {
            "model": self.model,
            "messages": [msg.model_dump(exclude_none=True) for msg in messages],
            "tools": self.tools,
            "temperature": 0.0,
            "stream": True
        }

    async def completion(self, messages: list[Message]):
        """Stream OpenAI response and handle tool calls"""
        # from agent.clients.mock_open_ai_client import mock_response_stream
        # response_stream = mock_response_stream() # for local testing
        response_stream = await self.openai.chat.completions.create(**self._completion_body(messages))

        content = ""
        tool_deltas: list[ChoiceDeltaToolCall] = []

        print("🤖: ", end="", flush=True)

        async for chunk in response_stream:
            # print(f"Full chunk: '{chunk.model_dump_json(indent=2)}'")
            delta = chunk.choices[0].delta

            # Stream content
            if delta.content:
                # print(delta.content, end="", flush=True)
                chunk_data = {
                    "choices": [{
                        "delta": {"content": delta.content},
                        "index": 0,
                        "finish_reason": None
                    }]
                }
                yield f"data: {json.dumps(chunk_data)}\n\n"
                content += delta.content

            if delta.tool_calls:
                tool_deltas.extend(delta.tool_calls)

        complete_message = AssistantMessage(
            content=content,
            tool_calls=self._collect_tool_calls(tool_deltas) if tool_deltas else None
        )
        messages.append(complete_message)

        if complete_message.tool_calls:
            tool_results = await self._call_tools(complete_message.tool_calls)
            messages.extend(tool_results)

            # recursively calling agent with tool messages
            async for chunk in self.completion(messages):
                yield chunk
            return

        # Completion signal
        final_chunk = {
            "choices": [{
                "delta": {},
                "index": 0,
                "finish_reason": "stop"
            }]
        }
        yield f"data: {json.dumps(final_chunk)}\n\n"
        yield "data: [DONE]\n\n"

    async def _call_tools(self, tool_calls: list[dict[str, Any]]):
        """Execute tool calls using MCP client"""

        tool_results = []
        for tool_call in tool_calls:
            tool_name = tool_call["function"]["name"]
            tool_args = json.loads(tool_call["function"]["arguments"])

            try:
                client = self.tool_name_client_map.get(tool_name)
                if not client:
                    raise Exception(f"Unable to call {tool_name}. MCP client not found.")

                print(f"🤖 -> ⚙... : Calling {tool_name} tool", end="", flush=True)
                tool_result = await client.call_tool(tool_name, tool_args)
                print(f"🤖 -> ⚙ =: {tool_result}")

                tool_results.append(ToolMessage(
                    content=str(tool_result),
                    tool_call_id=tool_call["id"],
                ))

            except Exception as e:
                error_msg = f"Error: {e}"
                print(error_msg)

                tool_results.append(ToolMessage(
                    content=error_msg,
                    tool_call_id=tool_call["id"],
                ))
        return tool_results

