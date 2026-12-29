"""Chạy nền việc đưa bản duyệt vào kho. Mỗi lúc chỉ một lượt; kho cũ vẫn phục vụ cho tới khi xong."""

import logging
import time
from threading import Lock, Thread

from fastapi import FastAPI

from backend.app.schemas import PublishState
from ingestion.publish import PublishError, publish
from retrieval.encoder import EncoderNotReady, tokenizer_file

logger = logging.getLogger("utt.publish")

_DONE = {
    "hybrid": "Đã cập nhật kho tìm kiếm.",
    "bm25": "Đã cập nhật kho tìm kiếm. Máy chủ đang chỉ tìm theo từ khóa; muốn tìm theo nghĩa thì "
    "chạy lại ingestion.embed.",
}


class Publisher:
    def __init__(self, app: FastAPI):
        self._app = app
        self._lock = Lock()
        self.state = PublishState(state="idle", message="")

    def start(self) -> None:
        """Đang chạy thì không làm gì thêm: người gọi theo dõi lượt đang chạy qua state."""
        with self._lock:
            if self.state.state == "running":
                return
            self.state = PublishState(state="running", message="Đang cập nhật kho tìm kiếm…")
        Thread(target=self._run, name="publish", daemon=True).start()

    def _run(self) -> None:
        settings, current = self._app.state.settings, self._app.state.retriever
        started = time.perf_counter()
        try:
            updated = publish(
                settings.data_dir, settings.corpus_dir, settings.reviews_dir, current, tokenizer_file()
            )
        except (PublishError, EncoderNotReady) as exc:
            logger.warning("Không cập nhật được kho: %s", exc)
            self.state = PublishState(state="failed", message=str(exc))
        except Exception:
            logger.exception("Lỗi khi cập nhật kho")
            self.state = PublishState(
                state="failed", message="Không cập nhật được kho. Kho cũ vẫn dùng được; xem log máy chủ."
            )
        else:
            self._app.state.retriever = updated
            logger.info("Đã chuyển sang %s sau %.0fs", updated.corpus.version, time.perf_counter() - started)
            self.state = PublishState(state="done", message=_DONE[updated.mode])
