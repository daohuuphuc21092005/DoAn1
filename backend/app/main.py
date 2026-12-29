"""Ghép ứng dụng: nạp kho, gắn request_id, đổi lỗi về một dạng, phục vụ giao diện tĩnh."""

import logging
import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.app.api import access, admin, chat, documents, health
from backend.app.catalog import Catalog
from backend.app.config import Settings
from backend.app.errors import ApiError, error_response
from backend.app.publisher import Publisher
from generation.llm import LlamaServer
from ingestion.review import ReviewStore
from retrieval.corpus import CorpusNotReady, load_corpus
from retrieval.decisions import DecisionStore, DecisionsUnreadable
from retrieval.dense import DenseIndexNotReady, load_dense
from retrieval.encoder import BgeM3Encoder, EncoderNotReady
from retrieval.service import Retriever

ROOT = Path(__file__).resolve().parents[2]
logger = logging.getLogger("utt.api")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    # Trang /docs mặc định tải mã từ CDN bên ngoài, nên tắt.
    app = FastAPI(title="UTT Research AI", docs_url=None, redoc_url=None)
    app.state.settings = settings
    app.state.reviews = ReviewStore(settings.reviews_dir)
    app.state.catalog = _load_catalog(settings, app.state.reviews)
    app.state.retriever = _load_retriever(settings, app.state.catalog) if app.state.catalog else None
    app.state.publisher = Publisher(app)
    # Mô hình viết từng câu một; quá số này thì báo bận thay vì để mọi người chờ mãi.
    app.state.model_places = threading.BoundedSemaphore(4)
    app.state.model = LlamaServer(settings.llm_url, settings.llm_timeout) if settings.llm_url else None

    _add_error_handlers(app)
    app.middleware("http")(_trace_request)
    # Chặn trang web lạ trỏ tên miền của nó về 127.0.0.1 để đọc kho (DNS rebinding).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    for module in (health, chat, documents, admin, access):
        app.include_router(module.router)
    app.add_api_route("/", lambda: RedirectResponse("/frontend/"), include_in_schema=False)
    app.mount("/frontend", StaticFiles(directory=ROOT / "frontend", html=True))
    app.mount("/assets", StaticFiles(directory=ROOT / "assets"))
    return app


def _load_catalog(settings: Settings, reviews: ReviewStore) -> Catalog | None:
    """Không đọc được quyết định về quyền thì không phục vụ, vì có thể mở nhầm tài liệu đã bị thu hồi."""
    try:
        return Catalog(DecisionStore(settings.reviews_dir / "access.jsonl"), reviews)
    except DecisionsUnreadable as exc:
        logger.error("Chưa phục vụ được: %s", exc)
        return None


def _load_retriever(settings: Settings, catalog: Catalog) -> Retriever | None:
    """Thiếu phần nào của chế độ đã chọn thì báo chưa sẵn sàng, không lặng lẽ hạ xuống chỉ tìm từ khóa."""
    try:
        corpus = load_corpus(settings.corpus_dir)
        dense = None
        if settings.retrieval_mode == "hybrid":
            dense = load_dense(settings.corpus_dir, corpus.version, list(corpus.chunks), BgeM3Encoder())
        retriever = Retriever(corpus, dense, catalog.resolve)
    except (CorpusNotReady, DenseIndexNotReady, EncoderNotReady) as exc:
        logger.warning("Kho chưa sẵn sàng: %s", exc)
        return None
    logger.info("Đã nạp %s: %d đoạn, chế độ %s", corpus.version, len(corpus.chunks), settings.retrieval_mode)
    return retriever


async def _trace_request(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception("request_id=%s lỗi chưa xử lý", request.state.request_id)
        response = error_response(request, 500, "SERVICE_UNAVAILABLE", "Máy chủ gặp lỗi. Hãy thử lại sau.")
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    # Chỉ ghi đường dẫn, không ghi query hay nội dung câu hỏi (NFR-03).
    logger.info(
        "request_id=%s %s %s %d %.0fms",
        request.state.request_id,
        request.method,
        request.url.path,
        response.status_code,
        (time.perf_counter() - started) * 1000,
    )
    return response


def _add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def on_api_error(request: Request, exc: ApiError):
        return error_response(request, exc.http_status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def on_invalid(request: Request, exc: RequestValidationError):
        fields = sorted({".".join(str(part) for part in error["loc"][1:]) for error in exc.errors()} - {""})
        detail = f" Kiểm tra lại: {', '.join(fields)}." if fields else ""
        return error_response(request, 422, "INVALID_REQUEST", "Dữ liệu gửi lên không hợp lệ." + detail)

    @app.exception_handler(HTTPException)
    async def on_http_error(request: Request, exc: HTTPException):
        message = "Không tìm thấy địa chỉ này." if exc.status_code == 404 else "Yêu cầu không hợp lệ."
        return error_response(request, exc.status_code, "INVALID_REQUEST", message)
