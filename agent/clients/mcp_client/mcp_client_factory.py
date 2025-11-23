import asyncio
import logging

from pydantic import BaseModel

from agent.clients.mcp_client.base_client import BaseMcpClient
from agent.clients.mcp_client.http_mcp_client import HttpMcpClient
from agent.clients.mcp_client.stdio_mcp_client import DockerizedMcpClient


logger = logging.getLogger(__name__)


class McpClientConfig(BaseModel):
    images: list[str]
    urls: list[str]


async def mcp_clients(config: McpClientConfig) -> list[BaseMcpClient]:
    dockerized_clients = []
    http_clients = []
    try:
        dockerized_clients = await asyncio.gather(*[DockerizedMcpClient.create(image) for image in config.images])
    except Exception as e:
        logger.exception(f"Error during creating a DockerizedMcpClient: {e}")

    try:
        http_clients = await asyncio.gather(*[HttpMcpClient.create(image) for image in config.urls])
    except Exception as e:
        logger.exception(f"Error during creating a DockerizedMcpClient: {e}")

    return [*dockerized_clients, *http_clients]
