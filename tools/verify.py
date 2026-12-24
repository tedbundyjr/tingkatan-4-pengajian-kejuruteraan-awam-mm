#!/usr/bin/env python3
"""Verify a built chapter: FreeMind XML, XMind archive, HTML coverage, PDF and layout report.

Usage:
  python3 tools/verify.py outlines/bab-01-pengukuran.json [--render-report PATH]
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path("/tmp/pka4")


def expected_topics(doc: dict) -> int:
    n = 1
    for sec in doc["sections"]:
        n += 1
        for st in sec["subtopics"]:
            n += 1 + len(st["nodes"])
    for ex in doc["extras"]:
        n += 1 + len(ex["nodes"])
    return n


def xmind_count(topic: dict) -> int:
    c = 1
    for ch in (topic.get("children") or {}).get("attached", []):
        c += xmind_count(ch)
    return c


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("outline")
    ap.add_argument("--render-report", default=None)
    ap.add_argument("--pdf", default=None)
    args = ap.parse_args()

    doc = json.loads(Path(args.outline).read_text())
    slug = doc["slug"]
    chapter_dir = ROOT / slug
    mm = chapter_dir / f"{slug}.mm"
    xmind = chapter_dir / f"{slug}.xmind"
    html_path = chapter_dir / f"{slug}-print.html"
    pdf = Path(args.pdf) if args.pdf else chapter_dir / f"{slug}-print.pdf"
    report_path = (
        Path(args.render_report)
        if args.render_report
        else WORK / f"render-{slug}.json"
    )

    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, ok, detail))

    # ---- expected matter ----
    exp = expected_topics(doc)
    section_titles = [f"{s['code']} {s['title']}" for s in doc["sections"]]
    subtopic_titles = [
        f"{st['code']} {st['title']}"
        for s in doc["sections"]
        for st in s["subtopics"]
    ]
    section_leaf_texts = [
        n
        for s in doc["sections"]
        for st in s["subtopics"]
        for n in st["nodes"]
    ]
    extra_preview = [
        n
        for ex in doc["extras"]
        for n in ex["nodes"][:2]
    ] + [ex["title"] for ex in doc["extras"]]

    # ---- FreeMind ----
    r = subprocess.run(["xmllint", "--noout", str(mm)], capture_output=True, text=True)
    add("mm xmllint", r.returncode == 0, r.stderr.strip()[:200])
    tree = ET.parse(mm)
    mm_nodes = list(tree.getroot().iter("node"))
    mm_ids = [n.get("ID") for n in mm_nodes]
    add("mm topic count", len(mm_nodes) == exp, f"{len(mm_nodes)} == {exp}?")
    add("mm unique ids", len(set(mm_ids)) == len(mm_ids), f"{len(set(mm_ids))} unique of {len(mm_ids)}")
    mm_texts = [n.get("TEXT", "") for n in mm_nodes]
    add("mm root title", mm_texts[0] == f"{doc['root_title']}\nPengajian Kejuruteraan Awam Tingkatan 4 KSSM", mm_texts[0][:60])

    # ---- XMind ----
    try:
        with zipfile.ZipFile(xmind) as z:
            names = sorted(z.namelist())
            content = json.loads(z.read("content.json"))
            sheet = content[0]
            root = sheet["rootTopic"]
            xc = xmind_count(root)
        add("xmind archive entries", names == ["content.json", "manifest.json", "metadata.json"], str(names))
        add("xmind topic count", xc == exp, f"{xc} == {exp}?")
        add("xmind root title", root.get("title") == f"{doc['root_title']}\nPengajian Kejuruteraan Awam Tingkatan 4 KSSM", root.get("title", "")[:60])
        branches = [c.get("title") for c in root.get("children", {}).get("attached", [])]
        add("xmind top branches", branches == section_titles + [e["title"] for e in doc["extras"]], f"{len(branches)} branches")
    except Exception as e:  # noqa: BLE001
        add("xmind parse", False, repr(e)[:200])

    # ---- HTML coverage ----
    raw_html = html_path.read_text()
    pages = raw_html.count('class="page"')
    add("html page count", pages >= 3, f"{pages} pages")
    import re

    decoded = re.sub(r"\s+", " ", html_mod.unescape(re.sub(r"<[^>]+>", " ", raw_html)))
    norm = lambda s: re.sub(r"\s+", " ", html_mod.unescape(s)).strip()  # noqa: E731
    missing_secs = [t for t in section_titles if norm(t) not in decoded]
    missing_subs = [t for t in subtopic_titles if norm(t) not in decoded]
    missing_section_leaves = [t for t in section_leaf_texts if norm(t) not in decoded]
    missing_preview = [t for t in extra_preview if norm(t) not in decoded]
    add("html section coverage", not missing_secs, f"missing {len(missing_secs)}")
    add("html subtopic coverage", not missing_subs, f"missing {len(missing_subs)}")
    add("html section leaf coverage", not missing_section_leaves, f"missing {len(missing_section_leaves)}: {missing_section_leaves[:2]}")
    add("html extras preview + titles", not missing_preview, f"missing {len(missing_preview)}")
    expected_pages_left = sum(1 for i in range(1, pages + 1) if f"{i} / {pages}" in decoded)
    add("html footers numbered", expected_pages_left == pages, f"{expected_pages_left}/{pages}")
    add("html has svg overview", 'data-kind="overview"' in raw_html, "")
    add("html has revision", 'data-kind="revision"' in raw_html, "")

    # ---- PDF ----
    if pdf.exists():
        info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
        pdf_pages = int(next((l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")), 0))
        add("pdf page count", pdf_pages == pages, f"{pdf_pages} == {pages}?")
        add("pdf page size", "841.92 x 594.96" in info, next((l for l in info.splitlines() if l.startswith("Page size")), ""))
    else:
        add("pdf exists", False, str(pdf))

    # ---- layout render report ----
    if report_path.exists():
        rep = json.loads(report_path.read_text())
        bad = [r for r in rep if r.get("issueCount")]
        add("layout overflow", not bad, f"{len(bad)} page(s) with issues of {len(rep)}" + (": " + "; ".join(f"p{r['page']}:{r['issues'][0][:80]}" for r in bad[:2]) if bad else ""))
        add("render report pages", len(rep) == pages, f"{len(rep)} == {pages}?")
    else:
        add("render report exists", False, str(report_path))

    # ---- print ----
    failed = 0
    for name, ok, detail in checks:
        mark = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"{mark}  {name}" + (f"  [{detail}]" if detail else ""))
    print(f"\n{slug}: {len(checks) - failed}/{len(checks)} checks passed, {exp} nodes, {pages} print pages")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
