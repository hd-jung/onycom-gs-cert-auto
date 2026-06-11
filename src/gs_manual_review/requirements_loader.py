from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from .types import RequirementItem


def load_requirements(path: Path) -> list[RequirementItem]:
    workbook = load_workbook(path, data_only=True)
    worksheet = workbook[workbook.sheetnames[0]]

    header_row = None
    for row in range(1, worksheet.max_row + 1):
        values = [worksheet.cell(row=row, column=col).value for col in range(1, 5)]
        if values[:3] == ["번호", "구분", "세부 내용"]:
            header_row = row
            break

    if header_row is None:
        raise ValueError("Could not find requirement headers in workbook.")

    items: list[RequirementItem] = []
    for row in range(header_row + 1, worksheet.max_row + 1):
        number = worksheet.cell(row=row, column=1).value
        category = worksheet.cell(row=row, column=2).value
        detail = worksheet.cell(row=row, column=3).value
        if number is None or category is None or detail is None:
            continue
        items.append(
            RequirementItem(
                number=int(number),
                category=str(category).strip(),
                detail=str(detail).strip(),
            )
        )
    return items
