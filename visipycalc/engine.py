"""Spreadsheet engine for VisiPyCalc.

The ``Spreadsheet`` class holds a grid of ``Cell`` objects, manages formula
evaluation (including dependency ordering and circular-reference detection),
and exposes helper methods used by the file-format I/O modules and API layer.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from visipycalc.cell import Cell, CellFormat, CellType
from visipycalc.formula import Formula, FormulaError, evaluate_formula, parse_ref, cell_ref


class CircularReferenceError(Exception):
    """Raised when a circular dependency is detected among formulas."""


class Spreadsheet:
    """In-memory spreadsheet.

    Cells are stored in a dict keyed by their uppercase reference string
    (e.g. ``"A1"``).  Row and column counts grow automatically as cells are
    written.

    Parameters
    ----------
    name:
        Display name for the sheet (default ``"Sheet1"``).
    default_col_width:
        Default column width for display (default ``9``).
    """

    def __init__(self, name: str = "Sheet1", default_col_width: int = 9) -> None:
        self.name = name
        self.default_col_width = default_col_width
        self._cells: dict[str, Cell] = {}
        # Per-column width overrides: col_letter -> width
        self._col_widths: dict[str, int] = {}
        # Per-column format overrides
        self._col_formats: dict[str, CellFormat] = {}
        self._rows: int = 0
        self._cols: int = 0

    # ------------------------------------------------------------------
    # Cell access
    # ------------------------------------------------------------------

    def cell(self, ref: str) -> Cell:
        """Return the ``Cell`` at *ref*, creating an empty one if absent."""
        key = ref.strip().upper()
        if key not in self._cells:
            self._cells[key] = Cell()
        return self._cells[key]

    def get_value(self, ref: str) -> float | str | None:
        """Return the computed value of the cell at *ref* (0 if empty)."""
        key = ref.strip().upper()
        c = self._cells.get(key)
        if c is None or c.is_empty:
            return 0.0
        return c.value

    def set_cell(self, ref: str, content: str) -> None:
        """Set the content of a cell and trigger recalculation.

        *content* is interpreted as:
        - A formula if it starts with ``+``, ``-``, ``@``, ``(``.
        - A label if it starts with ``"`` or ``'`` (VisiCalc label prefix).
        - A numeric literal otherwise.
        """
        key = ref.strip().upper()
        col_letters, row = parse_ref(key)
        self._update_extents(col_letters, row)

        c = self._cells.setdefault(key, Cell())
        c.formula = content
        c.error = None

        stripped = content.strip()

        if stripped == "" or stripped == "/":
            # Clear the cell
            c.cell_type = CellType.EMPTY
            c.value = None
            c.depends_on = set()
        elif stripped[0] in ("+", "-", "@", "(") or re.match(r"^[A-Z]{1,3}[0-9]", stripped.upper()):
            # Formula
            c.cell_type = CellType.FORMULA
            try:
                f = Formula(stripped)
                c.depends_on = f.dependencies
            except Exception:  # noqa: BLE001
                c.depends_on = set()
        elif stripped[0] in ('"', "'"):
            # Label — strip leading quote(s)
            c.cell_type = CellType.LABEL
            c.value = stripped.lstrip("\"'")
            c.depends_on = set()
        else:
            # Try to parse as number
            try:
                c.value = float(stripped)
                c.cell_type = CellType.NUMBER
                c.depends_on = set()
            except ValueError:
                # Treat as a bare label (no leading quote required in our impl)
                c.cell_type = CellType.LABEL
                c.value = stripped
                c.depends_on = set()

        self.recalculate()

    def delete_cell(self, ref: str) -> None:
        """Clear a cell."""
        key = ref.strip().upper()
        if key in self._cells:
            del self._cells[key]
        self.recalculate()

    # ------------------------------------------------------------------
    # Column settings (mirrors VisiCalc /C commands)
    # ------------------------------------------------------------------

    def set_col_width(self, col: str, width: int) -> None:
        """Set the display width for column *col*."""
        self._col_widths[col.upper()] = max(1, width)

    def get_col_width(self, col: str) -> int:
        """Return the display width for column *col*."""
        return self._col_widths.get(col.upper(), self.default_col_width)

    def set_col_format(self, col: str, fmt: CellFormat) -> None:
        """Set a default display format for all cells in column *col*."""
        self._col_formats[col.upper()] = fmt

    # ------------------------------------------------------------------
    # Recalculation
    # ------------------------------------------------------------------

    def recalculate(self) -> None:
        """Recalculate all formula cells in dependency order.

        Uses a topological sort (Kahn's algorithm) to determine evaluation
        order.  Circular references are flagged as errors on the affected cells.
        """
        # Build dependency graph
        formula_cells = {
            ref: c for ref, c in self._cells.items() if c.cell_type == CellType.FORMULA
        }

        # Adjacency: cell -> set of cells that depend on it
        dependents: dict[str, set[str]] = defaultdict(set)
        in_degree: dict[str, int] = {ref: 0 for ref in formula_cells}

        for ref, c in formula_cells.items():
            for dep in c.depends_on:
                if dep in formula_cells:
                    dependents[dep].add(ref)
                    in_degree[ref] += 1

        # Kahn's algorithm
        queue = [ref for ref, deg in in_degree.items() if deg == 0]
        eval_order: list[str] = []
        while queue:
            ref = queue.pop(0)
            eval_order.append(ref)
            for dep_ref in dependents[ref]:
                in_degree[dep_ref] -= 1
                if in_degree[dep_ref] == 0:
                    queue.append(dep_ref)

        # Cells not in eval_order are in a cycle
        cycle_cells = set(formula_cells.keys()) - set(eval_order)
        for ref in cycle_cells:
            self._cells[ref].error = "CIRC"
            self._cells[ref].value = None

        # Evaluate in topological order
        for ref in eval_order:
            c = self._cells[ref]
            try:
                f = Formula(c.formula)
                c.depends_on = f.dependencies
                val = f.evaluate(self.get_value)
                c.value = val
                c.error = None
            except FormulaError as exc:
                c.value = None
                c.error = str(exc)
            except Exception as exc:  # noqa: BLE001
                c.value = None
                c.error = str(exc)

    # ------------------------------------------------------------------
    # Grid metadata
    # ------------------------------------------------------------------

    def _update_extents(self, col_letters: str, row: int) -> None:
        from visipycalc.formula import col_to_index

        col_idx = col_to_index(col_letters)
        if col_idx + 1 > self._cols:
            self._cols = col_idx + 1
        if row > self._rows:
            self._rows = row

    @property
    def max_row(self) -> int:
        """1-based index of the last occupied row."""
        if not self._cells:
            return 0
        rows = []
        for ref in self._cells:
            try:
                _, r = parse_ref(ref)
                rows.append(r)
            except ValueError:
                pass
        return max(rows, default=0)

    @property
    def max_col(self) -> int:
        """0-based index of the last occupied column."""
        from visipycalc.formula import col_to_index

        if not self._cells:
            return 0
        cols = []
        for ref in self._cells:
            try:
                c, _ = parse_ref(ref)
                cols.append(col_to_index(c))
            except ValueError:
                pass
        return max(cols, default=0)

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Serialise the spreadsheet to a JSON-friendly dict."""
        return {
            "name": self.name,
            "default_col_width": self.default_col_width,
            "col_widths": dict(self._col_widths),
            "cells": {ref: c.to_dict() for ref, c in self._cells.items() if not c.is_empty},
        }

    def all_non_empty_refs(self) -> list[str]:
        """Return sorted list of non-empty cell references."""
        return sorted(
            (ref for ref, c in self._cells.items() if not c.is_empty),
            key=lambda r: (parse_ref(r)[1], parse_ref(r)[0]),
        )
