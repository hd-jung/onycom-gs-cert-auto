from __future__ import annotations

import importlib
import json
import tempfile
import time
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(SRC))

import gs_manual_review.pipeline as pipeline_module

pipeline_module = importlib.reload(pipeline_module)
run_review = pipeline_module.run_review


def format_seconds(total_seconds: float) -> str:
    seconds = int(total_seconds)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}시간 {minutes}분 {seconds}초"
    if minutes:
        return f"{minutes}분 {seconds}초"
    return f"{seconds}초"


st.set_page_config(page_title="GS Manual Review", page_icon="📋", layout="wide")

st.title("GS 사용자매뉴얼 검토기")
st.caption("Ollama 로컬 모델로 사용자매뉴얼을 검토하고 GS 결함리포트 엑셀을 생성합니다.")

with st.sidebar:
    st.subheader("실행 환경")
    st.write("프로젝트: `C:/workspace/1. company/4. gs-cert-auto`")
    st.write("모델 서버: `Ollama`")
    st.write("API: `http://127.0.0.1:11434/v1`")
    st.write("기본 모델: `qwen2.5:3b`")
    st.info("Ollama 서버가 먼저 실행 중이어야 합니다.")

company_name = st.text_input("업체명", value="검토대상업체")

uploaded_file = st.file_uploader(
    "사용자매뉴얼 업로드",
    type=["pdf", "md", "txt"],
    help="PDF, Markdown, Text 파일을 업로드할 수 있습니다.",
)

with st.expander("입력/출력 파일"):
    st.write("기준 요구사항: `docs/gs_general_requirements.xlsx`")
    st.write("결함리포트 양식: `docs/gs_defect_report_template.xlsx`")
    st.write("출력: 분석 JSON + 결함리포트 XLSX")

run_button = st.button("분석 시작", type="primary", disabled=uploaded_file is None)

if run_button and uploaded_file is not None:
    suffix = Path(uploaded_file.name).suffix or ".bin"
    with tempfile.TemporaryDirectory(prefix="gs_manual_review_") as temp_dir:
        temp_path = Path(temp_dir)
        manual_path = temp_path / f"manual{suffix}"
        output_path = temp_path / "review_result.xlsx"
        json_path = temp_path / "review_result.json"

        manual_path.write_bytes(uploaded_file.getvalue())

        progress_bar = st.progress(0.0, text="분석 준비 중입니다.")
        status_placeholder = st.empty()
        time_placeholder = st.empty()

        def on_progress(current: int, total: int, item, elapsed_seconds: float) -> None:
            progress_value = current / total if total else 0.0
            avg_seconds = elapsed_seconds / current if current else 0.0
            remaining_seconds = max(total - current, 0) * avg_seconds
            progress_bar.progress(progress_value, text=f"{current}/{total} 항목 분석 완료")
            status_placeholder.info(f"현재 분석 중: {item.number}. {item.category}")
            time_placeholder.caption(
                f"경과 시간: {format_seconds(elapsed_seconds)} / 예상 남은 시간: {format_seconds(remaining_seconds)}"
            )

        try:
            started_at = time.perf_counter()
            run_review(
                manual_path=manual_path,
                output_path=output_path,
                requirements_path=ROOT / "docs" / "gs_general_requirements.xlsx",
                template_path=ROOT / "docs" / "gs_defect_report_template.xlsx",
                company_name=company_name,
                analysis_json_path=json_path,
                progress_callback=on_progress,
            )
            progress_bar.progress(1.0, text="분석이 완료되었습니다.")
            time_placeholder.caption(f"총 소요 시간: {format_seconds(time.perf_counter() - started_at)}")
        except Exception as exc:
            st.error(f"분석 중 오류가 발생했습니다: {exc}")
        else:
            json_data = json.loads(json_path.read_text(encoding="utf-8"))
            missing_count = sum(1 for item in json_data if item.get("status") == "missing")
            found_count = sum(1 for item in json_data if item.get("status") == "found")
            na_count = sum(1 for item in json_data if item.get("status") == "not_applicable")

            st.success("분석이 완료되었습니다.")
            m1, m2, m3 = st.columns(3)
            m1.metric("누락 항목", missing_count)
            m2.metric("충족 항목", found_count)
            m3.metric("비적용", na_count)

            st.subheader("분석 결과 미리보기")
            st.dataframe(json_data, use_container_width=True)

            xlsx_bytes = output_path.read_bytes()
            json_bytes = json_path.read_bytes()

            dl1, dl2 = st.columns(2)
            with dl1:
                st.download_button(
                    label="결과 엑셀 다운로드",
                    data=xlsx_bytes,
                    file_name="gs_defect_report.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            with dl2:
                st.download_button(
                    label="분석 JSON 다운로드",
                    data=json_bytes,
                    file_name="gs_review_result.json",
                    mime="application/json",
                )
