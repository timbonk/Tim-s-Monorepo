from enum import StrEnum


#this should be deprecated in the future
class EndChatReason(StrEnum):
    UNABLE_TO_CONVINCE = "unable_to_convince"
    CONVINCED = "convinced"
    OUT_OF_SOP = "out_of_sop"
    REFUND_PROCESSED = "refund_processed"
    REFUND_DENIED = "refund_denied"
    ERROR = "error"
