# Dùng Claude Code trong dự án UTT Research AI

Dành cho thành viên nhóm. Đã thử với Claude Code 2.1.358 trên Windows 11, ngày 28/12/2026.

## 1. Bắt đầu

1. Mở repo trong VS Code hoặc chạy `claude` ở thư mục gốc. Lần đầu, Claude Code hỏi có tin thư mục này không; hook chỉ chạy sau khi bạn đồng ý. Hãy đọc `.claude/settings.json` và `.claude/hooks/` trước.
2. Cần Git Bash (có sẵn khi cài Git for Windows) và Python 3.8 trở lên. Hook chỉ dùng thư viện chuẩn.
3. Gõ `/hooks` để xem hook đã nạp, `/utt-status` để xem tình trạng dự án.

Hook tìm Python theo thứ tự: biến `UTT_PYTHON`, môi trường Conda đang bật, env `llm`, Conda gốc, rồi `python3`/`python` trong PATH (bỏ qua lối tắt Microsoft Store). Máy bạn đặt Python chỗ khác thì khai báo trong `.claude/settings.local.json`, file này không vào Git:

```json
{ "env": { "UTT_PYTHON": "D:/python/python.exe" } }
```

## 2. Trong `.claude/` có gì

| Đường dẫn | Vai trò |
|---|---|
| `settings.json` | Đăng ký hook, dùng chung cả nhóm. Không cấp sẵn quyền nào |
| `settings.local.json` | Cấu hình riêng của từng máy, không vào Git |
| `hooks/` | Script chạy tự động; `policy.json` chứa danh sách thư mục, nhánh, đuôi file |
| `rules/` | Quy tắc theo mảng, Claude tự nạp |
| `skills/utt-*` | 14 lệnh gõ tay |
| `skills/` còn lại | Kiến thức chuyên môn, Claude tự mở khi cần |
| `agents/` | 11 vai trò, chỉ dùng khi bạn yêu cầu giao việc |

Lệnh được viết dạng skill thay vì `.claude/commands/` vì Claude Code đã gộp hai loại.

## 3. Hook

| Hook | Khi nào chạy | Làm gì |
|---|---|---|
| `session_start.py` | Mở, tiếp tục, nén phiên | Cho Claude biết nhánh, thay đổi chưa commit, việc kế tiếp trong `doc/plan.md` |
| `pre_tool_security.py` | Trước khi đọc, ghi, chạy lệnh, gọi MCP | Chặn: ghi hoặc xóa trong `Data/`, đọc `.env` và khóa, xóa hàng loạt ở gốc dự án, gửi `Data/` ra ngoài. Hỏi: tải mô hình, chạy huấn luyện, gửi dữ liệu ra mạng, đọc câu hỏi test, sửa chính hook |
| `git_guard.py` | Trước lệnh shell có `git` hoặc `gh` | Chặn: force push hay xóa nhánh `main`/`master`/`develop`, `git add -A` khi tệp cũ chưa dọn xong, commit có khóa, tiêu đề commit sai dạng. Hỏi: mọi `push`, `reset --hard`, `clean -f`, tạo PR |
| `post_edit_validation.py` | Sau khi sửa file | Kiểm tra cú pháp Python, JSON, YAML, TOML; chạy `ruff` nếu đã cài. Có lỗi thì báo để Claude sửa |
| `stop_validation.py` | Khi Claude trả lời xong | Nhắc file nào đã sửa, test và lint đã chạy sau lần sửa cuối chưa. Chỉ nhắc, không giữ Claude lại |

**Chặn** nghĩa là lệnh không chạy, bạn không bấm cho qua được. **Hỏi** nghĩa là bạn quyết định. Khi chạy không tương tác (`claude -p`), "hỏi" tương đương với từ chối, kể cả lệnh nằm trong `--allowedTools`.

**Hook không phải sandbox.** Nó đọc lệnh theo mặt chữ, nên script viết sẵn, biến shell hoặc mã được mã hóa vẫn có thể lọt. Hook chạy quá giờ cũng không chặn. Vẫn cần đọc lệnh trước khi đồng ý, và vẫn cần bản sao lưu của `Data/`.

**Hook không ngăn dữ liệu tới Anthropic.** File mà Claude Code đọc, kể cả PDF trong `Data/`, được gửi tới dịch vụ của Anthropic để xử lý. Điều này tách biệt với chatbot, vốn chỉ dùng LLM cục bộ. Chưa có quyền chia sẻ một tài liệu thì đừng bảo Claude đọc nội dung của nó.

## 4. Lệnh

Gõ trong ô chat. Claude không tự gọi các lệnh này.

| Lệnh | Dùng để | Sửa file? |
|---|---|---|
| `/utt-status` | Xem nhánh, tiến độ, điểm đang chặn | Không |
| `/utt-plan <việc>` | Lập kế hoạch trước khi viết code | Không |
| `/utt-implement <việc>` | Làm một đầu việc đã rõ | Có |
| `/utt-update-docs` | Cập nhật tài liệu theo code | Có |
| `/utt-test` | Chạy và viết test | Có |
| `/utt-review` | Rà soát thay đổi | Không |
| `/utt-debug <lỗi>` | Tìm nguyên nhân rồi sửa | Có |
| `/utt-refactor <phạm vi>` | Dọn code, giữ nguyên hành vi | Có |
| `/utt-validate-data` | Kiểm kê, kiểm tra dữ liệu | Không sửa `Data/` |
| `/utt-evaluate-rag` | Chấm trên bộ câu dev | Ghi kết quả |
| `/utt-benchmark` | Đo tốc độ, bộ nhớ | Ghi kết quả |
| `/utt-commit` | Soạn và tạo commit | Tạo commit |
| `/utt-create-pr` | Mở pull request | Đăng lên GitHub |
| `/utt-release` | Chuẩn bị mốc, tag | Tạo tag |

Ví dụ: `/utt-plan BM25 cho 20 tài liệu đầu, tuần 2`, xem kế hoạch, rồi `/utt-implement` đúng phần đã duyệt.

`/utt-create-pr` cần GitHub CLI (`gh`). Chưa cài thì mở pull request trên trang GitHub.

## 5. Quy tắc

Luôn nạp: `project-governance`, `context-engineering`, `git-workflow`, `security`, `definition-of-done`.

Chỉ nạp khi Claude mở file liên quan (danh sách `paths` ở đầu mỗi file): `architecture`, `coding-standards`, `spec-driven-development`, `data-engineering`, `rag-development`, `local-llm`, `database`, `api-development`, `frontend`, `testing`, `documentation`.

`paths` viết theo cấu trúc dự kiến ở `doc/architecture.md` mục 9 (`backend/`, `ingestion/`, `training/`...). Các thư mục này chưa tồn tại. Đặt tên khác thì sửa `paths` cho khớp, nếu không quy tắc sẽ không nạp.

`CLAUDE.md` là phần tóm tắt mà Claude Code đọc mỗi phiên. `AGENTS.md` dành cho công cụ khác như Cursor, Copilot. Đổi quy tắc chung thì sửa cả hai; quy tắc chi tiết chỉ sửa ở `rules/`.

## 6. Làm việc nhóm 5 người

`doc/project.md` đang ghi 4 sinh viên và giảng viên; quy trình dưới đây không phụ thuộc con số này.

1. Mỗi người nhận một việc trong `doc/plan.md` và làm trên nhánh riêng: `git switch -c feature/w4-bm25`. Tiền tố khác: `fix/`, `docs/`, `test/`, `refactor/`.
2. Add từng file: `git add backend/retrieval/bm25.py`. Không dùng `git add -A`.
3. Commit theo Conventional Commits: `feat(retrieval): thêm BM25`. Các loại hợp lệ nằm trong `policy.json`.
4. Trước khi push: `git fetch`, rồi `git merge origin/main` vào nhánh của mình và chạy lại test.
5. Mở pull request, một người khác xem. Không push thẳng vào `main`.
6. Đổi `doc/`, `rules/`, `hooks/`, schema hoặc API thì báo cả nhóm vì ảnh hưởng mọi người.

Hook chỉ bảo vệ thao tác đi qua Claude Code. Muốn bảo vệ `main` thật sự, bật branch protection trên GitHub.

**Đã làm ngày 30/12/2026:** bản mới chuyển sang nhánh `feature/ban-moi`, không còn các tệp phiên bản cũ. `git_guard` vì thế tự nới các lệnh chặn chỉ dành cho giai đoạn chuyển tiếp. Không mở `main` hay nhánh cũ trong thư mục này: chúng ghi PDF cũ vào `Data/`.

## 7. Thêm hoặc sửa hook

1. Chỉ thêm một thư mục, nhánh hay đuôi file: sửa `.claude/hooks/policy.json`.
2. Hook mới: tạo `.claude/hooks/ten_hook.py`, dùng `hook_common.read_input()` và `emit_decision()`. Không chạy lệnh lấy từ đầu vào, không in khóa, mọi `subprocess` có `timeout`, không trả `allow`.
3. Viết test trong `.claude/hooks/tests/test_hooks.py`: một ca bị chặn, một ca bình thường phải qua.
4. Đăng ký trong `.claude/settings.json` theo mẫu có sẵn, `timeout` tính bằng giây. Thêm tên file vào `test_settings`.
5. Chạy test, rồi mở `/hooks` xem hook đã nạp.

Claude sửa file trong `.claude/hooks/` thì bạn sẽ được hỏi. Đó là chủ ý.

## 8. Chạy test

```powershell
$env:PYTHONUTF8 = '1'
$py = 'C:/Users/daohu/anaconda3/envs/llm/python.exe'   # thay bằng Python của bạn
& $py -m unittest discover -s .claude/hooks/tests
& $py .claude/hooks/tests/test_hooks.py GitGuard.test_commit_messages   # một test
```

Test dùng dự án giả trong thư mục tạm. Các lệnh như `rm -rf` trong đó chỉ là chuỗi đưa cho hook xem, không được chạy.

Thử một hook bằng tay (Git Bash):

```bash
echo '{"tool_name":"Bash","tool_input":{"command":"cat .env"}}' | sh .claude/hooks/run.sh pre_tool_security.py
```

Không in gì nghĩa là hook không có ý kiến.

## 9. Khi hook chặn nhầm

1. Đọc lý do. Thường có cách làm khác an toàn hơn.
2. Vẫn cần chạy: tự chạy lệnh trong terminal của bạn, ngoài Claude Code.
3. Hay gặp lại: thêm ca đó vào test, sửa `policy.json` hoặc hook, mở pull request.

Không nhờ Claude viết lại lệnh để né hook.

## 10. Khi hook hỏng

| Triệu chứng | Cách xử lý |
|---|---|
| Mọi công cụ đều báo lỗi hook | Tắt tạm như dưới đây, rồi chạy `sh .claude/hooks/run.sh session_start.py < /dev/null` để xem lỗi |
| "Không tìm thấy Python 3" | Đặt `UTT_PYTHON` (mục 1) |
| Hook không chạy | Mở `/hooks`; kiểm tra đã tin thư mục, `settings.json` đúng JSON, đã có Git Bash. Vẫn không được thì mở lại phiên |
| `run.sh` lỗi `\r: command not found` | File bị đổi sang CRLF. `.gitattributes` đã giữ LF; tải lại file từ Git |
| Cần nhật ký chi tiết | Chạy `claude --debug` |

Tắt tạm **tất cả** hook trên máy mình bằng `.claude/settings.local.json`:

```json
{ "disableAllHooks": true }
```

Cách này theo tài liệu Claude Code, nhóm chưa thử trên repo này. Claude Code không có công tắc cho từng hook. Muốn tắt một hook, xóa khối của nó trong `settings.json` ở nhánh riêng. Khi tắt, `Data/` không còn được bảo vệ, nên nhớ bật lại.

Khôi phục cấu hình về bản đã commit: `git restore .claude/settings.json .claude/hooks`. Lệnh này chỉ dùng được sau khi `.claude/` đã được commit lần đầu.

## 11. Lưu ý trên Windows

- `python` trong PATH là lối tắt Microsoft Store, không phải Python thật.
- Đặt `PYTHONUTF8=1` khi chạy script có tiếng Việt.
- Trong Git Bash, `claude -p "/utt-status"` bị đổi thành đường dẫn `C:/Program Files/Git/utt-status`. Thêm `MSYS_NO_PATHCONV=1` ở trước, hoặc dùng PowerShell.
- `Data/` và `data/` là một thư mục. Vì vậy không khôi phục hàng loạt tệp cũ.
- Máy không có Git Bash thì `sh` không chạy, và hook không bảo vệ được gì.
- Linux và macOS: hook viết để chạy được nhưng nhóm chưa thử trên máy thật.
