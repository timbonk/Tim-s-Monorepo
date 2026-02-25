from enum import StrEnum

class AuthRole(StrEnum):
    MEMBER = "Member"
    ADMIN = "Admin"
    OWNER = "Owner"
    INTERNAL_OWNER = "Internal Owner"