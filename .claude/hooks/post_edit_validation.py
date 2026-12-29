"""PostToolUse (Edit, Write, NotebookEdit): kiểm tra riêng file vừa sửa.

Không sửa, không format, không chạy test. Thiếu công cụ tùy chọn thì bỏ qua bước đó.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_common as hc  # noqa: E402

MAX_BYTES = 2_000_000
TOOL_TIMEOUT = 15
EXTERNAL_LLM = re.compile(
    r"^\s*(?:from|import)\s+(?:anthropic|cohere|mistralai|google\.genai|google\.generativeai)\b"
    r"|^\s*from\s+google\s+import\s+genai\b"
    r"|['\"]@(?:anthropic-ai/|google/gen)"
    r"|api\.openai\.com|api\.anthropic\.com|generativelanguage\.googleapis\.com", re.M)


def run_tool(args, cwd):
    """(mã thoát, output) hoặc None nếu không chạy được hay quá giờ."""
    try:
        done = subprocess.run(args, cwd=str(cwd), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=TOOL_TIMEOUT)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return done.returncode, (done.stdout + b"\n" + done.stderr).decode("utf-8", "replace").strip()


def find_tool(name):
    folder = Path(sys.executable).parent
    for base in (folder, folder / "Scripts"):
        for suffix in (".exe", ""):
            if (base / (name + suffix)).is_file():
                return str(base / (name + suffix))
    return shutil.which(name)


def nearest(path, root, names):
    folder = path.parent
    while hc.is_within(folder, root):
        for name in names:
            if (folder / name).is_file():
                return folder / name
        if folder == folder.parent:
            break
        folder = folder.parent
    return None


def configured(path, root, tool, own_files):
    if nearest(path, root, own_files):
        return True
    pyproject = nearest(path, root, ["pyproject.toml"])
    if pyproject is None:
        return False
    try:
        return f"[tool.{tool}" in pyproject.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False


def check_python(path, text, root, errors, notes):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ast.parse(text, filename=path.name)
    except (SyntaxError, ValueError) as exc:
        errors.append(f"Lỗi cú pháp Python dòng {getattr(exc, 'lineno', '?')}: "
                      f"{getattr(exc, 'msg', exc)}")
        return
    if configured(path, root, "ruff", ["ruff.toml", ".ruff.toml"]):
        tool = find_tool("ruff")
        done = run_tool([tool, "check", "--no-fix", "--no-cache", "--output-format=concise",
                         str(path)], root) if tool else None
        if done is None:
            notes.append("ruff đã cấu hình nhưng chưa chạy được.")
        elif done[0]:
            errors.append("ruff: " + done[1][:1500])
    if configured(path, root, "mypy", ["mypy.ini", ".mypy.ini"]):
        tool = find_tool("mypy")
        done = run_tool([tool, "--no-error-summary", "--follow-imports=silent", str(path)],
                        root) if tool else None
        if done is None:
            notes.append("mypy đã cấu hình nhưng chưa chạy được hoặc quá giờ.")
        elif done[0]:
            errors.append("mypy: " + done[1][:1500])


def check_script(path, root, errors, notes):
    config = nearest(path, root, ["eslint.config.js", "eslint.config.mjs", "eslint.config.ts",
                                  ".eslintrc.json", ".eslintrc.cjs", ".eslintrc.js"])
    if config is None:
        return
    name = "eslint.cmd" if os.name == "nt" else "eslint"
    tool = config.parent / "node_modules" / ".bin" / name
    done = run_tool([str(tool), "--no-fix", str(path)], config.parent) if tool.is_file() else None
    if done is None:
        notes.append("ESLint đã cấu hình nhưng chưa chạy được.")
    elif done[0]:
        errors.append("eslint: " + done[1][:1500])


def yaml_error(text):
    """Chuỗi lỗi, "" nếu hợp lệ, None nếu không có PyYAML."""
    try:
        import yaml
    except ImportError:
        return None

    class Loader(yaml.SafeLoader):  # thẻ riêng như !reference vẫn hợp lệ về cú pháp
        pass
    Loader.add_multi_constructor("!", lambda loader, suffix, node: None)
    try:
        for _ in yaml.load_all(text, Loader=Loader):
            pass
        return ""
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" dòng {mark.line + 1}" if mark else ""
        return f"Lỗi YAML{where}: {getattr(exc, 'problem', None) or type(exc).__name__}"


def validate(path: Path, root: Path):
    errors, notes = [], []
    if path.stat().st_size > MAX_BYTES:
        return errors, ["File lớn, bỏ qua kiểm tra cú pháp."]
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        if path.suffix.lower() in (".py", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".md",
                                   ".ts", ".tsx", ".js", ".jsx", ".css", ".html", ".sql"):
            errors.append("File không phải UTF-8.")
        return errors, notes
    suffix = path.suffix.lower()
    if re.search(r"^<{7} .*?^={7}\r?$.*?^>{7} ", text, re.S | re.M):
        errors.append("Còn dấu xung đột merge (<<<<<<<, >>>>>>>).")
    if suffix in (".py", ".js", ".jsx", ".ts", ".tsx") and EXTERNAL_LLM.search(text) \
            and not hc.is_within(path, root / ".claude"):
        notes.append("Code nhắc tới API LLM bên ngoài. Dự án đã chốt chạy LLM cục bộ (NFR-08).")
    if suffix == ".py":
        check_python(path, text, root, errors, notes)
    elif suffix in (".json", ".ipynb"):
        jsonc = path.name.startswith(("tsconfig", "jsconfig")) or path.parent.name == ".vscode"
        if not jsonc:
            try:
                json.loads(text)
            except ValueError as exc:
                errors.append(f"JSON không hợp lệ: {exc}")
    elif suffix == ".jsonl":
        for number, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    json.loads(line)
                except ValueError as exc:
                    errors.append(f"JSONL dòng {number} không hợp lệ: {getattr(exc, 'msg', exc)}")
                    break
    elif suffix in (".yaml", ".yml"):
        problem = yaml_error(text)
        if problem is None:
            notes.append("Chưa kiểm tra YAML: môi trường không có PyYAML.")
        elif problem:
            errors.append(problem)
    elif suffix == ".toml":
        try:
            import tomllib
        except ImportError:
            try:
                import tomli as tomllib
            except ImportError:
                tomllib = None
        if tomllib is None:
            notes.append("Chưa kiểm tra TOML: cần Python 3.11 hoặc tomli.")
        else:
            try:
                tomllib.loads(text)
            except ValueError as exc:
                errors.append(f"TOML không hợp lệ: {exc}")
    elif suffix == ".md" and hc.is_within(path, root / ".claude"):
        head = re.match(r"^---\r?\n(.*?)\r?\n---\s*(?:\n|$)", text, re.S)
        if head:
            problem = yaml_error(head.group(1))
            if problem:
                errors.append("Frontmatter: " + problem)
        elif text.startswith("---"):
            errors.append("Frontmatter mở bằng --- nhưng không có dòng --- đóng.")
        elif path.name == "SKILL.md" or path.parent.name == "agents":
            errors.append("Thiếu frontmatter (name, description).")
    elif suffix in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
        check_script(path, root, errors, notes)
    return errors, notes


def main() -> int:
    try:
        data = hc.read_input()
        tool_input = data.get("tool_input")
        name = isinstance(tool_input, dict) and (
            tool_input.get("file_path") or tool_input.get("notebook_path"))
        if not isinstance(name, str) or not name:
            raise hc.InputError("thiếu file_path")
    except hc.InputError as exc:
        print(f"post_edit_validation: {exc}", file=sys.stderr)
        return 1
    try:
        root = hc.project_root(data)
        path = hc.resolve(name, data.get("cwd") or root)
        if path is None or not path.is_file() or not hc.is_within(path, root):
            return 0
        if hc.is_secret(str(path)):
            return 0  # không đọc nội dung file chứa khóa
        errors, notes = validate(path, root)
    except Exception as exc:
        print(f"post_edit_validation: {type(exc).__name__}", file=sys.stderr)
        return 1
    where = os.path.relpath(path, root).replace("\\", "/")
    if errors:
        hc.emit({"decision": "block",
                 "reason": f"{where} có lỗi sau khi sửa: " + " | ".join(errors + notes)})
    elif notes:
        hc.emit({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                        "additionalContext": f"{where}: " + " ".join(notes)}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
