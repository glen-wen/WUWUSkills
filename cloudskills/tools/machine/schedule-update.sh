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
#   排程執行 wscript.exe 跑 ~/.cloudskills/run-update-hidden.vbs，由它在背景叫 bash，
#   每天更新時不會跳出黑色視窗。舊版排程直接執行 bash（會跳視窗），status 一樣算設定好。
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
CS_HOME="${CLOUDSKILLS_HOME:-$HOME/.cloudskills}"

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

# 這段文字有沒有指到這個資料夾的 update.sh。
# 路徑可能是 /c/Users/...、C:/Users/... 或 C:\Users\...，大小寫也不一定，都換成同一種再比。
points_here() {
  local s; s="$(printf '%s' "$1" | tr '\\' '/' | tr '[:upper:]' '[:lower:]')"
  local a b
  a="$(printf '%s' "$REPO/tools/machine/update.sh" | tr '[:upper:]' '[:lower:]')"
  b="$(printf '%s' "$(cygpath -m "$REPO")/tools/machine/update.sh" | tr '[:upper:]' '[:lower:]')"
  case "$s" in *"$a"*|*"$b"*) return 0 ;; esac
  return 1
}

# 讀 vbs 的內容。排程寫的是 UTF-16（開頭 FF FE），別人手寫的多半是 UTF-8 或 ANSI。
read_vbs() {
  [ -f "$1" ] || return 1
  if [ "$(head -c2 "$1" | od -An -tx1 | tr -d ' \n')" = "fffe" ] && command -v iconv >/dev/null 2>&1; then
    iconv -f UTF-16 -t UTF-8 "$1" 2>/dev/null
  else
    cat "$1"
  fi
}

win() {
  local bash_exe repo_posix vbs vbs_win ps
  bash_exe="$(cygpath -w "$(command -v bash)")"
  repo_posix="$REPO"
  vbs="$CS_HOME/run-update-hidden.vbs"
  vbs_win="$(cygpath -w "$vbs")"
  case "$ACTION" in
    status)
      if powershell.exe -NoProfile -Command "Get-ScheduledTask -TaskName '$TASK' -ErrorAction Stop | Out-Null" >/dev/null 2>&1; then
        local args when target
        args="$(powershell.exe -NoProfile -Command "(Get-ScheduledTask -TaskName '$TASK').Actions[0].Arguments" | tr -d '\r' || true)"
        when="$(powershell.exe -NoProfile -Command "(Get-ScheduledTask -TaskName '$TASK').Triggers[0].StartBoundary" | tr -d '\r' || true)"
        target="$(printf '%s' "$args" | grep -oiE '[^"]*\.vbs' | head -1 || true)"
        if [ -n "$target" ]; then
          # 背景執行：排程跑一支 vbs，看 vbs 裡叫的是不是這個資料夾的 update.sh
          if points_here "$(read_vbs "$(cygpath -u "$target")" || true)"; then
            echo "已設定：$when（背景執行，不跳視窗）"
          else
            echo "指向別的資料夾：$target 裡叫的不是 $repo_posix/tools/machine/update.sh（要重設）"
          fi
        elif points_here "$args"; then
          echo "已設定：$when（舊做法，每次更新會跳出視窗；重跑 install 可改成背景執行）"
        else
          echo "指向別的資料夾：$args（舊版留下的，要重設）"
        fi
      else echo "沒有設定"; fi ;;
    install)
      # 背景執行：wscript 跑 vbs，vbs 用 Run 的第二個參數 0 隱藏視窗，第三個參數 True 等它跑完。
      # -l：登入式 shell，PATH 才會有 git、python。
      # 存成 UTF-16（有 BOM），使用者名稱是中文時 wscript 才讀得對。
      local body
      body="' CloudSkills daily update: runs in the background, no window.
' Written by tools/machine/schedule-update.sh install; running it again overwrites this file.
CreateObject(\"WScript.Shell\").Run \"\"\"$bash_exe\"\" -lc \"\"bash '$repo_posix/tools/machine/update.sh' --quiet\"\"\", 0, True"
      if [ -n "$DRY" ]; then
        printf '[dry-run] 寫入 %s：\n%s\n' "$vbs" "$body"
      else
        mkdir -p "$CS_HOME"
        if command -v iconv >/dev/null 2>&1; then
          { printf '\xff\xfe'; printf '%s\n' "$body" | awk '{printf "%s\r\n", $0}' | iconv -f UTF-8 -t UTF-16LE; } > "$vbs"
        else
          printf '%s\n' "$body" | awk '{printf "%s\r\n", $0}' > "$vbs"
        fi
      fi
      ps="\$a = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B //Nologo \"$vbs_win\"';
\$t = New-ScheduledTaskTrigger -Daily -At '$TIME';
\$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries;
Register-ScheduledTask -TaskName '$TASK' -Action \$a -Trigger \$t -Settings \$s -Description 'CloudSkills 每日自動更新' -Force | Out-Null"
      run powershell.exe -NoProfile -Command "$ps"
      echo "✓ 每天 $TIME 自動更新（背景執行，不跳視窗）" ;;
    remove)
      run powershell.exe -NoProfile -Command "Unregister-ScheduledTask -TaskName '$TASK' -Confirm:\$false -ErrorAction SilentlyContinue"
      run rm -f "$vbs"
      echo "✓ 已取消自動更新" ;;
    *) echo "用法：bash tools/machine/schedule-update.sh status|install [HH:MM]|remove [--dry-run]"; exit 2 ;;
  esac
}

case "$(uname -s)" in
  Darwin) mac ;;
  MINGW*|MSYS*|CYGWIN*) win ;;
  *) echo "這個系統還不支援自動排程：$(uname -s)"; exit 2 ;;
esac
