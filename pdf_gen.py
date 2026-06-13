"""Generate a branded candidate profile PDF (in-memory) with reportlab."""
import io
import os
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
)

from config import COMPANY_BY_CODE, STAGE_BY_KEY, load_form_fields

BRAND = colors.HexColor("#0f2740")
ACCENT = colors.HexColor("#1273b8")
GRAYBG = colors.HexColor("#f1f5f9")
LINE = colors.HexColor("#d9e0e7")

STATIC_IMG = os.path.join(os.path.dirname(__file__), "static", "img")


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("H", fontName="Helvetica-Bold", fontSize=16, textColor=BRAND, spaceAfter=2))
    ss.add(ParagraphStyle("Sub", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#64748b")))
    ss.add(ParagraphStyle("Sec", fontName="Helvetica-Bold", fontSize=10, textColor=ACCENT,
                          spaceBefore=10, spaceAfter=4))
    ss.add(ParagraphStyle("K", fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#475569")))
    ss.add(ParagraphStyle("V", fontName="Helvetica-Bold", fontSize=9, textColor=colors.HexColor("#0f172a")))
    return ss


def _fmt(v):
    if v is None or v == "":
        return "—"
    return str(v)


def build_candidate_pdf(candidate) -> bytes:
    """candidate: ORM Candidate (with .company and .history loaded)."""
    ss = _styles()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4,
                            topMargin=15 * mm, bottomMargin=15 * mm,
                            leftMargin=16 * mm, rightMargin=16 * mm)
    flow = []

    company = COMPANY_BY_CODE.get(candidate.company.code, {"name": candidate.company.code, "logo": ""})

    # header (logo + title)
    logo_path = os.path.join(STATIC_IMG, company.get("logo", ""))
    header_cells = []
    if company.get("logo") and os.path.exists(logo_path):
        try:
            header_cells.append(Image(logo_path, width=42 * mm, height=15 * mm, kind="proportional"))
        except Exception:
            header_cells.append(Paragraph(company["name"], ss["H"]))
    else:
        header_cells.append(Paragraph(company["name"], ss["H"]))

    title_block = [
        Paragraph("CANDIDATE APPLICATION", ss["Sub"]),
        Paragraph(_fmt(candidate.name), ss["H"]),
        Paragraph(f"{_fmt(candidate.position)} &nbsp;·&nbsp; {company['name']}", ss["Sub"]),
    ]
    head = Table([[header_cells[0], title_block]], colWidths=[55 * mm, None])
    head.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
    ]))
    flow.append(head)
    flow.append(Spacer(1, 4))
    flow.append(Table([[""]], colWidths=[doc.width],
                      style=[("LINEBELOW", (0, 0), (-1, -1), 2, ACCENT)]))

    # status strip
    stage = STAGE_BY_KEY.get(candidate.stage, {"label": candidate.stage})
    meta = [
        ["Status", _fmt(stage["label"])],
        ["Source", _fmt(candidate.source)],
        ["Applied On", candidate.created_at.strftime("%d %b %Y") if candidate.created_at else "—"],
        ["Candidate ID", f"#{candidate.id}"],
    ]
    mt = Table([[Paragraph(k, ss["K"]), Paragraph(v, ss["V"])] for k, v in meta],
               colWidths=[35 * mm, None])
    mt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GRAYBG),
        ("BOX", (0, 0), (-1, -1), 0.5, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    flow.append(Spacer(1, 8))
    flow.append(mt)

    # config-driven form fields, grouped
    fields = load_form_fields()
    data = dict(candidate.form_data or {})
    # ensure core values are present even if form_data missing them
    data.setdefault("full_name", candidate.name)
    data.setdefault("email", candidate.email)
    data.setdefault("phone", candidate.phone)
    data.setdefault("position", candidate.position)

    groups = {}
    for f in fields:
        groups.setdefault(f.get("group", "Details"), []).append(f)

    for gname, gfields in groups.items():
        flow.append(Paragraph(gname.upper(), ss["Sec"]))
        rows = [[Paragraph(f["label"], ss["K"]), Paragraph(_fmt(data.get(f["key"])), ss["V"])]
                for f in gfields]
        t = Table(rows, colWidths=[60 * mm, None])
        t.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        flow.append(t)

    # interview / joining block if present
    extra = []
    if candidate.interview_at:
        extra.append(["Interview", f"{candidate.interview_at.strftime('%d %b %Y %H:%M')}"
                      f" · {_fmt(candidate.interview_mode)} · {_fmt(candidate.interviewer)}"])
    if candidate.interview_result:
        extra.append(["Interview Result", _fmt(candidate.interview_result)])
    if candidate.joining_date:
        extra.append(["Date of Joining", candidate.joining_date.strftime("%d %b %Y")])
    if extra:
        flow.append(Paragraph("INTERVIEW / JOINING", ss["Sec"]))
        t = Table([[Paragraph(k, ss["K"]), Paragraph(v, ss["V"])] for k, v in extra],
                  colWidths=[60 * mm, None])
        t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                               ("TOPPADDING", (0, 0), (-1, -1), 4),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        flow.append(t)

    # stage history
    if candidate.history:
        flow.append(Paragraph("PIPELINE HISTORY", ss["Sec"]))
        rows = [[Paragraph("When", ss["K"]), Paragraph("Change", ss["K"]),
                 Paragraph("By", ss["K"]), Paragraph("Note", ss["K"])]]
        for h in candidate.history:
            frm = STAGE_BY_KEY.get(h.from_stage, {}).get("label", h.from_stage or "—")
            to = STAGE_BY_KEY.get(h.to_stage, {}).get("label", h.to_stage or "—")
            rows.append([
                Paragraph(h.changed_at.strftime("%d %b %H:%M") if h.changed_at else "—", ss["K"]),
                Paragraph(f"{frm} → {to}", ss["V"]),
                Paragraph(_fmt(h.changed_by_name), ss["K"]),
                Paragraph(_fmt(h.note), ss["K"]),
            ])
        t = Table(rows, colWidths=[24 * mm, 55 * mm, 30 * mm, None])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        flow.append(t)

    # footer
    flow.append(Spacer(1, 14))
    flow.append(Table([[""]], colWidths=[doc.width],
                      style=[("LINEABOVE", (0, 0), (-1, -1), 1, LINE)]))
    flow.append(Paragraph(
        f"Generated {datetime.now().strftime('%d %b %Y %H:%M')} · Group ATS · {company['name']}",
        ss["Sub"]))

    doc.build(flow)
    return buf.getvalue()
