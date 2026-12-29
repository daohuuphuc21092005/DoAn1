"""Cấu hình đọc từ biến môi trường (tiền tố UTT_) hoặc tệp .env. Mẫu: .env.example."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from retrieval.access import Role
from retrieval.service import Mode


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="UTT_",
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    # Chưa có đăng nhập nên chỉ cho nghe trên chính máy này.
    host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    data_dir: Path = Path("Data")
    corpus_dir: Path = Path("artifacts/corpus")
    # Bản sửa chữ OCR của người duyệt. Không dựng lại được, nên để ngoài corpus_dir.
    reviews_dir: Path = Path("artifacts/reviews")
    evidence_limit: int = Field(default=8, ge=1, le=30)
    # hybrid: từ khóa và nghĩa, cần mô hình cùng chỉ mục vector. bm25: chỉ từ khóa.
    retrieval_mode: Mode = "hybrid"
    # Máy chủ mô hình viết câu trả lời (python -m generation.serve). Để trống thì chỉ tìm nguồn.
    # Chỉ nhận địa chỉ trên chính máy này: nội dung tài liệu không được gửi ra ngoài (NFR-08).
    llm_url: str | None = Field(default=None, pattern=r"^http://(127\.0\.0\.1|localhost):\d{1,5}$")
    # Tối đa bao nhiêu giây cho một câu trả lời, kể cả lúc chờ câu trước viết xong.
    llm_timeout: float = Field(default=300, gt=0, le=3600)
    # Vai trò của người dùng thử, thay cho đăng nhập (FR-25). Mặc định là vai trò ít quyền nhất.
    dev_role: Role = "student"
