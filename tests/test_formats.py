"""Tests for file format I/O (VC, DIF, Excel)."""

import io
import pytest

from visipycalc.engine import Spreadsheet
from visipycalc.cell import CellType
from visipycalc.formats.vc import load_vc, save_vc
from visipycalc.formats.dif import load_dif, save_dif


# ─── Helpers ──────────────────────────────────────────────────────────────────


def make_sample_sheet() -> Spreadsheet:
    """Build a small test spreadsheet."""
    s = Spreadsheet(name="Test")
    s.set_cell("A1", '"Month')
    s.set_cell("B1", '"Revenue')
    s.set_cell("A2", '"Jan')
    s.set_cell("B2", "1000")
    s.set_cell("A3", '"Feb')
    s.set_cell("B3", "1500")
    s.set_cell("B4", "@SUM(B2:B3)")
    return s


# ─── VC format ────────────────────────────────────────────────────────────────


def test_vc_save_and_load_numbers():
    s = Spreadsheet()
    s.set_cell("A1", "42")
    s.set_cell("B1", "99")

    buf = io.StringIO()
    save_vc(s, buf)
    buf.seek(0)

    loaded = load_vc(buf)
    assert loaded.get_value("A1") == 42.0
    assert loaded.get_value("B1") == 99.0


def test_vc_save_and_load_label():
    s = Spreadsheet()
    s.set_cell("A1", '"Hello')

    buf = io.StringIO()
    save_vc(s, buf)
    buf.seek(0)

    loaded = load_vc(buf)
    c = loaded.cell("A1")
    assert c.cell_type == CellType.LABEL
    assert "Hello" in (c.value or "")


def test_vc_save_and_load_formula():
    s = Spreadsheet()
    s.set_cell("A1", "3")
    s.set_cell("B1", "7")
    s.set_cell("C1", "+A1+B1")

    buf = io.StringIO()
    save_vc(s, buf)
    buf.seek(0)

    loaded = load_vc(buf)
    assert loaded.get_value("C1") == 10.0


def test_vc_col_width_roundtrip():
    s = Spreadsheet()
    s.set_col_width("A", 15)
    s.set_cell("A1", "1")

    buf = io.StringIO()
    save_vc(s, buf)
    vc_text = buf.getvalue()

    assert "/WA15" in vc_text

    buf.seek(0)
    loaded = load_vc(buf)
    assert loaded.get_col_width("A") == 15


def test_vc_roundtrip_full():
    original = make_sample_sheet()
    buf = io.StringIO()
    save_vc(original, buf)
    buf.seek(0)
    loaded = load_vc(buf)
    # Check numeric cell preserved
    assert loaded.get_value("B2") == 1000.0
    assert loaded.get_value("B3") == 1500.0
    # Check formula was re-evaluated
    assert loaded.get_value("B4") == 2500.0


# ─── DIF format ───────────────────────────────────────────────────────────────


def test_dif_save_numeric():
    s = Spreadsheet()
    s.set_cell("A1", "10")
    s.set_cell("B1", "20")

    buf = io.StringIO()
    save_dif(s, buf)
    content = buf.getvalue()

    assert "TABLE" in content
    assert "10" in content
    assert "20" in content


def test_dif_roundtrip_numbers():
    s = Spreadsheet()
    s.set_cell("A1", "100")
    s.set_cell("B1", "200")
    s.set_cell("A2", "300")

    buf = io.StringIO()
    save_dif(s, buf)
    buf.seek(0)

    loaded = load_dif(buf)
    assert loaded.get_value("A1") == 100.0
    assert loaded.get_value("B1") == 200.0
    assert loaded.get_value("A2") == 300.0


def test_dif_roundtrip_labels():
    s = Spreadsheet()
    s.set_cell("A1", '"Month')
    s.set_cell("B1", '"Value')

    buf = io.StringIO()
    save_dif(s, buf)
    buf.seek(0)

    loaded = load_dif(buf)
    assert loaded.cell("A1").cell_type == CellType.LABEL
    assert loaded.cell("B1").cell_type == CellType.LABEL


def test_dif_vectors_and_tuples():
    s = Spreadsheet()
    s.set_cell("A1", "1")
    s.set_cell("B1", "2")
    s.set_cell("A2", "3")
    s.set_cell("B2", "4")

    buf = io.StringIO()
    save_dif(s, buf)
    content = buf.getvalue()

    # 2 vectors (columns), 2 tuples (rows)
    assert "VECTORS\n2,0" in content
    assert "TUPLES\n2,0" in content


# ─── Excel format (optional — skip if openpyxl not available) ─────────────────

try:
    import openpyxl
    HAS_OPENPYXL = True
except ImportError:
    HAS_OPENPYXL = False

pytestmark_excel = pytest.mark.skipif(not HAS_OPENPYXL, reason="openpyxl not installed")


@pytestmark_excel
def test_excel_roundtrip(tmp_path):
    from visipycalc.formats.excel import load_excel, save_excel

    s = Spreadsheet(name="XLTest")
    s.set_cell("A1", "1")
    s.set_cell("B1", "2")
    s.set_cell("A2", '"Label')

    out = tmp_path / "test.xlsx"
    save_excel(s, out)

    loaded = load_excel(out)
    assert loaded.get_value("A1") == 1.0
    assert loaded.get_value("B1") == 2.0
    assert loaded.cell("A2").cell_type == CellType.LABEL
