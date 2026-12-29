"""Quyết định của người duyệt về quyền dùng từng tài liệu, ghi nối vào một tệp JSONL.

Để ngoài kho nên có hiệu lực ngay, không phải dựng lại chỉ mục, và dựng lại kho không làm mất. Khóa là hash
của tệp gốc: tệp được thay bằng bản khác thì phải xác nhận lại. Mỗi thay đổi là một dòng mới, dòng cũ giữ
nguyên để biết ai đã quyết định gì, lúc nào, dựa vào đâu. Chỉ dùng với một tiến trình máy chủ; lý do và giới
hạn: doc/adr/0004-quyen-tai-lieu-de-ngoai-kho.md.
"""

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock


class DecisionsUnreadable(Exception):
    """Tệp quyết định bị hỏng. Không được coi như chưa có quyết định nào, vì sẽ bỏ sót lần thu hồi quyền."""


@dataclass(frozen=True)
class Decision:
    file_hash: str
    storage_key: str  # Để người đọc tệp này biết là tài liệu nào; chương trình không dùng.
    access_policy: str
    basis: str  # Căn cứ: công văn, giấy phép, người cho phép.
    # Quyền huấn luyện mô hình ghi riêng, không suy ra từ quyền xem (NFR-09).
    may_train: bool
    # Đã có người mở xem và thấy nội dung đúng. Không dùng cho bản scan, vì bản scan duyệt ở ReviewStore.
    content_checked: bool
    decided_by: str
    decided_at: str


class DecisionStore:
    def __init__(self, path: Path):
        self._path = path
        self._lock = Lock()
        self._current: dict[str, Decision] = {}
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
            decisions = [Decision(**json.loads(line)) for line in lines]
        except FileNotFoundError:
            return
        except (OSError, ValueError, TypeError) as exc:
            raise DecisionsUnreadable(f"Không đọc được {path.name}: {type(exc).__name__}") from exc
        self._current = {decision.file_hash: decision for decision in decisions}

    def get(self, file_hash: str) -> Decision | None:
        return self._current.get(file_hash)

    def record(self, decisions: Iterable[Decision]) -> None:
        """Ghi xong xuống đĩa rồi mới có hiệu lực, và ghi được tất cả hoặc không ghi gì."""
        decisions = list(decisions)
        added = "".join(json.dumps(asdict(decision), ensure_ascii=False) + "\n" for decision in decisions)
        with self._lock:
            before = self._path.read_bytes() if self._path.exists() else b""
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self._path.with_suffix(".tmp")
            temporary.write_bytes(before + added.encode("utf-8"))
            temporary.replace(self._path)
            # Thay cả dict để lượt tìm đang chạy không thấy trạng thái dở dang.
            self._current = {**self._current, **{decision.file_hash: decision for decision in decisions}}
