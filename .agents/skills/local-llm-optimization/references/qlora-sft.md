# QLoRA và SFT cho MD-01, MD-02

Đọc khi chuẩn bị dữ liệu, chạy thử hoặc huấn luyện. MD-03 không fine-tune.

## Điều kiện trước khi huấn luyện thật

Thiếu một mục thì báo BLOCKED; chỉ được chạy thử bằng dữ liệu giả.

1. Từng tài liệu nguồn có quyền **huấn luyện** ghi riêng. Quyền lập chỉ mục không đủ. Ở phiên bản cũ, bước này còn 100 tài liệu chờ duyệt và 0 được phép, nên chưa từng huấn luyện thật.
2. Tập SFT đã có người duyệt từng mẫu. Mẫu do mô hình sinh ra vẫn là bản nháp.
3. Chia train/validation theo nguồn **trước** khi viết câu hỏi. Không có câu hay nguồn nào của dev và test.
4. Đã chạy thử với đúng độ dài mẫu dự kiến và biết VRAM đỉnh.
5. Người dùng đồng ý tải trọng số và chạy tác vụ dài.

## Nhiệm vụ đề xuất (chưa chốt)

Trả lời tiếng Việt từ các đoạn bằng chứng cho sẵn: dùng đúng mã trích dẫn, giữ nguyên số liệu và điều kiện, từ chối khi bằng chứng không đủ. Đây là hành vi chatbot cần. Không dùng fine-tune để nhồi kiến thức trong kho: việc đó thuộc RAG, và kiến thức nằm trong trọng số thì không lọc quyền được.

## Cấu hình khởi đầu

Lấy từ cấu hình thử ở phiên bản cũ (`git show dc3af80:configs/training/qwen3_4b_sft.yaml`), chưa tối ưu cho hai mô hình này:

- NF4 4-bit, double quantization, tính toán **fp16**: GTX 1650 không hỗ trợ bf16, còn ví dụ trong tài liệu PEFT dùng `bfloat16`.
- `prepare_model_for_kbit_training`, gradient checkpointing, `use_cache=False`.
- LoRA rank 4, alpha 8, dropout 0.05 trên `q,k,v,o,gate,up,down_proj`. Mô hình nhỏ hơn có thể chịu rank 8 đến 16; tăng sau khi đo VRAM.
- Batch 1, tích lũy gradient 8, tối đa 512 token, learning rate 5e-5, seed 42.
- Nhãn `-100` cho phần system và user; loss tính cả token kết thúc lượt. Mẫu quá dài thì loại và đếm, không cắt ngầm.
- Fine-tune trên Safetensors, không phải GGUF.

Số đã đo duy nhất: Qwen3-4B, dữ liệu giả 29 token, VRAM đỉnh 4.038/4.095 MiB. Chưa có số nào cho 0.6B và 1.5B.

## GPU

GPU này từng tính sai mà không báo lỗi. Trước khi huấn luyện: chạy `git show dc3af80:scripts/check_gpu_math.py`, rồi so logits của mô hình gốc giữa CPU và GPU. Loss NaN, loss đứng yên hoặc lệch nhiều so với CPU thì dừng. Colab/Kaggle chỉ dùng khi quyền dữ liệu cho phép đưa lên.

## Đánh giá

- So mô hình gốc với chính nó có adapter: cùng prompt, cùng đoạn bằng chứng, cùng seed, cùng tham số sinh.
- MD-01, MD-02, MD-03 khác cả mô hình lẫn phương pháp. Bảng chung được phép, kết luận "QLoRA tốt hơn RAG" thì không.
- Chỉ số: groundedness, trích dẫn đúng, từ chối đúng, từ chối nhầm, tỷ lệ sai định dạng, token/s, VRAM. Loss giảm không phải bằng chứng câu trả lời tốt hơn.
- Chọn siêu tham số bằng validation, so cấu hình bằng dev. Test chỉ dùng ở tuần 11.

## Lưu lại mỗi lần chạy

Revision của mô hình, hash tập SFT, phiên bản thư viện, cấu hình, seed, loss theo bước, thời gian, VRAM đỉnh, hash adapter. Adapter và tập SFT không đưa vào Git.

Nguồn: [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B), [Qwen2.5-1.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct), [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [PEFT quantization](https://huggingface.co/docs/peft/developer_guides/quantization).
