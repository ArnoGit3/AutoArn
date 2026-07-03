"""
utils/exporter.py

Generic export helpers usable by any screen: given a list of dicts,
export to CSV, Excel (.xlsx via openpyxl), or JSON.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

import openpyxl

from utils.logger import log


def export_csv(rows: List[Dict[str, Any]], output_path: Path) -> Path:
    if not rows:
        raise ValueError("No data to export.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    log.info("Exported {} rows to CSV: {}", len(rows), output_path)
    return output_path


def export_json(rows: List[Dict[str, Any]], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(rows, fh, indent=2, default=str)
    log.info("Exported {} rows to JSON: {}", len(rows), output_path)
    return output_path


def export_excel(rows: List[Dict[str, Any]], output_path: Path, sheet_title: str = "Data") -> Path:
    if not rows:
        raise ValueError("No data to export.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]  # Excel sheet name limit

    headers = list(rows[0].keys())
    ws.append(headers)
    for row in rows:
        ws.append([str(row.get(h, "")) for h in headers])

    for col_cells in ws.columns:
        max_len = max(len(str(c.value)) for c in col_cells if c.value is not None) if col_cells else 10
        ws.column_dimensions[col_cells[0].column_letter].width = min(max(max_len + 2, 10), 50)

    wb.save(output_path)
    log.info("Exported {} rows to Excel: {}", len(rows), output_path)
    return output_path
