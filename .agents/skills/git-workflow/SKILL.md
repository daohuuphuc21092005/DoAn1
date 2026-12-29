---
name: git-workflow
description: Commit, branch, tag và .gitignore an toàn cho repo UTT, nơi nhiều phiên sửa chung một thư mục và Data/ rất lớn. Dùng trước mọi thao tác git ghi dữ liệu, khi nói "commit", "push", "tạo branch", "dọn repo".
---

# Git trong repo này

Commit, push, tag chỉ khi người dùng yêu cầu.

## Kiểm tra trước

```bash
git branch --show-current
git status --short                         # có thể có phần của phiên khác, chỉ add tệp của mình
git check-ignore -q Data/x.pdf && echo "Data đã được ignore" || echo "Data CHƯA được ignore"
```

Không dùng `git add .`, `git add -A`, `git commit -a`. Add từng đường dẫn rồi xem `git diff --cached --stat` trước khi commit.

Không dùng `git restore .`, `git checkout -- .`, `git reset --hard`, `git clean`: mất phần đang sửa chưa commit, kể cả của phiên khác.

## Nhánh cũ

Từ 30/12/2026 bản mới ở nhánh `feature/ban-moi`, không nối với lịch sử cũ. Không mở `main` hay `verifier-security-eval-20261224` trong thư mục này: chúng ghi PDF cũ vào `Data/`. Xem bản cũ bằng `git show dc3af80:<path>`. Không đẩy nhánh cũ lên GitHub: nó mang theo 362 PDF.

Trên Windows, `/Data/` cũng khớp `data/`. Đừng đặt mã nguồn hay cấu hình trong thư mục tên `data`.

## Quy ước

- Mỗi đầu việc một branch: `feature/w4-bm25`, `fix/...`, `docs/...`, `test/...`, `refactor/...`; vào `main` qua pull request. Tag `M1`…`M8` ở mỗi mốc; cấu hình đóng băng ở tuần 10 bắt buộc có tag.
- Conventional Commits, phần mô tả bằng tiếng Việt: `feat(retrieval): thêm lọc quyền cho BM25`. Loại hợp lệ nằm trong `.claude/hooks/policy.json`; hook `git_guard` kiểm tra tiêu đề. Một commit một mục đích.
- Trước commit, chạy các bước trong `continuous-validation`.
- Kiểm tra không có khóa dịch vụ, nội dung tài liệu, câu hỏi test. Remote nằm trên GitHub; đã push thì coi như đã công bố, kể cả khi xóa sau đó.
