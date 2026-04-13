#!/usr/bin/env python3
"""Google Sheets Skill - Spreadsheet Operations"""

import argparse
import json
import sys
import os
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from googleapiclient.discovery import build
from google_auth import get_credentials
from format_presets import (
    PRESETS, build_requests, parse_a1_range,
    freeze_request, merge_request, unmerge_request, auto_resize_request,
)


def get_service():
    creds = get_credentials()
    impersonate = os.environ.get('GOOGLE_IMPERSONATE_USER')
    if impersonate:
        creds = creds.with_subject(impersonate)
    return build('sheets', 'v4', credentials=creds)


def parse_spreadsheet_id(id_or_url):
    """Extract spreadsheet ID from URL or return as-is."""
    m = re.search(r'/spreadsheets/d/([a-zA-Z0-9-_]+)', id_or_url)
    return m.group(1) if m else id_or_url


def auto_type_values(values):
    """Convert string values to appropriate Python types for RAW mode.

    - Numeric strings → int/float
    - Leave everything else as-is
    """
    converted = []
    for row in values:
        new_row = []
        for cell in row:
            if isinstance(cell, str):
                # Try int first, then float
                try:
                    new_row.append(int(cell))
                    continue
                except ValueError:
                    pass
                try:
                    new_row.append(float(cell))
                    continue
                except ValueError:
                    pass
            new_row.append(cell)
        converted.append(new_row)
    return converted


def get_info(spreadsheet_id):
    """Get spreadsheet metadata (title, sheets list)."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    result = service.spreadsheets().get(spreadsheetId=sid).execute()
    print(f"Title: {result['properties']['title']}")
    print(f"Locale: {result['properties'].get('locale', 'N/A')}")
    print(f"Sheets:")
    for sheet in result.get('sheets', []):
        props = sheet['properties']
        rows = props.get('gridProperties', {}).get('rowCount', '?')
        cols = props.get('gridProperties', {}).get('columnCount', '?')
        print(f"  - {props['title']} (id: {props['sheetId']}, {rows} rows x {cols} cols)")


def read_range(spreadsheet_id, range_str, output_format="tsv"):
    """Read a range of cells."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    result = service.spreadsheets().values().get(
        spreadsheetId=sid, range=range_str
    ).execute()
    rows = result.get('values', [])
    if not rows:
        print("(empty)")
        return

    if output_format == "json":
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            print('\t'.join(str(c) for c in row))


def write_range(spreadsheet_id, range_str, values_json, value_input_option='USER_ENTERED', do_auto_type=False):
    """Write values to a range. values_json: JSON array of arrays."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    values = json.loads(values_json)
    if do_auto_type:
        values = auto_type_values(values)
    body = {'values': values}
    result = service.spreadsheets().values().update(
        spreadsheetId=sid, range=range_str,
        valueInputOption=value_input_option, body=body
    ).execute()
    print(f"Updated {result.get('updatedCells', 0)} cells in {result.get('updatedRange', range_str)}")


def append_rows(spreadsheet_id, range_str, values_json, value_input_option='USER_ENTERED', do_auto_type=False):
    """Append rows after the last row with data."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    values = json.loads(values_json)
    if do_auto_type:
        values = auto_type_values(values)
    body = {'values': values}
    result = service.spreadsheets().values().append(
        spreadsheetId=sid, range=range_str,
        valueInputOption=value_input_option,
        insertDataOption='INSERT_ROWS',
        body=body
    ).execute()
    updates = result.get('updates', {})
    print(f"Appended {updates.get('updatedRows', 0)} rows to {updates.get('updatedRange', range_str)}")


def clear_range(spreadsheet_id, range_str):
    """Clear values in a range."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    service.spreadsheets().values().clear(
        spreadsheetId=sid, range=range_str, body={}
    ).execute()
    print(f"Cleared {range_str}")


def batch_read(spreadsheet_id, ranges_json):
    """Read multiple ranges at once. ranges_json: JSON array of range strings."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    ranges = json.loads(ranges_json)
    result = service.spreadsheets().values().batchGet(
        spreadsheetId=sid, ranges=ranges
    ).execute()
    for vr in result.get('valueRanges', []):
        print(f"--- {vr.get('range', '?')} ---")
        for row in vr.get('values', []):
            print('\t'.join(str(c) for c in row))
        print()


def batch_write(spreadsheet_id, data_json, value_input_option='USER_ENTERED', do_auto_type=False):
    """Write to multiple ranges at once. data_json: JSON object {range: values, ...}."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    data = json.loads(data_json)
    range_data = []
    for range_str, values in data.items():
        if do_auto_type:
            values = auto_type_values(values)
        range_data.append({'range': range_str, 'values': values})
    body = {'valueInputOption': value_input_option, 'data': range_data}
    result = service.spreadsheets().values().batchUpdate(
        spreadsheetId=sid, body=body
    ).execute()
    print(f"Updated {result.get('totalUpdatedCells', 0)} cells across {len(range_data)} ranges")


def safe_update(spreadsheet_id, range_str, values_json, clear_after_range, value_input_option='USER_ENTERED', do_auto_type=False):
    """Write first, then clear remaining rows. Prevents data loss from clear-first pattern."""
    write_range(spreadsheet_id, range_str, values_json, value_input_option, do_auto_type)
    clear_range(spreadsheet_id, clear_after_range)
    print(f"Safe update complete: wrote to {range_str}, cleared {clear_after_range}")


def find_last_row(spreadsheet_id, column_range):
    """Find the last row with data in a column. Returns row number."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    result = service.spreadsheets().values().get(
        spreadsheetId=sid, range=column_range
    ).execute()
    rows = result.get('values', [])
    if not rows:
        print("0")
        return
    # Count non-empty rows from the end
    last = 0
    for idx, row in enumerate(rows, 1):
        if row and any(str(c).strip() for c in row):
            last = idx
    print(str(last))


def create_spreadsheet(title, sheet_names=None):
    """Create a new spreadsheet with optional named sheets."""
    service = get_service()
    sheets = [{'properties': {'title': name}} for name in sheet_names] if sheet_names else []
    body = {'properties': {'title': title}}
    if sheets:
        body['sheets'] = sheets
    result = service.spreadsheets().create(body=body).execute()
    sid = result['spreadsheetId']
    url = result['spreadsheetUrl']
    print(f"Created spreadsheet: {sid}")
    print(f"URL: {url}")
    print(f"Title: {result['properties']['title']}")
    for sheet in result.get('sheets', []):
        props = sheet['properties']
        print(f"  - {props['title']} (id: {props['sheetId']})")


def add_sheet(spreadsheet_id, title):
    """Add a new sheet to the spreadsheet."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    body = {'requests': [{'addSheet': {'properties': {'title': title}}}]}
    result = service.spreadsheets().batchUpdate(spreadsheetId=sid, body=body).execute()
    new_sheet = result['replies'][0]['addSheet']['properties']
    print(f"Added sheet '{new_sheet['title']}' (id: {new_sheet['sheetId']})")


def copy_sheet(spreadsheet_id, source_sheet_id, new_name=None):
    """Copy a sheet within the same spreadsheet."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    result = service.spreadsheets().sheets().copyTo(
        spreadsheetId=sid, sheetId=int(source_sheet_id),
        body={'destinationSpreadsheetId': sid}
    ).execute()
    copied_id = result['sheetId']
    print(f"Copied to sheet id: {copied_id}")
    if new_name:
        rename_sheet(spreadsheet_id, str(copied_id), new_name)


def rename_sheet(spreadsheet_id, sheet_id, new_title):
    """Rename a sheet."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    body = {'requests': [{
        'updateSheetProperties': {
            'properties': {'sheetId': int(sheet_id), 'title': new_title},
            'fields': 'title'
        }
    }]}
    service.spreadsheets().batchUpdate(spreadsheetId=sid, body=body).execute()
    print(f"Renamed sheet {sheet_id} to '{new_title}'")


def delete_sheet(spreadsheet_id, sheet_id):
    """Delete a sheet by its ID."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    body = {'requests': [{'deleteSheet': {'sheetId': int(sheet_id)}}]}
    service.spreadsheets().batchUpdate(spreadsheetId=sid, body=body).execute()
    print(f"Deleted sheet {sheet_id}")


def resolve_sheet_id(service, sid, sheet_name):
    """Look up numeric sheetId by sheet name."""
    meta = service.spreadsheets().get(spreadsheetId=sid).execute()
    for s in meta.get('sheets', []):
        if s['properties']['title'] == sheet_name:
            return s['properties']['sheetId']
    raise ValueError(f"Sheet not found: {sheet_name}")


def format_range(spreadsheet_id, sheet_name, a1_range, preset_names):
    """Apply one or more presets to a range. preset_names: comma-separated."""
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    sheet_id = resolve_sheet_id(service, sid, sheet_name)
    grid_range = parse_a1_range(a1_range, sheet_id)
    presets = [p.strip() for p in preset_names.split(',') if p.strip()]
    requests = build_requests(presets, grid_range)
    service.spreadsheets().batchUpdate(
        spreadsheetId=sid, body={'requests': requests}
    ).execute()
    print(f"Applied [{', '.join(presets)}] to '{sheet_name}'!{a1_range}")


def merge_cells(spreadsheet_id, sheet_name, a1_range, merge_type='MERGE_ALL'):
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    sheet_id = resolve_sheet_id(service, sid, sheet_name)
    grid_range = parse_a1_range(a1_range, sheet_id)
    service.spreadsheets().batchUpdate(
        spreadsheetId=sid, body={'requests': merge_request(grid_range, merge_type)}
    ).execute()
    print(f"Merged '{sheet_name}'!{a1_range} ({merge_type})")


def unmerge_cells(spreadsheet_id, sheet_name, a1_range):
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    sheet_id = resolve_sheet_id(service, sid, sheet_name)
    grid_range = parse_a1_range(a1_range, sheet_id)
    service.spreadsheets().batchUpdate(
        spreadsheetId=sid, body={'requests': unmerge_request(grid_range)}
    ).execute()
    print(f"Unmerged '{sheet_name}'!{a1_range}")


def freeze_panes(spreadsheet_id, sheet_name, rows=0, cols=0):
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    sheet_id = resolve_sheet_id(service, sid, sheet_name)
    service.spreadsheets().batchUpdate(
        spreadsheetId=sid, body={'requests': freeze_request(sheet_id, rows, cols)}
    ).execute()
    print(f"Froze {rows} rows, {cols} cols on '{sheet_name}'")


def auto_resize(spreadsheet_id, sheet_name, dimension, start, end):
    service = get_service()
    sid = parse_spreadsheet_id(spreadsheet_id)
    sheet_id = resolve_sheet_id(service, sid, sheet_name)
    service.spreadsheets().batchUpdate(
        spreadsheetId=sid,
        body={'requests': auto_resize_request(sheet_id, dimension, start, end)}
    ).execute()
    print(f"Auto-resized {dimension} {start}-{end} on '{sheet_name}'")


def list_presets():
    print("Available presets:")
    for name in sorted(PRESETS):
        print(f"  - {name}")


def add_common_args(subparser):
    """Add --sheet, --cells, --raw, --auto-type flags shared across write commands."""
    subparser.add_argument("--sheet", "-s", help="Sheet name (avoids zsh ! escape issues)")
    subparser.add_argument("--cells", "-c", dest="cells", help="Cell range e.g. A1:D10")
    subparser.add_argument("--raw", action="store_true", help="Use RAW valueInputOption (faster, no formula parsing)")
    subparser.add_argument("--auto-type", action="store_true", help="Auto-convert numeric strings to numbers")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Google Sheets operations")
    sub = parser.add_subparsers(dest="command")

    # create
    cr = sub.add_parser("create", help="Create a new spreadsheet")
    cr.add_argument("title", help="Spreadsheet title")
    cr.add_argument("--sheets", help="Comma-separated sheet names")

    # info
    i = sub.add_parser("info", help="Get spreadsheet metadata")
    i.add_argument("spreadsheet_id")

    # read
    r = sub.add_parser("read", help="Read a range")
    r.add_argument("spreadsheet_id")
    r.add_argument("range", nargs="?", default=None, help="e.g. 'Sheet1!A1:D10'")
    r.add_argument("--sheet", "-s", help="Sheet name (avoids zsh ! escape issues)")
    r.add_argument("--cells", "-c", dest="cells", help="Cell range e.g. A1:D10 (use with --sheet)")
    r.add_argument("--format", dest="output_format", default="tsv", choices=["tsv", "json"])

    # write
    w = sub.add_parser("write", help="Write to a range")
    w.add_argument("spreadsheet_id")
    w.add_argument("range", nargs="?", default=None, help="e.g. 'Sheet1!A1'")
    w.add_argument("values", help='JSON array of arrays, e.g. \'[["a","b"],["c","d"]]\'')
    add_common_args(w)

    # append
    a = sub.add_parser("append", help="Append rows")
    a.add_argument("spreadsheet_id")
    a.add_argument("range", nargs="?", default=None, help="e.g. 'Sheet1!A:D'")
    a.add_argument("values", help='JSON array of arrays')
    add_common_args(a)

    # clear
    c = sub.add_parser("clear", help="Clear a range")
    c.add_argument("spreadsheet_id")
    c.add_argument("range", nargs="?", default=None, help="Range to clear")
    c.add_argument("--sheet", "-s", help="Sheet name")
    c.add_argument("--cells", "-c", dest="cells", help="Cell range")

    # batch-read
    br = sub.add_parser("batch-read", help="Read multiple ranges")
    br.add_argument("spreadsheet_id")
    br.add_argument("ranges", help='JSON array of range strings')

    # batch-write
    bw = sub.add_parser("batch-write", help="Write to multiple ranges at once")
    bw.add_argument("spreadsheet_id")
    bw.add_argument("data", help='JSON object {"range": [[values]], ...}')
    bw.add_argument("--raw", action="store_true", help="Use RAW valueInputOption")
    bw.add_argument("--auto-type", action="store_true", help="Auto-convert numeric strings")

    # safe-update
    su = sub.add_parser("safe-update", help="Write then clear remaining rows (prevents data loss)")
    su.add_argument("spreadsheet_id")
    su.add_argument("range", nargs="?", default=None, help="Write target range e.g. 'Sheet1!A1'")
    su.add_argument("values", help='JSON array of arrays')
    su.add_argument("--clear-after", required=True, help="Range to clear after writing e.g. 'Sheet1!A50:Z1000'")
    add_common_args(su)

    # find-last-row
    fl = sub.add_parser("find-last-row", help="Find last row with data in a column")
    fl.add_argument("spreadsheet_id")
    fl.add_argument("range", nargs="?", default=None, help="Column range e.g. 'Sheet1!A:A'")
    fl.add_argument("--sheet", "-s", help="Sheet name")
    fl.add_argument("--cells", "-c", dest="cells", help="Column range e.g. A:A")

    # add-sheet
    ash = sub.add_parser("add-sheet", help="Add a new sheet")
    ash.add_argument("spreadsheet_id")
    ash.add_argument("title", help="New sheet name")

    # copy-sheet
    csh = sub.add_parser("copy-sheet", help="Copy a sheet within the spreadsheet")
    csh.add_argument("spreadsheet_id")
    csh.add_argument("source_sheet_id", help="Source sheet ID (numeric)")
    csh.add_argument("--name", help="New name for the copied sheet")

    # rename-sheet
    rsh = sub.add_parser("rename-sheet", help="Rename a sheet")
    rsh.add_argument("spreadsheet_id")
    rsh.add_argument("sheet_id", help="Sheet ID (numeric)")
    rsh.add_argument("new_title", help="New sheet name")

    # delete-sheet
    dsh = sub.add_parser("delete-sheet", help="Delete a sheet")
    dsh.add_argument("spreadsheet_id")
    dsh.add_argument("sheet_id", help="Sheet ID (numeric)")

    # format
    fmt = sub.add_parser("format", help="Apply design preset(s) to a range")
    fmt.add_argument("spreadsheet_id")
    fmt.add_argument("--sheet", "-s", required=True, help="Sheet name")
    fmt.add_argument("--cells", "-c", dest="cells", required=True, help="A1 range e.g. A1:M2")
    fmt.add_argument("--preset", "-p", required=True,
                     help="Preset name(s), comma-separated. e.g. 'header-dark,row-divider'")

    # merge / unmerge
    mg = sub.add_parser("merge", help="Merge cells")
    mg.add_argument("spreadsheet_id")
    mg.add_argument("--sheet", "-s", required=True)
    mg.add_argument("--cells", "-c", dest="cells", required=True, help="A1 range")
    mg.add_argument("--type", default="MERGE_ALL",
                    choices=["MERGE_ALL", "MERGE_COLUMNS", "MERGE_ROWS"])

    um = sub.add_parser("unmerge", help="Unmerge cells")
    um.add_argument("spreadsheet_id")
    um.add_argument("--sheet", "-s", required=True)
    um.add_argument("--cells", "-c", dest="cells", required=True)

    # freeze
    fz = sub.add_parser("freeze", help="Freeze rows/columns")
    fz.add_argument("spreadsheet_id")
    fz.add_argument("--sheet", "-s", required=True)
    fz.add_argument("--rows", type=int, default=0)
    fz.add_argument("--cols", type=int, default=0)

    # auto-resize
    ar = sub.add_parser("auto-resize", help="Auto-fit column widths or row heights")
    ar.add_argument("spreadsheet_id")
    ar.add_argument("--sheet", "-s", required=True)
    ar.add_argument("--dimension", choices=["COLUMNS", "ROWS"], default="COLUMNS")
    ar.add_argument("--start", type=int, default=0, help="0-based start index")
    ar.add_argument("--end", type=int, required=True, help="0-based end index (exclusive)")

    # list-presets
    sub.add_parser("list-presets", help="List available format presets")

    args = parser.parse_args()

    # Commands that consume --sheet/--cells directly (not as A1 range string)
    structural_cmds = {'format', 'merge', 'unmerge', 'freeze', 'auto-resize', 'list-presets'}

    # Build range from --sheet/--cells if provided (value-API commands only)
    if args.command not in structural_cmds:
        if hasattr(args, 'sheet') and args.sheet:
            cells = args.cells if hasattr(args, 'cells') and args.cells else ''
            args.range = f"'{args.sheet}'!{cells}" if cells else f"'{args.sheet}'"
        elif hasattr(args, 'range') and args.range is None and args.command not in ('create', 'info', 'add-sheet', 'copy-sheet', 'rename-sheet', 'delete-sheet', 'batch-read', 'batch-write'):
            parser.error("Either positional range or --sheet is required")

    # Resolve valueInputOption
    vio = 'RAW' if getattr(args, 'raw', False) else 'USER_ENTERED'
    do_at = getattr(args, 'auto_type', False)

    if args.command == "create":
        sheet_names = [s.strip() for s in args.sheets.split(',')] if args.sheets else None
        create_spreadsheet(args.title, sheet_names)
    elif args.command == "info":
        get_info(args.spreadsheet_id)
    elif args.command == "read":
        read_range(args.spreadsheet_id, args.range, args.output_format)
    elif args.command == "write":
        write_range(args.spreadsheet_id, args.range, args.values, vio, do_at)
    elif args.command == "append":
        append_rows(args.spreadsheet_id, args.range, args.values, vio, do_at)
    elif args.command == "clear":
        clear_range(args.spreadsheet_id, args.range)
    elif args.command == "batch-read":
        batch_read(args.spreadsheet_id, args.ranges)
    elif args.command == "batch-write":
        batch_write(args.spreadsheet_id, args.data, vio, do_at)
    elif args.command == "safe-update":
        safe_update(args.spreadsheet_id, args.range, args.values, args.clear_after, vio, do_at)
    elif args.command == "find-last-row":
        find_last_row(args.spreadsheet_id, args.range)
    elif args.command == "add-sheet":
        add_sheet(args.spreadsheet_id, args.title)
    elif args.command == "copy-sheet":
        copy_sheet(args.spreadsheet_id, args.source_sheet_id, args.name)
    elif args.command == "rename-sheet":
        rename_sheet(args.spreadsheet_id, args.sheet_id, args.new_title)
    elif args.command == "delete-sheet":
        delete_sheet(args.spreadsheet_id, args.sheet_id)
    elif args.command == "format":
        format_range(args.spreadsheet_id, args.sheet, args.cells, args.preset)
    elif args.command == "merge":
        merge_cells(args.spreadsheet_id, args.sheet, args.cells, args.type)
    elif args.command == "unmerge":
        unmerge_cells(args.spreadsheet_id, args.sheet, args.cells)
    elif args.command == "freeze":
        freeze_panes(args.spreadsheet_id, args.sheet, args.rows, args.cols)
    elif args.command == "auto-resize":
        auto_resize(args.spreadsheet_id, args.sheet, args.dimension, args.start, args.end)
    elif args.command == "list-presets":
        list_presets()
    else:
        parser.print_help()
