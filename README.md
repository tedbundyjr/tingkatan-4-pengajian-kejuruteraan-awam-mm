# Pengajian Kejuruteraan Awam Tingkatan 4 KSSM — Mindmap Notes

Mindmap study notes for the KSSM Pengajian Kejuruteraan Awam (MPET) Tingkatan 4 textbook (Malaysia), covering Bab 1–4.

**Changelog:** [v1.0](CHANGELOG.md) — initial public release.

Each chapter folder contains:

- **XMind map** (`.xmind`) — full topic tree: content sections and subtopics plus Inti Pati, Rumus & Formula, Teknik Penyelesaian, Fakta Pantas, Glosari, and Soalan Ulang Kaji
- **FreeMind map** (`.mm`) — XML mindmap, importable into FreeMind or XMind
- **Printable pack** (`-print.pdf`, A4 landscape) — overview mindmap, one page per section, and an *Ulang Kaji Pantas* revision sheet
- **Black & white print pack** (`-print-bw.pdf`) — same layout, grayscale-optimised for mono laser printers (solid black root, dark-gray branch bars, white leaf cards, no colour tints)
- **HTML sources** (`-print.html`, `-print-bw.html`) — print-ready sources for the PDFs

## Chapters

| Bab | Tajuk | Sections | Topics | Print | B&W |
|---:|---|---:|---:|---|---|
| 01 | [Pengenalan kepada Kejuruteraan Awam](bab-01-pengenalan-kepada-kejuruteraan-awam/) | 4 | 245 | [PDF](bab-01-pengenalan-kepada-kejuruteraan-awam/bab-01-pengenalan-kepada-kejuruteraan-awam-print.pdf) | [PDF](bab-01-pengenalan-kepada-kejuruteraan-awam/bab-01-pengenalan-kepada-kejuruteraan-awam-print-bw.pdf) |
| 02 | [Bahan dan Struktur Binaan](bab-02-bahan-dan-struktur-binaan/) | 3 | 262 | [PDF](bab-02-bahan-dan-struktur-binaan/bab-02-bahan-dan-struktur-binaan-print.pdf) | [PDF](bab-02-bahan-dan-struktur-binaan/bab-02-bahan-dan-struktur-binaan-print-bw.pdf) |
| 03 | [Pembinaan Bangunan](bab-03-pembinaan-bangunan/) | 4 | 257 | [PDF](bab-03-pembinaan-bangunan/bab-03-pembinaan-bangunan-print.pdf) | [PDF](bab-03-pembinaan-bangunan/bab-03-pembinaan-bangunan-print-bw.pdf) |
| 04 | [Ukur Kejuruteraan](bab-04-ukur-kejuruteraan/) | 1 | 170 | [PDF](bab-04-ukur-kejuruteraan/bab-04-ukur-kejuruteraan-print.pdf) | [PDF](bab-04-ukur-kejuruteraan/bab-04-ukur-kejuruteraan-print-bw.pdf) |

Total: **934 topics** across **45 A4 landscape pages** (colour and B&W).

See [docs/PROJECT-OVERVIEW.md](docs/PROJECT-OVERVIEW.md) for the full section list and file links per chapter.

## Repository layout

```text
.
├── README.md
├── CHANGELOG.md
├── docs/
│   └── PROJECT-OVERVIEW.md
├── bab-01-pengenalan-kepada-kejuruteraan-awam/
│   ├── bab-01-pengenalan-kepada-kejuruteraan-awam.xmind
│   ├── bab-01-pengenalan-kepada-kejuruteraan-awam.mm
│   ├── bab-01-pengenalan-kepada-kejuruteraan-awam-print.pdf
│   ├── bab-01-pengenalan-kepada-kejuruteraan-awam-print-bw.pdf
│   ├── bab-01-pengenalan-kepada-kejuruteraan-awam-print.html
│   └── bab-01-pengenalan-kepada-kejuruteraan-awam-print-bw.html
├── bab-02-bahan-dan-struktur-binaan/
├── bab-03-pembinaan-bangunan/
├── bab-04-ukur-kejuruteraan/
├── outlines/                    # chapter source outlines (JSON)
└── tools/                       # build, render, verify, overview and B&W scripts
```

Files follow the pattern `bab-<nn>-<slug>.{xmind,mm}` and `bab-<nn>-<slug>-print{,-bw}.{pdf,html}`.

## How to use

- **XMind**: open the `.xmind` file directly (XMind 2020+ / v26–27).
- **FreeMind**: open the `.mm` file in FreeMind, or import it into XMind (`File → Import → FreeMind`).
- **Print (colour)**: open `-print.pdf` and print at **100% scale**, A4 landscape (297 × 210 mm), no fit-to-page scaling. To print from a browser, open `-print.html` and use the browser's print dialog (A4 landscape, margins off, background graphics on).
- **Print (black & white)**: open `-print-bw.pdf` — same pages and layout, tuned for mono printers (black root, dark-gray branches, white leaf cards, black text, no colour tints).

## Rebuilding

Requires Python 3 with Pillow, Playwright + Chromium, `xmllint`, and `pdfinfo` (Poppler). In this environment use `python3.14` (the default `python3` lacks Pillow and Playwright).

```bash
python3 tools/build_all.py                       # rebuild and verify all 4 chapters
python3 tools/build.py outlines/bab-01-pengenalan-kepada-kejuruteraan-awam.json
python3 tools/render_pdf.py bab-01-pengenalan-kepada-kejuruteraan-awam/bab-01-pengenalan-kepada-kejuruteraan-awam-print.html
python3 tools/verify.py outlines/bab-01-pengenalan-kepada-kejuruteraan-awam.json
python3 tools/make_overview.py                   # regenerate docs/PROJECT-OVERVIEW.md
python3 tools/make_bw.py                         # regenerate the B&W print packs
```

`tools/make_bw.py` rewrites each `-print.html` to the grayscale palette and renders `-print-bw.pdf` with the same A4 landscape settings (requires Playwright Chromium and `pdfinfo`).

`tools/extract.py` extracts chapter text from the textbook PDF for outline drafting. The PDF itself is not included; pass its path explicitly:

```bash
python3 tools/extract.py --pdf "/path/to/T4 BT PKA - Pengajian Kejuruteraan Awam_Tingkatan 4 MPET.pdf"
```

The textbook PDF has a text layer, so `tools/extract.py` reads each page with `pdftotext -layout` and caches the text under `/tmp/pka4`.

## Source and usage

Built from the KSSM Pengajian Kejuruteraan Awam Tingkatan 4 textbook (`T4 BT PKA - Pengajian Kejuruteraan Awam_Tingkatan 4 MPET.pdf`, KPM 2019). Textbook content © Kementerian Pendidikan Malaysia; these notes are a study aid derived from the textbook for personal revision.
