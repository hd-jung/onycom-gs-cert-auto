from __future__ import annotations

import argparse
from datetime import datetime
import re
from pathlib import Path

from gs_manual_review.pipeline import run_review


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Review a user manual against GS requirements and create a defect report workbook."
    )
    parser.add_argument("--manual", required=True, help="Path to the input manual (.pdf, .md, .txt)")
    parser.add_argument("--output", required=True, help="Path to the output defect report workbook")
    parser.add_argument("--requirements", default="docs/gs_general_requirements_v1.1.xlsx")
    parser.add_argument("--template", default="docs/gs_defect_report_template.xlsx")
    parser.add_argument("--company", default="검토대상업체")
    parser.add_argument("--model", default="", help="Ollama/OpenAI-compatible model name to use")
    parser.add_argument("--style-version", default="1.0", choices=["1.0", "1.1"], help="Report wording style version")
    parser.add_argument("--analysis-json", default="")
    parser.add_argument("--limit", type=int, default=0, help="Process only the first N requirements for quick testing")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    output_path = build_output_path(Path(args.output), args.company)
    analysis_json = Path(args.analysis_json) if args.analysis_json else output_path.with_suffix(".json")

    run_review(
        manual_path=Path(args.manual),
        output_path=output_path,
        requirements_path=Path(args.requirements),
        template_path=Path(args.template),
        company_name=args.company,
        analysis_json_path=analysis_json,
        model=args.model or None,
        style_version=args.style_version,
        limit=args.limit,
    )
    print(f"Saved workbook to {output_path}")
    print(f"Saved analysis JSON to {analysis_json}")
    return 0


def build_output_path(path: Path, company_name: str) -> Path:
    company_slug = sanitize_filename(company_name)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = path.suffix or ".xlsx"
    return path.with_name(f"{company_slug}_{timestamp}{suffix}")


def sanitize_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip()
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned or "검토대상업체"
