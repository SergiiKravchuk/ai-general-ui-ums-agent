import asyncio
from fastmcp import Client, FastMCP
from fastmcp.client import StreamableHttpTransport, StdioTransport, PythonStdioTransport

# In-memory server (ideal for testing)
server = FastMCP("TestServer")
client = Client(server)

# HTTP server
# client = Client("https://example.com/mcp")

# Local Python script
# client = Client("my_mcp_server.py")
#
#
# client = Client(StreamableHttpTransport())
# client = Client(StdioTransport())
# client = Client(PythonStdioTransport())


async def main():
    async with client:
        # Basic server interaction
        print(await client.ping())

        # List available operations
        tools = await client.list_tools()
        for tool in tools:
            print(tool.model_dump_json())
        # resources = await client.list_resources()
        # prompts = await client.list_prompts()

        # Execute operations
        # result = await client.call_tool("example_tool", {"param": "value"})
        # print(result)
    # Session ends here


asyncio.run(main())