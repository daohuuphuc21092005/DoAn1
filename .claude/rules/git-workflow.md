# Git

- Chỉ commit, push, merge, tag khi người dùng yêu cầu. Merge vào `main` qua pull request có người khác xem.
- Nhánh: `feature/*`, `fix/*`, `docs/*`, `test/*`, `refactor/*`.
- Conventional Commits, mô tả tiếng Việt: `fix(ingestion): giữ đúng số trang`.
- Diff nhỏ, một mục đích. Add từng đường dẫn; không `git add -A`, không `commit -a`, không restore hay stash cả cây.
- Không force push. Không ghi đè thay đổi của người khác; có xung đột thì hỏi.
- Chi tiết: skill `git-workflow`.
