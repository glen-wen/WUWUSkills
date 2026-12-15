#!/usr/bin/env bash
# 員工電腦用：把維護者發的資料夾（隨身碟上的 <代號>/，或安裝碼換來的資料夾）匯入這台電腦，接上 GitHub、安裝。
#
#   bash tools/machine/import-secrets.sh <資料夾路徑>
#   例：bash tools/machine/import-secrets.sh /e/CloudSkills-install/wang-pc   （Windows 的 E:\... 也可以）
#
# 會做：
#   PLATFORM_TOKEN.txt、GITHUB_DEPLOY_KEY_*.txt → ~/.cloudskills/secrets/（只有本人能讀）
#   repo.txt（這台要用的 repo 名稱和網址）     → ~/.cloudskills/repo.txt
#   然後接上 GitHub（connect-github.sh，連不上不算失敗）、安裝（install-local.sh）
# 換行一律改成 Unix 格式（Windows 存過的檔會變 CRLF，鑰匙就壞了）。金鑰內容不會印在畫面上。
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CS_HOME="${CLOUDSKILLS_HOME:-$HOME/.cloudskills}"
SRC="${1:-}"
[ -n "$SRC" ] || { echo "用法：bash tools/machine/import-secrets.sh <資料夾路徑>"; exit 2; }
case "$SRC" in [A-Za-z]:*) command -v cygpath >/dev/null && SRC="$(cygpath -u "$SRC")";; esac
[ -d "$SRC" ] || { echo "✗ 找不到資料夾：$SRC"; exit 1; }

# 先跑一次安裝：建好 ~/.cloudskills/secrets 並設好只有本人能讀的權限
bash "$REPO/tools/machine/install-local.sh" >/dev/null 2>&1 || true
SECRETS="$CS_HOME/secrets"; mkdir -p "$SECRETS"

found=0
# 平台金鑰：去掉 BOM 和換行
if [ -s "$SRC/PLATFORM_TOKEN.txt" ]; then
  sed $'1s/^\xEF\xBB\xBF//' "$SRC/PLATFORM_TOKEN.txt" | tr -d '\r\n' > "$SECRETS/PLATFORM_TOKEN.txt"
  chmod 600 "$SECRETS/PLATFORM_TOKEN.txt" 2>/dev/null || true
  echo "✓ PLATFORM_TOKEN.txt"; found=1
fi
# 下載鑰匙：去掉 \r、最後一定要有換行，不然 ssh 讀不了
for src_key in "$SRC"/GITHUB_DEPLOY_KEY*.txt; do
  [ -s "$src_key" ] || continue
  f="$(basename "$src_key")"; K="$SECRETS/$f"
  tr -d '\r' < "$src_key" > "$K"
  [ -n "$(tail -c1 "$K")" ] && printf '\n' >> "$K"
  chmod 600 "$K" 2>/dev/null || true
  if ssh-keygen -y -f "$K" >/dev/null 2>&1; then echo "✓ $f（格式正確）"
  else echo "✗ $f 格式不對，請維護者重發"; exit 1; fi
  found=1
done
if [ -s "$SRC/repo.txt" ]; then
  tr -d '\r' < "$SRC/repo.txt" > "$CS_HOME/repo.txt"
  echo "✓ repo.txt（$(awk '{print $1; exit}' "$CS_HOME/repo.txt")）"
fi
[ "$found" = 1 ] || { echo "✗ $SRC 裡沒有金鑰檔（PLATFORM_TOKEN.txt／GITHUB_DEPLOY_KEY_*.txt）"; exit 1; }

# 接上 GitHub：連不上不擋安裝（隨身碟第一版已經在了），之後每天更新會再試
bash "$REPO/tools/machine/connect-github.sh" || echo "⚠ 先用現在這一版，之後連得上 GitHub 就會自動更新"
bash "$REPO/tools/machine/install-local.sh" | grep -E '^(已裝|⚠)' || true
echo "完成，金鑰已經放好。"
