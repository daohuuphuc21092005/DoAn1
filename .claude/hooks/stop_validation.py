"""Stop: nhắc người dùng về phần chưa kiểm chứng của lượt vừa xong.

Chỉ cảnh báo bằng systemMessage, không bao giờ trả decision "block" hay additionalContext,
nên không thể tạo vòng lặp. Bằng chứng lấy từ transcript; không tự kết luận test đã đạt.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_common as hc  # noqa: E402

TAIL_BYTES = 4_000_000
CODE = (".py", ".ts", ".tsx", ".js", ".jsx", ".sql", ".sh", ".ps1")
CHECKS = {
    "test": re.compile(r"\b(?:pytest|unittest|vitest|jest|playwright)\b|\bnpm (?:run )?test\b"),
    "lint": re.compile(r"\b(?:ruff|eslint|mypy|pyright|tsc)\b"),
}


def read_turn(path) -> list:
    """Các bản ghi từ tin nhắn gần nhất của người dùng đến cuối transcript."""
    with open(path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        handle.seek(max(0, size - TAIL_BYTES))
        raw = handle.read().decode("utf-8", "replace")
    records = []
    for line in raw.splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or record.get("isSidechain"):
            continue
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if record.get("type") == "user" and not record.get("isMeta"):
            is_prompt = isinstance(content, str) or (isinstance(content, list) and not any(
                isinstance(b, dict) and b.get("type") == "tool_result" for b in content))
            if is_prompt:
                records = []
        if isinstance(content, list):
            records.append(content)
    return records


def analyse(records, root) -> dict:
    edited, failed, runs, order = [], set(), [], 0
    last_edit, todos = -1, None
    for content in records:
        for block in content:
            if not isinstance(block, dict):
                continue
            order += 1
            if block.get("type") == "tool_result" and block.get("is_error"):
                failed.add(block.get("tool_use_id"))
            if block.get("type") != "tool_use" or not isinstance(block.get("input"), dict):
                continue
            tool, data = block.get("name"), block["input"]
            if tool in ("Edit", "Write", "NotebookEdit"):
                path = hc.resolve(str(data.get("file_path") or data.get("notebook_path") or ""), root)
                if path is not None and hc.is_within(path, root):
                    edited.append((block.get("id"), os.path.relpath(path, root).replace("\\", "/")))
                    if path.suffix.lower() in CODE:
                        last_edit = order
            elif tool in ("Bash", "PowerShell"):
                for kind, pattern in CHECKS.items():
                    if pattern.search(str(data.get("command", ""))):
                        runs.append((kind, order, block.get("id")))
            elif tool == "TodoWrite" and isinstance(data.get("todos"), list):
                todos = data["todos"]
    files = list(dict.fromkeys(name for ident, name in edited if ident not in failed))
    state = {}
    for kind in CHECKS:
        after = [ident for k, position, ident in runs if k == kind and position > last_edit]
        state[kind] = "none" if not after else ("error" if after[-1] in failed else "ran")
    open_todos = sum(1 for t in todos or [] if isinstance(t, dict) and t.get("status") != "completed")
    return {"files": files, "state": state, "todos": open_todos}


def compose(result, data) -> str | None:
    files = result["files"]
    if not files:
        return None
    shown = ", ".join(files[:6]) + (f" và {len(files) - 6} file khác" if len(files) > 6 else "")
    lines = [f"Lượt này sửa {len(files)} file: {shown}."]
    code = [f for f in files if f.lower().endswith(CODE)]
    if code:
        text = {"none": "chưa thấy lệnh {} nào chạy sau lần sửa code cuối",
                "error": "lệnh {} cuối cùng báo lỗi",
                "ran": "lệnh {} đã chạy sau lần sửa cuối, hãy tự xem kết quả"}
        lines.append("; ".join(text[result["state"][k]].format(k) for k in CHECKS).capitalize() + ".")
        if not any(f.lower().endswith(".md") for f in files):
            lines.append("Code đổi nhưng chưa có tài liệu nào được sửa; kiểm tra API, schema, lệnh chạy.")
    if result["todos"]:
        lines.append(f"Còn {result['todos']} mục chưa xong trong danh sách việc.")
    running = [t for t in data.get("background_tasks") or []
               if isinstance(t, dict) and t.get("status") == "running"]
    if running:
        lines.append(f"Còn {len(running)} tác vụ nền đang chạy.")
    if code:
        lines.append("Đối chiếu .claude/rules/definition-of-done.md; ghi rõ lỗi có sẵn và kiểm tra chưa chạy.")
    return " ".join(lines)


def main() -> int:
    try:
        data = hc.read_input()
    except hc.InputError as exc:
        print(f"stop_validation: {exc}", file=sys.stderr)
        return 1
    if data.get("stop_hook_active"):
        return 0
    path = data.get("transcript_path")
    if not isinstance(path, str) or not os.path.isfile(path):
        return 0
    try:
        message = compose(analyse(read_turn(path), hc.project_root(data)), data)
    except Exception as exc:
        print(f"stop_validation: {type(exc).__name__}", file=sys.stderr)
        return 1
    if message:
        hc.emit({"systemMessage": message})
    return 0


if __name__ == "__main__":
    sys.exit(main())
