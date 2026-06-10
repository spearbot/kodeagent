from ..tool.base import Tool, ToolInput, ToolOutput


class CodeSearchInput(ToolInput):
    pattern: str
    path: str | None = None
    include: str | None = None


class CodeSearchTool(Tool[CodeSearchInput, ToolOutput]):
    name = "code_search"
    description = "Search codebase with regex patterns"
    input_schema = CodeSearchInput
    output_schema = ToolOutput
    side_effects = False

    def execute(self, input: CodeSearchInput) -> ToolOutput:
        return ToolOutput(
            success=False,
            error="Code search not yet implemented"
        )
