"""VisiCalc-compatible formula parser and evaluator.

VisiCalc formula syntax:
  - Numeric literal:        123  or  3.14
  - Label (string):         "Hello"  or  'Hello'  (preceded by a quote in VC: '"Hello')
  - Arithmetic expression:  +A1+B1*2   (leading '+' or '-' signals a formula)
  - Built-in functions:     @SUM(A1:A10), @IF(A1>0,A1,-A1)
  - Cell reference:         A1, B3, AA12
  - Range:                  A1:B5  (used as argument to @functions)

Supported @functions:
  @SUM, @AVG / @AVERAGE, @COUNT, @MIN, @MAX,
  @IF, @ABS, @INT, @SQRT, @LN, @LOG, @EXP,
  @MOD, @ROUND, @AND, @OR, @NOT,
  @ISERROR, @ISNA, @NA

Cell references in formulas are resolved via a callback supplied by the engine.
"""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    pass

# ---------------------------------------------------------------------------
# Public type alias
# ---------------------------------------------------------------------------
# A resolver takes a cell reference string (e.g. "A1") and returns its value.
CellResolver = Callable[[str], float | str | None]

# ---------------------------------------------------------------------------
# Regular expressions
# ---------------------------------------------------------------------------
# Matches a cell reference: one or more letters followed by one or more digits.
_CELL_RE = re.compile(r"\b([A-Z]{1,3})([1-9][0-9]*)\b")

# Matches a range: CellRef:CellRef
_RANGE_RE = re.compile(r"([A-Z]{1,3}[1-9][0-9]*):([A-Z]{1,3}[1-9][0-9]*)")

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def col_to_index(col: str) -> int:
    """Convert column letter(s) to a 0-based integer index.

    Examples::

        col_to_index("A") == 0
        col_to_index("Z") == 25
        col_to_index("AA") == 26
    """
    result = 0
    for ch in col.upper():
        result = result * 26 + (ord(ch) - ord("A") + 1)
    return result - 1


def index_to_col(n: int) -> str:
    """Convert a 0-based integer index to column letter(s).

    Examples::

        index_to_col(0) == "A"
        index_to_col(25) == "Z"
        index_to_col(26) == "AA"
    """
    result = ""
    n += 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(ord("A") + rem) + result
    return result


def parse_ref(ref: str) -> tuple[str, int]:
    """Parse a cell reference string into (col_letters, row_int).

    Raises ``ValueError`` if *ref* is not a valid cell reference.
    """
    m = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)", ref.strip().upper())
    if not m:
        raise ValueError(f"Invalid cell reference: {ref!r}")
    return m.group(1), int(m.group(2))


def cell_ref(col: int, row: int) -> str:
    """Return the cell reference string for a 0-based (col, row) pair."""
    return f"{index_to_col(col)}{row + 1}"


def expand_range(start: str, end: str) -> list[str]:
    """Return all cell references in the rectangular range *start*:*end*.

    Ranges span column-first order so ``A1:B3`` yields::

        ["A1", "A2", "A3", "B1", "B2", "B3"]
    """
    sc, sr = parse_ref(start)
    ec, er = parse_ref(end)
    sc_i = col_to_index(sc)
    ec_i = col_to_index(ec)
    if sc_i > ec_i:
        sc_i, ec_i = ec_i, sc_i
    if sr > er:
        sr, er = er, sr
    refs = []
    for c in range(sc_i, ec_i + 1):
        for r in range(sr, er + 1):
            refs.append(cell_ref(c, r - 1))
    return refs


# ---------------------------------------------------------------------------
# Safe math namespace exposed to eval
# ---------------------------------------------------------------------------

_MATH_NS: dict = {
    "__builtins__": {},
    "abs": abs,
    "int": int,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "len": len,
    "bool": bool,
    "float": float,
    # math
    "sqrt": math.sqrt,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "floor": math.floor,
    "ceil": math.ceil,
    "pi": math.pi,
    "e": math.e,
    "nan": float("nan"),
    "inf": float("inf"),
    # modulo helper
    "_mod": lambda a, b: a % b,
}


# ---------------------------------------------------------------------------
# Formula class
# ---------------------------------------------------------------------------


class FormulaError(Exception):
    """Raised when a formula cannot be parsed or evaluated."""


class Formula:
    """Represents a parsed VisiCalc-style formula.

    Parameters
    ----------
    raw:
        The raw formula string as entered by the user (e.g. ``"+A1+@SUM(B1:B5)"``).
    """

    def __init__(self, raw: str) -> None:
        self.raw = raw.strip()
        self._python_expr, self._dependencies = self._translate(self.raw)

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    @property
    def dependencies(self) -> set[str]:
        """Set of cell reference strings that this formula depends on."""
        return set(self._dependencies)

    def evaluate(self, resolver: CellResolver) -> float | str | None:
        """Evaluate the formula, resolving cell references via *resolver*.

        Returns
        -------
        float | str | None
            The computed value.

        Raises
        ------
        FormulaError
            If evaluation fails.
        """
        # Build local namespace with resolved cell values
        ns = dict(_MATH_NS)
        for ref in self._dependencies:
            safe_name = "_cell_" + ref  # e.g. _cell_A1
            val = resolver(ref)
            if val is None:
                val = 0.0
            ns[safe_name] = float(val) if isinstance(val, (int, float)) else val

        try:
            result = eval(self._python_expr, ns)  # noqa: S307  # pylint: disable=eval-used
        except ZeroDivisionError as exc:
            raise FormulaError("DIV/0") from exc
        except Exception as exc:
            raise FormulaError(str(exc)) from exc

        if isinstance(result, bool):
            return 1.0 if result else 0.0
        if isinstance(result, int):
            return float(result)
        return result

    # ------------------------------------------------------------------
    # Translation helpers
    # ------------------------------------------------------------------

    def _translate(self, raw: str) -> tuple[str, set[str]]:
        """Translate a VisiCalc formula string to a Python expression.

        Returns the Python expression string and the set of cell references
        found in the formula.
        """
        s = raw.strip()
        deps: set[str] = set()

        # Labels / strings — start with '"' in VisiCalc (after leading quote)
        if s.startswith('"') or s.startswith("'"):
            # It's a string literal — not really a formula but handled here
            return repr(s.lstrip("\"'")), deps

        # Strip a leading '+' (VisiCalc formula marker)
        if s.startswith("+"):
            s = s[1:]

        # Expand @functions first
        s = self._expand_at_functions(s, deps)

        # Replace cell references with safe Python variable names
        def replace_ref(m: re.Match) -> str:
            ref = m.group(0).upper()
            deps.add(ref)
            return "_cell_" + ref

        s = _CELL_RE.sub(replace_ref, s)

        return s, deps

    @staticmethod
    def _expand_at_functions(expr: str, deps: set[str]) -> str:
        """Recursively expand VisiCalc @FUNCTION(...) calls to Python equivalents."""
        # We use a simple loop to handle nested @functions
        max_passes = 20
        for _ in range(max_passes):
            new_expr = Formula._single_pass_expand(expr, deps)
            if new_expr == expr:
                break
            expr = new_expr
        return expr

    @staticmethod
    def _single_pass_expand(expr: str, deps: set[str]) -> str:
        """One pass of @function expansion."""
        # Find the innermost @FUNC(...) — the one with no nested @ inside its parens
        pattern = re.compile(r"@([A-Z]+)\(([^()]*)\)", re.IGNORECASE)

        def expand(m: re.Match) -> str:
            func = m.group(1).upper()
            args_str = m.group(2)
            return Formula._translate_func(func, args_str, deps)

        return pattern.sub(expand, expr)

    @staticmethod
    def _translate_func(func: str, args_str: str, deps: set[str]) -> str:  # noqa: C901
        """Map a single @FUNCTION to its Python equivalent."""
        # Split arguments at top-level commas (not inside parens)
        args = _split_args(args_str)

        def resolve_arg(a: str) -> str:
            """Resolve a single argument, expanding ranges and cell refs."""
            a = a.strip()
            # Range like A1:B3 → list of values
            rm = _RANGE_RE.fullmatch(a)
            if rm:
                cells = expand_range(rm.group(1), rm.group(2))
                deps.update(cells)
                return "[" + ", ".join("_cell_" + c for c in cells) + "]"
            # Single cell reference
            cm = re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]*", a.upper())
            if cm:
                deps.add(a.upper())
                return "_cell_" + a.upper()
            return a

        # ---- mapping ----
        if func in ("SUM",):
            resolved = resolve_arg(args[0]) if args else "[]"
            return f"sum({resolved})"

        if func in ("AVG", "AVERAGE"):
            resolved = resolve_arg(args[0]) if args else "[]"
            return f"(sum({resolved})/len({resolved}) if len({resolved}) else 0)"

        if func == "COUNT":
            resolved = resolve_arg(args[0]) if args else "[]"
            return f"sum(1 for _v in {resolved} if _v != 0)"

        if func == "MIN":
            resolved = resolve_arg(args[0]) if args else "[]"
            return f"min({resolved})"

        if func == "MAX":
            resolved = resolve_arg(args[0]) if args else "[]"
            return f"max({resolved})"

        if func == "IF":
            cond = resolve_arg(args[0]) if len(args) > 0 else "0"
            true_val = resolve_arg(args[1]) if len(args) > 1 else "0"
            false_val = resolve_arg(args[2]) if len(args) > 2 else "0"
            return f"(({true_val}) if ({cond}) else ({false_val}))"

        if func == "ABS":
            return f"abs({resolve_arg(args[0])})"

        if func == "INT":
            return f"int({resolve_arg(args[0])})"

        if func == "SQRT":
            return f"sqrt({resolve_arg(args[0])})"

        if func in ("LN", "LOG"):
            if len(args) == 2:
                return f"log({resolve_arg(args[0])}, {resolve_arg(args[1])})"
            return f"log({resolve_arg(args[0])})"

        if func == "LOG10":
            return f"log10({resolve_arg(args[0])})"

        if func == "EXP":
            return f"exp({resolve_arg(args[0])})"

        if func == "MOD":
            a = resolve_arg(args[0]) if len(args) > 0 else "0"
            b = resolve_arg(args[1]) if len(args) > 1 else "1"
            return f"_mod({a}, {b})"

        if func == "ROUND":
            val = resolve_arg(args[0]) if len(args) > 0 else "0"
            dec = resolve_arg(args[1]) if len(args) > 1 else "0"
            return f"round({val}, int({dec}))"

        if func == "AND":
            parts = [f"bool({resolve_arg(a)})" for a in args]
            return "(" + " and ".join(parts) + ")"

        if func == "OR":
            parts = [f"bool({resolve_arg(a)})" for a in args]
            return "(" + " or ".join(parts) + ")"

        if func == "NOT":
            return f"(not bool({resolve_arg(args[0])}))"

        if func in ("ISERROR", "ISNA"):
            # For scaffold purposes these always return false (no error tracking here)
            return "0"

        if func == "NA":
            return "nan"

        if func == "PI":
            return "pi"

        if func in ("TRUE",):
            return "1"

        if func in ("FALSE",):
            return "0"

        # Unknown function — produce a call that will raise NameError at eval time
        resolved_args = ", ".join(resolve_arg(a) for a in args)
        return f"_vc_{func}({resolved_args})"


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------


def _split_args(s: str) -> list[str]:
    """Split *s* on commas that are not inside nested parentheses."""
    args: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in s:
        if ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth -= 1
            current.append(ch)
        elif ch == "," and depth == 0:
            args.append("".join(current))
            current = []
        else:
            current.append(ch)
    if current:
        args.append("".join(current))
    return args


# ---------------------------------------------------------------------------
# Convenience function
# ---------------------------------------------------------------------------


def evaluate_formula(
    raw: str, resolver: CellResolver
) -> tuple[float | str | None, str | None]:
    """Parse and evaluate a formula string.

    Returns ``(value, error_string)``.  On success, ``error_string`` is ``None``.
    """
    try:
        f = Formula(raw)
        return f.evaluate(resolver), None
    except FormulaError as exc:
        return None, str(exc)
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)
