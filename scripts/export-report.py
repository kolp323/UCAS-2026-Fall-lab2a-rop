#!/usr/bin/env python3
"""
Export EX2A Markdown report into both formatted PDF (via PyMuPDF Story)
and editable DOCX (via python-docx), then validate PDF page count >= 4.
"""

from __future__ import annotations

import argparse
import html
import os
import re
from pathlib import Path
from typing import List, Tuple

import fitz  # PyMuPDF
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


def inline_md_to_html(text: str) -> str:
    """Convert inline markdown (**bold**, `code`, math-ish, links) to safe HTML."""
    escaped = html.escape(text, quote=False)
    # Inline code first
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    # Bold
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    # Italic (avoid breaking snake_case)
    escaped = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"<em>\1</em>", escaped)
    # Simple LaTeX display inline cleanup for readability
    escaped = escaped.replace("$$", "")
    return escaped


def strip_md_inline(text: str) -> str:
    """Strip basic markdown markers for plain DOCX text runs."""
    s = text.replace("$$", "")
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"\1", s)
    return s


def parse_markdown_blocks(md_text: str) -> List[Tuple[str, object]]:
    """Lightweight parser for headings, paragraphs, lists, tables, blockquotes, code blocks, hr."""
    lines = md_text.replace("\r\n", "\n").split("\n")
    blocks: List[Tuple[str, object]] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^-{3,}$", stripped):
            blocks.append(("hr", None))
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing fence
            blocks.append(("code", (lang, "\n".join(code_lines))))
            continue

        # Headings
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            blocks.append((f"h{level}", m.group(2).strip()))
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append(("quote", " ".join(quote_lines)))
            continue

        # Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
            header = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row)
                i += 1
            blocks.append(("table", (header, rows)))
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]).strip())
                i += 1
            blocks.append(("ul", items))
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip())
                i += 1
            blocks.append(("ol", items))
            continue

        # Paragraph
        para_lines = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith("#")
                or nxt.startswith("```")
                or nxt.startswith(">")
                or nxt.startswith("|")
                or re.match(r"^-{3,}$", nxt)
                or re.match(r"^[-*]\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        blocks.append(("p", " ".join(para_lines)))

    return blocks


def blocks_to_html(blocks: List[Tuple[str, object]]) -> str:
    parts = ["<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>"]
    for kind, data in blocks:
        if kind in ("h1", "h2", "h3", "h4"):
            parts.append(f"<{kind}>{inline_md_to_html(str(data))}</{kind}>")
        elif kind == "hr":
            parts.append("<hr/>")
        elif kind == "p":
            parts.append(f"<p>{inline_md_to_html(str(data))}</p>")
        elif kind == "quote":
            parts.append(f"<blockquote>{inline_md_to_html(str(data))}</blockquote>")
        elif kind == "code":
            _, code_text = data
            parts.append(f"<pre><code>{html.escape(code_text)}</code></pre>")
        elif kind == "ul":
            lis = "".join(f"<li>{inline_md_to_html(it)}</li>" for it in data)
            parts.append(f"<ul>{lis}</ul>")
        elif kind == "ol":
            lis = "".join(f"<li>{inline_md_to_html(it)}</li>" for it in data)
            parts.append(f"<ol>{lis}</ol>")
        elif kind == "table":
            header, rows = data
            ths = "".join(f"<th>{inline_md_to_html(c)}</th>" for c in header)
            body_trs = []
            for row in rows:
                tds = "".join(f"<td>{inline_md_to_html(c)}</td>" for c in row)
                body_trs.append(f"<tr>{tds}</tr>")
            parts.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(body_trs)}</tbody></table>")
    parts.append("</body></html>")
    return "\n".join(parts)


def find_cjk_font() -> Tuple[str, str]:
    """Return (font_dir, font_filename) for an available Windows CJK TrueType font."""
    candidates = [
        (r"C:\Windows\Fonts", "Deng.ttf"),
        (r"C:\Windows\Fonts", "simhei.ttf"),
        (r"C:\Windows\Fonts", "msyh.ttc"),
        (r"C:\Windows\Fonts", "simsun.ttc"),
    ]
    for d, fn in candidates:
        if os.path.exists(os.path.join(d, fn)):
            return d, fn
    raise FileNotFoundError("No Windows CJK font found in C:\\Windows\\Fonts")


def export_pdf(blocks: List[Tuple[str, object]], out_pdf: Path) -> int:
    font_dir, font_file = find_cjk_font()
    html_body = blocks_to_html(blocks)
    css = f"""
    @font-face {{
        font-family: "CJKMain";
        src: url("{font_file}");
    }}
    body {{
        font-family: "CJKMain", sans-serif;
        font-size: 9.8pt;
        line-height: 1.55;
        color: #1f2328;
    }}
    h1 {{
        font-size: 16.5pt;
        color: #0b3d91;
        border-bottom: 1.5pt solid #0b3d91;
        padding-bottom: 4pt;
        margin-top: 0;
        margin-bottom: 10pt;
    }}
    h2 {{
        font-size: 13pt;
        color: #164e87;
        border-bottom: 0.75pt solid #d0d7de;
        padding-bottom: 2pt;
        margin-top: 14pt;
        margin-bottom: 6pt;
    }}
    h3 {{
        font-size: 11pt;
        color: #24292f;
        margin-top: 10pt;
        margin-bottom: 4pt;
    }}
    h4 {{
        font-size: 10.2pt;
        color: #1f2328;
        margin-top: 8pt;
        margin-bottom: 3pt;
    }}
    p {{
        margin-top: 3pt;
        margin-bottom: 5pt;
        text-align: justify;
    }}
    ul, ol {{
        margin-top: 2pt;
        margin-bottom: 6pt;
        padding-left: 16pt;
    }}
    li {{
        margin-bottom: 2.5pt;
    }}
    blockquote {{
        margin: 6pt 0;
        padding: 6pt 10pt;
        background-color: #f3f6fa;
        border-left: 3pt solid #164e87;
        color: #2c3e50;
    }}
    pre {{
        background-color: #f6f8fa;
        border: 0.5pt solid #d0d7de;
        padding: 6pt 8pt;
        font-family: "CJKMain", monospace;
        font-size: 8.2pt;
        line-height: 1.35;
        white-space: pre-wrap;
    }}
    code {{
        background-color: #f0f3f6;
        padding: 0 2pt;
        font-family: "CJKMain", monospace;
        font-size: 8.8pt;
    }}
    table {{
        width: 100%;
        border-collapse: separate;
        border-spacing: 0;
        margin: 6pt 0 8pt 0;
        font-size: 8.6pt;
    }}
    tr {{
        page-break-inside: avoid;
        break-inside: avoid;
    }}
    th {{
        background-color: #e8f0f8;
        color: #0b3d91;
        font-weight: bold;
        padding: 4pt 5pt;
        border: 0.5pt solid #b8c4d0;
        text-align: left;
    }}
    td {{
        padding: 3.5pt 5pt;
        border: 0.5pt solid #d0d7de;
        vertical-align: top;
    }}
    hr {{
        border: none;
        border-top: 0.6pt solid #d0d7de;
        margin: 8pt 0;
    }}
    """

    arch = fitz.Archive(font_dir)
    story = fitz.Story(html=html_body, user_css=css, archive=arch)

    mediabox = fitz.paper_rect("a4")
    where = mediabox + (48, 52, -48, -54)

    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    raw_pdf = out_pdf.with_suffix(".raw.pdf")
    writer = fitz.DocumentWriter(str(raw_pdf))
    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
    del writer

    # Add clean header/footer with page numbers and save directly to out_pdf
    doc = fitz.open(str(raw_pdf))
    total = len(doc)
    font_path = os.path.join(font_dir, font_file)
    for idx, page in enumerate(doc, start=1):
        page.insert_font(fontname="cjkf", fontfile=font_path)
        page.insert_text(
            fitz.Point(48, 32),
            "《软件与系统安全》实验 2A 报告（栈溢出 ROP 机理与防护分析）",
            fontsize=8,
            fontname="cjkf",
            color=(0.45, 0.48, 0.52),
        )
        page.insert_text(
            fitz.Point(mediabox.width / 2 - 22, mediabox.height - 26),
            f"第 {idx} / {total} 页",
            fontsize=8.5,
            fontname="cjkf",
            color=(0.45, 0.48, 0.52),
        )
    doc.subset_fonts()
    doc.save(str(out_pdf), deflate=True, garbage=4)
    doc.close()
    if raw_pdf.exists():
        raw_pdf.unlink()
    return total


def set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def set_run_cjk_font(run, font_name: str = "Microsoft YaHei", size_pt: float | None = None, bold: bool | None = None, color: RGBColor | None = None) -> None:
    run.font.name = font_name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:eastAsia"), font_name)
    rFonts.set(qn("w:ascii"), font_name)
    rFonts.set(qn("w:hAnsi"), font_name)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def export_docx(blocks: List[Tuple[str, object]], out_docx: Path) -> None:
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = Cm(2.0)
        sec.bottom_margin = Cm(2.0)
        sec.left_margin = Cm(2.2)
        sec.right_margin = Cm(2.2)

    normal = doc.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.5)

    for kind, data in blocks:
        if kind == "h1":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(8)
            r = p.add_run(strip_md_inline(str(data)))
            set_run_cjk_font(r, size_pt=16, bold=True, color=RGBColor(0x0B, 0x3D, 0x91))
        elif kind == "h2":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(strip_md_inline(str(data)))
            set_run_cjk_font(r, size_pt=13, bold=True, color=RGBColor(0x16, 0x4E, 0x87))
        elif kind == "h3":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(3)
            r = p.add_run(strip_md_inline(str(data)))
            set_run_cjk_font(r, size_pt=11.5, bold=True, color=RGBColor(0x24, 0x29, 0x2F))
        elif kind == "h4":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(strip_md_inline(str(data)))
            set_run_cjk_font(r, size_pt=10.5, bold=True)
        elif kind == "p":
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(4)
            r = p.add_run(strip_md_inline(str(data)))
            set_run_cjk_font(r, size_pt=10)
        elif kind == "quote":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.space_after = Pt(5)
            r = p.add_run(strip_md_inline(str(data)))
            set_run_cjk_font(r, size_pt=9.5, color=RGBColor(0x2C, 0x3E, 0x50))
        elif kind == "code":
            _, code_text = data
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.4)
            p.paragraph_format.space_after = Pt(5)
            r = p.add_run(code_text)
            set_run_cjk_font(r, font_name="Consolas", size_pt=8.5)
        elif kind == "ul":
            for it in data:
                p = doc.add_paragraph(style="List Bullet")
                r = p.add_run(strip_md_inline(it))
                set_run_cjk_font(r, size_pt=10)
        elif kind == "ol":
            for it in data:
                p = doc.add_paragraph(style="List Number")
                r = p.add_run(strip_md_inline(it))
                set_run_cjk_font(r, size_pt=10)
        elif kind == "table":
            header, rows = data
            ncols = len(header)
            tbl = doc.add_table(rows=1 + len(rows), cols=ncols)
            tbl.style = "Table Grid"
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            for ci, col_text in enumerate(header):
                cell = tbl.cell(0, ci)
                set_cell_shading(cell, "164E87")
                r = cell.paragraphs[0].add_run(strip_md_inline(col_text))
                set_run_cjk_font(r, size_pt=9, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
            for ri, row in enumerate(rows, start=1):
                for ci in range(min(ncols, len(row))):
                    cell = tbl.cell(ri, ci)
                    r = cell.paragraphs[0].add_run(strip_md_inline(row[ci]))
                    set_run_cjk_font(r, size_pt=8.8)
            doc.add_paragraph().paragraph_format.space_after = Pt(2)

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))


def main() -> None:
    parser = argparse.ArgumentParser(description="Export EX2A Markdown report to PDF and DOCX.")
    default_root = Path(__file__).resolve().parent.parent
    parser.add_argument("--input", type=Path, default=default_root / "deliverables" / "report.md")
    parser.add_argument("--pdf", type=Path, default=default_root / "deliverables" / "lab2A-report-draft.pdf")
    parser.add_argument("--docx", type=Path, default=default_root / "deliverables" / "lab2A-report-draft.docx")
    parser.add_argument("--min-pages", type=int, default=4)
    args = parser.parse_args()

    md_text = args.input.read_text(encoding="utf-8")
    blocks = parse_markdown_blocks(md_text)

    pages = export_pdf(blocks, args.pdf)
    export_docx(blocks, args.docx)

    print(f"PDF generated : {args.pdf} ({pages} pages)")
    print(f"DOCX generated: {args.docx}")
    if pages < args.min_pages:
        raise SystemExit(f"ERROR: PDF page count ({pages}) is below minimum requirement ({args.min_pages}).")
    print(f"PAGE_COUNT_OK : {pages} >= {args.min_pages}")


if __name__ == "__main__":
    main()
