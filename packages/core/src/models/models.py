from enum import Enum, auto
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, ConfigDict
from datetime import datetime
import uuid


class Priority(Enum):
    CRITICAL = auto()
    HIGH = auto()
    LOW = auto()


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ToolOutput(BaseModel):
    success: bool
    data: Any | None = None
    error: str | None = None
    preview: str | None = None

    @field_validator('error')
    def require_error_on_failure(cls, v, info):
        if info.data.get('success') is False and not v:
            raise ValueError("error field required when success=False")
        return v


class MemoryEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    content: str
    priority: Priority
    timestamp: float = Field(default_factory=datetime.now().timestamp)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_context_snippet(self) -> str:
        prefix = {Priority.CRITICAL: "!", Priority.HIGH: "@", Priority.LOW: "."}.get(
            self.priority, "."
        )
        return f"{prefix} [{self.tags[0] if self.tags else 'general'}] {self.content}"

    def estimate_tokens(self) -> int:
        return len(self.content) // 4 + 20


class PlanStep(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tool_name: str
    input: dict[str, Any]
    description: str
    success_criteria: str
    retry_policy: dict[str, Any] = Field(default_factory=lambda: {
        "max_retries": 3,
        "backoff_factor": 2,
        "retryable_errors": ["timeout", "rate_limit"]
    })
    depends_on: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    objective: str
    steps: list[PlanStep]
    success_criteria: str
    estimated_tokens: int | None = None


class ExecutionResult(BaseModel):
    step_id: str
    success: bool
    output: ToolOutput
    tokens_used: int
    duration_ms: float
    verification_passed: bool | None = None
    error_context: str | None = None


class MemorySummary(BaseModel):
    tag_group: str
    summary: str
    entry_count: int
    time_range: tuple[float, float]

    def to_context_snippet(self) -> str:
        return f"[{self.tag_group}] {self.summary} ({self.entry_count} events)"
