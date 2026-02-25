
from communication_manager.base import CommunicationManager
from communication_manager.types import UserMessage


class LocalCommunicationManager(CommunicationManager):
    """
    A communication manager for local communication
    """
    def __init__(self, communication_id: str):
        self._communication_id = communication_id

    @property
    def communication_id(self) -> str:
        return self._communication_id

    async def connect(self) -> None:
        pass

    async def disconnect(self) -> None:
        pass

    async def send_message(self, messages: list[str]) -> None:
        pass

    async def receive_message(self) -> list[UserMessage]:
        pass
