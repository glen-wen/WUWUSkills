# WUWUSkills

WUWU 的技能包（私人 repo）。員工電腦只裝這一個 repo，每天自動更新。

```
WUWUSkills/
├── cloudskills/   通用的安裝、檢查、回報、抱怨（從 CloudSkills 同步過來，不要在這裡改）
├── skills/        WUWU 自己的業務 skill
└── knowledge/     公司知識庫：共通的規則、做法、常見錯誤
```

## cloudskills/ 怎麼來的

維護者在 CloudSkills 改好後跑 `tools/admin/sync-companies.sh`，它會整包覆蓋這裡的 `cloudskills/` 並存成一個版本。在這裡直接改會被擋下來（同步時偵測到改動就停）。

## 怎麼裝到員工電腦

維護者用 CloudSkills 的 `tools/admin/issue-machine.sh <代號> <名字> glen-wen/WUWUSkills` 發這台的金鑰（平台金鑰＋這個 repo 的唯讀下載鑰匙），用隨身碟或安裝碼帶過去，照 `cloudskills/docs/start.md` 裝到 `~/WUWUSkills`。員工不需要 GitHub 帳號，也不能推改動。

## skills/ 結構

```
skills/
  web/               做網頁的總控：分辨狀況、排路線、叫子技能、判斷意見屬於哪一層要不要退回
  web-*/             做網頁的十三支子技能，由 web 呼叫，使用者不會直接叫
  cue-*/             口頭禪技能四支：聽到她常講的話就啟動
  nudge*/            提醒技能三支：排程每天掃停滯的對話，叫它們醒來提醒她
  _shared/           共用的規則和腳本（不會被當成 skill 裝；從 ~/WUWUSkills/skills/_shared/ 引用）
  wuwu-check/        確認這個技能包有裝好
tools/
  check-skills.py    改了技能之後跑一次，檢查名稱、說明、互相引用的路徑
```

名稱一律用英文（Windows 上中文路徑容易出問題）。

### 網頁技能

只有 `web` 會被使用者的話觸發。做網頁一定經過四個環節，每個環節結束留一份定案檔在專案的 `_web/`，成品在 `site/`。

| 環節 | 技能 | 做什麼 | 定案檔 |
|---|---|---|---|
| 總控 | `web` | 分辨狀況、排路線、每個環節跟使用者確認、判斷要不要退回 | `_web/0_路線.md` |
| 一、資料蒐集 | `web-collect` | 三個管道：現有網站、使用者給的檔案、上網搜尋（各一份說明在它的 `references/`） | `_web/1_資料.md` |
| | `web-verify` | 專有名詞、數據、法規逐條查來源 | 同上 |
| 二、方向企劃 | `web-priority` | 請使用者排優先序 | `_web/2_方向.md` |
| | `web-strategy` | 選策略、點出最多三個重點、寫明這次不做什麼 | 同上 |
| 三、閱讀體驗 | `web-structure` | 分段、每段放什麼、需要什麼圖、節奏 | `_web/3_體驗.md` |
| | `web-interaction` | 互動機制 | 同上 |
| | `web-copy` | 每一段的文案 | 同上 |
| | `web-wireframe` | 灰階線框（選用） | `_web/wireframe.html` |
| 四、視覺設計 | `web-style` | 做兩到三個本質不同的風格預覽給使用者選 | `_web/4_視覺.md` |
| | `web-system` | 色票、字型、排版、元件 | 同上 |
| | `web-imagery` | 取用或生成每一段需要的圖 | 同上，圖在 `site/images/` |
| | `web-build` | 照定案檔實作，預設是不用安裝任何東西的 HTML、CSS、JavaScript | `site/` |
| | `web-critique` | 桌機和手機截圖、自己看過、修完再截 | 同上，截圖在 `_web/shots/` |

使用者提意見時，`web` 先判斷屬於哪一層（資料、方向、體驗、視覺）。屬於上游就退回那個環節重做，下游的定案檔標成失效。同一個環節改了三輪還不滿意，會停下來問是不是上一層的問題。

### 口頭禪技能

WUWU 專屬。觸發詞直接寫在每支技能的說明裡，要加新的就改說明再推一版。

| 技能 | 聽到什麼 | 做什麼 |
|---|---|---|
| `cue-rethink` | 「再想想」「不夠好，想看看怎麼改」 | 停手、先不看成品重想、定位問題在哪一層、提不同層的方案讓她選 |
| `cue-explain` | 「不太懂」「看不懂」 | 用簡單的話重講，卡點記在這台電腦的 `~/.cloudskills/cue/stuckpoints.md` |
| `cue-note` | 「我覺得不夠好」這類帶負面意思、但沒有要求重想的話 | 照常工作，另外記一筆，不追問、不告知 |
| `cue-learn` | 手動叫，之後掛每週排程 | 回頭看一週的對話紀錄，找出現三次以上的話，整理成候選口頭禪 |

四支的紀錄都用 `mnt cue` 送到回報平台（種類「口頭禪」，不寄信），維護者用 CloudSkills 的 `tools/admin/reports.py --kind cue` 看。

### 提醒技能

搭配桌面版排程每天跑兩次。目前是基礎架構，實際條件要由每台電腦的 AI 第一次跑時自己查，寫進那台的 `~/.cloudskills/nudge-env.md`。

| 技能 | 做什麼 |
|---|---|
| `nudge` | 總控，排程用 `$nudge` 叫它；使用者要調整提醒規則也進這支 |
| `nudge-scan` | 只看每個對話的標題、最後更新時間、狀態，照規則挑出該提醒的 |
| `nudge-send` | 逐一傳訊息叫醒對話；傳不出去就改成在排程那一場列出「今天該回去看的事」 |

使用者的調整存在她電腦上的 `~/.cloudskills/nudge-rules.md`，不改技能檔。在 Codex 桌面版上怎麼補完，見 `skills/nudge/references/codex-setup.md`。

### _shared/

| 路徑 | 內容 | 怎麼加 |
|---|---|---|
| `principles.md` | 大膽原則、品質底線、看過才算做完。每支網頁技能動手前都先讀 | |
| `strategies/` | 策略庫，一個策略一個檔，`web-strategy` 讀整個資料夾 | 加一個檔，照 `strategies/README.md` 的格式 |
| `styles/` | 風格庫，一個風格一個檔，`web-style` 讀整個資料夾 | 加一個檔，照 `styles/README.md` 的格式 |
| `shot/shot.py` | 截圖腳本：桌機和手機各截整頁和第一屏 | |
| `measure/measure.py` | 量網頁的正文字數、段落、圖數、同一頁重複用的圖 | |
| `cue/send.md` | 口頭禪紀錄怎麼送 | |
| `cue/user_lines.py` | 從 Codex 和 Claude 的對話紀錄列出使用者打的話，`cue-learn` 用 | |
