import asyncio
import inspect
import os
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Optional

import modal
from pydantic import BaseModel

# Direct imports from each module
from agent_policies.main import publish_shared_policy, update_policy
from git_build_commit.main import build_git_commit
from git_sync.main import sync_to_git
from ingest_kb_docs.main import ingest_documents
from ingest_transcripts.main import ingest_human_transcripts, ingest_recordings
from insights.main import preview_insight, run_insight
from intents.main import generate_subintents
from litmus.main import run_tests
from logger import GlobalLogger
from scrape_kb_docs.main import scrape_single_kb
from session_analysis.main import (
    analyze_session,
    backfill_custom_field_for_tickets,
    backfill_post_conversation_code,
)

# In-memory storage for local execution results and tasks
_local_execution_results = {}
_local_execution_tasks = {}
_executor = ThreadPoolExecutor()

class JobResponse(BaseModel):
    object_id: str

class RemoteModalService:
    """
    Service for executing Modal functions either remotely or locally based on environment.
    
    This class provides a unified interface to run functions that would normally be
    executed via modal.Function.lookup, but can also run them locally for development.
    """
    
    # Direct mapping of app names to their functions
    APP_FUNCTION_MAP = {
        "ingest-kb-docs": {
            "ingest_documents": ingest_documents
        },
        "ingest-transcripts": {
            "ingest_human_transcripts": ingest_human_transcripts,
            "ingest_recordings": ingest_recordings,
        },
        "agent-policies": {
            "update_policy": update_policy,
            "publish_shared_policy": publish_shared_policy,
        },
        "session-analysis": {
            "analyze_session": analyze_session,
            "backfill_custom_field_for_tickets": backfill_custom_field_for_tickets,
            "backfill_post_conversation_code": backfill_post_conversation_code
        },
        "scrape-kb-docs": {
            "scrape_single_kb": scrape_single_kb
        },
        "litmus": {
            "run_tests": run_tests
        },
        "insights": {
            "run_insight": run_insight,
            "preview_insight": preview_insight,
        },
        "intents": {
            "generate_subintents": generate_subintents,
        },
        "git-sync": {
            "sync_to_git": sync_to_git,
        },
        "git-build-commit": {
            "build_git_commit": build_git_commit,
        },
    }
    
    @staticmethod
    def is_local_env() -> bool:
        """Check if we're running in a local environment."""
        return os.environ.get("ENV", "").lower() == "local" or os.environ.get("ENV", "").lower() == "preview"
    
    @classmethod
    def lookup(cls, app_name: str, function_name: str) -> "FunctionProxy":
        """
        Look up a function by app name and function name.
        
        Args:
            app_name: Name of the Modal app (e.g., "ingest-kb-docs")
            function_name: Name of the function within the app (e.g., "ingest_documents")
            
        Returns:
            A FunctionProxy that can be used to execute the function
        """
        return FunctionProxy(app_name, function_name)


async def _run_function(func, request):
    """Run a function and await its result, assuming it returns a coroutine."""
    result = await func(request)
    return result


async def _execute_function_in_background(job_id, func, request):
    """
    Execute a function asynchronously and store its result.
    
    This assumes all functions return coroutines.
    """
    try:
        GlobalLogger.info(f"Starting background execution of job_id={job_id} for function {func.__name__}")
        # Store processing status
        _local_execution_results[job_id] = {
            "status": "processing",
            "message": "Job is still processing"
        }
        
        result = await _run_function(func, request)
        GlobalLogger.info(f"Job {job_id}: Execution completed successfully")
        
        # Store success result
        _local_execution_results[job_id] = {
            "status": "success",
            "result": result
        }
    except Exception as e:
        # Store error result
        GlobalLogger.error(f"Job {job_id}: Execution failed: {str(e)}, traceback: {traceback.format_exc()}")
        _local_execution_results[job_id] = {
            "status": "error",
            "message": str(e)
        }
    finally:
        # Clean up the task reference
        if job_id in _local_execution_tasks:
            del _local_execution_tasks[job_id]


class FunctionProxy:
    """Proxy class that handles execution of Modal functions locally or remotely."""
    
    def __init__(self, app_name: str, function_name: str):
        self.app_name = app_name
        self.function_name = function_name
        
    def _import_local_function(self) -> Optional[Callable]:
        """Get the directly imported function."""
        try:
            app_functions = RemoteModalService.APP_FUNCTION_MAP.get(self.app_name)
            if not app_functions:
                raise ImportError(f"No functions configured for app: {self.app_name}")
                
            function = app_functions.get(self.function_name)
            if not function:
                raise ImportError(f"Function {self.function_name} not found in app {self.app_name}")
            
            # Check if the function has an actual implementation
            inspect.getsource(function)
            
            return function
        except Exception as e:
            raise ImportError(f"Failed to get function {self.function_name} from app {self.app_name}: {str(e)}")
    
    def __call__(self, *args, **kwargs) -> Any:
        """Execute the function with the given arguments."""
        if RemoteModalService.is_local_env():
            # Local execution
            GlobalLogger.info(f"Executing {self.app_name}.{self.function_name} locally")
            function = self._import_local_function()
            return function(*args, **kwargs)
        else:
            # Remote execution via Modal
            GlobalLogger.info(f"Executing {self.app_name}.{self.function_name} remotely via Modal")
            modal_function = modal.Function.from_name(self.app_name, self.function_name)
            return modal_function(*args, **kwargs)

    async def call_async(self, request: Any) -> Any:
        """Execute function and return its result inline (awaited).

        - Local: invoke the imported function; await if coroutine.
        - Remote: use Modal's async call API to await the result.
        """
        if RemoteModalService.is_local_env():
            GlobalLogger.info(f"call_async: executing {self.app_name}.{self.function_name} locally")
            function = self._import_local_function()
            result = function(request)
            if inspect.isawaitable(result):
                return await result
            return result
        GlobalLogger.info(f"call_async: executing {self.app_name}.{self.function_name} remotely via Modal")
        modal_function = modal.Function.from_name(self.app_name, self.function_name)
        return await modal_function.remote.aio(request)
    
    def spawn(self, request: Any) -> JobResponse:
        """
        Spawn the function execution and return a job ID.
        
        For remote execution, this uses modal's spawn feature.
        For local execution, this executes the function in a background task.
        
        Args:
            request: The request object to pass to the function
            
        Returns:
            Dictionary with job_id for tracking the execution
        """
        if RemoteModalService.is_local_env():
            # Local execution
            GlobalLogger.info(f"Spawning local execution of {self.app_name}.{self.function_name}")
            try:
                function = self._import_local_function()
                
                # Generate unique job ID for local execution
                # Using just first 10 chars of the UUID
                job_id = f"local-{str(uuid.uuid4())[:10]}"
                
                # Create background task to run the function
                loop = asyncio.get_event_loop()
                task = loop.create_task(_execute_function_in_background(job_id, function, request))
                
                # Store the task for reference
                _local_execution_tasks[job_id] = task
                
                GlobalLogger.info(f"Created job with ID: {job_id}")
                return JobResponse(object_id=job_id)
            except Exception as e:
                GlobalLogger.error(f"Failed to spawn local execution: {str(e)}, traceback: {traceback.format_exc()}")
                raise
        else:
            # Remote execution via Modal
            GlobalLogger.info(f"Spawning remote execution of {self.app_name}.{self.function_name}")
            modal_function = modal.Function.from_name(self.app_name, self.function_name)
            call = modal_function.spawn(request)
            GlobalLogger.info(f"Created remote job with ID: {call.object_id}")
            # Return the Modal job ID
            return JobResponse(object_id=call.object_id)

# Function to get local execution results
def get_local_execution_result(job_id: str) -> Dict[str, Any]:
    """
    Get results of a local execution by job ID.
    
    Args:
        job_id: Local execution job ID
        
    Returns:
        Dictionary with status and result/error details
    """
    if job_id in _local_execution_results:
        return _local_execution_results[job_id]
    return {"status": "not_found", "message": "Job not found"}


def cancel_local_execution_job(job_id: str) -> bool:
    """
    Cancel a local execution job by job ID.
    
    Args:
        job_id: Local execution job ID
        
    Returns:
        Boolean with success/error status
    """
    if job_id in _local_execution_results and _local_execution_results[job_id]["status"] != "processing":
        return True

    if job_id in _local_execution_tasks:
        task = _local_execution_tasks[job_id]
        if not task.done():
            task.cancel()
            _local_execution_results[job_id] = {
                "status": "cancelled",
                "message": "Job was cancelled"
            }
        return True
    # job not found
    return False
