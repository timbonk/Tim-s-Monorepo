import resend
from rest_framework.decorators import api_view
from rest_framework.response import Response
from shared.utils.vault import get_secret
from logger import Backend
import traceback
from auth.utils import auth


@api_view(['POST'])
def send_email(request):
    """
    Send an email using Resend API.
    
    Expected payload:
    {
        "from_address": "Sender Name <sender@domain.com>",
        "to": ["recipient@domain.com"],
        "subject": "Email Subject",
        "html": "<html>Email content</html>"
    }
    
    Returns:
        Response with success status and message ID, or error details.
    """
    Backend.info("Processing email send request")
    
    try:
        # Verify authorization using API key
        headers = request.headers 
        auth_header = headers.get('Authorization')

        if not auth_header:
            Backend.error("Authorization header is required")
            return Response({"error": "Authorization header is required"}, status=401)
                    
        try:
            # Validate API key and get org info
            data = auth.validate_api_key(auth_header)
            org_id = data["org"]["org_id"]

            if not org_id:
                Backend.error("org_id is required")
                return Response({"error": "org_id is required"}, status=400)
            
            Backend.info(f"API key validation successful, org_id: {org_id}")

        except Exception as e:
            Backend.error(f"Failed to validate API key: {str(e)}")
            return Response({"error": "Invalid API key"}, status=401)
        
        data = request.data
        
        # Validate required fields
        required_fields = ['from_address', 'to', 'subject', 'html']
        for field in required_fields:
            if field not in data:
                Backend.warning(f"Missing required field: {field}")
                return Response({'error': f'Missing required field: {field}'}, status=400)
        
        # Validate email format for 'to' field
        if not isinstance(data['to'], list) or not data['to']:
            Backend.warning("Invalid 'to' field format - must be a non-empty list")
            return Response({'error': "'to' field must be a non-empty list of email addresses"}, status=400)
        
        # Validate 'from' field format
        from_email = data['from_address']
        if not isinstance(from_email, str) or not from_email:
            Backend.warning("Invalid 'from' field - must be a non-empty string")
            return Response({'error': "'from' field must be a non-empty string"}, status=400)
        
        # Set Resend API key
        resend_api_key = get_secret("RESEND_API_KEY")
        if not resend_api_key:
            Backend.error("RESEND_API_KEY secret is not configured")
            return Response({
                'success': False,
                'error': 'Email service is not properly configured. Please contact support.'
            }, status=500)
        
        resend.api_key = resend_api_key
        
        # Prepare parameters for Resend SDK
        params = {
            'from': data['from_address'],
            'to': data['to'],
            'subject': data['subject'],
            'html': data['html']
        }
                
        # Send email using Resend SDK
        try:
            email = resend.Emails.send(params)
            return Response({
                'success': True,
                'message': 'Email sent successfully',
                'message_id': email['id']
            }, status=200)
        except Exception as email_error:
            error_details = traceback.format_exc()

            Backend.error(f'Email sending failed: {str(email_error)}, error_details: {str(error_details)}')
            return Response({
                'success': False,
                'error': f'Email sending failed: {str(email_error)}, error_details: {str(error_details)}'
            }, status=500)
            
    except Exception as e:
        Backend.error(f"Error in send_email: {str(e)}")
        return Response({
            'success': False,
            'error': f'Internal server error: {str(e)}'
        }, status=500) 