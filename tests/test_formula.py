"""Tests for the formula parser and evaluator."""

import math
import pytest

from visipycalc.formula import (
    Formula,
    FormulaError,
    col_to_index,
    index_to_col,
    parse_ref,
    cell_ref,
    expand_range,
    evaluate_formula,
)


# ─── Utility function tests ───────────────────────────────────────────────────


def test_col_to_index_single():
    assert col_to_index("A") == 0
    assert col_to_index("B") == 1
    assert col_to_index("Z") == 25


def test_col_to_index_double():
    assert col_to_index("AA") == 26
    assert col_to_index("AB") == 27
    assert col_to_index("AZ") == 51
    assert col_to_index("BA") == 52


def test_index_to_col_roundtrip():
    for n in range(100):
        assert col_to_index(index_to_col(n)) == n


def test_parse_ref_valid():
    col, row = parse_ref("A1")
    assert col == "A" and row == 1
    col, row = parse_ref("B12")
    assert col == "B" and row == 12
    col, row = parse_ref("AA100")
    assert col == "AA" and row == 100


def test_parse_ref_invalid():
    with pytest.raises(ValueError):
        parse_ref("1A")
    with pytest.raises(ValueError):
        parse_ref("")
    with pytest.raises(ValueError):
        parse_ref("A0")  # row must be ≥ 1


def test_cell_ref():
    assert cell_ref(0, 0) == "A1"
    assert cell_ref(1, 0) == "B1"
    assert cell_ref(0, 9) == "A10"


def test_expand_range_simple():
    refs = expand_range("A1", "A3")
    assert refs == ["A1", "A2", "A3"]


def test_expand_range_multi_col():
    refs = expand_range("A1", "B2")
    assert set(refs) == {"A1", "A2", "B1", "B2"}
    assert len(refs) == 4


def test_expand_range_reversed():
    # end before start — should still work
    refs = expand_range("B2", "A1")
    assert set(refs) == {"A1", "A2", "B1", "B2"}


# ─── Formula evaluation tests ─────────────────────────────────────────────────


def _no_cells(_ref):
    return 0.0


def resolver_from_dict(d: dict):
    def r(ref: str):
        return d.get(ref.upper(), 0.0)
    return r


def test_numeric_literal():
    f = Formula("42")
    assert f.evaluate(_no_cells) == 42.0


def test_negative_literal():
    f = Formula("-7")
    assert f.evaluate(_no_cells) == -7.0


def test_arithmetic():
    f = Formula("+3+4")
    assert f.evaluate(_no_cells) == 7.0


def test_multiplication():
    f = Formula("+2*3")
    assert f.evaluate(_no_cells) == 6.0


def test_division():
    f = Formula("+10/4")
    assert f.evaluate(_no_cells) == 2.5


def test_division_by_zero():
    f = Formula("+1/0")
    with pytest.raises(FormulaError):
        f.evaluate(_no_cells)


def test_cell_reference():
    f = Formula("+A1+B1")
    assert f.dependencies == {"A1", "B1"}
    assert f.evaluate(resolver_from_dict({"A1": 3.0, "B1": 7.0})) == 10.0


def test_cell_reference_default_zero():
    f = Formula("+A1")
    # empty cells default to 0
    assert f.evaluate(_no_cells) == 0.0


def test_sum_function():
    vals = {"A1": 1.0, "A2": 2.0, "A3": 3.0}
    f = Formula("@SUM(A1:A3)")
    assert f.evaluate(resolver_from_dict(vals)) == 6.0


def test_avg_function():
    vals = {"A1": 2.0, "A2": 4.0}
    f = Formula("@AVG(A1:A2)")
    assert f.evaluate(resolver_from_dict(vals)) == 3.0


def test_min_function():
    vals = {"A1": 5.0, "A2": 3.0, "A3": 8.0}
    f = Formula("@MIN(A1:A3)")
    assert f.evaluate(resolver_from_dict(vals)) == 3.0


def test_max_function():
    vals = {"A1": 5.0, "A2": 3.0, "A3": 8.0}
    f = Formula("@MAX(A1:A3)")
    assert f.evaluate(resolver_from_dict(vals)) == 8.0


def test_if_true():
    vals = {"A1": 5.0}
    f = Formula("@IF(A1>3,1,-1)")
    assert f.evaluate(resolver_from_dict(vals)) == 1.0


def test_if_false():
    vals = {"A1": 1.0}
    f = Formula("@IF(A1>3,1,-1)")
    assert f.evaluate(resolver_from_dict(vals)) == -1.0


def test_abs_function():
    f = Formula("@ABS(-5)")
    assert f.evaluate(_no_cells) == 5.0


def test_int_function():
    f = Formula("@INT(3.9)")
    assert f.evaluate(_no_cells) == 3


def test_sqrt_function():
    f = Formula("@SQRT(9)")
    assert f.evaluate(_no_cells) == pytest.approx(3.0)


def test_round_function():
    f = Formula("@ROUND(3.456,2)")
    assert f.evaluate(_no_cells) == pytest.approx(3.46)


def test_mod_function():
    f = Formula("@MOD(10,3)")
    assert f.evaluate(_no_cells) == pytest.approx(1.0)


def test_na_function():
    f = Formula("@NA()")
    result = f.evaluate(_no_cells)
    assert math.isnan(result)


def test_and_true():
    f = Formula("@AND(1,1)")
    assert f.evaluate(_no_cells) == 1.0


def test_and_false():
    f = Formula("@AND(1,0)")
    assert f.evaluate(_no_cells) == 0.0


def test_or_true():
    f = Formula("@OR(0,1)")
    assert f.evaluate(_no_cells) == 1.0


def test_not_function():
    f = Formula("@NOT(0)")
    assert f.evaluate(_no_cells) == 1.0


def test_dependencies_tracked():
    f = Formula("+A1+@SUM(B1:B3)*C5")
    assert "A1" in f.dependencies
    assert "B1" in f.dependencies
    assert "B2" in f.dependencies
    assert "B3" in f.dependencies
    assert "C5" in f.dependencies


def test_evaluate_formula_convenience():
    val, err = evaluate_formula("+2+3", _no_cells)
    assert val == 5.0
    assert err is None


def test_evaluate_formula_error():
    val, err = evaluate_formula("+1/0", _no_cells)
    assert val is None
    assert err is not None
