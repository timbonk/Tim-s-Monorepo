import re
from enum import Enum, auto
from typing import Any

from azure.ai.textanalytics.aio import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from azure.core.pipeline.policies import AsyncRetryPolicy
from shared.schemas import OpenAIMessage, TextInput
from shared.utils.vault import get_secret

from logger import GlobalLogger


class RedactionTargetType(Enum):
    MESSAGE_CONTENT = auto()
    TEXT_INPUT = auto()
    TOOL_ARGUMENTS = auto()


class PIIRedactor:
    MAX_DOCS_PER_REQUEST = 5  # Azure PII sync limit

    def __init__(self):
        self.endpoint = get_secret("AZURE_PII_REACTION_ENDPOINT")
        self.key = get_secret("AZURE_PII_REACTION_KEY")
        retry_policy = AsyncRetryPolicy(
            retry_total=5,
            retry_backoff_factor=0.5,
            retry_backoff_max=30,
        )

        self.text_analytics_client = TextAnalyticsClient(
            endpoint=self.endpoint,
            credential=AzureKeyCredential(self.key),
            retry_policy=retry_policy,
        )

    async def close(self) -> None:
        """Close the underlying async HTTP session."""
        await self.text_analytics_client.close()

    async def redact_text(self, text: str) -> str:
        """
        Takes text input and returns the redacted version with PII entities removed.

        Example input:
            "Parker Doe has repaid all of their loans as of 2020-04-25.
            Their SSN is 859-98-0987. To contact them, use their phone number
            555-555-5555. They are originally from Brazil and have Brazilian CPF number 998.214.865-68"

        Example output:
            ********** has repaid all of their loans as of **********.
            Their SSN is ***********. To contact them, use their phone number
            ************. They are originally from Brazil and have Brazilian CPF number 998.214.865-68

        Docs: https://learn.microsoft.com/en-us/python/api/overview/azure/ai-textanalytics-readme?view=azure-python&preserve-view=true#recognize-pii-entities
        """
        return (await self.redact_texts([text]))[0]

    async def redact_texts(self, texts: list[str]) -> list[str]:
        """Redact a list of texts using batched Azure calls to reduce RPM."""
        if not texts:
            return []

        redacted_texts = list(texts)

        for start in range(0, len(texts), self.MAX_DOCS_PER_REQUEST):
            batch = texts[start : start + self.MAX_DOCS_PER_REQUEST]
            try:
                results = await self.text_analytics_client.recognize_pii_entities(batch)
                for idx, doc in enumerate(results):
                    if doc.is_error:
                        continue
                    redacted_texts[start + idx] = self._replace_numbers_with_stars(
                        doc.redacted_text
                    )
            except Exception as e:
                GlobalLogger.warning(
                    "[PIIRedactor] Azure batch redaction failed",
                    extra={
                        "service": "agents",
                        "start_index": start,
                        "batch_size": len(batch),
                        "error": str(e),
                    },
                )
                raise

        return redacted_texts

    def _replace_numbers_with_stars(self, text: str) -> str:
        """
        Replace all number words with stars.

        Example:
            "one" -> "***"
            "two" -> "***"
            "Three." -> "****."
        """
        # Dictionary of number words to find and replace
        number_words = {
            "zero": "****",
            "one": "***",
            "two": "***",
            "three": "*****",
            "four": "****",
            "five": "****",
            "six": "***",
            "seven": "*****",
            "eight": "*****",
            "nine": "****",
            "ten": "***",
            "eleven": "******",
            "twelve": "******",
            "thirteen": "********",
            "fourteen": "********",
            "fifteen": "*******",
            "sixteen": "*******",
            "seventeen": "*********",
            "eighteen": "********",
            "nineteen": "********",
            "twenty": "******",
            "thirty": "******",
            "forty": "*****",
            "fifty": "*****",
            "sixty": "*****",
            "seventy": "*******",
            "eighty": "******",
            "ninety": "******",
        }

        # Case insensitive replacement
        for word, stars in number_words.items():
            # Match whole words with word boundaries and handle punctuation
            pattern = r"(\b)(" + word + r")(\b|[.,;!?])"
            text = re.sub(pattern, r"\1" + stars + r"\3", text, flags=re.IGNORECASE)

            # Handle capitalized versions
            capitalized = word.capitalize()
            pattern = r"(\b)(" + capitalized + r")(\b|[.,;!?])"
            text = re.sub(pattern, r"\1" + stars + r"\3", text, flags=re.IGNORECASE)

        return text

    async def redact_messages(self, messages: list[OpenAIMessage]) -> list[OpenAIMessage]:
        """
        Redacts PII from a list of OpenAIMessage objects. Reassigns msg.content and msg.tool_calls.function.arguments.

        Args:
            messages: List of OpenAIMessage objects

        Returns:
            List of OpenAIMessage objects with PII redacted
        """
        redacted_messages = []
        pending_texts: list[str] = []
        pending_targets: list[tuple[RedactionTargetType, Any]] = []

        for message in messages:
            # Create a copy of the message to avoid modifying the original
            redacted_message = message.model_copy(deep=True)

            # Redact string content
            if isinstance(redacted_message.content, str):
                pending_texts.append(redacted_message.content)
                pending_targets.append((RedactionTargetType.MESSAGE_CONTENT, redacted_message))
            # Redact list content (TextInput objects)
            elif isinstance(redacted_message.content, list):
                redacted_content = []
                for item in redacted_message.content:
                    if isinstance(item, TextInput):
                        item_copy = item.model_copy()
                        pending_texts.append(item_copy.text)
                        pending_targets.append((RedactionTargetType.TEXT_INPUT, item_copy))
                        redacted_content.append(item_copy)
                    else:
                        # Keep ImageInput objects as they are
                        redacted_content.append(item)
                redacted_message.content = redacted_content

            # Redact tool calls
            if redacted_message.tool_calls:
                for tool_call in redacted_message.tool_calls:
                    if tool_call.function and tool_call.function.arguments:
                        pending_texts.append(tool_call.function.arguments)
                        pending_targets.append((RedactionTargetType.TOOL_ARGUMENTS, tool_call))

            redacted_messages.append(redacted_message)

        redacted_values = await self.redact_texts(pending_texts)
        for (target_type, target_obj), redacted_value in zip(
            pending_targets, redacted_values, strict=True
        ):
            if target_type == RedactionTargetType.MESSAGE_CONTENT:
                target_obj.content = redacted_value
            elif target_type == RedactionTargetType.TEXT_INPUT:
                target_obj.text = redacted_value
            elif target_type == RedactionTargetType.TOOL_ARGUMENTS:
                target_obj.function.arguments = redacted_value

        return redacted_messages


pii_redactor = PIIRedactor()
