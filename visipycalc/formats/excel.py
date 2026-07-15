"""Excel import/export for VisiPyCalc.

Uses ``openpyxl`` to read/write .xlsx files.
"""

from __future__ import annotations

from pathlib import Path
from typing import Union

from visipycalc.cell import CellType
from visipycalc.engine import Spreadsheet
from visipycalc.formula import index_to_col, parse_ref

try:
    import openpyxl
    from openpyxl.utils import get_column_letter
    HAS_OPENPYXL = True
except ImportError:  # pragma: no cover
    HAS_OPENPYXL = False


def _require_openpyxl() -> None:
    if not HAS_OPENPYXL:
        raise ImportError("openpyxl is required for Excel support: pip install openpyxl")


# ---------------------------------------------------------------------------
# Importer
# ---------------------------------------------------------------------------


def load_excel(source: Union[str, Path], sheet_name: str | None = None) -> Spreadsheet:
    """Load the first (or named) worksheet from an Excel .xlsx file.

    Parameters
    ----------
    source:
        Path to the .xlsx file.
    sheet_name:
        Name of the worksheet to load.  If ``None``, the first active sheet
        is used.

    Returns
    -------
    Spreadsheet
        A new :class:`~visipycalc.engine.Spreadsheet` populated with the
        cell values from the worksheet.
    """
    _require_openpyxl()
    wb = openpyxl.load_workbook(str(source), data_only=True)

    if sheet_name:
        ws = wb[sheet_name]
    else:
        ws = wb.active

    sheet = Spreadsheet(name=ws.title)

    for row in ws.iter_rows():
        for xl_cell in row:
            if xl_cell.value is None:
                continue
            ref = f"{get_column_letter(xl_cell.column)}{xl_cell.row}"
            val = xl_cell.value
            if isinstance(val, str):
                sheet.set_cell(ref, f'"{val}')
            elif isinstance(val, (int, float)):
                sheet.set_cell(ref, str(val))
            else:
                sheet.set_cell(ref, str(val))

    return sheet


# ---------------------------------------------------------------------------
# Exporter
# ---------------------------------------------------------------------------


def save_excel(sheet: Spreadsheet, dest: Union[str, Path]) -> None:
    """Save a ``Spreadsheet`` to an Excel .xlsx file.

    Parameters
    ----------
    sheet:
        The spreadsheet to export.
    dest:
        Destination path for the .xlsx file.
    """
    _require_openpyxl()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet.name  # type: ignore[assignment]

    for ref, cell in sheet._cells.items():
        if cell.is_empty:
            continue
        try:
            col_str, row = parse_ref(ref)
        except ValueError:
            continue
        from visipycalc.formula import col_to_index
        col_idx = col_to_index(col_str) + 1  # openpyxl uses 1-based

        xl_cell = ws.cell(row=row, column=col_idx)

        if cell.cell_type == CellType.LABEL:
            xl_cell.value = str(cell.value or "")
        elif cell.value is not None:
            try:
                xl_cell.value = float(cell.value)  # type: ignore[arg-type]
            except (ValueError, TypeError):
                xl_cell.value = str(cell.value)
        # If the original was a formula, also store the formula string
        if cell.cell_type == CellType.FORMULA and cell.formula:
            # Excel formulas start with '=' — translate @SUM etc. is complex;
            # store the raw display value instead.
            pass

    # Set column widths
    for col_letter, width in sheet._col_widths.items():
        ws.column_dimensions[col_letter].width = width

    wb.save(str(dest))
