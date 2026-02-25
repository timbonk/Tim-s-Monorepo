import os
import uuid
from datetime import datetime
from typing import Optional

from shared.utils.vault import get_secret
from supabase import Client, create_client

from logger import GlobalLogger
from ui_tests.models import TestResult, TestResultState

os.environ["SUPABASE_URL"] = get_secret("SUPABASE_URL")
os.environ["SUPABASE_KEY"] = get_secret("SUPABASE_KEY")

class TestStore:
    """Supabase-backed test store for UI test persistence"""
    
    def __init__(self):
        self.client: Optional[Client] = None
        self._initialize()
    
    def _initialize(self):
        """Initialize Supabase client"""
        try:
            url = os.getenv("SUPABASE_URL")
            key = os.getenv("SUPABASE_KEY")
            
            if not url or not key:
                GlobalLogger.warning("Supabase credentials not found. Results will not be persisted.")
                return
            
            self.client = create_client(url, key)
            GlobalLogger.info("Supabase client initialized successfully")
        except Exception as e:
            GlobalLogger.error(f"Failed to initialize Supabase client: {str(e)}")
            self.client = None
    
    async def create_suite(self, suite_id: str, test_names: list[str]) -> bool:
        """Create test result records for a new suite"""
        if not self.client:
            return False
        
        try:
            # Create test result records in RUNNING state
            test_results = [
                {
                    "id": str(uuid.uuid4()),
                    "suite_id": suite_id,
                    "test_name": test_name,
                    "state": TestResultState.RUNNING,
                    "message": "Test started",
                    "browser_base_sessionid": None,
                    "created_at": datetime.utcnow().isoformat(),
                    "updated_at": datetime.utcnow().isoformat(),
                }
                for test_name in test_names
            ]
            self.client.table("TestResults").insert(test_results).execute()
            
            GlobalLogger.info(f"Created suite {suite_id} with {len(test_names)} tests in Supabase")
            return True
        except Exception as e:
            GlobalLogger.error(f"Error creating suite in Supabase: {str(e)}")
            return False
    
    async def update_test_result(self, suite_id: str, test_result: TestResult) -> bool:
        """Update a test result in Supabase"""
        if not self.client:
            return False
        
        try:
            update_data = {
                "state": test_result.state,
                "message": test_result.message,
                "browser_base_sessionid": test_result.browser_base_sessionid,
                "updated_at": datetime.utcnow().isoformat(),
            }
            
            self.client.table("TestResults").update(update_data).match({
                "suite_id": suite_id,
                "test_name": test_result.test_name
            }).execute()
            
            GlobalLogger.info(f"Updated test {test_result.test_name} in suite {suite_id}")
            return True
        except Exception as e:
            GlobalLogger.error(f"Error updating test result in Supabase: {str(e)}")
            return False

# Global instance
test_store = TestStore()

