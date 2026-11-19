"""
Export every sheet of an Excel workbook to its own CSV file,
named after the sheet.

If a sheet has a filter applied, it also writes "<sheet> (filtered).csv"
with only the visible rows, and "_filters.txt" describes each filter.
(Rows hidden by hand are also left out of the filtered file.)

Usage:
    python excel_to_csv.py workbook.xlsx
    python excel_to_csv.py workbook.xlsx -o output_folder
    python excel_to_csv.py workbook.xlsx --sep ";" --encoding utf-8-sig

Requires: pandas, openpyxl  (pip install pandas openpyxl)
          For old .xls files also: pip install xlrd
"""

import argparse
import re
import sys
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter, range_boundaries


def safe_filename(name: str) -> str:
    """Replace characters that are not allowed in file names."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(name)).strip().strip(".")
    return name or "sheet"


OPERATORS = {
    "equal": "=", "notEqual": "≠", "greaterThan": ">", "greaterThanOrEqual": "≥",
    "lessThan": "<", "lessThanOrEqual": "≤",
}


def describe_criteria(fc) -> str:
    """Turn one filtered column's settings into readable text."""
    if fc.filters is not None:
        vals = [repr(v) for v in fc.filters.filter]
        vals += [f"date group {d.year}-{d.month or ''}-{d.day or ''}".rstrip("-")
                 for d in fc.filters.dateGroupItem]
        if fc.filters.blank:
            vals.append("(blanks)")
        return "show only: " + ", ".join(vals) if vals else "show only: (nothing selected)"
    if fc.customFilters is not None:
        joiner = " AND " if fc.customFilters._and else " OR "
        conds = [f"{OPERATORS.get(c.operator or 'equal', c.operator)} {c.val!r}"
                 for c in fc.customFilters.customFilter]
        return "custom: " + joiner.join(conds)
    if fc.top10 is not None:
        t = fc.top10
        kind = "top" if t.top is not False else "bottom"
        unit = "%" if t.percent else " items"
        return f"{kind} {t.val:g}{unit}"
    if fc.dynamicFilter is not None:
        return f"dynamic: {fc.dynamicFilter.type}"
    if fc.colorFilter is not None:
        return "by " + ("cell" if fc.colorFilter.cellColor is not False else "font") + " color"
    if fc.iconFilter is not None:
        return "by icon"
    return "(no criteria)"


def describe_filters(ws) -> list[str]:
    """Readable description of the sheet's AutoFilter and any table filters."""
    filters = [("Sheet filter", ws.auto_filter)]
    filters += [(f"Table '{t.displayName}'", t.autoFilter) for t in ws.tables.values()]

    lines = []
    for label, af in filters:
        if af is None or not af.ref or not af.filterColumn:
            continue
        min_col, header_row, _, _ = range_boundaries(af.ref)
        lines.append(f"  {label} on range {af.ref}:")
        for fc in af.filterColumn:
            col = min_col + fc.colId
            header = ws.cell(row=header_row, column=col).value
            col_name = get_column_letter(col) + (f" ({header})" if header is not None else "")
            lines.append(f"    Column {col_name}: {describe_criteria(fc)}")
    return lines


def unique_name(base: str, used: set) -> str:
    name, i = base, 2
    while name.lower() in used:
        name, i = f"{base}_{i}", i + 1
    used.add(name.lower())
    return name


def export_sheets(workbook: Path, out_dir: Path, sep: str, encoding: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    used = set()

    # Old .xls files: openpyxl can't read them, so export the full sheets only
    if workbook.suffix.lower() == ".xls":
        for sheet_name, df in pd.read_excel(workbook, sheet_name=None, header=None, dtype=object).items():
            path = out_dir / f"{unique_name(safe_filename(sheet_name), used)}.csv"
            df.to_csv(path, index=False, header=False, sep=sep, encoding=encoding)
            print(f"  {sheet_name!r:30} -> {path}")
        print("  (.xls file: filters can't be read, full sheets only)")
        return

    wb = load_workbook(workbook, data_only=True)  # data_only: cell values, not formulas
    report = [f"Filters found in {workbook.name}", ""]

    for ws in wb.worksheets:
        name = unique_name(safe_filename(ws.title), used)
        all_rows, visible_rows = [], []
        for r, row in enumerate(ws.iter_rows(values_only=True), start=1):
            all_rows.append(row)
            if not ws.row_dimensions[r].hidden:
                visible_rows.append(row)

        full_path = out_dir / f"{name}.csv"
        pd.DataFrame(all_rows).to_csv(full_path, index=False, header=False, sep=sep, encoding=encoding)
        print(f"  {ws.title!r:30} -> {full_path}  ({len(all_rows)} rows)")

        filter_lines = describe_filters(ws)
        if filter_lines:
            filt_path = out_dir / f"{name} (filtered).csv"
            pd.DataFrame(visible_rows).to_csv(filt_path, index=False, header=False, sep=sep, encoding=encoding)
            print(f"  {'':30} -> {filt_path}  ({len(visible_rows)} visible rows)")
            report += [f"[{ws.title}]  full: {len(all_rows)} rows, filtered: {len(visible_rows)} rows",
                       *filter_lines, ""]

    if len(report) == 2:
        report.append("No filters applied in any sheet.")
    (out_dir / "_filters.txt").write_text("\n".join(report), encoding="utf-8")
    print(f"  Filter summary -> {out_dir / '_filters.txt'}")


# Project root: this script lives in <root>/scripts/data_preprocessing/,
# so the root is two folders up. JOBS paths are relative to it, which means
# the script works no matter which folder you run it from.
ROOT = Path(__file__).resolve().parents[2]

# Workbooks exported when the script is run with no arguments.
JOBS = {
    "data/teresa_excel/6_INVENTARIO_PTARI_2019_-RIO_ALTO_ATOYAC.xlsx": "data/ptar_teresa",
    "data/teresa_excel/Libro1.xlsx": "data/exctract_libro1",
}


def run_job(workbook: Path, out_dir: Path, sep: str, encoding: str) -> bool:
    if workbook.name.startswith("~$"):
        real = workbook.with_name(workbook.name[2:])
        print(f"Skipping {workbook}: it's an Excel lock file, not a workbook. Use {real} instead.")
        return False
    if not workbook.exists():
        print(f"File not found: {workbook.resolve()}")
        return False
    print(f"Exporting sheets from {workbook} to {out_dir}/")
    export_sheets(workbook, out_dir, sep, encoding)
    return True


def main() -> None:
    p = argparse.ArgumentParser(description="Export each Excel sheet to a CSV file.")
    p.add_argument("workbook", type=Path, nargs="?",
                   help="Path to the .xlsx/.xlsm/.xls file (omit to run the JOBS list)")
    p.add_argument("-o", "--output", type=Path,
                   help="Output folder (default: a folder named after the workbook)")
    p.add_argument("--sep", default=",", help="CSV delimiter (default: ',')")
    p.add_argument("--encoding", default="utf-8-sig",
                   help="File encoding (default: utf-8-sig, opens cleanly in Excel)")
    args = p.parse_args()

    if args.workbook is None:
        jobs = [(ROOT / wb, ROOT / out) for wb, out in JOBS.items()]
    else:
        jobs = [(args.workbook, args.output or args.workbook.with_suffix(""))]

    ok = [run_job(wb, out, args.sep, args.encoding) for wb, out in jobs]
    print(f"Done: {sum(ok)}/{len(ok)} workbook(s) exported.")
    if not all(ok):
        sys.exit(1)


if __name__ == "__main__":
    main()