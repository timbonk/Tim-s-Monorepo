from shared.schemas import OpenAIMessage

from agents.base.base_config import AgentType
from agents.chat.chat_agent import ChatAgent
from agents.chat.chat_config import BaseAgentConfig, create_chat_agent_config
from clients.redis_client import RedisClient
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from communication_manager.base import CommunicationManager
from logger import GlobalLogger
from utils.secrets_manager import TeamSecretsManager


class ChatConnectionManager:
    redis_client = RedisClient()

    @classmethod
    async def add_config(
        cls,
        client_id: str,
        agent_config: BaseAgentConfig,
        initialization_values: dict,
        initial_conversation_history: list[OpenAIMessage] | None = None,
        auth_token: str | None = None,
    ):
        if initial_conversation_history is None:
            initial_conversation_history = []

        connection_data = {
            "agent_config": agent_config.model_dump(mode="json"),
            "initialization_values": initialization_values,
            "initial_conversation_history": [
                msg.model_dump(mode="json") for msg in initial_conversation_history
            ],
        }
        await cls.redis_client.store_chat_session(client_id, connection_data, auth_token)

    @classmethod
    async def validate_token(cls, client_id: str, token: str) -> bool:
        """Validate the auth token for a given client_id"""
        session = await cls.redis_client.get_chat_session(client_id)
        return session and token == session.get("auth_token")

    @classmethod
    async def connect(
        cls, communication_manager: CommunicationManager, client_id: str
    ) -> ChatAgent:
        session = await cls.redis_client.get_chat_session(client_id)
        if not session or not session.get("connection"):
            raise Exception(f"Agent config not found for client {client_id}")

        connection_data = session["connection"]
        if connection_data["agent_config"].get("agent_type") == AgentType.CHAT:
            agent_config = create_chat_agent_config(connection_data["agent_config"])
        else:
            agent_config = BaseAgentConfig(**connection_data["agent_config"])
        initialization_values = connection_data["initialization_values"]

        initial_conversation_history = [
            OpenAIMessage(**msg) for msg in connection_data["initial_conversation_history"]
        ]

        # Initialize secrets manager first (single source for team secrets)
        secrets_manager = TeamSecretsManager(team_id=agent_config.team_id)
        await secrets_manager.init()

        # Initialize sandbox executor with secrets manager
        sandbox_executor = ModalSandboxExecutor(
            llm_actions=agent_config.actions,
            name=client_id,
            timeout=3600,  # 1 hour default for chat sessions
        )
        await sandbox_executor.init()

        agent = ChatAgent(
            communication_manager=communication_manager,
            conversation_id=client_id,
            chat_agent_config=agent_config,
            initialization_values=initialization_values,
            sandbox_executor=sandbox_executor,
            initial_conversation_history=initial_conversation_history,
            external_conversation_id=client_id,
            secrets_manager=secrets_manager,
        )

        await agent.initialize()
        GlobalLogger.info(f"Client {client_id} connected/updated.")
        return agent

    @classmethod
    async def disconnect(cls, client_id: str):
        await cls.redis_client.delete_chat_session(client_id)
        GlobalLogger.info(f"Client {client_id} disconnected.")
