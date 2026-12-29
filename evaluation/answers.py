"""Hỏi thử máy chủ đang chạy và lưu câu trả lời để người đọc chấm.

    python -m evaluation.answers --kind near --limit 8

Phép thử nhanh, KHÔNG phải bộ dev hay test: câu hỏi do AI viết, chưa có người kiểm duyệt. Chỉ đếm được trạng
thái, trích dẫn đúng tài liệu, con số ghi trước (bộ table) và thời gian; câu trả lời đúng hay sai phải do
người đối chiếu với trang nguồn.
Kết quả chứa nội dung tài liệu nên chỉ ghi vào artifacts/ (không vào Git).
"""

import argparse
import json
import re
import statistics
import time
import urllib.request
from pathlib import Path

FOLDER = Path(__file__).parent
# Bỏ qua proxy của hệ thống: câu hỏi và nội dung tài liệu không được rời máy (NFR-08).
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
KINDS = ("source", "regulation", "table", "near", "offtopic", "in_scope")


def questions(kind: str, split: str | None) -> list[dict]:
    """source: 48 câu biết trước tài liệu. regulation: 10 câu biết trước trang. table: 26 câu về bảng quy đổi
    giờ chuẩn, nơi nhiều dòng gần giống nhau, biết trước cả con số đúng. Còn lại: theo phạm vi kho.
    """
    names = {"source": "pilot_questions", "regulation": "pilot_regulations", "table": "pilot_tables"}
    path = FOLDER / f"{names.get(kind, 'pilot_scope')}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return [row for row in rows if row.get("kind", kind) == kind and split in (None, row.get("split"))]


def ask(url: str, question: str) -> dict:
    body = json.dumps({"question": question}).encode()
    request = urllib.request.Request(f"{url}/api/v1/chat", body, {"Content-Type": "application/json"})
    with OPENER.open(request) as response:
        return json.load(response)


def cites_expected(row: dict, reply: dict) -> bool | None:
    """Có ý nào dẫn đúng tài liệu (và đúng trang, nếu biết) hay không. None: không biết trước đáp án."""
    if "document_id" not in row and "title" not in row:
        return None
    cited = {claim["chunk_id"] for claim in reply["answer"] or []}
    return any(
        item["chunk_id"] in cited
        and (item["document_id"] == row.get("document_id") or item["source_name"] == row.get("title"))
        and item["page"] in row.get("pages", [item["page"]])
        for item in reply["evidence"]
    )


def has_expected_number(row: dict, reply: dict) -> bool | None:
    """Có ý nào nêu đúng con số cần tìm hay không. None: câu không ghi trước con số."""
    if "expect" not in row:
        return None
    wanted = re.compile(rf"(?<![\d/,]){re.escape(row['expect'])}(?![\d/]|,\d)")
    return any(wanted.search(re.sub(r"(?<=\d)\.(?=\d{3})", "", c["text"])) for c in reply["answer"] or [])


def main() -> None:
    parser = argparse.ArgumentParser(description="Hỏi thử và lưu câu trả lời để chấm.")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--kind", choices=KINDS, required=True)
    parser.add_argument("--split", choices=("tune", "check"))
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument(
        "--every", type=int, default=1, help="Lấy cách quãng, để không chỉ thử các câu đầu tệp."
    )
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts/answers"))
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"{args.kind}-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
    statuses: dict[str, int] = {}
    seconds, right, numbers = [], [], []
    with output.open("w", encoding="utf-8", newline="\n") as file:
        for row in questions(args.kind, args.split)[:: args.every][: args.limit]:
            started = time.perf_counter()
            reply = ask(args.url, row["question"])
            seconds.append(time.perf_counter() - started)
            result = reply["generation_error"] or reply["status"]
            statuses[result] = statuses.get(result, 0) + 1
            if (correct := cites_expected(row, reply)) is not None:
                right.append(correct)
            file.write(json.dumps({**row, "seconds": seconds[-1], "reply": reply}, ensure_ascii=False) + "\n")
            file.flush()
            if (number := has_expected_number(row, reply)) is not None:
                numbers.append(number)
            mark = {None: "", True: "đúng", False: "sai"}
            note = f"(số {mark[number]}, cần {row['expect']})" if number is not None else ""
            print(f"{seconds[-1]:5.0f}s {result:<13} {mark[correct]:<5} {row['question']} {note}", flush=True)
    print(f"{args.kind}: {statuses}, trung vị {statistics.median(seconds):.0f} giây, lưu ở {output}")
    if right:
        print(f"Dẫn đúng tài liệu: {sum(right)}/{len(right)}")
    if numbers:
        print(f"Nêu đúng con số: {sum(numbers)}/{len(numbers)}")


if __name__ == "__main__":
    main()
