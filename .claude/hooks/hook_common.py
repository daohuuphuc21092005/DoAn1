"""Phần dùng chung của các hook: đọc stdin, chính sách, đường dẫn, tách lệnh shell.

Chỉ dùng thư viện chuẩn. Không thực thi bất kỳ lệnh nào lấy từ đầu vào.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parent
MAX_COMMAND = 200_000

DEFAULT_POLICY = {
    "readonly_dirs": ["Data"],
    "private_dirs": ["private"],
    "heldout_files": [],
    "protected_branches": ["main", "master", "develop"],
    "regenerable_dirs": ["__pycache__", "node_modules"],
    "model_suffixes": [".gguf", ".safetensors", ".pt", ".pth"],
    "backup_suffixes": [".dump", ".bak", ".sql.gz"],
    "large_file_mb": 5,
    "commit_types": ["feat", "fix", "docs", "test", "refactor", "chore"],
}


class InputError(Exception):
    """Đầu vào của hook không dùng được."""


# --- vào / ra -----------------------------------------------------------------

def read_input() -> dict:
    raw = sys.stdin.buffer.read()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise InputError("stdin không phải JSON hợp lệ") from exc
    if not isinstance(data, dict):
        raise InputError("stdin không phải một JSON object")
    return data


def emit(payload: dict) -> None:
    # ASCII để không phụ thuộc bảng mã console trên Windows.
    sys.stdout.write(json.dumps(payload, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def emit_decision(decision: str, reason: str) -> None:
    """decision chỉ là "deny" hoặc "ask"; hook không bao giờ tự cấp quyền."""
    if decision not in ("deny", "ask"):
        raise ValueError(decision)
    emit({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        # Nói rõ là chưa chạy: ở chế độ không tương tác, mô hình chỉ thấy câu này.
        "permissionDecisionReason": ("Đã chặn, chưa chạy: " if decision == "deny"
                                     else "Chưa chạy, cần người dùng xác nhận: ") + reason,
    }})


def emit_strongest(findings: list) -> None:
    """findings: list[(decision, reason)]. deny thắng ask; gộp các lý do."""
    if not findings:
        return
    decision = "deny" if any(d == "deny" for d, _ in findings) else "ask"
    reasons = []
    for d, reason in findings:
        if d == decision and reason not in reasons:
            reasons.append(reason)
    emit_decision(decision, " | ".join(reasons[:4]))


def load_policy() -> dict:
    policy = dict(DEFAULT_POLICY)
    try:
        loaded = json.loads((HOOK_DIR / "policy.json").read_text(encoding="utf-8"))
        for key, default in DEFAULT_POLICY.items():
            if isinstance(loaded.get(key), type(default)):
                policy[key] = loaded[key]
    except (OSError, ValueError, AttributeError):
        pass  # file chính sách hỏng thì dùng mặc định, không tắt bảo vệ
    return policy


def project_root(data: dict | None = None) -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env and Path(env).is_dir():
        return Path(os.path.realpath(env))
    return HOOK_DIR.parent.parent


def run_git(args: list, cwd, timeout: float = 5) -> str | None:
    """Chạy git với tham số cố định. Trả None khi lỗi hoặc quá giờ."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    try:
        done = subprocess.run(
            ["git", "-c", "core.quotepath=off", *args], cwd=str(cwd), env=env,
            stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.decode("utf-8", "replace")


# --- đường dẫn ----------------------------------------------------------------

def to_native(text: str) -> str:
    """Đổi ~, /c/... (Git Bash) và /tmp sang đường dẫn hệ điều hành hiểu được."""
    text = text.strip()
    if text == "~" or text.startswith(("~/", "~\\")):
        text = os.path.expanduser("~") + text[1:]
    text = re.sub(r"^(?:\$HOME|\$\{HOME\}|\$env:USERPROFILE)(?=$|[/\\])",
                  lambda _: os.path.expanduser("~"), text, flags=re.I)
    if os.name == "nt":
        text = re.sub(r"^\\\\\?\\(?!UNC)", "", text)
        drive = re.match(r"^/([a-zA-Z])(?=/|$)(.*)$", text)
        if drive:
            text = f"{drive.group(1)}:{drive.group(2) or '/'}"
        elif text == "/tmp" or text.startswith("/tmp/"):
            text = tempfile.gettempdir() + text[4:]
    return text


def resolve(text: str, cwd) -> Path | None:
    """Chuẩn hóa .. và symlink. None nếu không diễn giải được."""
    try:
        native = to_native(text)
        if not native or "\0" in native:
            return None
        return Path(os.path.realpath(os.path.join(str(cwd), native)))
    except (OSError, ValueError):
        return None


def _parts(path) -> list:
    text = os.path.normpath(str(path)).replace("\\", "/").rstrip("/")
    return [p.casefold() for p in text.split("/")]


def is_within(path, parent) -> bool:
    """So sánh không phân biệt hoa thường: Data/ và data/ là một trên Windows, macOS."""
    a, b = _parts(path), _parts(parent)
    return a[:len(b)] == b


def variants(text: str, cwd) -> list:
    """Cả đường dẫn theo mặt chữ lẫn đường dẫn thật, để symlink không né được luật."""
    found = []
    real = resolve(text, cwd)
    if real is not None:
        found.append(real)
    try:
        lexical = Path(os.path.normpath(os.path.join(str(cwd), to_native(text))))
        if lexical not in found:
            found.append(lexical)
    except (OSError, ValueError):
        pass
    return found


def in_any(text: str, cwd, root, folders) -> str | None:
    for folder in folders:
        for path in variants(text, cwd):
            if is_within(path, Path(root) / folder):
                return folder
    return None


def is_scratch(path) -> bool:
    temp = {tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir())}
    if os.name != "nt":
        temp.add("/tmp")
    return any(is_within(path, t) and _parts(path) != _parts(t) for t in temp)


SECRET_NAME = re.compile(
    r"""^(?:
        \.env(?:\..+)? | .+\.env |
        \.git-credentials | \.netrc | _netrc | \.pgpass | \.npmrc | \.pypirc |
        \.?credentials(?:\.(?:json|ya?ml|toml|ini|txt))? |
        secrets?\.(?:json|ya?ml|toml|ini|txt) |
        client_secret.*\.json | service[-_]account.*\.json |
        id_(?:rsa|dsa|ecdsa|ed25519)(?:_.+)? |
        .+\.(?:pem|key|p12|pfx|jks|keystore|kdbx|ppk)
    )$""", re.I | re.X)
SAMPLE_NAME = re.compile(r"(?:^|[._-])(?:example|sample|template|dist)(?:$|\.)|\.pub$", re.I)


def is_secret(text: str) -> bool:
    text = text.strip().replace("\\", "/").rstrip("/")
    parts = [p for p in text.split("/") if p]
    if not parts:
        return False
    name = parts[-1].split(":", 1)[0] if len(parts) > 1 or not re.match(r"^[A-Za-z]:$", parts[-1]) else ""
    name = name.rstrip(" .")  # ".env." và ".env::$DATA" vẫn mở được .env trên Windows
    if not name or SAMPLE_NAME.search(name):
        return False
    folders = {p.casefold() for p in parts[:-1]}
    if ".ssh" in folders and name.casefold() not in ("known_hosts", "config"):
        return True
    if ".aws" in folders and name.casefold() in ("credentials", "config"):
        return True
    if SECRET_NAME.match(name):
        return True
    # .env* hoặc *.pem dạng mẫu tìm kiếm
    return bool(re.match(r"^\.env[*?\[]|^\.en[*?\[]|^\*\.(?:pem|key|p12|pfx)$", name, re.I))


SECRET_CONTENT = re.compile(
    r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}"
    r"|\bgh[pousr]_[A-Za-z0-9]{36,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{40,}"
    r"|\bhf_[A-Za-z0-9]{30,}"
    r"|\bAIza[0-9A-Za-z_-]{35}\b"
    r"|\bxox[abprs]-[A-Za-z0-9-]{20,}")


def has_secret_content(text) -> bool:
    return isinstance(text, str) and bool(SECRET_CONTENT.search(text))


# --- tách lệnh shell ------------------------------------------------------------

class Command:
    """Một lệnh đơn: argv, đích ghi (>), nguồn đọc (<), nội dung heredoc."""

    __slots__ = ("argv", "writes", "reads", "heredoc", "piped_from")

    def __init__(self):
        self.argv, self.writes, self.reads = [], [], []
        self.heredoc = ""
        self.piped_from = None

    @property
    def name(self) -> str:
        return program_name(self.argv[0]) if self.argv else ""


def program_name(text: str) -> str:
    name = text.replace("\\", "/").rsplit("/", 1)[-1].casefold()
    return re.sub(r"\.(?:exe|cmd|bat|com)$", "", name)


HEREDOC = re.compile(r"(?<!<)<<(-?)\s*(['\"]?)([A-Za-z_][\w.-]*)\2")


def _split_heredocs(text: str) -> tuple:
    """Bỏ thân heredoc khỏi lệnh, trả về (lệnh, [thân...]) theo thứ tự."""
    lines, out, bodies, i = text.split("\n"), [], [], 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        i += 1
        for dash, _, tag in HEREDOC.findall(line):
            body = []
            while i < len(lines):
                probe = lines[i].rstrip("\r")
                if (probe.lstrip("\t") if dash else probe) == tag or probe.strip() == tag:
                    i += 1
                    break
                body.append(lines[i])
                i += 1
            bodies.append("\n".join(body))
    return "\n".join(out), bodies


def _balanced(text: str, start: int) -> int:
    """Vị trí ngay sau dấu ) khớp với ( tại start."""
    depth, i, quote = 0, start, ""
    while i < len(text):
        c = text[i]
        if quote:
            if c == quote:
                quote = ""
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return len(text)


def _strip_ps_herestrings(text: str) -> str:
    return re.sub(r"@(['\"])\r?\n(.*?)\r?\n\1@",
                  lambda m: "'" + m.group(2).replace("'", "''") + "'", text, flags=re.S)


def parse_shell(text: str, powershell: bool = False, depth: int = 0) -> list:
    """Tách thành các Command. Gần đúng, không thay cho trình phân tích shell thật."""
    if depth > 5:
        return []
    text = text[:MAX_COMMAND]
    bodies = []
    if powershell:
        text = _strip_ps_herestrings(text).replace("`\r\n", " ").replace("`\n", " ")
    else:
        text = text.replace("\\\r\n", " ").replace("\\\n", " ")
        text, bodies = _split_heredocs(text)

    commands, nested = [], []
    cur, word, has_word, redirect = Command(), [], False, None
    i, n = 0, len(text)

    def end_word():
        nonlocal word, has_word, redirect
        if not has_word:
            return
        value = "".join(word)
        if redirect == ">":
            cur.writes.append(value)
        elif redirect == "<":
            cur.reads.append(value)
        elif redirect == "<<":
            cur.heredoc += (bodies.pop(0) if bodies else "") + "\n"
        elif redirect != "skip":
            cur.argv.append(value)
        word, has_word, redirect = [], False, None

    def end_command(pipe=False):
        nonlocal cur
        end_word()
        previous = cur
        if cur.argv or cur.writes or cur.reads:
            commands.append(cur)
        cur = Command()
        if pipe and previous.argv:
            cur.piped_from = previous

    while i < n:
        c = text[i]
        if c == "'":
            j = text.find("'", i + 1)
            while powershell and j != -1 and text[j:j + 2] == "''":
                j = text.find("'", j + 2)
            j = n if j == -1 else j
            chunk = text[i + 1:j]
            word.append(chunk.replace("''", "'") if powershell else chunk)
            has_word, i = True, j + 1
        elif c == '"':
            i += 1
            has_word = True
            while i < n and text[i] != '"':
                if not powershell and text[i] == "\\" and i + 1 < n and text[i + 1] in '"\\$`':
                    word.append(text[i + 1])
                    i += 2
                elif powershell and text[i] == "`" and i + 1 < n:
                    word.append(text[i + 1])
                    i += 2
                elif text.startswith("$(", i):
                    j = _balanced(text, i + 1)
                    nested.append(text[i + 2:j - 1])
                    word.append(text[i:j])
                    i = j
                elif text[i] == "`" and not powershell:
                    j = text.find("`", i + 1)
                    j = n if j == -1 else j
                    nested.append(text[i + 1:j])
                    word.append(text[i:j + 1])
                    i = j + 1
                else:
                    word.append(text[i])
                    i += 1
            i += 1
        elif text.startswith("$(", i) or (text.startswith(("<(", ">("), i) and not powershell):
            j = _balanced(text, i + 1)
            nested.append(text[i + 2:j - 1])
            word.append(text[i:j])
            has_word, i = True, j
        elif c == "`" and not powershell:
            j = text.find("`", i + 1)
            j = n if j == -1 else j
            nested.append(text[i + 1:j])
            word.append(text[i:j + 1])
            has_word, i = True, j + 1
        elif (c == "\\" and not powershell and i + 1 < n) or (c == "`" and i + 1 < n):
            word.append(text[i + 1])
            has_word, i = True, i + 2
        elif c == "#" and not has_word:
            j = text.find("\n", i)
            i = n if j == -1 else j
        elif c in " \t\r":
            end_word()
            i += 1
        elif c in "\n;(){}":
            if c in "{}" and has_word:  # ${x}, a{b,c}
                word.append(c)
            elif c == "{" and i + 1 < n and text[i + 1] not in " \t\r\n" and not powershell:
                word.append(c)
                has_word = True
            else:
                end_command()
            i += 1
        elif c == "|":
            if text[i + 1:i + 2] == "|":
                end_command()
                i += 2
            else:
                end_command(pipe=True)
                i += 2 if text[i + 1:i + 2] == "&" else 1
        elif c == "&":
            if text[i + 1:i + 2] == "&":
                end_command()
                i += 2
            elif text[i + 1:i + 2] == ">":
                end_word()
                i += 2
                i += 1 if text[i:i + 1] == ">" else 0
                redirect = ">"
            elif powershell and not cur.argv and not has_word:
                i += 1  # toán tử gọi: & 'C:\...\python.exe' ...
            else:
                end_command()
                i += 1
        elif c in "<>":
            if has_word and "".join(word) in ("0", "1", "2", "*"):
                word, has_word = [], False
            end_word()
            if text.startswith("<<<", i):
                redirect, i = None, i + 3
            elif text.startswith("<<", i):
                redirect, i = "<<", i + 2
                i += 1 if text[i:i + 1] == "-" else 0
            elif c == "<":
                redirect, i = "<", i + 1
            else:
                i += 2 if text[i + 1:i + 2] == ">" else 1
                i += 1 if text[i:i + 1] == "|" else 0
                if text[i:i + 1] == "&":
                    redirect, i = "skip", i + 1
                else:
                    redirect = ">"
        else:
            word.append(c)
            has_word, i = True, i + 1
    end_command()

    result = []
    for command in commands:
        result.extend(_expand(command, powershell, depth))
    for inner in nested:
        result.extend(parse_shell(inner, powershell, depth + 1))
    return result


WRAPPERS = {"sudo", "env", "nohup", "time", "command", "exec", "builtin", "nice",
            "stdbuf", "timeout", "winpty", "xargs", "do", "then", "else", "if",
            "while", "until", "!", "elif"}
ASSIGN = re.compile(r"^[A-Za-z_]\w*\+?=")
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}


def _expand(command: Command, powershell: bool, depth: int) -> list:
    """Bỏ lớp bọc (sudo, env, xargs...) và mở lệnh lồng (bash -c, cmd /c, eval)."""
    argv = list(command.argv)
    while argv:
        if ASSIGN.match(argv[0]) and not powershell:
            argv.pop(0)
            continue
        name = program_name(argv[0])
        if name not in WRAPPERS:
            break
        argv.pop(0)
        while argv and (argv[0].startswith("-") or
                        (name == "timeout" and re.match(r"^[\d.]+[smhd]?$", argv[0]))):
            flag = argv.pop(0)
            if argv and flag in ("-u", "-n", "-I", "-P", "-L", "-d", "-k", "-s", "-o", "-e", "-i") \
                    and name in ("sudo", "xargs", "timeout", "nice", "stdbuf") \
                    and not argv[0].startswith("-") and flag not in ("-i",):
                argv.pop(0)
    command.argv = argv
    out = [command]
    name, lowered = command.name, [a.casefold() for a in argv]
    if name in SHELLS:
        for index, arg in enumerate(argv[1:], 1):
            if re.match(r"^-[a-z]*c$", arg) and index + 1 < len(argv):
                out.extend(parse_shell(argv[index + 1], False, depth + 1))
                break
        if command.heredoc:
            out.extend(parse_shell(command.heredoc, False, depth + 1))
    elif name in ("powershell", "pwsh"):
        for index, arg in enumerate(lowered[1:], 1):
            if arg in ("-command", "-c") and index + 1 < len(argv):
                out.extend(parse_shell(" ".join(argv[index + 1:]), True, depth + 1))
                break
    elif name == "cmd":
        for index, arg in enumerate(lowered[1:], 1):
            if arg in ("/c", "/k", "//c", "//k") and index + 1 < len(argv):
                out.extend(parse_shell(" ".join(argv[index + 1:]), True, depth + 1))
                break
    elif name in ("eval", "iex", "invoke-expression"):
        out.extend(parse_shell(" ".join(argv[1:]), powershell, depth + 1))
    return out


def track_cd(command: Command, cwd):
    """Trả cwd mới nếu lệnh là cd/pushd/Set-Location, ngược lại trả cwd cũ."""
    if command.name in ("cd", "pushd", "set-location", "sl", "chdir"):
        targets = [a for a in command.argv[1:]
                   if not a.startswith("-") and a.casefold() != "/d"]
        if targets:
            return resolve(targets[0], cwd) or cwd
    return cwd


def is_powershell(data: dict) -> bool:
    return str(data.get("tool_name", "")).casefold() == "powershell"
