from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RequirementItem:
    number: int
    category: str
    detail: str


@dataclass
class ManualPage:
    page_number: int
    text: str


@dataclass
class ReviewResult:
    requirement_no: int
    category: str
    detail: str
    status: str
    summary: str
    page_references: str
    description: str
    evidence: list[str]
