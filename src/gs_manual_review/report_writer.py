from __future__ import annotations

from copy import copy
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from .types import ReviewResult


DATA_START_ROW = 5
TOTAL_COLUMNS = 17
ROW_HEIGHT = 80


def write_report(template_path: Path, output_path: Path, company_name: str, results: list[ReviewResult]) -> None:
    workbook = load_workbook(template_path)
    worksheet = workbook[workbook.sheetnames[0]]

    update_title(worksheet, company_name)
    clear_existing_rows(worksheet)

    missing_items = [result for result in results if result.status == "missing"]
    for row_index, result in enumerate(missing_items, start=DATA_START_ROW):
        if row_index > DATA_START_ROW:
            copy_row_style(worksheet, DATA_START_ROW, row_index)
        worksheet.row_dimensions[row_index].height = ROW_HEIGHT
        worksheet.cell(row=row_index, column=1, value=row_index - DATA_START_ROW + 1)
        worksheet.cell(row=row_index, column=2, value="시험환경\n모든 OS")
        worksheet.cell(row=row_index, column=3, value=result.summary)
        worksheet.cell(row=row_index, column=4, value=result.severity)
        worksheet.cell(row=row_index, column=5, value="A")
        worksheet.cell(row=row_index, column=6, value="일반적요구사항")
        worksheet.cell(row=row_index, column=7, value=result.description)
        worksheet.cell(row=row_index, column=11, value=datetime.today())

    workbook.save(output_path)


def update_title(worksheet, company_name: str) -> None:
    current = str(worksheet['A1'].value or '')
    if '팀스파르타㈜' in current:
        worksheet['A1'] = current.replace('팀스파르타㈜', company_name)
    elif company_name not in current:
        worksheet['A1'] = f"{company_name} 결함리포트"


def clear_existing_rows(worksheet) -> None:
    for row in range(DATA_START_ROW, worksheet.max_row + 1):
        for col in range(1, TOTAL_COLUMNS + 1):
            worksheet.cell(row=row, column=col, value=None)


def copy_row_style(worksheet, source_row: int, target_row: int) -> None:
    for col in range(1, TOTAL_COLUMNS + 1):
        source = worksheet.cell(row=source_row, column=col)
        target = worksheet.cell(row=target_row, column=col)
        target._style = copy(source._style)
        target.number_format = source.number_format
        target.font = copy(source.font)
        target.fill = copy(source.fill)
        target.border = copy(source.border)
        target.alignment = copy(source.alignment)
        target.protection = copy(source.protection)
    worksheet.row_dimensions[target_row].height = ROW_HEIGHT
