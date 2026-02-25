
class ActionValidationError(Exception):
    pass

class ActionStatusError(ActionValidationError):
    pass

class ActionConfigError(ActionValidationError):
    pass