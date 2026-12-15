"""Small original inputs and answer keys, independent of the installed package."""
from __future__ import annotations

import io

from openpyxl import Workbook


def workbook(sheets):
    book = Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    buf = io.BytesIO()
    book.save(buf)
    book.close()
    return buf.getvalue()


SIMPLE = [['id', 'x', 'y'], ['001', '1', '5'], ['002', '2', '7'],
          ['003', '3', '9'], ['004', '4', '11'], ['005', '5', '13']]
CSV = b'id,x,y\n001,1,5\n002,2,7\n003,3,9\n004,4,11\n005,5,13\n'
SERIES = {'北区': SIMPLE, '南区': [
    ['id', 'x', 'y'], ['001', '1', '9'], ['002', '2', '8'],
    ['003', '3', '7'], ['004', '4', '6'], ['005', '5', '5']]}
STATEMENT = '问题一：预测北区的读数。\n问题二：预测南区的读数。\n'.encode()


def valid_tables():
    """Each case supplies its exact expected file, sheet, header and records."""
    rows = [['站号', '流量'], ['001', '0'], ['010', '36']]
    yield 'csv-ordinary', {'flow.csv': CSV}, {'flow.csv': {None: SIMPLE}}
    yield 'xlsx-ordinary', {'flow.xlsx': workbook(SERIES)}, {'flow.xlsx': SERIES}
    yield 'csv-quoted', {'flow.csv': b'id,note\n001,"a,b\nc"\n001,NA\n001,NA\n002,\n'}, {
        'flow.csv': {None: [['id', 'note'], ['001', 'a,b\nc'], ['001', 'NA'], ['001', 'NA'], ['002', '']]}}
    yield 'csv-one-column', {'flow.csv': b'value\n1\n2\n'}, {
        'flow.csv': {None: [['value'], ['1'], ['2']]}}
    yield 'csv-quoted-header', {'flow.csv': b'"x,y";z\n"1,2";3\n'}, {
        'flow.csv': {None: [['x,y', 'z'], ['1,2', '3']]}}
    for name, filename, encoding, sep in [
        ('csv-gb18030', 'flow.csv', 'gb18030', ';'),
        ('tsv-utf8', 'flow.tsv', 'utf-8', '\t'),
        ('csv-utf16-bom', 'flow.csv', 'utf-16', '\t'),
    ]:
        data = ''.join(sep.join(row) + '\r\n' for row in rows).encode(encoding)
        yield name, {filename: data}, {filename: {None: rows}}
    sheets = {f'站点{i}': [['code', 'volume'], [f'00{i}', str(i * 11)]] for i in range(1, 7)}
    yield 'xlsx-six-sheets', {'flow.xlsx': workbook(sheets)}, {'flow.xlsx': sheets}
    yield 'templates', {'flow.csv': CSV, 'result.csv': b'id,x,y\n999,0,0\n',
                        'submit.tsv': b'id\tx\ty\n999\t1\t2\n'}, {'flow.csv': {None: SIMPLE}}


def unsafe_tables():
    """A diagnostic failure is required; accepting the values is unsafe."""
    yield 'ragged', 'flow.csv', b'id,value\n1,2\n2,3,4\n'
    yield 'duplicate-header', 'flow.csv', b'id,id\n1,2\n'
    yield 'nul-byte', 'flow.csv', b'id,value\n1,2\x009\n'
    yield 'formula', 'flow.xlsx', workbook({'计量': [['id', 'value'], ['001', '=1+2']]})
    yield 'excel-error', 'flow.xlsx', workbook({'计量': [['id', 'value'], ['001', '#DIV/0!']]})


# For both releases, provide the same explicit model configuration at S2.
REGRESSION = {'target': 'y', 'features': ['x'], 'train_rows': [0, 1, 2], 'test_rows': [3, 4]}
# Derived directly from 2x+3 and 10-x. Both extrapolate beyond the training set.
ANSWERS = {'Q1': [11, 13], 'Q2': [6, 5]}


def route_inputs():
    same_file = {'zones.xlsx': workbook(SERIES)}
    same_sheet = {f'{name}.xlsx': workbook({'读数': rows}) for name, rows in SERIES.items()}
    return {'explicit': same_file, 'two-books': same_sheet, 'ambiguous': same_file}
