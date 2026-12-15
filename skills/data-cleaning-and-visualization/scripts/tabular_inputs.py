"""One table dialect for preflight, diagnostics and loss-preserving import."""
from __future__ import annotations

import codecs
import csv
import math
from itertools import islice
from pathlib import Path


def _encodings(path: Path) -> tuple[str, ...]:
    with path.open('rb') as stream:
        prefix = stream.read(4)
    if prefix.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        raise ValueError(f'{path.name}: convert UTF-32 to UTF-8 before import')
    if prefix.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return ('utf-16',)
    if prefix.startswith(codecs.BOM_UTF8):
        return ('utf-8-sig',)
    return ('utf-8', 'gb18030')


def _delimiter(handle, path: Path) -> str:
    if path.suffix.lower() == '.tsv':
        return '\t'
    # Look only at the first logical record. Trying csv.reader separately
    # for each separator treats quotes after a *different* separator as text,
    # so e.g. id,"price, USD; gross" appears to contain a field boundary at ";".
    choices = set()
    quoted, at_start = False, True
    for line in handle:
        i = 0
        while i < len(line):
            ch = line[i]
            if quoted:
                if ch == '"':
                    if line.startswith('""', i):
                        i += 1  # escaped quote within the field
                    else:
                        quoted = False
            elif ch in ',\t;':
                choices.add(ch)
                at_start = True
            else:
                quoted = at_start and ch == '"'
                at_start = False
            i += 1
        if not quoted:
            break
    handle.seek(0)
    if len(choices) > 1:
        raise ValueError(f'{path.name}: ambiguous delimiter in header; quote fields or use an explicit reader')
    return next(iter(choices), ',')


def read_delimited(path: Path, *, limit: int | None = None) -> tuple[list[list[str]], dict]:
    """Read up to limit observations plus the header. None reads the whole file."""
    for encoding in _encodings(path):
        try:
            with path.open(encoding=encoding, newline='') as handle:
                sep = _delimiter(handle, path)
                reader = csv.reader(handle, delimiter=sep, strict=True)
                rows = list(reader if limit is None else islice(reader, limit + 1))
        except UnicodeDecodeError:
            continue
        except csv.Error as exc:
            raise ValueError(f'{path.name}: malformed delimited text: {exc}') from exc
        if not rows or not rows[0]:
            raise ValueError(f'{path.name}: empty table or missing header')
        for index, row in enumerate(rows):
            if any('\x00' in field for field in row):
                raise ValueError(f'{path.name}: NUL in record {index + 1}; verify the text encoding')
            if not row:
                rows[index] = [''] * len(rows[0])
        return rows, {'encoding': encoding, 'delimiter': sep}
    raise ValueError(f'{path.name}: unsupported text encoding or invalid byte sequence')


def inspect_tabular_text(path: Path) -> dict | None:
    """Conservative TXT probe. Uncertain inputs retain their document role."""
    try:
        with path.open('rb') as source:
            if b'\t' not in source.read(8192):
                return None
        rows, parsing = read_delimited(path, limit=20)
    except (OSError, ValueError):
        return None
    header = [field.strip() for field in rows[0]]
    if (parsing['delimiter'] != '\t' or len(header) < 2 or len(rows) < 3
            or not all(header) or len(set(header)) != len(header)
            or not any(c.isalpha() for field in header for c in field)
            or any(len(row) != len(header) for row in rows[1:])):
        return None
    # A numbered list of questions is not sufficient. Look beyond the first column.

    def numeric(values):
        try:
            return all(math.isfinite(float(x)) for x in values)
        except ValueError:
            return False

    if not any(numeric(col) for col in islice(zip(*rows[1:]), 1, None)):
        return None
    return {'path': path.as_posix(), 'ext': '.txt', 'readable': True,
            'encoding': parsing['encoding'], 'sep': '\t', 'sample_cols': rows[0],
            'rows_sampled': len(rows) - 1, 'cols': len(header), 'errors': [],
            'warnings': ['TXT 样本符合制表符数据表结构。请对照题面核对字段与用途。']}


def _spreadsheet(path: Path) -> tuple[list[dict], list[str]]:
    sheets, warnings = [], []
    if path.suffix.lower() == '.xlsx':
        from openpyxl import load_workbook
        book = load_workbook(path, data_only=False)
        try:
            for sheet in book.worksheets:
                first = next(sheet.iter_rows(max_row=1, values_only=True), ())
                sheets.append({'name': sheet.title, 'rows': sheet.max_row, 'cols': sheet.max_column,
                               'sample_cols': ['' if v is None else str(v) for v in first]})
                if sheet.merged_cells.ranges:
                    warnings.append(f'{sheet.title}: 合并单元格需核对表头并使用专用读取代码。')
                if sheet.sheet_state != 'visible':
                    warnings.append(f'{sheet.title}: 隐藏工作表，请确认是否属于本题样本。')
        finally:
            book.close()
    else:
        import xlrd
        with xlrd.open_workbook(str(path), on_demand=True) as book:
            for sheet in book.sheets():
                first = sheet.row_values(0) if sheet.nrows else []
                sheets.append({'name': sheet.name, 'rows': sheet.nrows, 'cols': sheet.ncols,
                               'sample_cols': [str(v) for v in first]})
    return sheets, warnings


def inspect_table(path: Path) -> dict:
    """Preview without pandas' type inference, NA aliases or header renaming."""
    info = {'path': path.as_posix(), 'ext': path.suffix.lower(), 'readable': False,
            'warnings': [], 'errors': []}
    try:
        if info['ext'] in {'.xlsx', '.xls'}:
            info['sheets'], info['warnings'] = _spreadsheet(path)
        else:
            rows, parsing = read_delimited(path, limit=20)
            info.update(encoding=parsing['encoding'], sep=parsing['delimiter'], sample_cols=rows[0],
                        rows_sampled=len(rows) - 1, cols=len(rows[0]))
            if len(rows) == 1:
                info['warnings'].append('只读到表头，未发现数据行。')
        info['readable'] = True
    except Exception as exc:
        info['errors'].append(f'{type(exc).__name__}: {exc}')
    return info
