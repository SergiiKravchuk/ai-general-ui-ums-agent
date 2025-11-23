from typing import Any

from fastmcp import Client
from fastmcp.client import StreamableHttpTransport

from agent.clients.mcp_client.base_client import BaseMcpClient


class HttpMcpClient(BaseMcpClient):

    def __init__(self, mcp_server_url: str):
        self.mcp_server_url = mcp_server_url
        self.client = Client(transport=StreamableHttpTransport(url=mcp_server_url))
        self.tool_cache = None

    @classmethod
    async def create(cls, mcp_server_url: str):
        instance = cls(mcp_server_url)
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
