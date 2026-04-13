#!/usr/bin/env python3
"""Sheet formatting presets and request builders.

Design DNA extracted from BRANCO PL/CF and 月次サマリ:
- Text: #333333 (not pure black)
- Font: Arial, hierarchy 10/11 body, 12/14 section, 18 title
- Currency: [$¥-411]#,##0
- Negatives: red
- Borders: subtle #eeeeee row dividers, MEDIUM #4a4a4a section breaks
"""

import re


def hex_to_color(hex_str):
    """#RRGGBB -> {'red': 0..1, 'green': 0..1, 'blue': 0..1}"""
    h = hex_str.lstrip('#')
    return {
        'red':   int(h[0:2], 16) / 255,
        'green': int(h[2:4], 16) / 255,
        'blue':  int(h[4:6], 16) / 255,
    }


def col_letters_to_index(letters):
    """A->0, B->1, Z->25, AA->26"""
    n = 0
    for c in letters.upper():
        n = n * 26 + (ord(c) - 64)
    return n - 1


def parse_a1_range(a1, sheet_id):
    """Convert 'A1:M2' / 'A1' / 'A:A' / '1:1' to GridRange dict."""
    pattern = re.compile(r'^([A-Z]*)(\d*)(?::([A-Z]*)(\d*))?$', re.IGNORECASE)
    m = pattern.match(a1.strip())
    if not m:
        raise ValueError(f"Invalid A1 range: {a1}")
    c1, r1, c2, r2 = m.groups()
    rng = {'sheetId': sheet_id}
    if c1:
        rng['startColumnIndex'] = col_letters_to_index(c1)
        rng['endColumnIndex'] = col_letters_to_index(c2 or c1) + 1
    if r1:
        rng['startRowIndex'] = int(r1) - 1
        rng['endRowIndex'] = int(r2 or r1)
    return rng


# Color palette
TEXT_BASE = '#333333'
WHITE = '#ffffff'
DARK_GRAY = '#434343'
SECTION_GRAY = '#4a4a4a'
SUBTOTAL_GRAY = '#d9d9d9'
ACCENT_RED = '#cc0000'
WARN_PINK = '#f4cccc'
ROW_DIVIDER = '#eeeeee'
COL_DIVIDER = '#e0e0e0'
BG_LIGHT = '#f5f5f5'

# Number formats
JPY_PATTERN = '[$¥-411]#,##0'
NEG_RED_PATTERN = '#,##0;[Red]-#,##0'
JPY_NEG_RED_PATTERN = '[$¥-411]#,##0;[Red]-[$¥-411]#,##0'


def _cell_format(*, bg=None, fg=None, bold=None, size=None,
                 align=None, valign=None, num_pattern=None, num_type=None):
    """Build userEnteredFormat partial dict."""
    fmt = {}
    if bg is not None:
        fmt['backgroundColor'] = hex_to_color(bg)
    text = {'fontFamily': 'Arial'}
    if fg is not None:
        text['foregroundColor'] = hex_to_color(fg)
    if bold is not None:
        text['bold'] = bold
    if size is not None:
        text['fontSize'] = size
    if len(text) > 1 or size or bold is not None or fg:
        fmt['textFormat'] = text
    if align:
        fmt['horizontalAlignment'] = align
    if valign:
        fmt['verticalAlignment'] = valign
    if num_pattern:
        fmt['numberFormat'] = {'type': num_type or 'NUMBER', 'pattern': num_pattern}
    return fmt


def _repeat_cell(grid_range, fmt, fields):
    return {'repeatCell': {'range': grid_range, 'cell': {'userEnteredFormat': fmt}, 'fields': fields}}


def _border(style, color_hex):
    return {'style': style, 'color': hex_to_color(color_hex)}


# --- Presets ---

def preset_title(grid_range):
    fmt = _cell_format(fg=TEXT_BASE, bold=True, size=18, align='LEFT', valign='MIDDLE')
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(textFormat,horizontalAlignment,verticalAlignment)')]


def preset_header_dark(grid_range):
    fmt = _cell_format(bg=DARK_GRAY, fg=WHITE, bold=True, size=11,
                        align='CENTER', valign='MIDDLE')
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment)')]


def preset_header_accent(grid_range):
    fmt = _cell_format(bg=ACCENT_RED, fg=WHITE, bold=True, size=11,
                        align='CENTER', valign='MIDDLE')
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(backgroundColor,textFormat,horizontalAlignment,verticalAlignment)')]


def preset_section_band(grid_range):
    fmt = _cell_format(bg=SECTION_GRAY, fg=WHITE, bold=True, size=12, align='LEFT')
    reqs = [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(backgroundColor,textFormat,horizontalAlignment)')]
    reqs.append({'updateBorders': {
        'range': grid_range,
        'top': _border('SOLID_MEDIUM', SECTION_GRAY),
    }})
    return reqs


def preset_subtotal_band(grid_range):
    fmt = _cell_format(bg=SUBTOTAL_GRAY, fg=TEXT_BASE, bold=True, size=11)
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(backgroundColor,textFormat)')]


def preset_row_divider(grid_range):
    return [{'updateBorders': {
        'range': grid_range,
        'innerHorizontal': _border('SOLID', ROW_DIVIDER),
        'bottom': _border('SOLID', ROW_DIVIDER),
    }}]


def preset_col_separator(grid_range):
    return [{'updateBorders': {
        'range': grid_range,
        'right': _border('DOUBLE', COL_DIVIDER),
    }}]


def preset_currency_jpy(grid_range):
    fmt = _cell_format(fg=TEXT_BASE, align='RIGHT',
                        num_pattern=JPY_NEG_RED_PATTERN, num_type='CURRENCY')
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(textFormat,horizontalAlignment,numberFormat)')]


def preset_negative_red(grid_range):
    fmt = _cell_format(align='RIGHT', num_pattern=NEG_RED_PATTERN, num_type='NUMBER')
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(horizontalAlignment,numberFormat)')]


def preset_warn_cell(grid_range):
    fmt = _cell_format(bg=WARN_PINK, fg=TEXT_BASE)
    return [_repeat_cell(grid_range, fmt,
        'userEnteredFormat(backgroundColor,textFormat)')]


def preset_text_base(grid_range):
    fmt = _cell_format(fg=TEXT_BASE, size=11)
    return [_repeat_cell(grid_range, fmt, 'userEnteredFormat(textFormat)')]


def preset_clear_format(grid_range):
    return [{'updateCells': {
        'range': grid_range,
        'fields': 'userEnteredFormat',
    }}]


PRESETS = {
    'title': preset_title,
    'header-dark': preset_header_dark,
    'header-accent': preset_header_accent,
    'section-band': preset_section_band,
    'subtotal-band': preset_subtotal_band,
    'row-divider': preset_row_divider,
    'col-separator': preset_col_separator,
    'currency-jpy': preset_currency_jpy,
    'negative-red': preset_negative_red,
    'warn-cell': preset_warn_cell,
    'text-base': preset_text_base,
    'clear': preset_clear_format,
}


def build_requests(preset_names, grid_range):
    """Compose multiple presets onto the same range."""
    reqs = []
    for name in preset_names:
        if name not in PRESETS:
            raise ValueError(f"Unknown preset: {name}. Available: {sorted(PRESETS)}")
        reqs.extend(PRESETS[name](grid_range))
    return reqs


def freeze_request(sheet_id, rows=0, cols=0):
    return [{'updateSheetProperties': {
        'properties': {
            'sheetId': sheet_id,
            'gridProperties': {'frozenRowCount': rows, 'frozenColumnCount': cols},
        },
        'fields': 'gridProperties.frozenRowCount,gridProperties.frozenColumnCount',
    }}]


def merge_request(grid_range, merge_type='MERGE_ALL'):
    return [{'mergeCells': {'range': grid_range, 'mergeType': merge_type}}]


def unmerge_request(grid_range):
    return [{'unmergeCells': {'range': grid_range}}]


def auto_resize_request(sheet_id, dimension, start_index, end_index):
    return [{'autoResizeDimensions': {
        'dimensions': {
            'sheetId': sheet_id,
            'dimension': dimension,
            'startIndex': start_index,
            'endIndex': end_index,
        },
    }}]
