class PromptBuilder:
    def build_planning_prompt(self, user_request: str, context: str) -> str:
        return f"""You are a senior software engineer. Create a step-by-step plan.

User Request: {user_request}

Context:
{context}

Respond with a JSON object:
{{
  "objective": "string",
  "success_criteria": "string",
  "estimated_tokens": int,
  "steps": [
    {{
      "tool_name": "string",
      "input": {{}},
      "description": "string",
      "success_criteria": "string"
    }}
  ]
}}"""
