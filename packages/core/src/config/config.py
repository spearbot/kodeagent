import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class ModelConfig:
    planner_model: str = "anthropic/claude-3-opus"
    executor_model: str = "qwen2.5-coder:7b"
    planner_base_url: str | None = None
    executor_base_url: str = "http://localhost:11434"
    planner_max_tokens: int = 4096
    executor_max_tokens: int = 2048
    temperature: float = 0.1


@dataclass
class AgentConfig:
    max_iterations: int = 20
    max_retries_per_step: int = 3
    context_window: int = 8192
    memory_compression_threshold: int = 6000
    enable_verification: bool = True
    enable_streaming: bool = True


@dataclass
class SafetyConfig:
    project_root: Path = field(default_factory=Path.cwd)
    allowed_directories: tuple[str, ...] = ("src", "tests", "docs")
    forbidden_commands: tuple[str, ...] = ("rm -rf", "sudo", "curl | bash")
    require_confirmation_for: tuple[str, ...] = ("delete_file", "write_file", "run_command")
    max_file_size_bytes: int = 10 * 1024 * 1024


@dataclass
class Config:
    model: ModelConfig = field(default_factory=ModelConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            model=ModelConfig(
                planner_model=os.getenv("PLANNER_MODEL", "anthropic/claude-3-opus"),
                executor_model=os.getenv("EXECUTOR_MODEL", "qwen2.5-coder:7b"),
                planner_base_url=os.getenv("PLANNER_BASE_URL"),
                executor_base_url=os.getenv("EXECUTOR_BASE_URL", "http://localhost:11434"),
                temperature=float(os.getenv("TEMPERATURE", "0.1")),
            ),
            agent=AgentConfig(
                max_iterations=int(os.getenv("MAX_ITERATIONS", "20")),
                max_retries_per_step=int(os.getenv("MAX_RETRIES", "3")),
            ),
            safety=SafetyConfig(
                project_root=Path(os.getenv("PROJECT_ROOT", str(Path.cwd()))),
            ),
        )


config = Config.from_env()
