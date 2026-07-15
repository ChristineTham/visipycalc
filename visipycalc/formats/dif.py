"""Reader and writer for the DIF (Data Interchange Format) file format.

DIF was invented by Software Arts (the creators of VisiCalc) in 1981.
It is a simple text format that stores a 2-D table of values along with
header metadata.

DIF file structure
-------------------
A DIF file has a *header* section followed by a *data* section.

Header tags (each tag occupies three lines):
    <TAG>          — tag name (e.g. TABLE, VECTORS, TUPLES)
    <num>,<num>    — two numeric parameters
    "<string>"     — quoted string parameter

Data section:
    DATA
    0,0
    ""
    Then alternating type/value pairs:
      -1,0 / BOT  — begin-of-tuple (start of new row)
       0,<n>      — numeric value n
       1,0 / "<s>"— string value s
      -1,0 / EOD  — end of data

Reference: https://en.wikipedia.org/wiki/Data_Interchange_Format
"""

from __future__ import annotations

from typing import TextIO

from visipycalc.cell import CellType
from visipycalc.engine import Spreadsheet
from visipycalc.formula import col_to_index, index_to_col, parse_ref


# ---------------------------------------------------------------------------
# Reader
# ---------------------------------------------------------------------------


def load_dif(source: str | TextIO) -> Spreadsheet:
    """Load a DIF file and return a ``Spreadsheet``."""
    if isinstance(source, str):
        with open(source, encoding="latin-1") as fh:
            raw = fh.read()
    else:
        raw = source.read()

    lines = [line.rstrip("\r\n") for line in raw.splitlines()]
    sheet = Spreadsheet()

    # --- parse header section ---
    i = 0
    n_vectors = 0  # columns
    n_tuples = 0   # rows

    while i < len(lines):
        tag = lines[i].strip().upper()
        if tag == "DATA":
            i += 3  # skip the 0,0 and "" lines
            break
        # Each header block is three lines: TAG / n,n / "string"
        if tag in ("TABLE", "VECTORS", "TUPLES", "LABEL", "COMMENT",
                   "SIZE", "PERIODICITY", "MAJORSTART", "UNITS"):
            try:
                num_line = lines[i + 1]
                n1, n2 = (int(x) for x in num_line.split(",", 1))
                if tag == "VECTORS":
                    n_vectors = n1
                elif tag == "TUPLES":
                    n_tuples = n1
                i += 3
            except (IndexError, ValueError):
                i += 1
        else:
            i += 1

    # --- parse data section ---
    row = 0
    col = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue

        # Type indicator line: "type,value"
        parts = line.split(",", 1)
        if len(parts) != 2:
            i += 1
            continue

        try:
            vtype = int(parts[0])
        except ValueError:
            i += 1
            continue

        vval = parts[1].strip()
        # Read the second line (string label or BOT/EOD/NA/ERROR/TRUE/FALSE)
        str_line = lines[i + 1].strip() if i + 1 < len(lines) else ""
        i += 2  # consume both lines

        if vtype == -1:
            # Control value
            ctrl = str_line.strip().upper()
            if ctrl == "BOT":
                # Begin of tuple — next row
                if col != 0:
                    row += 1
                col = 0
            elif ctrl == "EOD":
                break
            # else: NA, ERROR, TRUE, FALSE — skip for now
        elif vtype == 0:
            # Numeric value
            try:
                num_val = float(vval)
                ref = f"{index_to_col(col)}{row + 1}"
                sheet.set_cell(ref, str(num_val) if num_val != int(num_val) else str(int(num_val)))
            except ValueError:
                pass
            col += 1
        elif vtype == 1:
            # String value
            s = str_line.strip('"')
            ref = f"{index_to_col(col)}{row + 1}"
            if s:
                sheet.set_cell(ref, f'"{s}')
            col += 1

    return sheet


# ---------------------------------------------------------------------------
# Writer
# ---------------------------------------------------------------------------


def save_dif(sheet: Spreadsheet, dest: str | TextIO) -> None:
    """Save a ``Spreadsheet`` to a DIF file."""
    if isinstance(dest, str):
        with open(dest, "w", encoding="latin-1", newline="\r\n") as fh:
            _write_dif(sheet, fh)
    else:
        _write_dif(sheet, dest)


def _write_dif(sheet: Spreadsheet, fh: TextIO) -> None:
    max_row = sheet.max_row
    max_col_idx = sheet.max_col

    def write_header(tag: str, n1: int, n2: int, s: str = "") -> None:
        fh.write(f"{tag}\n{n1},{n2}\n\"{s}\"\n")

    write_header("TABLE", 0, 1, "")
    write_header("VECTORS", max_col_idx + 1, 0, "")
    write_header("TUPLES", max_row, 0, "")
    write_header("DATA", 0, 0, "")

    for r in range(1, max_row + 1):
        # Begin of tuple
        fh.write("-1,0\nBOT\n")
        for c_idx in range(max_col_idx + 1):
            col_letters = index_to_col(c_idx)
            ref = f"{col_letters}{r}"
            cell = sheet._cells.get(ref)
            if cell is None or cell.is_empty:
                fh.write("0,0\nV\n")
                continue
            if cell.cell_type == CellType.LABEL:
                label = str(cell.value or "")
                fh.write(f'1,0\n"{label}"\n')
            else:
                val = cell.value if cell.value is not None else 0
                try:
                    fval = float(val)  # type: ignore[arg-type]
                    if fval == int(fval):
                        fh.write(f"0,{int(fval)}\nV\n")
                    else:
                        fh.write(f"0,{fval}\nV\n")
                except (ValueError, TypeError):
                    fh.write(f'1,0\n"{val}"\n')

    fh.write("-1,0\nEOD\n")
