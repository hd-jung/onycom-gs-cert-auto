from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from gs_manual_review.streamlit_ui import render_review_app


render_review_app(
    ROOT,
    show_project_info=False,
    show_input_output_files=False,
    page_title="GS 사용자매뉴얼 검토기 - 서비스용",
)
