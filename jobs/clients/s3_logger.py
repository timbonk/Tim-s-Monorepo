import json
import threading
import time
import traceback
import uuid
from typing import List, Optional

from shared.schemas import OpenAIMessage
from shared.utils.s3_client import S3Client

from logger import GlobalLogger


class S3Logger:
    # Track active logging threads
    active_logging_threads: List[threading.Thread] = []
    
    @staticmethod
    def log_to_s3(messages: List[OpenAIMessage], response: str, thinking: Optional[str] = None) -> None:
        """Log prompt creation messages, response and thinking to S3 bucket"""
        try:
            bucket_name = 'gigaml-prompt-creation-responses'
            s3_client = S3Client(bucket_name=bucket_name)
            
            # Create a unique filename
            timestamp = int(time.time())
            request_id = str(uuid.uuid4())
            
            # Simple key with timestamp and UUID
            key = f"{timestamp}_{request_id}.json"
            
            # Prepare data to log
            log_data = {
                "timestamp": timestamp,
                "messages": [m.model_dump() if hasattr(m, "model_dump") else vars(m) for m in messages],
                "response": response
            }
            
            # Add thinking if available
            if thinking:
                log_data["thinking"] = thinking
            
            # Upload to S3
            s3_client.put_object_sync(
                body=json.dumps(log_data, default=str, indent=2),
                key=key,
                content_type='application/json'
            )
            
            GlobalLogger.info(f"Logged prompt creation data to S3: s3://{bucket_name}/{key}")
        except Exception as e:
            GlobalLogger.error(f"Failed to log prompt creation data to S3: {e}\n{traceback.format_exc()}")
        finally:
            # Clean up thread tracking - remove self from active threads list
            current_thread = threading.current_thread()
            if current_thread in S3Logger.active_logging_threads:
                S3Logger.active_logging_threads.remove(current_thread)
    
    @staticmethod
    def log_to_s3_background(messages: List[OpenAIMessage], response: str, thinking: Optional[str] = None) -> threading.Thread:
        """Run the S3 logging in a background thread"""
        thread = threading.Thread(
            target=S3Logger.log_to_s3,
            args=(messages, response, thinking)
        )
        # Non-daemon thread - will prevent program exit until complete
        thread.daemon = False
        # Track the thread so it can be joined if needed
        S3Logger.active_logging_threads.append(thread)
        thread.start()
        return thread