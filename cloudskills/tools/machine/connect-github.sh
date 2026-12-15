#!/usr/bin/env bash
# 把這台電腦的技能包 repo 接上 GitHub：origin 指向發電腦時記的網址、git 用這台自己的下載鑰匙、確認連得上。
# 從隨身碟第一版裝的電腦、或 GitHub 一時連不上的電腦，事後跑這支。可以重複跑。
#
#   bash tools/machine/connect-github.sh
#
# 讀 ~/.cloudskills/repo.txt（一行：<repo 名稱> <git 網址>）和 ~/.cloudskills/secrets/GITHUB_DEPLOY_KEY_<名稱>.txt。
# 鑰匙只寫進這個 repo 的 core.sshCommand，不影響使用者其他的 git。
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CS_HOME="${CLOUDSKILLS_HOME:-$HOME/.cloudskills}"
ROOT="$(git -C "$REPO" rev-parse --show-toplevel 2>/dev/null)" || { echo "✗ $REPO 不是 git repo"; exit 1; }

if [ ! -s "$CS_HOME/repo.txt" ]; then
  echo "· 沒有 $CS_HOME/repo.txt，維持原本的設定（$(git -C "$ROOT" remote get-url origin 2>/dev/null)）"; exit 0
fi
read -r NAME URL _ < <(tr -d '\r' < "$CS_HOME/repo.txt")

if git -C "$ROOT" remote get-url origin >/dev/null 2>&1; then git -C "$ROOT" remote set-url origin "$URL"
else git -C "$ROOT" remote add origin "$URL"; fi
case "$URL" in
  git@*|ssh://*)
    KEY="$CS_HOME/secrets/GITHUB_DEPLOY_KEY_$NAME.txt"
    [ -s "$KEY" ] || { echo "✗ 沒有 $NAME 的下載鑰匙（$KEY），先放金鑰"; exit 1; }
    git -C "$ROOT" config core.sshCommand "ssh -i \"$KEY\" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
    ;;
esac
if git -C "$ROOT" fetch -q origin 2>/dev/null; then
  git -C "$ROOT" branch -q --set-upstream-to=origin/main 2>/dev/null || true
  echo "✓ $NAME：已接上 GitHub"
else
  echo "✗ $NAME：接上了但連不上 GitHub（維護者加了這台的 Deploy key 嗎？網路通嗎？）。技能包照樣能用，之後每天更新會再試"
  exit 1
fi
