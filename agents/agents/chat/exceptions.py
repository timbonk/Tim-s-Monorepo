"""
Custom exceptions for chat agent control flow signaling successful state transitions.
"""



class TransferSuccess(Exception):
    """
    Signals successful transfer to another agent. Raised after transfer_to_agent
    tool call succeeds, triggering cleanup and handoff in the chat loop.
    """
    def __init__(self, reason: str | None = None):
        super().__init__(reason)
        self.reason = reason

class EndTicketSuccess(Exception):
    """
    Signals successful conversation end. Raised after end_conversation tool call
    succeeds, triggering cleanup and metrics logging in the chat loop.
    """
