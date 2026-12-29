---
name: git-workflow
description: Commit, branch, tag và .gitignore an toàn cho repo UTT, nơi 782 tệp cũ đang bị xóa chưa commit và Data/ rất lớn. Dùng trước mọi thao tác git ghi dữ liệu, khi nói "commit", "push", "tạo branch", "dọn repo".
---

# Git trong repo này

Commit, push, tag chỉ khi người dùng yêu cầu.

## Kiểm tra trước

```bash
git branch --show-current
git status --porcelain | grep -v '^ D'     # thay đổi mới
git status --porcelain | grep -c '^ D'     # tệp cũ đã xóa, chưa commit
git check-ignore -q Data/x.pdf && echo "Data đã được ignore" || echo "Data CHƯA được ignore"
```

Khi `Data/` chưa được ignore hoặc còn tệp cũ ở trạng thái xóa: không dùng `git add .`, `git add -A`, `git commit -a`. Add từng đường dẫn rồi xem `git diff --cached --stat` trước khi commit.

Không dùng `git restore .`, `git checkout -- .`, `git reset --hard`, `git clean`. Thư mục `data/` cũ trùng tên với `Data/` trên Windows, và phần lớn việc mới chưa được commit nên không lấy lại được.

## Dọn trạng thái chuyển tiếp

Chỉ làm khi người dùng đồng ý, theo thứ tự:

1. Commit riêng `.gitignore` mới (đã có trong thư mục làm việc, chặn `/Data/`, khóa, trọng số, cache).
2. Tạo branch cho bản mới; đánh tag cho `dc3af80` để giữ mốc bản cũ.
3. Ghi nhận việc xóa tệp cũ bằng một commit riêng: `git add -u`. Trước khi commit, xem `git diff --cached --name-status | cut -f1 | sort | uniq -c` để chắc không lẫn thay đổi khác.

Trên Windows, `/Data/` cũng khớp `data/`. Đừng đặt mã nguồn hay cấu hình trong thư mục tên `data`.

## Quy ước

- Mỗi đầu việc một branch: `feature/w4-bm25`, `fix/...`, `docs/...`, `test/...`, `refactor/...`; vào `main` qua pull request. Tag `M1`…`M8` ở mỗi mốc; cấu hình đóng băng ở tuần 10 bắt buộc có tag.
- Conventional Commits, phần mô tả bằng tiếng Việt: `feat(retrieval): thêm lọc quyền cho BM25`. Loại hợp lệ nằm trong `.claude/hooks/policy.json`; hook `git_guard` kiểm tra tiêu đề. Một commit một mục đích.
- Trước commit, chạy các bước trong `continuous-validation`.
- Kiểm tra không có khóa dịch vụ, nội dung tài liệu, câu hỏi test. Remote nằm trên GitHub; đã push thì coi như đã công bố, kể cả khi xóa sau đó.
