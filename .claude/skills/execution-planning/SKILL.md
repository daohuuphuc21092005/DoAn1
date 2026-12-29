---
name: execution-planning
description: Chia một tuần hoặc mốc M1–M8 trong doc/plan.md thành việc nhỏ có thứ tự, người làm và điều kiện xong; rà tiến độ, xử lý trễ. Dùng khi nói "lên kế hoạch tuần", "chia việc", "tiến độ thế nào", "đang trễ".
argument-hint: "[tuần hoặc mốc]"
---

# Lập kế hoạch thực hiện

Kế hoạch gốc là `doc/plan.md`. Skill này chia nhỏ và theo dõi, không viết lại. Để làm một việc cụ thể, dùng `structured-vibe-coding`.

## Rà tiến độ

Đối chiếu từng "Xong khi" với bằng chứng trong repo: file, test chạy được, bảng kết quả. Dấu `[x]` không có bằng chứng thì báo là chưa xác nhận. Ngày bắt đầu 12 tuần chưa được ghi trong `doc/project.md`; hỏi trước khi nói trễ hay sớm.

## Chia việc

Mỗi việc làm xong trong khoảng một ngày, có kết quả kiểm tra được, và lý tưởng là chạm một module.

| # | Việc | Ai | Phụ thuộc | Xong khi |
|---|---|---|---|---|

Vai trò: TV1 dữ liệu, TV2 truy hồi/RAG, TV3 backend/triển khai, TV4 giao diện/đánh giá.

Xếp thứ tự:

1. Việc chờ người khác lâu nhất đưa lên đầu: xác nhận quyền dữ liệu, duyệt câu hỏi, tuyển người thử.
2. Luồng mỏng chạy từ đầu đến cuối trước khi làm sâu từng phần.
3. Interface dùng chung (schema, dạng `evidence`, mã lỗi) chốt trước khi hai người làm song song.

## Phụ thuộc dễ bỏ sót

- Quyền chia sẻ dữ liệu quyết định việc dùng Colab/Kaggle để lập chỉ mục (tuần 5). LLM là Qwen3-4B cục bộ nên tốc độ trên máy thật ảnh hưởng tuần 7 đến 11; đo ở tuần 1.
- MD-01, MD-02 (QLoRA) phụ thuộc quyền huấn luyện và tập SFT đã duyệt. Chúng không chặn mốc nào; trễ thì cắt chúng trước, không cắt MVP.
- OCR cho văn bản quy định phải xong trước khi soạn câu hỏi nhóm quy trình.
- 100 câu dev phải xong trước khi so sánh truy hồi; 200 câu test phải khóa trước khi đóng băng cấu hình.
- Đổi encoder hoặc cách chia đoạn kéo theo lập lại chỉ mục và chạy lại đánh giá.

## Khi trễ

Cắt theo thứ tự ít hại nhất: yêu cầu mức **S**, số tài liệu lập chỉ mục (công bố rõ độ bao phủ), số biến thể thí nghiệm. Không cắt: lọc quyền, kiểm tra trích dẫn, tách dev/test. Nêu phương án và hệ quả để nhóm chọn; không tự sửa mốc.
