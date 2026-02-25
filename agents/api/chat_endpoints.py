import secrets
import socket
import traceback
import uuid

import jsonschema
from fastapi import APIRouter, Header, HTTPException, Request, Response, WebSocket

from agents.base.types import AgentType, SupportedChannel
from agents.chat.chat_config import BaseAgentConfig, create_chat_agent_config
from agents.chat.metrics.types import ChatStatus
from api.auth import validate_authorization
from api.models import ChatInitializeRequest
from clients.chat_connection_manager import ChatConnectionManager
from clients.giga_support_client import GigaSupportClient
from communication_manager.websocket import WebSocketManager
from logger import GlobalLogger
from utils.ip_utils import get_client_ip

router = APIRouter()

@router.post("/initialize")
async def chat(request: ChatInitializeRequest, raw_request: Request, authorization: str = Header(None)):
    try:
        client_id: str = str(uuid.uuid4())
        GlobalLogger.set_context(
            ticket_medium="chat",
            channel="websocket",
            hostname=socket.gethostname(),
            client_id=client_id,
        )
        # Generate a secure token
        auth_token = secrets.token_urlsafe(32)

        print(f"Initializing chat with agent_id: {request.agent_id}, agent_template_id: {request.agent_template_id}, client id: {client_id}, initialization values: {request.initialization_values} and chat history: {request.initial_conversation_history}")

        agent_config: dict = await GigaSupportClient.get_agent_details(
            agent_id=request.agent_id,
            agent_template_id=request.agent_template_id,
            channel=SupportedChannel.CHAT,
        )

        #TODO: not sure if this is the best way to do this
        if agent_config.get("agent_type") == AgentType.CHAT:
            print(f"Agent config: {agent_config}")
            chat_config = create_chat_agent_config(agent_config)
        else:
            chat_config = BaseAgentConfig(**agent_config)

        # Add org_id and agent info to context
        GlobalLogger.set_context(
            org_id=chat_config.org_id,
            agent_id=chat_config.id,
            agent_name=chat_config.name,
        )

        #check if the agent is public or private and validate api key/auth token
        if not chat_config.is_public:
            client_ip = get_client_ip(raw_request)
            auth_response = await validate_authorization(authorization, chat_config.org_id, client_ip=client_ip)
            if not auth_response.authenticated:
                return Response(status_code=401, content=auth_response.error_message)

        #check the validity of initialization values
        try:
            if chat_config.initialization_schema:
                jsonschema.validate(request.initialization_values, chat_config.initialization_schema)
        except Exception:
            return Response(status_code=400, content="Invalid initialization values")

        await ChatConnectionManager.add_config(
            client_id,
            chat_config,
            initialization_values=request.initialization_values,
            initial_conversation_history=request.initial_conversation_history,
            auth_token=auth_token
        )

        return {"success": True, "client_id": client_id, "auth_token": auth_token}
    except Exception as e:
        GlobalLogger.error(
            "Error initializing chat",
            extra = {
                "error": str(e),
                "traceback": traceback.format_exc()
            }
        )
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    try:
        GlobalLogger.set_context(
            hostname=socket.gethostname(),
            client_id=client_id,
            conversation_id=client_id,
            ticket_medium="chat",
            channel="websocket",
        )
        # Get auth token from query parameters
        auth_token = websocket.query_params.get("token")
        token_valid = await ChatConnectionManager.validate_token(client_id, auth_token)
        if not token_valid:
            await websocket.close(code=4001, reason="Unauthorized")
            return

        communication_manager = WebSocketManager(websocket, client_id)
        await communication_manager.connect()
        agent = await ChatConnectionManager.connect(communication_manager, client_id)

        GlobalLogger.set_context(
            org_id=agent.config.org_id,
            agent_id=agent.config.id,
            agent_name=agent.config.name,
        )

        #start the agent
        await agent.start()
    except Exception as e:
        GlobalLogger.error(
            "Error connecting to chat",
            extra = {
                "error": str(e),
                "traceback": traceback.format_exc()
            }
        )

        #end the agent too
        await agent.end_chat(ChatStatus.FAILED, str(e))
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        #make sure there are no dangling websocket connections
        await communication_manager.disconnect()
