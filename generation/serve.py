"""Chạy Qwen3-4B bằng llama-server, chỉ nghe trên chính máy này.

    python -m generation.serve

Cần UTT_LLAMA_SERVER (đường dẫn llama-server) và UTT_LLM_MODEL (tệp GGUF).
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from retrieval.files import file_sha256

# bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF, bản Q4_K_M. Đổi tệp thì đổi cả hai dòng và đo lại.
MODEL_ID = "Qwen3-4B-Instruct-2507-Q4_K_M"
MODEL_SHA256 = "2fde00ce69dd4899c70d020845e2638353015bba0fdf161b3eb965f2bca4464e"
CONTEXT = 4096


def command(server: Path, model: Path, port: int, threads: int) -> list[str]:
    return [
        str(server),
        *("--model", str(model), "--alias", MODEL_ID),
        *("--host", "127.0.0.1", "--port", str(port)),
        # Mặc định llama-server cho mọi trang web đang mở trong trình duyệt gọi vào và đọc kết quả.
        *("--cors-origins", "localhost"),
        *("--ctx-size", str(CONTEXT), "--parallel", "1", "--threads", str(threads)),
        # Đọc từng 256 token (khoảng 5 giây) để giữa hai lần còn báo tiến độ và nhận lệnh dừng.
        *("--batch-size", "256"),
        # Mặc định là ánh xạ cả tệp rồi giữ thêm một bản đã xếp lại cho CPU: 4,8 GB RAM thay vì 3,0 GB.
        *("--load-mode", "none"),
        # GPU trên máy phát triển từng tính sai, xem CLAUDE.md.
        *("--device", "none", "--gpu-layers", "0"),
        # Bộ nhớ đệm prompt mặc định tới 8 GB. Không ghi câu hỏi hay đoạn tài liệu ra đâu (NFR-03).
        *("--cache-ram", "0", "--no-slots", "--no-webui", "--offline", "--log-verbosity", "1"),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy mô hình viết câu trả lời trên máy này.")
    parser.add_argument("--server", type=Path, default=os.environ.get("UTT_LLAMA_SERVER"))
    parser.add_argument("--model", type=Path, default=os.environ.get("UTT_LLM_MODEL"))
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--threads", type=int, default=6)
    args = parser.parse_args()
    for name, path in (("UTT_LLAMA_SERVER", args.server), ("UTT_LLM_MODEL", args.model)):
        if path is None or not Path(path).is_file():
            sys.exit(f"Chưa có tệp cho {name}. Xem README.md, mục chạy mô hình.")
    if file_sha256(Path(args.model)) != MODEL_SHA256:
        sys.exit("Tệp mô hình không đúng bản đã đo. Tải lại hoặc sửa MODEL_SHA256 rồi đo lại.")
    print(f"{MODEL_ID}: http://127.0.0.1:{args.port}, Ctrl+C để dừng", flush=True)
    sys.exit(subprocess.call(command(args.server, args.model, args.port, args.threads)))


if __name__ == "__main__":
    main()
