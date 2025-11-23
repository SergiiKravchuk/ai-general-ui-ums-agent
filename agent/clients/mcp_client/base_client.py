from abc import ABC, abstractmethod
from typing import Any

import mcp.types

class BaseMcpClient(ABC):

    @abstractmethod
    async def list_tools(self) -> list[mcp.types.Tool]:
        pass

    @abstractmethod
    async def call_tool(self, tool_name: str, tool_args: dict[str, Any]):
        pass

    @abstractmethod
    async def close_session(self):
        pass
