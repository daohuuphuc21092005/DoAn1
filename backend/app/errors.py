"""Một dạng lỗi chung cho mọi API: mã, thông báo tiếng Việt, request_id."""

from typing import Literal

from fastapi import Request
from fastapi.responses import JSONResponse

ErrorCode = Literal[
    "ACCESS_DENIED", "INDEX_NOT_READY", "INVALID_REQUEST", "OCR_REVIEW_REQUIRED", "SERVICE_UNAVAILABLE"
]


class ApiError(Exception):
    def __init__(self, http_status: int, code: ErrorCode, message: str):
        super().__init__(code)
        self.http_status = http_status
        self.code = code
        self.message = message


def document_unavailable() -> ApiError:
    """Dùng chung cho "không tồn tại" và "không có quyền", để không lộ tài liệu có trong kho."""
    return ApiError(404, "ACCESS_DENIED", "Không tìm thấy tài liệu hoặc bạn không có quyền xem.")


def error_response(request: Request, http_status: int, code: ErrorCode, message: str) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "request_id": request.state.request_id}}
    return JSONResponse(body, status_code=http_status)
