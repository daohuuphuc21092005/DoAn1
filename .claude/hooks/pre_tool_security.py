"""PreToolUse: chặn hoặc hỏi trước thao tác có thể mất dữ liệu, lộ khóa, gửi dữ liệu ra ngoài.

Lớp bảo vệ bổ sung, KHÔNG phải sandbox: phân tích lệnh theo mặt chữ nên script viết sẵn,
biến shell hoặc mã được mã hóa vẫn có thể lọt qua. Hook không bao giờ trả "allow".
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_common as hc  # noqa: E402

METADATA_ONLY = {
    "ls", "dir", "test", "[", "[[", "stat", "echo", "printf", "test-path", "get-childitem",
    "gci", "git", "docker", "docker-compose", "touch", "write-output", "write-host",
    "basename", "dirname", "realpath", "resolve-path", "find", "which",
}
DELETE = {"rm", "del", "erase", "rd", "rmdir", "ri", "remove-item", "unlink", "shred"}
MOVE = {"mv", "move", "move-item", "mi", "ren", "rename", "rename-item", "rni"}
COPY = {"cp", "copy", "copy-item", "cpi", "xcopy", "robocopy", "install", "rsync"}
OVERWRITE = {"tee", "tee-object", "set-content", "sc", "add-content", "ac", "out-file",
             "clear-content", "clc", "new-item", "ni", "touch", "mkdir", "md", "truncate",
             "chmod", "chown", "icacls"}
INTERPRETERS = {"python", "python3", "py", "node", "perl", "ruby"}
DISK = {"format", "format-volume", "diskpart", "clear-disk", "initialize-disk", "remove-partition"}
REMOTE_COPY = {"scp", "sftp", "ftp", "rclone", "nc", "ncat", "netcat"}
LOCAL_HOST = re.compile(r"^(?:https?://)?(?:localhost|127\.\d+\.\d+\.\d+|\[::1\]|0\.0\.0\.0)(?=[:/]|$)", re.I)
TRAIN_NAME = re.compile(r"(?:^|[_./\\-])(?:train|fine[_-]?tune|qlora)", re.I)
TRAIN_TOOLS = {"torchrun", "trl", "llamafactory-cli", "axolotl"}
CODE_DELETE = re.compile(
    r"rmtree|os\.remove|os\.unlink|\.unlink\(|os\.rename|\.rename\(|os\.replace|shutil\.move"
    r"|rmSync|unlinkSync|fs\.rm\b|write_text|write_bytes|open\([^)]*['\"][wax]b?\+?['\"]")


class Checker:
    def __init__(self, data: dict):
        self.data = data
        self.policy = hc.load_policy()
        self.root = hc.project_root(data)
        cwd = data.get("cwd")
        self.cwd = Path(cwd) if isinstance(cwd, str) and cwd else self.root
        self.found: list = []

    def deny(self, reason):
        self.found.append(("deny", reason))

    def ask(self, reason):
        self.found.append(("ask", reason))

    # -- phân loại đường dẫn --
    def readonly(self, path, cwd=None):
        return hc.in_any(path, cwd or self.cwd, self.root, self.policy["readonly_dirs"])

    def private(self, path, cwd=None):
        return hc.in_any(path, cwd or self.cwd, self.root, self.policy["private_dirs"])

    def heldout(self, path, cwd=None):
        return hc.in_any(path, cwd or self.cwd, self.root, self.policy["heldout_files"])

    def guard_file(self, path, cwd=None):
        for candidate in hc.variants(path, cwd or self.cwd):
            if hc.is_within(candidate, self.root / ".claude" / "hooks"):
                return True
            if candidate.name.casefold() in ("settings.json", "settings.local.json") and \
                    candidate.parent.name.casefold() == ".claude":
                return True
        return False

    def valuable(self, path):
        lowered = path.casefold().rstrip("\"'")
        if lowered.endswith(tuple(self.policy["model_suffixes"])):
            return "trọng số mô hình hoặc chỉ mục"
        if lowered.endswith(tuple(self.policy["backup_suffixes"])):
            return "bản sao lưu"
        return None

    def secret(self, path, cwd=None):
        return any(hc.is_secret(str(p)) for p in hc.variants(path, cwd or self.cwd)) \
            or hc.is_secret(path)

    # -- công cụ đọc/ghi tệp --
    def check_read(self, path):
        if self.secret(path):
            self.deny("File này có dạng chứa khóa hoặc mật khẩu nên không đọc vào ngữ cảnh. "
                      "Cần biết tên biến thì xem .env.example.")
        if self.heldout(path):
            self.ask("Đây là câu hỏi test đã khóa; đọc nó khi còn chỉnh hệ thống làm hỏng đánh giá.")
        if self.private(path):
            self.ask("Thư mục dữ liệu riêng tư (khảo sát, người tham gia).")

    def check_write(self, path, content):
        folder = self.readonly(path)
        if folder:
            self.deny(f"{folder}/ là kho gốc, chỉ đọc. Ghi kết quả xử lý ra thư mục khác.")
        if self.secret(path):
            self.ask("Ghi vào file có dạng chứa khóa hoặc mật khẩu.")
        if hc.has_secret_content(content):
            self.ask("Nội dung sắp ghi có chuỗi giống khóa truy cập. Khóa phải nằm ở biến môi trường.")
        if self.guard_file(path):
            self.ask("Thay đổi hook hoặc settings của Claude Code, tức là thay đổi lớp bảo vệ của cả nhóm.")
        if self.private(path):
            self.ask("Ghi vào thư mục dữ liệu riêng tư.")
        real = hc.resolve(path, self.cwd)
        if real is not None and not hc.is_within(real, self.root) and not hc.is_scratch(real) \
                and not hc.is_within(real, Path.home() / ".claude"):
            self.ask("File nằm ngoài thư mục dự án.")

    # -- lệnh shell --
    def check_shell(self, text, powershell):
        cwd = self.cwd
        for command in hc.parse_shell(text, powershell):
            self.check_command(command, cwd, powershell)
            cwd = hc.track_cd(command, cwd)
        if re.search(r"\b(?:DROP\s+(?:DATABASE|TABLE|SCHEMA)|TRUNCATE\s+(?:TABLE\s+)?\w)", text, re.I) \
                and re.search(r"\b(?:psql|sqlite3|mysql|docker|python\S*|alembic)\b", text, re.I):
            self.ask("Lệnh SQL xóa bảng hoặc dữ liệu.")
        if re.search(r"\[(?:System\.)?IO\.(?:File|Directory)\]::(?:Delete|Move)", text, re.I):
            self.ask("Lệnh .NET xóa hoặc di chuyển tệp.")

    def check_command(self, command, cwd, powershell):
        name, args = command.name, command.argv[1:]
        plain = [a for a in args if not a.startswith("-") and
                 not (name in ("del", "erase", "rd", "rmdir", "xcopy", "robocopy", "cmd")
                      and re.match(r"^//?[a-z]+(:.*)?$", a, re.I))]
        self.check_redirects(command, cwd)
        self.check_secret_args(command, name, args, cwd)

        if name in DISK or name.startswith("mkfs") or \
                (name == "dd" and any(a.startswith("of=/dev/") for a in args)):
            self.deny("Lệnh định dạng hoặc ghi thẳng lên ổ đĩa.")
        if name in DELETE:
            self.check_delete(command, name, args, plain, cwd)
        elif name in MOVE:
            self.check_move(name, plain, cwd)
        elif name in COPY:
            if plain and self.readonly(plain[-1], cwd) and len(plain) > 1:
                self.deny(f"Đích sao chép nằm trong {self.readonly(plain[-1], cwd)}/ (kho gốc, chỉ đọc).")
            if name == "robocopy" and any(a.casefold() in ("/mir", "/purge", "/move") for a in args):
                self.ask("robocopy với /MIR, /PURGE hoặc /MOVE có xóa tệp.")
            if name == "rsync" and any(a.startswith("--delete") for a in args):
                self.ask("rsync --delete có xóa tệp ở đích.")
        elif name in OVERWRITE or (name in ("sed", "perl") and
                                   any(re.match(r"^-[a-z]*i|^--in-place", a) for a in args)):
            for target in plain:
                self.check_target_write(target, cwd)
        elif name == "find":
            lowered = [a.casefold() for a in args]
            if "-delete" in lowered or any(
                    x in ("-exec", "-execdir", "-ok") and i + 1 < len(lowered)
                    and hc.program_name(lowered[i + 1]) in DELETE | MOVE
                    for i, x in enumerate(lowered)):
                start = [a for a in plain[:1]] or ["."]
                if self.readonly(start[0], cwd) or self.contains_readonly(start[0], cwd):
                    self.deny("find có xóa hoặc chuyển tệp, phạm vi chạm tới kho gốc chỉ đọc.")
                else:
                    self.ask("find có xóa hoặc chuyển tệp hàng loạt.")
        elif name in INTERPRETERS or re.match(r"^python[\d.]*$", name):
            self.check_inline_code(command, args)
        self.check_training(name, args)
        self.check_database(name, args)
        self.check_network(command, name, args, plain, cwd, powershell)

    def contains_readonly(self, path, cwd):
        real = hc.resolve(path, cwd)
        return real is not None and any(
            hc.is_within(self.root / f, real) for f in self.policy["readonly_dirs"])

    def check_target_write(self, target, cwd):
        folder = self.readonly(target, cwd)
        if folder:
            self.deny(f"{folder}/ là kho gốc, chỉ đọc.")
        if self.guard_file(target, cwd):
            self.ask("Lệnh ghi vào hook hoặc settings của Claude Code.")
        kind = self.valuable(target)
        if kind and (hc.resolve(target, cwd) or Path("?")).exists():
            self.ask(f"Lệnh ghi đè {kind}.")

    def check_redirects(self, command, cwd):
        for target in command.writes:
            if target.casefold() in ("/dev/null", "nul", "$null"):
                continue
            if re.match(r"^/dev/(?:sd|nvme|hd)", target):
                self.deny("Ghi thẳng lên ổ đĩa.")
            self.check_target_write(target, cwd)
            if self.secret(target, cwd):
                self.ask("Lệnh ghi vào file có dạng chứa khóa hoặc mật khẩu.")
        for source in command.reads:
            if self.secret(source, cwd):
                self.deny("Lệnh đọc file có dạng chứa khóa hoặc mật khẩu.")

    def check_secret_args(self, command, name, args, cwd):
        if name in METADATA_ONLY:
            return
        for arg in args:
            value = arg.split("=", 1)[1] if arg.startswith("-") and "=" in arg else arg
            value = value.lstrip("@")
            if not value or value.startswith("-") or len(value) > 1000 or "\n" in value:
                continue
            if self.secret(value, cwd):
                if name in DELETE | MOVE:
                    self.ask("Lệnh xóa hoặc chuyển file có dạng chứa khóa.")
                else:
                    self.deny("Lệnh dùng file có dạng chứa khóa hoặc mật khẩu.")
            elif self.heldout(value, cwd) and name not in INTERPRETERS:
                self.ask("Lệnh dùng câu hỏi test đã khóa.")
            elif self.private(value, cwd):
                self.ask("Lệnh dùng thư mục dữ liệu riêng tư.")

    def check_delete(self, command, name, args, plain, cwd):
        lowered = [a.casefold() for a in args]
        recursive = any(re.match(r"^-[a-z]*r[a-z]*$", a) or a == "--recursive" for a in lowered) \
            if name in ("rm",) else any(
                a.startswith("-r") or a in ("/s", "//s") for a in lowered)
        if command.piped_from is not None and not plain:
            self.ask("Xóa danh sách tệp lấy từ lệnh trước, không biết trước số lượng.")
        if name == "rm" and any(a == "--no-preserve-root" for a in lowered):
            self.deny("rm --no-preserve-root.")
        home = Path.home()
        for target in plain:
            folder = self.readonly(target, cwd)
            if folder:
                self.deny(f"{folder}/ là kho gốc, chỉ đọc. Cần dọn kho thì người phụ trách tự làm ngoài Claude Code.")
                continue
            real = hc.resolve(target, cwd)
            wildcard = bool(re.search(r"[*?\[]", target))
            base = real.parent if (real is not None and wildcard) else real
            if real is None or re.search(r"\$|`|%\w+%", target):
                if recursive:
                    self.ask("Xóa đệ quy với đường dẫn chứa biến, không kiểm tra được đích.")
                continue
            if recursive or wildcard:
                if hc.is_within(self.root, base) or hc.is_within(home, base) or \
                        self.contains_readonly(str(base), cwd):
                    self.deny("Xóa hàng loạt chạm tới gốc dự án, thư mục người dùng hoặc ổ đĩa.")
                    continue
                if any(hc.is_within(base, self.root / d) for d in (".git", ".claude", "doc", "docs")):
                    self.deny("Xóa hàng loạt trong .git, .claude hoặc tài liệu dự án.")
                    continue
                parts = {p.casefold() for p in base.parts}
                if parts & {d.casefold() for d in self.policy["regenerable_dirs"]} and \
                        hc.is_within(base, self.root):
                    continue
                if hc.is_scratch(base):
                    continue
                self.ask("Xóa hàng loạt; tệp chưa commit sẽ không lấy lại được.")
            else:
                if self.guard_file(target, cwd):
                    self.ask("Xóa hook hoặc settings của Claude Code.")
                kind = self.valuable(target)
                if kind:
                    self.ask(f"Xóa {kind}.")
                if self.private(target, cwd):
                    self.ask("Xóa dữ liệu riêng tư.")
        if len(plain) > 10:
            self.ask(f"Xóa {len(plain)} tệp trong một lệnh.")

    def check_move(self, name, plain, cwd):
        for target in plain:
            folder = self.readonly(target, cwd)
            if folder:
                self.deny(f"Không chuyển hay đổi tên tệp trong {folder}/ (kho gốc, chỉ đọc).")
            elif self.guard_file(target, cwd):
                self.ask("Chuyển hoặc đổi tên hook, settings của Claude Code.")
            elif self.contains_readonly(target, cwd) and target is not plain[-1]:
                self.deny("Chuyển thư mục chứa kho gốc.")

    def check_inline_code(self, command, args):
        code = command.heredoc
        for index, arg in enumerate(args):
            if arg in ("-c", "-e", "--eval", "-p") and index + 1 < len(args):
                code += "\n" + args[index + 1]
        if not code:
            return
        strings = re.findall(r"""['"]([^'"\n]{1,300})['"]""", code)
        if any(self.secret(s) for s in strings if re.search(r"[.]|id_", s) and not re.search(r"\s", s)):
            self.ask("Đoạn mã nhắc tới file có dạng chứa khóa hoặc mật khẩu.")
        if CODE_DELETE.search(code) and any(self.readonly(s) for s in strings):
            self.ask("Đoạn mã có thao tác ghi hoặc xóa và nhắc tới kho gốc chỉ đọc.")

    def check_training(self, name, args):
        if any(a in ("-h", "--help") for a in args):
            return
        target = ""
        if name in INTERPRETERS or re.match(r"^python[\d.]*$", name):
            for index, arg in enumerate(args):
                if arg == "-m" and index + 1 < len(args):
                    target = args[index + 1]
                    break
                if arg == "-c":
                    break
                if not arg.startswith("-") and (index == 0 or args[index - 1] not in ("-X", "-W")):
                    target = arg
                    break
            target = "/".join(re.split(r"[\\/]", target)[-1:])
        launch = name in TRAIN_TOOLS or (name == "accelerate" and args[:1] == ["launch"])
        if launch or (TRAIN_NAME.search(target) and not target.startswith("test_")):
            self.ask("Lệnh có vẻ chạy huấn luyện: tốn GPU, thời gian và có thể tải mô hình. Cần quyền "
                     "huấn luyện và tập SFT đã duyệt.")

    def check_database(self, name, args):
        joined = " ".join(args).casefold()
        if name in ("dropdb",):
            self.ask("Xóa cơ sở dữ liệu.")
        if name == "alembic" and "downgrade" in joined:
            self.ask("Hạ phiên bản schema có thể xóa cột, bảng và dữ liệu.")
        if name in ("docker", "docker-compose"):
            if re.search(r"\bdown\b.*(?:\s-v\b|--volumes)", joined) or \
                    re.search(r"\bvolume (?:rm|prune)\b|\bsystem prune\b", joined):
                self.ask("Lệnh Docker xóa volume, có thể mất dữ liệu PostgreSQL.")

    def check_network(self, command, name, args, plain, cwd, powershell):
        lowered = [a.casefold() for a in args]
        piped_shell = name in hc.SHELLS | {"iex", "invoke-expression"} | INTERPRETERS
        if piped_shell and command.piped_from is not None and \
                command.piped_from.name in ("curl", "wget", "iwr", "irm", "invoke-webrequest",
                                            "invoke-restmethod"):
            self.deny("Tải mã từ mạng rồi chạy ngay. Hãy tải về, đọc, rồi mới chạy.")
        web = {"curl", "wget", "iwr", "irm", "invoke-webrequest", "invoke-restmethod"}
        if name in web:
            urls = [a for a in args if re.match(r"^[\"']?(?:https?|ftp)://", a, re.I)
                    or LOCAL_HOST.match(a)]
            if urls and all(LOCAL_HOST.match(u.strip("\"'")) for u in urls):
                return
            if name in ("curl", "wget"):
                sends = any(re.match(r"^-(?:d|F|T)", a) or
                            re.match(r"^--(?:data|form|json|upload-file|post-|body-)", a) for a in args)
                sends = sends or any(re.match(r"^(?:post|put|patch|delete)$", a) for a in lowered) \
                    or any(re.match(r"^-x(?:post|put|patch|delete)$", a) for a in lowered)
                saves = name == "wget" or any(
                    re.match(r"^-[a-z]*o$", a, re.I) or a.startswith(("--output", "--remote-name"))
                    for a in args)
            else:
                sends = any(a in ("post", "put", "patch", "delete") for a in lowered) or \
                    any(a.startswith(("-body", "-infile", "-form")) for a in lowered)
                saves = any(a.startswith("-outf") for a in lowered)
            if sends:
                self.outbound(args, cwd, "Lệnh gửi dữ liệu ra ngoài máy.")
            elif saves:
                self.ask("Lệnh tải tệp từ mạng về máy.")
        elif name in REMOTE_COPY or (name == "rsync" and any(
                re.match(r"^[\w.@-]{2,}:", a) for a in plain)):
            self.outbound(args, cwd, "Lệnh truyền tệp sang máy khác.")
        elif name in ("aws", "gsutil", "gcloud", "az", "kaggle") and any(
                a in ("cp", "sync", "mv", "upload", "upload-batch", "datasets") for a in lowered):
            self.outbound(args, cwd, "Lệnh truyền tệp với dịch vụ đám mây.")
        elif name in ("huggingface-cli", "hf") and any(
                a in ("upload", "download", "upload-large-folder") for a in lowered):
            if "download" in lowered:
                self.ask("Tải mô hình hoặc bộ dữ liệu, có thể nhiều GB.")
            else:
                self.outbound(args, cwd, "Đẩy tệp lên Hugging Face.")
        elif name == "ollama" and lowered[:1] and lowered[0] in ("pull", "push", "run"):
            self.ask("Ollama có thể tải mô hình nhiều GB.")

    def outbound(self, args, cwd, reason):
        for arg in args:
            value = re.sub(r"^.*?@", "", arg) if "@" in arg and not re.match(r"^[\w.-]+@", arg) else arg
            if self.readonly(value, cwd) or self.private(value, cwd):
                self.deny("Không gửi tài liệu trong kho gốc hoặc dữ liệu riêng tư ra ngoài khi "
                          "chưa có xác nhận quyền (doc/project.md mục 9).")
                return
        self.ask(reason)

    # -- công cụ MCP --
    def check_mcp(self, value, depth=0):
        if depth > 6:
            return
        if isinstance(value, dict):
            for item in value.values():
                self.check_mcp(item, depth + 1)
        elif isinstance(value, list):
            for item in value[:200]:
                self.check_mcp(item, depth + 1)
        elif isinstance(value, str) and 0 < len(value) < 1000 and "\n" not in value:
            real = hc.resolve(value, self.cwd)
            if real is None or not re.search(r"[./\\]", value):
                return
            try:
                exists = real.exists()
            except OSError:
                exists = False
            if exists and self.secret(value):
                self.deny("Công cụ ngoài nhận file có dạng chứa khóa hoặc mật khẩu.")
            elif exists and (self.readonly(value) or self.private(value)):
                self.ask("Công cụ ngoài nhận tệp trong kho gốc hoặc dữ liệu riêng tư; "
                         "quyền gửi ra ngoài chưa được xác nhận.")

    def run(self):
        tool = self.data.get("tool_name")
        tool_input = self.data.get("tool_input")
        if not isinstance(tool, str) or not isinstance(tool_input, dict):
            raise hc.InputError("thiếu tool_name hoặc tool_input")
        if tool in ("Bash", "PowerShell"):
            text = tool_input.get("command")
            if not isinstance(text, str):
                raise hc.InputError("thiếu command")
            self.check_shell(text, tool == "PowerShell")
        elif tool in ("Read", "Grep"):
            path = tool_input.get("file_path") or tool_input.get("path")
            if isinstance(path, str) and path:
                self.check_read(path)
            elif tool == "Read":
                raise hc.InputError("thiếu file_path")
            glob = tool_input.get("glob")
            if isinstance(glob, str) and glob and not glob.startswith("!") and hc.is_secret(glob):
                self.deny("Mẫu tìm kiếm nhắm vào file có dạng chứa khóa.")
        elif tool in ("Edit", "Write", "NotebookEdit"):
            path = tool_input.get("file_path") or tool_input.get("notebook_path")
            if not isinstance(path, str) or not path:
                raise hc.InputError("thiếu file_path")
            self.check_write(path, tool_input.get("content") or tool_input.get("new_string")
                             or tool_input.get("new_source"))
        elif tool.startswith("mcp__"):
            self.check_mcp(tool_input)
        return self.found


def main() -> int:
    try:
        hc.emit_strongest(Checker(hc.read_input()).run())
    except hc.InputError as exc:
        hc.emit_decision("ask", f"Hook bảo mật không đọc được yêu cầu ({exc}); cần người dùng xem.")
    except Exception as exc:  # lỗi của hook không được biến thành cho qua im lặng
        hc.emit_decision("ask", f"Hook bảo mật gặp lỗi {type(exc).__name__}; cần người dùng xem.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
