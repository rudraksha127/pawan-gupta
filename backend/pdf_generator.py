"""Pure-Python ReportLab PDF generator — simplified plain, centered, print-friendly formatting.

Works identically locally and on Vercel Python Serverless Functions (no Chrome/GTK/disk state).
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .models import MasterAllocation, RoomAllocation

BLACK = colors.black
BORDER = colors.HexColor("#444444")
BORDER_LIGHT = colors.HexColor("#888888")
WHITE = colors.white


@dataclass
class GeneratedPdf:
    key: str
    pdf_bytes: bytes
    pages: int


def _truncate(text: str, max_chars: int) -> str:
    s = (text or "").strip()
    if len(s) <= max_chars:
        return s
    return s[: max(1, max_chars - 1)].rstrip() + "…"


def generate_room_chart_pdf(master: MasterAllocation) -> GeneratedPdf:
    """Render A4 Landscape Room Chart — plain white cells, all text centered, 1 page per room."""
    buf = io.BytesIO()
    page_w, page_h = landscape(A4)
    margin = 10 * mm
    usable_w = page_w - 2 * margin
    c = canvas.Canvas(buf, pagesize=(page_w, page_h))

    exam = master.exam_details
    total_pages = len(master.active_rooms)

    for page_idx, ra in enumerate(master.active_rooms, start=1):
        _draw_room_chart_page(c, exam, ra, page_idx, total_pages, page_w, page_h, margin, usable_w)
        c.showPage()

    c.save()
    return GeneratedPdf(key="room_chart", pdf_bytes=buf.getvalue(), pages=total_pages)


def _draw_room_chart_page(
    c: canvas.Canvas,
    exam,
    ra: RoomAllocation,
    page_idx: int,
    total_pages: int,
    page_w: float,
    page_h: float,
    margin: float,
    usable_w: float,
) -> None:
    room = ra.room
    cx_mid = page_w / 2
    y = page_h - margin

    # Centered plain header
    inst = exam.institution_name or "Examination Seating Chart"
    if exam.institution_code:
        inst = f"{inst} ({exam.institution_code})"
    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(cx_mid, y - 10, _truncate(inst, 95))

    ex_line = exam.examination_title or "ROOM SEATING CHART"
    if exam.course_and_semester:
        ex_line = f"{ex_line} - {exam.course_and_semester}"
    if exam.examination_date:
        ex_line = f"{ex_line} | Date: {exam.examination_date}"
    c.setFont("Helvetica", 8.5)
    c.drawCentredString(cx_mid, y - 21, _truncate(ex_line, 120))

    loc_parts = [p for p in (f"Room {room.room_no}", f"Block {room.block}" if room.block else "", f"Floor {room.floor}" if room.floor else "") if p]
    mode_tag = "Double (2/desk)" if ra.occupancy == 2 else "Single (1/desk)"
    branch_str = ", ".join(f"{br}: {cnt}" for br, cnt in ra.branch_counts.items())
    room_meta = f"{' | '.join(loc_parts)} | {mode_tag} | Total: {ra.student_count} / {room.capacity_for_occupancy(ra.occupancy)} | {branch_str}"
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(cx_mid, y - 32, _truncate(room_meta, 135))

    y -= 40
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.8)
    c.line(margin, y, page_w - margin, y)

    # Blackboard label
    y -= 12
    c.setFont("Helvetica-Bold", 7.5)
    c.drawCentredString(cx_mid, y, "BLACKBOARD / INVIGILATOR DESK")
    y -= 6

    footer_h = 30
    grid_bottom = margin + footer_h
    grid_h = max(60, y - grid_bottom)

    cols = room.columns
    max_rows = room.max_rows
    col_header_h = 14
    col_w = usable_w / max(1, cols)
    row_h = min(56, (grid_h - col_header_h) / max(1, max_rows))

    # Plain centered column headers (no fill)
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.6)
    for col_i in range(cols):
        cx = margin + col_i * col_w
        c.rect(cx, y - col_header_h, col_w, col_header_h, fill=0, stroke=1)
        c.setFillColor(BLACK)
        c.setFont("Helvetica-Bold", 7.5)
        c.drawCentredString(
            cx + col_w / 2,
            y - col_header_h + 4,
            f"Col {col_i + 1} ({room.seats_per_column[col_i]})",
        )

    if max_rows >= 9 or cols >= 9:
        roll_fs, meta_fs = 6.0, 5.2
    elif max_rows >= 7 or cols >= 7:
        roll_fs, meta_fs = 7.0, 5.8
    else:
        roll_fs, meta_fs = 8.0, 6.4

    # Plain centered desk cells (no cell fills, crisp borders only)
    for r_i in range(max_rows):
        cy = y - col_header_h - (r_i + 1) * row_h
        for col_i in range(cols):
            cx = margin + col_i * col_w
            c.setStrokeColor(BORDER)
            c.setLineWidth(0.5)
            c.rect(cx, cy, col_w, row_h, fill=0, stroke=1)

            if r_i >= room.seats_per_column[col_i]:
                c.setFillColor(BLACK)
                c.setFont("Helvetica", 7)
                c.drawCentredString(cx + col_w / 2, cy + row_h / 2 - 2.5, "-")
                continue

            desk_no = room.desk_number(r_i, col_i)
            occupants = ra.desk_lookup.get(f"{r_i}:{col_i}", [])
            if not occupants:
                c.setFillColor(BLACK)
                c.setFont("Helvetica", meta_fs)
                c.drawCentredString(cx + col_w / 2, cy + row_h / 2 - 2, f"D{desk_no} - Empty")
                continue

            if ra.occupancy == 1:
                occ = occupants[0]
                max_r = max(6, int((col_w - 4) / (roll_fs * 0.56)))
                line1 = f"#{occ.seat_number} ({occ.student.branch})"
                line2 = _truncate(occ.student.roll_no, max_r)
                line3 = _truncate(occ.student.student_name, max(8, int((col_w - 4) / (meta_fs * 0.55))))
                mid_y = cy + row_h / 2

                c.setFillColor(BLACK)
                if row_h >= 28:
                    c.setFont("Helvetica", meta_fs)
                    c.drawCentredString(cx + col_w / 2, mid_y + roll_fs - 0.5, line1)
                    c.setFont("Helvetica-Bold", roll_fs)
                    c.drawCentredString(cx + col_w / 2, mid_y - 2.5, line2)
                    c.setFont("Helvetica", meta_fs)
                    c.drawCentredString(cx + col_w / 2, mid_y - roll_fs - 2.5, line3)
                else:
                    c.setFont("Helvetica", meta_fs)
                    c.drawCentredString(cx + col_w / 2, mid_y + 2.5, line1)
                    c.setFont("Helvetica-Bold", roll_fs)
                    c.drawCentredString(cx + col_w / 2, mid_y - roll_fs + 1.5, line2)
            else:
                half_w = col_w / 2
                c.line(cx + half_w, cy, cx + half_w, cy + row_h)
                by_slot = {o.desk_slot: o for o in occupants}
                d_roll_fs = max(4.8, roll_fs - 1.5)
                d_meta_fs = max(4.4, meta_fs - 1.0)
                mid_y = cy + row_h / 2

                for slot in (0, 1):
                    sx = cx + slot * half_w + half_w / 2
                    occ = by_slot.get(slot)
                    tag = f"D{desk_no}{'A' if slot == 0 else 'B'}"
                    c.setFillColor(BLACK)
                    if occ is None:
                        c.setFont("Helvetica", d_meta_fs)
                        c.drawCentredString(sx, mid_y - 1.5, f"{tag} -")
                        continue

                    max_r = max(5, int((half_w - 3) / (d_roll_fs * 0.58)))
                    c.setFont("Helvetica", d_meta_fs)
                    c.drawCentredString(sx, mid_y + d_roll_fs - 0.5, f"{tag} {occ.student.branch}")
                    c.setFont("Helvetica-Bold", d_roll_fs)
                    c.drawCentredString(sx, mid_y - 2.5, _truncate(occ.student.roll_no, max_r))
                    if row_h >= 28:
                        max_n = max(6, int((half_w - 3) / (d_meta_fs * 0.55)))
                        c.setFont("Helvetica", d_meta_fs)
                        c.drawCentredString(sx, mid_y - d_roll_fs - 2.5, _truncate(occ.student.student_name, max_n))

    # Plain centered footer signatures
    fy = margin + 10
    inv_w = 220
    for idx, name in enumerate((room.invigilator_1, room.invigilator_2), start=1):
        ix = margin + (idx - 1) * (inv_w + 30)
        c.setStrokeColor(BORDER)
        c.setLineWidth(0.5)
        c.line(ix, fy + 4, ix + inv_w, fy + 4)
        c.setFillColor(BLACK)
        c.setFont("Helvetica", 7.2)
        c.drawCentredString(ix + inv_w / 2, fy - 5, _truncate(f"Invigilator {idx}: {name or 'Sign'}", 42))

    c.setFont("Helvetica", 7.2)
    c.drawRightString(page_w - margin, fy - 5, f"Room {room.room_no} | Page {page_idx} of {total_pages}")


def generate_room_summary_pdf(master: MasterAllocation) -> GeneratedPdf:
    """Render A4 Portrait Room Summary — plain centered table, no cell fills."""
    buf = io.BytesIO()
    page_w, page_h = A4
    margin = 12 * mm
    usable_w = page_w - 2 * margin
    exam = master.exam_details

    page_count_holder = {"pages": 0}

    def _on_page(canvas_obj: canvas.Canvas, doc) -> None:
        page_count_holder["pages"] = max(page_count_holder["pages"], doc.page)
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 7.5)
        canvas_obj.setFillColor(BLACK)
        canvas_obj.drawCentredString(page_w / 2, 8 * mm, f"Room Summary | Page {doc.page}")
        canvas_obj.restoreState()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=14 * mm,
        title="Room Summary",
    )

    title_style = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=12.5, textColor=BLACK, leading=15, alignment=1)
    sub_style = ParagraphStyle("sub", fontName="Helvetica", fontSize=8.5, textColor=BLACK, leading=11, alignment=1)
    cell_style = ParagraphStyle("cell", fontName="Helvetica", fontSize=7.4, textColor=BLACK, leading=9.2, alignment=1)
    cell_bold = ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=7.5, textColor=BLACK, leading=9.4, alignment=1)

    inst = exam.institution_name or "Examination Room Summary"
    if exam.institution_code:
        inst = f"{inst} ({exam.institution_code})"
    ex_line = exam.examination_title or "ROOM ALLOCATION SUMMARY"
    if exam.examination_date:
        ex_line = f"{ex_line} | Date: {exam.examination_date}"
    meta_line = f"Total Students: {master.grand_total} | Branches: {len(master.branches)} | Active Rooms: {len(master.active_rooms)}"

    data = [[
        Paragraph("Branch", cell_bold),
        Paragraph("Type", cell_bold),
        Paragraph("Enrollment Number / Range", cell_bold),
        Paragraph("Count", cell_bold),
        Paragraph("Room No", cell_bold),
        Paragraph("Block", cell_bold),
        Paragraph("Floor", cell_bold),
    ]]

    span_rows: list[int] = []
    current_branch = None
    for row in master.room_summary_rows:
        if current_branch is not None and row.branch != current_branch:
            span_rows.append(len(data))
            data.append([
                Paragraph(f"{current_branch} Total", cell_bold),
                "",
                "",
                Paragraph(str(master.branch_totals[current_branch]), cell_bold),
                "",
                "",
                "",
            ])
        current_branch = row.branch
        data.append([
            Paragraph(row.branch, cell_style),
            Paragraph(row.student_type, cell_style),
            Paragraph(row.enrollment_range, cell_style),
            Paragraph(str(row.count), cell_style),
            Paragraph(row.room_no, cell_style),
            Paragraph(row.block or "-", cell_style),
            Paragraph(row.floor or "-", cell_style),
        ])

    if current_branch is not None:
        span_rows.append(len(data))
        data.append([
            Paragraph(f"{current_branch} Total", cell_bold),
            "",
            "",
            Paragraph(str(master.branch_totals[current_branch]), cell_bold),
            "",
            "",
            "",
        ])

    grand_row_idx = len(data)
    data.append([
        Paragraph("GRAND TOTAL", cell_bold),
        "",
        "",
        Paragraph(str(master.grand_total), cell_bold),
        Paragraph(f"{len(master.active_rooms)} Rooms", cell_bold),
        "",
        "",
    ])

    col_widths = [
        usable_w * 0.12,
        usable_w * 0.11,
        usable_w * 0.41,
        usable_w * 0.08,
        usable_w * 0.10,
        usable_w * 0.09,
        usable_w * 0.09,
    ]
    tbl = Table(data, colWidths=col_widths, repeatRows=1)

    style_cmds = [
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("SPAN", (0, grand_row_idx), (2, grand_row_idx)),
        ("SPAN", (4, grand_row_idx), (6, grand_row_idx)),
    ]
    for r_i in span_rows:
        style_cmds.append(("SPAN", (0, r_i), (2, r_i)))
        style_cmds.append(("SPAN", (4, r_i), (6, r_i)))

    tbl.setStyle(TableStyle(style_cmds))

    story = [
        Paragraph(inst, title_style),
        Paragraph(ex_line, sub_style),
        Paragraph(meta_line, sub_style),
        Spacer(1, 8),
        tbl,
    ]
    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)

    return GeneratedPdf(
        key="room_summary",
        pdf_bytes=buf.getvalue(),
        pages=max(1, page_count_holder["pages"]),
    )


def generate_board_summary_pdf(master: MasterAllocation) -> GeneratedPdf:
    """Render A4 Landscape Board Summary — plain centered matrix, no cell fills."""
    buf = io.BytesIO()
    page_w, page_h = landscape(A4)
    margin = 9 * mm
    usable_w = page_w - 2 * margin
    c = canvas.Canvas(buf, pagesize=(page_w, page_h))

    exam = master.exam_details
    active_rooms = master.active_rooms
    n_rooms = len(active_rooms)
    cx_mid = page_w / 2
    y = page_h - margin

    # Centered plain header
    inst = exam.institution_name or "Examination Board Summary"
    if exam.institution_code:
        inst = f"{inst} ({exam.institution_code})"
    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(cx_mid, y - 10, _truncate(inst, 95))

    ex_line = exam.examination_title or "BOARD SUMMARY"
    if exam.examination_date:
        ex_line = f"{ex_line} | Date: {exam.examination_date}"
    c.setFont("Helvetica", 8.5)
    c.drawCentredString(cx_mid, y - 21, _truncate(ex_line, 120))

    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(
        cx_mid,
        y - 32,
        f"Grand Total: {master.grand_total} | Branches: {len(master.board_rows)} | Active Rooms: {n_rooms}",
    )

    y -= 42

    branch_col_w = 84 if n_rooms >= 25 else 108
    code_col_w = 38 if n_rooms >= 25 else 46
    total_col_w = 36 if n_rooms >= 25 else 44
    room_col_w = (usable_w - branch_col_w - code_col_w - total_col_w) / max(1, n_rooms)

    vertical_hdr = n_rooms >= 18
    hdr_h = 44 if vertical_hdr else 18
    data_font = 5.7 if n_rooms >= 34 else (6.5 if n_rooms >= 20 else 7.6)
    row_h = max(14, min(20, (y - margin - 60 - hdr_h) / max(1, len(master.board_rows) + 1)))

    # Plain header row (no fill, crisp borders, centered)
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.6)
    c.rect(margin, y - hdr_h, usable_w, hdr_h, fill=0, stroke=1)
    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(margin + branch_col_w / 2, y - hdr_h / 2 - 2.5, "Branch")
    c.line(margin + branch_col_w, y, margin + branch_col_w, y - hdr_h)
    c.drawCentredString(margin + branch_col_w + code_col_w / 2, y - hdr_h / 2 - 2.5, "Code")
    c.line(margin + branch_col_w + code_col_w, y, margin + branch_col_w + code_col_w, y - hdr_h)

    for i, ra in enumerate(active_rooms):
        rx = margin + branch_col_w + code_col_w + i * room_col_w
        c.line(rx, y, rx, y - hdr_h)
        label = _truncate(ra.room.room_no, 10)
        if vertical_hdr:
            c.saveState()
            c.translate(rx + room_col_w / 2 + data_font * 0.35, y - hdr_h / 2)
            c.rotate(90)
            c.setFont("Helvetica-Bold", data_font)
            c.drawCentredString(0, 0, label)
            c.restoreState()
        else:
            c.setFont("Helvetica-Bold", data_font)
            c.drawCentredString(rx + room_col_w / 2, y - hdr_h / 2 - 2.5, label)

    tx = margin + usable_w - total_col_w
    c.line(tx, y, tx, y - hdr_h)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(tx + total_col_w / 2, y - hdr_h / 2 - 2.5, "Total")

    cy = y - hdr_h

    # Plain centered branch rows (no fills)
    for brow in master.board_rows:
        cy -= row_h
        c.setStrokeColor(BORDER_LIGHT)
        c.setLineWidth(0.45)
        c.rect(margin, cy, usable_w, row_h, fill=0, stroke=1)
        c.setFillColor(BLACK)
        c.setFont("Helvetica", max(6.0, data_font))
        c.drawCentredString(margin + branch_col_w / 2, cy + row_h / 2 - 2.2, _truncate(brow.branch, 20))
        c.line(margin + branch_col_w, cy, margin + branch_col_w, cy + row_h)
        c.drawCentredString(margin + branch_col_w + code_col_w / 2, cy + row_h / 2 - 2.2, brow.branch_code)
        c.line(margin + branch_col_w + code_col_w, cy, margin + branch_col_w + code_col_w, cy + row_h)

        for i, ra in enumerate(active_rooms):
            rx = margin + branch_col_w + code_col_w + i * room_col_w
            c.line(rx, cy, rx, cy + row_h)
            val = brow.room_counts.get(ra.room.room_no, 0)
            c.drawCentredString(rx + room_col_w / 2, cy + row_h / 2 - 2.2, str(val) if val > 0 else "-")

        c.line(tx, cy, tx, cy + row_h)
        c.setFont("Helvetica-Bold", max(6.0, data_font))
        c.drawCentredString(tx + total_col_w / 2, cy + row_h / 2 - 2.2, str(brow.total))

    # Plain centered room totals row (no fill, bold text)
    cy -= row_h
    c.setStrokeColor(BORDER)
    c.setLineWidth(0.6)
    c.rect(margin, cy, usable_w, row_h, fill=0, stroke=1)
    c.setFillColor(BLACK)
    c.setFont("Helvetica-Bold", max(6.0, data_font))
    c.drawCentredString(margin + (branch_col_w + code_col_w) / 2, cy + row_h / 2 - 2.2, "Total")

    for i, ra in enumerate(active_rooms):
        rx = margin + branch_col_w + code_col_w + i * room_col_w
        c.line(rx, cy, rx, cy + row_h)
        val = master.board_room_totals.get(ra.room.room_no, 0)
        c.drawCentredString(rx + room_col_w / 2, cy + row_h / 2 - 2.2, str(val))

    c.line(tx, cy, tx, cy + row_h)
    c.drawCentredString(tx + total_col_w / 2, cy + row_h / 2 - 2.2, str(master.grand_total))

    # Plain centered signature row
    sig_y = max(margin + 18, cy - 36)
    sig_w = 135
    for sx, lbl in zip(
        (margin, page_w / 2 - sig_w / 2, page_w - margin - sig_w),
        ("Prepared By", "Checked By", "Controller of Examinations"),
    ):
        c.setStrokeColor(BORDER)
        c.setLineWidth(0.5)
        c.line(sx, sig_y + 10, sx + sig_w, sig_y + 10)
        c.setFillColor(BLACK)
        c.setFont("Helvetica", 7.3)
        c.drawCentredString(sx + sig_w / 2, sig_y, lbl)

    c.setFont("Helvetica", 7)
    c.drawCentredString(cx_mid, margin - 2, "Board Summary | Page 1 of 1")

    c.showPage()
    c.save()
    return GeneratedPdf(key="board_summary", pdf_bytes=buf.getvalue(), pages=1)


def generate_all_reports_bytes(master: MasterAllocation) -> dict[str, GeneratedPdf]:
    """Generate all three PDFs in memory from a single MasterAllocation."""
    return {
        "room_chart": generate_room_chart_pdf(master),
        "room_summary": generate_room_summary_pdf(master),
        "board_summary": generate_board_summary_pdf(master),
    }
