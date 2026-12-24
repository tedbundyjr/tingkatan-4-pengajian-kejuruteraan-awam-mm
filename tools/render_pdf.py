#!/usr/bin/env python3
"""Render a chapter's -print.html to PDF with Chromium and check layout overflow.

Usage:
  python3 tools/render_pdf.py bab-01-pengenalan-kepada-kejuruteraan-awam/bab-01-pengenalan-kepada-kejuruteraan-awam-print.html [--pdf PATH] [--report PATH]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

WORK = Path("/tmp/pka4")

OVERFLOW_JS = r"""
() => {
  const pages = [...document.querySelectorAll('.page')];
  const report = [];
  for (const p of pages) {
    const pr = p.getBoundingClientRect();
    const idx = p.getAttribute('data-page');
    const kind = p.getAttribute('data-kind');
    const issues = [];
    if (p.scrollHeight > p.clientHeight + 1) issues.push(`page scrollHeight ${p.scrollHeight} > ${p.clientHeight}`);
    if (p.scrollWidth > p.clientWidth + 1) issues.push(`page scrollWidth ${p.scrollWidth} > ${p.clientWidth}`);
    for (const el of p.querySelectorAll('*')) {
      if (el.closest('svg') && el.tagName.toLowerCase() !== 'svg') continue;
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.right > pr.right + 1 || r.left < pr.left - 1 || r.bottom > pr.bottom + 1 || r.top < pr.top - 1) {
        issues.push(`${el.tagName}.${el.getAttribute('class') || ''} outside page: ${Math.round(r.left)},${Math.round(r.top)} -> ${Math.round(r.right)},${Math.round(r.bottom)}`);
      }
    }
    for (const t of p.querySelectorAll('svg text[data-box]')) {
      const box = t.getAttribute('data-box').split(',').map(Number);
      const b = t.getBBox();
      const tol = 0.7;
      if (b.x < box[0] - tol || b.x + b.width > box[0] + box[2] + tol || b.y < box[1] - tol || b.y + b.height > box[1] + box[3] + tol) {
        issues.push(`svg text out of card: "${(t.textContent || '').slice(0, 42)}" bbox=${b.x.toFixed(1)},${b.y.toFixed(1)},${b.width.toFixed(1)},${b.height.toFixed(1)} box=${box.join(',')}`);
      }
    }
    for (const svg of p.querySelectorAll('svg')) {
      for (const el of svg.querySelectorAll('text, rect, path')) {
        const b = el.getBBox();
        if (b.x < -1 || b.y < -1 || b.x + b.width > 1075 || b.y + b.height > 707) {
          issues.push(`svg element ${el.tagName} outside viewBox: ${b.x.toFixed(1)},${b.y.toFixed(1)} ${b.width.toFixed(1)}x${b.height.toFixed(1)}`);
        }
      }
    }
    report.push({page: Number(idx), kind, issueCount: issues.length, issues: [...new Set(issues)].slice(0, 12)});
  }
  return report;
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--pdf", default=None)
    ap.add_argument("--report", default=None)
    args = ap.parse_args()

    html_path = Path(args.html).resolve()
    pdf_path = Path(args.pdf).resolve() if args.pdf else html_path.with_name(
        html_path.name.replace("-print.html", "-print.pdf")
    )
    report_path = Path(args.report) if args.report else WORK / f"render-{html_path.name.replace('-print.html', '')}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1160, "height": 840})
        page.goto(html_path.as_uri())
        page.emulate_media(media="print")
        page.evaluate("() => document.fonts.ready.then(() => true)")
        page.wait_for_timeout(200)
        report = page.evaluate(OVERFLOW_JS)
        page.pdf(
            path=str(pdf_path),
            format="A4",
            landscape=True,
            print_background=True,
            prefer_css_page_size=True,
        )
        browser.close()

    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=1))
    bad = [r for r in report if r["issueCount"]]
    print(f"pages: {len(report)}  overflow pages: {len(bad)}  pdf: {pdf_path}")
    for r in bad:
        print(f"  page {r['page']} ({r['kind']}): {r['issueCount']} issue(s)")
        for line in r["issues"][:8]:
            print(f"    - {line}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
