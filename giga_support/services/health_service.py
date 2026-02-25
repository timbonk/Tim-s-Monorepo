import requests
import json
from datetime import datetime
import os
from dotenv import load_dotenv
from logger import Backend
from typing import Optional, List, Dict, Any
from shared.utils.vault import get_secret

# Load environment variables
load_dotenv(override=True)

# Configuration
API_TOKEN = get_secret('BETTERSTACK_UPTIME_API_KEY')
if not API_TOKEN:
    raise ValueError("BETTERSTACK_UPTIME_API_KEY secret is not set")

BASE_URL = os.getenv("BETTERSTACK_BASE_URL", "https://uptime.betterstack.com/api/v2")
HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json"
}

def get_monitors(filter_name: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Get all monitors and their health status
    Args:
        filter_name: Optional name to filter monitors by
    Returns:
        List of monitor data
    """
    try:
        response = requests.get(f"{BASE_URL}/monitors", headers=HEADERS)
        response.raise_for_status()
        data = response.json()
        
        if not data or "data" not in data:
            return []
            
        monitors = data["data"]
        
        # Filter by name if provided
        if filter_name:
            monitors = [
                monitor for monitor in monitors 
                if filter_name.lower() in monitor["attributes"]["pronounceable_name"].lower()
            ]
            
        return monitors
    except requests.exceptions.RequestException as e:
        Backend.error(f"Error fetching monitors: {str(e)}")
        return []

def get_monitor_health(monitor_id: str) -> Optional[Dict[str, Any]]:
    """
    Get the health status of a specific monitor
    """
    try:
        response = requests.get(f"{BASE_URL}/monitors/{monitor_id}", headers=HEADERS)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        Backend.error(f"Error fetching monitor {monitor_id}: {str(e)}")
        return None

def get_monitor_health_in_range(
    monitor_id: str,
    start_time_ms: int,
    end_time_ms: int
) -> Optional[Dict[str, Any]]:
    """
    Get the health status of a specific monitor within a time range
    
    Args:
        monitor_id: The ID of the monitor
        start_time_ms: Start time in epoch milliseconds
        end_time_ms: End time in epoch milliseconds
        
    Returns:
        Dictionary containing health data for the time range
    """
    try:
        # Convert epoch milliseconds to YYYY-MM-DD format
        start_time = datetime.fromtimestamp(start_time_ms / 1000).strftime("%Y-%m-%d")
        end_time = datetime.fromtimestamp(end_time_ms / 1000).strftime("%Y-%m-%d")
        
        url = f"{BASE_URL}/monitors/{monitor_id}/incidents"
        params = {
            "from": start_time,
            "to": end_time
        }
        
        response = requests.get(url, headers=HEADERS, params=params)
        
        # Handle 404 specifically - this means no incidents in the time range
        if response.status_code == 404:
            return {"data": []}
            
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        # Log the error but don't raise it
        Backend.warning(f"Error fetching monitor {monitor_id} health in range: {str(e)}")
        return {"data": []}  # Return empty data instead of None

def calculate_uptime_percentage(monitor_data: Dict[str, Any], incidents_data: Dict[str, Any], start_time_ms: int, end_time_ms: int) -> float:
    """
    Calculate the actual uptime percentage based on monitor status and incidents
    
    Args:
        monitor_data: Monitor details from the API
        incidents_data: Incidents data from the API
        start_time_ms: Start time in epoch milliseconds
        end_time_ms: End time in epoch milliseconds
        
    Returns:
        float: Uptime percentage (0-100)
    """
    try:
        # If monitor is currently down, uptime is 100 (to discuss)
        if monitor_data["attributes"]["status"] not in ["up", "validating"]:
            return 0.0
            
        # If no incidents, uptime is 100%
        if not incidents_data.get("data"):
            print('returning 100')
            return 100.0
            
        # Calculate total downtime from incidents
        total_downtime = 0
        for incident in incidents_data["data"]:
            print(f'incident: {incident}')
            started_at = datetime.strptime(incident["attributes"]["started_at"], "%Y-%m-%dT%H:%M:%S.%fZ")
            ended_at = datetime.strptime(incident["attributes"]["ended_at"], "%Y-%m-%dT%H:%M:%S.%fZ") if incident["attributes"]["ended_at"] else datetime.now()
            
            # Convert to timestamps for comparison
            started_at_ms = int(started_at.timestamp() * 1000)
            ended_at_ms = int(ended_at.timestamp() * 1000)
            
            # Only count downtime within our time range
            if started_at_ms < end_time_ms and ended_at_ms > start_time_ms:
                # Calculate overlap with our time range
                overlap_start = max(started_at_ms, start_time_ms)
                overlap_end = min(ended_at_ms, end_time_ms)
                downtime = (overlap_end - overlap_start) / 1000  # Convert to seconds
                total_downtime += downtime
            
        # Calculate total time period in seconds
        time_period = max(1, (end_time_ms - start_time_ms) / 1000)  # ≥1 second
        
        # Calculate uptime percentage
        uptime_percentage = ((time_period - total_downtime) / time_period) * 100
        return max(0.0, min(100.0, uptime_percentage))
        
    except Exception as e:
        Backend.error(f"Error calculating uptime percentage: {str(e)}")
        return 0.0

def get_monitors_health_summary(
    start_time_ms: int,
    end_time_ms: int,
    filter_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get a summary of health status for all monitors (or filtered monitors) within a time range
    
    Args:
        start_time_ms: Start time in epoch milliseconds
        end_time_ms: End time in epoch milliseconds
        filter_name: Optional name to filter monitors by
        
    Returns:
        Dictionary containing health summary data
    """
    try:
        monitors = get_monitors(filter_name)
        summary = {
            "total_monitors": len(monitors),
            "healthy_monitors": 0,
            "unhealthy_monitors": 0,
            "monitor_details": []
        }

        
        for monitor in monitors:
            monitor_id = monitor["id"]
            print(f'monitor: {monitor}')
            health_data = get_monitor_health_in_range(monitor_id, start_time_ms, end_time_ms)
            
            # Get detailed monitor data
            monitor_detail = get_monitor_health(monitor_id)
            if not monitor_detail or "data" not in monitor_detail:
                continue
                
            # Calculate actual uptime percentage
            uptime_percentage = calculate_uptime_percentage(
                monitor_detail["data"], 
                health_data or {"data": []},
                start_time_ms,
                end_time_ms
            )
            
            monitor_info = {
                "id": monitor_id,
                "name": monitor["attributes"]["pronounceable_name"],
                "url": monitor["attributes"]["url"],
                "status": monitor["attributes"]["status"],
                "incidents_in_range": len(health_data.get("data", [])) if health_data else 0,
                "healthy": monitor["attributes"]["status"] in ["up", "validating"],
                "uptime_percentage": uptime_percentage
            }
            
            summary["monitor_details"].append(monitor_info)
            
            if monitor_info["healthy"]:
                summary["healthy_monitors"] += 1
            else:
                summary["unhealthy_monitors"] += 1
        
        return summary
    except Exception as e:
        Backend.error(f"Error getting monitors health summary: {str(e)}")
        return {
            "error": str(e),
            "total_monitors": 0,
            "healthy_monitors": 0,
            "unhealthy_monitors": 0,
            "monitor_details": []
        }

def check_app_health(app_monitor_id=None):
    """
    Check the health of your application
    If app_monitor_id is provided, check only that monitor
    Otherwise, check all monitors
    """
    try:
        if app_monitor_id:
            monitor_data = get_monitor_health(app_monitor_id)
            if monitor_data and "data" in monitor_data:
                return format_health_status(monitor_data["data"])
            return None
        
        # Get all monitors
        monitors_data = get_monitors()
        if not monitors_data or "data" not in monitors_data:
            return None
        
        # Format and return the health status of all monitors
        return [format_health_status(monitor) for monitor in monitors_data["data"]]
    except Exception as e:
        Backend.error(f"Error checking app health: {str(e)}")
        return None

def format_health_status(monitor):
    """
    Format the health status of a monitor
    """
    try:
        status = monitor["attributes"]["status"]
        url = monitor["attributes"]["url"]
        name = monitor["attributes"]["pronounceable_name"]
        last_checked = monitor["attributes"]["last_checked_at"]
        
        # Convert last_checked to a more readable format
        if last_checked:
            last_checked_dt = datetime.strptime(last_checked, "%Y-%m-%dT%H:%M:%S.%fZ")
            last_checked = last_checked_dt.strftime("%Y-%m-%d %H:%M:%S")
        
        return {
            "id": monitor["id"],
            "name": name,
            "url": url,
            "status": status,
            "healthy": status in ["up", "validating"],
            "last_checked": last_checked
        }
    except KeyError as e:
        Backend.error(f"Error formatting health status: Missing key {str(e)}")
        return None

def display_health_summary(health_data):
    """
    Display a summary of the health status
    """
    if not health_data:
        Backend.warning("No health data available")
        return
    
    if isinstance(health_data, list):
        Backend.info(f"Health status for {len(health_data)} monitors:")
        for monitor in health_data:
            status_emoji = "✅" if monitor["healthy"] else "❌"
            Backend.info(f"{status_emoji} {monitor['name']} ({monitor['url']}): {monitor['status']} (Last checked: {monitor['last_checked']})")
            
        # Overall health
        all_healthy = all(monitor["healthy"] for monitor in health_data)
        Backend.info(f"Overall system health: {'✅ Healthy' if all_healthy else '❌ Unhealthy'}")
    else:
        # Single monitor
        status_emoji = "✅" if health_data["healthy"] else "❌"
        Backend.info(f"{status_emoji} {health_data['name']} ({health_data['url']}): {health_data['status']} (Last checked: {health_data['last_checked']})")

def main():
    """
    Main function to check the health of your application
    """
    try:
        # Check all monitors
        health_data = check_app_health()
        display_health_summary(health_data)
        return health_data
    except Exception as e:
        Backend.error(f"Error in main health check: {str(e)}")
        return None

if __name__ == "__main__":
    main()