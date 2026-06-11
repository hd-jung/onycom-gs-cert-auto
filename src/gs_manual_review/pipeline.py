from __future__ import annotations

import json
import re
import time
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from .manual_parser import parse_manual
from .model_client import ModelClient
from .requirements_loader import load_requirements
from .types import ManualPage, RequirementItem, ReviewResult


TOKEN_RE = re.compile(r"[0-9A-Za-z가-힣]{2,}")


def run_review(
    manual_path: Path,
    output_path: Path,
    requirements_path: Path,
    template_path: Path,
    company_name: str,
    analysis_json_path: Path,
    limit: int = 0,
    progress_callback: Callable[[int, int, RequirementItem, float], None] | None = None,
) -> None:
    requirements = load_requirements(requirements_path)
    if limit > 0:
        requirements = requirements[:limit]

    manual_pages = parse_manual(manual_path)
    client = ModelClient()

    results: list[ReviewResult] = []
    total = len(requirements)
    started_at = time.perf_counter()
    for index, item in enumerate(requirements, start=1):
        print(f"[{index}/{total}] Reviewing requirement {item.number}: {item.category}")
        results.append(review_requirement(client, item, manual_pages))
        if progress_callback is not None:
            elapsed_seconds = time.perf_counter() - started_at
            progress_callback(index, total, item, elapsed_seconds)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    analysis_json_path.parent.mkdir(parents=True, exist_ok=True)
    analysis_json_path.write_text(
        json.dumps([asdict(result) for result in results], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    from .report_writer import write_report
    write_report(template_path, output_path, company_name, results)


def review_requirement(client: ModelClient, item: RequirementItem, manual_pages: list[ManualPage]) -> ReviewResult:
    relevant_pages = select_relevant_pages(item, manual_pages)
    prompt = build_prompt(item, relevant_pages, len(manual_pages))
    response = client.analyze_requirement(prompt)

    status = str(response.get("status", "missing")).strip().lower()
    if status not in {"missing", "found", "not_applicable"}:
        status = "missing"

    summary = clean_text(response.get("summary")) or item.category
    page_references = clean_text(response.get("page_references")) or format_page_references(relevant_pages)
    description = clean_text(response.get("description")) or item.detail
    evidence = [str(value).strip() for value in response.get("evidence", []) if str(value).strip()]

    return ReviewResult(
        requirement_no=item.number,
        category=item.category,
        detail=item.detail,
        status=status,
        summary=summary,
        page_references=page_references,
        description=description,
        evidence=evidence,
    )


def select_relevant_pages(item: RequirementItem, manual_pages: list[ManualPage], limit: int = 6) -> list[ManualPage]:
    if len(manual_pages) <= limit:
        return manual_pages

    query_tokens = set(TOKEN_RE.findall(f"{item.category} {item.detail}"))
    scored: list[tuple[int, int, ManualPage]] = []
    for page in manual_pages:
        page_tokens = set(TOKEN_RE.findall(page.text))
        scored.append((len(query_tokens & page_tokens), -page.page_number, page))

    top_pages = [page for _, _, page in sorted(scored, reverse=True)[:limit]]
    top_pages.sort(key=lambda page: page.page_number)
    return top_pages


def build_prompt(item: RequirementItem, relevant_pages: list[ManualPage], total_pages: int) -> str:
    excerpt = "\n\n".join(f"[page {page.page_number}]\n{page.text[:3000]}" for page in relevant_pages)
    return f"""
다음은 GS 일반적 요구사항 기준으로 사용자매뉴얼의 누락 여부를 판단하는 작업이다.

[판단 대상 요구사항]
- 번호: {item.number}
- 구분: {item.category}
- 세부 내용: {item.detail}

[입력 매뉴얼 정보]
- 전체 페이지 수: {total_pages}
- 관련 가능성이 높은 페이지 발췌:

{excerpt}

[판단 규칙]
1. 매뉴얼에 해당 정보가 충분히 있으면 status를 \"found\"로 둔다.
2. 정보가 없거나 매우 불충분하면 status를 \"missing\"으로 둔다.
3. 제품 성격상 적용 대상이 아니면 status를 \"not_applicable\"로 둔다.
4. page_references는 `p.3`, `p.5~7`, `p.2, p.8` 형식을 사용한다.
5. summary는 결함요약 칸에 바로 들어갈 짧은 문장이다.
6. description은 첫 줄에 `[사용자설명서 p.x]` 형식의 페이지 표기를 포함하고, 이후 왜 누락인지 또는 어떤 정보가 있는지 설명한다.
7. evidence는 근거 문장 목록이다.
8. JSON만 반환한다.

[반환 JSON]
{{
  \"status\": \"missing|found|not_applicable\",
  \"summary\": \"string\",
  \"page_references\": \"string\",
  \"description\": \"string\",
  \"evidence\": [\"string\"]
}}
""".strip()


def format_page_references(pages: list[ManualPage]) -> str:
    numbers = sorted({page.page_number for page in pages})
    if not numbers:
        return ""

    ranges: list[str] = []
    start = end = numbers[0]
    for number in numbers[1:]:
        if number == end + 1:
            end = number
            continue
        ranges.append(f"p.{start}" if start == end else f"p.{start}~{end}")
        start = end = number
    ranges.append(f"p.{start}" if start == end else f"p.{start}~{end}")
    return ", ".join(ranges)


def clean_text(value: object) -> str:
    return str(value).strip() if value is not None else ""
