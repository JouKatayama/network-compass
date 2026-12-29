from pydantic import ValidationError


def safe_detail(error: BaseException) -> str:
    """The message of a refused request, never with what was sent (NFR-SEC-18).

    A pydantic ValidationError repeats the input values in its text, so it is replaced by a fixed
    sentence. The other errors carry sentences written in the domain and are kept, cut short.
    """
    if isinstance(error, ValidationError):
        return "The request is not valid."
    return str(error)[:200]


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, safe_message: str) -> None:
        super().__init__(safe_message)
        self.status_code = status_code
        self.code = code
        self.safe_message = safe_message
