"""Reader and writer for the native VisiCalc .VC file format.

VisiCalc .VC file format overview
----------------------------------
Each line in a .VC file represents either a cell value/formula or a
formatting command.  The most common line types are:

    >A1:+B1+C1      — formula in cell A1
    >B2:"Hello      — label in cell B2 (bare quote prefix means label)
    >C3:42          — number in cell C3
    /W10            — set window 1 column width to 10
    /C,9            — set default column width to 9
    /FG             — set global format to General
    /GCo            — global compute order (column or row)
    /GOC            — go-to / global options

We implement a practical subset sufficient to save/load the sheets that
VisiPyCalc generates.

Reference: https://www.bricklin.com/history/vcmanual.htm
"""

from __future__ import annotations

import re
from typing import TextIO

from visipycalc.cell import CellFormat
from visipycalc.engine import Spreadsheet


# ---------------------------------------------------------------------------
# Reader
# ---------------------------------------------------------------------------


def load_vc(source: str | TextIO) -> Spreadsheet:
    """Load a VisiCalc .VC file and return a ``Spreadsheet``.

    *source* can be a filename string or any text-mode file object.
    """
    if isinstance(source, str):
        with open(source, encoding="latin-1") as fh:
            lines = fh.readlines()
    else:
        lines = source.readlines()

    sheet = Spreadsheet()

    for raw_line in lines:
        line = raw_line.rstrip("\r\n")
        if not line:
            continue

        # Cell entry:  >REF:content
        m = re.match(r"^>([A-Z]{1,3}[1-9][0-9]*):(.*)", line, re.IGNORECASE)
        if m:
            ref = m.group(1).upper()
            content = m.group(2)
            sheet.set_cell(ref, content)
            continue

        # Column width:  /W<col><width>  e.g. /WA10 or /W10 (window width)
        m = re.match(r"^/W([A-Z]?)(\d+)", line, re.IGNORECASE)
        if m:
            col = m.group(1).upper()
            width = int(m.group(2))
            if col:
                sheet.set_col_width(col, width)
            else:
                sheet.default_col_width = width
            continue

        # Default column width:  /C,<width>
        m = re.match(r"^/C,(\d+)", line)
        if m:
            sheet.default_col_width = int(m.group(1))
            continue

        # Other /commands are stored but not interpreted in this version.

    return sheet


# ---------------------------------------------------------------------------
# Writer
# ---------------------------------------------------------------------------


def save_vc(sheet: Spreadsheet, dest: str | TextIO) -> None:
    """Save a ``Spreadsheet`` to a VisiCalc .VC file.

    *dest* can be a filename string or any text-mode file object.
    """
    if isinstance(dest, str):
        with open(dest, "w", encoding="latin-1") as fh:
            _write_vc(sheet, fh)
    else:
        _write_vc(sheet, dest)


def _write_vc(sheet: Spreadsheet, fh: TextIO) -> None:
    # Global settings
    fh.write(f"/C,{sheet.default_col_width}\n")
    for col, width in sorted(sheet._col_widths.items()):
        fh.write(f"/W{col}{width}\n")

    # Cell data in row-major order
    for ref in sheet.all_non_empty_refs():
        c = sheet.cell(ref)
        fh.write(f">{ref}:{c.formula}\n")
