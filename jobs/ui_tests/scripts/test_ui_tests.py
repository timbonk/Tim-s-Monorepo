#!/usr/bin/env python3
"""
Simple script to trigger UI tests via the jobs service endpoint.
"""
import os
import sys

import requests

# Add parent directory to path to import vault
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../..'))
from shared.utils.vault import get_secret


def run_ui_tests():
    """Send a request to jobs service to run UI tests."""
    
    # Get the jobs URL and API token
    jobs_url = get_secret("JOBS_URL")
    jobs_token = get_secret("JOBS_API_TOKEN")
    
    # Set up headers
    headers = {
        "Authorization": f"Bearer {jobs_token}",
        "Content-Type": "application/json"
    }
    
    # Prepare the request payload
    # Example test payload - modify as needed
    payload = {
        "tests": [
            {
                "name": "example_test",
                "instructions": "go to tickets table and make sure it exists"
            }
        ],
        "batch_size": 10
    }
    
    # Make the request
    endpoint = f"{jobs_url}/ui_tests/run"
    
    print(f"Sending request to: {endpoint}")
    print(f"Payload: {payload}")
    
    try:
        response = requests.post(endpoint, headers=headers, json=payload)
        response.raise_for_status()
        
        result = response.json()
        print("\n✅ Success!")
        print(f"Suite ID: {result.get('suite_id')}")
        print(f"Modal Function ID: {result.get('modal_function_id')}")
        print(f"Message: {result.get('message')}")
        
        return result
        
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response status: {e.response.status_code}")
            print(f"Response body: {e.response.text}")
        raise


if __name__ == "__main__":
    run_ui_tests()

