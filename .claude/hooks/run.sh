#!/bin/sh
# Tìm Python 3.8+ rồi chạy một hook. Dùng: sh run.sh <hook.py>
# Ưu tiên: UTT_PYTHON > môi trường Conda đang bật > env "llm" > python3/python trong PATH.
# pwd -W cho dạng C:/... trên Git Bash. Dạng /c/... chỉ được tự đổi khi MSYS_NO_PATHCONV
# chưa đặt; nếu không, Python không thấy file, thoát mã 2 và Claude Code hiểu là "chặn".
dir=$(CDPATH= cd -- "$(dirname -- "$0")" && { pwd -W 2>/dev/null || pwd; })
hook=$1
if [ ! -f "$dir/$hook" ]; then
  echo "Khong thay hook $hook." >&2
  exit 1  # khác 2, để thiếu file không khóa mọi công cụ
fi

run() { exec "$1" -I -B -X utf8 "$dir/$hook"; }

if [ -n "$UTT_PYTHON" ]; then
  if [ -x "$UTT_PYTHON" ] || command -v "$UTT_PYTHON" >/dev/null 2>&1; then run "$UTT_PYTHON"; fi
  echo "UTT_PYTHON khong tro toi mot file chay duoc." >&2
fi

for base in "$CONDA_PREFIX" \
            "$HOME/anaconda3/envs/llm" "$HOME/miniconda3/envs/llm" "$HOME/miniforge3/envs/llm" \
            "$HOME/anaconda3" "$HOME/miniconda3" "$HOME/miniforge3"; do
  [ -n "$base" ] || continue
  if [ -x "$base/python.exe" ]; then run "$base/python.exe"; fi
  if [ -x "$base/bin/python3" ]; then run "$base/bin/python3"; fi
done

for name in python3 python; do
  found=$(command -v "$name" 2>/dev/null) || continue
  case "$found" in
    *WindowsApps*) continue ;;  # lối tắt Microsoft Store, không phải Python thật
  esac
  run "$found"
done

# Không có Python: hai hook bảo vệ chuyển sang hỏi người dùng thay vì lặng lẽ bỏ qua.
case "$hook" in
  pre_tool_security.py|git_guard.py)
    printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"ask","permissionDecisionReason":"Hook bao ve khong tim thay Python 3. Dat UTT_PYTHON, xem docs/CLAUDE_CODE_GUIDE.md."}}'
    exit 0 ;;
esac
echo "Khong tim thay Python 3 de chay $hook. Dat UTT_PYTHON, xem docs/CLAUDE_CODE_GUIDE.md." >&2
exit 1
