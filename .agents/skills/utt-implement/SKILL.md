---
name: utt-implement
description: Triển khai kế hoạch đã được duyệt theo từng phần nhỏ.
argument-hint: "[việc đã có kế hoạch]"
disable-model-invocation: true
---

# Triển khai: $ARGUMENTS

Cần một kế hoạch người dùng đã duyệt trong hội thoại này hoặc trong file được chỉ ra. Chưa có thì dừng và đề nghị `/utt-plan`.

1. Ghi lại baseline: test và lint hiện có đang đạt hay lỗi gì.
2. Theo skill `structured-vibe-coding`, làm từng phần nhỏ. Hành vi kiểm chứng được thì viết test trước (`test-driven-development`).
3. Sau mỗi phần chạy test liên quan và xem kết quả trước khi sang phần sau. Hai lần cùng hướng vẫn hỏng thì dừng và báo.
4. Phát hiện cần làm khác kế hoạch: nêu ra, chờ đồng ý.
5. Cuối cùng đối chiếu `.claude/rules/definition-of-done.md`. Chỉ đánh `[x]` trong `doc/plan.md` khi "Xong khi" đã đạt thật.

Không commit. Báo cáo: đã làm, lệnh đã chạy và kết quả, phần chưa kiểm tra.
