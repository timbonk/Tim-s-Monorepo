import asyncio
import tempfile
import traceback
from enum import Enum, auto
from pathlib import Path
from typing import Any, List, Optional, Tuple

import boto3
from azure.ai.textanalytics import TextAnalyticsClient
from azure.core.credentials import AzureKeyCredential
from azure.core.pipeline.policies import RetryPolicy
from botocore.exceptions import ClientError
from deepgram import DeepgramClient, PrerecordedOptions
from pydub import AudioSegment
from pydub.generators import Sine
from shared.schemas import OpenAIMessage, TextInput
from shared.utils.s3_client import S3Client
from shared.utils.vault import get_secret

from logger import GlobalLogger

TEXT_ANALYTICS_RETRY_POLICY = RetryPolicy(
    retry_total=5,
    retry_backoff_factor=0.5,
    retry_backoff_max=30,
)

TEXT_ANALYTICS_CLIENT = TextAnalyticsClient(
    endpoint=get_secret("AZURE_PII_REACTION_ENDPOINT"),
    credential=AzureKeyCredential(get_secret("AZURE_PII_REACTION_KEY")),
    retry_policy=TEXT_ANALYTICS_RETRY_POLICY,
)


class RedactionTargetType(Enum):
    MESSAGE_CONTENT = auto()
    TEXT_INPUT = auto()
    TOOL_ARGUMENTS = auto()


class PIIRedactor:
    MAX_DOCS_PER_REQUEST = 5  # Azure PII sync limit

    def redact_text(self, text: str) -> str:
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
        return self.redact_texts([text])[0]

    def redact_texts(self, texts: List[str]) -> List[str]:
        """Redact a list of texts using batched Azure calls to reduce RPM."""
        if not texts:
            return []

        redacted_texts = list(texts)

        for start in range(0, len(texts), self.MAX_DOCS_PER_REQUEST):
            batch = texts[start:start + self.MAX_DOCS_PER_REQUEST]
            try:
                results = TEXT_ANALYTICS_CLIENT.recognize_pii_entities(batch)
                for idx, doc in enumerate(results):
                    if doc.is_error:
                        continue
                    redacted_texts[start + idx] = self._replace_numbers_with_stars(doc.redacted_text)
            except Exception as e:
                GlobalLogger.warning(
                    "[PIIRedactor] Azure batch redaction failed",
                    extra={
                        "service": "jobs",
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
        import re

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

    def redact_messages(self, messages: List[OpenAIMessage]) -> List[OpenAIMessage]:
        """
        Redacts PII from a list of OpenAIMessage objects. Reassigns msg.content and msg.tool_calls.function.arguments.

        Args:
            messages: List of OpenAIMessage objects

        Returns:
            List of OpenAIMessage objects with PII redacted
        """
        redacted_messages = []
        pending_texts: List[str] = []
        pending_targets: List[Tuple[RedactionTargetType, Any]] = []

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

        redacted_values = self.redact_texts(pending_texts)
        for (target_type, target_obj), redacted_value in zip(pending_targets, redacted_values):
            if target_type == RedactionTargetType.MESSAGE_CONTENT:
                target_obj.content = redacted_value
            elif target_type == RedactionTargetType.TEXT_INPUT:
                target_obj.text = redacted_value
            elif target_type == RedactionTargetType.TOOL_ARGUMENTS:
                target_obj.function.arguments = redacted_value

        return redacted_messages

    # ------------------------------------------------------------------
    #                    AUDIO-LEVEL PII REDACTION
    # ------------------------------------------------------------------
    @classmethod
    async def redact_audio_deepgram(
        cls,
        ticket_id: str,
    ) -> Optional[str]:
        """
        Use Deepgram's hosted `redact=pii` feature to detect PII in an English
        call recording and overlay a beep tone over those spans. The redacted
        file is uploaded back to the same S3 url.
        
        Returns:
            The S3 URL of the redacted recording if successful, None if failed.
        """
        bucket = get_secret("CALL_RECORDING_BUCKET_NAME")
        unredacted_key = f"{ticket_id}-recording-unredacted.mp4"
        redacted_key = f"{ticket_id}-recording.mp4"
        s3_client = S3Client(bucket_name=bucket)

        try:
            # Custom retry logic for NoSuchKey errors (boto3 retries don't handle this)
            max_wait_time = 60 * 5  # 5 minutes total
            wait_interval = 30  # 30 seconds between attempts
            total_waited = 0
            audio_bytes = None

            while total_waited < max_wait_time:
                try:
                    audio_bytes = s3_client.get_object_sync(key=unredacted_key)
                    GlobalLogger.info(
                        f"Successfully retrieved recording for ticket {ticket_id} after {total_waited} seconds"
                    )
                    break
                except ClientError as e:
                    if e.response["Error"]["Code"] == "NoSuchKey":
                        if total_waited == 0:
                            GlobalLogger.info(
                                f"Recording not yet available for ticket {ticket_id} (key: {unredacted_key}), starting retry with backoff"
                            )
                        await asyncio.sleep(wait_interval)
                        total_waited += wait_interval
                        if total_waited >= max_wait_time:
                            GlobalLogger.error(
                                f"Recording not found for ticket {ticket_id} after {max_wait_time} seconds"
                            )
                            return None
                    else:
                        # For other S3 errors, don't retry
                        GlobalLogger.error(
                            f"S3 error retrieving recording for ticket {ticket_id}: {e}"
                        )
                        return None
                except Exception as e:
                    GlobalLogger.error(
                        f"Unexpected error retrieving recording for ticket {ticket_id}: {e}"
                    )
                    return None

            if audio_bytes is None:
                GlobalLogger.error(
                    f"Failed to retrieve recording for ticket {ticket_id} after retries"
                )
                return None

            # Save the original unredacted audio
            unredacted_key = f"{ticket_id}-recording_unredacted.mp4"
            try:
                s3_client.put_object_sync(
                    body=audio_bytes,
                    key=unredacted_key,
                    content_type="audio/mp4"
                )
                GlobalLogger.info(
                    f"Saved unredacted audio for ticket {ticket_id} to {unredacted_key}"
                )
            except Exception as e:
                GlobalLogger.error(
                    f"Failed to save unredacted audio for ticket {ticket_id}: {e}"
                )
                # Continue with redaction even if saving unredacted fails

            api_key = get_secret("DEEPGRAM_API_KEY")
            dg = DeepgramClient(api_key)

            opts = PrerecordedOptions(
                model="nova-3",
                language="multi",
                redact=["numbers", "pii", "pci"],
                detect_entities=True,
                smart_format=True,
                punctuate=True,
            )

            dg_response = await dg.listen.asyncrest.v("1").transcribe_file(
                {"buffer": audio_bytes},
                opts,
            )

            GlobalLogger.info(f"Deepgram response: {dg_response}")

            # Flat list of Deepgram word objects (attributes: word, start, end…)
            words = dg_response.results.channels[0].alternatives[0].words

            pii_spans: list[tuple[float, float]] = []
            for w in words:
                word_lower = w.word.lower()
                if word_lower.startswith("[") and word_lower.endswith("]"):
                    pii_spans.append((w.start, w.end))

            # ------------------------------------------------------------------
            #  Additional Azure PII detection (names, orgs, etc.)
            # ------------------------------------------------------------------
            try:
                # Build lexical transcript + word map for offset→timestamp mapping
                transcript_parts: list[str] = []
                #  list of tuples (char_start, char_end, time_start, time_end)
                word_map: list[tuple[int, int, float, float]] = []
                char_pos = 0
                for idx, w in enumerate(words):
                    token = w.word
                    if idx:
                        transcript_parts.append(" ")
                        char_pos += 1
                    start_char = char_pos
                    transcript_parts.append(token)
                    char_pos += len(token)
                    end_char = char_pos
                    word_map.append((start_char, end_char, w.start, w.end))

                # Re-assemble the transcript from Deepgram's lexical tokens
                transcript_full = "".join(transcript_parts)

                doc = TEXT_ANALYTICS_CLIENT.recognize_pii_entities([transcript_full])[0]

                # For each entity, find the earliest & latest word whose character span overlaps the entity span
                extra_spans: list[tuple[float, float]] = []
                for ent in doc.entities:
                    # offset is the offset of the word in the transcript
                    e_start = ent.offset
                    # length is the length of the word in the transcript
                    e_end = ent.offset + ent.length
                    first = next((m for m in word_map if m[1] >= e_start), None)
                    last = next((m for m in reversed(word_map) if m[0] <= e_end), None)
                    if first and last:
                        extra_spans.append((first[2], last[3]))

                if extra_spans:
                    pii_spans.extend(extra_spans)
            except Exception as az_err:
                GlobalLogger.error(
                    f"Azure secondary PII pass failed for {ticket_id}: {az_err}"
                )

            if not pii_spans:
                GlobalLogger.info(
                    f"No PII spans detected for session {ticket_id}; copying original audio to {redacted_key}"
                )

                try:
                    # Use server-side copy for efficiency – no need to re-upload bytes
                    recording_url = s3_client.copy_object_sync(
                        source_key=unredacted_key,
                        dest_key=redacted_key,
                        content_type="audio/mp4",
                    )
                    GlobalLogger.info(
                        f"Uploaded original (unredacted) recording to canonical key for ticket {ticket_id}"
                    )
                    
                    # Return the S3 URL since no redaction was needed
                    return recording_url
                except Exception as up_err:
                    GlobalLogger.error(
                        f"Failed to upload original recording for {ticket_id}: {up_err}"
                    )
                    return None

            tmp_in = Path(tempfile.mktemp(suffix=".wav"))
            tmp_in.write_bytes(audio_bytes)

            # Overlay beep on spans
            audio = AudioSegment.from_file(tmp_in)
            beep_unit = Sine(1000).to_audio_segment(duration=500).apply_gain(-4)

            # deduplicate overlapping spans
            merged: list[tuple[float, float]] = []
            for s, e in sorted(pii_spans, key=lambda x: x[0]):
                if not merged:
                    merged.append((s, e))
                else:
                    ls, le = merged[-1]
                    if s <= le + 0.1:  # overlap or tiny gap
                        merged[-1] = (ls, max(le, e))
                    else:
                        merged.append((s, e))

            for start, end in merged:
                # Shift the start of the beep slightly earlier to ensure we catch the full word,
                # but clamp to 0 ms so we never create negative indexes (which would slice from
                # the *end* of the audio and place the beep in the wrong position).
                FUDGE_MS = 1000  # start the beep 1 s earlier than Deepgram timestamp

                start_ms = max(0, int(start * 1000) - FUDGE_MS)
                end_ms = int(end * 1000)
                duration = end_ms - start_ms

                # Build a beep segment exactly as long as the PII span
                beep = beep_unit * max(1, (duration // 500) + 1)
                beep = beep[:duration]  # Trim to exact length

                # Replace (not mix)
                audio = audio[:start_ms] + beep + audio[end_ms:]

            tmp_out = Path(tempfile.mktemp(suffix=".mp4"))
            audio.export(tmp_out, format="mp4")

            # Upload redacted file
            boto3.client("s3").upload_file(
                str(tmp_out),
                bucket,
                redacted_key,
                ExtraArgs={"ContentType": "audio/mp4"},
            )
            GlobalLogger.info(
                f"Uploaded redacted recording for ticket {ticket_id} to key {redacted_key}"
            )
            
            # Return the S3 URL of the redacted recording
            aws_region = get_secret("AWS_DEFAULT_REGION")
            recording_url = f"https://{bucket}.s3.{aws_region}.amazonaws.com/{redacted_key}"
            return recording_url

        except Exception as err:
            GlobalLogger.error(
                f"Deepgram audio redaction failed for session {ticket_id}: {err}, Traceback: {traceback.format_exc()}"
            )
            return None
        finally:
            # Delete the unredacted file from S3
            try:
                s3_client.delete_object_sync(key=unredacted_key)
                GlobalLogger.info(
                    f"Deleted unredacted recording for ticket {ticket_id} from key {unredacted_key}"
                )
            except Exception as delete_err:
                GlobalLogger.error(
                    f"Failed to delete unredacted recording for ticket {ticket_id} from key {unredacted_key}: {delete_err}"
                )


pii_redactor = PIIRedactor()
