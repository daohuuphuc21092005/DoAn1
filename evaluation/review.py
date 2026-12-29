"""Phiếu để người duyệt xem từng câu hỏi cạnh trang nguồn, rồi ghi tên người duyệt vào bộ câu hỏi.

    python -m evaluation.review make --split dev     # tạo artifacts/review/dev.html, mở bằng Chrome hoặc Edge
    python -m evaluation.review apply KET_QUA.json   # ghi reviewed_by cho các câu được chấm Đúng

Chỉ người thật quyết định: chương trình không tự duyệt câu nào. Câu đã sửa sau khi duyệt thì phải duyệt lại.
Phiếu chứa câu hỏi và đường dẫn tài liệu nên chỉ ghi vào artifacts/ (không vào Git). Phiếu của bộ test chỉ
dành cho người duyệt, không mở khi đang tinh chỉnh hệ thống.
"""

import argparse
import hashlib
import json
from pathlib import Path

from ingestion.paths import WORD_SUFFIXES, rendered_file
from retrieval.files import file_sha256

FOLDER = Path(__file__).parent
QUESTIONS = FOLDER / "questions"
SPLITS = ("dev", "test")


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def fingerprint(row: dict) -> str:
    """Đổi khi bất cứ phần nào của câu hỏi đổi, trừ chính tên người duyệt."""
    content = {key: value for key, value in row.items() if key != "reviewed_by"}
    return hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def source_link(file: str, page: int, data_dir: Path, cache_dir: Path) -> str | None:
    """Địa chỉ mở đúng trang trong trình duyệt. None khi không có tệp hoặc tệp Word chưa chuyển sang PDF."""
    path = (data_dir / file).resolve()
    if path.is_file() and path.suffix.lower() in WORD_SUFFIXES:
        path = rendered_file(cache_dir, file_sha256(path)).resolve()
    return f"{path.as_uri()}#page={page}" if path.is_file() else None


def make_sheet(rows: list[dict], split: str, data_dir: Path, cache_dir: Path) -> str:
    items = []
    for row in rows:
        sources = [
            {**source, "link": source_link(source["file"], source["page"], data_dir, cache_dir)}
            for source in row["gold_evidence"]
        ]
        items.append({**row, "gold_evidence": sources, "fingerprint": fingerprint(row)})
    # "<" trong câu hỏi không được đóng thẻ script.
    data = json.dumps({"split": split, "items": items}, ensure_ascii=False).replace("<", "\\u003c")
    return (FOLDER / "review.html").read_text(encoding="utf-8").replace("__DATA__", data)


def apply_review(rows: list[dict], result: dict) -> tuple[list[dict], dict[str, list[str]]]:
    """Trả bộ câu hỏi mới và mã câu theo kết quả. Câu cần sửa thì bỏ tên người duyệt cũ, nếu có."""
    reviewer = result["reviewer"].strip()
    if not reviewer:
        raise ValueError("Kết quả duyệt chưa có tên người duyệt.")
    known = {row["question_id"]: row for row in rows}
    names: dict[str, str] = {}
    outcome: dict[str, list[str]] = {"approved": [], "needs_fix": [], "changed": []}
    for decision in result["decisions"]:
        question_id, verdict = decision["question_id"], decision["verdict"]
        if verdict not in ("approved", "needs_fix"):
            raise ValueError(f"Kết quả không hợp lệ ở câu {question_id}: {verdict}")
        row = known.get(question_id)
        if row is None or fingerprint(row) != decision["fingerprint"]:
            outcome["changed"].append(question_id)
            continue
        outcome[verdict].append(question_id)
        names[question_id] = reviewer if verdict == "approved" else ""
    updated = [{**row, "reviewed_by": names.get(row["question_id"], row["reviewed_by"])} for row in rows]
    return updated, outcome


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make", help="tạo phiếu duyệt")
    make.add_argument("--split", choices=SPLITS, default="dev")
    make.add_argument("--data-dir", type=Path, default=Path("Data"))
    make.add_argument("--corpus-dir", type=Path, default=Path("artifacts/corpus"))
    make.add_argument("--output-dir", type=Path, default=Path("artifacts/review"))
    apply = commands.add_parser("apply", help="ghi kết quả duyệt vào bộ câu hỏi")
    apply.add_argument("result", type=Path)
    args = parser.parse_args()

    if args.command == "make":
        rows = load(QUESTIONS / f"{args.split}.jsonl")
        sheet = make_sheet(rows, args.split, args.data_dir, args.corpus_dir / "pages")
        args.output_dir.mkdir(parents=True, exist_ok=True)
        output = args.output_dir / f"{args.split}.html"
        output.write_text(sheet, encoding="utf-8", newline="\n")
        print(f"Đã tạo {output} với {len(rows)} câu. Mở bằng Chrome hoặc Edge.")
        return

    result = json.loads(args.result.read_text(encoding="utf-8"))
    if result["split"] not in SPLITS:
        raise SystemExit(f"Không có bộ câu hỏi {result['split']}.")
    path = QUESTIONS / f"{result['split']}.jsonl"
    updated, outcome = apply_review(load(path), result)
    lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in updated)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(lines, encoding="utf-8", newline="\n")
    temporary.replace(path)
    print(f"Đã ghi {len(outcome['approved'])} câu đúng, người duyệt: {result['reviewer'].strip()}.")
    # Chỉ in mã câu, không in nội dung hay ghi chú: có thể là câu test.
    print(f"Cần sửa {len(outcome['needs_fix'])} câu: {', '.join(outcome['needs_fix']) or 'không có'}")
    print(f"Bỏ qua {len(outcome['changed'])} câu đã đổi từ lúc tạo phiếu: {', '.join(outcome['changed'])}")
    print(f"Tổng đã duyệt: {sum(bool(row['reviewed_by']) for row in updated)}/{len(updated)}")


if __name__ == "__main__":
    main()
