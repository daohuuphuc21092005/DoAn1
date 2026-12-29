from fastapi import APIRouter, Request

from backend.app.api.deps import UserDep
from backend.app.schemas import Health, Me

router = APIRouter()


@router.get("/health")
def health(request: Request) -> Health:
    """Máy chủ sống là 200; kho chưa sẵn sàng báo ở index_ready."""
    retriever = request.app.state.retriever
    return Health(
        status="ok",
        index_ready=retriever is not None,
        corpus_version=retriever.corpus.version if retriever else None,
    )


@router.get("/api/v1/me")
def me(user: UserDep) -> Me:
    """Để giao diện biết nên hiện mục nào. Quyền vẫn do từng route tự kiểm tra."""
    return Me(role=user.role)
