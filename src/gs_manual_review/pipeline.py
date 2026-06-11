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
STYLE_VERSIONS = {"1.0", "1.1"}


def run_review(
    manual_path: Path,
    output_path: Path,
    requirements_path: Path,
    template_path: Path,
    company_name: str,
    analysis_json_path: Path,
    model: str | None = None,
    style_version: str = "1.1",
    limit: int = 0,
    progress_callback: Callable[[int, int, RequirementItem, float], None] | None = None,
) -> None:
    if style_version not in STYLE_VERSIONS:
        style_version = "1.1"

    requirements = load_requirements(requirements_path)
    if limit > 0:
        requirements = requirements[:limit]

    manual_pages = parse_manual(manual_path)
    client = ModelClient(model=model)

    results: list[ReviewResult] = []
    total = len(requirements)
    started_at = time.perf_counter()
    for index, item in enumerate(requirements, start=1):
        print(f"[{index}/{total}] Reviewing requirement {item.number}: {item.category}")
        results.append(review_requirement(client, item, manual_pages, style_version=style_version))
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


def review_requirement(
    client: ModelClient,
    item: RequirementItem,
    manual_pages: list[ManualPage],
    style_version: str = "1.1",
) -> ReviewResult:
    relevant_pages = select_relevant_pages(item, manual_pages)
    prompt = build_prompt(item, relevant_pages, len(manual_pages), style_version=style_version)
    response = client.analyze_requirement(prompt)

    status = str(response.get("status", "missing")).strip().lower()
    if status not in {"missing", "found", "not_applicable"}:
        status = "missing"

    summary = clean_text(response.get("summary")) or item.category
    page_references = clean_text(response.get("page_references")) or format_page_references(relevant_pages)
    description = clean_text(response.get("description")) or item.detail
    evidence = [str(value).strip() for value in response.get("evidence", []) if str(value).strip()]

    summary, description = apply_style_version(item, status, summary, description, style_version)

    return ReviewResult(
        requirement_no=item.number,
        category=item.category,
        detail=item.detail,
        severity=normalize_severity(item.severity),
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


def build_prompt(item: RequirementItem, relevant_pages: list[ManualPage], total_pages: int, style_version: str = "1.1") -> str:
    excerpt = "\n\n".join(f"[page {page.page_number}]\n{page.text[:3000]}" for page in relevant_pages)
    style_rules = get_style_rules(style_version)
    required_severity = normalize_severity(item.severity)
    judgment_basis = item.criteria or item.detail
    return f"""
다음은 GS 일반적 요구사항 기준으로 사용자매뉴얼의 누락 여부를 판단하는 작업이다.
반드시 한국어로만 답하고, 중국어/영어/일본어 문장을 섞지 말라.
추측하지 말고, 제공된 매뉴얼 내용에 근거한 사실만 쓰라.
JSON 외의 설명은 절대 출력하지 말라.
응답 문체 버전은 {style_version}이다.
기준 문서에 명시된 결함 정도를 그대로 따르라.

[판단 대상 요구사항]
- 번호: {item.number}
- 구분: {item.category}
- 세부 내용: {item.detail}
- 기준 결함 정도: {required_severity}
- 판단 기준: {judgment_basis}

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
6. description은 `[사용자설명서 p.x]` 형식의 페이지 표기를 포함하고, 확인된 사실만 간단히 적는다. 설명문, 추론문, 판단문은 쓰지 않는다.
7. evidence는 근거 문장 목록이다.
8. summary, page_references, description, evidence의 문자열 값은 모두 한국어로 작성한다.
9. missing으로 판단되면 결함 정도는 반드시 기준 결함 정도와 같아야 한다.
10. JSON만 반환한다.

[문체 규칙]
{style_rules}

[반환 JSON]
{{
  \"status\": \"missing|found|not_applicable\",
  \"severity\": \"H|M|L\",
  \"summary\": \"string\",
  \"page_references\": \"string\",
  \"description\": \"string\",
  \"evidence\": [\"string\"]
}}
""".strip()


def get_style_rules(style_version: str) -> str:
    if style_version == "1.1":
        return """
- summary는 짧은 명사형 결함명으로 작성한다.
- summary 예시: "제품 설명서 누락", "제품설명서 내 사용 모델의 세부 정보 누락"
- description은 한 문장으로 끝내고, 가능한 한 "없음." 또는 "누락됨." 형태로 마무리한다.
- description 예시: "제품 설명서의 제공 여부에 대한 정보가 없음."
- description 예시: "사용 모델의 세부 정보가 기재되어 있지 않음."
- 불필요한 배경 설명, 추측, 장황한 해설을 쓰지 않는다.
""".strip()

    return """
- 기존 스타일을 유지한다.
- summary는 결함요약 칸에 바로 들어갈 짧은 문장이다.
- description은 첫 줄에 `[사용자설명서 p.x]` 형식의 페이지 표기를 포함하고, 이후 왜 누락인지 또는 어떤 정보가 있는지 설명한다.
- 필요하면 비교적 자세하게 설명하되, 판단 근거는 매뉴얼 텍스트에만 둔다.
""".strip()


def apply_style_version(
    item: RequirementItem,
    status: str,
    summary: str,
    description: str,
    style_version: str,
) -> tuple[str, str]:
    if style_version != "1.1" or status != "missing":
        return summary, description

    normalized_summary = normalize_missing_summary(item, summary)
    normalized_description = normalize_missing_description(item, description)
    return normalized_summary, normalized_description


def normalize_missing_summary(item: RequirementItem, fallback_summary: str) -> str:
    text = f"{item.category} {item.detail}"
    cleaned = fallback_summary.strip()
    if cleaned and len(cleaned) <= 30 and "누락" in cleaned:
        return cleaned
    if "모델" in text:
        return "제품설명서 내 사용 모델의 세부 정보 누락"
    if "설명서" in text or "매뉴얼" in text:
        return "제품 설명서 누락"

    if cleaned:
        return cleaned
    return "제품 설명서 누락"


def normalize_missing_description(item: RequirementItem, fallback_description: str) -> str:
    text = f"{item.category} {item.detail}"
    cleaned = fallback_description.strip()
    if cleaned and len(cleaned) <= 40 and ("없음" in cleaned or "누락" in cleaned):
        return simplify_fact_sentence(cleaned)
    if "모델" in text:
        return "사용 모델의 세부 정보가 기재되어 있지 않음."
    if "설명서" in text or "매뉴얼" in text:
        return "제품 설명서의 제공 여부에 대한 정보가 없음."

    if cleaned:
        return simplify_fact_sentence(cleaned)
    return "관련 정보가 없음."


def simplify_fact_sentence(text: str) -> str:
    sentence = text.strip().rstrip(".。")
    separators = [",", "그리고", "하지만", "때문에", "따라서", "그래서", "그러나", "해당", "이로 인해"]
    for separator in separators:
        if separator in sentence:
            sentence = sentence.split(separator, 1)[0].strip()
    if not sentence:
        return "관련 정보가 없음."
    if not sentence.endswith("."):
        sentence += "."
    return sentence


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


def normalize_severity(value: object) -> str:
    severity = str(value).strip().upper() if value is not None else "L"
    if severity not in {"H", "M", "L"}:
        return "L"
    return severity
