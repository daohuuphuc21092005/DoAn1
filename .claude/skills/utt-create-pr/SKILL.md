---
name: utt-create-pr
description: Soạn pull request, chỉ push và mở PR khi được xác nhận.
argument-hint: "[nhánh đích, mặc định main]"
disable-model-invocation: true
---

# Pull request vào: $ARGUMENTS

Không có tham số thì nhánh đích là `main`.

1. `git fetch`, rồi `git log --oneline <đích>..HEAD` và `git diff --stat <đích>...HEAD`. Còn thay đổi chưa commit thì báo.
2. Chạy kiểm tra theo skill `continuous-validation`.
3. Soạn tiêu đề (Conventional Commits) và mô tả: mục đích và FR liên quan; thay đổi chính; test đã chạy và kết quả; phần chưa kiểm tra; rủi ro, cách quay lại; ảnh chụp nếu đổi giao diện.
4. **Chờ người dùng xác nhận** cả nội dung lẫn việc push. Nhắc rằng nội dung đã push lên GitHub coi như đã công bố.
5. Push nhánh và mở PR. Không có `gh` thì push rồi đưa đường link tạo PR kèm nội dung để dán.

Không tự merge.
