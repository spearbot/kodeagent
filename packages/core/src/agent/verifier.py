from ..models.models import PlanStep, ExecutionResult


class VerificationResult:
    def __init__(self, passed: bool, reason: str = ""):
        self.passed = passed
        self.reason = reason


class Verifier:
    def __init__(self, executor):
        self.executor = executor

    async def verify(self, step: PlanStep, result: ExecutionResult, context: str) -> VerificationResult:
        if not result.success:
            return VerificationResult(False, "Step execution failed")
        if result.output.error:
            return VerificationResult(False, result.output.error)
        return VerificationResult(True)
