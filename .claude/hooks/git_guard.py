"""PreToolUse (Bash, PowerShell): chặn hoặc hỏi trước thao tác Git khó hoàn tác.

Không tự commit, push, merge hay tạo PR; chỉ đọc trạng thái repo.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_common as hc  # noqa: E402

VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
MAX_SCAN = 2_000_000


def split_git(argv: list) -> tuple:
    """Trả (lệnh con, tham số, thư mục -C) sau khi bỏ tùy chọn chung của git."""
    args, folder, i = argv[1:], None, 0
    while i < len(args):
        if args[i] in VALUE_OPTIONS:
            if args[i] == "-C" and i + 1 < len(args):
                folder = args[i + 1]
            i += 2
        elif args[i].startswith("-"):
            i += 1
        else:
            return args[i], args[i + 1:], folder
    return "", [], folder


def has_flag(args, short: str, *long) -> bool:
    for arg in args:
        if arg == "--":
            break
        if arg in long or any(arg.startswith(name + "=") for name in long):
            return True
        if short and re.match(r"^-[A-Za-z]+$", arg) and short in arg[1:]:
            return True
    return False


class GitGuard:
    def __init__(self, data):
        self.data, self.policy = data, hc.load_policy()
        self.root = hc.project_root(data)
        cwd = data.get("cwd")
        self.cwd = Path(cwd) if isinstance(cwd, str) and cwd else self.root
        self.found, self.text = [], ""

    def deny(self, reason):
        self.found.append(("deny", reason))

    def ask(self, reason):
        self.found.append(("ask", reason))

    def protected(self, branch) -> bool:
        name = re.sub(r"^(?:refs/heads/|origin/)", "", branch.lstrip("+"))
        return name.casefold() in {b.casefold() for b in self.policy["protected_branches"]}

    def current_branch(self, cwd) -> str:
        return (hc.run_git(["symbolic-ref", "--quiet", "--short", "HEAD"], cwd) or "").strip()

    def transition(self, cwd) -> bool:
        """Tệp cũ trong data/ còn ở trạng thái "đã xóa, chưa commit"."""
        for folder in self.policy["readonly_dirs"]:
            for name in {folder, folder.lower()}:
                if hc.run_git(["ls-files", "--deleted", "--", name], cwd):
                    return True
        return False

    def restores_all(self, cwd, what):
        if self.transition(cwd):
            self.deny(f"{what} sẽ khôi phục tệp cũ trong data/ và trộn vào kho Data/. "
                      "Khôi phục từng tệp bằng git show dc3af80:<path>.")
        else:
            self.ask(f"{what} làm mất thay đổi chưa commit.")

    def run(self):
        text = (self.data.get("tool_input") or {}).get("command")
        if not isinstance(text, str):
            raise hc.InputError("thiếu command")
        self.text = text
        if not re.search(r"\bgit\b|\bgh\b", text, re.I):
            return self.found
        cwd = self.cwd
        for command in hc.parse_shell(text, hc.is_powershell(self.data)):
            if command.name == "git":
                sub, args, folder = split_git(command.argv)
                here = (hc.resolve(folder, cwd) or cwd) if folder else cwd
                handler = getattr(self, "on_" + sub.replace("-", "_"), None)
                if handler:
                    handler(args, here if Path(here).is_dir() else self.root)
            elif command.name == "gh":
                self.on_gh(command.argv[1:])
            cwd = hc.track_cd(command, cwd)
        return self.found

    # -- từng lệnh con --
    def on_push(self, args, cwd):
        if has_flag(args, "n", "--dry-run"):
            return
        names, skip = [], False
        for arg in args:
            if skip:
                skip = False
            elif arg in ("-o", "--push-option", "--repo", "--receive-pack"):
                skip = True
            elif not arg.startswith("-"):
                names.append(arg)
        refs = names[1:]
        targets = [r.split(":")[-1] for r in refs] or [self.current_branch(cwd)]
        if any(t in ("HEAD", "@") for t in targets):
            targets.append(self.current_branch(cwd))
        everything = has_flag(args, "", "--all", "--mirror", "--branches")
        to_protected = everything or any(self.protected(t) for t in targets if t)
        force = has_flag(args, "f", "--force", "--force-with-lease", "--force-if-includes",
                         "--mirror") or any(r.startswith("+") for r in refs)
        delete = has_flag(args, "d", "--delete") or any(r.startswith(":") for r in refs)
        if (force or delete) and to_protected:
            self.deny("Force push hoặc xóa nhánh được bảo vệ. Dùng pull request.")
        elif force:
            self.ask("Force push ghi đè lịch sử trên remote.")
        elif delete:
            self.ask("Xóa nhánh hoặc tag trên remote.")
        elif to_protected:
            self.ask("Push thẳng vào nhánh được bảo vệ; quy trình nhóm là qua pull request.")
        else:
            self.ask("Push đưa nội dung lên GitHub; chỉ làm khi người dùng yêu cầu.")

    def on_reset(self, args, cwd):
        if has_flag(args, "", "--hard", "--merge", "--keep"):
            self.restores_all(cwd, "git reset --hard")

    def on_clean(self, args, cwd):
        if has_flag(args, "n", "--dry-run"):
            return
        if has_flag(args, "f", "--force"):
            self.ask("git clean xóa hẳn tệp chưa theo dõi, gồm phần lớn việc mới chưa commit.")

    def _whole_tree(self, args) -> bool:
        paths = [a for a in args if not a.startswith("-")]
        return any(p.rstrip("/\\") in (".", ":", "*") or p in (":/", ":/*") for p in paths) or \
            any(re.match(r"^(?:\./)?data(?:[/\\]\*?)?$", p, re.I) for p in paths)

    def on_restore(self, args, cwd):
        if has_flag(args, "S", "--staged") and not has_flag(args, "W", "--worktree"):
            return
        if self._whole_tree(args):
            self.restores_all(cwd, "git restore trên cả cây thư mục")

    def on_checkout(self, args, cwd):
        if self._whole_tree(args):
            self.restores_all(cwd, "git checkout trên cả cây thư mục")
        elif has_flag(args, "f", "--force"):
            self.restores_all(cwd, "git checkout --force")

    def on_switch(self, args, cwd):
        if has_flag(args, "f", "--force", "--discard-changes"):
            self.restores_all(cwd, "git switch --force")

    def on_stash(self, args, cwd):
        action = args[0] if args and not args[0].startswith("-") else "push"
        if action in ("drop", "clear"):
            self.ask("Xóa stash, không lấy lại được bằng cách thông thường.")
        elif action in ("push", "save") and "--" not in args:
            if self.transition(cwd):
                self.deny("git stash trên cả cây sẽ khôi phục tệp cũ trong data/ vào kho Data/.")

    def on_branch(self, args, cwd):
        names = [a for a in args if not a.startswith("-")]
        deleting = has_flag(args, "D") or has_flag(args, "d", "--delete")
        if deleting and any(self.protected(n) for n in names):
            self.deny("Xóa nhánh được bảo vệ.")
        elif has_flag(args, "D") or (deleting and has_flag(args, "f", "--force")):
            self.ask("Xóa nhánh kể cả khi chưa merge.")
        elif has_flag(args, "M") and any(self.protected(n) for n in names):
            self.ask("Đổi tên đè lên nhánh được bảo vệ.")

    def _into_protected(self, args, cwd, what):
        if has_flag(args, "", "--abort", "--continue", "--quit", "--skip"):
            return
        branch = self.current_branch(cwd)
        if branch and self.protected(branch):
            self.ask(f"{what} vào nhánh được bảo vệ {branch}; quy trình nhóm là qua pull request.")

    def on_merge(self, args, cwd):
        self._into_protected(args, cwd, "Merge")

    def on_rebase(self, args, cwd):
        self._into_protected(args, cwd, "Rebase")

    def on_cherry_pick(self, args, cwd):
        self._into_protected(args, cwd, "Cherry-pick")

    def on_filter_branch(self, args, cwd):
        self.ask("Viết lại lịch sử Git.")

    on_filter_repo = on_filter_branch

    def on_reflog(self, args, cwd):
        if args[:1] and args[0] in ("expire", "delete"):
            self.ask("Xóa reflog làm mất đường lấy lại commit.")

    def on_gc(self, args, cwd):
        if any(a.startswith("--prune") for a in args):
            self.ask("git gc --prune có thể xóa hẳn commit không còn nhánh trỏ tới.")

    def on_update_ref(self, args, cwd):
        self.ask("Sửa trực tiếp con trỏ nhánh.")

    def on_tag(self, args, cwd):
        if has_flag(args, "d", "--delete") or has_flag(args, "f", "--force"):
            self.ask("Xóa hoặc dời tag; tag đánh dấu mốc và cấu hình đóng băng.")

    def on_rm(self, args, cwd):
        if has_flag(args, "", "--cached"):
            return
        paths = [a for a in args if not a.startswith("-")]
        if any(hc.in_any(p, cwd, self.root, self.policy["readonly_dirs"]) for p in paths):
            self.deny("git rm trong kho gốc chỉ đọc.")
        elif has_flag(args, "r"):
            self.ask("git rm -r xóa hàng loạt tệp.")

    def on_add(self, args, cwd):
        if has_flag(args, "n", "--dry-run"):
            return
        paths = [a for a in args if not a.startswith("-")]
        if has_flag(args, "A", "--all") or any(p.rstrip("/\\") in (".", "*", ":", "") for p in paths):
            if self.transition(cwd):
                self.deny("Repo còn tệp cũ đã xóa chưa commit, lệnh này gom hết vào một commit. "
                          "Add từng đường dẫn cụ thể.")
                return
            ignored = any(hc.run_git(["check-ignore", "-q", f"{d}/x.pdf"], self.root) is not None
                          for d in self.policy["readonly_dirs"])
            if not ignored:
                self.deny("Data/ chưa được ignore, lệnh này đưa nhiều GB vào Git.")
        elif has_flag(args, "u", "--update") and not paths and self.transition(cwd):
            self.ask("git add -u ghi nhận việc xóa toàn bộ tệp cũ; nên là một commit riêng.")
        self.check_paths(paths, cwd)
        if has_flag(args, "f", "--force"):
            self.ask("git add --force bỏ qua .gitignore.")

    def check_paths(self, paths, cwd):
        for path in paths:
            if hc.is_secret(path):
                self.deny("File có dạng chứa khóa hoặc mật khẩu không đưa vào Git.")
            elif hc.in_any(path, cwd, self.root, self.policy["readonly_dirs"]):
                self.deny("Kho gốc Data/ không đưa vào Git.")
            elif hc.in_any(path, cwd, self.root,
                           self.policy["private_dirs"] + self.policy["heldout_files"]):
                self.deny("Dữ liệu riêng tư hoặc câu hỏi test không đưa vào Git.")
            elif path.casefold().endswith(tuple(self.policy["model_suffixes"]
                                                + self.policy["backup_suffixes"])):
                self.ask("Trọng số mô hình, chỉ mục hoặc bản sao lưu thường không đưa vào Git.")

    def on_commit(self, args, cwd):
        if has_flag(args, "", "--dry-run"):
            return
        if has_flag(args, "n", "--no-verify"):
            self.ask("Bỏ qua Git hook khi commit.")
        every = has_flag(args, "a", "--all")
        if every and self.transition(cwd):
            self.deny("git commit -a gom cả việc xóa tệp cũ. Add từng đường dẫn rồi commit.")
            return
        self.check_message(args)
        self.check_staged(cwd, every)

    def check_message(self, args):
        message = None
        for index, arg in enumerate(args):
            if (re.match(r"^-[a-zA-Z]*m$", arg) or arg == "--message") and index + 1 < len(args):
                message = args[index + 1]
                break
            if arg.startswith("--message="):
                message = arg.split("=", 1)[1]
                break
        if message is None:
            return
        if message.startswith("$("):
            # parse_shell đã tách thân heredoc khỏi lệnh, nên đọc lại từ lệnh gốc.
            tag = re.match(r"\$\(\s*cat\s+<<-?\s*['\"]?(\w+)", message)
            body = tag and re.search(
                r"\$\(\s*cat\s+<<-?\s*['\"]?" + tag.group(1) + r"['\"]?[^\n]*\n(.*)", self.text, re.S)
            if not body:
                return  # thông điệp dựng lúc chạy, không kiểm tra được
            message = body.group(1)
        lines = message.strip().splitlines()
        title = lines[0].strip() if lines else ""
        if re.match(r"^(?:Merge|Revert|fixup!|squash!)\b", title) or "$" in title:
            return
        types = "|".join(re.escape(t) for t in self.policy["commit_types"])
        if not re.match(rf"^(?:{types})(?:\([\w./-]+\))?!?: \S", title):
            self.deny("Tiêu đề commit chưa theo Conventional Commits. Dạng đúng: "
                      "feat(retrieval): thêm lọc quyền cho BM25. Loại: "
                      + ", ".join(self.policy["commit_types"]) + ".")

    def check_staged(self, cwd, every):
        base = ["diff", "HEAD"] if every else ["diff", "--cached"]
        listing = hc.run_git([*base, "--name-only", "--diff-filter=d", "-z"], cwd)
        if listing is None:
            return
        names = [n for n in listing.split("\0") if n]
        top = (hc.run_git(["rev-parse", "--show-toplevel"], cwd) or "").strip() or str(cwd)
        self.check_paths(names, top)
        limit = self.policy["large_file_mb"] * 1024 * 1024
        big = []
        for name in names[:2000]:
            try:
                if os.path.getsize(os.path.join(top, name)) > limit:
                    big.append(name)
            except OSError:
                continue
        if big:
            self.ask(f"{len(big)} tệp lớn hơn {self.policy['large_file_mb']} MB sắp được commit.")
        patch = hc.run_git([*base, "--unified=0", "--no-color", "--no-ext-diff", "--no-textconv",
                            "--diff-filter=d"], cwd, timeout=8)
        if patch is None:
            if names:
                self.ask("Không quét được nội dung sắp commit để tìm khóa.")
            return
        added = "\n".join(x for x in patch[:MAX_SCAN].splitlines() if x.startswith("+"))
        if hc.has_secret_content(added):
            self.deny("Nội dung sắp commit có chuỗi giống khóa truy cập.")

    def on_gh(self, args):
        words = [a for a in args if not a.startswith("-")][:2]
        if words == ["pr", "merge"]:
            self.ask("Merge pull request.")
        elif words in (["pr", "create"], ["release", "create"], ["gist", "create"],
                       ["release", "upload"]):
            self.ask("Đăng nội dung lên GitHub.")
        elif words in (["repo", "delete"], ["release", "delete"]):
            self.deny("Xóa repo hoặc release trên GitHub. Người phụ trách tự làm.")


def main() -> int:
    try:
        hc.emit_strongest(GitGuard(hc.read_input()).run())
    except hc.InputError as exc:
        hc.emit_decision("ask", f"Git guard không đọc được yêu cầu ({exc}); cần người dùng xem.")
    except Exception as exc:
        hc.emit_decision("ask", f"Git guard gặp lỗi {type(exc).__name__}; cần người dùng xem.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
