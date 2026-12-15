#!/usr/bin/env bash
# 把 skill 和 mnt 裝到這台電腦。冪等，可以重複跑。
# Windows 用 Git for Windows 附的 bash 執行。
#
#   bash tools/machine/install-local.sh [平台網址]
#
# 沒給網址就用 tools/machine/platform_url.txt 裡的。
#
# 做的事：
#   skills/_shared/      → ~/.cloudskills/shared/
#   skills/<其他資料夾>/ → ~/.claude/skills/<資料夾>/   （Claude Code）
#                        → ~/.agents/skills/<資料夾>/   （這台有 Codex 才裝；Codex 讀這裡）
#   在公司 repo 裡（<公司 repo>/cloudskills/ 底下跑）：上一層的 skills/（公司自己的業務技能）也一起裝
#   上次裝過、這次 repo 裡已經沒有的 skill（刪掉或改名了）會移掉；不是這裡裝的 skill 不碰
#   公司的 skill 跟 CloudSkills 的同名時不裝公司那支（不能蓋掉 CloudSkills 的）
#   建立 ~/.cloudskills/secrets/（只有本人能讀），寫入平台網址和版本號
# 不會建立或覆蓋平台金鑰，金鑰要另外放。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# git 的根目錄：公司 repo 是上一層（<公司 repo>/cloudskills 的上一層），維護者自己的 CloudSkills 就是 REPO 本身
ROOT="$(git -C "$REPO" rev-parse --show-toplevel 2>/dev/null || echo "$REPO")"
CS_HOME="${CLOUDSKILLS_HOME:-$HOME/.cloudskills}"
# Claude 一律裝；偵測到 Codex（有 ~/.codex 或 codex 指令）再多裝一份到 ~/.agents/skills
DESTS=("$HOME/.claude/skills")
if [ -d "$HOME/.codex" ] || command -v codex >/dev/null 2>&1; then DESTS+=("$HOME/.agents/skills"); fi
URL="${1:-$(tr -d '\r\n' < "$REPO/tools/machine/platform_url.txt" 2>/dev/null || true)}"

mkdir -p "$CS_HOME/secrets" "${DESTS[@]}"

# 金鑰資料夾只給本人。Mac 用 chmod；Windows 的 chmod 沒效，用 icacls 拿掉繼承的權限。
if command -v icacls >/dev/null 2>&1; then
  icacls "$(cygpath -w "$CS_HOME/secrets")" /inheritance:r /grant:r "$USERNAME:(OI)(CI)F" >/dev/null
else
  chmod 700 "$CS_HOME/secrets"
fi

rm -rf "${CS_HOME:?}/shared"
cp -R "$REPO/skills/_shared" "$CS_HOME/shared"
chmod +x "$CS_HOME/shared/mnt/mnt" "$CS_HOME/shared/mnt/mnt.py"

# 上次裝了哪些（~/.cloudskills/installed_skills.txt，一行一個名稱）
MANIFEST="$CS_HOME/installed_skills.txt"
OLD_LIST="$(cat "$MANIFEST" 2>/dev/null || true)"
NEW_LIST=""

# 把一個 repo 的 skills/ 底下（底線開頭的除外）裝進每個目的地
n=0
install_skills() {
  local src="$1" label="$2" d name dest
  for d in "$src"/skills/*/; do
    [ -d "$d" ] || continue
    name="$(basename "$d")"
    case "$name" in _*) continue;; esac
    # 只給維護者的 skill（mnt-admin）：這台有 ~/.cloudskills/maintainer 才裝，沒有的話順手拿掉舊的
    if [ -f "$d/MAINTAINER_ONLY" ] && [ ! -f "$CS_HOME/maintainer" ]; then
      for dest in "${DESTS[@]}"; do rm -rf "${dest:?}/$name"; done
      continue
    fi
    if [ -n "$label" ] && printf '%s\n' "$NEW_LIST" | grep -qxF "$name"; then
      echo "⚠ $label 的 $name 跟 CloudSkills 的同名，沒有裝（請維護者把公司那支改名）"; continue
    fi
    for dest in "${DESTS[@]}"; do
      rm -rf "${dest:?}/$name"
      cp -R "$d" "$dest/$name"
    done
    NEW_LIST="$NEW_LIST$name"$'\n'
    n=$((n+1)); echo "  ✓ $name${label:+（$label）}"
  done
}
install_skills "$REPO" ""

# 公司自己的業務技能（<公司 repo>/skills/）；公司的 skill 要引用自己 repo 的檔案時，路徑是 ~/.cloudskills/repo_path.txt 的上一層
if [ "$ROOT" != "$REPO" ] && [ -d "$ROOT/skills" ]; then install_skills "$ROOT" "$(basename "$ROOT")"; fi

# 上次裝過、這次沒有的：刪掉或改名了，從 AI 的資料夾移掉
for old in $OLD_LIST; do
  printf '%s\n' "$NEW_LIST" | grep -qxF "$old" && continue
  for dest in "${DESTS[@]}"; do rm -rf "${dest:?}/$old"; done
  echo "  − $old（技能包裡已經沒有，移掉）"
done
printf '%s' "$NEW_LIST" > "$MANIFEST"

# 版本號：整個 repo 的 commit（公司 repo 就是公司 repo 的版本）；沒有 git 就寫 dev。
# 公司 repo 再加上 cloudskills/ 是從哪一版 CloudSkills 同步來的，例：b76bb64+cs.ddec2ed
VERSION="$(git -C "$ROOT" describe --tags --always --dirty 2>/dev/null || echo dev)"
CS_SRC="$(awk '{print $2; exit}' "$REPO/SOURCE.txt" 2>/dev/null || true)"
[ -n "$CS_SRC" ] && VERSION="$VERSION+cs.$CS_SRC"
printf '%s\n' "$VERSION" > "$CS_HOME/VERSION"

[ -n "$URL" ] && printf '%s\n' "$URL" > "$CS_HOME/platform_url.txt"
# 記下 repo 在哪，之後 mnt-setup 重裝、更新時用得到
printf '%s\n' "$REPO" > "$CS_HOME/repo_path.txt"

echo "已裝 $n 支 skill 到 ${DESTS[*]}，版本 $VERSION"

# mnt 要 Python 3；同 mnt 外殼的判斷：--version 真的印出 "Python 3" 才算
PY_OK=""
for cand in "python3" "python" "py -3"; do
  $cand --version 2>&1 | grep -q '^Python 3' && { PY_OK="$cand"; break; }
done
[ -n "$PY_OK" ] && echo "Python：$($PY_OK --version 2>&1)" || echo "⚠ 找不到 Python 3，mnt 不能用，請先安裝 Python 3"
[ -f "$CS_HOME/platform_url.txt" ] || echo "⚠ 還沒設平台網址：重跑時把網址當第一個參數，或填 tools/machine/platform_url.txt"
[ -f "$CS_HOME/secrets/PLATFORM_TOKEN.txt" ] || echo "⚠ 還沒放平台金鑰：$CS_HOME/secrets/PLATFORM_TOKEN.txt"
