---
name: vector-database
description: Dựng, lọc quyền, cập nhật và công bố chỉ mục FAISS khớp với PostgreSQL và BM25. Dùng khi làm chỉ mục vector, lỗi FAISS trên Windows, gỡ tài liệu khỏi chỉ mục, hoặc thiết kế corpus_version, index_version.
---

# Chỉ mục FAISS

FAISS chỉ giữ vector và số nguyên. Nội dung, quyền và phiên bản nằm ở PostgreSQL; mỗi lần tìm đều phải ghép hai bên.

## Loại chỉ mục

Bắt đầu với `IndexIDMap2(IndexFlatIP(dim))` trên vector đã chuẩn hóa. Kết quả chính xác nên so sánh BM25 với dense không bị nhiễu do xấp xỉ. Chỉ chuyển sang IVF/HNSW khi đo thấy độ trễ không đạt, và báo cáo phần recall mất đi. ID là số nguyên 64 bit, ánh xạ một-một với `chunk_id` trong database.

## Lọc quyền trong truy vấn

```python
sel = faiss.IDSelectorBatch(np.asarray(allowed_ids, dtype="int64"))
scores, ids = index.search(query, k, params=faiss.SearchParameters(sel=sel))
```

Đã thử với faiss-cpu 1.15.1 trên máy này: kết quả khớp với tính trực tiếp trên tập được phép. Tìm trước rồi lọc sau thì sai: trong phép thử với tập được phép nhỏ, cả 10 kết quả đều bị loại.

- Khi số đoạn được phép ít hơn `k`, FAISS điền ID `-1`. Phải bỏ các ID này.
- Danh sách được phép rỗng thì trả về rỗng ngay, không gọi tìm kiếm không lọc.
- Áp cùng một tập được phép cho nhánh BM25.

## Đường dẫn trên Windows

`faiss.write_index` lỗi "could not open" khi đường dẫn có dấu tiếng Việt. Ghi qua bytes:

```python
Path(p).write_bytes(faiss.serialize_index(index).tobytes())
index = faiss.deserialize_index(np.frombuffer(Path(p).read_bytes(), dtype="uint8"))
```

## Công bố

BM25, FAISS và bảng `chunks` phải thuộc cùng một `corpus_version`. Dựng vào thư mục mới, kiểm tra, rồi đổi con trỏ phiên bản đang dùng trong một bước. Không ghi đè chỉ mục đang phục vụ. Giữ bản trước để quay lại.

Kiểm tra trước khi công bố: số ID ở ba nơi bằng nhau và cùng tập; hash tệp khớp manifest; vài truy vấn mẫu cho kết quả đúng. Khởi động mà phiên bản không khớp thì trả `INDEX_NOT_READY`.

## Thu hồi quyền và gỡ tài liệu

Có hiệu lực ngay nhờ bộ lọc quyền lấy từ database ở mỗi truy vấn, không chờ dựng lại chỉ mục. Sau đó mới dọn vật lý trong FAISS (`remove_ids`), BM25, cache. Test: tài liệu đã gỡ không xuất hiện ở nhánh nào và không mở được tệp (FR-05).

Chỉ mục không đưa vào Git.
