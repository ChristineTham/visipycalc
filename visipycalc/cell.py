"""Cell data model for VisiPyCalc."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Union


class CellType(str, Enum):
    """Type of value stored in a cell."""

    EMPTY = "empty"
    NUMBER = "number"
    LABEL = "label"
    FORMULA = "formula"


class CellFormat(str, Enum):
    """Display format for numeric cells (mirrors VisiCalc /F commands)."""

    DEFAULT = "D"       # Default
    FIXED = "F"         # Fixed decimal
    INTEGER = "I"       # Integer (no decimals)
    LEFT = "L"          # Left-justified (label format)
    RIGHT = "R"         # Right-justified
    GRAPH = "G"         # Graph/bar
    SCIENTIFIC = "$"    # Scientific / currency-like


@dataclass
class Cell:
    """Represents a single spreadsheet cell.

    Attributes:
        formula: The raw formula or value string entered by the user.
        value: The computed numeric or string value.
        cell_type: Whether the cell holds a number, label, formula, or is empty.
        fmt: Display format code.
        decimals: Number of decimal places for FIXED format.
        col_width: Column width override (None = use sheet default).
        error: Error message if formula evaluation failed.
    """

    formula: str = ""
    value: Union[float, str, None] = None
    cell_type: CellType = CellType.EMPTY
    fmt: CellFormat = CellFormat.DEFAULT
    decimals: int = 2
    col_width: int | None = None
    error: str | None = None

    # Internal: set of cell references this cell depends on (e.g. {"A1", "B3"})
    depends_on: set[str] = field(default_factory=set, repr=False)

    @property
    def is_empty(self) -> bool:
        return self.cell_type == CellType.EMPTY

    @property
    def display_value(self) -> str:
        """Return the formatted string suitable for display in the grid."""
        if self.error:
            return f"ERR:{self.error}"
        if self.cell_type == CellType.EMPTY:
            return ""
        if self.cell_type == CellType.LABEL:
            return str(self.value) if self.value is not None else ""
        if self.value is None:
            return ""
        v = float(self.value)  # type: ignore[arg-type]
        if self.fmt == CellFormat.INTEGER:
            return str(int(v))
        if self.fmt == CellFormat.FIXED:
            return f"{v:.{self.decimals}f}"
        if self.fmt == CellFormat.SCIENTIFIC:
            return f"{v:.{self.decimals}e}"
        # DEFAULT / RIGHT — use sensible numeric formatting
        if v == int(v) and abs(v) < 1e12:
            return str(int(v))
        return f"{v:.{self.decimals}f}"

    def to_dict(self) -> dict:
        """Serialise cell to a JSON-friendly dict."""
        return {
            "formula": self.formula,
            "value": self.value,
            "cell_type": self.cell_type.value,
            "fmt": self.fmt.value,
            "decimals": self.decimals,
            "col_width": self.col_width,
            "error": self.error,
            "display_value": self.display_value,
        }
