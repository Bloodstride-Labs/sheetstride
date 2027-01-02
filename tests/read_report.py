import sys
from openpyxl import load_workbook
sheet=load_workbook(sys.argv[1]).active
assert sheet.tables['DataTable'].ref == 'A1:E3'
assert sheet.freeze_panes=='A2'
assert sheet['A2'].value=='East' and sheet['C3'].value==-3

from io import BytesIO
from pathlib import Path
import json
import subprocess

def render(payload):
    root = Path(__file__).resolve().parents[1]
    script = """
    import {run} from './tools/report.mjs'
    import {readFileSync} from 'node:fs'
    process.stdout.write(run(JSON.parse(readFileSync(0,'utf8'))))
    """
    return BytesIO(subprocess.check_output(['node', '--input-type=module', '-e', script],
                                            cwd=root, input=json.dumps(payload).encode()))


typed = load_workbook(render({
    'types': {'account': 'text', 'units': 'integer', 'price': 'decimal'},
    'groups': [{'account': '12345', 'units': 12, 'price': '3.25'},
               {'price': None, 'units': -1, 'account': '00123'}]
})).active
assert list(typed.values)[0] == ('account', 'units', 'price')
assert typed['A2'].value == '12345' and typed['A2'].data_type == 's'
assert typed['A3'].value == '00123' and typed['B3'].value == -1
assert typed['B2'].data_type == typed['C2'].data_type == 'n'
assert typed['C2'].value == 3.25 and typed['C3'].value in ('', None)

book = load_workbook(render({'sheets': [
    {'name': 'R&D', 'groups': [{'region': 'East', 'total': 2}]},
    {'name': 'Details', 'types': {'id': 'text'}, 'groups': [{'id': '123'}, {'id': '002'}]},
    {'name': 'Empty', 'columns': ['ID', 'Count'], 'groups': []}]}))
assert book.sheetnames == ['R&D', 'Details', 'Empty']
assert book['R&D'].tables['DataTable'].ref == 'A1:B2'
assert book['Details'].tables['DataTable2'].ref == 'A1:A3'
assert book['Details']['A2'].value == '123'
assert book['Empty'].tables['DataTable3'].ref == 'A1:B1'

identifiers = load_workbook(render({'sheets': [
    {'name': 'Text', 'types': {'id': 'text'}, 'groups': [{'id': '12345', 'region': 'East'}]},
    {'name': 'Integer', 'types': {'id': 'integer'}, 'groups': [{'region': 'West', 'id': '12345'}]}
]}))
text_sheet = identifiers['Text']
integer_sheet = identifiers['Integer']
assert next(text_sheet.values) == ('id', 'region')
assert next(integer_sheet.values) == ('region', 'id')
assert text_sheet['A2'].value == '12345' and text_sheet['A2'].data_type == 's'
assert integer_sheet['B2'].value == 12345 and integer_sheet['B2'].data_type == 'n'

split = load_workbook(render({
    'partition': {'by': 'team', 'rowsPerSheet': 2}, 'types': {'id': 'text'},
    'groups': [{'team': 'A/B', 'id': '123'}, {'id': '012', 'team': '007'},
               {'team': 'A/B', 'id': '002'}, {'team': 'A/B', 'id': '003'}]}))
assert split.sheetnames == ['Index', 'Part 1', 'Part 2', 'Part 3']
assert list(split['Index'].values)[1:] == [('A/B', 'Part 1', 2), ('A/B', 'Part 2', 1), ('007', 'Part 3', 1)]
assert list(split['Part 1'].values)[1:] == [('A/B', '123'), ('A/B', '002')]
assert split['Part 3']['B2'].value == '012'

source = {'fields': [{'key': 'id', 'label': 'Order'}, {'key': 'qty', 'label': 'Units', 'optional': True}],
          'groups': [{'secret': 'omit-this', 'qty': 0, 'id': '001'}, {'id': '002', 'secret': 'omit-this'}]}

selected = load_workbook(render({**source, 'types': {'Order': 'text', 'Units': 'integer'}})).active
assert list(selected.values)[0] == ('Order', 'Units')
assert selected['A2'].value == '001' and selected['B2'].value == 0
assert selected['A3'].value == '002' and selected['B3'].value in (None, '')
assert selected.max_column == 2

from datetime import date

# Check the serialized workbook with a reader independent of the writer.
centuries = load_workbook(render({
    'types': {'day':'date'},
    'groups': [{'day':d} for d in ('1900-02-28','1900-03-01','2000-02-29','2100-03-01')]
})).active
days = [centuries.cell(i,1) for i in range(2,6)]
assert [cell.value for cell in days] == [
    date(1900,2,28), date(1900,3,1), date(2000,2,29), date(2100,3,1)]
assert all(cell.data_type == 'd' for cell in days)
assert (days[1].value - days[0].value).days == 1

typed_book = load_workbook(render({'types': {'day': 'date', 'paid':'boolean'}, 'groups': [
    {'day':'2024-02-29', 'paid':False}, {'day':None, 'paid':True}]}))
typed_sheet = typed_book.active
assert typed_sheet['A2'].value == date(2024, 2, 29) and typed_sheet['A2'].data_type == 'd'
assert typed_sheet['B2'].value is False and typed_sheet['B3'].value is True
assert typed_sheet['B2'].data_type == 'b'

payload = {'groupBy':'area','sum':'units','groups':[
    {'area':'East','units':'9007199254740993'}, {'area':'West','units':None},
    {'area':'East','units':2}, {'area':'North','units':-1}, {'area':'North','units':1}]}
book = load_workbook(render(payload))
assert book.sheetnames == ['Summary','Group 1','Group 2','Group 3']
assert book['Summary']['E2'].value == '9007199254740995'
assert book['Summary']['E3'].value in (None,'')
assert book['Summary']['E4'].value == '0'
assert book['Group 1']['B3'].value == 2
