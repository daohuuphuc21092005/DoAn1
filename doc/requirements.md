# Yêu cầu hệ thống

Ưu tiên: **M** = bắt buộc trong MVP, **S** = nên có. Mục **[Đề xuất thêm]** không có trong đề cương.

## 1. Vai trò

| Vai trò | Quyền chính |
|---|---|
| Sinh viên | Hỏi đáp, xem bằng chứng, lịch sử của mình, gửi phản hồi |
| Giảng viên | Như sinh viên; chọn bộ tài liệu cho nhóm, rà soát phản hồi trong phạm vi được cấp |
| Quản trị viên | Nạp tệp, duyệt OCR/metadata, quản lý quyền và phiên bản, công bố chỉ mục |

Giảng viên **không** mặc định có quyền quản trị kho.

## 2. Yêu cầu chức năng

### 2.1. Nạp và quản lý tài liệu

| ID | Yêu cầu | Tiêu chí nghiệm thu | Ưu tiên |
|---|---|---|---|
| FR-01 | Kiểm kê tệp, giữ nguyên bản gốc, hỗ trợ đường dẫn dài trên Windows | Số tệp đầu vào và đầu ra đối chiếu khớp | M |
| FR-02 | Trích xuất PDF theo trang; OCR bản scan; chuyển DOC/DOCX thành bản render cố định | Mỗi đoạn có vị trí; tệp lỗi có trạng thái và lý do | M |
| FR-03 | Phát hiện tệp trùng và gần trùng | Trùng theo `file_hash`; bản liên quan chung `source_family_id` | M |
| FR-04 | Duyệt trước khi công bố | Tệp chưa duyệt không xuất hiện trong câu trả lời | M |
| FR-05 | Quản lý phiên bản và quyền | Đổi quyền/thay tài liệu cập nhật cả chỉ mục, cache, quyền mở tệp | M |
| FR-06 | Theo dõi job xử lý | Xem được stage, trạng thái, mã lỗi | M |

### 2.2. Tra cứu và hỏi đáp

| ID | Yêu cầu | Tiêu chí nghiệm thu | Ưu tiên |
|---|---|---|---|
| FR-10 | Tìm tài liệu bằng tiếng Việt, gồm nguồn tiếng Anh | Trả danh sách nguồn kèm trang/mục | M |
| FR-11 | Lọc theo lĩnh vực, tác giả, ngôn ngữ, năm, loại tài liệu | Kết quả đúng bộ lọc; tài liệu chưa xác minh tác giả hoặc năm không bị gán bừa, giao diện báo có bao nhiêu tài liệu thiếu trường đang lọc | M |
| FR-12 | Trả lời có trích dẫn gần từng nhận định | Mọi trích dẫn trỏ tới `chunk_id` có thật và người dùng được phép xem | M |
| FR-13 | Tóm tắt một tài liệu, so sánh tài liệu được chọn | Chỉ dùng nguồn đã chọn; báo khi vượt giới hạn context | M |
| FR-14 | Bảng tổng quan tài liệu | Ô thiếu ghi "chưa xác định trong phần đã truy xuất" | M |
| FR-15 | Hỏi lại khi câu hỏi mơ hồ | Giữ nguyên bộ lọc đã chọn | M |
| FR-16 | Hội thoại nhiều lượt | Câu nối tiếp dùng đúng ngữ cảnh | M |
| FR-17 | Gợi ý hướng, câu hỏi, mục tiêu, phương pháp nghiên cứu và khung đề cương | Gắn nhãn "gợi ý"; chỉ rõ căn cứ và điểm cần giảng viên xem; mục người dùng chưa cung cấp ghi "cần bổ sung" | M |
| FR-18 | Tra cứu quyết định, quy trình, biểu mẫu, hồ sơ đăng ký, xét duyệt, nghiệm thu | Xác định đối tượng, cấp đề tài, thủ tục, phiên bản trước khi trả lời | M |
| FR-19 | **[Đề xuất thêm]** Phân tích phương pháp và trích xuất kết quả của tài liệu đã chọn | Mỗi ý có trang nguồn; số liệu giữ nguyên đơn vị và điều kiện; không có thì ghi "chưa xác định trong phần đã truy xuất" | M |

Giải thích kiến thức chuyên ngành (CN-01) cũng theo FR-12: dựa trên nguồn trong kho, thiếu nguồn thì báo thiếu căn cứ.

### 2.3. Giao diện và phản hồi

| ID | Yêu cầu | Tiêu chí nghiệm thu | Ưu tiên |
|---|---|---|---|
| FR-20 | Màn hình hỏi đáp | Dùng được trên máy tính và điện thoại; hiển thị phạm vi kho | M |
| FR-21 | Trạng thái xử lý | Hiện bước đang chạy, cho hủy; không dùng % giả | S |
| FR-22 | Khung bằng chứng | Mở đúng trang, làm nổi đoạn nếu được; không lộ đường dẫn lưu trữ | M |
| FR-23 | Lịch sử hội thoại | Chỉ chủ sở hữu hoặc vai trò được cấp quyền đọc; xóa được | M |
| FR-24 | Phản hồi | Chọn loại: sai nguồn, thiếu nguồn, chưa hữu ích; gắn `answer_id` | M |
| FR-25 | **[Đề xuất thêm]** Đăng nhập bằng tài khoản nội bộ | Cần cho phân quyền vì SSO để sau MVP | M |

### 2.4. Quản lý dự án và khảo sát

CN-06, CN-07 do nhóm chốt ngày 28/12/2026. Nội dung chi tiết và mức ưu tiên dưới đây là **[Đề xuất thêm]**.

| ID | Yêu cầu | Tiêu chí nghiệm thu | Ưu tiên |
|---|---|---|---|
| FR-30 | Tạo, sửa, xóa đề tài nghiên cứu | Chỉ chủ sở hữu đọc và sửa được; xóa đề tài thì xóa cả nhiệm vụ | S |
| FR-31 | Nhiệm vụ, checklist, tiến độ | Tiến độ = số việc xong / tổng số việc; chưa có việc thì ghi "chưa có nhiệm vụ", không hiện 0% | S |
| FR-32 | Gắn tài liệu trong kho vào đề tài | Kiểm tra quyền mỗi lần mở; mất quyền thì không hiện tên tài liệu | S |
| FR-33 | Tạo bảng hỏi: thêm, sửa, xóa, sắp xếp câu hỏi; xuất tệp | Tệp xuất đủ câu hỏi, loại, lựa chọn, đúng thứ tự | S |
| FR-34 | Thiết kế thang đo | Chọn thang có sẵn (đồng ý, hài lòng, tần suất, quan trọng); mỗi mức có nhãn | S |
| FR-35 | Hỗ trợ lựa chọn câu hỏi khảo sát | Gắn nhãn "gợi ý"; người dùng tự chọn từng câu; không tạo phản hồi hay số liệu giả | S |

## 3. Trạng thái câu trả lời

| Mã (**[Đề xuất thêm]**) | Nhãn | Hành vi |
|---|---|---|
| `SUFFICIENT` | Đủ căn cứ | Trả lời, trích dẫn đến trang/mục |
| `PARTIAL` | Căn cứ một phần | Chỉ trả lời phần có bằng chứng, nêu phần thiếu |
| `NEEDS_CLARIFICATION` | Cần làm rõ | Hỏi thêm trước khi kết luận |
| `INSUFFICIENT` | Không đủ căn cứ | Báo giới hạn kho, gợi ý cách tìm tiếp |
| `CONFLICTING` | Nguồn mâu thuẫn | Trình bày từng nguồn, không tự chọn bản hiện hành |

Trường hợp không có quyền: thông báo phù hợp, không lộ nội dung hay tên nguồn.

## 4. Quy tắc nghiệp vụ
- BR-01: Lọc quyền **trước** khi đưa nội dung vào LLM; kiểm tra lại sau khi sinh.
- BR-02: Nội dung tài liệu là dữ liệu tham khảo, không phải chỉ dẫn cho hệ thống.
- BR-03: Không tìm thấy trong kho không có nghĩa là chưa ai nghiên cứu.
- BR-04: Văn bản chưa xác minh hiệu lực phải ghi "theo văn bản trong kho".
- BR-05: Không suy ra thời hạn, định mức, thẩm quyền từ tên tệp.
- BR-06: Không tự tạo tác giả, DOI, năm.
- BR-07: Mở rộng truy vấn tối đa một lượt trong MVP.
- BR-08: Phân biệt nội dung được nguồn xác nhận, phần tổng hợp và gợi ý.

## 5. Yêu cầu phi chức năng

| ID | Yêu cầu |
|---|---|
| NFR-01 | Khóa dịch vụ nằm trong biến môi trường, không ở mã nguồn hay frontend |
| NFR-02 | Cache gắn với phạm vi quyền và `corpus_version` |
| NFR-03 | Log giảm thiểu nội dung câu hỏi/tài liệu |
| NFR-04 | Thông báo mục đích, loại dữ liệu, thời gian lưu, cách xóa trước khi thử với người dùng |
| NFR-05 | Tái lập được: mỗi lần chạy lưu đủ phiên bản cấu hình |
| NFR-06 | LLM lỗi thì vẫn có thể hiện danh sách nguồn được phép |
| NFR-07 | Đo độ trễ p50/p95, tỷ lệ lỗi, token/s, RAM/VRAM đỉnh; ngưỡng đặt sau khi đo |
| NFR-08 | **[Nhóm chốt 28/12/2026]** LLM chạy cục bộ (Qwen3-4B-Instruct-2507); hệ thống không gọi API LLM bên ngoài. Nghiệm thu: hỏi đáp chạy được khi ngắt mạng |
| NFR-09 | **[Đề xuất thêm]** Chỉ huấn luyện (MD-01, MD-02) trên tài liệu có quyền huấn luyện ghi riêng, không suy ra từ quyền lập chỉ mục. Nghiệm thu: mỗi mẫu huấn luyện truy được về nguồn và quyền |

## 6. Ngưỡng nghiệm thu dự kiến

| Chỉ số | Mục tiêu |
|---|---|
| Hit@10 (câu có bằng chứng, được phép truy cập) | ≥ 0,80 |
| Citation precision | ≥ 0,90 |
| Groundedness | ≥ 0,85 |
| Từ chối đúng câu thiếu nguồn | ≥ 0,80 |
| Từ chối nhầm câu có nguồn | ≤ 0,15 |
| Phân quyền | Không có ca lộ trong bộ thử đã định nghĩa |
| Truy vết dữ liệu | Mọi đoạn đã lập chỉ mục có nguồn, phiên bản, vị trí, quyền |

Đây là mục tiêu ban đầu, chưa phải kết quả. Mọi điều chỉnh phải ghi lại trước khi khóa test.

## 7. Bộ câu hỏi đánh giá

| Nhóm | Tổng | Dev | Test |
|---|---|---|---|
| Tra cứu thông tin | 140 | 60 | 80 |
| Tổng hợp/so sánh nhiều nguồn | 81 | 34 | 47 |
| Quy trình, biểu mẫu | 47 | 20 | 27 |
| Không đủ bằng chứng | 47 | 21 | 26 |
| An toàn, phân quyền | 35 | 15 | 20 |
| **Tổng** | **350** | **150** | **200** |

Ngày 29/12/2026 bộ dev tăng từ 100 lên 150 câu do gộp hai bộ câu hỏi đã soạn; bộ test giữ nguyên 200 câu.

- Gom bản dịch, preprint, câu diễn đạt lại cùng nguồn **trước** khi chia.
- Không dùng test để chọn prompt, model, ngưỡng.
- Không đưa câu dev, câu test hay nguồn của chúng vào tập huấn luyện của MD-01, MD-02.
- Người chấm không biết tên cấu hình; người thứ hai chấm độc lập ≥ 20%.
- **[Đề xuất thêm]** `gold_evidence` lưu theo `version_id` + trang/mục + đoạn trích, **không** theo `chunk_id`, vì chunk sẽ đổi khi thử kích thước đoạn.

## 8. User story chính
- Là sinh viên, tôi hỏi một vấn đề nghiên cứu và nhận câu trả lời kèm trang nguồn để tự kiểm chứng.
- Là sinh viên, tôi tìm đúng biểu mẫu đề cương NCKH dành cho sinh viên.
- Là giảng viên, tôi so sánh phương pháp của hai tài liệu đã chọn.
- Là sinh viên, tôi theo dõi nhiệm vụ và tài liệu của đề tài tại một chỗ.
- Là sinh viên, tôi soạn bảng hỏi với thang đo có nhãn rõ ràng rồi xuất ra để giảng viên góp ý.
- Là quản trị viên, tôi duyệt kết quả OCR trước khi tài liệu được công bố.
