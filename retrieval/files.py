"""Việc chung với tệp lớn."""

import hashlib
from pathlib import Path


def file_sha256(path: Path) -> str:
    """Băm theo từng khối, không nạp cả tệp vào RAM."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while block := file.read(1 << 22):
            digest.update(block)
    return digest.hexdigest()
