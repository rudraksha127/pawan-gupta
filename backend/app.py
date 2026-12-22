"""Stateless FastAPI application for SeatWise (Vercel Serverless + local compatible)."""

from __future__ import annotations

import base64
import io
import json
import re
import zipfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .allocator import AllocationError, allocate_seats
from .excel_reader import read_excel_workbook
from .models import MasterAllocation, ParsedWorkbook, RoomConfig
from .pdf_generator import generate_all_reports_bytes
from .template_builder import build_template_xlsx
from .validator import validate_workbook

PROJECT_ROOT = Path(__file__).parent.parent
DIST_DIR = PROJECT_ROOT / "dist"

app = FastAPI(title="SeatWise — Examination Seating Plan Generator", version="2.0.0")

if (DIST_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_DIR / "assets")), name="assets")


def _safe_file_prefix(exam_date: str, subject_code: str) -> str:
    raw = "_".join(p for p in (exam_date.strip(), subject_code.strip()) if p)
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", raw).strip("_")
    return cleaned or "SeatWise"


def _prepare_and_allocate(
    data: bytes,
    filename: str,
    occupancy: int,
    seed: int,
    selected_rooms: str | None,
    rooms_override: str | None,
    exam_details_override: str | None,
) -> tuple[MasterAllocation | None, JSONResponse | None]:
    parsed: ParsedWorkbook = read_excel_workbook(data, filename)

    if exam_details_override:
        try:
            ov = json.loads(exam_details_override)
            if isinstance(ov, dict):
                for key in (
                    "institution_name",
                    "institution_code",
                    "examination_title",
                    "examination_date",
                    "course_and_semester",
                ):
                    if key in ov and isinstance(ov[key], str):
                        setattr(parsed.exam_details, key, ov[key].strip())
        except (ValueError, TypeError):
            pass

    if rooms_override:
        try:
            raw_rooms = json.loads(rooms_override)
            if not isinstance(raw_rooms, list):
                raise ValueError("rooms_override must be a list.")
            overridden: list[RoomConfig] = []
            for idx, item in enumerate(raw_rooms):
                room_no = str(item.get("room_no", "")).strip()
                if not room_no:
                    return None, JSONResponse(
                        status_code=400,
                        content={"error": f"Room entry #{idx + 1} is missing a Room No."},
                    )
                rows_val = int(item.get("rows", 0))
                cols_val = int(item.get("columns", 0))
                spc_raw = item.get("seats_per_column")
                if isinstance(spc_raw, str):
                    tokens = [t.strip() for t in re.split(r"[,;/\s]+", spc_raw) if t.strip()]
                    col_heights = [int(t) for t in tokens] if tokens else [rows_val] * cols_val
                elif isinstance(spc_raw, list) and spc_raw:
                    col_heights = [int(x) for x in spc_raw]
                else:
                    col_heights = [rows_val] * cols_val

                if not col_heights or any(h <= 0 for h in col_heights):
                    return None, JSONResponse(
                        status_code=400,
                        content={"error": f"Room '{room_no}' has invalid Rows/Columns/Seats per Column."},
                    )
                avail_desks = item.get("available_desk_count")
                avail_int = int(avail_desks) if avail_desks not in (None, "", 0) else None
                official_cap = item.get("official_capacity")
                official_int = int(official_cap) if official_cap not in (None, "", 0) else None

                overridden.append(
                    RoomConfig(
                        room_no=room_no,
                        rows=max(col_heights),
                        columns=len(col_heights),
                        seats_per_column=col_heights,
                        available_desk_count=avail_int,
                        official_capacity=official_int,
                        block=str(item.get("block", "")).strip(),
                        floor=str(item.get("floor", "")).strip(),
                        invigilator_1=str(item.get("invigilator_1", "")).strip(),
                        invigilator_2=str(item.get("invigilator_2", "")).strip(),
                        order_index=idx,
                    )
                )
            if not overridden:
                return None, JSONResponse(
                    status_code=400,
                    content={"error": "Please select or add at least one room."},
                )
            parsed.rooms = overridden
        except (ValueError, TypeError) as exc:
            return None, JSONResponse(
                status_code=400,
                content={"error": f"Invalid room configuration provided: {exc}"},
            )
    elif selected_rooms is not None:
        try:
            chosen = json.loads(selected_rooms)
            if not isinstance(chosen, list):
                raise ValueError("selected_rooms must be a list.")
            chosen_set = {str(x).strip() for x in chosen if str(x).strip()}
        except (ValueError, TypeError):
            return None, JSONResponse(
                status_code=400, content={"error": "Invalid selected_rooms parameter."}
            )
        if not chosen_set:
            return None, JSONResponse(
                status_code=400, content={"error": "Please select at least one room."}
            )
        parsed.rooms = [r for r in parsed.rooms if r.room_no in chosen_set]
        if not parsed.rooms:
            return None, JSONResponse(
                status_code=400,
                content={"error": "None of the selected rooms were found in the workbook."},
            )

    summary = validate_workbook(parsed)
    # Ignore only the double-occupancy total error when checking non-capacity issues;
    # exact capacity for the chosen occupancy is checked inside allocate_seats.
    if not summary.valid:
        return None, JSONResponse(
            status_code=400,
            content={
                "error": "Cannot allocate while blocking validation errors exist. Please resolve them first.",
                "errors": [e.model_dump() for e in summary.errors],
            },
        )

    try:
        master = allocate_seats(
            exam_details=parsed.exam_details,
            rooms=parsed.rooms,
            students=parsed.students,
            occupancy=occupancy,
            seed=seed,
        )
        return master, None
    except AllocationError as exc:
        return None, JSONResponse(
            status_code=400,
            content={"error": exc.message, "details": exc.details},
        )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/template")
async def download_template() -> StreamingResponse:
    content = build_template_xlsx()
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="SeatWise_Seating_Template.xlsx"'},
    )


@app.post("/api/validate")
async def validate_upload(file: UploadFile = File(...)) -> JSONResponse:
    filename = file.filename or "workbook.xlsx"
    if not filename.lower().endswith(".xlsx"):
        return JSONResponse(
            status_code=400,
            content={"error": "Only .xlsx Excel workbooks are supported. Please upload a valid .xlsx file."},
        )
    data = await file.read()
    if not data:
        return JSONResponse(status_code=400, content={"error": "The uploaded file is empty."})

    parsed = read_excel_workbook(data, filename)
    summary = validate_workbook(parsed)
    return JSONResponse(content={"summary": summary.model_dump()})


@app.post("/api/allocate")
async def allocate_preview(
    file: UploadFile = File(...),
    occupancy: int = Form(default=1),
    seed: int = Form(default=2026),
    selected_rooms: str | None = Form(default=None),
    rooms_override: str | None = Form(default=None),
    exam_details_override: str | None = Form(default=None),
) -> JSONResponse:
    """Run branch-wise random alternate allocation and return Screen 4 Allocation Summary."""
    filename = file.filename or "workbook.xlsx"
    data = await file.read()
    if not data:
        return JSONResponse(status_code=400, content={"error": "The uploaded file is empty."})

    master, err = _prepare_and_allocate(
        data, filename, occupancy, seed, selected_rooms, rooms_override, exam_details_override
    )
    if err is not None or master is None:
        return err  # type: ignore[return-value]

    return JSONResponse(
        content={
            "status": "allocated",
            "occupancy": master.occupancy,
            "seed": master.seed,
            "total_students": master.total_allocated_students,
            "branch_count": len(master.branches),
            "active_rooms": len(master.active_rooms),
            "configured_rooms": master.all_rooms_count,
            "total_capacity": master.total_effective_capacity,
            "capacity_status": "Sufficient",
            "branch_distribution": [b.model_dump() for b in master.branch_distribution],
            "verification_checks": [c.model_dump() for c in master.verification_checks],
        }
    )


@app.post("/api/generate")
async def generate_reports(
    file: UploadFile = File(...),
    occupancy: int = Form(default=1),
    seed: int = Form(default=2026),
    selected_rooms: str | None = Form(default=None),
    rooms_override: str | None = Form(default=None),
    exam_details_override: str | None = Form(default=None),
) -> JSONResponse:
    """Run allocation + generate all 3 PDFs and a combined ZIP in memory (stateless)."""
    filename = file.filename or "workbook.xlsx"
    data = await file.read()
    if not data:
        return JSONResponse(status_code=400, content={"error": "The uploaded file is empty."})

    master, err = _prepare_and_allocate(
        data, filename, occupancy, seed, selected_rooms, rooms_override, exam_details_override
    )
    if err is not None or master is None:
        return err  # type: ignore[return-value]

    pdfs = generate_all_reports_bytes(master)
    prefix = _safe_file_prefix(master.exam_details.examination_date, "")

    report_defs = [
        (
            "room_chart",
            "Room Chart",
            "Room-wise seating arrangement",
            f"{prefix}_RoomChart.pdf",
        ),
        (
            "room_summary",
            "Room Summary",
            "Branch-wise room allocation",
            f"{prefix}_RoomSummary.pdf",
        ),
        (
            "board_summary",
            "Board Summary",
            "Branch vs Room allocation matrix",
            f"{prefix}_BoardSummary.pdf",
        ),
    ]

    reports = []
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for key, title, desc, out_name in report_defs:
            gen = pdfs[key]
            zf.writestr(out_name, gen.pdf_bytes)
            reports.append(
                {
                    "key": key,
                    "title": title,
                    "description": desc,
                    "filename": out_name,
                    "pages": gen.pages,
                    "size_bytes": len(gen.pdf_bytes),
                    "content_base64": base64.b64encode(gen.pdf_bytes).decode("ascii"),
                }
            )

    zip_bytes = zip_buf.getvalue()
    room_chart_total = sum(r.student_count for r in master.active_rooms)
    room_summary_total = sum(r.count for r in master.room_summary_rows)
    board_summary_total = sum(r.total for r in master.board_rows)

    return JSONResponse(
        content={
            "status": "ready",
            "occupancy": master.occupancy,
            "seed": master.seed,
            "reconciled": master.is_reconciled,
            "reconciliation": {
                "input_count": master.total_input_students,
                "room_chart_count": room_chart_total,
                "room_summary_count": room_summary_total,
                "board_summary_count": board_summary_total,
                "active_rooms": len(master.active_rooms),
                "configured_rooms": master.all_rooms_count,
                "branches": len(master.branches),
            },
            "reports": reports,
            "zip_filename": f"{prefix}_SeatWise_Reports.zip",
            "zip_size_bytes": len(zip_bytes),
            "zip_base64": base64.b64encode(zip_bytes).decode("ascii"),
        }
    )


@app.get("/")
async def index() -> FileResponse:
    index_file = DIST_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(
            status_code=503,
            detail="Frontend build not found. Run 'npm run build' first.",
        )
    return FileResponse(path=str(index_file), media_type="text/html")
