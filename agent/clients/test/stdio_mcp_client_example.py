import asyncio
import json

from fastmcp import Client
from fastmcp.client.transports import StdioTransport, StreamableHttpTransport

# transport = StdioTransport(
#     command="docker",
#     args=["run", "--rm", "-i", "mcp/duckduckgo:latest"]
# )
transport = StreamableHttpTransport(
    url="http://localhost:8005/mcp"
)

#             args=["run", "--rm", "-i", self.docker_image]
client = Client(transport=transport)


async def main():
    async with client:
        tools = await client.list_tools()
        for tool in tools:
            print(tool.model_dump_json())


if __name__ == '__main__':
    asyncio.run(main())
