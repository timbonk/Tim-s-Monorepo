from typing import Optional


def is_subset(sub: dict, sup: dict) -> bool:
    """Return True if every key/value in *sub* exists in *sup* (recursively)."""
    for key, sub_val in sub.items():
        if key not in sup:
            return False
        sup_val = sup[key]
        if isinstance(sub_val, dict) and isinstance(sup_val, dict):
            if not is_subset(sub_val, sup_val):
                return False
        else:
            if sub_val != sup_val:
                return False
    return True


def validate_phone_number(phone_number: str) -> Optional[str]:
    """
    Validates and cleans a phone number or SIP URI.
    Returns the cleaned phone number if valid, None otherwise.
    
    - SIP URIs (sip:...) pass through unchanged
    - Phone numbers must be E.164 format (+ followed by 8-15 digits)
    """
    if not phone_number:
        return None
        
    # Allow SIP URIs to pass through without phone number validation
    if phone_number.startswith("sip:"):
        return phone_number

    # Clean the phone number - keep only digits and +
    cleaned = "".join(c for c in phone_number if c in "0123456789+")
    
    if not cleaned.startswith("+"):
        return None

    # Get digits after the + prefix
    digits = cleaned[1:]
    
    if not digits.isdigit():
        return None

    if len(digits) < 8 or len(digits) > 15:
        return None

    return f"+{digits}"
