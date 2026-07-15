"""Tests for terminal CLI command behavior."""

from visipycalc.cli import run_slash_command
from visipycalc.engine import Spreadsheet


def test_quit_command_sets_exit_flag():
    sheet = Spreadsheet()
    result = run_slash_command(sheet, "/Q")
    assert result.should_exit is True


def test_column_width_command_updates_column_width():
    sheet = Spreadsheet()
    result = run_slash_command(sheet, "/WA15")
    assert "Column A width set to 15" in result.message
    assert sheet.get_col_width("A") == 15


def test_default_width_command_updates_default_width():
    sheet = Spreadsheet()
    result = run_slash_command(sheet, "/W12")
    assert "Default column width set to 12" in result.message
    assert sheet.default_col_width == 12


def test_save_and_load_commands_round_trip_vc(tmp_path):
    sheet = Spreadsheet()
    sheet.set_cell("A1", "42")
    file_path = tmp_path / "sheet.vc"

    save_result = run_slash_command(sheet, f"/S {file_path}")
    assert save_result.message == f"Saved {file_path}"

    loaded_result = run_slash_command(sheet, f"/L {file_path}")
    assert loaded_result.sheet is not None
    assert loaded_result.sheet.get_value("A1") == 42.0


def test_unknown_command_returns_message():
    sheet = Spreadsheet()
    result = run_slash_command(sheet, "/XYZ")
    assert result.message == "Unknown command: /XYZ"
