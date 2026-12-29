"""Quy tắc ai được xem tài liệu nào. Mọi đường tới nội dung đều phải gọi can_view."""

from dataclasses import dataclass
from typing import Literal

from retrieval.corpus import Document

Role = Literal["student", "lecturer", "admin"]

POLICY_INTERNAL = "internal"  # Đã xác nhận: mọi tài khoản nội bộ được xem.
POLICY_RESTRICTED = "restricted"  # Đã xem xét và không mở; chỉ quản trị viên thấy.
POLICY_UNVERIFIED = "unverified"  # Chưa ai xác nhận quyền dùng.

STATUS_APPROVED = "approved"
STATUS_PENDING = "pending"


@dataclass(frozen=True)
class User:
    user_id: str
    role: Role


def can_view(user: User, document: Document) -> bool:
    """Mặc định từ chối. Quản trị viên xem được bản chưa duyệt vì chính họ là người duyệt."""
    if user.role == "admin":
        return True
    return document.access_policy == POLICY_INTERNAL and document.verification_status == STATUS_APPROVED
