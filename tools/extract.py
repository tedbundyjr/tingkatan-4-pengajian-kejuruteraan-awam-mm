#!/usr/bin/env python3
"""Extract chapter text slices for the Pengajian Kejuruteraan Awam Tingkatan 4 textbook PDF.

The textbook PDF has a usable text layer, so each page is read with
pdftotext -layout and cached in a chapter text file under /tmp/pka4.

Usage:
  python3 tools/extract.py --pdf "/path/to/T4 BT PKA - Pengajian Kejuruteraan Awam_Tingkatan 4 MPET.pdf"   # all chapters
  python3 tools/extract.py --chapter 1 --pdf "/path/to/book.pdf"
  python3 tools/extract.py --chapter 1 --out /tmp/pka4/custom.txt
"""
import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path("/tmp/pka4")


def page_text(pdf: str, pg: int) -> str:
    cached = WORK / "pages" / f"p-{pg:03d}.txt"
    if cached.exists():
        return cached.read_text(errors="replace")
    cached.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        ["pdftotext", "-f", str(pg), "-l", str(pg), "-layout", pdf, "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    cached.write_text(r.stdout, encoding="utf-8")
    return r.stdout


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chapter", type=int, default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--pdf", default=None, help="path to the textbook PDF (defaults to source_pdf in chapters.json)")
    args = ap.parse_args()

    cfg = json.loads((ROOT / "tools" / "chapters.json").read_text())
    pdf = args.pdf or cfg["source_pdf"]
    if not Path(pdf).exists():
        alt = ROOT / pdf
        if alt.exists():
            pdf = str(alt)
    if not Path(pdf).exists():
        raise SystemExit(f"PDF not found: {pdf} (pass --pdf)")
    WORK.mkdir(parents=True, exist_ok=True)
    chapters = cfg["chapters"]
    if args.chapter is not None:
        chapters = [c for c in chapters if c["chapter"] == args.chapter]
        if not chapters:
            raise SystemExit(f"unknown chapter {args.chapter}")

    for ch in chapters:
        a, b = ch["pages"]
        chunks = []
        for pg in range(a, b + 1):
            t = page_text(pdf, pg)
            chunks.append(f"===== PDF PAGE {pg} (buku m/s {pg - 8}) =====\n{t}")
        out = Path(args.out) if args.out else WORK / f"bab-{ch['chapter']:02d}.txt"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(chunks), encoding="utf-8")
        print(f"bab-{ch['chapter']:02d} pages {a}-{b} -> {out} ({out.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
