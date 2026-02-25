import json
import os
import re
import traceback
from typing import List, Optional

import litellm
from pydantic import BaseModel
from shared.enums import Models
from shared.schemas import OpenAIMessage
from shared.utils.vault import get_secret

from clients.elastic_logger import ElasticsearchLogger
from clients.router import router
from clients.s3_logger import S3Logger
from logger import GlobalLogger

litellm.callbacks = [ElasticsearchLogger()]

os.environ["ANTHROPIC_API_KEY"] = get_secret("ANTHROPIC_API_KEY")
os.environ["AWS_REGION_NAME"] = "us-east-1"
os.environ["GEMINI_API_KEY"] = get_secret("GEMINI_API_KEY")

class LiteLLMClient:
    MAX_RETRIES: int = 3
    
    @staticmethod
    async def get_structured_response(
        messages: List[OpenAIMessage],
        response_model: BaseModel,
        model: str,
        reasoning_effort: Optional[str] = None,
        thinking: Optional[dict] = None,
        metadata: Optional[dict] = None,
        timeout: int = 120
    ) -> BaseModel:
        """
        Get structured response using specified model
        
        Args:
            messages: List of OpenAIMessage objects
            response_model: Pydantic model to validate and structure the response
            model: Name of the LLM model to use
            reasoning_effort: Optional reasoning effort level ("low", "medium", "high")
            
        Returns:
            Validated Pydantic model instance
        """
        try:
            try:
                normalized_model = Models(model)
            except (ValueError, KeyError):
                normalized_model = Models.GPT_5_MINI
            response = await router.acompletion(
                model=normalized_model.value,
                messages=[msg.model_dump() for msg in messages],
                max_retries=LiteLLMClient.MAX_RETRIES,
                response_format=response_model,
                reasoning_effort=reasoning_effort,
                thinking=thinking,
                metadata=metadata,
                timeout=timeout
            )

            # Get raw response json as string
            content = response.choices[0].message.content

            # Retry once if quote mismatch detected: 'text" pattern
            if isinstance(content, str) and re.search(r'''[\[:,]\s*'[^"]*?"(?=[,}\]])''', content):
                GlobalLogger.warning(f"Quote mismatch detected, retrying. Model: {normalized_model.value}")
                response = await router.acompletion(
                    model=normalized_model.value,
                    messages=[msg.model_dump() for msg in messages],
                    max_retries=LiteLLMClient.MAX_RETRIES,
                    response_format=response_model,
                    reasoning_effort=reasoning_effort,
                    thinking=thinking,
                    metadata=metadata
                )
                content = response.choices[0].message.content

            response_json = json.loads(content)
            return response_model.model_validate(response_json)

        except Exception as e:
            GlobalLogger.error(f"Error getting structured response with model {model}: {str(e)}\n{traceback.format_exc()}")
            raise e
    
    @staticmethod
    async def get_claude_thinking_regular_response(messages: List[OpenAIMessage], timeout: int = 120) -> str:
        try:
            response = await router.acompletion(
                model=Models.CLAUDE_3_7_SONNET_BEDROCK.value,
                messages=[msg.model_dump() for msg in messages],
                temperature=1,
                max_tokens=64000,
                thinking={"type": "enabled", "budget_tokens": 16384},
                timeout=timeout
            )
            
            # Extract text content from Claude's response
            content = response.choices[0].message.content
            if isinstance(content, list):
                text_content = " ".join(
                    item['text'] for item in content 
                    if isinstance(item, dict) and item.get('type') == 'text'
                )
            else:
                text_content = content
            
            GlobalLogger.info(f"\n\n\n Text content: {text_content} \n\n\n")

            #log the response to s3
            if hasattr(response.choices[0].message, 'reasoning_content'):
                S3Logger.log_to_s3(messages, text_content, response.choices[0].message.reasoning_content)
            else:
                S3Logger.log_to_s3(messages, text_content, None)
            return text_content
            
        except Exception as e:
            GlobalLogger.error(f"Error with Claude thinking response: {e}\n{traceback.format_exc()}")
            raise e
        
    @staticmethod
    async def get_gemini_thinking_regular_response(
        messages: List[OpenAIMessage],
        metadata: Optional[dict] = None,
        timeout: int = 120
    ) -> str:
        try:
            response = await router.acompletion(
                model=Models.GEMINI_2_5_PRO.value,
                messages=[msg.model_dump() for msg in messages],
                temperature=0.0,
                max_tokens=64000,
                metadata=metadata,
                timeout=timeout
            )
            
            # Extract text content from Claude's response
            content = response.choices[0].message.content
            if isinstance(content, list):
                text_content = " ".join(
                    item['text'] for item in content 
                    if isinstance(item, dict) and item.get('type') == 'text'
                )
            else:
                text_content = content
            
            GlobalLogger.info(f"\n\n\n Text content: {text_content} \n\n\n")
            GlobalLogger.info(f"Full response: {response}")

            #log the response to s3
            if hasattr(response.choices[0].message, 'reasoning_content'):
                S3Logger.log_to_s3(messages, text_content, response.choices[0].message.reasoning_content)
            else:
                S3Logger.log_to_s3(messages, text_content, None)
            return text_content
            
        except Exception as e:
            GlobalLogger.error(f"Error with Gemini thinking response: {e}\n{traceback.format_exc()}")
            raise e
        
    @staticmethod
    async def get_gemini_thinking_structured_response(
        messages: List[OpenAIMessage],
        response_model: BaseModel,
        timeout: int = 120
    ) -> BaseModel:
        try:
            response = await router.acompletion(
                model=Models.GEMINI_2_5_PRO_05_06.value,
                messages=[msg.model_dump() for msg in messages],
                temperature=0.0,
                max_tokens=64000,
                response_format=response_model,
                timeout=timeout
            )
            
            # Extract text content from Claude's response
            content = response.choices[0].message.content
            
            # Hydrate and validate response
            return response_model.model_validate(json.loads(content))
            
        except Exception as e:
            GlobalLogger.error(f"Error with Gemini thinking structured response: {e}\n{traceback.format_exc()}")
            raise e
