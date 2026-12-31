---
name: bilingual-book-translation
description: >-
  Use this skill when translating an entire book (especially scanned or image-based PDFs)
  into publication-grade bilingual Markdown (.md), AsciiDoc (.adoc), and mobile reader
  assets (structured book.json, precompiled HTML, EPUB 3) with consistent terminology,
  OCR proofreading, parallel chapter workflows, and automated QA.
---

# Bilingual Book Translation Workflow

Translate a full-length book into clean, 1:1 paragraph-aligned bilingual Markdown and/or
AsciiDoc using a 6-stage engineering pipeline.

## Stage 1: Inspect & Extract Source Text

1. Inspect the source file (`read_file` on front matter, TOC, sample body pages, and back
   index) to confirm book metadata, page-number offset, layout, and whether text is embedded
   or scanned.
2. **For scanned PDFs on macOS**, compile and run [ocr_pdf.swift](./scripts/ocr_pdf.swift):
   - Compile **inside the sandbox** with module caches redirected to `/tmp`:
     ```bash
     mkdir -p /tmp/swift-module-cache /tmp/clang-cache
     TMPDIR=/tmp CLANG_MODULE_CACHE_PATH=/tmp/clang-cache \
       swiftc -O -module-cache-path /tmp/swift-module-cache \
       <skill_dir>/scripts/ocr_pdf.swift -o /tmp/ocr_pdf
     ```
   - Run **only** `/tmp/ocr_pdf <pdf> <start_page> <end_page> <out.jsonl>`. If the preflight
     check fails due to sandbox blocking Vision XPC services, retry that single binary
     command with `BypassSandbox: true` (keeping `toolSummary` identical).
3. **Mandatory OCR Gap Scan** (do not rely on OCR confidence alone):
   - Scan `out.jsonl` for vertical gaps exceeding ~1.8× median line spacing (`dy > 0.048`),
     unexpected top gaps (`first_y > 0.13` on non-chapter-start pages), and bottom gaps on
     non-chapter-end pages.
   - Visually inspect every flagged page via `read_file` (`ContentLayers=["page_image"]`)
     and patch any skipped lines before chapter splitting.

## Stage 2: Clean & Split into Chapters

1. Strip running headers (`y < 0.095`) and footers/signature marks (`y > 0.896`).
2. Compute per-page body left margin from median `x` of full-width lines to detect:
   - Paragraph first-line indents
   - Deeply indented verse / block quotes
   - Bottom-of-page footnotes — **buffer footnotes until the active paragraph ends** so
     cross-page paragraphs are never split.
3. Rejoin line-break hyphens while preserving true compounds, and emit `chapters_en/*.md`
   with `<!-- block:N type:... pdf:P -->` markers for easy visual cross-checking.

## Stage 3: Build Translation Bible & Front Matter

1. Mine the TOC and back Index (if present) to author `TRANSLATION_BIBLE.md` containing:
   - Book/part/chapter titles, core terminology glossary, proper-noun/title table
   - Style guide, original-spelling retention rules, and bilingual Markdown conventions
   - See [qa_and_formatting.md](./references/qa_and_formatting.md) for templates.
2. Produce `chapters_bilingual/00-frontmatter.md` (title info, epigraph, preface) first as
   the tonal and formatting benchmark.

## Stage 4: Parallel Proofread & Translate (`run_workflow`)

1. Read the `run-workflow` skill before scripting.
2. Fan out chapters in resumable batches of 5–6 using `parallel(...)` (skip outputs that
   already exist and exceed a minimum size threshold).
3. Instruct each chapter agent to:
   - Read `TRANSLATION_BIBLE.md` and its `chapters_en/<ch>.md`.
   - Proofread OCR text (fixing small-caps openings, stray page-number blocks, broken
     hyphens, em-dashes `—`, italics, and unclosed quotes), consulting the PDF page images
     via `read_file` whenever uncertain.
   - Translate every paragraph, poem, and footnote 1:1 with zero omissions, removing all
     intermediate HTML comments and `[FOOTNOTE]` markers.

## Stage 5: Automated Full-Book QA

Before assembling the final book, run the QA audit specified in
[qa_and_formatting.md](./references/qa_and_formatting.md) and confirm **0 issues**:
- Strictly alternating `>` (English) and plain (Chinese) blocks with equal counts per chapter.
- Cleaned English word count within expected delta of extracted source.
- Stable ZH-character-to-EN-word ratio across all chapters (typically ~1.45–1.90).
- All footnote references match definitions; zero leftover `<!--`, `[FOOTNOTE]`, or OCR
  garbage glyphs.

## Stage 6: Assemble Markdown, AsciiDoc & Reader Assets

1. **Markdown**: Assemble `<Book>-Bilingual.md` with TOC, Part/Chapter hierarchy, and
   chapter-namespaced footnotes (`[^ch02-1]`) to prevent collisions across chapters. Add a
   `README.md` index linking full and per-chapter files.
2. **AsciiDoc** (when requested): Run [md_to_adoc.py](./scripts/md_to_adoc.py) to generate
   per-chapter `chapters_adoc/*.adoc`, a modular `book.adoc` (`include::`), and a
   standalone `<Book>-Bilingual.adoc` using `:doctype: book`, `____` quote blocks,
   `[verse]` blocks, unconstrained italics `__...__`, and shared inline footnotes
   (`footnote:id[...]` / `footnote:id[]`).
3. **Reader Assets (`dist/`)** (for iOS / Web / E-Reader apps): Run
   [build_reader_assets.py](./scripts/build_reader_assets.py) to compile:
   - `dist/book.json` (`schemaVersion: "1.0"`, per-block `{id, type, en, zh, footnotes}` for
     native SwiftUI/UIKit `Codable` readers)
   - `dist/<Book>-Bilingual.html` (standalone responsive HTML with bilingual/EN/ZH toggle,
     light/sepia/dark themes, and `WKWebView` JS control hooks)
   - `dist/<Book>-Bilingual.epub` (EPUB 3 via `pandoc` with chapter-split XHTML and
     bilingual CSS; pass `--skip-epub` if `pandoc` is unavailable)
