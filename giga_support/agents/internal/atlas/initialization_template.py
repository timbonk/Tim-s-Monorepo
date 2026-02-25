"""
Jinja2 template for Atlas agent initialization code.

This code runs at the start of each Atlas chat session to fetch all
necessary initialization data from giga_support in a single call.
"""

INITIALIZATION_CODE_TEMPLATE = """
import httpx

# Hardcoded values (baked into template at creation time - cannot be spoofed)
atlas_secret = '{{ atlas_secret }}'
policy_backend_url = '{{ policy_backend_url }}'

# Get initialization values
ticket_medium = initialization_values.get('ticket_medium', 'voice')
team_id = initialization_values.get('team_id')  # Optional team_id from frontend

# Call giga_support to get ALL initialization data in one request
try:
    response = httpx.post(
        f"{policy_backend_url}/agents/tools/atlas_init",
        json={'ticket_medium': ticket_medium},
        headers={'Authorization': f'Bearer {atlas_secret}'},
        timeout=30.0
    )
    response.raise_for_status()
    init_data = response.json()
    
    # Always preserve team_id from initialization_values (even if None)
    # This ensures it's available in the variable store for tools to use
    init_data['team_id'] = team_id
    
    # Return the initialization data directly
    # This will be merged into the variable store
    return init_data
    
except Exception as e:
    raise RuntimeError(f"Failed to initialize Atlas via giga_support: {e}")
"""

