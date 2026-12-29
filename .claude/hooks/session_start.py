"""SessionStart: tóm tắt trạng thái repo cho Claude. Chỉ đọc, không tải nội dung tài liệu."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_common as hc  # noqa: E402

MAX_CHARS = 2500


def git_summary(root) -> list:
    branch = hc.run_git(["symbolic-ref", "--quiet", "--short", "HEAD"], root)
    status = hc.run_git(["status", "--porcelain"], root, timeout=8)
    if status is None:
        return ["Git: không đọc được trạng thái."]
    lines = status.splitlines()
    deleted = sum(1 for x in lines if x[:2] == " D")
    staged = sum(1 for x in lines if x[0] not in " ?")
    changed = [x[3:].strip('"') for x in lines if x[:2] != " D"]
    out = [f"Nhánh: {(branch or '').strip() or '(detached)'}. "
           f"Thay đổi chưa commit: {len(changed)}, đã stage: {staged}."]
    if changed:
        shown = ", ".join(changed[:8])
        out.append(f"Đang đổi: {shown}" + (f" và {len(changed) - 8} mục khác." if len(changed) > 8 else "."))
    if deleted > 50:
        out.append(f"{deleted} tệp phiên bản cũ đã xóa nhưng chưa commit: không git add -A, "
                   "không commit -a, không restore/stash/reset --hard cả cây.")
    return out


def plan_summary(root) -> list:
    for folder in ("doc", "docs"):
        plan = Path(root) / folder / "plan.md"
        try:
            text = plan.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        week, done, total, first = "", 0, 0, None
        for line in text.splitlines():
            if line.startswith("## "):
                week = line[3:].strip()
            box = re.match(r"^\s*- \[([ xX])\] (.+)", line)
            if box:
                total += 1
                if box.group(1) == " ":
                    first = first or (week, box.group(2))
                else:
                    done += 1
        if not total:
            return []
        out = [f"Kế hoạch ({folder}/plan.md): {done}/{total} việc đã đánh dấu xong."]
        if first:
            out.append(f"Việc chưa xong đầu tiên: {first[0]} — {first[1][:200]}")
        return out
    return []


def build(data) -> str:
    root = hc.project_root(data)
    source = data.get("source")
    lines = ["Trạng thái UTT Research AI (hook session_start, chỉ đọc):"]
    lines += git_summary(root) + plan_summary(root)
    folder = "doc" if (root / "doc").is_dir() else "docs"
    if (root / folder).is_dir():
        lines.append(f"Đọc khi cần, chỉ phần liên quan: {folder}/project.md (phạm vi), "
                     f"{folder}/requirements.md (FR/NFR), {folder}/architecture.md (module, API).")
    if source == "compact":
        lines.append("Ngữ cảnh vừa được nén: đọc lại file trước khi sửa, xác nhận điều kiện "
                     "\"Xong khi\" của việc đang làm. Data/ chỉ đọc; commit và push khi được yêu cầu.")
    return "\n".join(lines)[:MAX_CHARS]


def main() -> int:
    try:
        data = hc.read_input()
    except hc.InputError:
        data = {}
    try:
        hc.emit({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                        "additionalContext": build(data)}})
    except Exception as exc:
        print(f"session_start: {type(exc).__name__}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
