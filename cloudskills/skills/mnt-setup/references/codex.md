# 在 Codex 裡執行（以及指令出錯時）

這套 skill 的指令是 bash 寫的，Claude Code 直接用 bash 跑。Codex 不一樣：

- **Windows 上 Codex 的終端機是 PowerShell**。bash 指令要包一層 Git Bash：

```powershell
& "C:\Program Files\Git\bin\bash.exe" -lc '這裡放 bash 指令'
```

  `winget`、`python …` 這類指令在 PowerShell 可以直接跑（`python3` 換成 `python` 或 `py -3`）。
- **Codex 的沙盒會擋這些**，要申請使用者同意（提高權限）再跑，不要在沙盒裡硬跑、也不要放棄：
  - 安裝軟體（`toolkit.py install`、winget、下載語音模型）
  - 改 `~/.codex/config.toml`（`agent-defaults.py`；Codex 不准程式改自己的設定檔）
  - 連網路（`mnt health`、`connect-github.sh`、`redeem.py`、`update.sh`）
  - 結果出現 `"blocked": true` 或「沒有權限寫入設定檔」，也是同樣處理。
- Codex 讀 skill 的資料夾是 `~/.agents/skills`（`install-local.sh` 偵測到 Codex 會自動裝過去）。

## 其他常見的指令問題

| 狀況 | 怎麼辦 |
|---|---|
| `python3` 找不到（Windows） | 換成 `python` 或 `py -3`；都沒有就是還沒裝 Python |
| Windows 上 `python3` 什麼都不印 | 那是微軟商店的假 python3，用 `python` |
| 剛裝好的軟體找不到 | 請使用者重開 Claude Code／Codex |
| 路徑有空格或中文 | 路徑一律加雙引號 |
