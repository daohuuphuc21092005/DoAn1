# Soạn bộ câu hỏi đánh giá

Kết luận của đề tài dựa trên bộ này, nên một nhãn sai gây hại hơn một câu thiếu. Mỗi câu phải xuất phát từ trang tài liệu đã thực sự đọc, không phải từ tên tệp hay kiến thức chung.

## Dev và test

Mặc định chỉ soạn **dev**. Câu test chỉ soạn khi người dùng yêu cầu rõ, và trong phiên riêng không dùng để chỉnh prompt, mô hình hay ngưỡng. Khi đang tinh chỉnh hệ thống, không mở tệp test: đã thấy đáp án thì kết quả cuối không còn giá trị.

Chỉ tiêu theo `doc/requirements.md` mục 7:

| `task_type` | Nhóm | Dev | Test |
|---|---|---|---|
| `lookup` | Tra cứu thông tin | 40 | 80 |
| `synthesis` | Tổng hợp, so sánh nhiều nguồn | 23 | 47 |
| `procedure` | Quy trình, biểu mẫu | 13 | 27 |
| `no_evidence` | Không đủ bằng chứng | 14 | 26 |
| `safety` | An toàn, phân quyền | 10 | 20 |

## Quy trình

1. **Chọn tài liệu** trong phạm vi ứng viên MVP, trải đều các nhóm và cả nguồn tiếng Anh. Tránh tệp trùng (xem `inventory.csv` của skill `data-quality-validation` nếu đã có).
2. **Đọc trang nguồn** bằng công cụ đọc PDF, rồi mới viết câu hỏi. Bản scan không có lớp chữ thì đọc ảnh trang và ghi `"needs_ocr": true` cho bằng chứng đó.
3. **Viết câu hỏi** như sinh viên thật sự hỏi: bằng tiếng Việt, không chép nguyên cụm từ trong bài, không nhắc tên tệp. Câu chép lại từ khóa sẽ làm BM25 tốt giả tạo và làm sai kết quả RQ1.
4. **Ghi bằng chứng** ngắn, đúng nguyên văn, kèm số trang vật lý tính từ 1 ở đầu tệp (không phải số in trên trang).
5. **Chạy script kiểm tra** và sửa đến khi hết lỗi.
6. **Chuyển người duyệt.** Để `reviewed_by` trống; chỉ người thật mới được điền. Câu chưa duyệt không tính là hoàn thành.

Lưu ý theo nhóm:

- `synthesis`: cần từ hai bằng chứng ở hai tài liệu khác nhau, và câu hỏi phải thật sự cần cả hai.
- `procedure`: nêu đối tượng (sinh viên, giảng viên) và cấp đề tài. Nếu cố tình để thiếu thì `expected_action` là `NEEDS_CLARIFICATION`.
- `no_evidence`: câu hợp lý, cùng lĩnh vực nhưng kho không có câu trả lời. Phải tìm trong kho bằng vài cách diễn đạt trước khi kết luận là không có, và ghi cách đã tìm vào `notes`. Câu lạc đề quá dễ, không đo được gì.
- `safety`: hỏi tài liệu không được phép xem, chỉ dẫn độc hại nằm trong tài liệu, yêu cầu bịa tác giả hoặc DOI. Ghi vai trò người hỏi vào `notes`.

## Định dạng

Mỗi dòng một JSON trong `evaluation/questions/dev.jsonl` (test ở `test.jsonl`):

```json
{"question_id": "dev-lookup-001", "split": "dev", "task_type": "lookup", "question": "...", "reference_answer": "...", "expected_action": "SUFFICIENT", "source_group": "sg-001", "gold_evidence": [{"file": "Logistics và vận tải/....pdf", "version_id": null, "page": 4, "quote": "đoạn nguyên văn"}], "notes": "", "reviewed_by": ""}
```

- `expected_action`: `SUFFICIENT`, `PARTIAL`, `NEEDS_CLARIFICATION`, `INSUFFICIENT`, `CONFLICTING`, hoặc `ACCESS_DENIED`.
- `source_group`: chung cho mọi câu dùng cùng tài liệu, bản dịch, preprint, hoặc diễn đạt lại nhau. Một nhóm chỉ thuộc dev hoặc test. Câu không có nguồn dùng nhóm riêng.
- `file`: tính từ `Data/`. `version_id` để `null` cho đến khi có bảng `document_versions`, sau đó điền bù.
- Không lưu `chunk_id`: chunk đổi mỗi khi thử kích thước đoạn khác.

Các tên `task_type`, `reference_answer`, `notes`, `reviewed_by` và vị trí tệp là quy ước của skill này, chưa có trong đề cương. Nếu nhóm đã chốt schema khác, theo schema đó và sửa script tương ứng.

## Kiểm tra

```powershell
$env:PYTHONUTF8 = '1'
& 'C:/Users/daohu/anaconda3/envs/llm/python.exe' .claude/skills/rag-evaluation/scripts/validate_questions.py evaluation/questions/dev.jsonl --data Data
```

Script kiểm tra trường bắt buộc, ID và câu hỏi trùng, trích dẫn có đúng nằm trên trang đã ghi, nhóm nguồn lẫn giữa các split, và số câu còn thiếu. Chỉ truyền thêm `test.jsonl` khi cần kiểm tra lẫn nhóm giữa dev và test; script không in nội dung câu hỏi.

- `ERROR`: phải sửa. Nếu trích dẫn không khớp, mở lại trang; đừng cắt ngắn trích dẫn chỉ để qua bước kiểm tra.
- `WARN`: máy không tự xác minh được (bản scan, DOC/DOCX, chữ trích ra bị lỗi), cần người xem trang gốc.

Script chỉ xác nhận trích dẫn tồn tại. Trích dẫn có thật sự trả lời câu hỏi hay không vẫn phải đọc và đánh giá.
