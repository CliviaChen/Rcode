"""Small python-docx layout toolkit for the task-4 report (adapted from task 3)."""
from __future__ import annotations

import re
from pathlib import Path

from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor


FONT = "Microsoft YaHei"
MATH_FONT = "Cambria Math"

NAVY = "14213D"
NAVY2 = "223A5A"
TEAL = "0F6E6E"
TEAL_LIGHT = "DCEDEA"
TEAL_PALE = "F0F7F6"
GOLD = "D9A15B"
BRICK = "A63D40"
TEXT = "1F2933"
MUTED = "5B6770"
WHITE = "FFFFFF"
GRID = "D6DEE5"
ALT = "F7F9FB"
CREAM = "FBEFD9"
POS = "176B5B"
NEG = "A63D40"


def rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def set_run_font(run, size: float | None = None, bold: bool | None = None,
                 color: str | None = None, italic: bool | None = None,
                 name: str = FONT) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.rFonts
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    rfonts.set(qn("w:eastAsia"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = rgb(color)


def add_rich_text(paragraph, text: str, size: float = 10.5,
                  color: str = TEXT, bold: bool = False) -> None:
    """Add text supporting **bold** spans with a consistent CJK font."""
    for part in re.split(r"(\*\*.*?\*\*)", text):
        if not part:
            continue
        is_bold = part.startswith("**") and part.endswith("**")
        content = part[2:-2] if is_bold else part
        run = paragraph.add_run(content)
        set_run_font(run, size=size, bold=(bold or is_bold), color=color)


def set_paragraph_bottom_border(paragraph, color: str = TEAL,
                                size: int = 10, space: int = 5) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        ppr.append(pbdr)
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)


def shade_cell(cell, color: str) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:shd"))
    if old is not None:
        tcpr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcpr.append(shd)


def set_cell_margins(cell, top: int = 55, bottom: int = 55,
                     left: int = 90, right: int = 90) -> None:
    tcpr = cell._tc.get_or_add_tcPr()
    old = tcpr.find(qn("w:tcMar"))
    if old is not None:
        tcpr.remove(old)
    mar = OxmlElement("w:tcMar")
    for key, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{key}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcpr.append(mar)


def set_cell_border(cell, **kwargs) -> None:
    """Set cell borders. kwargs: edge='single' or dict(val,sz,space,color)."""
    tcpr = cell._tc.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcpr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        if edge not in kwargs:
            continue
        spec = kwargs[edge]
        if isinstance(spec, str):
            spec = {"val": spec}
        tag = f"w:{edge}"
        old = borders.find(qn(tag))
        if old is not None:
            borders.remove(old)
        el = OxmlElement(tag)
        el.set(qn("w:val"), str(spec.get("val", "single")))
        el.set(qn("w:sz"), str(spec.get("sz", 6)))
        el.set(qn("w:space"), str(spec.get("space", 0)))
        el.set(qn("w:color"), str(spec.get("color", GRID)))
        borders.append(el)


def set_table_borders(table, top: dict | None = None, bottom: dict | None = None,
                      inside_h: dict | None = None) -> None:
    tblpr = table._tbl.tblPr
    old = tblpr.find(qn("w:tblBorders"))
    if old is not None:
        tblpr.remove(old)
    borders = OxmlElement("w:tblBorders")
    specs = {
        "top": top or {"sz": 12, "color": NAVY},
        "left": {"val": "nil"},
        "bottom": bottom or {"sz": 12, "color": NAVY},
        "right": {"val": "nil"},
        "insideH": inside_h or {"sz": 4, "color": GRID},
        "insideV": {"val": "nil"},
    }
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        spec = specs[edge]
        el = OxmlElement(f"w:{edge}")
        val = spec.get("val", "single")
        el.set(qn("w:val"), val)
        if val != "nil":
            el.set(qn("w:sz"), str(spec.get("sz", 4)))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), spec.get("color", GRID))
        borders.append(el)
    tblpr.append(borders)


def set_table_fixed(table) -> None:
    tblpr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)
    table.autofit = False
    table.allow_autofit = False


def set_repeat_header(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    h = OxmlElement("w:tblHeader")
    h.set(qn("w:val"), "true")
    trpr.append(h)


def set_cant_split(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def set_col_widths(table, widths_cm: list[float]) -> None:
    for row in table.rows:
        for idx, width in enumerate(widths_cm):
            row.cells[idx].width = Cm(width)


def setup_document(doc, section) -> None:
    """Styles, A4 geometry, running header and page-number footer."""
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.9)
    section.left_margin = Cm(2.15)
    section.right_margin = Cm(2.05)
    section.header_distance = Cm(0.85)
    section.footer_distance = Cm(0.85)
    section.different_first_page_header_footer = True

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = rgb(TEXT)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.line_spacing = 1.48
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.widow_control = True

    for name, size, color, before, after in (
        ("Heading 1", 17, NAVY, 13, 8),
        ("Heading 2", 12.5, TEAL, 11, 4),
        ("Heading 3", 10.8, NAVY2, 8, 3),
    ):
        st = styles[name]
        st.font.name = FONT
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = rgb(color)
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.12

    # Running header (not on the cover because of different-first-page).
    header = section.header
    hp = header.paragraphs[0]
    hp.text = ""
    hp.paragraph_format.tab_stops.clear_all()
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(16.4), WD_TAB_ALIGNMENT.RIGHT)
    r = hp.add_run("R 语言期末大作业 · 第 4 题　｜　国电南瑞（600406）模型评估")
    set_run_font(r, size=8.2, color=MUTED)
    r = hp.add_run("\t基线 243 日 · 时间外 183 日")
    set_run_font(r, size=8.2, color=MUTED)
    set_paragraph_bottom_border(hp, color=TEAL_LIGHT, size=8, space=4)
    hp.paragraph_format.space_after = Pt(0)

    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.text = ""
    r = fp.add_run("第 ")
    set_run_font(r, size=8.2, color=MUTED)
    add_field(fp, "PAGE", "1", size=8.2)
    r = fp.add_run(" 页 / 共 ")
    set_run_font(r, size=8.2, color=MUTED)
    add_field(fp, "NUMPAGES", "1", size=8.2)
    r = fp.add_run(" 页　·　模型评估仅供课程研究，不构成投资建议")
    set_run_font(r, size=8.2, color=MUTED)


def add_field(paragraph, instruction: str, placeholder: str,
              size: float = 8.2, color: str = MUTED) -> None:
    run = paragraph.add_run()
    set_run_font(run, size=size, color=color)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    txt = OxmlElement("w:t")
    txt.text = placeholder
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(txt)
    run._r.append(fld_end)


_PENDING_PAGE_BREAK = False


def heading(doc, text: str, level: int = 1):
    global _PENDING_PAGE_BREAK
    p = doc.add_paragraph(style=f"Heading {level}")
    if _PENDING_PAGE_BREAK:
        p.paragraph_format.page_break_before = True
        _PENDING_PAGE_BREAK = False
    p.paragraph_format.keep_with_next = True
    add_rich_text(p, text, size={1: 17, 2: 12.5, 3: 10.8}[level],
                  color={1: NAVY, 2: TEAL, 3: NAVY2}[level], bold=True)
    if level == 1:
        set_paragraph_bottom_border(p, color=TEAL, size=10, space=5)
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(10)
    return p


def add_p(doc, text: str = "", size: float = 10.5, color: str = TEXT,
          bold: bool = False, indent: bool = True, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
          space_before: float = 0, space_after: float = 3.5,
          line_spacing: float = 1.48, keep_with_next: bool = False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.keep_with_next = keep_with_next
    if indent:
        p.paragraph_format.first_line_indent = Cm(0.74)
    add_rich_text(p, text, size=size, color=color, bold=bold)
    return p


def add_lead(doc, text: str):
    p = add_p(doc, text, size=10.8, color=NAVY2, space_after=6, line_spacing=1.55)
    return p


def add_bullet(doc, text: str, size: float = 10.2, level: int = 0,
               space_after: float = 2.5, bullet_color: str = TEAL):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Cm(0.55 + 0.55 * level)
    p.paragraph_format.first_line_indent = Cm(-0.38)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.42
    r = p.add_run("•  " if level == 0 else "–  ")
    set_run_font(r, size=size, bold=True, color=bullet_color)
    add_rich_text(p, text, size=size, color=TEXT)
    return p


def add_small_note(doc, text: str, size: float = 8.0, before: float = 2.5,
                   after: float = 7.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.22
    add_rich_text(p, text, size=size, color=MUTED)
    return p


def add_table_caption(doc, label: str, title: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(label + "　")
    set_run_font(r, size=8.7, bold=True, color=BRICK)
    r = p.add_run(title)
    set_run_font(r, size=8.7, bold=True, color=NAVY)
    return p


def add_figure_caption(doc, label: str, title: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = False
    r = p.add_run(label + "　")
    set_run_font(r, size=8.7, bold=True, color=BRICK)
    r = p.add_run(title)
    set_run_font(r, size=8.7, bold=True, color=NAVY)
    return p


def add_table(doc, headers: list[str], rows: list[list[str]],
              widths_cm: list[float], caption: str | None = None,
              title: str = "", source: str | None = None,
              font_size: float = 8.3, header_size: float = 8.0,
              align: list[str] | None = None,
              bold_rows: set[int] | None = None,
              row_fills: dict[int, str] | None = None,
              cell_colors: dict[tuple[int, int], str] | None = None,
              header_bg: str = NAVY, zebra: bool = True,
              row_height_cm: float | None = None,
              cell_padding_top: int = 45, cell_padding_bottom: int = 45,
              body_line_spacing: float = 1.06):
    """Styled table with repeating header and optional emphasis."""
    if len(headers) != len(widths_cm):
        raise ValueError("headers/widths length mismatch")
    if caption and title:
        add_table_caption(doc, caption, title)
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(table)
    set_table_borders(table)
    hdr = table.rows[0]
    set_repeat_header(hdr)
    set_cant_split(hdr)
    hdr.height = Cm(0.68)
    hdr.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
    for j, htext in enumerate(headers):
        cell = hdr.cells[j]
        shade_cell(cell, header_bg)
        set_cell_margins(cell, top=70, bottom=65, left=65, right=65)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        r = p.add_run(htext)
        set_run_font(r, size=header_size, bold=True, color=WHITE)
    bold_rows = bold_rows or set()
    row_fills = row_fills or {}
    cell_colors = cell_colors or {}
    for i, rowvals in enumerate(rows):
        row = table.add_row()
        set_cant_split(row)
        if row_height_cm:
            row.height = Cm(row_height_cm)
            row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        for j, val in enumerate(rowvals):
            cell = row.cells[j]
            color = row_fills.get(i, ALT if zebra and (i % 2 == 1) else WHITE)
            shade_cell(cell, color)
            set_cell_margins(cell, top=cell_padding_top, bottom=cell_padding_bottom, left=65, right=65)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = body_line_spacing
            if align and j < len(align):
                p.alignment = {
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "center": WD_ALIGN_PARAGRAPH.CENTER,
                    "right": WD_ALIGN_PARAGRAPH.RIGHT,
                }[align[j]]
            r = p.add_run(str(val))
            fcolor = cell_colors.get((i, j), TEXT)
            set_run_font(r, size=font_size, bold=(i in bold_rows), color=fcolor)
    set_col_widths(table, widths_cm)
    # Keep short reports' compact tables together rather than leaving an
    # orphan header or a few body rows on the following page.
    for row in table.rows[:-1]:
        for cell in row.cells:
            for par in cell.paragraphs:
                par.paragraph_format.keep_with_next = True
    if source:
        add_small_note(doc, source, size=7.9, before=2.2, after=7.5)
    else:
        sp = doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = 0.65
    return table


def add_figure(doc, image_path: Path, width_cm: float, label: str,
               title: str, source: str | None = None) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(image_path), width=Cm(width_cm))
    add_figure_caption(doc, label, title)
    if source:
        sp = doc.add_paragraph()
        sp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sp.paragraph_format.space_before = Pt(0)
        sp.paragraph_format.space_after = Pt(6)
        sp.paragraph_format.line_spacing = 1.15
        add_rich_text(sp, source, size=7.7, color=MUTED)


def add_callout(doc, title: str, texts: list[str], fill_color: str = TEAL_PALE,
                accent: str = TEAL, title_color: str | None = None) -> None:
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_fixed(t)
    cell = t.cell(0, 0)
    cell.width = Cm(16.6)
    shade_cell(cell, fill_color)
    set_cell_border(
        cell, top={"val": "nil"}, bottom={"val": "nil"}, right={"val": "nil"},
        left={"val": "single", "sz": 22, "color": accent, "space": 0},
    )
    set_cell_margins(cell, top=110, bottom=110, left=170, right=150)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.25
    r = p.add_run(title)
    set_run_font(r, size=8.2, bold=True, color=title_color or accent)
    for txt in texts:
        pp = cell.add_paragraph()
        pp.paragraph_format.space_after = Pt(2.5)
        pp.paragraph_format.line_spacing = 1.45
        add_rich_text(pp, txt, size=9.65, color=TEXT)
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(0)
    spacer.paragraph_format.line_spacing = 0.55


def add_math(doc, formula: str, number: str | None = None):
    """Insert a display equation as native Office Math (OMML)."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.0
    if number:
        p.paragraph_format.tab_stops.add_tab_stop(Cm(16.4), WD_TAB_ALIGNMENT.RIGHT)
    # A compact but genuine OMML run; Word/LibreOffice render it in math typography.
    escaped = (formula.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    xml = (
        f'<m:oMathPara {nsdecls("m", "w")}><m:oMath>'
        f'<m:r><w:rPr><w:rFonts w:ascii="{MATH_FONT}" w:hAnsi="{MATH_FONT}"/>'
        f'<w:color w:val="{NAVY}"/><w:sz w:val="21"/></w:rPr>'
        f'<m:t xml:space="preserve">{escaped}</m:t></m:r>'
        f'</m:oMath></m:oMathPara>'
    )
    p._p.append(parse_xml(xml))
    if number:
        r = p.add_run("\t" + number)
        set_run_font(r, size=8.5, color=MUTED)
    return p


def add_spacer(doc, points: float = 3.0):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = Pt(points)
    return p


def page_break(doc) -> None:
    # Mark the next heading instead of inserting an empty break-only paragraph.
    # The latter can itself spill to a new page at a page boundary and leave a
    # completely blank page behind.
    global _PENDING_PAGE_BREAK
    _PENDING_PAGE_BREAK = True
