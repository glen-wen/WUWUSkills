---
name: nudge
description: 提醒停滯任務的總控。排程用 `$nudge` 叫它，每次掃本機的對話、挑出停很久的、叫它們醒來跟使用者說做到哪和下一步。使用者說「提醒我有哪些事沒做完」「有哪些對話停很久了」「跑一次提醒」「設定提醒」「提醒的時間改一下」時使用。使用者想調整提醒規則時也進這支，例如「標題有報價的不用提醒」「這個對話做完了不要再提醒」「這個不用再提醒了」「週末不要提醒」「超過三天才提醒就好」「一次提醒少一點」「不要再提醒我了」。
---

# nudge：提醒停滯任務的總控

桌面版的 AI 不會主動提醒人。這組技能搭配排程，每天掃一次本機有哪些對話，挑出停滯的，傳一則訊息讓它醒來，用三四句話跟使用者說做到哪、還差什麼、下一步建議做什麼。

三支技能分工：

- `nudge`（這支）：排流程、留紀錄、分派使用者的調整要求。
- `nudge-scan`：看對話清單，照規則挑出該提醒的，產出發送清單。規則檔也歸它管。
- `nudge-send`：照清單傳訊息，記下傳了誰。傳不出去時改成整理一份「今天該回去看的事」。

「呼叫子技能」的意思是打開那支技能的 `SKILL.md` 照著做，做完回到這裡。子技能和這支裝在同一個地方，通常是 `~/.agents/skills/<名稱>/`（Codex），也可能在 `~/.codex/skills/`，Claude 是 `~/.claude/skills/`。三個都找不到就停下來，照 `mnt-report` 回報。

## 這台電腦上的檔案

全部放在 `~/.cloudskills/`（Windows 是 `%USERPROFILE%\.cloudskills\`），不在技能包裡，自動更新不會動到。

| 檔案 | 誰寫 | 內容 |
|---|---|---|
| `nudge-env.md` | 這支（探測時） | 這台電腦的實際條件：哪個 app、對話清單從哪讀、用什麼工具傳、走主線還是退路 |
| `nudge-rules.md` | `nudge-scan` | 使用者自己的規則，優先於預設 |
| `nudge-list.md` | `nudge-scan` | 最近一次的發送清單 |
| `nudge-log.jsonl` | `nudge-send` 的 `log.py` | 每次傳了誰、每次排程跑的結果 |

技能檔本身不要改。在這台直接改技能檔，隔天的自動更新會被擋下來。要調整的東西都寫進上面這些檔案；發現技能本身要改，見最後一節。

## 先分辨這次是哪一種

| 狀況 | 做什麼 |
|---|---|
| 排程叫的，或使用者說「跑一次提醒」 | 「一、跑一次提醒」 |
| 使用者要改規則（description 裡那些說法） | 呼叫 `nudge-scan`，做它的「改規則」那一節，做完回報一句改了什麼 |
| 使用者說「設定提醒」，或這台還沒設定過 | 「二、第一次設定」 |
| 使用者要改排程時間、停掉排程 | 照 `nudge-env.md` 記的排程做法改，改完更新 `nudge-env.md` 的排程那一項 |

## 一、跑一次提醒

1. **讀環境檔** `~/.cloudskills/nudge-env.md`。
   - 有：照裡面寫的做，下面各步驟提到「環境檔記的」都是指它。
   - 沒有，而且使用者在場：先做「二、第一次設定」。
   - 沒有，而且是排程在跑（沒人在場）：只做 `references/probe.md` 裡標「不用人在場」的項目，把結果寫進環境檔，傳送方式先記成退路，然後繼續往下。最後的回報加一句「提醒功能還沒完成設定，請在有空時跟我說『設定提醒』」。
2. **呼叫 `nudge-scan`**，拿到發送清單 `~/.cloudskills/nudge-list.md`。
   - 它回報讀不到對話清單：不要往下做。記一筆紀錄（見第 4 步，`--note` 寫原因），在這一場明講「這次讀不到對話清單，沒有提醒任何東西」，並用 `mnt-report` 回報。
   - 清單是空的：記一筆紀錄，回一句「今天沒有停滯的任務」，結束。
3. **呼叫 `nudge-send`**，照清單傳。
4. **留一行紀錄**：

   ```bash
   D="$HOME/.agents/skills"; [ -d "$D/nudge-send" ] || D="$HOME/.codex/skills"; [ -d "$D/nudge-send" ] || D="$HOME/.claude/skills"
   python3 "$D/nudge-send/scripts/log.py" run --listed <清單上幾個> --sent <實際傳出幾個> --mode <wake 或 list> --note "<有狀況才寫>"
   ```

   Windows 的 PowerShell：

   ```powershell
   $D="$env:USERPROFILE\.agents\skills"; if(!(Test-Path "$D\nudge-send")){$D="$env:USERPROFILE\.codex\skills"}; if(!(Test-Path "$D\nudge-send")){$D="$env:USERPROFILE\.claude\skills"}
   py -3 "$D\nudge-send\scripts\log.py" run --listed <幾個> --sent <幾個> --mode <wake 或 list>
   ```

   `py -3` 找不到就換成 `python`。
5. **在這一場回報**，三行以內：提醒了哪幾個（標題和停了幾天）、有沒有傳失敗的、有沒有因為規則跳過的。走退路時，這一場的回覆就是那份「今天該回去看的事」，不用另外再講。

這支和兩支子技能在整個流程裡都**不讀任何對話的內容**，只看標題、時間、狀態。

## 二、第一次設定

照 `references/probe.md` 一項一項查，寫出 `~/.cloudskills/nudge-env.md`。

- 這台是 Codex 桌面版：另外讀 `references/codex-setup.md`，裡面有兩件要實測的事和建排程的步驟。
- 這台是 Claude 桌面版：另外讀 `references/claude-desktop.md`。

`references/` 在這支技能的資料夾裡。找不到的話，技能包的位置是 `~/.cloudskills/repo_path.txt` 裡那個路徑的上一層，這份在它的 `skills/nudge/references/`。

設定完跟使用者說三件事：每天幾點會提醒、一次最多提醒幾個、想調整時直接用講的（舉一兩句例子）。

## 出錯和要改技能時

- 執行失敗（讀不到檔、工具報錯、排程沒跑）：`mnt-report`。
- 使用者覺得吵、提醒得不對、講了還是一直提醒：先照她的話改規則檔，再用 `mnt-complain` 記一筆。
- 發現技能本身要改（預設規則不合理、步驟缺一塊、這台的條件技能沒涵蓋）：不要改技能檔，用 `mnt-newskill` 的「改既有技能」送修改建議給維護者，`change_of` 填要改的那一支。
