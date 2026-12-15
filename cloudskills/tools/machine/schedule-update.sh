#!/usr/bin/env bash
# 設定「每天自動更新 CloudSkills」的排程。
#
#   bash tools/machine/schedule-update.sh status            # 看有沒有設、是不是指向這個資料夾（舊版留下的排程會指向別處）
#   bash tools/machine/schedule-update.sh install [HH:MM]   # 設定，預設每天 08:30
#   bash tools/machine/schedule-update.sh remove            # 取消
#   加 --dry-run 只印出會做什麼，不真的設
#
# Mac 用 launchd（睡眠錯過的時間，醒來會補跑）；
# Windows 用工作排程器，勾「錯過排定時間後盡快執行」（08:30 還沒開機的話，開機後補跑）。
# 排程跑的是 tools/machine/update.sh --quiet，結果寫在 ~/.cloudskills/update.log。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ACTION="${1:-status}"
TIME="08:30"
DRY=""
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    [0-9][0-9]:[0-9][0-9]) TIME="$a" ;;
  esac
done
HOUR=$((10#${TIME%%:*})); MIN=$((10#${TIME##*:}))

LABEL="com.cloudskills.update"
TASK="CloudSkillsUpdate"

run() { if [ -n "$DRY" ]; then printf '[dry-run] %s\n' "$*"; else "$@"; fi; }

# ---------------- Mac ----------------
mac() {
  local plist="$HOME/Library/LaunchAgents/$LABEL.plist"
  local domain="gui/$(id -u)"
  case "$ACTION" in
    status)
      if launchctl print "$domain/$LABEL" >/dev/null 2>&1; then
        target="$(plutil -extract ProgramArguments.1 raw -o - "$plist" 2>/dev/null || true)"
        if [ "$target" = "$REPO/tools/machine/update.sh" ]; then echo "已設定：$(plutil -extract StartCalendarInterval json -o - "$plist" 2>/dev/null)"
        else echo "指向別的資料夾：${target:-看不到}（舊版留下的，要重設）"; fi
      else echo "沒有設定"; fi ;;
    install)
      local content
      content="<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>$REPO/tools/machine/update.sh</string><string>--quiet</string></array>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>$HOUR</integer><key>Minute</key><integer>$MIN</integer></dict>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin</string></dict>
</dict>
</plist>"
      if [ -n "$DRY" ]; then printf '[dry-run] 寫入 %s：\n%s\n' "$plist" "$content"; else mkdir -p "$(dirname "$plist")"; printf '%s\n' "$content" > "$plist"; fi
      run launchctl bootout "$domain/$LABEL" 2>/dev/null || true
      run launchctl bootstrap "$domain" "$plist"
      echo "✓ 每天 $TIME 自動更新" ;;
    remove)
      run launchctl bootout "$domain/$LABEL" 2>/dev/null || true
      run rm -f "$plist"
      echo "✓ 已取消自動更新" ;;
    *) echo "用法：bash tools/machine/schedule-update.sh status|install [HH:MM]|remove [--dry-run]"; exit 2 ;;
  esac
}

# ---------------- Windows（Git Bash） ----------------
win() {
  local bash_exe repo_posix ps
  bash_exe="$(cygpath -w "$(command -v bash)")"
  repo_posix="$REPO"
  case "$ACTION" in
    status)
      if powershell.exe -NoProfile -Command "Get-ScheduledTask -TaskName '$TASK' -ErrorAction Stop | Out-Null" >/dev/null 2>&1; then
        local args; args="$(powershell.exe -NoProfile -Command "(Get-ScheduledTask -TaskName '$TASK').Actions[0].Arguments" | tr -d '\r' || true)"
        case "$args" in
          *"$repo_posix/tools/machine/update.sh"*) echo "已設定：$(powershell.exe -NoProfile -Command "(Get-ScheduledTask -TaskName '$TASK').Triggers[0].StartBoundary" | tr -d '\r')" ;;
          *) echo "指向別的資料夾：$args（舊版留下的，要重設）" ;;
        esac
      else echo "沒有設定"; fi ;;
    install)
      # -l：登入式 shell，PATH 才會有 git、python
      ps="\$a = New-ScheduledTaskAction -Execute '$bash_exe' -Argument '-lc \"bash ''$repo_posix/tools/machine/update.sh'' --quiet\"';
\$t = New-ScheduledTaskTrigger -Daily -At '$TIME';
\$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries;
Register-ScheduledTask -TaskName '$TASK' -Action \$a -Trigger \$t -Settings \$s -Description 'CloudSkills 每日自動更新' -Force | Out-Null"
      run powershell.exe -NoProfile -Command "$ps"
      echo "✓ 每天 $TIME 自動更新" ;;
    remove)
      run powershell.exe -NoProfile -Command "Unregister-ScheduledTask -TaskName '$TASK' -Confirm:\$false -ErrorAction SilentlyContinue"
      echo "✓ 已取消自動更新" ;;
    *) echo "用法：bash tools/machine/schedule-update.sh status|install [HH:MM]|remove [--dry-run]"; exit 2 ;;
  esac
}

case "$(uname -s)" in
  Darwin) mac ;;
  MINGW*|MSYS*|CYGWIN*) win ;;
  *) echo "這個系統還不支援自動排程：$(uname -s)"; exit 2 ;;
esac
