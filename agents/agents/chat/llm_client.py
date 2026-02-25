import json
import time
import traceback
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel
from shared.enums import Models
from shared.schemas import ImageInput, OpenAIMessage, OpenAIUrl, TextInput
from shared.schemas.model_config import ModelConfig
from shared.utils.reasoning_utils import apply_reasoning_effort_to_completion_params
from shared.utils.verbosity_utils import apply_verbosity_to_completion_params

from agents.chat.exceptions import EndTicketSuccess, TransferSuccess
from clients.router import router
from communication_manager.base import CommunicationManager
from communication_manager.types import EndTicketResult, TransferResult
from constants import ALL_COMPUTER_TOOL_TYPES, TRANSFER_CONV_TOOL_NAME, get_computer_use_config
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from tools.tool_manager import ToolManager
from tools.types import ToolCallResponse
from utils.image_utils import process_data_url_image


class LLMResponse(BaseModel):
    """Response model from the LLM client"""
    content: str  # The final response content from the LLM
    store_updates: dict[str, Any]  # Updates to store during processing
    messages: list[OpenAIMessage] | None = None  # All messages processed by the LLM (entire chat history), including tool calls and responses
                                                   # Note: this does NOT include the final assistant response which is in content field
    thinking_blocks: list[Any] | None = None  # Anthropic thinking blocks for the final response

class LLMClient:
    #base LLM client class
    MAX_RETRIES: int = 3

    @staticmethod
    def _change_messages_for_anthropic(
        messages: list[OpenAIMessage],
        model: Models
    ) -> list[OpenAIMessage]:
        """
        Change messages for anthropic
        """
        if model == Models.CLAUDE_3_5_SONNET:
            if messages[1].role != 'user':
                #first message for anthropic should be user message
                messages.insert(1, OpenAIMessage(role='user', content="Hi"))
        return messages

    @staticmethod
    async def get_regular_response(
        messages: list[OpenAIMessage],
        model_config: ModelConfig,
        communication_manager: CommunicationManager,
        tool_manager: ToolManager,
        store: dict[str, Any],
        send_progress: bool = False,
        return_messages: bool = False,
        metadata: dict | None = None,
        _iteration_count: int = 0,
        _max_iterations: int = 3,
        tool_log_hook: Callable[[dict[str, Any]], None] | None = None,
    ) -> LLMResponse:
        """
        Get response using specified model
        """
        try:
            # Prevent infinite tool-calling loops
            if _iteration_count >= _max_iterations:
                GlobalLogger.error(
                    f"Maximum tool call iterations ({_max_iterations}) reached. Breaking loop to prevent infinite recursion.",
                    extra={
                        "iteration_count": _iteration_count,
                        "message_count": len(messages),
                        "last_messages": [msg.model_dump() for msg in messages[-5:]] if len(messages) >= 5 else [msg.model_dump() for msg in messages],
                    }
                )
                # Return a fallback response instead of continuing
                return LLMResponse(
                    content="I apologize, but I've encountered an issue processing your request. Please try rephrasing or contact support.",
                    store_updates=store,
                    messages=messages if return_messages else None
                )

            model = model_config.model
            messages = LLMClient._change_messages_for_anthropic(messages, model)

            # Check if computer tool is present and update config based on model
            has_computer_tool = False
            computer_config = get_computer_use_config(model.value)
            if tool_manager.tools:
                for t in tool_manager.tools:
                    if t.get("type") in ALL_COMPUTER_TOOL_TYPES:
                        has_computer_tool = True
                        # Update tool type to match model's required version
                        t["type"] = computer_config["tool_type"]

            # Build completion parameters
            completion_params = {
                "model": model.value,
                "messages": [msg.model_dump() for msg in messages],
                "max_retries": LLMClient.MAX_RETRIES,
                "temperature": 0.0, # We will override later if we have enabled reasoning effort
                "tools": tool_manager.tools,
                "stream": False,
                "parallel_tool_calls": False if tool_manager.tools else None, #only works for OpenAI currently,
                "metadata": metadata
            }

            # Add Anthropic beta flag when computer tool is present
            if has_computer_tool and model.is_anthropic():
                completion_params["extra_headers"] = {
                    "anthropic-beta": computer_config["beta_flag"]
                }

            # Apply reasoning effort from ModelConfig if present
            if model_config.reasoning_effort:
                apply_reasoning_effort_to_completion_params(
                    completion_params=completion_params,
                    reasoning_effort=model_config.reasoning_effort,
                    model=model
                )

            # Apply verbosity configuration to completion params
            apply_verbosity_to_completion_params(
                completion_params=completion_params,
                verbosity=model_config.verbosity,
                model=model
            )

            start_time = time.time()
            # Pre-request log for Signoz
            GlobalLogger.info(
                "LLM Request",
                extra={
                    "messages": [msg.model_dump() for msg in messages],
                    "message_count": len(messages),
                    "tools": tool_manager.tools,
                    "tools_count": len(tool_manager.tools) if tool_manager.tools else 0,
                    "model": model.value,
                    "reasoning_effort": completion_params.get("reasoning_effort"),
                    "verbosity": completion_params.get("extra_body", {}).get("verbosity"),
                    "temperature": completion_params.get("temperature"),
                    "iteration_count": _iteration_count,
                },
            )

            response = await router.acompletion(**completion_params)

            new_message = response.choices[0].message

            if new_message.tool_calls:
                messages.append(OpenAIMessage(**new_message.model_dump(mode = "json")))
                tool_start_time = time.perf_counter()
                tool_response: ToolCallResponse = await tool_manager.run_tool(
                    tool_name=new_message.tool_calls[0].function.name,
                    arguments=new_message.tool_calls[0].function.arguments,
                    current_history=messages[:-1].copy(),
                    store=store
                )
                tool_duration_ms = round((time.perf_counter() - tool_start_time) * 1000, 3)
                tool_name = new_message.tool_calls[0].function.name

                if tool_log_hook:
                    try:
                        tool_log_hook(
                            {
                                "name": tool_name,
                                "duration_ms": tool_duration_ms,
                                "logs": tool_response.logs or [],
                                "timestamp": get_current_time_ms(),
                                "success": tool_response.success,
                                "output": tool_response.assistant_message,
                                "arguments": new_message.tool_calls[0].function.arguments,
                            }
                        )
                    except Exception as hook_err:
                        GlobalLogger.error(f"Tool log hook failed: {hook_err}")
                #handle transfer and end chats separately
                if tool_name == TRANSFER_CONV_TOOL_NAME:
                    GlobalLogger.info("Transfer to agent tool called")
                    transfer_result: TransferResult = TransferResult(**json.loads(tool_response.assistant_message))
                    if transfer_result.success:
                        raise TransferSuccess(reason=transfer_result.reason)
                    else:
                        #transfer failed, lets continue with the regular flow
                        pass

                elif tool_name == "end_conversation":
                    GlobalLogger.info("End conversation tool called")
                    end_ticket_result: EndTicketResult = EndTicketResult(**json.loads(tool_response.assistant_message))
                    if end_ticket_result.success:
                        raise EndTicketSuccess()
                    else:
                        #end ticket failed, lets continue with the regular flow
                        pass

                # Generic tool response content formatting
                # Parse assistant_message as JSON with standardized content blocks format
                # Client contract: {"content": [{"type": "image_url", "image_url": "data:image/png;base64,..."}, {"type": "text", "text": "..."}]}
                # Backend converts to typed models for OpenAIMessage compatibility
                tool_msg_content = tool_response.assistant_message

                if isinstance(tool_response.assistant_message, str):
                    try:
                        parsed = json.loads(tool_response.assistant_message)
                        # Check if it has a "content" array
                        if isinstance(parsed, dict):
                            content_blocks = parsed.get("content")
                            if isinstance(content_blocks, list) and len(content_blocks) > 0:
                                # Convert JSON blocks to typed models
                                typed_blocks = []
                                org_id = (metadata or {}).get("org_id") if isinstance(metadata, dict) else None
                                conv_id = (metadata or {}).get("conversation_id") if isinstance(metadata, dict) else None

                                for block in content_blocks:
                                    if not isinstance(block, dict):
                                        continue

                                    block_type = block.get("type")

                                    if block_type == "image_url":
                                        # Handle simplified format: image_url as string directly
                                        # {"type": "image_url", "image_url": "data:image/png;base64,..."}
                                        image_url_value = block.get("image_url")
                                        if isinstance(image_url_value, str) and image_url_value:
                                            # Replace data URL with presigned S3 URL if applicable (server-side upload)
                                            desc = await process_data_url_image(
                                                image_url_value,
                                                org_id=org_id,
                                                conversation_id=conv_id,
                                                object_stem=f"tool_{new_message.tool_calls[0].id}" if new_message.tool_calls else "tool_unknown",
                                                expires_in=43200,  # 12 hours
                                            )
                                            final_url = (desc or {}).get("url") or image_url_value
                                            typed_blocks.append(
                                                ImageInput(
                                                    type="image_url",
                                                    image_url=OpenAIUrl(url=final_url)
                                                )
                                            )
                                    elif block_type == "text":
                                        # Handle text format: {"type": "text", "text": "..."}
                                        text = block.get("text", "")
                                        if text:
                                            typed_blocks.append(
                                                TextInput(
                                                    type="text",
                                                    text=text
                                                )
                                            )

                                # Use typed blocks if any were successfully converted
                                if typed_blocks:
                                    tool_msg_content = typed_blocks
                            # If parsed JSON but no content array, keep as string
                    except (json.JSONDecodeError, TypeError, AttributeError):
                        # Not JSON or invalid format, use as plain string
                        pass

                #add it to the history
                messages.append(OpenAIMessage(
                    role="tool",
                    tool_call_id=new_message.tool_calls[0].id,
                    content=tool_msg_content,
                    timestamp=get_current_time_ms()
                ))

                store.update(tool_response.store_updates)
                #run the llm again
                return await LLMClient.get_regular_response(
                    messages=messages,
                    model_config=model_config,
                    communication_manager=communication_manager,
                    tool_manager=tool_manager,
                    store=store,
                    send_progress=send_progress,
                    return_messages=return_messages,
                    metadata=metadata,
                    _iteration_count=_iteration_count + 1,
                    _max_iterations=_max_iterations,
                    tool_log_hook=tool_log_hook,
                )

            #temporary logs
            GlobalLogger.info(
                "LLM Response",
                extra={
                    "content": response.choices[0].message.content,
                    "time_taken": time.time() - start_time
                }
            )

            # Return a consistent response model
            return LLMResponse(
                content=response.choices[0].message.content,
                store_updates=store,
                messages=messages if return_messages else None,
                thinking_blocks=getattr(response.choices[0].message, "thinking_blocks", None),
            )

        except TransferSuccess:
            #transfer successful, lets end the chat
            raise
        except EndTicketSuccess:
            #end ticket successful, lets end the chat
            raise
        except Exception as e:
            print(f"Error with LLM Client {model_config.model}: {e}, traceback: {traceback.format_exc()}")
            raise e
