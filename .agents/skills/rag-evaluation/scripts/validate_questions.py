"""Check evaluation questions (JSONL) and confirm quotes against PDF pages. Needs pypdf."""
import argparse
import collections
import functools
import json
import logging
import os
import re
import sys
import unicodedata

TARGETS = {
    "dev": {"lookup": 40, "synthesis": 23, "procedure": 13, "no_evidence": 14, "safety": 10},
    "test": {"lookup": 80, "synthesis": 47, "procedure": 27, "no_evidence": 26, "safety": 20},
}
NEEDS_EVIDENCE = {"SUFFICIENT", "PARTIAL", "CONFLICTING"}
ACTIONS = NEEDS_EVIDENCE | {"NEEDS_CLARIFICATION", "INSUFFICIENT", "ACCESS_DENIED"}
TEXT_FIELDS = ("question_id", "split", "task_type", "question", "expected_action", "source_group")
MIN_QUOTE = 15  # shorter quotes match almost any page


def extended(path):
    path = os.path.abspath(path)
    return "\\\\?\\" + path if os.name == "nt" and not path.startswith("\\\\") else path


def squash(text):
    """Compare letters and digits only: PDF text differs in spacing, hyphens and line breaks."""
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


@functools.lru_cache(maxsize=8)
def reader(path):
    from pypdf import PdfReader
    return PdfReader(extended(path))


@functools.lru_cache(maxsize=256)
def page_text(path, number):
    return squash(reader(path).pages[number - 1].extract_text() or "")


def check_evidence(item, data):
    """Return (level, message), or None when the quote is confirmed."""
    if not isinstance(item, dict):
        return "ERROR", "evidence must be an object"
    if "chunk_id" in item:
        return "ERROR", "evidence must not use chunk_id"
    file, page, quote = item.get("file"), item.get("page"), item.get("quote")
    if not isinstance(file, str) or not file or not isinstance(quote, str) or not quote.strip():
        return "ERROR", "evidence needs file and quote"
    root = os.path.realpath(data)
    path = os.path.realpath(os.path.join(root, file))
    if os.path.normcase(os.path.commonpath([root, path])) != os.path.normcase(root):
        return "ERROR", "evidence file is outside the data folder"
    if not os.path.isfile(extended(path)):
        return "ERROR", f"file not found: {file}"
    if type(page) is not int or page < 1:
        return "ERROR", "page must be a whole number from 1"
    needle = squash(quote)
    if len(needle) < MIN_QUOTE:
        return "ERROR", f"quote is too short to identify a passage: {quote!r}"
    if not path.lower().endswith(".pdf"):
        return "WARN", f"not a PDF, check by hand: {file}"
    if item.get("needs_ocr"):
        return "WARN", f"scanned page, check by hand: {file} p.{page}"
    try:
        count = len(reader(path).pages)
        if page > count:
            return "ERROR", f"page {page} does not exist ({count} pages): {file}"
        text = page_text(path, page)
        if needle in text:
            return None
        if len(text) < 50:
            return "WARN", f"page has no usable text layer, check by hand: {file} p.{page}"
        for other in (page - 1, page + 1):
            if 1 <= other <= count and needle in page_text(path, other):
                return "ERROR", f"quote is on page {other}, not {page}: {file}"
    except ImportError:
        raise
    except Exception as error:  # pypdf raises many types on damaged files
        return "WARN", f"cannot read PDF ({type(error).__name__}), check by hand: {file}"
    return "ERROR", f"quote not found on page {page}: {file}"


def check_question(row, data):
    found = [("ERROR", f"missing {f}") for f in TEXT_FIELDS
             if not isinstance(row.get(f), str) or not row[f].strip()]
    if found:
        return found
    if row["split"] not in TARGETS:
        found.append(("ERROR", f"unknown split {row['split']!r}"))
    if row["task_type"] not in TARGETS["dev"]:
        found.append(("ERROR", f"unknown task_type {row['task_type']!r}"))
    if row["expected_action"] not in ACTIONS:
        found.append(("ERROR", f"unknown expected_action {row['expected_action']!r}"))
    evidence = row.get("gold_evidence")
    if not isinstance(evidence, list):
        return found + [("ERROR", "gold_evidence must be a list")]
    if row["expected_action"] in NEEDS_EVIDENCE and not evidence:
        found.append(("ERROR", f"{row['expected_action']} needs gold_evidence"))
    if row["expected_action"] in NEEDS_EVIDENCE and not str(row.get("reference_answer") or "").strip():
        found.append(("ERROR", "missing reference_answer"))
    if row["expected_action"] == "INSUFFICIENT" and evidence:
        found.append(("ERROR", "INSUFFICIENT must not have gold_evidence"))
    if row["task_type"] == "synthesis" and row["expected_action"] in NEEDS_EVIDENCE:
        if len({e.get("file") for e in evidence if isinstance(e, dict)}) < 2:
            found.append(("ERROR", "synthesis needs evidence from two different files"))
    if row["task_type"] == "no_evidence" and not str(row.get("notes") or "").strip():
        found.append(("WARN", "describe in notes how the corpus was searched"))
    return found + [result for e in evidence if (result := check_evidence(e, data))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--data", default="Data")
    args = parser.parse_args()
    if not os.path.isdir(args.data):
        parser.error(f"not a folder: {args.data}")
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)

    totals, counts, reviewed = collections.Counter(), collections.Counter(), collections.Counter()
    ids, texts = {}, {}
    group_splits, file_splits = collections.defaultdict(set), collections.defaultdict(set)

    def report(level, where, message):
        totals[level] += 1
        print(f"{level} {where}: {message}")

    for name in args.files:
        with open(name, encoding="utf-8-sig") as stream:
            lines = [(n, line) for n, line in enumerate(stream, 1) if line.strip()]
        if not lines:
            report("ERROR", os.path.basename(name), "no questions in file")
        for number, line in lines:
            where = f"{os.path.basename(name)}:{number}"
            try:
                row = json.loads(line)
            except ValueError as error:
                report("ERROR", where, f"invalid JSON: {error}")
                continue
            if not isinstance(row, dict):
                report("ERROR", where, "each line must be an object")
                continue
            where += f" {row.get('question_id', '')}"
            for level, message in check_question(row, args.data):
                report(level, where, message)
            for seen, value, label in ((ids, row.get("question_id"), "question_id"),
                                       (texts, squash(str(row.get("question") or "")), "question text")):
                if value and str(value) in seen:
                    report("ERROR", where, f"same {label} as {seen[str(value)]}")
                elif value:
                    seen[str(value)] = where
            split = str(row.get("split"))
            counts[split, str(row.get("task_type"))] += 1
            reviewed[split] += bool(str(row.get("reviewed_by") or "").strip())
            if row.get("source_group"):
                group_splits[str(row["source_group"])].add(split)
            evidence = row.get("gold_evidence")
            for item in evidence if isinstance(evidence, list) else []:
                if isinstance(item, dict) and item.get("file"):
                    file_splits[str(item["file"])].add(split)

    for label, table in (("source_group", group_splits), ("evidence file", file_splits)):
        for key, splits in table.items():
            if len(splits) > 1:
                report("ERROR", "split", f"{label} {key!r} is used in {sorted(splits)}")

    for split, targets in TARGETS.items():
        have = {task: counts[split, task] for task in targets}
        if any(have.values()):
            print(f"\n{split}: {sum(have.values())}/{sum(targets.values())} questions, {reviewed[split]} reviewed")
            for task, target in targets.items():
                print(f"  {task:<12} {have[task]}/{target}")
    print(f"\n{totals['ERROR']} errors, {totals['WARN']} warnings")
    return 1 if totals["ERROR"] else 0


if __name__ == "__main__":
    sys.exit(main())
