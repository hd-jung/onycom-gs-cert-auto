from __future__ import annotations

from pathlib import Path

from openpyxl import load_workbook

from .types import RequirementItem


def load_requirements(path: Path) -> list[RequirementItem]:
    workbook = load_workbook(path, data_only=True)
    for worksheet in workbook.worksheets:
        detected = _detect_layout(worksheet)
        if detected is None:
            continue
        header_row, number_col, category_col, detail_col, severity_col, criteria_col = detected
        return _read_items(worksheet, header_row, number_col, category_col, detail_col, severity_col, criteria_col)

    raise ValueError("Could not find requirement headers in workbook.")


def _detect_layout(worksheet):
    for row in range(1, worksheet.max_row + 1):
        values = [normalize_cell(worksheet.cell(row=row, column=col).value) for col in range(1, 8)]

        if values[:3] == ["번호", "구분", "세부 내용"]:
            return row, 1, 2, 3, None, None

        if values[:4] == ["번호", "품질특성", "결함 정도", "판단기준"]:
            return row, 1, 2, 4, 3, 4

        if values[:3] == ["번호", "품질특성", "판단기준"]:
            return row, 1, 2, 3, None, None

        if values[:3] == ["번호", "구분", "세부내용"]:
            return row, 1, 2, 3, None, None

    return None


def _read_items(
    worksheet,
    header_row: int,
    number_col: int,
    category_col: int,
    detail_col: int,
    severity_col: int | None,
    criteria_col: int | None,
) -> list[RequirementItem]:
    items: list[RequirementItem] = []
    for row in range(header_row + 1, worksheet.max_row + 1):
        number = worksheet.cell(row=row, column=number_col).value
        category = worksheet.cell(row=row, column=category_col).value
        detail = worksheet.cell(row=row, column=detail_col).value
        if number is None or category is None or detail is None:
            continue
        severity = normalize_cell(worksheet.cell(row=row, column=severity_col).value) if severity_col else "L"
        criteria = normalize_cell(worksheet.cell(row=row, column=criteria_col).value) if criteria_col else ""
        items.append(
            RequirementItem(
                number=int(number),
                category=str(category).strip(),
                detail=str(detail).strip(),
                severity=severity or "L",
                criteria=criteria,
            )
        )
    return items


def normalize_cell(value: object) -> str:
    return str(value).strip() if value is not None else ""
