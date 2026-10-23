"""Error codes exchanged across the contract boundary."""


class ErrorCode:
    BAD_REQUEST = "BAD_REQUEST"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    ILLEGAL_MOVE = "ILLEGAL_MOVE"
    VERSION_MISMATCH = "VERSION_MISMATCH"
    INTERNAL = "INTERNAL"

    @classmethod
    def all(cls):
        return [cls.BAD_REQUEST, cls.SESSION_NOT_FOUND, cls.ILLEGAL_MOVE, cls.VERSION_MISMATCH, cls.INTERNAL]


class ContractError(Exception):
    """A failure that travels across the contract boundary as {code, message}."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message

    def to_dict(self):
        return {"error": {"code": self.code, "message": self.message}}
