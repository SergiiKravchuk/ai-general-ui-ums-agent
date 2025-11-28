import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import Optional, Annotated, Any

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from starlette import status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from agent.clients.mcp_client.mcp_client_factory import McpClientConfig, mcp_clients
from agent.clients.openai_client import OpenAIClient
from agent.clients.storage.storage_client import create_default_storage
from agent.conversation_manager import ConversationManager
from agent.models.message import Message

OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
local_mcp_server_url = "http://localhost:8005/mcp"
remote_mcp_server_url = "https://remote.mcpservers.org/fetch/mcp"
duck_duck_go_docker_image = "mcp/duckduckgo:latest"

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)
conversation_manager: Optional[ConversationManager] = None


@asynccontextmanager
async def startup_and_shutdown(app: FastAPI):
    global conversation_manager

    logger.info("Application startup: Initializing resources...")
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

    open_ai_client = OpenAIClient(model="gpt-4o-mini",
                                  api_key=OPENAI_API_KEY,
                                  tools=available_tools,
                                  tool_name_client_map=mcp_client_by_tool)

    conversation_manager = ConversationManager(open_ai_client, create_default_storage())
    # app.state.conversation_manager = ConversationManager(open_ai_client)

    yield
    logger.info("Application shutdown: Cleaning up resources...")

    await asyncio.gather(*[mcp_client.close_session() for mcp_client in available_mcp_clients])


app = FastAPI(lifespan=startup_and_shutdown)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# Request/Response Models
class ChatRequest(BaseModel):
    message: Message
    stream: bool = True


class ChatResponse(BaseModel):
    content: str
    conversation_id: str


class ConversationSummary(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int


class ConversationMessages(BaseModel):
    messages: list[dict[str, Any]]


class CreateConversationRequest(BaseModel):
    title: str = None


# Endpoints
@app.get("/health")
async def health():
    """Health check endpoint"""
    logger.debug("Health check requested")
    return {
        "status": "healthy",
        "conversation_manager_initialized": conversation_manager is not None
    }


@app.post("/conversations/{conversation_id}/chat")
async def process_message(request: ChatRequest, conversation_id: str, user_id: str = "42"):
    if not conversation_manager:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="System has not initialized correctly (Conversation Manager)")

    return StreamingResponse(conversation_manager.process_message(
        message=request.message.content,
        user_id=user_id,
        conversation_id=conversation_id),
        media_type="text/event-stream")


@app.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, user_id: str = "42"):
    await conversation_manager.delete_conversation(user_id, conversation_id)
    return f"Successfully deleted a new conversation with ID={conversation_id}"


@app.get("/conversations/{conversation_id}")
async def get_conversation_messages(conversation_id: str, user_id: str = "42"):
    messages = [message.model_dump(exclude_none=True) for message in
                (await conversation_manager.get_conversation_messages(user_id, conversation_id))]

    logger.info(f"Retrieving messages for {conversation_id}:{len(messages)}")
    return ConversationMessages(messages=messages)


@app.get("/conversations")
# TODO: add user_id value as a header = `user_id: Annotated[str | None, Header()] = None`.
async def list_conversation_metadata(user_id: str = "42"):
    if not conversation_manager:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="System has not initialized correctly (Conversation Manager)")

    return [ConversationSummary(
        id=meta.get("id", "Unknown"),
        title=meta.get("title", "Unknown"),
        created_at=meta.get("created_at", "Unknown"),
        updated_at=meta.get("updated_at", "Unknown"),
        message_count=meta.get("message_count", 0)
    )
        for meta in (await conversation_manager.get_conversation_metadata(user_id))]


@app.post("/conversations", status_code=status.HTTP_201_CREATED)
async def create_conversation(request: CreateConversationRequest, user_id: str = "42"):
    if not conversation_manager:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="System has not initialized correctly (Conversation Manager)")

    conversation_id = await conversation_manager.create_conversation(request.title, user_id)

    logger.info(f"Successfully created a new conversation with ID={conversation_id}")
    return {"id": conversation_id}


if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=8011, log_level="debug")
