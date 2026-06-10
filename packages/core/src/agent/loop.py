import asyncio
import signal
from typing import AsyncGenerator
from ..config.config import config
from ..models.models import Plan, PlanStep, ExecutionResult
from ..exceptions.exceptions import InterruptError
from ..agent.planner import Planner
from ..agent.executor import Executor
from ..agent.verifier import Verifier
from ..memory.manager import MemoryManager
from ..permission.confirmation import SafetyLayer


class AgentLoop:
    def __init__(
        self,
        planner: Planner | None = None,
        executor: Executor | None = None,
        memory: MemoryManager | None = None,
        safety: SafetyLayer | None = None
    ):
        self.planner = planner or Planner()
        self.executor = executor or Executor()
        self.memory = memory or MemoryManager()
        self.safety = safety or SafetyLayer()
        self.verifier = Verifier(self.executor)

        self._interrupted = False
        self._setup_interrupt_handler()

    def _setup_interrupt_handler(self) -> None:
        def handler(signum, frame):
            self._interrupted = True

        signal.signal(signal.SIGINT, handler)

    async def run(self, user_request: str) -> AsyncGenerator[str, None]:
        iteration = 0

        context = self.memory.get_context(user_request)
        yield "Thinking..."

        try:
            plan = await self.planner.generate_plan(user_request, context)
            yield f"Plan: {plan.objective} ({len(plan.steps)} steps)"
        except Exception as e:
            yield f"Planning failed: {e}"
            return

        for step in plan.steps:
            if self._interrupted:
                raise InterruptError()

            if iteration >= config.agent.max_iterations:
                yield f"Max iterations ({config.agent.max_iterations}) reached"
                break

            iteration += 1
            yield f"Step {iteration}: {step.description}"

            result = await self.executor.execute_step(step, context)

            if result.success and self.safety.requires_confirmation(step.tool_name, result.output):
                if not await self.safety.confirm(result.output.preview):
                    yield "Changes cancelled by user"
                    continue

            if config.agent.enable_verification:
                verification = await self.verifier.verify(step, result, context)
                result.verification_passed = verification.passed

                if not verification.passed and result.output.success:
                    if self._should_retry(step, result):
                        result = await self._retry_step(step, context, result)

            self._update_memory(step, result)
            context = self.memory.get_context(user_request)

            yield f"{'OK' if result.success else 'FAIL'}: {result.output.preview or result.output.data}"

            if all(r.success and r.verification_passed for r in [result]):
                break

        if not self._interrupted:
            yield "Done."

    def _update_memory(self, step: PlanStep, result: ExecutionResult) -> None:
        from ..models.models import Priority

        self.memory.add(
            content=f"{step.tool_name}: {result.output.preview or result.output.data}",
            priority=Priority.HIGH if result.success else Priority.CRITICAL,
            tags=[f"tool:{step.tool_name}", f"step:{step.id}"]
        )

        if result.output.preview:
            self.memory.add(
                content=f"User-visible: {result.output.preview}",
                priority=Priority.CRITICAL,
                tags=["user_output"]
            )

    def _should_retry(self, step: PlanStep, result: ExecutionResult) -> bool:
        policy = step.retry_policy
        return (
            policy.get("max_retries", 0) > 0 and
            result.error_context and
            any(err in result.error_context for err in policy.get("retryable_errors", []))
        )

    async def _retry_step(self, step: PlanStep, context: str, last_result: ExecutionResult) -> ExecutionResult:
        retry_step = step.model_copy(update={
            "description": f"{step.description} [RETRY: {last_result.error_context}]"
        })
        return await self.executor.execute_step(retry_step, context)
