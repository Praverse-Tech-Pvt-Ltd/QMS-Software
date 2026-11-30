"""D0 - audit and manifest of the raw FDA corpus.

Walks the raw folder, records size / extension / collection for every file, SHA-256
hashes each one (streamed, multi-threaded), finds exact duplicates, reads the failed-download
list, and writes:

    <out>/manifest.json      one entry per file (never committed to git)
    <out>/d0_summary.json    counts per collection / extension, duplicates, failures
    <out>/d0_summary.md      the same, readable

Usage:
    python tools/corpus/d0_manifest.py --src "<raw folder>" --out "<output folder>"

The raw folder is only read, never modified. The output folder must NOT be inside the repo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

CHUNK = 4 * 1024 * 1024
ERRORS_FILE = "___All_Errors.txt"


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def scan(src: Path) -> list[dict]:
    entries = []
    for dirpath, _dirs, files in os.walk(src):
        for name in files:
            p = Path(dirpath) / name
            rel = p.relative_to(src)
            st = p.stat()
            entries.append(
                {
                    "path": rel.as_posix(),
                    "collection": rel.parts[0] if len(rel.parts) > 1 else "(root)",
                    "ext": p.suffix.lower().lstrip(".") or "(none)",
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime, timezone.utc).isoformat(),
                }
            )
    entries.sort(key=lambda e: e["path"])
    return entries


def hash_all(src: Path, entries: list[dict], workers: int) -> None:
    total = len(entries)
    done = 0
    t0 = time.time()

    def work(e: dict) -> None:
        try:
            e["sha256"] = sha256_of(str(src / e["path"]))
        except OSError as exc:  # unreadable file: record, never skip silently
            e["sha256"] = None
            e["error"] = f"{type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for _ in ex.map(work, entries):
            done += 1
            if done % 500 == 0 or done == total:
                rate = done / max(time.time() - t0, 1e-9)
                print(f"  hashed {done}/{total}  ({rate:.0f} files/s)", flush=True)


def parse_errors(src: Path) -> dict:
    """Read ___All_Errors.txt. Format is unknown, so keep the raw lines and a best-effort count."""
    p = src / ERRORS_FILE
    if not p.exists():
        return {"present": False}
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    urls = [ln for ln in lines if re.search(r"https?://", ln)]
    return {
        "present": True,
        "non_empty_lines": len(lines),
        "lines_with_url": len(urls),
        "sample": lines[:5],
    }


def summarise(entries: list[dict], errors: dict, src: Path) -> dict:
    by_coll: dict[str, dict] = defaultdict(lambda: {"files": 0, "bytes": 0, "ext": Counter()})
    for e in entries:
        c = by_coll[e["collection"]]
        c["files"] += 1
        c["bytes"] += e["size"]
        c["ext"][e["ext"]] += 1

    groups: dict[str, list[str]] = defaultdict(list)
    for e in entries:
        if e.get("sha256"):
            groups[e["sha256"]].append(e["path"])
    dups = {h: ps for h, ps in groups.items() if len(ps) > 1}
    dup_extra_files = sum(len(ps) - 1 for ps in dups.values())
    size_by_path = {e["path"]: e["size"] for e in entries}
    dup_extra_bytes = sum(size_by_path[ps[0]] * (len(ps) - 1) for ps in dups.values())

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": str(src),
        "total_files": len(entries),
        "total_bytes": sum(e["size"] for e in entries),
        "unreadable": [e["path"] for e in entries if e.get("error")],
        "zero_byte": [e["path"] for e in entries if e["size"] == 0],
        "collections": {
            k: {"files": v["files"], "bytes": v["bytes"], "ext": dict(v["ext"].most_common())}
            for k, v in sorted(by_coll.items())
        },
        "duplicates": {
            "groups": len(dups),
            "extra_files": dup_extra_files,
            "extra_bytes": dup_extra_bytes,
            "examples": [ps for ps in list(dups.values())[:10]],
        },
        "download_errors": errors,
    }


def write_md(s: dict, path: Path) -> None:
    gb = lambda b: f"{b / 1024**3:.2f} GB"  # noqa: E731
    out = [
        "# D0 manifest summary",
        "",
        f"Generated: {s['generated_utc']}",
        f"Source: `{s['source']}`",
        f"**{s['total_files']:,} files, {gb(s['total_bytes'])}**",
        "",
        "| Collection | Files | Size | Extensions |",
        "|---|---:|---:|---|",
    ]
    for k, v in s["collections"].items():
        ext = ", ".join(f"{e}:{n}" for e, n in list(v["ext"].items())[:6])
        out.append(f"| {k} | {v['files']:,} | {gb(v['bytes'])} | {ext} |")
    d = s["duplicates"]
    out += [
        "",
        f"Exact duplicates: {d['groups']:,} groups, {d['extra_files']:,} redundant files, {gb(d['extra_bytes'])} reclaimable.",
        f"Zero-byte files: {len(s['zero_byte'])}. Unreadable files: {len(s['unreadable'])}.",
        "",
        "Download errors file: " + json.dumps(s["download_errors"], ensure_ascii=False),
    ]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--no-hash", action="store_true", help="inventory only (fast); duplicates not computed")
    a = ap.parse_args()

    src, out = a.src.resolve(), a.out.resolve()
    if not src.is_dir():
        print(f"source not found: {src}", file=sys.stderr)
        return 2
    repo_root = Path(__file__).resolve().parents[2]
    if repo_root in out.parents or out == repo_root:
        print("refusing to write the manifest inside the repository (corpus data never goes in git)", file=sys.stderr)
        return 2
    out.mkdir(parents=True, exist_ok=True)

    print("scanning ...", flush=True)
    entries = scan(src)
    print(f"  {len(entries)} files", flush=True)
    if not a.no_hash:
        print("hashing ...", flush=True)
        hash_all(src, entries, a.workers)

    errors = parse_errors(src)
    summary = summarise(entries, errors, src)
    (out / "manifest.json").write_text(json.dumps(entries, indent=1), encoding="utf-8")
    (out / "d0_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    write_md(summary, out / "d0_summary.md")
    print(f"done -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
