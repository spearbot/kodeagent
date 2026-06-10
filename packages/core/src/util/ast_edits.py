from difflib import unified_diff
import libcst as cst


def apply_structural_edit(tree: cst.Module, edit: object) -> cst.Module:
    if edit.type == "insert":
        lines = tree.code.splitlines(keepends=True)
        insert_idx = edit.start_line - 1
        new_lines = (edit.new_content or "").splitlines(keepends=True)
        lines[insert_idx:insert_idx] = new_lines
        new_source = "".join(lines)
        return cst.parse_module(new_source)

    elif edit.type == "replace":
        lines = tree.code.splitlines(keepends=True)
        start = edit.start_line - 1
        end = edit.end_line if edit.end_line else edit.start_line
        new_lines = (edit.new_content or "").splitlines(keepends=True)
        lines[start:end] = new_lines
        new_source = "".join(lines)
        return cst.parse_module(new_source)

    elif edit.type == "delete":
        lines = tree.code.splitlines(keepends=True)
        start = edit.start_line - 1
        end = edit.end_line if edit.end_line else edit.start_line
        del lines[start:end]
        new_source = "".join(lines)
        return cst.parse_module(new_source)

    return tree


def generate_diff_preview(original: str, modified: str, filepath: str) -> str:
    diff = unified_diff(
        original.splitlines(keepends=True),
        modified.splitlines(keepends=True),
        fromfile=f"a/{filepath}",
        tofile=f"b/{filepath}",
        lineterm=""
    )
    return "".join(diff)
