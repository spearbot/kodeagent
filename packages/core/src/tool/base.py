from abc import ABC, abstractmethod
from typing import Type, Generic, TypeVar
from ..models.models import ToolInput, ToolOutput
from ..exceptions.exceptions import ValidationError


I = TypeVar('I', bound=ToolInput)
O = TypeVar('O', bound=ToolOutput)


class Tool(ABC, Generic[I, O]):
    name: str
    description: str
    input_schema: Type[I]
    output_schema: Type[O]
    timeout_seconds: int = 30
    requires_confirmation: bool = False
    side_effects: bool = True

    @abstractmethod
    def execute(self, input: I) -> O:
        pass

    def get_schema_snippet(self) -> str:
        schema = self.input_schema.model_json_schema()
        props = schema.get('properties', {})
        required = schema.get('required', [])
        fields = []
        for field_name, field_def in props.items():
            req_marker = "*" if field_name in required else " "
            field_type = field_def.get('type', 'any')
            desc = field_def.get('description', '')
            fields.append(f"{req_marker} {field_name} ({field_type}): {desc}")
        return f"{self.name}:\n" + "\n".join(f"  {f}" for f in fields)

    def validate_input(self, raw_input: dict) -> I:
        try:
            return self.input_schema(**raw_input)
        except Exception as e:
            raise ValidationError(
                f"Invalid input for tool '{self.name}': {e}",
                schema_errors=[str(e)]
            )
