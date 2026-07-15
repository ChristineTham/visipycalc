# VisiPyCalc

**A reimplementation of [VisiCalc](https://en.wikipedia.org/wiki/VisiCalc) in Python with a web interface.**

VisiCalc (1979) was the world's first spreadsheet application and the "killer app" that drove adoption of personal computers. VisiPyCalc preserves the look, feel, and file formats of the original while bringing modern Python power to the engine and a browser-based UI.

---

## Features

| Feature | Details |
|---|---|
| **Spreadsheet engine** | Python-powered cell evaluation with dependency tracking and topological-order recalculation |
| **VisiCalc formulas** | `+A1+B1`, `@SUM`, `@AVG`, `@IF`, `@MIN`, `@MAX`, `@SQRT`, `@ROUND`, `@MOD`, `@ABS`, `@INT`, `@LN`, `@LOG`, `@EXP`, `@AND`, `@OR`, `@NOT`, `@NA`, and more |
| **Cell ranges** | `A1:B10` range expressions supported in all aggregate functions |
| **Circular reference detection** | Cycles are detected via topological sort and flagged with `ERR:CIRC` |
| **.VC format** | Read and write the original VisiCalc native save format |
| **.DIF format** | Read and write Data Interchange Format (DIF), invented by Software Arts (VisiCalc's authors) |
| **Excel (.xlsx)** | Import and export via `openpyxl` |
| **Web UI** | Classic green-on-blue VisiCalc-inspired spreadsheet interface served by FastAPI |
| **REST API** | Full JSON REST API for programmatic access |

---

## Architecture

```
visipycalc/
├── visipycalc/               # Python package
│   ├── cell.py               # Cell data model (type, value, format, display)
│   ├── formula.py            # VisiCalc formula parser & evaluator
│   ├── engine.py             # Spreadsheet engine (grid, recalculation)
│   ├── formats/
│   │   ├── vc.py             # Native .VC format reader/writer
│   │   ├── dif.py            # DIF format reader/writer
│   │   └── excel.py          # Excel .xlsx import/export (openpyxl)
│   ├── api/
│   │   ├── app.py            # FastAPI application factory
│   │   └── routes.py         # REST API routes
│   └── __main__.py           # CLI entry point (uvicorn runner)
├── frontend/
│   ├── index.html            # Single-page spreadsheet UI
│   ├── style.css             # VisiCalc-inspired styling
│   └── app.js                # Frontend JS (vanilla, no build step)
└── tests/
    ├── test_formula.py       # Formula parser & evaluator unit tests
    ├── test_engine.py        # Spreadsheet engine unit tests
    ├── test_formats.py       # File format round-trip tests
    └── test_api.py           # REST API integration tests
```

### Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| Core engine | Python 3.11+ | Formulas compile to safe Python expressions; full numeric power of Python's `math` module |
| Web framework | [FastAPI](https://fastapi.tiangolo.com/) | Async, auto-documented REST API; minimal boilerplate |
| ASGI server | [Uvicorn](https://www.uvicorn.org/) | Fast, standard ASGI server for FastAPI |
| Excel I/O | [openpyxl](https://openpyxl.readthedocs.io/) | Pure-Python, widely used .xlsx reader/writer |
| Frontend | Vanilla HTML / CSS / JS | Zero build steps; ships inside the Python package |
| Testing | [pytest](https://pytest.org/) | Standard Python test runner |
| Linting | [Ruff](https://docs.astral.sh/ruff/) | Fast, modern Python linter |
| Packaging | [Hatch](https://hatch.pypa.io/) / [uv](https://docs.astral.sh/uv/) | Modern PEP 517/518 packaging |

---

## Quick Start

### Prerequisites

- Python 3.11 or later
- [`uv`](https://docs.astral.sh/uv/) (recommended) **or** `pip`

### Install with uv

```bash
# Clone the repository
git clone https://github.com/ChristineTham/visipycalc.git
cd visipycalc

# Install dependencies (creates a virtual environment automatically)
uv sync

# Run the development server
uv run visipycalc --reload
```

### Install with pip

```bash
pip install -e ".[dev]"
visipycalc --reload
```

The web interface is available at **http://localhost:8000**.  
The interactive API docs are at **http://localhost:8000/docs**.

### Terminal mode (classic CLI)

VisiPyCalc also includes an interactive terminal interface inspired by original
VisiCalc usage patterns:

```bash
# Launch terminal UI
visipycalc --terminal

# Open an existing VC/DIF/XLSX file in terminal mode
visipycalc --terminal --file budget.vc
```

Inside terminal mode:

- Arrow keys: move cell cursor
- `Enter` / `e` / `F2`: edit current cell
- `/`: enter slash commands (e.g. `/Q`, `/S file.vc`, `/L file.vc`, `/WA15`)
- `q`: quit

---

## Using the Spreadsheet

### Keyboard shortcuts

| Key | Action |
|---|---|
| Arrow keys | Navigate between cells |
| `Enter` / `Tab` | Confirm entry, move down / right |
| `F2` or double-click | Edit current cell |
| `Delete` / `Backspace` | Clear the current cell |
| `Escape` | Cancel editing |

### Entering data

| What you type | Interpretation |
|---|---|
| `42` or `3.14` | Numeric value |
| `"January` | Label (text) — leading `"` is the VisiCalc label prefix |
| `+A1+B2` | Arithmetic formula |
| `@SUM(A1:A10)` | Built-in function |
| `+A1*@IF(B1>0,B1,1)` | Mixed formula |

### Supported `@` functions

```
@SUM(range)         @AVG(range) / @AVERAGE(range)
@MIN(range)         @MAX(range)         @COUNT(range)
@IF(cond,t,f)       @ABS(n)             @INT(n)
@SQRT(n)            @ROUND(n,dec)       @MOD(n,m)
@LN(n)              @LOG(n[,base])      @LOG10(n)
@EXP(n)             @AND(a,b,…)         @OR(a,b,…)
@NOT(n)             @NA()               @PI()
```

---

## File Formats

### Native .VC format

The original VisiCalc save format.  Each line is either a cell entry or a
formatting command:

```
/C,9            ← default column width = 9
/WA15           ← column A width = 15
>A1:"Month      ← label in A1
>B1:1000        ← number in B1
>C1:+A1+B1      ← formula in C1
```

### DIF (Data Interchange Format)

Invented by Software Arts in 1981 for data exchange between applications.
Stores a flat 2-D table of numbers and strings.

### Excel (.xlsx)

Standard spreadsheet format read and written via `openpyxl`.  Formulas are
evaluated before export (Excel receives computed values).

---

## REST API

The FastAPI server exposes a full REST API.  Interactive documentation is
available at `/docs`.

### Endpoints

```
GET    /api/sheets                          List all sheets
POST   /api/sheets                          Create a new sheet
GET    /api/sheets/{id}                     Get sheet data (all cells)
DELETE /api/sheets/{id}                     Delete a sheet

GET    /api/sheets/{id}/cells/{ref}         Get a single cell
PUT    /api/sheets/{id}/cells/{ref}         Set cell content
DELETE /api/sheets/{id}/cells/{ref}         Clear a cell

POST   /api/sheets/{id}/import              Import VC / DIF / XLSX
GET    /api/sheets/{id}/export/{fmt}        Export (fmt = vc | dif | xlsx)
```

### Example

```bash
# Create a sheet
curl -X POST http://localhost:8000/api/sheets \
     -H "Content-Type: application/json" \
     -d '{"name": "Budget"}'
# → {"id": "abc123", "name": "Budget"}

# Set a cell
curl -X PUT http://localhost:8000/api/sheets/abc123/cells/A1 \
     -H "Content-Type: application/json" \
     -d '{"content": "1000"}'

# Set a formula
curl -X PUT http://localhost:8000/api/sheets/abc123/cells/B1 \
     -H "Content-Type: application/json" \
     -d '{"content": "+A1*1.1"}'
# → {"ref": "B1", "value": 1100.0, ...}

# Export as DIF
curl http://localhost:8000/api/sheets/abc123/export/dif -o budget.dif
```

---

## Development

### Running tests

```bash
# All tests
pytest

# With coverage
pytest --cov=visipycalc
```

### Linting

```bash
ruff check .
ruff format --check .
```

### Project structure notes

- **`visipycalc/formula.py`** translates VisiCalc formulas to safe Python
  expressions.  `@SUM(A1:A5)` becomes `sum([_cell_A1, _cell_A2, ..., _cell_A5])`.
  Cell values are injected into a restricted namespace — `__builtins__` is
  replaced with an empty dict so arbitrary Python cannot be executed.
- **`visipycalc/engine.py`** uses Kahn's algorithm for topological-order
  evaluation, guaranteeing that every dependency is resolved before the cell
  that depends on it.
- The **frontend** is plain HTML/CSS/JS with no build tools required.  All API
  calls go to `/api/*` on the same origin.

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Run tests: `pytest`
4. Run linter: `ruff check .`
5. Open a pull request

---

## Historical background

[VisiCalc](https://www.bricklin.com/history/vcmanual.htm) was written by Dan
Bricklin and Bob Frankston and released in 1979.  It ran on the Apple II and
was later ported to many other platforms.  The `.VC` save format and the DIF
interchange format were designed to be simple, human-readable text files — a
philosophy this reimplementation honours.

---

## License

MIT — see [LICENSE](LICENSE).
