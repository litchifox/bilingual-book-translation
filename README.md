# bilingual-book-translation

An Agent Skill for translating full-length books (especially scanned / image-based PDFs) into publication-grade **1:1 bilingual Markdown (`.md`)** and **AsciiDoc (`.adoc`)** editions.

一个面向 AI Agent 的工程化整书双语翻译 Skill，支持将整本英文书籍（尤其是扫描版图像 PDF）高质量转化为 **1:1 逐段对照的 Markdown 与 AsciiDoc 出版级双语版本**。

---

## Features / 核心特性

- **macOS Native Vision OCR (`scripts/ocr_pdf.swift`)**: High-accuracy parallel OCR via `PDFKit` + `Vision` (`VNRecognizeTextRequest`), preserving normalized bounding-box coordinates `(x, y, w, h)` and confidence scores, with fast 1-page preflight checks and sandbox-friendly compilation flags.
- **Mandatory Vertical Gap Auditing**: Catches silent OCR skipped lines that confidence scores alone miss, prompting targeted visual inspection of original PDF pages.
- **Layout-Aware Chapter Splitting**: Per-page median margin detection for paragraph indents, verse blocks, header/footer removal, and buffered footnote emission that never splits cross-page paragraphs.
- **Translation Bible + Resumable Parallel Workflow**: Standardizes glossary, proper nouns, and prose style first, then fans out chapters in resumable batches with per-chapter OCR proofreading against original page scans.
- **Automated Full-Book QA**: Verifies strict 1:1 EN/ZH block alternation, word-count parity, ZH/EN character ratios, footnote closure, and zero OCR artifact leakage.
- **Publication-Grade AsciiDoc Builder (`scripts/md_to_adoc.py`)**: Generates `:doctype: book` standalone and modular (`book.adoc` + `include::`) AsciiDoc editions with `____` quote blocks, `[verse]` poetry blocks, CJK-safe unconstrained italics (`__...__`), and shared inline footnotes (`footnote:id[...]` / `footnote:id[]`).

---

## Repository Layout / 目录结构

```text
bilingual-book-translation/
├── SKILL.md                         # Main Agent Skill instructions
├── README.md                        # Repository overview
├── references/
│   └── qa_and_formatting.md         # Formatting specs & automated QA checklist
└── scripts/
    ├── ocr_pdf.swift                # macOS PDFKit + Vision OCR extractor
    └── md_to_adoc.py                # Bilingual Markdown -> AsciiDoc converter
```

---

## Installation / 安装使用

### Workspace-scoped (Antigravity / `.agents`)
Copy this folder into your project's `.agents/skills/` directory:

```bash
cp -R bilingual-book-translation /path/to/workspace/.agents/skills/
```

### Global (Machine-wide)
Copy this folder into `~/.gemini/config/skills/`:

```bash
mkdir -p ~/.gemini/config/skills
cp -R bilingual-book-translation ~/.gemini/config/skills/
```
