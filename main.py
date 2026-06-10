#!/usr/bin/env python3
import asyncio
import sys
from pathlib import Path
import click

from packages.core.src.config.config import config
from packages.core.src.tool.registry import register_default_tools
from packages.core.src.agent.loop import AgentLoop
from packages.tui.src.cli import AgentCLI


@click.command()
@click.argument('request', nargs=-1, required=True)
@click.option('--project-root', type=click.Path(exists=True, file_okay=False),
              default=None, help="Project root directory")
@click.option('--verbose', '-v', is_flag=True, help="Enable verbose logging")
def main(request: tuple[str, ...], project_root: str | None, verbose: bool) -> None:
    if project_root:
        config.safety.project_root = Path(project_root).resolve()

    register_default_tools()

    cli = AgentCLI(verbose=verbose)
    agent = AgentLoop()

    user_request = " ".join(request)
    cli.show_welcome(user_request)

    try:
        asyncio.run(_run_agent(agent, user_request, cli))
    except KeyboardInterrupt:
        cli.show_interrupt()
        sys.exit(130)
    except Exception as e:
        cli.show_error(f"Fatal error: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


async def _run_agent(agent: AgentLoop, request: str, cli: AgentCLI) -> None:
    async for output in agent.run(request):
        cli.print(output)

    cli.show_goodbye()


if __name__ == "__main__":
    main()
