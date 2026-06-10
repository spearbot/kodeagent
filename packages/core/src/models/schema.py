import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class AgentSession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: float = Field(default_factory=datetime.now().timestamp)
    request: str
    plan_id: str | None = None
    status: str = "pending"
    result: str | None = None
