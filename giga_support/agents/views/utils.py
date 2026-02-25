def parse_validation_error(error):
    """
    Parse validation errors from DRF ValidationError objects into readable error messages.
    
    Args:
        error: The validation error object (usually a ValidationError from DRF)
        
    Returns:
        str: A formatted error message string
    """
    try:
        # If it has a detail attribute (DRF validation error)
        if hasattr(error, 'detail'):
            detail = error.detail
            
            # If detail is a dict with message and errors
            if isinstance(detail, dict):
                message = detail.get('message', '')
                errors = detail.get('errors', [])
                
                if errors:
                    # Extract specific error messages
                    error_messages = []
                    for err in errors:
                        if hasattr(err, 'string'):
                            error_messages.append(err.string)
                        else:
                            error_messages.append(str(err))
                    
                    if error_messages:
                        return f"{message}: {'; '.join(error_messages)}"
                
                return message or str(detail)
        
        # For other types of errors, return as is
        return str(error)
        
    except Exception as e:
        # Fallback to original error string if parsing fails
        return str(error) 