# GS Manual Review

사용자 매뉴얼을 `docs/gs_general_requirements_v1.1.xlsx` 기준으로 검토하고, 누락 항목을 `docs/gs_defect_report_template.xlsx` 형식에 맞춰 정리하는 로컬 프로젝트입니다.
현재 릴리스는 `v1.1`입니다.

## 환경

- 프로젝트 경로: `C:\workspace\1. company\4. gs-cert-auto`
- conda 환경: `gs-cert-auto_py311`
- 로컬 모델: `Ollama`
- 기본 모델: `qwen2.5:7b`
- Ollama API: `http://127.0.0.1:11434/v1`
- 화면에서 Ollama `/models` 목록을 불러와 모델을 선택할 수 있습니다.
- 화면에서 목록 새로고침이나 모델 직접 입력도 가능합니다.
- 리포트 문체는 기본적으로 `1.1`(짧고 통일된 문체)을 사용합니다. 필요하면 `1.0`도 선택할 수 있습니다.

## Streamlit 실행

```powershell
& 'C:\Users\onyco\miniconda3\envs\gs-cert-auto_py311\python.exe' -m streamlit run .\app.py
```

또는:

```powershell
.\run_streamlit.ps1
```

## 화면에서 되는 것

- 사용자매뉴얼 PDF/MD/TXT 업로드
- 업체명 입력
- 빠른 테스트용 `limit` 지정
- Ollama 분석 실행
- 결과 엑셀 다운로드
- 분석 JSON 다운로드
- 기본 화면은 `app.py`, 서비스용 화면은 `app_service.py`를 실행하면 됩니다.

## 서비스용 실행

```powershell
& 'C:\Users\onyco\miniconda3\envs\gs-cert-auto_py311\python.exe' -m streamlit run .\app_service.py
```

## CLI 실행

```powershell
& 'C:\Users\onyco\miniconda3\envs\gs-cert-auto_py311\python.exe' .\main.py --manual "C:\path\to\manual.pdf" --output .\output\manual_review.xlsx --company "업체명"
```

필요하면 모델도 직접 지정할 수 있습니다.

```powershell
& 'C:\Users\onyco\miniconda3\envs\gs-cert-auto_py311\python.exe' .\main.py --manual "C:\path\to\manual.pdf" --output .\output\manual_review.xlsx --company "업체명" --model "llama3.1:8b" --style-version "1.1"
```

## 참고

- 전체 요구사항 실행은 `qwen2.5:7b` 기준으로 시간이 꽤 걸릴 수 있습니다.
- 먼저 `limit 2`나 `limit 5`로 테스트한 뒤 전체 실행을 권장합니다.
- Ollama 서버가 먼저 떠 있어야 합니다.
- 다른 버전이 필요하면 CLI의 `--requirements` 옵션으로 `docs/gs_general_requirements_v1.1.xlsx` 같은 파일을 지정할 수 있습니다.
