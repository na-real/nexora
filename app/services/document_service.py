"""Document text extraction (PyMuPDF, python-docx) and PDF/DOCX generation (ReportLab, python-docx)."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


TEMPLATE_STYLES: dict[str, dict[str, Any]] = {
    "classic_professional": {
        "label": "Overleaf Classic (Jake's Resume)",
        "badge": "Classic LaTeX",
        "description": "Centered header, crisp black rules & right-aligned dates",
        "primary": "#111827",
        "accent": "#111827",
        "font_pdf": "Times-Roman",
        "font_pdf_bold": "Times-Bold",
        "font_pdf_italic": "Times-Italic",
        "font_docx": "Georgia",
        "center_header": True,
        "rule_style": "full",
        "two_column": False,
    },
    "modern_minimal": {
        "label": "Overleaf Modern (Awesome-CV)",
        "badge": "Clean Sans",
        "description": "Modern sans-serif with subtle blue accent rules",
        "primary": "#14243A",
        "accent": "#2563EB",
        "font_pdf": "Helvetica",
        "font_pdf_bold": "Helvetica-Bold",
        "font_pdf_italic": "Helvetica-Oblique",
        "font_docx": "Calibri",
        "center_header": True,
        "rule_style": "accent",
        "two_column": False,
    },
    "software_engineer": {
        "label": "Overleaf Engineering (Tech)",
        "badge": "ATS Tech",
        "description": "Tight engineering layout for roles, projects & skills",
        "primary": "#111827",
        "accent": "#1E3A8A",
        "font_pdf": "Helvetica",
        "font_pdf_bold": "Helvetica-Bold",
        "font_pdf_italic": "Helvetica-Oblique",
        "font_docx": "Calibri",
        "center_header": False,
        "rule_style": "tech",
        "two_column": False,
    },
    "student_fresher": {
        "label": "Overleaf Academic / Fresher",
        "badge": "Academic",
        "description": "Clean LaTeX layout ideal for students & graduates",
        "primary": "#14243A",
        "accent": "#14243A",
        "font_pdf": "Times-Roman",
        "font_pdf_bold": "Times-Bold",
        "font_pdf_italic": "Times-Italic",
        "font_docx": "Georgia",
        "center_header": True,
        "rule_style": "soft",
        "two_column": False,
    },
    "executive_professional": {
        "label": "Overleaf Executive (Harvard)",
        "badge": "Executive",
        "description": "Authoritative serif with classic rule styling",
        "primary": "#14243A",
        "accent": "#1E3A5F",
        "font_pdf": "Times-Roman",
        "font_pdf_bold": "Times-Bold",
        "font_pdf_italic": "Times-Italic",
        "font_docx": "Garamond",
        "center_header": False,
        "rule_style": "heavy",
        "two_column": False,
    },
    "overleaf_deedy": {
        "label": "Overleaf 2-Column (Deedy)",
        "badge": "2-Column",
        "description": "Iconic sidebar (Skills/Edu) + main Experience column",
        "primary": "#111827",
        "accent": "#2563EB",
        "font_pdf": "Helvetica",
        "font_pdf_bold": "Helvetica-Bold",
        "font_pdf_italic": "Helvetica-Oblique",
        "font_docx": "Calibri",
        "center_header": True,
        "rule_style": "accent",
        "two_column": True,
    },
}

DEEDY_LEFT_KEYS = {"education", "skills", "certifications", "additional"}

FONT_SIZE_SCALE = {
    "small": {"body": 9.5, "heading": 11.0, "name": 17.0},
    "medium": {"body": 10.5, "heading": 12.0, "name": 19.0},
    "large": {"body": 11.5, "heading": 13.0, "name": 21.0},
}

SPACING_SCALE = {
    "compact": {"margin": 0.52, "sec_before": 8, "sec_after": 3, "item_after": 4, "leading": 13},
    "comfortable": {"margin": 0.65, "sec_before": 11, "sec_after": 4, "item_after": 6, "leading": 14.5},
    "spacious": {"margin": 0.78, "sec_before": 14, "sec_after": 6, "item_after": 8, "leading": 16},
}


def extract_text_from_pdf(file_path: str | Path) -> str:
    """Extract clean text from a PDF file using PyMuPDF."""
    path = Path(file_path)
    chunks: list[str] = []
    with fitz.open(path) as doc:
        for page in doc:
            text = page.get_text("text")
            if text:
                chunks.append(text.strip())
    return "\n\n".join(chunks).strip()


def extract_text_from_docx(file_path: str | Path) -> str:
    """Extract paragraph and table text from a DOCX file using python-docx."""
    doc = Document(str(file_path))
    lines: list[str] = []
    for para in doc.paragraphs:
        txt = para.text.strip()
        if txt:
            lines.append(txt)
    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                lines.append(" | ".join(row_cells))
    return "\n".join(lines).strip()


def extract_text_from_txt(file_path: str | Path) -> str:
    """Read plain text safely from a TXT file."""
    raw = Path(file_path).read_bytes()
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding).strip()
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace").strip()


def extract_text(file_path: str | Path, ext: str) -> str:
    """Extract text from supported PDF, DOCX, or TXT files."""
    normalized = ext.lower().lstrip(".")
    if normalized == "pdf":
        return extract_text_from_pdf(file_path)
    if normalized == "docx":
        return extract_text_from_docx(file_path)
    if normalized == "txt":
        return extract_text_from_txt(file_path)
    raise ValueError(f"Unsupported file type for extraction: .{normalized}")


def _escape_xml(text: str) -> str:
    """Escape XML special characters for ReportLab Paragraph markup."""
    return (
        str(text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _hex_to_rgb(hex_color: str) -> RGBColor:
    clean = hex_color.lstrip("#")
    return RGBColor(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def _set_paragraph_bottom_border(paragraph, color_hex: str = "14243A", size: str = "8") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color_hex.lstrip("#"))
    pBdr.append(bottom)
    pPr.append(pBdr)


def _format_contact_line(contact: dict[str, Any]) -> str:
    parts = []
    for key in ("email", "phone", "location", "linkedin_url", "github_url", "portfolio_url"):
        val = (contact.get(key) or "").strip()
        if val:
            parts.append(val)
    return "  |  ".join(parts)


def _extract_bullets(text: str) -> list[str]:
    if not text:
        return []
    lines = [ln.strip().lstrip("•-*").strip() for ln in str(text).splitlines()]
    return [ln for ln in lines if ln]


def _section_has_content(sec: dict[str, Any]) -> bool:
    """Return True only when a non-contact resume section contains renderable data."""
    key = sec.get("section_key", "")
    content = sec.get("content_json")
    if not isinstance(content, dict):
        return bool(str(content or "").strip())
    if key in ("summary", "additional"):
        return bool(str(content.get("text") or "").strip())
    if key == "skills":
        groups = content.get("groups") or {}
        has_group = isinstance(groups, dict) and any(bool(v) for v in groups.values())
        return has_group or bool(content.get("items"))
    items = content.get("items") or []
    for it in items:
        if isinstance(it, str) and it.strip():
            return True
        if isinstance(it, dict) and any(str(v).strip() for v in it.values() if v is not None):
            return True
    return False


def _pdf_split_row(
    left_html: str,
    right_html: str,
    left_style: ParagraphStyle,
    right_style: ParagraphStyle,
    avail_width: float,
) -> Any:
    """Create a borderless two-cell row with left title and right-aligned date/location."""
    if not right_html:
        return Paragraph(left_html, left_style)
    tbl = Table(
        [[Paragraph(left_html, left_style), Paragraph(right_html, right_style)]],
        colWidths=[avail_width * 0.70, avail_width * 0.30],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


def _render_pdf_section(
    sec: dict[str, Any],
    avail_width: float,
    styles_bundle: dict[str, ParagraphStyle],
    accent_color: colors.Color,
    space_cfg: dict[str, Any],
) -> list[Any]:
    """Render a single resume section into ReportLab flowables with Overleaf alignment."""
    key = sec.get("section_key", "")
    title = sec.get("title", key.replace("_", " ").title())
    content = sec.get("content_json", {})
    out: list[Any] = []

    out.append(Paragraph(_escape_xml(title.upper()), styles_bundle["section"]))
    out.append(HRFlowable(width="100%", thickness=0.75, color=accent_color, spaceAfter=space_cfg["sec_after"]))

    body_style = styles_bundle["body"]
    sub_style = styles_bundle["sub"]
    sub_right = styles_bundle["sub_right"]
    meta_style = styles_bundle["meta"]
    meta_right = styles_bundle["meta_right"]
    bullet_style = styles_bundle["bullet"]

    if key in ("summary", "additional"):
        text_val = content.get("text") if isinstance(content, dict) else str(content)
        if text_val:
            for para in str(text_val).splitlines():
                if para.strip():
                    out.append(Paragraph(_escape_xml(para.strip()), body_style))

    elif key == "education":
        for item in content.get("items", []):
            inst = item.get("institution", "")
            degree_line = " — ".join(p for p in [item.get("degree", ""), item.get("field_of_study", "")] if p)
            dates = " – ".join(p for p in [item.get("start_date", ""), item.get("graduation_date", "")] if p)
            gpa_txt = f"GPA: {item['gpa']}" if item.get("gpa") else ""
            out.append(_pdf_split_row(_escape_xml(inst or degree_line), _escape_xml(dates), sub_style, sub_right, avail_width))
            if degree_line and inst:
                out.append(_pdf_split_row(f"<i>{_escape_xml(degree_line)}</i>", _escape_xml(gpa_txt), meta_style, meta_right, avail_width))
            elif gpa_txt:
                out.append(Paragraph(_escape_xml(gpa_txt), meta_style))
            if item.get("coursework"):
                out.append(Paragraph(f"<b>Coursework:</b> {_escape_xml(item['coursework'])}", body_style))
            out.append(Spacer(1, space_cfg["item_after"] * 0.3))

    elif key == "experience":
        for item in content.get("items", []):
            pos = item.get("position", "")
            comp = item.get("company", "")
            dates = " – ".join(p for p in [item.get("start_date", ""), item.get("end_date", "")] if p)
            loc = item.get("location", "")
            out.append(_pdf_split_row(_escape_xml(pos or comp), _escape_xml(dates), sub_style, sub_right, avail_width))
            if comp and pos:
                out.append(_pdf_split_row(f"<i>{_escape_xml(comp)}</i>", _escape_xml(loc), meta_style, meta_right, avail_width))
            elif loc:
                out.append(Paragraph(_escape_xml(loc), meta_style))
            for bullet in _extract_bullets(item.get("responsibilities", "")):
                out.append(Paragraph(f"• {_escape_xml(bullet)}", bullet_style))
            for bullet in _extract_bullets(item.get("achievements", "")):
                out.append(Paragraph(f"• {_escape_xml(bullet)}", bullet_style))
            if item.get("technologies"):
                out.append(Paragraph(f"<i>Tech: {_escape_xml(item['technologies'])}</i>", meta_style))
            out.append(Spacer(1, space_cfg["item_after"] * 0.4))

    elif key == "projects":
        for item in content.get("items", []):
            title_txt = item.get("title", "Project")
            tech_txt = item.get("technologies", "")
            left_html = f"<b>{_escape_xml(title_txt)}</b>" + (f" | <i>{_escape_xml(tech_txt)}</i>" if tech_txt else "")
            links = " · ".join(p for p in [item.get("github_url", ""), item.get("demo_url", "")] if p)
            out.append(_pdf_split_row(left_html, _escape_xml(links), body_style, meta_right, avail_width))
            if item.get("description"):
                out.append(Paragraph(_escape_xml(item["description"]), body_style))
            for bullet in _extract_bullets(item.get("responsibilities", "")):
                out.append(Paragraph(f"• {_escape_xml(bullet)}", bullet_style))
            if item.get("outcomes"):
                out.append(Paragraph(f"• {_escape_xml(item['outcomes'])}", bullet_style))
            out.append(Spacer(1, space_cfg["item_after"] * 0.3))

    elif key == "skills":
        groups = content.get("groups", {})
        items = content.get("items", [])
        if isinstance(groups, dict) and any(groups.values()):
            for cat, vals in groups.items():
                if vals:
                    cat_label = cat.replace("_", " ").title()
                    joined = ", ".join(vals) if isinstance(vals, list) else str(vals)
                    out.append(Paragraph(f"<b>{_escape_xml(cat_label)}:</b> {_escape_xml(joined)}", body_style))
        elif items:
            joined = ", ".join(str(x) for x in items)
            out.append(Paragraph(_escape_xml(joined), body_style))

    elif key in ("certifications", "achievements", "publications", "volunteering"):
        for item in content.get("items", []):
            if isinstance(item, str):
                out.append(Paragraph(f"• {_escape_xml(item)}", bullet_style))
            elif isinstance(item, dict):
                label = item.get("name") or item.get("title") or ""
                org = item.get("issuer") or item.get("organization") or ""
                dt = item.get("issue_date") or item.get("date_label") or ""
                left_txt = " — ".join(p for p in [label, org] if p)
                if left_txt or dt:
                    out.append(_pdf_split_row(f"• {_escape_xml(left_txt)}", _escape_xml(dt), bullet_style, meta_right, avail_width))
                if item.get("description"):
                    out.append(Paragraph(_escape_xml(item["description"]), body_style))

    return out


def generate_resume_pdf(
    snapshot: dict[str, Any],
    output_dir: str | Path,
    filename_prefix: str = "resume",
) -> Path:
    """Render a resume snapshot into a clean, Overleaf-grade ATS-readable PDF using ReportLab."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{filename_prefix}_{uuid.uuid4().hex[:10]}.pdf"

    template_key = snapshot.get("template_key", "classic_professional")
    tpl = TEMPLATE_STYLES.get(template_key, TEMPLATE_STYLES["classic_professional"])
    font_cfg = FONT_SIZE_SCALE.get(snapshot.get("font_size", "medium"), FONT_SIZE_SCALE["medium"])
    space_cfg = SPACING_SCALE.get(snapshot.get("spacing", "comfortable"), SPACING_SCALE["comfortable"])

    margin_in = space_cfg["margin"] * inch
    avail_width = LETTER[0] - (2 * margin_in)
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=margin_in,
        rightMargin=margin_in,
        topMargin=margin_in * 0.85,
        bottomMargin=margin_in * 0.85,
        title=snapshot.get("title", "NEXORA Resume"),
    )

    styles = getSampleStyleSheet()
    primary_color = colors.HexColor(tpl["primary"])
    accent_color = colors.HexColor(tpl["accent"])
    muted_color = colors.HexColor("#4B5565")
    align = TA_CENTER if tpl["center_header"] else TA_LEFT

    name_style = ParagraphStyle(
        "NexoraName",
        parent=styles["Normal"],
        fontName=tpl["font_pdf_bold"],
        fontSize=font_cfg["name"],
        leading=font_cfg["name"] + 4,
        textColor=primary_color,
        alignment=align,
        spaceAfter=2,
    )
    headline_style = ParagraphStyle(
        "NexoraHeadline",
        parent=styles["Normal"],
        fontName=tpl["font_pdf"],
        fontSize=font_cfg["body"] + 0.5,
        leading=font_cfg["body"] + 3,
        textColor=accent_color,
        alignment=align,
        spaceAfter=3,
    )
    contact_style = ParagraphStyle(
        "NexoraContact",
        parent=styles["Normal"],
        fontName=tpl["font_pdf"],
        fontSize=font_cfg["body"] - 1,
        leading=font_cfg["body"] + 2,
        textColor=muted_color,
        alignment=align,
        spaceAfter=5,
    )
    section_heading_style = ParagraphStyle(
        "NexoraSection",
        parent=styles["Normal"],
        fontName=tpl["font_pdf_bold"],
        fontSize=font_cfg["heading"],
        leading=font_cfg["heading"] + 2,
        textColor=accent_color,
        spaceBefore=space_cfg["sec_before"],
        spaceAfter=2,
    )
    body_style = ParagraphStyle(
        "NexoraBody",
        parent=styles["Normal"],
        fontName=tpl["font_pdf"],
        fontSize=font_cfg["body"],
        leading=space_cfg["leading"],
        textColor=colors.HexColor("#1F2937"),
        spaceAfter=2.5,
    )
    subheading_style = ParagraphStyle(
        "NexoraSubheading",
        parent=styles["Normal"],
        fontName=tpl["font_pdf_bold"],
        fontSize=font_cfg["body"] + 0.2,
        leading=space_cfg["leading"],
        textColor=primary_color,
        spaceBefore=2.5,
        spaceAfter=0.5,
    )
    sub_right_style = ParagraphStyle(
        "NexoraSubRight",
        parent=subheading_style,
        fontName=tpl["font_pdf"],
        fontSize=font_cfg["body"] - 0.5,
        textColor=muted_color,
        alignment=TA_RIGHT,
    )
    meta_style = ParagraphStyle(
        "NexoraMeta",
        parent=styles["Normal"],
        fontName=tpl["font_pdf"],
        fontSize=font_cfg["body"] - 0.6,
        leading=space_cfg["leading"] - 1,
        textColor=muted_color,
        spaceAfter=2,
    )
    meta_right_style = ParagraphStyle(
        "NexoraMetaRight",
        parent=meta_style,
        alignment=TA_RIGHT,
    )
    bullet_style = ParagraphStyle(
        "NexoraBullet",
        parent=body_style,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=1.5,
    )

    styles_bundle = {
        "section": section_heading_style,
        "body": body_style,
        "sub": subheading_style,
        "sub_right": sub_right_style,
        "meta": meta_style,
        "meta_right": meta_right_style,
        "bullet": bullet_style,
    }

    story: list[Any] = []
    sections = sorted(
        [s for s in snapshot.get("sections", []) if s.get("is_visible", True)],
        key=lambda s: s.get("display_order", 0),
    )

    contact_sec = next((s for s in sections if s.get("section_key") == "contact"), None)
    if contact_sec:
        cdata = contact_sec.get("content_json", {})
        full_name = (cdata.get("full_name") or snapshot.get("title") or "Candidate").strip()
        story.append(Paragraph(_escape_xml(full_name), name_style))
        if cdata.get("headline"):
            story.append(Paragraph(_escape_xml(cdata["headline"]), headline_style))
        contact_line = _format_contact_line(cdata)
        if contact_line:
            story.append(Paragraph(_escape_xml(contact_line), contact_style))
        story.append(HRFlowable(width="100%", thickness=1.1, color=accent_color, spaceAfter=5))

    non_contact = [s for s in sections if s.get("section_key") != "contact" and _section_has_content(s)]

    if tpl.get("two_column"):
        left_w = avail_width * 0.34
        right_w = avail_width * 0.63
        gap_w = avail_width * 0.03
        left_flows: list[Any] = []
        right_flows: list[Any] = []
        for sec in non_contact:
            if sec.get("section_key") in DEEDY_LEFT_KEYS:
                left_flows.extend(_render_pdf_section(sec, left_w, styles_bundle, accent_color, space_cfg))
            else:
                right_flows.extend(_render_pdf_section(sec, right_w, styles_bundle, accent_color, space_cfg))
        cols_tbl = Table(
            [[left_flows or [Spacer(1, 1)], "", right_flows or [Spacer(1, 1)]]],
            colWidths=[left_w, gap_w, right_w],
        )
        cols_tbl.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LINEAFTER", (0, 0), (0, -1), 0.5, colors.HexColor("#CBD5E1")),
                ]
            )
        )
        story.append(cols_tbl)
    else:
        for sec in non_contact:
            story.extend(_render_pdf_section(sec, avail_width, styles_bundle, accent_color, space_cfg))

    doc.build(story)
    return out_path


def _docx_add_split_line(
    container: Any,
    left_text: str,
    right_text: str,
    width_inches: float,
    bold_left: bool = False,
    italic_left: bool = False,
    color_rgb: RGBColor | None = None,
    space_after: float = 1.5,
) -> None:
    p = container.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.tab_stops.add_tab_stop(Inches(width_inches), WD_TAB_ALIGNMENT.RIGHT)
    r_left = p.add_run(left_text)
    r_left.bold = bold_left
    r_left.italic = italic_left
    if color_rgb:
        r_left.font.color.rgb = color_rgb
    if right_text:
        r_right = p.add_run(f"\t{right_text}")
        r_right.font.color.rgb = RGBColor(0x4B, 0x55, 0x65)


def _render_docx_section(
    container: Any,
    sec: dict[str, Any],
    width_inches: float,
    primary_rgb: RGBColor,
    accent_rgb: RGBColor,
    tpl: dict[str, Any],
    font_cfg: dict[str, Any],
    space_cfg: dict[str, Any],
) -> None:
    key = sec.get("section_key", "")
    title = sec.get("title", key.replace("_", " ").title())
    content = sec.get("content_json", {})

    p_sec = container.add_paragraph()
    p_sec.paragraph_format.space_before = Pt(space_cfg["sec_before"])
    p_sec.paragraph_format.space_after = Pt(space_cfg["sec_after"])
    r_sec = p_sec.add_run(title.upper())
    r_sec.bold = True
    r_sec.font.size = Pt(font_cfg["heading"])
    r_sec.font.color.rgb = accent_rgb
    _set_paragraph_bottom_border(p_sec, tpl["accent"], "6")

    if key in ("summary", "additional"):
        text_val = content.get("text") if isinstance(content, dict) else str(content)
        if text_val:
            for para in str(text_val).splitlines():
                if para.strip():
                    p = container.add_paragraph(para.strip())
                    p.paragraph_format.space_after = Pt(3)

    elif key == "education":
        for item in content.get("items", []):
            inst = item.get("institution", "")
            degree_line = " — ".join(p for p in [item.get("degree", ""), item.get("field_of_study", "")] if p)
            dates = " – ".join(p for p in [item.get("start_date", ""), item.get("graduation_date", "")] if p)
            gpa_txt = f"GPA: {item['gpa']}" if item.get("gpa") else ""
            _docx_add_split_line(container, inst or degree_line, dates, width_inches, bold_left=True, color_rgb=primary_rgb, space_after=1)
            if degree_line and inst:
                _docx_add_split_line(container, degree_line, gpa_txt, width_inches, italic_left=True, space_after=2)
            elif gpa_txt:
                pm = container.add_paragraph(gpa_txt)
                pm.paragraph_format.space_after = Pt(2)
            if item.get("coursework"):
                pc = container.add_paragraph(f"Coursework: {item['coursework']}")
                pc.paragraph_format.space_after = Pt(3)

    elif key == "experience":
        for item in content.get("items", []):
            pos = item.get("position", "")
            comp = item.get("company", "")
            dates = " – ".join(p for p in [item.get("start_date", ""), item.get("end_date", "")] if p)
            loc = item.get("location", "")
            _docx_add_split_line(container, pos or comp, dates, width_inches, bold_left=True, color_rgb=primary_rgb, space_after=1)
            if comp and pos:
                _docx_add_split_line(container, comp, loc, width_inches, italic_left=True, space_after=2)
            elif loc:
                pm = container.add_paragraph(loc)
                pm.paragraph_format.space_after = Pt(2)
            for bullet in _extract_bullets(item.get("responsibilities", "")) + _extract_bullets(item.get("achievements", "")):
                pb = container.add_paragraph(bullet, style="List Bullet")
                pb.paragraph_format.space_after = Pt(1.5)
            if item.get("technologies"):
                pt = container.add_paragraph(f"Tech: {item['technologies']}")
                pt.paragraph_format.space_after = Pt(3)

    elif key == "projects":
        for item in content.get("items", []):
            title_txt = item.get("title", "Project")
            if item.get("technologies"):
                title_txt = f"{title_txt} | {item['technologies']}"
            links = " · ".join(p for p in [item.get("github_url", ""), item.get("demo_url", "")] if p)
            _docx_add_split_line(container, title_txt, links, width_inches, bold_left=True, color_rgb=primary_rgb, space_after=1)
            if item.get("description"):
                pd = container.add_paragraph(item["description"])
                pd.paragraph_format.space_after = Pt(2)
            for bullet in _extract_bullets(item.get("responsibilities", "")):
                pb = container.add_paragraph(bullet, style="List Bullet")
                pb.paragraph_format.space_after = Pt(1.5)
            if item.get("outcomes"):
                po = container.add_paragraph(item["outcomes"], style="List Bullet")
                po.paragraph_format.space_after = Pt(2)

    elif key == "skills":
        groups = content.get("groups", {})
        items = content.get("items", [])
        if isinstance(groups, dict) and any(groups.values()):
            for cat, vals in groups.items():
                if vals:
                    p = container.add_paragraph()
                    p.paragraph_format.space_after = Pt(2)
                    rc = p.add_run(f"{cat.replace('_', ' ').title()}: ")
                    rc.bold = True
                    joined = ", ".join(vals) if isinstance(vals, list) else str(vals)
                    p.add_run(joined)
        elif items:
            container.add_paragraph(", ".join(str(x) for x in items))

    elif key in ("certifications", "achievements", "publications", "volunteering"):
        for item in content.get("items", []):
            if isinstance(item, str):
                container.add_paragraph(item, style="List Bullet")
            elif isinstance(item, dict):
                label = item.get("name") or item.get("title") or ""
                org = item.get("issuer") or item.get("organization") or ""
                dt = item.get("issue_date") or item.get("date_label") or ""
                line = " — ".join(p for p in [label, org, dt] if p)
                if line:
                    container.add_paragraph(line, style="List Bullet")
                if item.get("description"):
                    container.add_paragraph(item["description"])


def generate_resume_docx(
    snapshot: dict[str, Any],
    output_dir: str | Path,
    filename_prefix: str = "resume",
) -> Path:
    """Render a resume snapshot into a styled, Overleaf-grade ATS-readable DOCX using python-docx."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{filename_prefix}_{uuid.uuid4().hex[:10]}.docx"

    template_key = snapshot.get("template_key", "classic_professional")
    tpl = TEMPLATE_STYLES.get(template_key, TEMPLATE_STYLES["classic_professional"])
    font_cfg = FONT_SIZE_SCALE.get(snapshot.get("font_size", "medium"), FONT_SIZE_SCALE["medium"])
    space_cfg = SPACING_SCALE.get(snapshot.get("spacing", "comfortable"), SPACING_SCALE["comfortable"])

    doc = Document()
    margin = space_cfg["margin"]
    content_width = 8.5 - (2 * margin)
    for section in doc.sections:
        section.top_margin = Inches(margin * 0.85)
        section.bottom_margin = Inches(margin * 0.85)
        section.left_margin = Inches(margin)
        section.right_margin = Inches(margin)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = tpl["font_docx"]
    normal_style.font.size = Pt(font_cfg["body"])
    normal_style.font.color.rgb = RGBColor(0x1F, 0x29, 0x37)

    primary_rgb = _hex_to_rgb(tpl["primary"])
    accent_rgb = _hex_to_rgb(tpl["accent"])

    sections = sorted(
        [s for s in snapshot.get("sections", []) if s.get("is_visible", True)],
        key=lambda s: s.get("display_order", 0),
    )
    contact_sec = next((s for s in sections if s.get("section_key") == "contact"), None)
    if contact_sec:
        cdata = contact_sec.get("content_json", {})
        p_name = doc.add_paragraph()
        p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER if tpl["center_header"] else WD_ALIGN_PARAGRAPH.LEFT
        p_name.paragraph_format.space_after = Pt(2)
        run_name = p_name.add_run((cdata.get("full_name") or snapshot.get("title") or "Candidate").strip())
        run_name.bold = True
        run_name.font.size = Pt(font_cfg["name"])
        run_name.font.color.rgb = primary_rgb

        if cdata.get("headline"):
            p_head = doc.add_paragraph()
            p_head.alignment = p_name.alignment
            p_head.paragraph_format.space_after = Pt(2)
            r_head = p_head.add_run(cdata["headline"])
            r_head.font.size = Pt(font_cfg["body"] + 0.5)
            r_head.font.color.rgb = accent_rgb

        contact_line = _format_contact_line(cdata)
        if contact_line:
            p_contact = doc.add_paragraph()
            p_contact.alignment = p_name.alignment
            p_contact.paragraph_format.space_after = Pt(6)
            r_c = p_contact.add_run(contact_line)
            r_c.font.size = Pt(font_cfg["body"] - 1)
            r_c.font.color.rgb = RGBColor(0x4B, 0x55, 0x65)
            _set_paragraph_bottom_border(p_contact, tpl["accent"], "8")

    non_contact = [s for s in sections if s.get("section_key") != "contact" and _section_has_content(s)]
    if tpl.get("two_column"):
        tbl = doc.add_table(rows=1, cols=2)
        tbl.autofit = False
        left_cell, right_cell = tbl.rows[0].cells
        left_w = content_width * 0.34
        right_w = content_width * 0.66
        left_cell.width = Inches(left_w)
        right_cell.width = Inches(right_w)
        for sec in non_contact:
            if sec.get("section_key") in DEEDY_LEFT_KEYS:
                _render_docx_section(left_cell, sec, left_w - 0.1, primary_rgb, accent_rgb, tpl, font_cfg, space_cfg)
            else:
                _render_docx_section(right_cell, sec, right_w - 0.1, primary_rgb, accent_rgb, tpl, font_cfg, space_cfg)
    else:
        for sec in non_contact:
            _render_docx_section(doc, sec, content_width, primary_rgb, accent_rgb, tpl, font_cfg, space_cfg)

    doc.save(str(out_path))
    return out_path


def generate_cover_letter_pdf(
    title: str,
    candidate_name: str,
    candidate_contact: str,
    company_name: str,
    job_title: str,
    content: str,
    output_dir: str | Path,
) -> Path:
    """Generate a formatted PDF cover letter using ReportLab."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"cover_letter_{uuid.uuid4().hex[:10]}.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.85 * inch,
        title=title or "Cover Letter",
    )
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "CLName", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=16, leading=20,
        textColor=colors.HexColor("#14243A"), spaceAfter=2,
    )
    meta_style = ParagraphStyle(
        "CLMeta", parent=styles["Normal"], fontName="Helvetica", fontSize=9.5, leading=13,
        textColor=colors.HexColor("#5B6779"), spaceAfter=10,
    )
    body_style = ParagraphStyle(
        "CLBody", parent=styles["Normal"], fontName="Helvetica", fontSize=10.5, leading=15.5,
        textColor=colors.HexColor("#202B3C"), spaceAfter=10,
    )

    story: list[Any] = []
    if candidate_name:
        story.append(Paragraph(_escape_xml(candidate_name), name_style))
    if candidate_contact:
        story.append(Paragraph(_escape_xml(candidate_contact), meta_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#356AE6"), spaceAfter=14))
    if company_name or job_title:
        header_line = " — ".join(p for p in [job_title, company_name] if p)
        story.append(Paragraph(f"<b>Re: {_escape_xml(header_line)}</b>", body_style))

    for para in str(content or "").split("\n\n"):
        cleaned = para.strip()
        if cleaned:
            story.append(Paragraph(_escape_xml(cleaned).replace("\n", "<br/>"), body_style))

    doc.build(story)
    return out_path


def generate_cover_letter_docx(
    candidate_name: str,
    candidate_contact: str,
    company_name: str,
    job_title: str,
    content: str,
    output_dir: str | Path,
) -> Path:
    """Generate a formatted DOCX cover letter using python-docx."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"cover_letter_{uuid.uuid4().hex[:10]}.docx"

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.85)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor(0x20, 0x2B, 0x3C)

    if candidate_name:
        p_name = doc.add_paragraph()
        p_name.paragraph_format.space_after = Pt(2)
        r = p_name.add_run(candidate_name)
        r.bold = True
        r.font.size = Pt(16)
        r.font.color.rgb = RGBColor(0x14, 0x24, 0x3A)
    if candidate_contact:
        p_c = doc.add_paragraph(candidate_contact)
        p_c.paragraph_format.space_after = Pt(8)
        _set_paragraph_bottom_border(p_c, "356AE6", "8")

    if company_name or job_title:
        p_re = doc.add_paragraph()
        p_re.paragraph_format.space_before = Pt(8)
        p_re.paragraph_format.space_after = Pt(8)
        r_re = p_re.add_run(f"Re: {' — '.join(p for p in [job_title, company_name] if p)}")
        r_re.bold = True

    for para in str(content or "").split("\n\n"):
        cleaned = para.strip()
        if cleaned:
            p = doc.add_paragraph(cleaned)
            p.paragraph_format.space_after = Pt(8)

    doc.save(str(out_path))
    return out_path
