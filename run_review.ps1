param(
    [string]$Manual = '.\samples\manual_pages_example.md',
    [string]$Output = '.\output\review_result.xlsx',
    [string]$Company = '테스트업체',
    [int]$Limit = 0
)

& 'C:\Users\onyco\miniconda3\envs\gs-cert-auto_py311\python.exe' main.py --manual $Manual --output $Output --company $Company $(if ($Limit -gt 0) { '--limit'; $Limit })
