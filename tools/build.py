#!/usr/bin/env python3
"""Build XMind, FreeMind and printable HTML for a Pengajian Kejuruteraan Awam Tingkatan 4 chapter outline.

Usage:
  python3 tools/build.py outlines/bab-01-pengukuran.json

Writes in the project root:
  <root>/<slug>/<slug>.xmind
  <root>/<slug>/<slug>.mm
  <root>/<slug>/<slug>-print.html
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import uuid
import zipfile
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_PATH = "/System/Library/Fonts/Avenir Next.ttc"
FONT_INDEX = {400: 7, 500: 5, 600: 2, 700: 0}
_fonts: dict[tuple[float, int], ImageFont.FreeTypeFont] = {}

# Canvas / page geometry
VIEW_W, VIEW_H = 1074, 706
PAGE_MARGIN_Y = 6.0
MAX_BODY_H = VIEW_H - 2 * PAGE_MARGIN_Y  # 694

# Overview layout
OV_ROOT_W = 180
OV_ROOT_X = (VIEW_W - OV_ROOT_W) / 2  # 447
OV_HDR_W = 150
OV_LEAF_W = 232
OV_LEFT_HDR_X = 265
OV_LEFT_LEAF_X = 10
OV_RIGHT_HDR_X = 659
OV_RIGHT_LEAF_X = 841
OV_LEAF_GAP = 3.0
OV_BLOCK_GAP = 18.0

# Section page layout
SEC_W = 180
SUB_X = 208
SUB_W = 220
LEAF_X = 456
LEAF_W = 618
SEC_GAP = 18.0
LEAF_GAP = 6.0

INK = "#24303C"
NAVY = "#1E293B"
MUTED_ON_DARK = "#CBD5E1"

# accent, tint background, tint stroke
PALETTE = [
    {"accent": "#1D6A8A", "bg": "#F3F7F9", "stroke": "#CDDEE5"},  # teal
    {"accent": "#B4531F", "bg": "#FBF6F3", "stroke": "#EED9CE"},  # rust
    {"accent": "#9A3B3B", "bg": "#FBF4F4", "stroke": "#EBD2D2"},  # red
    {"accent": "#8A6A12", "bg": "#FBF8F1", "stroke": "#EADFC6"},  # ochre
    {"accent": "#8B3A6B", "bg": "#FAF4F8", "stroke": "#E8D2E0"},  # plum
    {"accent": "#2E6B4F", "bg": "#F2F8F5", "stroke": "#CDE2D7"},  # green
    {"accent": "#6B4C9A", "bg": "#F6F3FB", "stroke": "#DCD2EC"},  # purple
    {"accent": "#2B5FA3", "bg": "#F2F6FC", "stroke": "#CDDBEE"},  # blue
    {"accent": "#51606E", "bg": "#F4F6F8", "stroke": "#D6DEE5"},  # slate
]


def get_font(size: float, weight: int) -> ImageFont.FreeTypeFont:
    key = (round(float(size) * 10) / 10, weight)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(FONT_PATH, size=max(6.0, key[0]), index=FONT_INDEX[weight])
    return _fonts[key]


def wrap_text(text: str, size: float, weight: int, max_w: float) -> list[str]:
    """Greedy word wrap using real Avenir Next metrics."""
    f = get_font(size, weight)
    lines: list[str] = []
    for para in str(text).split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            cand = w if not cur else cur + " " + w
            if f.getlength(cand) <= max_w or not cur and f.getlength(w) <= max_w:
                cur = cand
                continue
            if cur:
                lines.append(cur)
                cur = ""
            tok = w
            while f.getlength(tok) > max_w and len(tok) > 1:
                n = len(tok)
                while n > 1 and f.getlength(tok[:n]) > max_w:
                    n -= 1
                lines.append(tok[:n])
                tok = tok[n:]
            cur = tok
        lines.append(cur)
    if not lines:
        lines = [""]
    return lines


class Card:
    def __init__(
        self,
        text: str,
        fs: float,
        weight: int,
        lh: float,
        pad_x: float,
        pad_y: float,
        fill: str,
        color: str,
        stroke: str | None,
        rx: float,
        w: float,
    ):
        self.text = text
        self.fs = fs
        self.weight = weight
        self.lh = lh
        self.pad_x = pad_x
        self.pad_y = pad_y
        self.fill = fill
        self.color = color
        self.stroke = stroke
        self.rx = rx
        self.w = w
        inner = w - 2 * pad_x
        # Browser shaping renders slightly wider than PIL's advance width (measured ~3%),
        # so keep a safety margin to avoid text spilling past the card edge.
        safety = max(4.0, 0.06 * inner)
        self.lines = wrap_text(text, fs, weight, inner - safety)
        self.h = len(self.lines) * lh + 2 * pad_y


def esc(s: str) -> str:
    return html.escape(str(s), quote=False)


def esc_attr(s: str) -> str:
    return html.escape(str(s), quote=True)


def render_card(card: Card, x: float, y: float) -> str:
    stroke_attr = (
        f' stroke="{card.stroke}" stroke-width="0.8"' if card.stroke else ""
    )
    parts = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{card.w:.1f}" height="{card.h:.1f}" '
        f'rx="{card.rx}" fill="{card.fill}"{stroke_attr}/>'
    ]
    tx = x + card.pad_x
    ty = y + (card.h - (len(card.lines) - 1) * card.lh) / 2 + card.fs * 0.36
    tspans = []
    for i, line in enumerate(card.lines):
        dy = 0.0 if i == 0 else card.lh
        tspans.append(f'<tspan x="{tx:.1f}" dy="{dy:.1f}">{esc(line)}</tspan>')
    box = f"{x:.1f},{y:.1f},{card.w:.1f},{card.h:.1f}"
    parts.append(
        f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="{card.fs}" font-weight="{card.weight}" '
        f'fill="{card.color}" data-box="{box}">{"".join(tspans)}</text>'
    )
    return "".join(parts)


def connector(x1: float, y1: float, x2: float, y2: float, color: str, width: float, opacity: float) -> str:
    mid = (x1 + x2) / 2
    return (
        f'<path d="M {x1:.1f} {y1:.1f} C {mid:.1f} {y1:.1f}, {mid:.1f} {y2:.1f}, {x2:.1f} {y2:.1f}" '
        f'fill="none" stroke="{color}" stroke-width="{width}" stroke-opacity="{opacity}" stroke-linecap="round"/>'
    )


def svg_doc(content: str) -> str:
    return (
        f'<svg viewBox="0 0 {VIEW_W} {VIEW_H}" width="100%" height="100%" '
        f'xmlns="http://www.w3.org/2000/svg">{content}</svg>'
    )


# --------------------------------------------------------------------------
# Overview page
# --------------------------------------------------------------------------

def _side_height(items: list[dict]) -> float:
    h = 0.0
    for i, b in enumerate(items):
        h += b["height"] + (OV_BLOCK_GAP if i else 0.0)
    return h


def _balance_items(items: list[dict]):
    """Split items into left/right sides minimizing the taller side (first item left)."""
    if not items:
        return None
    if len(items) == 1:
        hl = _side_height(items)
        return [items[0]], [], hl, 0.0
    rest = items[1:]
    if len(rest) > 14:
        # Greedy longest-processing-time balance for large branch counts.
        left, right = [items[0]], []
        hl, hr = _side_height(left), 0.0
        for b in sorted(rest, key=lambda x: x["height"], reverse=True):
            add = b["height"] + OV_BLOCK_GAP
            if hl <= hr:
                left.append(b)
                hl += add
            else:
                right.append(b)
                hr += add
        return left, right, _side_height(left), _side_height(right)
    best = None
    for mask in range(1 << len(rest)):
        left = [items[0]] + [b for i, b in enumerate(rest) if mask & (1 << i)]
        right = [b for i, b in enumerate(rest) if not (mask & (1 << i))]
        hl, hr = _side_height(left), _side_height(right)
        score = (max(hl, hr), abs(hl - hr))
        if best is None or score < best[0]:
            best = (score, left, right, hl, hr)
    return best[1], best[2], best[3], best[4]


def _make_overview_branches(doc: dict, cap: int, which: str = "all") -> list[dict]:
    branches: list[dict] = []
    if which in ("all", "sections"):
        for i, sec in enumerate(doc["sections"]):
            leaves = [f"{st['code']} {st['title']}" for st in sec["subtopics"]]
            branches.append(
                {
                    "kind": "section",
                    "title": f"{sec['code']} {sec['title']}",
                    "accent": PALETTE[i % len(PALETTE)],
                    "leaves": leaves,
                }
            )
    if which in ("all", "extras"):
        for k, ex in enumerate(doc["extras"]):
            raw = list(ex["nodes"])
            if len(raw) > cap:
                shown = raw[: cap - 1] + [f"… +{len(raw) - (cap - 1)} lagi"]
            else:
                shown = raw
            branches.append(
                {
                    "kind": "extra",
                    "title": ex["title"],
                    "accent": PALETTE[(2 + k) % len(PALETTE)],
                    "leaves": shown,
                }
            )

    for b in branches:
        acc = b["accent"]
        hcard = Card(
            text=b["title"], fs=10.8, weight=600, lh=13.4, pad_x=9, pad_y=6.2,
            fill=acc["accent"], color="#FFFFFF", stroke=None, rx=7, w=OV_HDR_W,
        )
        lcards = []
        for t in b["leaves"]:
            c = Card(
                text=t, fs=9.6, weight=400, lh=11.9, pad_x=9, pad_y=3.2,
                fill=acc["bg"], color=INK, stroke=acc["stroke"], rx=5, w=OV_LEAF_W,
            )
            lcards.append(c)
        leaf_total = 0.0
        for i, c in enumerate(lcards):
            leaf_total += c.h + (OV_LEAF_GAP if i else 0.0)
        b.update(hcard=hcard, lcards=lcards, leaf_total=leaf_total, height=max(hcard.h, leaf_total))
    return branches


def _render_overview_page(doc: dict, left_items: list[dict], right_items: list[dict], hl: float, hr: float) -> str:
    sides = {"left": left_items, "right": right_items}
    side_h = {"left": hl, "right": hr}

    # root card
    title_upper = doc["title"].upper()
    title_lines = wrap_text(title_upper, 13.2, 700, OV_ROOT_W - 28 - 4)
    root_pad = 14.0
    line1_lh = 26.0
    title_lh = 16.2
    subj_lh = 12.5
    root_h = root_pad * 2 + line1_lh + 2 + len(title_lines) * title_lh + 8 + subj_lh
    root_y = (VIEW_H - root_h) / 2
    root_cy = root_y + root_h / 2

    paths: list[str] = []
    cards: list[str] = []

    cards.append(
        f'<rect x="{OV_ROOT_X:.1f}" y="{root_y:.1f}" width="{OV_ROOT_W:.1f}" height="{root_h:.1f}" rx="12" fill="{NAVY}"/>'
    )
    box = f"{OV_ROOT_X:.1f},{root_y:.1f},{OV_ROOT_W:.1f},{root_h:.1f}"
    tx = OV_ROOT_X + root_pad
    y1 = root_y + root_pad + (line1_lh + 22 * 0.72) / 2
    cards.append(
        f'<text x="{tx:.1f}" y="{y1:.1f}" font-size="22.0" font-weight="700" fill="#FFFFFF" data-box="{box}">'
        f'<tspan x="{tx:.1f}" dy="0.0">{esc(f"BAB {doc["chapter"]}")}</tspan></text>'
    )
    ty = root_y + root_pad + line1_lh + 2
    for i, line in enumerate(title_lines):
        by = ty + i * title_lh + (title_lh + 13.2 * 0.72) / 2
        cards.append(
            f'<text x="{tx:.1f}" y="{by:.1f}" font-size="13.2" font-weight="700" fill="#FFFFFF" data-box="{box}">'
            f'<tspan x="{tx:.1f}" dy="0.0">{esc(line)}</tspan></text>'
        )
    ty2 = ty + len(title_lines) * title_lh + 8
    by2 = ty2 + (subj_lh + 9.4 * 0.72) / 2
    subj_lines = wrap_text(doc["subject"], 9.4, 500, OV_ROOT_W - 28 - 4)
    cards.append(
        f'<text x="{tx:.1f}" y="{by2:.1f}" font-size="9.4" font-weight="500" fill="{MUTED_ON_DARK}" data-box="{box}">'
        + "".join(
            f'<tspan x="{tx:.1f}" dy="{0.0 if i == 0 else 11.5}">{esc(line)}</tspan>'
            for i, line in enumerate(subj_lines)
        )
        + "</text>"
    )

    for side in ("left", "right"):
        if not sides[side]:
            continue
        side_total = side_h[side]
        y = max(PAGE_MARGIN_Y, (VIEW_H - side_total) / 2)
        for b in sides[side]:
            bh = b["height"]
            hcard = b["hcard"]
            acc = b["accent"]["accent"]
            if side == "left":
                hdr_x = OV_LEFT_HDR_X
                leaf_x = OV_LEFT_LEAF_X
                hdr_anchor = OV_LEFT_HDR_X + OV_HDR_W  # right edge
                leaf_anchor = OV_LEFT_LEAF_X + OV_LEAF_W  # right edge
                root_x = OV_ROOT_X  # left edge of root
            else:
                hdr_x = OV_RIGHT_HDR_X
                leaf_x = OV_RIGHT_LEAF_X
                hdr_anchor = OV_RIGHT_HDR_X  # left edge
                leaf_anchor = OV_RIGHT_LEAF_X  # left edge
                root_x = OV_ROOT_X + OV_ROOT_W  # right edge of root

            hdr_y = y + (bh - hcard.h) / 2
            hdr_cy = hdr_y + hcard.h / 2
            paths.append(connector(root_x, root_cy, hdr_anchor, hdr_cy, acc, 2.0, 0.65))

            ulist: list[str] = []
            ly = y
            for lc in b["lcards"]:
                leaf_cy = ly + lc.h / 2
                paths.append(connector(hdr_anchor, hdr_cy, leaf_anchor, leaf_cy, acc, 1.4, 0.45))
                ulist.append(render_card(lc, leaf_x, ly))
                ly += lc.h + OV_LEAF_GAP
            cards.append(render_card(hcard, hdr_x, hdr_y))
            cards.extend(ulist)
            y += bh + OV_BLOCK_GAP

    return svg_doc("".join(paths) + "".join(cards))


def build_overview_svgs(doc: dict) -> list[str]:
    """Return one or more overview page SVGs (a page splits into sections / extras when needed)."""
    cap = int(doc.get("overview_cap", 6))
    branches = _make_overview_branches(doc, cap, "all")
    bal = _balance_items(branches)
    if bal and max(bal[2], bal[3]) <= MAX_BODY_H:
        return [_render_overview_page(doc, *bal)]

    # Split: sections on their own page, extras on one or more pages.
    sec_branches = _make_overview_branches(doc, 9999, "sections")
    bal = _balance_items(sec_branches)
    if not bal or max(bal[2], bal[3]) > MAX_BODY_H:
        detail = "n/a" if not bal else f"left={bal[2]:.0f}, right={bal[3]:.0f}"
        raise ValueError(f"sections overview overflows ({detail}; max {MAX_BODY_H:.0f})")
    pages = [_render_overview_page(doc, *bal)]

    for c in range(cap, 2, -1):
        ex_branches = _make_overview_branches(doc, c, "extras")
        bal = _balance_items(ex_branches)
        if bal and max(bal[2], bal[3]) <= MAX_BODY_H:
            pages.append(_render_overview_page(doc, *bal))
            return pages

    ex_branches = _make_overview_branches(doc, cap, "extras")
    mid = (len(ex_branches) + 1) // 2
    for chunk in (ex_branches[:mid], ex_branches[mid:]):
        bal = _balance_items(chunk)
        if not bal or max(bal[2], bal[3]) > MAX_BODY_H:
            detail = "n/a" if not bal else f"left={bal[2]:.0f}, right={bal[3]:.0f}"
            raise ValueError(f"extras overview overflows ({detail}; max {MAX_BODY_H:.0f})")
        pages.append(_render_overview_page(doc, *bal))
    return pages


# --------------------------------------------------------------------------
# Section pages
# --------------------------------------------------------------------------

def build_section_svgs(doc: dict) -> list[dict]:
    pages_out: list[dict] = []
    running_accent = 0

    for sec in doc["sections"]:
        blocks: list[dict] = []

        for st in sec["subtopics"]:
            accent = PALETTE[running_accent % len(PALETTE)]
            running_accent += 1

            def make_sub(extra: str = "") -> Card:
                c = Card(
                    text=f"{st['code']} {st['title']}{extra}", fs=11.0, weight=600, lh=14.0,
                    pad_x=9, pad_y=6.5, fill=accent["accent"], color="#FFFFFF",
                    stroke=None, rx=7, w=SUB_W,
                )
                return c

            sub = make_sub()
            leaves = []
            for t in st["nodes"]:
                c = Card(
                    text=t, fs=9.6, weight=400, lh=11.9, pad_x=9, pad_y=3.2,
                    fill=accent["bg"], color=INK, stroke=accent["stroke"], rx=6, w=LEAF_W,
                )
                leaves.append(c)

            # chunk leaves so each block fits on a page with the subtopic card
            chunk_list: list[list[Card]] = []
            cur: list[Card] = []
            cur_h = 0.0
            for lf in leaves:
                add = lf.h + (LEAF_GAP if cur else 0.0)
                if cur and max(cur_h + add, sub.h) > MAX_BODY_H:
                    chunk_list.append(cur)
                    cur = [lf]
                    cur_h = lf.h
                else:
                    cur.append(lf)
                    cur_h += add
            if cur:
                chunk_list.append(cur)

            for k, chunk in enumerate(chunk_list):
                sub_card = sub if k == 0 else make_sub(" (samb.)")
                leaf_total = 0.0
                for i, lf in enumerate(chunk):
                    leaf_total += lf.h + (LEAF_GAP if i else 0.0)
                blocks.append(
                    {
                        "sub": sub_card,
                        "leaves": chunk,
                        "accent": accent,
                        "height": max(sub_card.h, leaf_total),
                    }
                )

        # pack blocks onto pages
        page_blocks: list[list[dict]] = []
        curb: list[dict] = []
        curh = 0.0
        for b in blocks:
            add = b["height"] + (SEC_GAP if curb else 0.0)
            if curb and curh + add > MAX_BODY_H:
                page_blocks.append(curb)
                curb = [b]
                curh = b["height"]
            else:
                curb.append(b)
                curh += add
        if curb:
            page_blocks.append(curb)

        sec_card = Card(
            text=f"{sec['code']} {sec['title']}", fs=13.0, weight=700, lh=15.8,
            pad_x=12, pad_y=10.0, fill=NAVY, color="#FFFFFF", stroke=None, rx=9, w=SEC_W,
        )

        for pb in page_blocks:
            total = 0.0
            for i, b in enumerate(pb):
                total += b["height"] + (SEC_GAP if i else 0.0)
            y = max(PAGE_MARGIN_Y, (VIEW_H - total) / 2)
            sec_y = (VIEW_H - sec_card.h) / 2
            sec_cy = sec_y + sec_card.h / 2

            paths: list[str] = []
            cards: list[str] = []
            for b in pb:
                bh = b["height"]
                sub = b["sub"]
                acc = b["accent"]["accent"]
                sub_y = y + (bh - sub.h) / 2
                sub_cy = sub_y + sub.h / 2
                paths.append(connector(SEC_W, sec_cy, SUB_X, sub_cy, acc, 2.0, 0.65))
                ly = y
                for lf in b["leaves"]:
                    leaf_cy = ly + lf.h / 2
                    paths.append(connector(SUB_X + SUB_W, sub_cy, LEAF_X, leaf_cy, acc, 1.5, 0.5))
                    cards.append(render_card(lf, LEAF_X, ly))
                    ly += lf.h + LEAF_GAP
                cards.append(render_card(sub, SUB_X, sub_y))
                y += bh + SEC_GAP
            cards.append(render_card(sec_card, 0.0, sec_y))
            pages_out.append(
                {
                    "kind": "section",
                    "code": sec["code"],
                    "svg": svg_doc("".join(paths) + "".join(cards)),
                }
            )

    return pages_out


# --------------------------------------------------------------------------
# Revision page
# --------------------------------------------------------------------------

def build_revision_html(doc: dict) -> str:
    cols_html = []
    for col in doc["revision_columns"]:
        cards_html = []
        for card in col:
            style = card.get("style", "ul")
            if style == "gloss":
                items = []
                for it in card["items"]:
                    term, sep, definition = it.partition(" — ")
                    if not sep:
                        term, definition = it, ""
                    items.append(
                        f'<div class="gloss-item"><span class="gloss-term">{esc(term)}</span>'
                        f'<span class="gloss-def">{esc(definition)}</span></div>'
                    )
                body = '<div class="gloss-list">' + "".join(items) + "</div>"
            else:
                tag = "ol" if style == "ol" else "ul"
                lis = "".join(f"<li>{esc(it)}</li>" for it in card["items"])
                body = f"<{tag}>{lis}</{tag}>"
            cards_html.append(
                f'<section class="rev-card" style="--c:{card["color"]}">\n'
                f"      <h3>{esc(card['title'])}</h3>\n      {body}\n    </section>"
            )
        cols_html.append(
            '<div class="rev-col">\n    ' + "\n    ".join(cards_html) + "\n  </div>"
        )
    return '<div class="rev-grid">\n  ' + "\n  ".join(cols_html) + "\n  </div>"


# --------------------------------------------------------------------------
# XMind
# --------------------------------------------------------------------------

def build_xmind(doc: dict, path: Path) -> int:
    base = json.loads((ROOT / "tools" / "xmind_base.json").read_text())
    counter = 0

    def topic_id(label: str) -> str:
        return hashlib.md5(f"{doc['slug']}:{counter}:{label}".encode("utf-8")).hexdigest()

    def make_topic(title: str, children: list[dict] | None = None) -> dict:
        nonlocal counter
        counter += 1
        node: dict = {"id": topic_id(title), "class": "topic", "title": title}
        if children:
            node["children"] = {"attached": children}
        return node

    section_nodes = []
    total = 1
    for sec in doc["sections"]:
        sub_nodes = []
        for st in sec["subtopics"]:
            leaf_nodes = [make_topic(n) for n in st["nodes"]]
            total += 1 + len(leaf_nodes)
            sub_nodes.append(make_topic(f"{st['code']} {st['title']}", leaf_nodes))
        total += 1
        section_nodes.append(make_topic(f"{sec['code']} {sec['title']}", sub_nodes))

    extra_nodes = []
    for ex in doc["extras"]:
        leaf_nodes = [make_topic(n) for n in ex["nodes"]]
        total += 1 + len(leaf_nodes)
        extra_nodes.append(make_topic(ex["title"], leaf_nodes))

    root_title = f"{doc['root_title']}\nPengajian Kejuruteraan Awam Tingkatan 4 KSSM"
    root_topic = make_topic(root_title, section_nodes + extra_nodes)
    root_topic["structureClass"] = "org.xmind.ui.map.clockwise"

    sheet = {
        "id": hashlib.md5(f"{doc['slug']}:sheet".encode()).hexdigest(),
        "revisionId": str(uuid.UUID(hashlib.md5(f"{doc['slug']}:revision".encode()).hexdigest())),
        "class": "sheet",
        "title": f"Bab {doc['chapter']} — {doc['title']}",
        "rootTopic": root_topic,
        "topicOverlapping": "overlap",
        "arrangeableLayerOrder": [root_topic["id"]],
        "zones": [],
        "extensions": base["extensions"],
        "theme": base["theme"],
    }
    content = [sheet]
    metadata = {
        "dataStructureVersion": "3",
        "layoutEngineVersion": "5",
        "creator": {"name": "Xmind", "version": "27.01.05089"},
    }
    manifest = {"file-entries": {"content.json": {}, "metadata.json": {}}}

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("content.json", json.dumps(content, ensure_ascii=False))
        z.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False))
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
    return total


# --------------------------------------------------------------------------
# FreeMind
# --------------------------------------------------------------------------

def _attr(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("\n", "&#10;")
    )


def build_mm(doc: dict, path: Path) -> int:
    counter = 0

    def node_open(text: str, depth: int, extra: str = "") -> str:
        nonlocal counter
        counter += 1
        return f'{"  " * (depth + 1)}<node TEXT="{_attr(text)}" ID="ID_{counter}"{extra}>'

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<map version="1.0.1">']
    lines.append(node_open(f"{doc['root_title']}\nPengajian Kejuruteraan Awam Tingkatan 4 KSSM", 0))
    depth = 1
    for sec in doc["sections"]:
        lines.append(node_open(f"{sec['code']} {sec['title']}", depth, ' POSITION="right"'))
        for st in sec["subtopics"]:
            lines.append(node_open(f"{st['code']} {st['title']}", depth + 1))
            for n in st["nodes"]:
                lines.append(
                    f'{"  " * (depth + 3)}<node TEXT="{_attr(n)}" ID="ID_{counter + 1}"/>'
                )
                counter += 1
            lines.append(f'{"  " * (depth + 2)}</node>')
        lines.append(f'{"  " * (depth + 1)}</node>')
    for ex in doc["extras"]:
        lines.append(node_open(ex["title"], depth, ' POSITION="right"'))
        for n in ex["nodes"]:
            lines.append(
                f'{"  " * (depth + 2)}<node TEXT="{_attr(n)}" ID="ID_{counter + 1}"/>'
            )
            counter += 1
        lines.append(f'{"  " * (depth + 1)}</node>')
    lines.append("  </node>")
    lines.append("</map>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return counter


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

CSS = """
@page { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: #FFFFFF; }
body { font-family: 'Avenir Next', 'Helvetica Neue', Arial, sans-serif; color: #1F2937; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page {
  width: 1122px; height: 792px; padding: 18px 24px 10px;
  display: flex; flex-direction: column; overflow: hidden;
  page-break-after: always; break-after: page; background: #FFFFFF;
}
.page:last-child { page-break-after: auto; break-after: auto; }
.page-header {
  display: flex; justify-content: space-between; align-items: baseline;
  font-size: 9.5px; font-weight: 600; letter-spacing: 0.09em; text-transform: uppercase;
  color: #64748B; padding-bottom: 6px; border-bottom: 1px solid #E2E8F0; margin-bottom: 10px; flex: 0 0 auto;
}
.page-header .right { color: #94A3B8; font-weight: 500; }
.page-main { flex: 1 1 auto; min-height: 0; position: relative; }
.page-main svg { display: block; width: 100%; height: 100%; }
.page-main svg text { font-family: 'Avenir Next', 'Helvetica Neue', Arial, sans-serif; }
.page-footer {
  display: flex; justify-content: space-between; align-items: baseline;
  font-size: 8.5px; color: #94A3B8; margin-top: 6px; flex: 0 0 auto; letter-spacing: 0.01em;
}
.rev-grid { display: grid; grid-template-columns: 1fr 1.12fr 1fr; gap: 14px; height: 100%; }
.rev-col { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
.rev-card {
  border: 1px solid #E2E8F0; border-top: 4px solid var(--c); border-radius: 8px;
  padding: 11px 14px 12px; background: #FFFFFF; flex: 0 0 auto;
}
.rev-card h3 {
  margin: 0 0 7px; font-size: 11px; font-weight: 700; letter-spacing: 0.06em;
  text-transform: uppercase; color: var(--c);
}
.rev-card ol, .rev-card ul { margin: 0; padding-left: 16px; }
.rev-card li { font-size: 10.2px; line-height: 1.42; margin-bottom: 4px; }
.rev-card li:last-child { margin-bottom: 0; }
.rev-card ul.facts li { margin-bottom: 4px; }
.gloss-list { display: flex; flex-direction: column; gap: 5px; }
.gloss-item { font-size: 10px; line-height: 1.35; }
.gloss-term { font-weight: 700; color: #334155; }
.gloss-term::after { content: ' — '; font-weight: 400; color: #94A3B8; }
.gloss-def { color: #374151; }
.compare { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.compare h4 { margin: 0 0 4px; font-size: 9.4px; font-weight: 700; letter-spacing: 0.03em; color: #475569; }
.compare ul { margin: 0; padding-left: 14px; }
.compare li { font-size: 9.8px; line-height: 1.38; margin-bottom: 2px; }
""".strip()


def build_html(doc: dict, path: Path) -> int:
    overview_svgs = build_overview_svgs(doc)
    section_pages = build_section_svgs(doc)
    revision_html = build_revision_html(doc)

    raw_pages: list[tuple[str, str]] = [
        ("overview", f'<div class="page-main">{svg}</div>') for svg in overview_svgs
    ]
    for sp in section_pages:
        raw_pages.append(("section", f'<div class="page-main">{sp["svg"]}</div>'))
    raw_pages.append(("revision", f'<div class="page-main">{revision_html}</div>'))

    total = len(raw_pages)
    page_html = []
    for i, (kind, inner) in enumerate(raw_pages, 1):
        header = (
            f'<div class="page-header"><span>{esc(doc["subject"])}</span>'
            f'<span class="right">Bab {doc["chapter"]} — {esc(doc["title"])}</span></div>'
        )
        footer = (
            f'<div class="page-footer"><span>{esc(doc["footer"])}</span>'
            f'<span>{i} / {total}</span></div>'
        )
        page_html.append(
            f'<section class="page" data-page="{i}" data-kind="{kind}">\n'
            f"  {header}\n  {inner}\n  {footer}\n</section>"
        )

    html_doc = (
        "<!DOCTYPE html>\n"
        '<html lang="ms">\n<head>\n<meta charset="utf-8">\n'
        f"<title>Bab {doc['chapter']} — {esc(doc['title'])} (Pengajian Kejuruteraan Awam Tingkatan 4 KSSM)</title>\n"
        f"<style>\n{CSS}\n</style>\n</head>\n<body>\n"
        + "\n".join(page_html)
        + "\n</body>\n</html>\n"
    )
    path.write_text(html_doc, encoding="utf-8")
    return total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("outline", help="path to chapter outline JSON")
    ap.add_argument("--root", default=str(ROOT), help="output directory")
    args = ap.parse_args()

    outline_path = Path(args.outline)
    doc = json.loads(outline_path.read_text())
    out_root = Path(args.root)
    out_root.mkdir(parents=True, exist_ok=True)
    slug = doc["slug"]
    out_dir = out_root / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    mm_path = out_dir / f"{slug}.mm"
    xmind_path = out_dir / f"{slug}.xmind"
    html_path = out_dir / f"{slug}-print.html"

    n_topics = build_mm(doc, mm_path)
    n_xmind = build_xmind(doc, xmind_path)
    n_pages = build_html(doc, html_path)

    print(f"built {slug}: {n_pages} print pages, {n_topics} FreeMind topics, {n_xmind} XMind topics")
    for p in (mm_path, xmind_path, html_path):
        print(f"  {p}")


if __name__ == "__main__":
    main()
