"""Terminal UI for VisiPyCalc."""

from __future__ import annotations

import curses
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from visipycalc.engine import Spreadsheet
from visipycalc.formats.dif import load_dif, save_dif
from visipycalc.formats.excel import load_excel, save_excel
from visipycalc.formats.vc import load_vc, save_vc
from visipycalc.formula import cell_ref, index_to_col


@dataclass
class CommandResult:
    """Outcome of a terminal slash command."""

    message: str = ""
    should_exit: bool = False
    sheet: Spreadsheet | None = None


def run_slash_command(sheet: Spreadsheet, raw: str) -> CommandResult:
    """Execute a VisiCalc-style slash command."""
    command_text = raw.strip()
    if not command_text:
        return CommandResult(message="")
    if command_text.startswith("/"):
        command_text = command_text[1:].strip()
    if not command_text:
        return CommandResult(message="Empty command")

    width_match = re.fullmatch(r"W([A-Z]?)(\d+)", command_text, re.IGNORECASE)
    if width_match:
        col = width_match.group(1).upper()
        width = int(width_match.group(2))
        if col:
            sheet.set_col_width(col, width)
            return CommandResult(message=f"Column {col} width set to {width}")
        sheet.default_col_width = max(1, width)
        return CommandResult(message=f"Default column width set to {width}")

    parts = shlex.split(command_text)
    if not parts:
        return CommandResult(message="Empty command")

    cmd = parts[0].upper()
    args = parts[1:]

    if cmd in {"Q", "QUIT"}:
        return CommandResult(message="Quit", should_exit=True)

    if cmd in {"?", "HELP"}:
        return CommandResult(
            message="Commands: /Q, /S <file>, /L <file>, /W<col><width>, /W<width>"
        )

    if cmd in {"S", "SAVE"}:
        if not args:
            return CommandResult(message="Usage: /S <file>")
        filename = args[0]
        _save_sheet(sheet, filename)
        return CommandResult(message=f"Saved {filename}")

    if cmd in {"L", "LOAD"}:
        if not args:
            return CommandResult(message="Usage: /L <file>")
        filename = args[0]
        new_sheet = _load_sheet(filename)
        return CommandResult(message=f"Loaded {filename}", sheet=new_sheet)

    return CommandResult(message=f"Unknown command: /{cmd}")


def run_terminal(file_path: str | None = None) -> None:
    """Launch the terminal UI."""
    initial_sheet = _load_sheet(file_path) if file_path else Spreadsheet()
    curses.wrapper(_run_ui, initial_sheet)


def _load_sheet(filename: str) -> Spreadsheet:
    suffix = Path(filename).suffix.lower()
    if suffix == ".vc":
        return load_vc(filename)
    if suffix == ".dif":
        return load_dif(filename)
    if suffix == ".xlsx":
        return load_excel(filename)
    raise ValueError("Unsupported file type. Use .vc, .dif, or .xlsx")


def _save_sheet(sheet: Spreadsheet, filename: str) -> None:
    suffix = Path(filename).suffix.lower()
    if suffix == ".vc":
        save_vc(sheet, filename)
        return
    if suffix == ".dif":
        save_dif(sheet, filename)
        return
    if suffix == ".xlsx":
        save_excel(sheet, filename)
        return
    raise ValueError("Unsupported file type. Use .vc, .dif, or .xlsx")


def _draw_grid(
    stdscr: curses.window,
    sheet: Spreadsheet,
    current_col: int,
    current_row: int,
    row_offset: int,
    col_offset: int,
    status: str,
) -> None:
    stdscr.erase()
    height, width = stdscr.getmaxyx()
    grid_top = 2
    visible_rows = max(1, height - grid_top - 1)
    visible_cols = max(1, (width - 6) // 10)

    current_ref = cell_ref(current_col, current_row)
    current_formula = sheet.cell(current_ref).formula
    stdscr.addnstr(0, 0, f"VisiPyCalc Terminal  Cell: {current_ref}", width - 1)
    stdscr.addnstr(1, 0, f"Input: {current_formula}", width - 1)

    stdscr.addstr(grid_top, 0, "     ")
    for c in range(visible_cols):
        col_idx = col_offset + c
        label = index_to_col(col_idx).rjust(9)
        stdscr.addnstr(grid_top, 5 + (c * 10), label, 9)

    for r in range(visible_rows):
        row_idx = row_offset + r
        y = grid_top + 1 + r
        stdscr.addnstr(y, 0, f"{row_idx + 1:>4} ", 5)
        for c in range(visible_cols):
            col_idx = col_offset + c
            ref = cell_ref(col_idx, row_idx)
            text = sheet.cell(ref).display_value
            cell_text = f"{text:>9.9}" if text else " " * 9
            x = 5 + (c * 10)
            attr = curses.A_REVERSE if (col_idx == current_col and row_idx == current_row) else 0
            stdscr.addnstr(y, x, cell_text, 9, attr)

    stdscr.addnstr(height - 1, 0, status, width - 1)
    stdscr.refresh()


def _prompt_line(stdscr: curses.window, prompt: str, initial: str = "") -> str:
    height, width = stdscr.getmaxyx()
    stdscr.move(height - 1, 0)
    stdscr.clrtoeol()
    stdscr.addnstr(height - 1, 0, prompt, width - 1)
    stdscr.addnstr(height - 1, len(prompt), initial, max(0, width - len(prompt) - 1))
    stdscr.refresh()
    curses.echo()
    curses.curs_set(1)
    stdscr.move(height - 1, min(width - 1, len(prompt) + len(initial)))
    data = stdscr.getstr(height - 1, len(prompt), max(1, width - len(prompt) - 1))
    curses.noecho()
    curses.curs_set(0)
    return data.decode("utf-8", errors="replace").strip()


def _run_ui(stdscr: curses.window, sheet: Spreadsheet) -> None:
    curses.curs_set(0)
    stdscr.keypad(True)

    current_col = 0
    current_row = 0
    row_offset = 0
    col_offset = 0
    status = "Arrows move, Enter edits, / for commands, q quits."

    while True:
        _draw_grid(stdscr, sheet, current_col, current_row, row_offset, col_offset, status)
        key = stdscr.getch()

        if key in (ord("q"), ord("Q")):
            break
        if key == curses.KEY_UP:
            current_row = max(0, current_row - 1)
        elif key == curses.KEY_DOWN:
            current_row += 1
        elif key == curses.KEY_LEFT:
            current_col = max(0, current_col - 1)
        elif key == curses.KEY_RIGHT:
            current_col += 1
        elif key in (curses.KEY_ENTER, 10, 13, ord("e"), ord("E"), curses.KEY_F2):
            ref = cell_ref(current_col, current_row)
            existing = sheet.cell(ref).formula
            entry = _prompt_line(stdscr, f"{ref}: ", existing)
            sheet.set_cell(ref, entry)
            status = f"Set {ref}"
        elif key == ord("/"):
            command = _prompt_line(stdscr, "/", "")
            try:
                result = run_slash_command(sheet, f"/{command}")
                if result.sheet is not None:
                    sheet = result.sheet
                status = result.message
                if result.should_exit:
                    break
            except Exception as exc:  # noqa: BLE001
                status = f"Error: {exc}"
        else:
            status = "Arrows move, Enter edits, / for commands, q quits."

        height, width = stdscr.getmaxyx()
        visible_rows = max(1, height - 4)
        visible_cols = max(1, (width - 6) // 10)

        if current_row < row_offset:
            row_offset = current_row
        elif current_row >= row_offset + visible_rows:
            row_offset = current_row - visible_rows + 1

        if current_col < col_offset:
            col_offset = current_col
        elif current_col >= col_offset + visible_cols:
            col_offset = current_col - visible_cols + 1
