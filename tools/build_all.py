#!/usr/bin/env python3
"""Build, render and verify every chapter outline in outlines/*.json.

Usage:
  python3 tools/build_all.py              # all outlines
  python3 tools/build_all.py 1 3              # by chapter number or slug
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


def main() -> int:
    want = sys.argv[1:]
    outlines = sorted((ROOT / "outlines").glob("*.json"))
    if want:
        def matches(outline: Path, w: str) -> bool:
            if w in outline.stem:
                return True
            m = re.fullmatch(r"(?:bab-)?0*(\d+)", w, re.I)
            if m:
                try:
                    return str(json.loads(outline.read_text()).get("chapter")) == m.group(1)
                except Exception:
                    return False
            return False
        outlines = [o for o in outlines if any(matches(o, w) for w in want)]
    if not outlines:
        print("no outlines matched")
        return 2

    failures = []
    for outline in outlines:
        slug = outline.stem
        print(f"=== {slug} ===")
        r = run([sys.executable, str(TOOLS / "build.py"), str(outline)])
        print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stderr.strip())
            failures.append((slug, "build"))
            continue
        r = run([sys.executable, str(TOOLS / "render_pdf.py"), str(ROOT / slug / f"{slug}-print.html")])
        print(r.stdout.strip())
        if r.returncode != 0:
            print(r.stderr.strip())
            failures.append((slug, "render/overflow"))
            continue
        r = run([sys.executable, str(TOOLS / "verify.py"), str(outline)])
        tail = "\n".join(r.stdout.strip().splitlines()[-1:])
        print(tail)
        if r.returncode != 0:
            for line in r.stdout.splitlines():
                if line.startswith("FAIL") or line.startswith("  -"):
                    print(line)
            failures.append((slug, "verify"))
    if failures:
        print("\nFAILURES:")
        for slug, stage in failures:
            print(f"  {slug}: {stage}")
        return 1
    print(f"\nAll {len(outlines)} chapters built and verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
