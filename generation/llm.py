"""Gọi mô hình ngôn ngữ chạy cục bộ qua llama-server (NFR-08: không gọi dịch vụ ngoài).

Dùng http.client vì nó không đi qua proxy và không theo chuyển hướng, nên nội dung tài liệu không rời máy.
"""

import contextlib
import http.client
import json
import socket
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

# Cố định để hỏi lại cùng câu thì ra cùng kết quả khi đánh giá (NFR-05).
SAMPLING = {"temperature": 0.0, "seed": 42}


class ModelUnavailable(RuntimeError):
    """Không gọi được mô hình, hoặc mô hình trả về thứ không dùng được."""


class ModelTimeout(RuntimeError):
    """Mô hình chạy quá thời gian cho phép."""


class Cancelled(RuntimeError):
    """Người hỏi đã dừng hoặc rời trang."""


class StopSignal:
    """Để luồng khác dừng mô hình, kể cả khi đang chờ tới lượt hoặc chờ mô hình đọc prompt."""

    def __init__(self):
        self._lock = threading.Lock()
        self._sock: socket.socket | None = None
        self.is_set = False

    def attach(self, sock: socket.socket) -> None:
        with self._lock:
            self._sock = sock
        self.check()

    def check(self) -> None:
        if self.is_set:
            raise Cancelled

    def set(self) -> None:
        with self._lock:
            self.is_set = True
            if self._sock is not None:
                # llama-server thấy kết nối đóng thì bỏ câu này rồi đóng nốt phía nó, nên lệnh đọc đang chờ
                # ở luồng kia cũng kết thúc.
                with contextlib.suppress(OSError):
                    self._sock.shutdown(socket.SHUT_RDWR)


@dataclass(frozen=True)
class Reading:
    """Mô hình đang đọc prompt: đã đọc bao nhiêu trên tổng số token. Số thật do máy chủ báo."""

    done: int
    total: int


@dataclass(frozen=True)
class Text:
    piece: str


@dataclass(frozen=True)
class Stopped:
    """truncated: hết số token cho phép nên phần cuối có thể dở dang."""

    truncated: bool
    prompt_tokens: int
    output_tokens: int


class LanguageModel(Protocol):
    def version(self) -> str: ...

    def count_tokens(self, text: str) -> int: ...

    def stream(
        self, system: str, user: str, grammar: str, max_tokens: int, stop: StopSignal
    ) -> Iterator[Reading | Text | Stopped]: ...


class LlamaServer:
    def __init__(self, url: str, timeout: float):
        address = urlsplit(url)
        if address.hostname not in ("127.0.0.1", "localhost"):
            raise ValueError("Mô hình chỉ được chạy trên chính máy này.")
        self._host, self._port = "127.0.0.1", address.port
        self._timeout = timeout

    def version(self) -> str:
        models = self._json("GET", "/v1/models")
        try:
            return str(models["data"][0]["id"])
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelUnavailable("Máy chủ mô hình trả về dữ liệu lạ.") from exc

    def count_tokens(self, text: str) -> int:
        tokens = self._json("POST", "/tokenize", {"content": text}).get("tokens")
        if not isinstance(tokens, list):
            raise ModelUnavailable("Máy chủ mô hình trả về dữ liệu lạ.")
        return len(tokens)

    def stream(
        self, system: str, user: str, grammar: str, max_tokens: int, stop: StopSignal
    ) -> Iterator[Reading | Text | Stopped]:
        body = {
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "grammar": grammar,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
            "return_progress": True,
            "cache_prompt": True,
            **SAMPLING,
        }
        deadline = time.monotonic() + self._timeout
        connection = http.client.HTTPConnection(self._host, self._port, timeout=self._timeout)
        try:
            connection.connect()
            sock = connection.sock  # Giữ lại vì connection bỏ nó khi máy chủ báo sẽ đóng kết nối.
            stop.attach(sock)
            response = self._send(connection, "POST", "/v1/chat/completions", body)
            yield from _events(response, sock, deadline)
        except (OSError, http.client.HTTPException, ModelUnavailable) as exc:
            stop.check()
            if isinstance(exc, ModelUnavailable):
                raise
            if not isinstance(exc, TimeoutError):
                raise ModelUnavailable("Mất kết nối tới mô hình.") from exc
            raise ModelTimeout("Mô hình chạy quá thời gian cho phép.") from exc
        finally:
            connection.close()

    def _json(self, method: str, path: str, body: dict | None = None) -> dict:
        connection = http.client.HTTPConnection(self._host, self._port, timeout=10)
        try:
            data = json.loads(self._send(connection, method, path, body).read())
        except (OSError, http.client.HTTPException, ValueError) as exc:
            raise ModelUnavailable("Không kết nối được máy chủ mô hình.") from exc
        finally:
            connection.close()
        if not isinstance(data, dict):
            raise ModelUnavailable("Máy chủ mô hình trả về dữ liệu lạ.")
        return data

    @staticmethod
    def _send(connection, method: str, path: str, body: dict | None) -> http.client.HTTPResponse:
        payload = None if body is None else json.dumps(body).encode()
        connection.request(method, path, payload, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            # Không đưa nội dung trả về vào lỗi, vì có thể chứa lại câu hỏi hay đoạn tài liệu.
            raise ModelUnavailable(f"Máy chủ mô hình trả mã {response.status}.")
        return response


def _events(response, sock, deadline: float) -> Iterator[Reading | Text | Stopped]:
    reason = None
    usage = {}
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        sock.settimeout(remaining)
        line = response.readline()
        if not line:
            raise ModelUnavailable("Mô hình dừng giữa chừng.")
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            break
        try:
            event = json.loads(data)
            if "error" in event:
                raise ModelUnavailable("Mô hình báo lỗi khi đang sinh.")
            usage = event.get("usage") or usage
            if progress := event.get("prompt_progress"):
                yield Reading(int(progress["processed"]), int(progress["total"]))
            for choice in event.get("choices", []):
                if piece := (choice.get("delta") or {}).get("content"):
                    yield Text(piece)
                reason = choice.get("finish_reason") or reason
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ModelUnavailable("Mô hình trả về dữ liệu lạ.") from exc
    yield Stopped(
        truncated=reason != "stop",
        prompt_tokens=int(usage.get("prompt_tokens", 0)),
        output_tokens=int(usage.get("completion_tokens", 0)),
    )
