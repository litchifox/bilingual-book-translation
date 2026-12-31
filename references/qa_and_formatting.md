# Bilingual Formatting Specs & QA Checklist

## 1. Bilingual Markdown Format

- Chapter heading: `# Chapter I: English Title / 第一章：中文标题`
- Body paragraphs (strict 1:1 alternation):
  ```markdown
  > Proofread English paragraph preserving original edition spelling and em-dashes (—).

  自然流畅、风格统一的中文译段。
  ```
- Verse / multi-line quotes: italicize English lines inside `>` with trailing two spaces
  for line breaks; mirror line breaks in Chinese below.
- Chapter footnotes: mark `[^1]` in both English and Chinese paragraphs; define after `---`
  at chapter end as `[^1]: English note / 中文译注`.
- Combined book footnotes: rewrite `[^n]` to `[^chXX-n]` per chapter so definitions never
  collide.

## 2. AsciiDoc Conventions (Avoid Common Pitfalls)

- Header attributes: `:doctype: book`, `:encoding: utf-8`, `:toc: left`, `:toclevels: 2`,
  `:sectanchors:`, `:sectlinks:`, `:partnums!:`, `:sectnums!:`.
- Use `[preface]` on front-matter sections, `= Part ...` for book parts, and `== Chapter ...`
  for chapters.
- Use `____` delimited quote blocks for English prose and `[verse]` + `____` for English
  poetry; use trailing ` +` for Chinese verse line breaks.
- Convert Markdown `*italic*` to **unconstrained** AsciiDoc italics `__italic__` (never
  single `_italic_`, which fails to render adjacent to CJK punctuation such as `（_word_）`).
- Keep bold as unconstrained `**bold**`.
- Convert repeated chapter footnotes to AsciiDoc shared inline footnotes: first occurrence
  uses `footnote:chXX-N[body]` (escaping any `]` as `\]`), subsequent occurrences in the
  same chapter use `footnote:chXX-N[]`.
- Scan final `.adoc` for syntax traps: unconverted `[^`, unbalanced `____` counts, stray
  single `*`, unintended `::` or `--`, or lines starting with `.` / `//`.

## 3. Automated QA Audit Checklist

Run a Python audit across all `chapters_bilingual/*.md` files verifying:
1. `len(en_blocks) == len(zh_blocks)` and strict `EN -> ZH -> EN -> ZH` alternation.
2. `abs(en_words - src_words) / src_words <= 0.04` (accounting only for removed OCR noise
   and relocated footnotes).
3. `1.35 <= zh_chars / en_words <= 2.50` per chapter (flags accidental omissions or summaries).
4. `set(footnote_refs) == set(footnote_defs)` both per chapter and in the combined book.
5. Zero occurrences of `<!--`, `[FOOTNOTE]`, or OCR corruption glyphs (`ı`, `₺`, `₴`, `ạ`, `ằ`, `‹`, `›`).
