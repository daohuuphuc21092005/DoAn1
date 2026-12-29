"""Read-only inventory of a document folder. Standard library only."""
import argparse
import collections
import concurrent.futures
import csv
import hashlib
import json
import os
import re
import sys
import unicodedata

FIELDS = ["path", "folder", "ext", "size", "mtime_ns", "file_hash", "path_length", "status",
          "duplicate_of", "family_hint"]
HEADERS = {".pdf": b"%PDF-", ".doc": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", ".docx": b"PK\x03\x04"}
# OneDrive placeholders: OFFLINE, RECALL_ON_OPEN, RECALL_ON_DATA_ACCESS
CLOUD = 0x1000 | 0x40000 | 0x400000


def extended(path):
    """Absolute path that also works beyond 260 characters on Windows."""
    path = os.path.abspath(path)
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def scan(root):
    base = extended(root)

    def fail(error):
        raise error  # a folder that cannot be listed would make the total silently wrong

    for folder, _, names in os.walk(base, onerror=fail):
        for name in names:
            full = os.path.join(folder, name)
            yield full, os.path.relpath(full, base).replace(os.sep, "/")


def title_key(rel):
    """File title without source, year, accents and punctuation. Empty when too short to compare."""
    stem = os.path.splitext(rel.rsplit("/", 1)[-1])[0]
    stem = re.sub(r"^.*?\b(?:19|20)\d\d\s+-\s+", "", stem)
    stem = re.sub(r"\s*\(\d+\)$", "", stem).replace("đ", "d").replace("Đ", "D")
    stem = "".join(c for c in unicodedata.normalize("NFD", stem) if not unicodedata.combining(c))
    key = " ".join(re.findall(r"[^\W_]+", stem.casefold()))
    return key if len(key) >= 20 else ""


def inspect(full, rel, known, want_hash, hydrate):
    row = dict.fromkeys(FIELDS, "")
    ext = os.path.splitext(rel)[1].lower()
    row.update(path=rel, folder=rel.split("/", 1)[0] if "/" in rel else ".", ext=ext,
               path_length=len(full.removeprefix("\\\\?\\")))
    try:
        info = os.stat(full)
        row.update(size=info.st_size, mtime_ns=info.st_mtime_ns)
        if getattr(info, "st_file_attributes", 0) & CLOUD and not hydrate:
            row["status"] = "cloud_only"
            return row
        if not info.st_size:
            row["status"] = "empty"
            return row
        cached = known.get((rel, str(info.st_size), str(info.st_mtime_ns)))
        with open(full, "rb") as stream:
            head = stream.read(1024)
            magic = HEADERS.get(ext)
            # PDF readers accept a few bytes before the marker
            good = magic is None or (magic in head if ext == ".pdf" else head.startswith(magic))
            row["status"] = "ok" if good else "bad_header"
            if cached:
                row["file_hash"] = cached
            elif want_hash:
                digest = hashlib.sha256(head)
                while block := stream.read(1 << 20):
                    digest.update(block)
                row["file_hash"] = digest.hexdigest()
    except OSError as error:
        row["status"] = "unreadable"
        print(f"unreadable: {rel}: {error}", file=sys.stderr)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--expect", type=int, help="expected number of files")
    parser.add_argument("--no-hash", action="store_true")
    parser.add_argument("--rehash", action="store_true", help="ignore hashes from an earlier run")
    parser.add_argument("--hydrate", action="store_true", help="also read files that are only in the cloud")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    if not os.path.isdir(args.root):
        parser.error(f"not a folder: {args.root}")
    root, out = (os.path.normcase(os.path.realpath(p)) for p in (args.root, args.out))
    if out == root or out.startswith(root + os.sep):
        parser.error("--out must be outside --root: the source folder is read-only")

    target = os.path.join(args.out, "inventory.csv")
    known = {}
    if not args.rehash and os.path.exists(target):
        with open(target, encoding="utf-8-sig", newline="") as stream:
            known = {(r["path"], r["size"], r["mtime_ns"]): r["file_hash"]
                     for r in csv.DictReader(stream) if r["file_hash"]}

    files = sorted(scan(args.root), key=lambda item: item[1])
    with concurrent.futures.ThreadPoolExecutor(max(1, args.workers)) as pool:
        rows = list(pool.map(lambda f: inspect(*f, known, not args.no_hash, args.hydrate), files))

    by_hash, by_title = collections.defaultdict(list), collections.defaultdict(list)
    for row in rows:
        if row["file_hash"]:
            by_hash[row["file_hash"]].append(row)
    exact = [group for group in by_hash.values() if len(group) > 1]
    for group in exact:
        for row in group[1:]:
            row["duplicate_of"] = group[0]["path"]
    for row in rows:
        if not row["duplicate_of"] and (key := title_key(row["path"])):
            by_title[key].append(row)
    families = [group for group in by_title.values() if len(group) > 1]
    for group in families:
        hint = "f_" + hashlib.sha256(title_key(group[0]["path"]).encode()).hexdigest()[:10]
        for row in group:
            row["family_hint"] = hint

    os.makedirs(args.out, exist_ok=True)
    with open(target + ".tmp", "w", encoding="utf-8-sig", newline="") as stream:  # BOM: Excel shows Vietnamese
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(target + ".tmp", target)

    problems = [{"path": r["path"], "status": r["status"]} for r in rows if r["status"] != "ok"]
    summary = {
        "total": len(rows),
        "expected": args.expect,
        "matches_expected": None if args.expect is None else len(rows) == args.expect,
        "bytes": sum(r["size"] or 0 for r in rows),
        "hashed": sum(bool(r["file_hash"]) for r in rows),
        "paths_260_or_longer": sum(r["path_length"] >= 260 for r in rows),
        "by_ext": dict(collections.Counter(r["ext"] for r in rows).most_common()),
        "by_folder": dict(sorted(collections.Counter(r["folder"] for r in rows).items())),
        "problems": problems,
        "exact_duplicate_groups": [[r["path"] for r in g] for g in exact],
        "family_hint_groups": [[r["path"] for r in g] for g in families],
    }
    with open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8") as stream:
        json.dump(summary, stream, ensure_ascii=False, indent=2)

    print(f"files: {len(rows)} (expected: {args.expect})  hashed: {summary['hashed']}  "
          f"paths>=260: {summary['paths_260_or_longer']}")
    print("by ext:", summary["by_ext"])
    print("problems:", dict(collections.Counter(p["status"] for p in problems)) or "none")
    if summary["hashed"]:
        print(f"exact duplicates: {len(exact)} groups, {sum(len(g) - 1 for g in exact)} extra files")
    else:
        print("exact duplicates: not checked (no hashes)")
    print(f"possible same-title families: {len(families)} groups (need review)")
    print("written:", target)
    return 1 if problems or summary["matches_expected"] is False else 0


if __name__ == "__main__":
    sys.exit(main())
