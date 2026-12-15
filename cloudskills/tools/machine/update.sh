#!/usr/bin/env bash
# 從 GitHub 拉最新版（公司 repo，裡面帶著 cloudskills/；維護者電腦就是 CloudSkills 本身），再重新安裝到這台電腦。冪等。
#
#   bash tools/machine/update.sh            # 手動更新，結果印在畫面上
#   bash tools/machine/update.sh --quiet    # 排程用：結果只寫進 ~/.cloudskills/update.log
#
# 只做「快轉」更新：這台電腦的 CloudSkills 被改過、或跟 GitHub 分岔了，就停下來，不蓋掉任何東西。
# 失敗時如果 mnt 能用，會用 mnt report 回報給維護者。
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CS_HOME="${CLOUDSKILLS_HOME:-$HOME/.cloudskills}"
LOG="$CS_HOME/update.log"
QUIET=""
[ "${1:-}" = "--quiet" ] && QUIET=1
mkdir -p "$CS_HOME"

say() {
  local line="[$(TZ=Asia/Taipei date '+%Y-%m-%d %H:%M:%S')] $*"
  printf '%s\n' "$line" >> "$LOG"
  [ -n "$QUIET" ] || printf '%s\n' "$*"
}

# 失敗：記 log、回報、結束碼 1
fail() {
  say "✗ 更新失敗：$1"
  local MNT="$CS_HOME/shared/mnt/mnt"
  if [ -x "$MNT" ]; then
    printf '{"skill":"mnt-setup","error_type":"tool","severity":"degraded","message":"CloudSkills 自動更新失敗：%s","detail":"%s"}' \
      "$(printf '%s' "$1" | tr '"\\\n' "'/ ")" "$(printf '%s' "${2:-}" | tr '"\\\n' "'/ " | cut -c1-1500)" \
      | "$MNT" report >/dev/null 2>&1 || true
  fi
  exit 1
}

cd "$REPO" || fail "找不到 CloudSkills 資料夾 $REPO"
git rev-parse --git-dir >/dev/null 2>&1 || fail "$REPO 不是 git 資料夾，請重新安裝"
cd "$(git rev-parse --show-toplevel)"   # 公司 repo 的根目錄（cloudskills/ 的上一層）

# 被改過就不更新：.gitignore 列的東西（.wrangler、.dev.vars…）不算
DIRTY="$(git status --porcelain 2>&1)"
[ -z "$DIRTY" ] || fail "這台電腦的技能包有改動，為了不蓋掉，先不更新" "$DIRTY"

BEFORE="$(git rev-parse --short HEAD)"
OUT="$(git pull --ff-only --quiet 2>&1)" || fail "從 GitHub 拉不下來（可能沒網路，或跟 GitHub 分岔了）" "$OUT"
AFTER="$(git rev-parse --short HEAD)"

# 新版的安裝工具可能跟著更新了，用拉下來之後的那一份來裝
OUT="$(bash "$REPO/tools/machine/install-local.sh" 2>&1)" || fail "安裝失敗" "$OUT"
printf '%s\n' "$OUT" | grep -q '^⚠' && say "$(printf '%s\n' "$OUT" | grep '^⚠')"

# 工作習慣（knowledge/ai-guide.md）可能改了：更新到 Claude／Codex 的全域說明。失敗不算更新失敗
for py in python3 python "py -3"; do
  if $py --version 2>&1 | grep -q '^Python 3'; then
    $py "$REPO/tools/machine/agent-defaults.py" --only guide >/dev/null 2>&1 || true; break
  fi
done

# 跟平台報到一次：維護者用 machines.py 看得到這台最後出現時間和版本
[ -x "$CS_HOME/shared/mnt/mnt" ] && "$CS_HOME/shared/mnt/mnt" health >/dev/null 2>&1 || true

if [ "$BEFORE" = "$AFTER" ]; then
  say "✓ 已經是最新版（$AFTER），重新安裝完成"
else
  say "✓ 已更新：$BEFORE → $AFTER"
  [ -n "$QUIET" ] || git log --oneline "$BEFORE..$AFTER" | head -10
fi
