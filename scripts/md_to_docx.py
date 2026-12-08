"""Convert a simple Markdown file (headings, paragraphs, lists, check boxes, tables, rules, **bold**,
*italic*, `code`) to a Word document.

Usage: python scripts/md_to_docx.py docs/presentation_script.md [docs/presentation_script.docx]
"""
import pathlib
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY, CODE = "Calibri", "Consolas"
ACCENT = RGBColor(0x1F, 0x3A, 0x68)
GREY = RGBColor(0x55, 0x5D, 0x6B)


def add_inline(p, text, size=None):
    """**bold**, *italic*, `code` inside one paragraph."""
    for tok in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*)", text):
        if not tok:
            continue
        if tok.startswith("**"):
            r = p.add_run(tok[2:-2]); r.bold = True
        elif tok.startswith("`"):
            r = p.add_run(tok[1:-1]); r.font.name = CODE; r.font.size = Pt(9.5)
            continue
        elif tok.startswith("*"):
            r = p.add_run(tok[1:-1]); r.italic = True
        else:
            r = p.add_run(tok)
        if size:
            r.font.size = Pt(size)


def shade(cell, fill):
    tc = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), fill)
    tc.append(shd)


def rule(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(6)
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", "6"), ("space", "1"), ("color", "BFC5D0")):
        bottom.set(qn(f"w:{k}"), v)
    pbdr.append(bottom)
    p._p.get_or_add_pPr().append(pbdr)


def table(doc, rows):
    header, body = rows[0], [r for r in rows[1:] if not re.fullmatch(r"[\s|:-]+", "|".join(r))]
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""
        add_inline(c.paragraphs[0], h, size=10); c.paragraphs[0].runs[0].bold = True
        shade(c, "E4E8EF")
    for row in body:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            add_inline(cells[i].paragraphs[0], v, size=10)
    # column widths in proportion to the longest text in each column (page text width 16.6 cm)
    longest = [max(len(re.sub(r"[*`]", "", r[i])) for r in [header] + body) + 2 for i in range(len(header))]
    widths = [max(1.2, 16.6 * n / sum(longest)) for n in longest]
    widths = [w * 16.6 / sum(widths) for w in widths]
    t.autofit = False
    for row in t.rows:
        for c, w in zip(row.cells, widths):
            c.width = Cm(w)
            for p in c.paragraphs:
                p.paragraph_format.space_after = Pt(1)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def convert(src, out):
    doc = Document()
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = BODY; normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for name, size, before, after in (("Title", 24, 0, 4), ("Heading 1", 16, 16, 6),
                                      ("Heading 2", 13.5, 14, 4), ("Heading 3", 11.5, 10, 3)):
        st = doc.styles[name]
        st.font.name = BODY; st.font.size = Pt(size); st.font.bold = True; st.font.color.rgb = ACCENT
        st.element.rPr.rFonts.set(qn("w:asciiTheme"), "") if False else None
        rfonts = st.element.rPr.rFonts
        for k in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            rfonts.set(qn(k), BODY)
        for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if rfonts.get(qn(k)) is not None:
                del rfonts.attrib[qn(k)]
        st.paragraph_format.space_before = Pt(before); st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
    # footer page numbers
    fp = sec.footer.paragraphs[0]
    fp.alignment = 1
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        r = fp.add_run()
        if tag:
            f = OxmlElement("w:fldChar"); f.set(qn("w:fldCharType"), tag); r._r.append(f)
        else:
            i = OxmlElement("w:instrText"); i.set(qn("xml:space"), "preserve"); i.text = text; r._r.append(i)
        r.font.size = Pt(9); r.font.color.rgb = GREY

    lines = pathlib.Path(src).read_text(encoding="utf-8").splitlines()
    i, para = 0, []

    def flush():
        if para:
            p = doc.add_paragraph()
            add_inline(p, " ".join(s.strip() for s in para))
            para.clear()

    while i < len(lines):
        line = lines[i]
        m = re.match(r"(#{1,3}) (.*)", line)
        if m:
            flush()
            level = len(m.group(1))
            if level == 1:
                doc.add_paragraph(m.group(2), style="Title")
            else:
                doc.add_heading(m.group(2), level=level - 1)
        elif line.strip() == "---":
            flush(); rule(doc)
        elif line.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            table(doc, rows); continue
        elif re.match(r"\s*- \[ \] ", line) or re.match(r"\s*- ", line) or re.match(r"\s*\d+\. ", line):
            flush()
            box = re.match(r"\s*- \[ \] (.*)", line)
            num = re.match(r"\s*\d+\. (.*)", line)
            text = box.group(1) if box else num.group(1) if num else re.match(r"\s*- (.*)", line).group(1)
            while i + 1 < len(lines) and lines[i + 1].startswith("      ") and lines[i + 1].strip():
                i += 1; text += " " + lines[i].strip()       # wrapped continuation of the item
            if box:
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.9)
                p.paragraph_format.first_line_indent = Cm(-0.6)
                p.add_run("☐  ")
            else:
                p = doc.add_paragraph(style="List Number" if num else "List Bullet")
            p.paragraph_format.space_after = Pt(3)
            add_inline(p, text)
        elif not line.strip():
            flush()
        else:
            para.append(line)
        i += 1
    flush()
    doc.save(out)
    print("saved", out)


if __name__ == "__main__":
    src = pathlib.Path(sys.argv[1])
    convert(src, pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_suffix(".docx"))
