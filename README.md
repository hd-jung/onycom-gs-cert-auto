# GS Manual Review

사용자 매뉴얼을 `docs/gs_general_requirements.xlsx` 기준으로 검토하고, 누락 항목을 `docs/gs_defect_report_template.xlsx` 형식에 맞춰 정리하는 로컬 프로젝트입니다.

## 환경

- 프로젝트 경로: `C:\workspace\1. company\4. gs-cert-auto`
- conda 환경: `gs-cert-auto_py311`
- 로컬 모델: `Ollama`
- 기본 모델: `qwen2.5:3b`
- Ollama API: `http://127.0.0.1:11434/v1`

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

## CLI 실행

```powershell
& 'C:\Users\onyco\miniconda3\envs\gs-cert-auto_py311\python.exe' .\main.py --manual "C:\path\to\manual.pdf" --output .\output\manual_review.xlsx --company "업체명"
```

## 참고

- 전체 요구사항 실행은 `qwen2.5:3b` 기준으로 시간이 꽤 걸릴 수 있습니다.
- 먼저 `limit 2`나 `limit 5`로 테스트한 뒤 전체 실행을 권장합니다.
- Ollama 서버가 먼저 떠 있어야 합니다.
