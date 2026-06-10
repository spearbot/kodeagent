from ..tool.base import Tool, ToolInput, ToolOutput


class ShellCommandInput(ToolInput):
    command: str
    timeout: int = 30
    workdir: str | None = None


class RunCommandTool(Tool[ShellCommandInput, ToolOutput]):
    name = "run_command"
    description = "Execute a shell command"
    input_schema = ShellCommandInput
    output_schema = ToolOutput
    requires_confirmation = True
    side_effects = True

    def execute(self, input: ShellCommandInput) -> ToolOutput:
        return ToolOutput(
            success=False,
            error="Shell command execution not yet implemented"
        )
