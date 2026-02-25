from enum import StrEnum


class HTTPMethod(StrEnum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"


class ContentType(StrEnum):
    FORM_URLENCODED = "application/x-www-form-urlencoded"
