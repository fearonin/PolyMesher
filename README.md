# PolyMesher

A PySide6 desktop app for managing language learning vocabulary sources.
Organises data in a **language → source** hierarchy and exports Anki-compatible
5-field `.tsv` files, with per-category or global duplicate filtering.

## Architecture

```
main.py
├── backend/   (no PySide6 imports — testable in isolation)
│   ├── storage.py    PathManager + crash-safe JSON I/O
│   ├── config.py     language → source tree
│   ├── database.py   per-category + global word sets
│   ├── exporter.py   TSV generation + dedup + file rotation
│   ├── backup.py     full backup/restore
│   └── service.py    single facade used by the frontend
└── frontend/  (PySide6 only)
    └── main_window.py
```

## Setup

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

pip install -r requirements.txt
python main.py
```

## Features

- Add / delete languages and subcategories from a tree view
- Three duplicate-filter modes: **none**, **category only**, **global**
- File menu → **Export Database** / **Import Database** (merge or replace-all)
- Crash-safe: every JSON write is atomic (`*.tmp` + `os.replace`)
- Shortcuts: `Ctrl+E` export, `Ctrl+I` import, `Ctrl+Q` quit