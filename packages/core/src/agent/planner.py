import json
from ollama import AsyncClient
from ..config.config import config
from ..models.models import Plan, PlanStep
from ..exceptions.exceptions import PlanningError
from ..agent.prompts.builder import PromptBuilder


class Planner:
    def __init__(self, model_client: AsyncClient | None = None):
        self.client = model_client or AsyncClient(host=config.model.planner_base_url)
        self.prompt_builder = PromptBuilder()

    async def generate_plan(self, user_request: str, context: str) -> Plan:
        prompt = self.prompt_builder.build_planning_prompt(user_request, context)

        try:
            response = await self.client.generate(
                model=config.model.planner_model,
                prompt=prompt,
                format="json",
                options={
                    "temperature": 0.1,
                    "num_predict": config.model.planner_max_tokens
                }
            )

            plan_data = json.loads(response['response'])
            return Plan.model_validate(plan_data)

        except json.JSONDecodeError as e:
            raise PlanningError(
                f"Failed to parse plan JSON: {e}",
                retryable=True,
                context={"prompt_length": len(prompt)}
            )
        except Exception as e:
            raise PlanningError(
                f"Failed to generate plan: {e}",
                retryable=True,
                context={"prompt_length": len(prompt)}
            )


async def generate_summary(contents: list[str]) -> str:
    """Generate concise summary of multiple memory entries."""
    client = AsyncClient(host=config.model.executor_base_url)
    prompt = f"""Summarize these related events in one sentence:
    {'; '.join(contents[:10])}

    Summary:"""

    try:
        response = await client.generate(
            model=config.model.executor_model,
            prompt=prompt,
            options={"temperature": 0.3, "num_predict": 100}
        )
        return response['response'].strip()
    except Exception:
        return "; ".join(contents[:3])
