"""REST API routes for VisiPyCalc.

All sheets are held in an in-process registry for the lifetime of the server.
In a production deployment you would persist them to a database or the
file-system; for this scaffold the in-memory store is intentional.

API summary
-----------
GET    /api/sheets                         List all sheets
POST   /api/sheets                         Create a new sheet
GET    /api/sheets/{sheet_id}              Get full sheet data
DELETE /api/sheets/{sheet_id}              Delete a sheet

GET    /api/sheets/{sheet_id}/cells/{ref}  Get a single cell
PUT    /api/sheets/{sheet_id}/cells/{ref}  Set cell content
DELETE /api/sheets/{sheet_id}/cells/{ref}  Clear a cell

POST   /api/sheets/{sheet_id}/import       Import VC / DIF / XLSX file
GET    /api/sheets/{sheet_id}/export/{fmt} Export to vc / dif / xlsx
"""

from __future__ import annotations

import io
import uuid
from typing import Annotated

from fastapi import APIRouter, Body, HTTPException, UploadFile, File, Path as FPath
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from visipycalc.engine import Spreadsheet
from visipycalc.formats.dif import load_dif, save_dif
from visipycalc.formats.excel import load_excel, save_excel
from visipycalc.formats.vc import load_vc, save_vc

router = APIRouter()

# ---------------------------------------------------------------------------
# In-memory sheet registry
# ---------------------------------------------------------------------------
_sheets: dict[str, Spreadsheet] = {}


def _get_sheet(sheet_id: str) -> Spreadsheet:
    sheet = _sheets.get(sheet_id)
    if sheet is None:
        raise HTTPException(status_code=404, detail=f"Sheet '{sheet_id}' not found")
    return sheet


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------


class SheetInfo(BaseModel):
    id: str
    name: str


class CreateSheetRequest(BaseModel):
    name: str = "Sheet1"


class CellUpdateRequest(BaseModel):
    content: str


# ---------------------------------------------------------------------------
# Sheet endpoints
# ---------------------------------------------------------------------------


@router.get("/sheets", response_model=list[SheetInfo])
def list_sheets() -> list[SheetInfo]:
    """Return metadata for every loaded sheet."""
    return [SheetInfo(id=sid, name=s.name) for sid, s in _sheets.items()]


@router.post("/sheets", response_model=SheetInfo, status_code=201)
def create_sheet(body: CreateSheetRequest = Body(default_factory=CreateSheetRequest)) -> SheetInfo:
    """Create a new empty spreadsheet."""
    sid = str(uuid.uuid4())
    _sheets[sid] = Spreadsheet(name=body.name)
    return SheetInfo(id=sid, name=body.name)


@router.get("/sheets/{sheet_id}")
def get_sheet(sheet_id: str) -> dict:
    """Return the full sheet data including all cell values."""
    sheet = _get_sheet(sheet_id)
    return {"id": sheet_id, **sheet.to_dict()}


@router.delete("/sheets/{sheet_id}", status_code=204)
def delete_sheet(sheet_id: str) -> None:
    """Delete a sheet."""
    _get_sheet(sheet_id)  # raises 404 if absent
    del _sheets[sheet_id]


# ---------------------------------------------------------------------------
# Cell endpoints
# ---------------------------------------------------------------------------


@router.get("/sheets/{sheet_id}/cells/{ref}")
def get_cell(sheet_id: str, ref: str) -> dict:
    """Return data for a single cell."""
    sheet = _get_sheet(sheet_id)
    return {"ref": ref.upper(), **sheet.cell(ref).to_dict()}


@router.put("/sheets/{sheet_id}/cells/{ref}", status_code=200)
def set_cell(sheet_id: str, ref: str, body: CellUpdateRequest) -> dict:
    """Set the content of a cell (formula, number, or label)."""
    sheet = _get_sheet(sheet_id)
    sheet.set_cell(ref, body.content)
    return {"ref": ref.upper(), **sheet.cell(ref).to_dict()}


@router.delete("/sheets/{sheet_id}/cells/{ref}", status_code=204)
def delete_cell(sheet_id: str, ref: str) -> None:
    """Clear a cell."""
    sheet = _get_sheet(sheet_id)
    sheet.delete_cell(ref)


# ---------------------------------------------------------------------------
# Import / Export endpoints
# ---------------------------------------------------------------------------


@router.post("/sheets/{sheet_id}/import", response_model=SheetInfo, status_code=200)
async def import_sheet(
    sheet_id: str,
    file: UploadFile = File(...),
) -> SheetInfo:
    """Replace the sheet contents by importing an uploaded file.

    The file format is determined by the file extension (.vc, .dif, .xlsx).
    """
    sheet = _get_sheet(sheet_id)
    filename = (file.filename or "").lower()
    data = await file.read()

    if filename.endswith(".vc"):
        new_sheet = load_vc(io.StringIO(data.decode("latin-1")))
    elif filename.endswith(".dif"):
        new_sheet = load_dif(io.StringIO(data.decode("latin-1")))
    elif filename.endswith(".xlsx"):
        import tempfile, os  # noqa: E401

        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            new_sheet = load_excel(tmp_path)
        finally:
            os.unlink(tmp_path)
    else:
        raise HTTPException(status_code=400, detail="Unsupported file format. Use .vc, .dif, or .xlsx")

    # Replace in registry
    new_sheet.name = sheet.name
    _sheets[sheet_id] = new_sheet
    return SheetInfo(id=sheet_id, name=new_sheet.name)


@router.get("/sheets/{sheet_id}/export/{fmt}")
def export_sheet(sheet_id: str, fmt: str) -> StreamingResponse:
    """Export a sheet in the requested format (vc, dif, xlsx)."""
    sheet = _get_sheet(sheet_id)
    fmt = fmt.lower()

    if fmt == "vc":
        buf = io.StringIO()
        save_vc(sheet, buf)
        content = buf.getvalue().encode("latin-1")
        media_type = "text/plain"
        filename = f"{sheet.name}.vc"
    elif fmt == "dif":
        buf = io.StringIO()
        save_dif(sheet, buf)
        content = buf.getvalue().encode("latin-1")
        media_type = "text/plain"
        filename = f"{sheet.name}.dif"
    elif fmt == "xlsx":
        import tempfile, os  # noqa: E401

        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            save_excel(sheet, tmp_path)
            with open(tmp_path, "rb") as fh:
                content = fh.read()
        finally:
            os.unlink(tmp_path)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = f"{sheet.name}.xlsx"
    else:
        raise HTTPException(status_code=400, detail="Unsupported format. Use vc, dif, or xlsx")

    return StreamingResponse(
        io.BytesIO(content),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
