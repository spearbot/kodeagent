class AgentError(Exception):
    def __init__(self, message: str, retryable: bool = False, context: dict | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.context = context or {}


class PlanningError(AgentError):
    pass


class ExecutionError(AgentError):
    pass


class ValidationError(AgentError):
    def __init__(self, message: str, schema_errors: list[str]):
        super().__init__(message, retryable=False)
        self.schema_errors = schema_errors


class SafetyError(AgentError):
    def __init__(self, message: str, blocked_action: str):
        super().__init__(message, retryable=False)
        self.blocked_action = blocked_action


class ContextOverflowError(AgentError):
    pass


class InterruptError(AgentError):
    def __init__(self):
        super().__init__("Execution interrupted by user", retryable=False)
