import json
import re
from traceback import format_exc

import bleach
from django.http import JsonResponse
from logger import Backend


class XSSProtectionMiddleware:
    """Middleware to reject requests containing potential XSS input."""

    DANGEROUS_PATTERNS = [
        # Protocol handlers - these are commonly used in XSS attacks
        r'javascript:',
        r'vbscript:',
        
        # Script-related - specific function calls that are dangerous
        r'eval\(',
        
        # HTML tags that are commonly used in attacks
        r'<(?!-)[^>]*script',  # Script tags but not <- arrows
        r'</script',
        
        # DOM manipulation - common attack vectors
        r'document\.',
        r'window\.',
        
        # Event handlers - specific dangerous patterns
        r'on(?:click|focus|blur|error|load|unload|change|submit|mouse\w+)[\s\'"]*=',
        
        # Common attack vectors - only the most dangerous ones
        r'<input',
    ]

    SUSPICIOUS_CHAR_COMBINATIONS = [
        '<input',
        'eval('
    ]

    EXEMPT_PATHS = [
        "/external/send_email/",
        "/agents/update",
        "/analytics/talk_to_stats",
        "/agents/update_policy",
        "/agents/update_test_case",
        "/agents/update_test_results",
        "/agents/run_code_block",
        "/agents/create_test_case",
        "/actions/test",
        "/actions/template_create",
        "/actions/template_update",
        # Diff commit message generator
        "/agents/generate_commit_message",
        # Allow generation of test cases which may include code snippets 
        "/agents/generate_test_cases",
        # Shared code endpoints
        "/agents/shared_code/create_version",
        "/agents/shared_code/update_version",
        "/agents/shared_code/publish_version",
        # Shared policy endpoints carry rich text blocks
        "/agents/shared_policies/create",
        "/agents/shared_policies/update",
        "/agents/shared_policies/version/computed",
        "/agents/shared_policies/version/edit",
        # New Insight V2 endpoints that may carry rich text payloads
        "/analytics/insights/submit",
        "/analytics/insights/run",
        # Voice tickets endpoint - conversation IDs may contain random strings
        "/analytics/get_voice_tickets",
        "/analytics/get_voice_ticket_history",
        "/analytics/get_voice_recording_presigned_url",
        "/analytics/translate_text",
        # Allow rich text (HTML-markdown) in chat messages (legacy endpoint removed)
        # Tools API write endpoints - handle code/schema content
        "/agents/tools/str_replace",
        "/agents/tools/update_code",
        "/agents/tools/update_schema",
        # Atlas Elasticsearch proxy - JSON queries may contain special chars
        "/agents/tools/query_elastic",
        "/agents/tools/atlas_init",
        "/agents/tools/dry_run_custom_fields",
        # Custom fields endpoints - receive transcripts, feedback, and user-generated content
        "/custom_fields/feedback/calibration_context",
        "/custom_fields/feedback/submit",
        "/custom_fields/create",
        "/custom_fields/update",
        # Git sync import - service-to-service endpoint that imports code/policy content from git repos
        "/agents/import_team_data",
        # KB document updates contain free-form user content and are sanitized on render.
        "/knowledge_base/documents/update",
        # QA ticket create/update - call notes and review comments contain free-form conversation text
        "/qa/create",
        "/qa/update",
    ]

    def __init__(self, get_response):
        self.get_response = get_response
        self.xss_pattern = re.compile('|'.join(self.DANGEROUS_PATTERNS), re.IGNORECASE | re.DOTALL)

    def contains_suspicious_combinations(self, text):
        # Skip checking if this looks like a sequence diagram
        if any(arrow in text for arrow in ['->', '-->', '->>', '-->>']): 
            return False
        
        for combo in self.SUSPICIOUS_CHAR_COMBINATIONS:
            if combo.lower() in text.lower():
                return True
        return False

    def normalize_string(self, s):
        """Aggressively normalize string for consistent checking."""
        # Convert to lowercase
        s = s.lower()
        # Remove all whitespace
        s = re.sub(r'\s+', '', s)
        # Normalize quotes
        s = s.replace('"', "'")
        # Handle unicode escapes
        s = s.encode('unicode_escape').decode()
        return s

    def contains_xss(self, data):
        """Recursively check if input contains potentially unsafe content."""
        if isinstance(data, str):
            normalized = self.normalize_string(data)

            # First check if this is a sequence diagram
            if any(arrow in normalized for arrow in ['->', '-->', '->>', '-->>']):
                return False

            # Check for suspicious combinations first
            if self.contains_suspicious_combinations(normalized):
                return True
            
            # Check each pattern individually to identify which one matches
            for pattern in self.DANGEROUS_PATTERNS:
                if re.search(pattern, normalized, re.IGNORECASE | re.DOTALL):
                    return True
                
            # Use bleach as final check
            cleaned = bleach.clean(normalized)
            if cleaned != normalized:
                return True
                
            return False
            
        if isinstance(data, list):
            return any(self.contains_xss(item) for item in data)
        if isinstance(data, dict):
            return any(self.contains_xss(value) for value in data.values())
        return False

    def __call__(self, request):
        if request.path in self.EXEMPT_PATHS:
            return self.get_response(request)

        if request.method in ['POST', 'PUT', 'PATCH'] and request.content_type == 'application/json':
            try:
                if not request.body:
                    return self.get_response(request)
                    
                body = json.loads(request.body.decode('utf-8'))
                if self.contains_xss(body):
                    Backend.error(f"XSS detected, request blocked. Body which triggered XSS: {body}")
                    return JsonResponse({
                        "error": "XSS detected, request blocked.",
                        "details": "Potentially malicious content detected in request"
                    }, status=400)
            except json.JSONDecodeError:
                return JsonResponse({"error": "Invalid JSON format."}, status=400)
            except Exception as e:
                Backend.error(f"Error in XSSProtectionMiddleware: {str(e)} \n {format_exc()}")
                raise

        return self.get_response(request)
