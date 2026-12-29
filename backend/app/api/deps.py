"""Phần dùng chung của các route: người dùng hiện tại, kho, cấu hình."""

import ipaddress
from typing import TYPE_CHECKING, Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request

from backend.app.catalog import Catalog
from backend.app.config import Settings
from backend.app.errors import ApiError
from ingestion.review import ReviewStore
from retrieval.access import User
from retrieval.service import Retriever

if TYPE_CHECKING:
    from backend.app.publisher import Publisher


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_retriever(request: Request) -> Retriever:
    retriever = request.app.state.retriever
    if retriever is None:
        raise ApiError(503, "INDEX_NOT_READY", "Kho tài liệu chưa sẵn sàng. Hãy thử lại sau.")
    return retriever


def get_current_user(request: Request) -> User:
    """Tạm lấy vai trò từ cấu hình máy chủ, không bao giờ từ dữ liệu client gửi lên.

    Ai kết nối được cũng mang vai trò này, nên từ chối mọi máy khác kể cả khi uvicorn
    bị chạy với --host 0.0.0.0. Bỏ phần này khi có đăng nhập (FR-25).
    """
    if not request.client or not _is_loopback(request.client.host):
        raise ApiError(403, "ACCESS_DENIED", "Bản thử chỉ dùng được trên chính máy chạy máy chủ.")
    return User("dev", request.app.state.settings.dev_role)


def require_admin(request: Request, user: Annotated[User, Depends(get_current_user)]) -> User:
    if user.role != "admin":
        raise ApiError(403, "ACCESS_DENIED", "Chức năng này chỉ dành cho quản trị viên.")
    # Chưa có phiên đăng nhập nên trang web khác mở trong cùng trình duyệt cũng gửi được yêu cầu tới đây.
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise ApiError(403, "ACCESS_DENIED", "Yêu cầu đến từ một trang web khác.")
    return user


def get_reviews(request: Request) -> ReviewStore:
    return request.app.state.reviews


def get_catalog(request: Request) -> Catalog:
    get_retriever(request)  # Thiếu catalog thì kho cũng chưa sẵn sàng.
    return request.app.state.catalog


def get_publisher(request: Request) -> "Publisher":
    return request.app.state.publisher


def _is_loopback(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


SettingsDep = Annotated[Settings, Depends(get_settings)]
RetrieverDep = Annotated[Retriever, Depends(get_retriever)]
UserDep = Annotated[User, Depends(get_current_user)]
AdminDep = Annotated[User, Depends(require_admin)]
CatalogDep = Annotated[Catalog, Depends(get_catalog)]
