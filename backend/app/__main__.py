"""Chạy máy chủ: python -m backend.app"""

import logging

import uvicorn

from backend.app.config import Settings
from backend.app.main import create_app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings()
    # access_log của uvicorn ghi cả query, tức cả từ khóa tìm kiếm (NFR-03).
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, access_log=False)


if __name__ == "__main__":
    main()
