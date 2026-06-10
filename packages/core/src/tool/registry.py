from typing import Type
from ..models.models import ToolInput, ToolOutput
from ..tool.base import Tool
from ..exceptions.exceptions import ValidationError


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        if name not in self._tools:
            available = ", ".join(self._tools.keys())
            raise ValidationError(
                f"Unknown tool: '{name}'. Available: {available}",
                schema_errors=[f"tool_not_found:{name}"]
            )
        return self._tools[name]

    def list_available(self) -> list[str]:
        return list(self._tools.keys())

    def get_schema_context(self, tool_names: list[str] | None = None) -> str:
        tools = [self._tools[name] for name in (tool_names or self._tools.keys())]
        return "\n\n".join(tool.get_schema_snippet() for tool in tools)

    def validate_and_parse(self, tool_name: str, raw_input: dict) -> ToolInput:
        tool = self.get(tool_name)
        return tool.validate_input(raw_input)


registry = ToolRegistry()


def register_default_tools() -> None:
    from ..tool.file_ops import ListFilesTool, ReadFileTool, EditFileTool
    from ..tool.shell import RunCommandTool
    from ..tool.search import CodeSearchTool

    registry.register(ListFilesTool())
    registry.register(ReadFileTool())
    registry.register(EditFileTool())
    registry.register(RunCommandTool())
    registry.register(CodeSearchTool())
