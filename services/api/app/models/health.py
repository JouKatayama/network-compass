from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessResponse(BaseModel):
    """Whether the API can reach its database. Says nothing about why not."""

    status: Literal["ok", "unavailable"]
