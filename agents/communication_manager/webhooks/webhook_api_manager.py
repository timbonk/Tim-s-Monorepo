import uuid

import httpx
from shared.schemas import TextInput

from agents.chat.types import EndTicketDetails, TransferDetails
from communication_manager.types import WebhookConfig, WebhookMessage
from logger import GlobalLogger


class WebhookAPIManager:
    def __init__(self, webhook_config: WebhookConfig):
        self.webhook_config = webhook_config
        self.client = httpx.AsyncClient()

        if not self.config.send_message:
            raise ValueError("send_message endpoint is required but not configured")

    @property
    def config(self) -> WebhookConfig:
        return self.webhook_config

    async def send_message(self, message: str, ticket_id: str, agent_name: str) -> None:
        """Send a message to the user using the webhook configuration"""
        try:
            # Create a webhook message with the role from the config
            webhook_message = WebhookMessage(
                content=[TextInput(text=message)],
                role=self.config.message_role
            )

            # Convert to JSON
            message_json = webhook_message.model_dump(mode="json")

            # Add the name field back to each content item
            message_json["content"][0]["name"] = agent_name

            # Prepare the payload
            payload = {
                "message_id": str(uuid.uuid4()),
                "ticket_id": ticket_id,
                "message": message_json,
            }

            # Get the URL from config and replace ticket_id placeholder
            url = self.config.send_message.url.replace("{ticket_id}", ticket_id)

            # Make the API call
            GlobalLogger.info(f"Attempting to send message: {message}")
            response = await self.client.post(url, headers=self.config.send_message.headers, json=payload)
            response.raise_for_status()

            GlobalLogger.info(f"Message sent successfully to ticket {ticket_id}: {message}", extra={"response": response.text, "payload": payload, "url": url, "headers": self.config.send_message.headers})

        except Exception as e:
            GlobalLogger.error(f"Error sending message to ticket {ticket_id}: {e!s}")


    async def escalate_ticket(self, ticket_id: str, transfer_details: TransferDetails) -> bool:
        """Escalate a ticket to a human using the webhook configuration"""
        try:
            if not self.config.escalate:
                GlobalLogger.info(f"Escalate endpoint not configured for org: {self.config.org_id}. Skipping escalation.")
                return True

            # Prepare the payload
            payload = {
                "ticket_id": ticket_id,
                "reason": transfer_details.reason,
                "summary": transfer_details.summary
            }

            # Get the URL from config and replace ticket_id placeholder
            url = self.config.escalate.url.replace("{ticket_id}", ticket_id)

            # Make the API call
            response = await self.client.post(url, headers=self.config.escalate.headers, json=payload)
            response.raise_for_status()

            GlobalLogger.info(f"Ticket {ticket_id} escalated successfully. Reason: {transfer_details.reason}", extra={"response": response.text, "payload": payload})
            return True

        except Exception as e:
            GlobalLogger.error(f"Error escalating ticket {ticket_id}: {e!s}")
            return False

    async def close_ticket(self, ticket_id: str, end_ticket_details: EndTicketDetails) -> bool:
        """Close a ticket using the webhook configuration"""
        try:
            if not self.config.close:
                GlobalLogger.info(f"Close endpoint not configured for org: {self.config.org_id}. Skipping close.")
                return True

            # Prepare the payload
            payload = {
                "ticket_id": ticket_id,
                "reason": end_ticket_details.reason,
                "summary": end_ticket_details.summary
            }

            # Get the URL from config and replace ticket_id placeholder
            url = self.config.close.url.replace("{ticket_id}", ticket_id)

            # Make the API call
            response = await self.client.post(url, headers=self.config.close.headers, json=payload)
            response.raise_for_status()

            GlobalLogger.info(f"Ticket {ticket_id} closed successfully. Reason: {end_ticket_details.reason}", extra={"response": response.text, "payload": payload})
            return True

        except Exception as e:
            GlobalLogger.error(f"Error closing ticket {ticket_id}: {e!s}")
            return False
