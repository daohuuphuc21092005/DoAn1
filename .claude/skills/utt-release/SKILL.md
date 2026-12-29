---
name: utt-release
description: Kiểm tra sẵn sàng phát hành và soạn release notes, không tự tag hay deploy.
argument-hint: "[phiên bản hoặc mốc, ví dụ M4]"
disable-model-invocation: true
---

# Chuẩn bị phát hành: $ARGUMENTS

Không tag, push, merge hay deploy. Chỉ kiểm tra và đề xuất.

1. Đối chiếu từng "Xong khi" của mốc trong `doc/plan.md` và tiêu chí FR/NFR liên quan. Mỗi mục ghi PASS, FAIL, BLOCKED, NOT RUN hoặc NOT APPLICABLE, kèm bằng chứng.
2. Chạy kiểm tra "Qua mốc" của skill `continuous-validation`, gồm cài đặt từ bản clone sạch và hỏi đáp khi ngắt mạng (NFR-08).
3. Đối chiếu changelog với `git log` từ tag gần nhất. Chưa có changelog thì đề xuất nội dung.
4. Soạn release notes: tính năng đã xác minh, thay đổi phá vỡ tương thích, hạn chế, phiên bản kho, mô hình và prompt, cách quay lại.

Kết luận sẵn sàng hay chưa và còn thiếu gì. Đưa sẵn lệnh tag để người dùng tự chạy.
