#!/usr/bin/env python3
"""Convert 1:1 bilingual Markdown chapter files into publication-grade AsciiDoc (.adoc)."""

import argparse
import glob
import json
import os
import re
import sys


def md_inline_to_adoc(text: str) -> str:
    """Convert Markdown inline bold/italic to unconstrained AsciiDoc syntax safe beside CJK."""
    bolds = []

    def save_bold(m):
        bolds.append(m.group(1))
        return f"\x00BOLD{len(bolds) - 1}\x00"

    text = re.sub(r"\*\*(.+?)\*\*", save_bold, text)
    text = re.sub(r"\*([^*\n]+?)\*", r"__\1__", text)
    for i, b in enumerate(bolds):
        text = text.replace(f"\x00BOLD{i}\x00", f"**{b}**")
    return text


def convert_frontmatter_md(md_text: str) -> str:
    """Convert a front-matter Markdown file (with ## subheadings) into [preface] AsciiDoc sections."""
    sections = re.split(r"(?m)^##\s+", md_text.strip())
    out = []
    for sec in sections[1:]:
        lines = sec.strip().splitlines()
        heading = lines[0].strip()
        rest = "\n".join(lines[1:]).strip()
        rest = re.sub(r"(?m)^---\s*$", "", rest).strip()
        chunks = [c.strip() for c in re.split(r"\n\s*\n", rest) if c.strip()]
        blocks = [f"[preface]\n== {heading}"]
        for c in chunks:
            c_lines = [ln for ln in c.splitlines() if ln.strip()]
            is_en = all(ln.lstrip().startswith(">") for ln in c_lines)
            if is_en:
                cleaned = [re.sub(r"^>\s?", "", ln).rstrip() for ln in c_lines]
                attrib = None
                if len(cleaned) > 1 and re.match(r"^[—–-]+\s*", cleaned[-1]):
                    attrib = re.sub(r"^[—–-]+\s*", "", cleaned.pop()).replace("**", "").strip()
                converted = [md_inline_to_adoc(ln) for ln in cleaned]
                if len(converted) > 1:
                    hdr = f"[verse, {attrib}]" if attrib else "[verse]"
                    blocks.append(f"{hdr}\n____\n" + "\n".join(converted) + "\n____")
                else:
                    blocks.append("____\n" + converted[0] + "\n____")
            else:
                converted = [md_inline_to_adoc(ln.rstrip()) for ln in c_lines]
                if len(converted) > 1:
                    blocks.append(
                        "\n".join(
                            (ln + " +" if i < len(converted) - 1 else ln)
                            for i, ln in enumerate(converted)
                        )
                    )
                else:
                    blocks.append(converted[0])
        out.append("\n\n".join(blocks))
    return "\n\n".join(out) + "\n"


def convert_chapter_md(md_text: str, ch_id: str) -> str:
    """Convert a single bilingual chapter Markdown file into AsciiDoc."""
    parts = re.split(r"\n---\n", md_text.strip(), maxsplit=1)
    body = parts[0].strip()
    fn_sec = parts[1].strip() if len(parts) > 1 else ""

    fn_map = {}
    if fn_sec:
        for m in re.finditer(r"^\[\^([^\]]+)\]:\s*(.+)$", fn_sec, flags=re.M):
            fn_map[m.group(1)] = m.group(2).strip()

    lines = body.splitlines()
    title = re.sub(r"^#\s+", "", lines[0]).strip()
    rest = "\n".join(lines[1:]).strip()
    chunks = [c.strip() for c in re.split(r"\n\s*\n", rest) if c.strip()]

    seen_fns = set()

    def apply_footnotes(txt: str) -> str:
        def repl(m):
            local_id = m.group(1)
            gid = f"ch{ch_id}-{local_id}"
            if local_id not in fn_map:
                raise ValueError(f"Missing footnote definition [^{local_id}] in chapter {ch_id}")
            if gid not in seen_fns:
                seen_fns.add(gid)
                fn_body = md_inline_to_adoc(fn_map[local_id]).replace("]", r"\]")
                return f"footnote:{gid}[{fn_body}]"
            return f"footnote:{gid}[]"

        return re.sub(r"\[\^([^\]]+)\]", repl, txt)

    out_blocks = [f"== {title}"]
    for c in chunks:
        c_lines = [ln for ln in c.splitlines() if ln.strip()]
        is_en = all(ln.lstrip().startswith(">") for ln in c_lines)
        if is_en:
            cleaned = [re.sub(r"^>\s?", "", ln).rstrip() for ln in c_lines]
            converted = [apply_footnotes(md_inline_to_adoc(ln)) for ln in cleaned]
            if len(converted) > 1:
                out_blocks.append("[verse]\n____\n" + "\n".join(converted) + "\n____")
            else:
                out_blocks.append("____\n" + converted[0] + "\n____")
        else:
            converted = [apply_footnotes(md_inline_to_adoc(ln.rstrip())) for ln in c_lines]
            if len(converted) > 1:
                out_blocks.append(
                    "\n".join(
                        (ln + " +" if i < len(converted) - 1 else ln)
                        for i, ln in enumerate(converted)
                    )
                )
            else:
                out_blocks.append(converted[0])

    return "\n\n".join(out_blocks) + "\n"


def validate_adoc(text: str) -> None:
    if "[^" in text:
        raise AssertionError("Unconverted Markdown footnote syntax [^ found")
    if "<!--" in text:
        raise AssertionError("Leftover HTML comment <!-- found")
    delim_count = len(re.findall(r"^____$", text, flags=re.M))
    if delim_count % 2 != 0:
        raise AssertionError(f"Unbalanced ____ quote delimiters: {delim_count}")
    no_bold = re.sub(r"\*\*[^*\n]+?\*\*", "", text)
    stray = re.findall(r"\*", no_bold)
    if stray:
        raise AssertionError(f"Found {len(stray)} stray single asterisks outside bold")


def main():
    parser = argparse.ArgumentParser(description="Convert bilingual Markdown chapters to AsciiDoc.")
    parser.add_argument("--input-dir", required=True, help="Directory containing 00-frontmatter.md and numbered chapter .md files")
    parser.add_argument("--output-dir", required=True, help="Book root directory where chapters_adoc/, book.adoc, and standalone .adoc will be written")
    parser.add_argument("--title", required=True, help="Bilingual book title, e.g. 'The Conquest of Happiness / 幸福之路'")
    parser.add_argument("--author", required=True, help="Bilingual author line, e.g. 'Bertrand Russell / 伯特兰·罗素'")
    parser.add_argument("--edition", default="", help="Optional original edition metadata line")
    parser.add_argument("--output-name", default="Book-Bilingual.adoc", help="Filename for standalone combined AsciiDoc")
    parser.add_argument("--parts-json", default="", help="Optional JSON mapping chapter prefix (e.g. '01', '10') to part heading")
    args = parser.parse_args()

    adoc_ch_dir = os.path.join(args.output_dir, "chapters_adoc")
    os.makedirs(adoc_ch_dir, exist_ok=True)

    part_starts = json.loads(args.parts_json) if args.parts_json else {}

    header_lines = [
        f"= {args.title}",
        args.author,
        ":doctype: book",
        ":encoding: utf-8",
        ":lang: zh-CN",
        ":toc: left",
        ":toc-title: Contents / 目录",
        ":toclevels: 2",
        ":sectanchors:",
        ":sectlinks:",
        ":partnums!:",
        ":sectnums!:",
    ]
    if args.edition:
        header_lines.append("")
        header_lines.append(f"**Original Edition / 底本**：{args.edition}")
    doc_header = "\n".join(header_lines)

    combined_sections = [doc_header]
    include_sections = [doc_header]

    md_files = sorted(glob.glob(os.path.join(args.input_dir, "[0-9][0-9]-*.md")))
    if not md_files:
        sys.exit(f"No numbered chapter Markdown files found in {args.input_dir}")

    for path in md_files:
        fname = os.path.basename(path)
        stem = os.path.splitext(fname)[0]
        prefix = fname[:2]
        md_text = open(path, encoding="utf-8").read()

        if prefix == "00":
            adoc_body = convert_frontmatter_md(md_text)
        else:
            if prefix in part_starts:
                part_hdr = f"= {part_starts[prefix]}"
                combined_sections.append(part_hdr)
                include_sections.append(part_hdr)
            adoc_body = convert_chapter_md(md_text, prefix)

        ch_out = os.path.join(adoc_ch_dir, f"{stem}.adoc")
        with open(ch_out, "w", encoding="utf-8") as f:
            f.write(adoc_body)

        combined_sections.append(adoc_body.strip())
        include_sections.append(f"include::chapters_adoc/{stem}.adoc[]")

    combined_text = "\n\n".join(combined_sections) + "\n"
    validate_adoc(combined_text)

    combined_path = os.path.join(args.output_dir, args.output_name)
    with open(combined_path, "w", encoding="utf-8") as f:
        f.write(combined_text)

    master_path = os.path.join(args.output_dir, "book.adoc")
    with open(master_path, "w", encoding="utf-8") as f:
        f.write("\n\n".join(include_sections) + "\n")

    delim_pairs = len(re.findall(r"^____$", combined_text, flags=re.M)) // 2
    fn_count = len(re.findall(r"footnote:ch\d+-\d+\[[^\]]+\]", combined_text))
    print(f"Wrote {combined_path} ({os.path.getsize(combined_path):,} bytes, {delim_pairs} quote blocks, {fn_count} footnotes)")
    print(f"Wrote modular master {master_path} with {len(md_files)} chapter includes")


if __name__ == "__main__":
    main()
