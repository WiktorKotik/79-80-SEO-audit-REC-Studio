# ============================================================
#  ПЗ 79-80: раскладка файлов аудита и отправка на GitHub
#  Использование (PowerShell):
#    .\setup_github.ps1
#  или с явным путем к репозиторию проекта:
#    .\setup_github.ps1 -RepoPath "C:\Users\Wiktor\Desktop\HATK\2 курс\studio-recording"
#  или с существующим репозиторием:
#    .\setup_github.ps1 -RepoUrl https://github.com/WiktorKotik/76-78-Deploy-REC-Studio.git
# ============================================================
param(
    [string]$RepoPath = "C:\Users\Wiktor\Desktop\HATK\2 курс\studio-recording",
    [string]$RepoUrl  = ""
)
$ErrorActionPreference = "Stop"
$GithubUser = "WiktorKotik"
$RepoName   = "79-80-SEO-audit-REC-Studio"

Write-Host "=== 1. Проверка папки репозитория: $RepoPath" -ForegroundColor Cyan
if (-not (Test-Path (Join-Path $RepoPath ".git"))) {
    throw "Папка $RepoPath не является git-репозиторием. Укажите правильный путь через -RepoPath."
}

Write-Host "=== 2. Копирование docs\audit в репозиторий" -ForegroundColor Cyan
$src = Join-Path $PSScriptRoot "docs"
if (-not (Test-Path $src)) { throw "Рядом со скриптом нет папки docs. Запускайте скрипт из распакованного архива." }
$dst = Join-Path $RepoPath "docs"
if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
Copy-Item -Recurse -Force $src $dst
Write-Host "    Скопировано: $dst"

# Если в проекте остались скриншоты занятия 70-71 — добавим их рядом (сравнение before/after)
if ((Test-Path (Join-Path $RepoPath "docs\seo\before.png")) -and (Test-Path (Join-Path $RepoPath "docs\seo\after.png"))) {
    Copy-Item (Join-Path $RepoPath "docs\seo\before.png") (Join-Path $dst "audit\screenshots\before-70-71.png") -Force
    Copy-Item (Join-Path $RepoPath "docs\seo\after.png")  (Join-Path $dst "audit\screenshots\after-70-71.png") -Force
    Write-Host "    Скриншоты занятия 70-71 (before/after) скопированы в docs\audit\screenshots" -ForegroundColor Green
}

Write-Host "=== 3. Git: add, commit" -ForegroundColor Cyan
Set-Location $RepoPath
git add docs
git commit -m "ПЗ 79-80: SEO и аналитика — аудит Lighthouse, Core Web Vitals, ручные проверки, исправления"

Write-Host "=== 4. Настройка remote" -ForegroundColor Cyan
if (-not $RepoUrl) { $RepoUrl = "https://github.com/$GithubUser/$RepoName.git" }
try {
    $null = git remote get-url origin 2>$null
    git remote set-url origin $RepoUrl
} catch {
    git remote add origin $RepoUrl
}
Write-Host "    Remote: $RepoUrl"

Write-Host "=== 5. Проверка репозитория на GitHub и отправка" -ForegroundColor Cyan
$code = git ls-remote --heads $RepoUrl 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Репозиторий $RepoUrl не найден или недоступен." -ForegroundColor Yellow
    Write-Host "Создайте пустой репозиторий на https://github.com/new (имя: $RepoName) и запустите скрипт снова." -ForegroundColor Yellow
    exit 1
}
$branch = git rev-parse --abbrev-ref HEAD
git push -u origin $branch
if ($LASTEXITCODE -eq 0) {
    Write-Host "=== Готово! Аудит опубликован: $RepoUrl" -ForegroundColor Green
    Write-Host "    Отчет в репозитории: docs\audit\README.md" -ForegroundColor Green
} else {
    Write-Host "Ошибка отправки. Проверьте вход в GitHub (git push запросит логин/токен)." -ForegroundColor Red
}
