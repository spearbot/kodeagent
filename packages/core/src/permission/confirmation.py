import asyncio
from rich.prompt import Confirm
from ..config.config import config
from ..models.models import ToolOutput


class SafetyLayer:
    def requires_confirmation(self, tool_name: str, output: ToolOutput) -> bool:
        return (
            tool_name in config.safety.require_confirmation_for or
            (output.preview and len(output.preview) > 500)
        )

    async def confirm(self, preview: str | None) -> bool:
        if not preview:
            return True

        print(f"\nPreview changes:\n{'─' * 60}")
        print(preview[:2000])
        if len(preview) > 2000:
            print(f"\n... ({len(preview) - 2000} more characters)")
        print(f"{'─' * 60}\n")

        return await asyncio.to_thread(
            Confirm.ask,
            "Apply these changes?",
            default=False
        )
