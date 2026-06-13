"""
Build the master applicant Excel and push it to OneDrive.

Strategy: rebuild the whole per-company sheet from the DB each sync (idempotent,
avoids fragile incremental Graph workbook edits). Called fire-and-forget so a
Graph hiccup never blocks the HTTP response.
"""
import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from config import COMPANY_BY_CODE, STAGE_BY_KEY, load_form_fields
import onedrive

HEAD_FILL = PatternFill("solid", fgColor="0F2740")
HEAD_FONT = Font(bold=True, color="FFFFFF", size=10)
THIN = Side(style="thin", color="D9E0E7")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _columns():
    base = ["ID", "Name", "Email", "Phone", "Position", "Source", "Status"]
    form_cols = [f["label"] for f in load_form_fields()
                 if f.get("core") not in ("name", "email", "phone", "position")]
    tail = ["Interview On", "Interview Mode", "Interviewer", "Interview Result",
            "Date of Joining", "Applied On", "Last Updated"]
    return base + form_cols + tail


def _row(candidate):
    data = candidate.form_data or {}
    stage = STAGE_BY_KEY.get(candidate.stage, {}).get("label", candidate.stage)
    row = [
        candidate.id, candidate.name, candidate.email, candidate.phone,
        candidate.position, candidate.source, stage,
    ]
    for f in load_form_fields():
        if f.get("core") in ("name", "email", "phone", "position"):
            continue
        row.append(data.get(f["key"], ""))
    row += [
        candidate.interview_at.strftime("%Y-%m-%d %H:%M") if candidate.interview_at else "",
        candidate.interview_mode or "",
        candidate.interviewer or "",
        candidate.interview_result or "",
        candidate.joining_date.strftime("%Y-%m-%d") if candidate.joining_date else "",
        candidate.created_at.strftime("%Y-%m-%d %H:%M") if candidate.created_at else "",
        candidate.updated_at.strftime("%Y-%m-%d %H:%M") if candidate.updated_at else "",
    ]
    return row


def build_company_workbook(company_code: str, candidates) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Applicants"

    cols = _columns()
    ws.append(cols)
    for ci, _ in enumerate(cols, start=1):
        cell = ws.cell(row=1, column=ci)
        cell.fill = HEAD_FILL
        cell.font = HEAD_FONT
        cell.alignment = Alignment(vertical="center")
        cell.border = BORDER

    for c in candidates:
        ws.append(_row(c))

    # widths + borders
    for ci in range(1, len(cols) + 1):
        letter = get_column_letter(ci)
        maxlen = max([len(str(cols[ci - 1]))] +
                     [len(str(ws.cell(row=r, column=ci).value or "")) for r in range(2, ws.max_row + 1)])
        ws.column_dimensions[letter].width = min(max(maxlen + 2, 10), 40)
    ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def sync_company_excel(company_code: str, candidates):
    """Best-effort push of the company master sheet to OneDrive."""
    if not onedrive.graph_configured():
        return None
    content = build_company_workbook(company_code, candidates)
    from config import get_settings
    root = get_settings().ATS_ROOT_FOLDER
    filename = f"ATS_Master_{company_code}.xlsx"
    url, _ = onedrive.upload_bytes(
        [root, company_code], filename, content,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    return url
