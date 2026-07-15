"""Tests for the Spreadsheet engine."""

import pytest

from visipycalc.cell import CellType
from visipycalc.engine import Spreadsheet


def test_set_and_get_number():
    s = Spreadsheet()
    s.set_cell("A1", "42")
    assert s.get_value("A1") == 42.0


def test_set_label():
    s = Spreadsheet()
    s.set_cell("A1", '"Hello')
    c = s.cell("A1")
    assert c.cell_type == CellType.LABEL
    assert c.value == "Hello"


def test_set_bare_label():
    s = Spreadsheet()
    s.set_cell("A1", "Total")
    c = s.cell("A1")
    assert c.cell_type == CellType.LABEL


def test_formula_simple():
    s = Spreadsheet()
    s.set_cell("A1", "3")
    s.set_cell("B1", "7")
    s.set_cell("C1", "+A1+B1")
    assert s.get_value("C1") == 10.0


def test_formula_chain():
    s = Spreadsheet()
    s.set_cell("A1", "5")
    s.set_cell("A2", "+A1*2")
    s.set_cell("A3", "+A2+1")
    assert s.get_value("A3") == 11.0


def test_formula_recalculates_on_change():
    s = Spreadsheet()
    s.set_cell("A1", "10")
    s.set_cell("B1", "+A1*2")
    assert s.get_value("B1") == 20.0
    s.set_cell("A1", "5")
    assert s.get_value("B1") == 10.0


def test_sum_formula():
    s = Spreadsheet()
    for i, v in enumerate([1, 2, 3, 4, 5], start=1):
        s.set_cell(f"A{i}", str(v))
    s.set_cell("A6", "@SUM(A1:A5)")
    assert s.get_value("A6") == 15.0


def test_empty_cell_returns_zero():
    s = Spreadsheet()
    assert s.get_value("Z99") == 0.0


def test_delete_cell():
    s = Spreadsheet()
    s.set_cell("A1", "99")
    s.delete_cell("A1")
    assert s.get_value("A1") == 0.0


def test_circular_reference_flagged():
    s = Spreadsheet()
    s.set_cell("A1", "+B1")
    s.set_cell("B1", "+A1")
    # Both should have circular reference errors
    assert s.cell("A1").error == "CIRC" or s.cell("B1").error == "CIRC"


def test_col_width():
    s = Spreadsheet()
    s.set_col_width("A", 15)
    assert s.get_col_width("A") == 15
    assert s.get_col_width("B") == s.default_col_width


def test_max_row_and_col():
    s = Spreadsheet()
    s.set_cell("A1", "1")
    s.set_cell("C3", "2")
    assert s.max_row == 3
    assert s.max_col == 2  # 0-based: C is index 2


def test_to_dict_structure():
    s = Spreadsheet(name="MySheet")
    s.set_cell("A1", "1")
    d = s.to_dict()
    assert d["name"] == "MySheet"
    assert "A1" in d["cells"]


def test_display_value_integer():
    s = Spreadsheet()
    s.set_cell("A1", "5")
    assert s.cell("A1").display_value == "5"


def test_display_value_float():
    s = Spreadsheet()
    s.set_cell("A1", "3.14")
    assert "3.14" in s.cell("A1").display_value


def test_all_non_empty_refs_sorted():
    s = Spreadsheet()
    s.set_cell("B2", "1")
    s.set_cell("A1", "2")
    refs = s.all_non_empty_refs()
    assert refs[0] == "A1"
    assert refs[1] == "B2"
