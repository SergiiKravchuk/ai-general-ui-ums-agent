from typing import Any

from fastmcp import Client
from fastmcp.client import StdioTransport

from agent.clients.mcp_client.base_client import BaseMcpClient


class DockerizedMcpClient(BaseMcpClient):

    def __init__(self, docker_image: str):
        stdio_transport = StdioTransport(
            command="docker",
            args=["run", "--rm", "-i", docker_image]
        )
        self.client = Client(transport=stdio_transport)
        self.tool_cache = None

    @classmethod
    async def create(cls, docker_image: str):
        instance = cls(docker_image)
        await instance.client.__aenter__()
        return instance

    async def list_tools(self):
        if not self.tool_cache:
            self.tool_cache = await self.client.list_tools()
        return self.tool_cache

    async def call_tool(self, tool_name: str, tool_args: dict[str, Any]):
        return await self.client.call_tool(name=tool_name, arguments=tool_args)

    async def close_session(self):
        await self.client.__aexit__(None, None, None)
