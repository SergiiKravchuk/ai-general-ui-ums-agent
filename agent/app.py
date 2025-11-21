import asyncio
import os

from agent.clients.mcp.mcp_client_factory import McpClientConfig, mcp_clients
from agent.clients.openai_client import OpenAIClient
from agent.models.message import Message, Role
from agent.prompts import SYSTEM_PROMPT

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
local_mcp_server_url = "http://localhost:8005/mcp"
remote_mcp_server_url = "https://remote.mcpservers.org/fetch/mcp"
duck_duck_go_docker_image = "mcp/duckduckgo:latest"


def continuous_output(message: str):
    print(f"{message}", end="")


def print_message(message: Message):
    print(f"{message.role.value.upper()} > {message.content}")


def print_annotation(role: Role):
    print(role.value.upper(), end="")

# TODO:
#  - add conversation manager
#        - add storing data to Redis
#  - add endpoints to read, create and delete conversations
async def main():
    mcp_client_config = McpClientConfig(images=[duck_duck_go_docker_image],
                                        urls=[local_mcp_server_url, remote_mcp_server_url])
    available_mcp_clients = await mcp_clients(config=mcp_client_config)

    available_tools = []
    mcp_client_by_tool = {}
    for client in available_mcp_clients:
        tools = await client.list_tools()
        available_tools.extend(tools)
        mcp_client_by_tool = mcp_client_by_tool | {tool.name: client for tool in tools}

    markdown_tool_list = "\n".join([f"- {tool.name}" for tool in available_tools])
    print(f"⚙️ Available Tools:\n{markdown_tool_list}")

    open_ai_client = OpenAIClient(model="gpt-4o-mini", api_key=OPENAI_API_KEY,
                                  tools=available_tools,
                                  tool_name_client_map=mcp_client_by_tool)

    # websearch_user_tool_query = 'I would like to add a new user but before that please find some info about them in the WEB, the name is Andrej Karpathy.'
    websearch_user_tool_query = 'Check if Andrej Karpathy. present as a user, if not then search info about him in the web and add him'
    get_user_tool_query = 'Do we have a User with ID 303?'

    user_queries = [
        get_user_tool_query,
        # websearch_user_tool_query
    ]

    system_message = Message(role=Role.SYSTEM, content=SYSTEM_PROMPT)

    for query in user_queries:
        user_message = Message(role=Role.USER, content=query)
        print_message(user_message)
        print_annotation(Role.ASSISTANT)
        async for message in open_ai_client.completion(messages=[system_message, user_message]):
            continuous_output(message)
        print("\n" + "=" * 100)

    for mcp_client in available_mcp_clients:
        await mcp_client.close_session()


if __name__ == "__main__":
    asyncio.run(main())
