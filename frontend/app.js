/**
 * VisiPyCalc frontend — app.js
 *
 * Communicates with the FastAPI backend via JSON REST calls.
 * Builds a dynamic spreadsheet grid inspired by the original VisiCalc UI.
 */

'use strict';

// ─── Configuration ──────────────────────────────────────────────────────────
const ROWS = 40;
const COLS = 26;  // A–Z
const API  = '/api';

// ─── State ──────────────────────────────────────────────────────────────────
let sheetId   = null;
let selRow    = 1;   // 1-based
let selCol    = 0;   // 0-based
let sheetData = {};  // ref -> cell object from API

// ─── Helpers ────────────────────────────────────────────────────────────────
function colLetter(n) {
  // n is 0-based
  let s = '';
  let v = n + 1;
  while (v > 0) {
    v--;
    s = String.fromCharCode(65 + (v % 26)) + s;
    v = Math.floor(v / 26);
  }
  return s;
}

function cellRef(col, row) {
  return colLetter(col) + row;
}

function setStatus(msg) {
  document.getElementById('status-msg').textContent = msg;
}

// ─── API calls ───────────────────────────────────────────────────────────────
async function apiPost(path, body) {
  const res = await fetch(API + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

async function apiGet(path) {
  const res = await fetch(API + path);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

async function apiPut(path, body) {
  const res = await fetch(API + path, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  return res.json();
}

async function apiDelete(path) {
  const res = await fetch(API + path, { method: 'DELETE' });
  if (!res.ok && res.status !== 204) {
    throw new Error(res.statusText);
  }
}

// ─── Grid building ───────────────────────────────────────────────────────────
function buildGrid() {
  const table = document.getElementById('grid');
  table.innerHTML = '';

  // Header row
  const hdrRow = table.insertRow();
  const corner = hdrRow.insertCell();
  corner.classList.add('col-hdr');
  corner.textContent = '';
  for (let c = 0; c < COLS; c++) {
    const th = hdrRow.insertCell();
    th.classList.add('col-hdr');
    th.textContent = colLetter(c);
  }

  // Data rows
  for (let r = 1; r <= ROWS; r++) {
    const tr = table.insertRow();
    const rowHdr = tr.insertCell();
    rowHdr.classList.add('row-hdr');
    rowHdr.textContent = r;

    for (let c = 0; c < COLS; c++) {
      const td = tr.insertCell();
      td.classList.add('cell');
      td.dataset.row = r;
      td.dataset.col = c;
      td.addEventListener('click', () => selectCell(c, r));
      td.addEventListener('dblclick', () => beginEdit());
    }
  }
}

// ─── Cell selection ──────────────────────────────────────────────────────────
function selectCell(col, row) {
  // Deselect previous
  const prev = document.querySelector('#grid td.cell.selected');
  if (prev) prev.classList.remove('selected');

  selCol = col;
  selRow = row;

  const ref = cellRef(col, row);
  document.getElementById('cell-ref').value = ref;

  const td = getCellTd(col, row);
  if (td) td.classList.add('selected');

  // Show formula in formula bar
  const cellObj = sheetData[ref];
  const formula = cellObj ? (cellObj.formula || '') : '';
  const fi = document.getElementById('formula-input');
  fi.value = formula;
  updateStatus(ref, cellObj);
}

function getCellTd(col, row) {
  return document.querySelector(`#grid td.cell[data-row="${row}"][data-col="${col}"]`);
}

function updateStatus(ref, cellObj) {
  if (!cellObj || cellObj.cell_type === 'empty') {
    setStatus(`${ref}  (empty)`);
  } else if (cellObj.error) {
    setStatus(`${ref}  ERROR: ${cellObj.error}`);
  } else {
    setStatus(`${ref}  = ${cellObj.value ?? ''}`);
  }
}

// ─── Rendering ───────────────────────────────────────────────────────────────
function renderSheet() {
  for (let r = 1; r <= ROWS; r++) {
    for (let c = 0; c < COLS; c++) {
      const ref = cellRef(c, r);
      const td  = getCellTd(c, r);
      if (!td) continue;
      const cellObj = sheetData[ref];
      if (!cellObj || cellObj.cell_type === 'empty') {
        td.textContent = '';
        td.classList.remove('error');
      } else if (cellObj.error) {
        td.textContent = `ERR:${cellObj.error}`;
        td.classList.add('error');
      } else {
        td.textContent = cellObj.display_value || '';
        td.classList.remove('error');
      }
    }
  }
  // Re-select current cell highlight
  selectCell(selCol, selRow);
}

// ─── Sheet data loading ──────────────────────────────────────────────────────
async function loadSheetData() {
  if (!sheetId) return;
  try {
    const data = await apiGet(`/sheets/${sheetId}`);
    sheetData = data.cells || {};
    document.getElementById('sheet-name-display').textContent = data.name || '';
    renderSheet();
  } catch (e) {
    setStatus('Error loading sheet: ' + e.message);
  }
}

// ─── Editing ──────────────────────────────────────────────────────────────────
function beginEdit() {
  const fi = document.getElementById('formula-input');
  fi.focus();
  fi.select();
}

async function commitEdit() {
  if (!sheetId) return;
  const ref     = cellRef(selCol, selRow);
  const content = document.getElementById('formula-input').value;

  try {
    if (content === '') {
      await apiDelete(`/sheets/${sheetId}/cells/${ref}`);
      sheetData[ref] = { cell_type: 'empty', display_value: '', value: null, formula: '' };
    } else {
      const updated = await apiPut(`/sheets/${sheetId}/cells/${ref}`, { content });
      sheetData[ref] = updated;
    }
    await loadSheetData();
    setStatus(`${ref} updated`);
  } catch (e) {
    setStatus(`Error: ${e.message}`);
  }
}

// ─── Keyboard navigation ──────────────────────────────────────────────────────
document.addEventListener('keydown', async (e) => {
  const fi = document.getElementById('formula-input');
  const active = document.activeElement;

  // If editing in formula bar, handle Enter / Escape / Tab
  if (active === fi) {
    if (e.key === 'Enter') {
      e.preventDefault();
      await commitEdit();
      navigate(0, 1);
    } else if (e.key === 'Escape') {
      // Revert
      const ref = cellRef(selCol, selRow);
      const cellObj = sheetData[ref];
      fi.value = cellObj ? (cellObj.formula || '') : '';
      document.getElementById('grid-container').focus();
    } else if (e.key === 'Tab') {
      e.preventDefault();
      await commitEdit();
      navigate(e.shiftKey ? -1 : 1, 0);
    }
    return;
  }

  // Grid navigation
  switch (e.key) {
    case 'ArrowUp':    e.preventDefault(); navigate(0, -1);  break;
    case 'ArrowDown':  e.preventDefault(); navigate(0, 1);   break;
    case 'ArrowLeft':  e.preventDefault(); navigate(-1, 0);  break;
    case 'ArrowRight': e.preventDefault(); navigate(1, 0);   break;
    case 'Tab':        e.preventDefault(); navigate(e.shiftKey ? -1 : 1, 0); break;
    case 'Enter':      e.preventDefault(); beginEdit();       break;
    case 'F2':         e.preventDefault(); beginEdit();       break;
    case 'Delete':
    case 'Backspace':
      e.preventDefault();
      fi.value = '';
      await commitEdit();
      break;
    default:
      // Printable character — start editing
      if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) {
        fi.value = e.key;
        fi.focus();
      }
  }
});

function navigate(dc, dr) {
  let newCol = Math.max(0, Math.min(COLS - 1, selCol + dc));
  let newRow = Math.max(1, Math.min(ROWS, selRow + dr));
  selectCell(newCol, newRow);
}

// ─── New sheet ────────────────────────────────────────────────────────────────
async function newSheet() {
  const name = prompt('Sheet name:', 'Sheet1');
  if (!name) return;
  try {
    const info = await apiPost('/sheets', { name });
    sheetId = info.id;
    sheetData = {};
    renderSheet();
    document.getElementById('sheet-name-display').textContent = name;
    setStatus(`Created sheet "${name}"`);
  } catch (e) {
    setStatus('Error: ' + e.message);
  }
}

// ─── Import ───────────────────────────────────────────────────────────────────
document.getElementById('btn-import').addEventListener('click', () => {
  if (!sheetId) { setStatus('Create a sheet first'); return; }
  document.getElementById('file-input').click();
});

document.getElementById('file-input').addEventListener('change', async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const formData = new FormData();
  formData.append('file', file);
  try {
    const res = await fetch(`${API}/sheets/${sheetId}/import`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || res.statusText);
    }
    await loadSheetData();
    setStatus(`Imported ${file.name}`);
  } catch (err) {
    setStatus('Import failed: ' + err.message);
  }
  e.target.value = '';
});

// ─── Export ───────────────────────────────────────────────────────────────────
async function exportSheet(fmt) {
  if (!sheetId) { setStatus('No sheet loaded'); return; }
  try {
    const res = await fetch(`${API}/sheets/${sheetId}/export/${fmt}`);
    if (!res.ok) throw new Error(res.statusText);
    const blob = await res.blob();
    const cd   = res.headers.get('Content-Disposition') || '';
    const fnMatch = cd.match(/filename="(.+?)"/);
    const filename = fnMatch ? fnMatch[1] : `sheet.${fmt}`;
    const url = URL.createObjectURL(blob);
    const a   = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
    setStatus(`Exported as ${filename}`);
  } catch (e) {
    setStatus('Export failed: ' + e.message);
  }
}

document.getElementById('btn-export-vc').addEventListener('click',   () => exportSheet('vc'));
document.getElementById('btn-export-dif').addEventListener('click',  () => exportSheet('dif'));
document.getElementById('btn-export-xlsx').addEventListener('click', () => exportSheet('xlsx'));
document.getElementById('btn-new').addEventListener('click', newSheet);

// ─── Initialisation ──────────────────────────────────────────────────────────
(async () => {
  buildGrid();
  // Auto-create a default sheet on first load
  try {
    const info = await apiPost('/sheets', { name: 'Sheet1' });
    sheetId = info.id;
    document.getElementById('sheet-name-display').textContent = info.name;
    setStatus('Ready — click a cell or start typing');
  } catch (e) {
    setStatus('Could not connect to backend: ' + e.message);
  }
  selectCell(0, 1);
})();
