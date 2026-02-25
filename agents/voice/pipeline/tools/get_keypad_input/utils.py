from typing import Union, get_args, get_origin


def is_string_field(annotation) -> bool:
    """
    Return True if annotation is strictly a 'str', or an Optional[str],
    or a Union that somehow includes 'str' (and possibly None).
    """
    if annotation is str:
        return True

    # Handle Optional[str] which is Union[str, NoneType]
    origin = get_origin(annotation)  # e.g., Union for Optional[str]
    if origin is Union:
        args = get_args(annotation)
        # Check if str is in that union.
        # For Optional[str] -> args = (str, NoneType).
        if len(args) == 2 and str in args and type(None) in args:
            return True

    return False
