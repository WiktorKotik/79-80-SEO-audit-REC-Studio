#!/usr/bin/env bash
# Раскладка файлов аудита и отправка на GitHub (Linux/macOS)
# Использование: bash setup_github.sh [/путь/к/репозиторию] [URL репозитория]
set -e
REPO_PATH="${1:-$HOME/studio-recording}"
REPO_URL="${2:-}"
GH_USER="WiktorKotik"
REPO_NAME="79-80-SEO-audit-REC-Studio"
[ -n "$REPO_URL" ] || REPO_URL="https://github.com/$GH_USER/$REPO_NAME.git"

cd "$(dirname "$0")"
[ -d .git ] || { echo "Не репозиторий git: $REPO_PATH"; exit 1; }
mkdir -p "$REPO_PATH/docs"
cp -r docs/. "$REPO_PATH/docs/"
[ -f "$REPO_PATH/docs/seo/before.png" ] && cp "$REPO_PATH/docs/seo/before.png" "$REPO_PATH/docs/audit/screenshots/before-70-71.png"
[ -f "$REPO_PATH/docs/seo/after.png" ] && cp "$REPO_PATH/docs/seo/after.png" "$REPO_PATH/docs/audit/screenshots/after-70-71.png"
cd "$REPO_PATH"
git add docs
git commit -m "ПЗ 79-80: SEO и аналитика — аудит Lighthouse, Core Web Vitals, ручные проверки, исправления" || true
(git remote get-url origin >/dev/null 2>&1 && git remote set-url origin "$REPO_URL") || git remote add origin "$REPO_URL"
git push -u origin "$(git rev-parse --abbrev-ref HEAD)"
echo "Готово: $REPO_URL (docs/audit/README.md)"
