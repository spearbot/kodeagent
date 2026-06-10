import json
import re
from ..exceptions.exceptions import ValidationError


def strict_json_parse(text: str) -> dict:
    json_match = re.search(r'```(?:json)?\s*({.*?})\s*```', text, re.DOTALL)
    if json_match:
        text = json_match.group(1)

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValidationError(
            f"Invalid JSON: {e.msg} at line {e.lineno}, col {e.colno}",
            schema_errors=[f"json_parse_error:{e.msg}"]
        )


def estimate_tokens(text: str) -> int:
    return len(text) // 4 + 10
