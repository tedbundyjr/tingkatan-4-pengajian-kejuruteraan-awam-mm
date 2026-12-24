#!/usr/bin/env python3
"""Generate black-and-white print-optimised HTML + PDF for each chapter.

Reads  bab-<nn>-<slug>/bab-<nn>-<slug>-print.html
Writes bab-<nn>-<slug>/bab-<nn>-<slug>-print-bw.html and -print-bw.pdf

Usage:
  python3 tools/make_bw.py              # all chapters
  python3 tools/make_bw.py bab-01       # chapters matching a substring

The B&W version keeps the exact same layout and page count as the colour print
pack but replaces colour fills with a toner-friendly grayscale hierarchy:
solid black root, dark-gray branch bars, white leaf cards with gray borders,
black text and gray connectors. No pale colour tints are printed.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

BW_CSS = """<style>
/* Black & white print overrides */
body { color: #000000; }
.page-header { color: #111111; border-bottom-color: #999999; }
.page-header .right { color: #333333; }
.page-footer { color: #333333; }
.rev-card { border-color: #999999; border-top: 3px solid #000000; }
.rev-card h3 { color: #000000; }
.gloss-term, .gloss-def, .compare h4 { color: #000000; }
.gloss-term::after { color: #555555; }
</style>"""

OVERFLOW_JS = r"""
() => {
  const pages = [...document.querySelectorAll('.page')];
  const out = [];
  for (const pg of pages) {
    const issues = [];
    if (pg.scrollHeight > pg.clientHeight + 1) issues.push(`scrollHeight ${pg.scrollHeight} > ${pg.clientHeight}`);
    if (pg.scrollWidth > pg.clientWidth + 1) issues.push(`scrollWidth ${pg.scrollWidth} > ${pg.clientWidth}`);
    const main = pg.querySelector('.page-main');
    const mr = main.getBoundingClientRect();
    for (const el of main.querySelectorAll('rect, text, path, circle')) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.right > mr.right + 1 || r.left < mr.left - 1 || r.bottom > mr.bottom + 1 || r.top < mr.top - 1) {
        issues.push(`${el.tagName} outside main: ${Math.round(r.left)},${Math.round(r.top)} -> ${Math.round(r.right)},${Math.round(r.bottom)}`);
      }
    }
    if (pg.classList.contains('rev-page')) {
      for (const col of pg.querySelectorAll('.rev-col')) {
        const last = col.lastElementChild;
        if (last && last.getBoundingClientRect().bottom > mr.bottom + 1) issues.push('revision column overflow');
      }
    }
    out.push({page: Number(pg.dataset.page), issues: [...new Set(issues)].slice(0, 8)});
  }
  return out;
}
"""


def to_bw(doc: str) -> str:
    # Revision cards: accent colour -> black
    doc = re.sub(r'(<section class="rev-card" style="--c:)#[0-9A-Fa-f]{6}(")', r"\1#000000\2", doc)

    def rect_repl(m: re.Match) -> str:
        tag = m.group(0)
        if 'rx="12"' in tag or 'rx="9"' in tag:  # root card (overview / detail)
            return re.sub(r'fill="[^"]*"', 'fill="#000000"', tag)
        if 'rx="7"' in tag:  # branch bar
            return re.sub(r'fill="[^"]*"', 'fill="#2B2B2B"', tag)
        if 'stroke-width="0.8"' in tag:  # leaf card
            tag = re.sub(r'fill="[^"]*"', 'fill="#FFFFFF"', tag)
            tag = re.sub(r'stroke="[^"]*"', 'stroke="#8C8C8C"', tag)
            return tag.replace('stroke-width="0.8"', 'stroke-width="0.9"')
        if 'stroke-width="1.2"' in tag:  # group card (if present)
            tag = re.sub(r'fill="[^"]*"', 'fill="#EFEFEF"', tag)
            tag = re.sub(r'stroke="[^"]*"', 'stroke="#4D4D4D"', tag)
            return tag
        return tag

    doc = re.sub(r"<rect[^>]*/>", rect_repl, doc)

    def circle_repl(m: re.Match) -> str:
        tag = m.group(0)
        tag = re.sub(r'fill="[^"]*"', 'fill="#2B2B2B"', tag)
        tag = re.sub(r'fill-opacity="[^"]*"', 'fill-opacity="1"', tag)
        return tag

    doc = re.sub(r"<circle[^>]*/>", circle_repl, doc)

    def path_repl(m: re.Match) -> str:
        tag = m.group(0)
        tag = re.sub(r'stroke="[^"]*"', 'stroke="#555555"', tag)
        tag = re.sub(r'stroke-opacity="[^"]*"', 'stroke-opacity="0.8"', tag)
        return tag

    doc = re.sub(r"<path[^>]*/>", path_repl, doc)

    def text_repl(m: re.Match) -> str:
        tag = m.group(0)
        fm = re.search(r'fill="([^"]*)"', tag)
        if not fm:
            return tag
        fill = fm.group(1).upper()
        if fill == "#FFFFFF":
            new = "#FFFFFF"
        elif fill == "#CBD5E1":
            new = "#E0E0E0"
        else:
            new = "#000000"
        return tag.replace(f'fill="{fm.group(1)}"', f'fill="{new}"', 1)

    doc = re.sub(r"<text[^>]*>", text_repl, doc)
    doc = doc.replace("</head>", BW_CSS + "\n</head>")
    return doc


def pdf_pages(path: Path) -> int:
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
    return int(next((l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")), 0))


def main() -> int:
    want = sys.argv[1:]
    htmls = sorted(ROOT.glob("bab-*/*-print.html"))
    htmls = [h for h in htmls if not h.name.endswith("-print-bw.html")]
    if want:
        htmls = [h for h in htmls if any(w in h.parent.name for w in want)]
    if not htmls:
        print("no chapter print HTML matched")
        return 2

    failures = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 900})
        for html_path in htmls:
            slug = html_path.parent.name
            color_pdf = html_path.with_name(html_path.name.replace("-print.html", "-print.pdf"))
            bw_html = html_path.with_name(html_path.name.replace("-print.html", "-print-bw.html"))
            bw_pdf = html_path.with_name(html_path.name.replace("-print.html", "-print-bw.pdf"))

            doc = html_path.read_text(encoding="utf-8")
            bw_html.write_text(to_bw(doc), encoding="utf-8")

            page.goto(bw_html.as_uri())
            page.wait_for_timeout(150)
            report = page.evaluate(OVERFLOW_JS)
            bad = [r for r in report if r["issues"]]
            page.pdf(
                path=str(bw_pdf),
                format="A4",
                landscape=True,
                print_background=True,
                prefer_css_page_size=True,
                margin={"top": "0", "bottom": "0", "left": "0", "right": "0"},
            )
            n_color = pdf_pages(color_pdf) if color_pdf.exists() else 0
            n_bw = pdf_pages(bw_pdf)
            ok = (not bad) and (n_color == n_bw)
            print(f"{'PASS' if ok else 'FAIL'} {slug}: {n_bw} pages (colour {n_color}), overflow pages {len(bad)}")
            for r in bad[:2]:
                print(f"   page {r['page']}: {r['issues'][:3]}")
            if not ok:
                failures.append(slug)
        browser.close()
    if failures:
        print("FAILURES:", failures)
        return 1
    print(f"All {len(htmls)} B&W packs generated and verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
