#!/usr/bin/env python3
"""Write PROJECT-OVERVIEW.md from the chapter outlines and built artifacts."""
from __future__ import annotations

import json
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "tools" / "chapters.json").read_text())
SRC = CFG["source_pdf"]
SRC_NAME = Path(SRC).name


def topic_count(doc: dict) -> int:
    n = 1
    for sec in doc["sections"]:
        n += 1
        for st in sec["subtopics"]:
            n += 1 + len(st["nodes"])
    for ex in doc["extras"]:
        n += 1 + len(ex["nodes"])
    return n


def pdf_pages(path: Path) -> int:
    info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
    return int(next((l.split()[-1] for l in info.splitlines() if l.startswith("Pages:")), 0))


def main() -> None:
    headings = {c["slug"]: c for c in CFG["chapters"]}
    outlines = sorted(
        (ROOT / "outlines").glob("*.json"),
        key=lambda p: json.loads(p.read_text())["chapter"],
    )
    lines: list[str] = []
    lines.append("---")
    lines.append("type: project")
    lines.append("domain: project")
    lines.append(f"date: {date.today().isoformat()}")
    lines.append("status: active")
    lines.append("tags: [pengajian-kejuruteraan-awam, tingkatan-4, kssm, mindmap]")
    lines.append("---")
    lines.append("")
    lines.append("# Pengajian Kejuruteraan Awam Tingkatan 4 (KSSM)")
    lines.append("")
    lines.append(
        "Mindmap study notes for the Pengajian Kejuruteraan Awam Tingkatan 4 textbook (MPET), built from the "
        f"single textbook PDF (`{SRC_NAME}`, KPM 2019)."
    )
    lines.append("")
    lines.append(
        "Each chapter has an XMind map, a FreeMind `.mm`, and a printable A4 landscape PDF pack "
        "(overview mindmap, one page per section, and an *Ulang Kaji Pantas* revision sheet)."
    )
    lines.append("")

    for op in outlines:
        doc = json.loads(op.read_text())
        slug = doc["slug"]
        ch = headings.get(slug, {})
        pages = ch.get("pages", ["?", "?"])
        n_nodes = topic_count(doc)
        chapter_dir = ROOT / slug
        pdf = chapter_dir / f"{slug}-print.pdf"
        n_pages = pdf_pages(pdf) if pdf.exists() else 0
        secs = " · ".join(f"{s['code']} {s['title']}" for s in doc["sections"])
        lines.append(f"## Bab {doc['chapter']} — {doc['title']}")
        lines.append("")
        lines.append(f"- Source PDF: `{SRC_NAME}` (PDF pp. {pages[0]}–{pages[1]})")
        lines.append(
            f"- Mindmap: [{slug}.xmind](../{slug}/{slug}.xmind) · [{slug}.mm](../{slug}/{slug}.mm)"
        )
        lines.append(
            f"- Printable (PDF, {n_pages} pages A4 landscape): "
            f"[{slug}-print.pdf](../{slug}/{slug}-print.pdf) · source: [{slug}-print.html](../{slug}/{slug}-print.html)"
        )
        lines.append(
            f"- Black & white print (PDF, {n_pages} pages A4 landscape): "
            f"[{slug}-print-bw.pdf](../{slug}/{slug}-print-bw.pdf) · source: [{slug}-print-bw.html](../{slug}/{slug}-print-bw.html)"
        )
        lines.append(f"- Sections: {secs}")
        lines.append(f"- Size: {n_nodes} topics")
        lines.append("")

    out = ROOT / "docs" / "PROJECT-OVERVIEW.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out} ({len(outlines)} chapters)")


if __name__ == "__main__":
    main()
