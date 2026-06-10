from pathlib import Path
from typing import Literal
from pydantic import Field, field_validator
import libcst as cst

from ..tool.base import Tool, ToolInput, ToolOutput
from ..config.config import config
from ..util.ast_edits import apply_structural_edit, generate_diff_preview


class ListFilesInput(ToolInput):
    directory: str = Field(..., description="Relative path from project root")
    pattern: str | None = Field(None, description="Glob pattern, e.g. '*.py'")

    @field_validator('directory')
    def validate_path(cls, v: str) -> str:
        path = Path(v)
        root = config.safety.project_root
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Path must be within project root: {v}")
        return v


class ListFilesTool(Tool[ListFilesInput, ToolOutput]):
    name = "list_files"
    description = "List files in a directory with optional glob filtering"
    input_schema = ListFilesInput
    output_schema = ToolOutput
    side_effects = False

    def execute(self, input: ListFilesInput) -> ToolOutput:
        try:
            target = config.safety.project_root / input.directory
            pattern = input.pattern or "*"
            files = [str(p.relative_to(config.safety.project_root))
                    for p in target.rglob(pattern) if p.is_file()]
            return ToolOutput(
                success=True,
                data={"files": files, "count": len(files)},
                preview=f"Found {len(files)} files matching '{pattern}'"
            )
        except Exception as e:
            return ToolOutput(success=False, error=str(e))


class ReadFileInput(ToolInput):
    path: str = Field(..., description="Relative path to file")
    max_lines: int | None = Field(None, description="Limit output to N lines")

    @field_validator('path')
    def validate_path(cls, v: str) -> str:
        path = Path(v)
        root = config.safety.project_root
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Path must be within project root: {v}")
        return v


class ReadFileTool(Tool[ReadFileInput, ToolOutput]):
    name = "read_file"
    description = "Read contents of a file with optional line limit"
    input_schema = ReadFileInput
    output_schema = ToolOutput
    side_effects = False

    def execute(self, input: ReadFileInput) -> ToolOutput:
        try:
            path = config.safety.project_root / input.path
            if not path.exists():
                return ToolOutput(success=False, error=f"File not found: {input.path}")

            with open(path, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            if input.max_lines and len(lines) > input.max_lines:
                content = "".join(lines[:input.max_lines])
                content += f"\n... ({len(lines) - input.max_lines} more lines)"
            else:
                content = "".join(lines)

            return ToolOutput(
                success=True,
                data={"content": content, "lines": len(lines)},
                preview=f"Read {len(lines)} lines from {input.path}"
            )
        except Exception as e:
            return ToolOutput(success=False, error=str(e))


class EditOperationInput(ToolInput):
    type: Literal["insert", "replace", "delete"]
    start_line: int = Field(..., ge=1, description="1-based start line")
    end_line: int | None = Field(None, ge=1, description="1-based end line (inclusive)")
    new_content: str | None = Field(None, description="Content to insert/replace")

    @field_validator('end_line')
    def validate_range(cls, end: int | None, info) -> int | None:
        start = info.data.get('start_line')
        if end is not None and start is not None and end < start:
            raise ValueError("end_line must be >= start_line")
        return end


class EditFileInput(ToolInput):
    path: str = Field(..., description="Relative path to Python file")
    edits: list[EditOperationInput] = Field(..., min_length=1)
    preview_only: bool = Field(False, description="Generate diff without applying")

    @field_validator('path')
    def validate_python_file(cls, v: str) -> str:
        if not v.endswith('.py'):
            raise ValueError("AST editing currently only supports .py files")
        path = Path(v)
        root = config.safety.project_root
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Path must be within project root: {v}")
        return v


class EditFileTool(Tool[EditFileInput, ToolOutput]):
    name = "edit_file"
    description = "Apply structural edits to a Python file using AST (safe, reviewable)"
    input_schema = EditFileInput
    output_schema = ToolOutput
    requires_confirmation = True
    side_effects = True

    def execute(self, input: EditFileInput) -> ToolOutput:
        try:
            path = config.safety.project_root / input.path

            with open(path, 'r', encoding='utf-8') as f:
                source = f.read()

            try:
                tree = cst.parse_module(source)
            except cst.ParserSyntaxError as e:
                return ToolOutput(
                    success=False,
                    error=f"Existing file has syntax error: {e}",
                    preview="Cannot edit file with syntax errors"
                )

            new_tree = tree
            for edit in input.edits:
                try:
                    new_tree = apply_structural_edit(new_tree, edit)
                except Exception as e:
                    return ToolOutput(success=False, error=f"Edit failed: {e}")

            new_source = new_tree.code
            diff = generate_diff_preview(source, new_source, str(path))

            if input.preview_only:
                return ToolOutput(
                    success=True,
                    data={"diff": diff},
                    preview=diff
                )

            with open(path, 'w', encoding='utf-8') as f:
                f.write(new_source)

            return ToolOutput(
                success=True,
                data={"diff": diff, "new_lines": len(new_source.splitlines())},
                preview=diff
            )

        except (IOError, OSError) as e:
            return ToolOutput(success=False, error=str(e))
        except Exception as e:
            return ToolOutput(success=False, error=str(e))
