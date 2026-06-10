import time
import json
from typing import Callable
from ollama import AsyncClient
from ..config.config import config
from ..models.models import PlanStep, ExecutionResult, ToolOutput
from ..exceptions.exceptions import ExecutionError, ValidationError
from ..tool.registry import registry
from ..util.parsing import strict_json_parse
from ..util.streaming import stream_model_response


class Executor:
    def __init__(self, model_client: AsyncClient | None = None):
        self.client = model_client or AsyncClient(host=config.model.executor_base_url)

    async def execute_step(
        self,
        step: PlanStep,
        context: str,
        on_token: Callable[[str], None] | None = None
    ) -> ExecutionResult:
        start_time = time.time()

        tool = registry.get(step.tool_name)
        prompt = f"""
        Execute this step: {step.description}
        Success criteria: {step.success_criteria}

        Available tool schema:
        {tool.get_schema_snippet()}

        Context:
        {context}

        Respond with valid JSON matching the tool's input schema.
        """

        try:
            full_response = ""
            async for chunk in stream_model_response(
                self.client,
                config.model.executor_model,
                prompt,
                on_token=on_token
            ):
                full_response += chunk

            parsed = strict_json_parse(full_response)
            validated_input = tool.validate_input(parsed)

            output: ToolOutput = tool.execute(validated_input)

            duration_ms = (time.time() - start_time) * 1000

            return ExecutionResult(
                step_id=step.id,
                success=output.success,
                output=output,
                tokens_used=len(full_response) // 4,
                duration_ms=duration_ms,
                error_context=output.error if not output.success else None
            )

        except ValidationError as e:
            return ExecutionResult(
                step_id=step.id,
                success=False,
                output=ToolOutput(success=False, error=str(e)),
                tokens_used=0,
                duration_ms=(time.time() - start_time) * 1000,
                error_context=f"validation_failed:{e.schema_errors}"
            )
        except (TimeoutError, ConnectionError) as e:
            raise ExecutionError(
                f"Execution failed: {e}",
                retryable=True,
                context={"step_id": step.id, "tool": step.tool_name}
            )
        except json.JSONDecodeError as e:
            raise ExecutionError(
                f"Failed to parse model output: {e}",
                retryable=True,
                context={"step_id": step.id, "tool": step.tool_name}
            )
