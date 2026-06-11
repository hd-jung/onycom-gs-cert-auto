from __future__ import annotations

import json
import os
import re
import tempfile
import time
from datetime import datetime
from pathlib import Path

import streamlit as st

from .model_client import list_available_models
from .pipeline import run_review


def format_seconds(total_seconds: float) -> str:
    seconds = int(total_seconds)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}시간 {minutes}분 {seconds}초"
    if minutes:
        return f"{minutes}분 {seconds}초"
    return f"{seconds}초"


def timestamp_suffix() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def sanitize_filename(value: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip()
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned or "검토대상업체"


@st.cache_data(ttl=30)
def get_available_models(refresh_nonce: int = 0) -> list[str]:
    return list_available_models()


def render_review_app(
    root: Path,
    *,
    show_project_info: bool = True,
    show_input_output_files: bool = True,
    default_model_name: str = "qwen2.5:7b",
    default_requirements_name: str = "gs_general_requirements_v1.1.xlsx",
    release_version: str = "1.1",
    page_caption: str = "Ollama 로컬 모델로 사용자매뉴얼을 검토하고 GS 결함리포트 엑셀을 생성합니다.",
    page_title: str = "GS 사용자매뉴얼 검토기",
) -> None:
    st.set_page_config(page_title="GS Manual Review", page_icon="📋", layout="wide")

    st.title(f"{page_title} v{release_version}")
    st.caption(page_caption)
    st.caption(f"현재 릴리스: v{release_version}")

    with st.sidebar:
        st.subheader("실행 환경")
        if show_project_info:
            st.write(f"프로젝트: `{root}`")
        st.write("모델 서버: `Ollama`")
        st.write("API: `http://127.0.0.1:11434/v1`")

        default_model = os.getenv("LLM_MODEL", default_model_name)
        if "model_list_nonce" not in st.session_state:
            st.session_state.model_list_nonce = 0
        if "custom_model_name" not in st.session_state:
            st.session_state.custom_model_name = default_model
        if "style_version" not in st.session_state:
            st.session_state.style_version = "1.1"

        selection_mode = st.radio(
            "모델 선택 방식",
            options=("목록에서 선택", "직접 입력"),
            horizontal=True,
        )

        if st.button("모델 목록 새로고침"):
            st.session_state.model_list_nonce += 1
            get_available_models.clear()
            st.rerun()

        available_models = get_available_models(st.session_state.model_list_nonce)
        model_options = list(available_models)
        if default_model not in model_options:
            model_options.insert(0, default_model)
        if not model_options:
            model_options = [default_model]

        if selection_mode == "목록에서 선택":
            selected_model = st.selectbox(
                "모델 선택",
                options=model_options,
                index=model_options.index(default_model) if default_model in model_options else 0,
            )
            if available_models:
                st.caption("Ollama `/models` 응답에서 가져온 목록입니다.")
            else:
                st.caption("모델 목록을 불러오지 못해 기본 모델만 표시합니다.")
        else:
            selected_model = st.text_input(
                "모델 이름 직접 입력",
                value=st.session_state.custom_model_name,
                help="Ollama 목록에 없는 모델도 직접 입력할 수 있습니다.",
            ).strip()
            if not selected_model:
                selected_model = default_model
            st.session_state.custom_model_name = selected_model
            st.caption("직접 입력한 모델명을 그대로 사용합니다.")

        st.success(f"선택된 모델: `{selected_model}`")

        style_version = st.radio(
            "리포트 문체 버전",
            options=("1.0", "1.1"),
            index=1 if st.session_state.style_version == "1.1" else 0,
            horizontal=True,
            help="1.0은 기존 문체, 1.1은 더 짧고 통일된 문체입니다.",
        )
        st.session_state.style_version = style_version
        if style_version == "1.1":
            st.caption("1.1은 예: `제품 설명서 누락`, `제품 설명서의 제공 여부에 대한 정보가 없음.` 문체를 사용합니다.")
        else:
            st.caption("1.0은 기존 스타일을 유지합니다.")

        st.write(f"기본 모델: `{default_model}`")
        st.info("Ollama 서버가 먼저 실행 중이어야 합니다.")

    company_name = st.text_input("업체명", value="검토대상업체")

    uploaded_file = st.file_uploader(
        "사용자매뉴얼 업로드",
        type=["pdf", "md", "txt"],
        help="PDF, Markdown, Text 파일을 업로드할 수 있습니다.",
    )

    if show_input_output_files:
        with st.expander("입력/출력 파일"):
            st.write(f"기준 요구사항: `docs/{default_requirements_name}`")
            st.write("결함리포트 양식: `docs/gs_defect_report_template.xlsx`")
            st.write("출력: 분석 JSON + 결함리포트 XLSX")

    run_button = st.button("분석 시작", type="primary", disabled=uploaded_file is None)

    if run_button and uploaded_file is not None:
        suffix = Path(uploaded_file.name).suffix or ".bin"
        with tempfile.TemporaryDirectory(prefix="gs_manual_review_") as temp_dir:
            temp_path = Path(temp_dir)
            manual_path = temp_path / f"manual{suffix}"
            timestamp = timestamp_suffix()
            company_slug = sanitize_filename(company_name)
            output_filename = f"{company_slug}_{timestamp}.xlsx"
            json_filename = f"{company_slug}_{timestamp}.json"
            output_path = temp_path / output_filename
            json_path = temp_path / json_filename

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
                    requirements_path=root / "docs" / default_requirements_name,
                    template_path=root / "docs" / "gs_defect_report_template.xlsx",
                    company_name=company_name,
                    analysis_json_path=json_path,
                    model=selected_model,
                    style_version=style_version,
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
                        file_name=output_filename,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    )
                with dl2:
                    st.download_button(
                        label="분석 JSON 다운로드",
                        data=json_bytes,
                        file_name=json_filename,
                        mime="application/json",
                    )
