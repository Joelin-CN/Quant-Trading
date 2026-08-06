"""Parameter schemas."""

from typing import Any

from pydantic import BaseModel


class ParamsResponse(BaseModel):
    version: int
    groups: dict[str, dict[str, Any]]


class ParamsUpdate(BaseModel):
    version: int | None = None
    groups: dict[str, dict[str, Any]]

