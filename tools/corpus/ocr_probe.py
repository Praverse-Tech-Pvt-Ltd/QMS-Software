"""OCR / text-quality probe for the raw FDA corpus.

Answers: how good is the text we can get out of the PDFs, where does it fail, and does better
image preparation help?  Read-only on the raw files; writes only to --out (outside the repo).

Per sampled page it records
  * native text length (PDF text layer) and a quality score,
  * for pages with no usable text layer: Tesseract mean confidence and quality score for
    several variants (baseline = what the existing pipeline did; psm3; enhanced = deskew +
    adaptive threshold + 400 dpi).

Quality score = share of alphabetic tokens (>= 3 letters) that appear in a vocabulary built from
clean native-text pharma pages (guidance + warning letters). It is a proxy: close to 1.0 means
readable, below ~0.80 means a person would see garbage.

Usage:
    python tools/corpus/ocr_probe.py --src <raw folder> --manifest <manifest.json> --out <dir> [--n483 70 --nwl 20]
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_THREAD_LIMIT", "1")

import cv2
import fitz
import numpy as np
import pytesseract

TESS = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
if os.path.exists(TESS):
    pytesseract.pytesseract.tesseract_cmd = TESS

TOK = re.compile(r"[a-z]{3,}")
NATIVE_MIN_CHARS = 200
_VOCAB: set[str] = set()


def tokens(text: str) -> list[str]:
    return TOK.findall(text.lower())


def quality(text: str) -> float | None:
    t = tokens(text)
    if len(t) < 15:
        return None
    return sum(1 for w in t if w in _VOCAB) / len(t)


def init_worker(vocab: list[str]) -> None:
    global _VOCAB
    _VOCAB = set(vocab)


def render(page: fitz.Page, dpi: int) -> np.ndarray:
    pm = page.get_pixmap(dpi=dpi, colorspace=fitz.csGRAY)
    return np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width)


def deskew(img: np.ndarray) -> tuple[np.ndarray, float]:
    inv = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    pts = cv2.findNonZero(inv)
    if pts is None or len(pts) < 500:
        return img, 0.0
    ang = cv2.minAreaRect(pts)[-1]
    ang = -(90 + ang) if ang < -45 else -ang
    if abs(ang) < 0.3 or abs(ang) > 15:
        return img, 0.0
    h, w = img.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
    return cv2.warpAffine(img, m, (w, h), flags=cv2.INTER_CUBIC, borderValue=255), float(ang)


def enhance(img: np.ndarray) -> tuple[np.ndarray, float]:
    img, ang = deskew(img)
    img = cv2.fastNlMeansDenoising(img, None, 12, 7, 21)
    img = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 41, 15)
    return img, ang


def ocr(img: np.ndarray, psm: int) -> tuple[str, float]:
    d = pytesseract.image_to_data(img, lang="eng", config=f"--psm {psm}", output_type=pytesseract.Output.DICT)
    words, confs = [], []
    for w, c in zip(d["text"], d["conf"]):
        try:
            c = float(c)
        except ValueError:
            continue
        if w.strip() and c >= 0:
            words.append(w)
            confs.append(c)
    return " ".join(words), (sum(confs) / len(confs) if confs else 0.0)


def probe_doc(args: tuple[str, str, list[int], str]) -> list[dict]:
    path, rel, want, thumbs = args
    out = []
    try:
        doc = fitz.open(path)
    except Exception as e:  # noqa: BLE001
        return [{"doc": rel, "error": f"open: {e}"}]
    n = len(doc)
    pages = sorted({min(max(i if i >= 0 else n + i, 0), n - 1) for i in want})
    for pi in pages:
        pg = doc[pi]
        native = pg.get_text("text") or ""
        rec = {"doc": rel, "pages_total": n, "page": pi + 1, "native_chars": len(native.strip()),
               "images_on_page": len(pg.get_images())}
        if len(native.strip()) >= NATIVE_MIN_CHARS:
            rec["kind"] = "native"
            rec["native_q"] = quality(native)
        else:
            rec["kind"] = "scan"
            t0 = time.time()
            g300 = render(pg, 300)
            rec["px"] = list(g300.shape)
            txt, conf = ocr(g300, 6)
            rec["base"] = {"conf": round(conf, 1), "q": quality(txt), "words": len(txt.split())}
            txt3, conf3 = ocr(g300, 3)
            rec["psm3"] = {"conf": round(conf3, 1), "q": quality(txt3), "words": len(txt3.split())}
            g400 = render(pg, 400)
            enh, ang = enhance(g400)
            txte, confe = ocr(enh, 6)
            rec["enh"] = {"conf": round(confe, 1), "q": quality(txte), "words": len(txte.split()), "skew": round(ang, 2)}
            rec["secs"] = round(time.time() - t0, 1)
            rec["_sample"] = txt[:300]
            if thumbs:
                im = cv2.resize(g300, None, fx=0.45, fy=0.45, interpolation=cv2.INTER_AREA)
                name = re.sub(r"[^A-Za-z0-9]+", "_", rel)[-60:] + f"_p{pi + 1}.png"
                cv2.imwrite(os.path.join(thumbs, name), im)
                rec["thumb"] = name
        out.append(rec)
    return out


def build_vocab(src: Path, manifest: list[dict], rng: random.Random, n_docs: int = 260) -> list[str]:
    cands = [e for e in manifest if e["ext"] == "pdf" and e["collection"] in ("FDA guidance", "Warning Letter")]
    rng.shuffle(cands)
    cnt: Counter[str] = Counter()
    used = 0
    for e in cands:
        if used >= n_docs:
            break
        try:
            d = fitz.open(src / e["path"])
        except Exception:  # noqa: BLE001
            continue
        got = False
        for pi in range(min(len(d), 10)):
            t = d[pi].get_text("text") or ""
            if len(t.strip()) >= 800:
                cnt.update(tokens(t))
                got = True
        used += got
    vocab = [w for w, c in cnt.items() if c >= 2]
    print(f"vocab from {used} docs: {len(vocab)} words", flush=True)
    return vocab


def stratified(manifest: list[dict], coll: str, n: int, rng: random.Random) -> list[dict]:
    pool = [e for e in manifest if e["collection"] == coll and e["ext"] == "pdf"]
    groups: dict[str, list[dict]] = {}
    for e in pool:
        parts = e["path"].split("/")
        groups.setdefault("/".join(parts[1:3]) if len(parts) > 3 else parts[1] if len(parts) > 2 else "", []).append(e)
    keys = sorted(groups)
    out: list[dict] = []
    while len(out) < n and any(groups.values()):
        for k in keys:
            if groups[k] and len(out) < n:
                out.append(groups[k].pop(rng.randrange(len(groups[k]))))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--n483", type=int, default=70)
    ap.add_argument("--nwl", type=int, default=20)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if repo in a.out.resolve().parents:
        print("refusing to write inside the repo", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    thumbs = a.out / "thumbs"
    thumbs.mkdir(exist_ok=True)
    rng = random.Random(a.seed)
    manifest = json.loads(a.manifest.read_text(encoding="utf-8"))
    vocab = build_vocab(a.src, manifest, rng)
    (a.out / "vocab_size.txt").write_text(str(len(vocab)))

    sample = stratified(manifest, "FDA 483", a.n483, rng) + stratified(manifest, "Warning Letter", a.nwl, rng)
    jobs = [(str(a.src / e["path"]), e["path"], [0, 1, 2, -1], str(thumbs)) for e in sample]
    print(f"{len(jobs)} documents", flush=True)
    res: list[dict] = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=a.workers, initializer=init_worker, initargs=(vocab,)) as ex:
        for i, recs in enumerate(ex.map(probe_doc, jobs), 1):
            res.extend(recs)
            if i % 10 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} docs  {time.time() - t0:.0f}s", flush=True)
    with open(a.out / "pages.jsonl", "w", encoding="utf-8") as f:
        for r in res:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("done", a.out)
    return 0


if __name__ == "__main__":
    # Windows needs the guard for multiprocessing
    raise SystemExit(main())
