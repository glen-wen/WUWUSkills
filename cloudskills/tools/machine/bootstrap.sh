#!/usr/bin/env bash
# 新電腦的第一步：電腦上還沒有技能包時跑這支。它會跟著隨身碟走（複製到隨身碟.sh 會放上去），
# 平台也公開提供（https://cloudskills-platform.glenwen.workers.dev/bootstrap.sh），不需要電腦上已經有任何東西。
#
#   bash bootstrap.sh --copy <隨身碟上這台的資料夾>   # 先把要用的檔案複製到這台電腦，複製完隨身碟就能拔走
#   bash bootstrap.sh <這台電腦的資料夾>              # 安裝
#   例：bash /e/CloudSkills-install/bootstrap.sh --copy /e/CloudSkills-install/wang-pc
#       bash ~/CloudSkills-install/bootstrap.sh ~/CloudSkills-install/wang-pc
#       （Windows 的 E:\CloudSkills-install\wang-pc 也可以；安裝碼換來的資料夾也可以）
#
# --copy 只複製這台需要的：bootstrap.sh、開始安裝.md、技能包第一版（<repo>.bundle）、這台自己的資料夾（金鑰）。
#   隨身碟上別台電腦的資料夾不會被複製。一支隨身碟可以輪流插好幾台，每台只停一兩分鐘。
# 從 ~/CloudSkills-install 裡的複本安裝成功後，這份複本會自動刪掉（金鑰已經放進 ~/.cloudskills/secrets/）。
#
# 會做：
#   1. 取得這家公司的技能包 repo（裡面帶著 cloudskills/），放到 ~/<repo 名稱>：
#      資料夾旁邊有第一版（<repo 名稱>.bundle，隨身碟上才有）就直接用，不必連 GitHub；
#      沒有就用資料夾裡的下載鑰匙從 GitHub 下載。
#      已經有、但不是用 git 下載的舊資料夾，會改名成 ~/<名稱>-zip備份-<時間>，不刪。
#   2. 跑 import-secrets.sh：放好金鑰、接上 GitHub、安裝
# 只需要 git。金鑰內容不會印在畫面上。
set -uo pipefail

COPY=""
[ "${1:-}" = "--copy" ] && { COPY=1; shift; }
SRC="${1:-}"
[ -n "$SRC" ] || { echo "用法：bash bootstrap.sh [--copy] <這台電腦的資料夾>"; exit 2; }
case "$SRC" in [A-Za-z]:*) command -v cygpath >/dev/null && SRC="$(cygpath -u "$SRC")";; esac
[ -d "$SRC" ] || { echo "✗ 找不到資料夾：$SRC"; exit 1; }
SRC="$(cd "$SRC" && pwd)"
LOCAL="$HOME/CloudSkills-install"

# ---- --copy：隨身碟 → ~/CloudSkills-install（只帶這台要的）----
if [ -n "$COPY" ]; then
  PARENT="$(dirname "$SRC")"; ID="$(basename "$SRC")"
  [ "$PARENT" != "$LOCAL" ] || { echo "· 已經在這台電腦裡了（$SRC），不用再複製"; exit 0; }
  NAME="$(tr -d '\r' < "$SRC/repo.txt" 2>/dev/null | head -1 | awk '{print $1}')"
  [ -n "$NAME" ] || { echo "✗ $SRC 裡沒有 repo.txt，請維護者重發"; exit 1; }
  mkdir -p "$LOCAL/$ID"; chmod 700 "$LOCAL/$ID" 2>/dev/null || true
  for f in "$PARENT/bootstrap.sh" "$PARENT"/*.md "$PARENT/$NAME.bundle"; do
    [ -f "$f" ] && { cp "$f" "$LOCAL/" || { echo "✗ 複製 $(basename "$f") 失敗"; exit 1; }; }
  done
  for f in "$SRC"/*.txt; do
    [ -f "$f" ] && { cp "$f" "$LOCAL/$ID/" || { echo "✗ 複製 $(basename "$f") 失敗"; exit 1; }; }
  done
  # 確認每個檔都完整複製過來（隨身碟接觸不良時會出錯）
  for f in "$PARENT/bootstrap.sh" "$PARENT/$NAME.bundle" "$SRC"/*.txt; do
    [ -f "$f" ] || continue
    case "$f" in "$SRC"/*) to="$LOCAL/$ID/$(basename "$f")";; *) to="$LOCAL/$(basename "$f")";; esac
    cmp -s "$f" "$to" || { echo "✗ $(basename "$f") 複製得不完整，請重插隨身碟再跑一次"; exit 1; }
  done
  [ -f "$LOCAL/$NAME.bundle" ] || echo "· 隨身碟上沒有 $NAME 的第一版，等一下會直接從 GitHub 下載"
  echo "✓ 這台要用的檔案已經複製到 $LOCAL（$ID 的金鑰、技能包第一版、安裝說明）"
  echo "✓ 可以拔隨身碟了，拿去下一台"
  echo
  echo "下一步：bash \"$LOCAL/bootstrap.sh\" \"$LOCAL/$ID\""
  exit 0
fi
command -v git >/dev/null || { echo "✗ 這台電腦還沒有 git，先裝 Git（Windows：winget install --id Git.Git -e）再跑一次"; exit 1; }

LINE="$(tr -d '\r' < "$SRC/repo.txt" 2>/dev/null | head -1)"
NAME="${LINE%% *}"; URL="${LINE#* }"
[ -n "$LINE" ] && [ -n "$URL" ] && [ "$URL" != "$LINE" ] || { echo "✗ 資料夾裡沒有 repo.txt，請維護者重發"; exit 1; }

CS_HOME="${CLOUDSKILLS_HOME:-$HOME/.cloudskills}"
SECRETS="$CS_HOME/secrets"; mkdir -p "$SECRETS"; chmod 700 "$SECRETS" 2>/dev/null || true
DEST="$HOME/$NAME"

ssh_cmd=""
case "$URL" in
  git@*|ssh://*)
    SRC_KEY="$SRC/GITHUB_DEPLOY_KEY_$NAME.txt"
    [ -s "$SRC_KEY" ] || { echo "✗ 資料夾裡沒有 $NAME 的下載鑰匙（GITHUB_DEPLOY_KEY_$NAME.txt），請維護者重發"; exit 1; }
    KEY="$SECRETS/GITHUB_DEPLOY_KEY_$NAME.txt"
    tr -d '\r' < "$SRC_KEY" > "$KEY"
    [ -n "$(tail -c1 "$KEY")" ] && printf '\n' >> "$KEY"
    chmod 600 "$KEY" 2>/dev/null || true
    ssh-keygen -y -f "$KEY" >/dev/null 2>&1 || { echo "✗ $NAME 的下載鑰匙格式不對，請維護者重發"; exit 1; }
    ssh_cmd="ssh -i \"$KEY\" -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
    ;;
esac

if [ -d "$DEST" ] && ! git -C "$DEST" rev-parse --git-dir >/dev/null 2>&1; then
  BAK="$DEST-zip備份-$(date +%Y%m%d%H%M%S)"
  mv "$DEST" "$BAK" && echo "· 舊的 $NAME 資料夾不是用 git 下載的，已改名成 $BAK（沒有刪）"
fi

BUNDLE="$(cd "$SRC/.." && pwd)/$NAME.bundle"
if [ ! -d "$DEST" ]; then
  if [ -f "$BUNDLE" ]; then
    out="$(git clone -q "$BUNDLE" "$DEST" 2>&1)" || { echo "✗ 隨身碟上的 $NAME 第一版讀不了"; echo "$out" | sed 's/^/    /'; exit 1; }
    git -C "$DEST" remote set-url origin "$URL"
    echo "✓ $NAME 從隨身碟裝好第一版（$(git -C "$DEST" rev-parse --short HEAD)），之後從 GitHub 更新"
  else
    if [ -n "$ssh_cmd" ]; then out="$(GIT_SSH_COMMAND="$ssh_cmd" git clone -q "$URL" "$DEST" 2>&1)"
    else out="$(git clone -q "$URL" "$DEST" 2>&1)"; fi
    if [ $? != 0 ]; then
      echo "✗ $NAME 下載失敗。最常見：維護者還沒在 GitHub 加這台的 Deploy key，或公司網路擋了 GitHub"
      echo "$out" | sed 's/^/    /'
      exit 1
    fi
    echo "✓ $NAME 已從 GitHub 下載到 $DEST（$(git -C "$DEST" rev-parse --short HEAD)）"
  fi
else
  echo "✓ $NAME 已經在 $DEST"
fi
[ -n "$ssh_cmd" ] && git -C "$DEST" config core.sshCommand "$ssh_cmd"

# 公司 repo 的工具在 cloudskills/ 底下；維護者自己的 CloudSkills 直接在根目錄
TOOLS="$DEST/cloudskills/tools/machine"; [ -d "$TOOLS" ] || TOOLS="$DEST/tools/machine"
[ -f "$TOOLS/import-secrets.sh" ] || { echo "✗ $DEST 裡找不到安裝工具（cloudskills/tools/machine/），版本不對，請維護者確認"; exit 1; }
bash "$TOOLS/import-secrets.sh" "$SRC"; code=$?
[ "$code" = 0 ] || exit "$code"
# 從 ~/CloudSkills-install 的複本裝的：金鑰已經放好，複本刪掉（裡面有金鑰，不要留在電腦上）
# 先刪金鑰和第一版；整個資料夾最後刪（Windows 上正在跑的 bootstrap.sh 可能刪不掉，留著也沒關係，裡面已經沒有金鑰）
if [ "$(dirname "$SRC")" = "$LOCAL" ]; then
  rm -rf "${SRC:?}" "$LOCAL"/*.bundle
  rm -rf "${LOCAL:?}" 2>/dev/null || true
  echo "✓ 電腦裡的安裝複本已刪掉（金鑰已經放進 $CS_HOME/secrets/）"
fi
echo
echo "下一步：讀 $(cd "$TOOLS/../.." && pwd)/skills/mnt-setup/SKILL.md，照「一、安裝」做（先總檢查；金鑰已經放好了）。"
