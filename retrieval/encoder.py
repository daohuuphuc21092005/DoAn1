"""Đổi văn bản thành vector bằng BAAI/bge-m3, chạy hoàn toàn trên máy này.

Tải mô hình một lần (khoảng 2,2 GB từ huggingface.co, vào thư mục đệm của Hugging Face):

    python -m retrieval.encoder

Lý do chọn và số đo: doc/adr/0002-tim-kiem-lai-bge-m3-faiss.md.
"""

from pathlib import Path
from typing import Protocol

import numpy as np

ENCODER_ID = "BAAI/bge-m3"
ENCODER_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
MAX_TOKENS = 512  # Mô hình nhận tới 8192, nhưng đoạn đã được chia vừa 512 để chạy nhanh.
# Đổi mô hình, độ dài hay cách gộp token thì đổi chuỗi này, để không dùng lẫn vector cũ.
ENCODER_VERSION = f"bge-m3-{ENCODER_REVISION[:12]}-len{MAX_TOKENS}-cls1"
# Dưới mức cosine này thì coi như đoạn không liên quan tới câu hỏi. Chỉ đúng với bge-m3; chọn trên bộ câu thử
# (evaluation/scope.py), phải chọn lại khi có bộ dev hoặc khi đổi mô hình.
MIN_SIMILARITY = 0.54
_FILES = ["config.json", "pytorch_model.bin", "*token*", "sentencepiece.bpe.model"]


class EncoderNotReady(Exception):
    """Máy này chưa có thư viện hoặc chưa tải mô hình."""


class Encoder(Protocol):
    min_similarity: float

    def encode_query(self, text: str) -> np.ndarray: ...

    def encode_passages(self, texts: list[str]) -> np.ndarray: ...


class BgeM3Encoder:
    min_similarity = MIN_SIMILARITY

    def __init__(self, device: str = "cpu"):
        try:
            import torch  # Nạp chậm, nên chỉ nạp khi thật sự cần encoder.
            from transformers import AutoModel, AutoTokenizer

            # local_files_only: máy chủ và bước lập chỉ mục không bao giờ tự kết nối ra ngoài.
            options = {"revision": ENCODER_REVISION, "local_files_only": True}
            self._tokenizer = AutoTokenizer.from_pretrained(ENCODER_ID, **options)
            model = AutoModel.from_pretrained(ENCODER_ID, dtype=torch.float32, **options)
        except (ImportError, OSError) as exc:
            raise EncoderNotReady(_HELP) from exc
        self._torch = torch
        self._device = device
        self._model = model.eval().to(device)

    def encode_query(self, text: str) -> np.ndarray:
        return self._encode([text])[0]  # bge-m3 không cần tiền tố cho câu hỏi hay đoạn văn.

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts)

    def count_truncated(self, texts: list[str]) -> int:
        """Số đoạn vượt MAX_TOKENS, tức bị encoder bỏ mất phần cuối."""
        # Từng nhóm nhỏ: tách từ cả kho trong một lượt tốn vài GB RAM.
        return sum(
            len(ids) > MAX_TOKENS
            for start in range(0, len(texts), 1000)
            for ids in self._tokenizer(texts[start : start + 1000])["input_ids"]
        )

    def _encode(self, texts: list[str]) -> np.ndarray:
        torch = self._torch
        batch = self._tokenizer(
            texts, padding=True, truncation=True, max_length=MAX_TOKENS, return_tensors="pt"
        ).to(self._device)
        with torch.inference_mode():
            first_token = self._model(**batch).last_hidden_state[:, 0]
            return torch.nn.functional.normalize(first_token.float(), dim=1).cpu().numpy()


def tokenizer_file() -> Path:
    from huggingface_hub import hf_hub_download

    try:
        return Path(
            hf_hub_download(ENCODER_ID, "tokenizer.json", revision=ENCODER_REVISION, local_files_only=True)
        )
    except OSError as exc:
        raise EncoderNotReady(_HELP) from exc


_HELP = "Chưa có mô hình tìm theo nghĩa. Tải bằng: python -m retrieval.encoder"


if __name__ == "__main__":
    from huggingface_hub import snapshot_download

    print(snapshot_download(ENCODER_ID, revision=ENCODER_REVISION, allow_patterns=_FILES))
