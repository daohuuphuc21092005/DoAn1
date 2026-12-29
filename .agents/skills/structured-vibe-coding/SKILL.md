---
name: structured-vibe-coding
description: Quy trình chính để làm một đầu việc của chatbot UTT cùng AI, từ đọc yêu cầu, đề xuất file, chờ duyệt, code từng lát nhỏ đến kiểm chứng "Xong khi". Dùng khi nói "làm tuần 1", "task tiếp theo", "dựng khung dự án", "làm FR-12".
argument-hint: "[tuần, mã yêu cầu hoặc tên việc]"
---

# Làm một đầu việc cùng AI, có kiểm soát

Mục tiêu là hoàn thành đúng một đầu việc và chứng minh được nó đã xong, không phải viết nhiều code. Kế hoạch có 4 người làm song song, nên thay đổi lấn sang việc khác dễ gây xung đột.

## 1. Xác định việc

Tìm đầu việc trong `doc/plan.md`. Muốn chia cả tuần thành nhiều việc thì dùng `execution-planning`. Nếu người dùng chỉ nói "việc tiếp theo", chọn ô `[ ]` sớm nhất mà các việc nó phụ thuộc đã có kết quả thật trong repo. Kiểm tra bằng file và test, không chỉ dựa vào dấu tích.

Ghi lại nguyên văn điều kiện "Xong khi". Việc không có điều kiện này thì đề xuất một điều kiện đo được.

Có những việc chỉ con người làm được: xác nhận quyền dùng dữ liệu, khảo sát nhu cầu, giảng viên duyệt, tuyển người thử, kiểm duyệt câu hỏi. Với các việc đó, chỉ soạn bản nháp hỗ trợ (thư xin xác nhận, mẫu khảo sát) và nói rõ phần còn chờ người.

## 2. Đọc đúng phần liên quan

- `doc/requirements.md`: các FR/BR/NFR mà việc này chạm tới, cùng tiêu chí nghiệm thu.
- `doc/architecture.md`: module, bảng, API, mã lỗi liên quan. Dùng đúng tên đã đặt ở đó.
- `doc/project.md` mục 4 và 9: việc này có nằm ngoài MVP hoặc phụ thuộc điểm chưa xác nhận không.
- Code cũ trong commit `dc3af80` nếu có phần tương tự (bảng tra trong AGENTS.md). Đọc để học cách xử lý; chỉ mang sang phần thật sự khớp với thiết kế mới.

Nếu việc phụ thuộc vào quyết định chưa chốt (ví dụ thư viện OCR hay encoder), đặt phần đó sau một interface nhỏ và nêu ra, thay vì tự chọn hộ.

## 3. Đề xuất trước khi viết

Trước khi tạo file hoặc thêm thư viện mới, gửi đề xuất ngắn rồi chờ người dùng đồng ý:

```
Việc: <đầu việc, tuần>
Xong khi: <điều kiện nguyên văn>
Yêu cầu liên quan: <mã FR/BR/NFR>
File sẽ tạo/sửa: <đường dẫn, mỗi file một dòng, kèm mục đích>
Thư viện mới: <tên và lý do, hoặc "không">
Ngoài phạm vi lần này: <những gì cố ý chưa làm>
Cần bạn quyết: <nếu có>
```

Bỏ qua bước chờ khi người dùng đã duyệt danh sách file, đã bảo làm luôn, hoặc chỉ sửa vài dòng trong file có sẵn.

## 4. Thực hiện

- Làm phần nhỏ nhất chạy được từ đầu đến cuối trước, rồi mới mở rộng.
- Chia thành lát cắt nhỏ: mỗi lát có thể chạy, xem kết quả và giải thích được. Chạy xong lát này mới sang lát sau.
- Người dùng phải bảo vệ được code trước giảng viên, nên giải thích các lựa chọn quan trọng bằng lời dễ hiểu và tránh thêm lớp trừu tượng chưa cần.
- Thử cùng một hướng hai lần vẫn hỏng thì dừng, nêu điều đã biết và đổi hướng, thay vì vá tiếp.
- Viết test cùng lúc với chunking, RRF, metric, kiểm tra trích dẫn và lọc quyền; đây là các phần mà `doc/plan.md` yêu cầu có unit test.
- Với code chạm tới truy hồi hoặc hiển thị nội dung, thêm test cho trường hợp người dùng **không** có quyền. Lỗi ở đây làm lộ tài liệu mà không gây lỗi nào nhìn thấy được.
- Không đọc file câu hỏi `test` khi chỉnh prompt, mô hình hay ngưỡng.

### Skill theo loại việc

| Việc | Skill |
|---|---|
| Yêu cầu còn mơ hồ, đổi API hoặc schema | `spec-driven-development` |
| Trích xuất, OCR, chia đoạn | `pdf-processing` |
| Kiểm kê, duyệt dữ liệu | `data-quality-validation` |
| Encoder | `embedding-pipeline` |
| FAISS, phiên bản chỉ mục | `vector-database` |
| Truy hồi, prompt, trích dẫn | `rag-development` |
| Chọn và đo LLM | `local-llm-optimization` |
| Endpoint, phân quyền | `api-development` |
| Bộ câu hỏi, thí nghiệm | `rag-evaluation` |

## 5. Kiểm chứng và báo cáo

Chạy đúng điều kiện "Xong khi" và xem kết quả thật. Chỉ đánh dấu `[x]` trong `doc/plan.md` khi điều kiện đã đạt; nếu mới đạt một phần, giữ `[ ]` và nói còn thiếu gì.

Nếu việc này tạo ra lệnh mới (cài đặt, chạy server, lint, test), cập nhật mục "Lệnh" trong AGENTS.md để các phiên sau dùng được.

Báo cáo gồm: kết quả của điều kiện "Xong khi", lệnh đã chạy, phần chưa kiểm tra, việc tiếp theo nên làm. Chỉ commit khi người dùng yêu cầu, và add từng đường dẫn cụ thể.
