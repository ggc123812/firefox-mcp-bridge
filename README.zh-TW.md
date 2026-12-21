# Firefox MCP Bridge — ChatGPT Web

[English](./README.md) · [简体中文](./README.zh-CN.md) · [日本語](./README.ja.md) · **繁體中文**

透過 Firefox，讓支援 stdio MCP 的用戶端（例如 Codex 桌面版和 VS Code 的 Codex 擴充功能）與 [ChatGPT 網頁版](https://chatgpt.com/) 交換問題和回答。只要沿用相同的對話路徑，就能在另一個用戶端接續討論。

**選取回答後按 F8** 即可回傳選取的文字和對話路徑。擴充功能會填入草稿，可選擇自動傳送。工具不會自動擷取回答。

<p align="center"><img src="./docs/demo/animation.gif" width="460" alt="流程示意：兩個用戶端共用主題，使用者確認傳送並貼回回答"></p>

## 使用前需要登入嗎？

如要使用個人帳號或繼續先前的對話，請先在載入擴充功能的 Firefox 設定檔中登入 ChatGPT。Codex 和網頁版可使用不同帳號，網頁端帳號須有權存取該對話。登入狀態有效時無須每次重新登入。若網頁要求驗證，請在 Firefox 中完成。

橋接工具本身不需要 ChatGPT Plus 或 OpenAI API 金鑰。可用模型和使用額度取決於網頁端帳號。請勿將密碼、驗證碼或 Cookie 寫入 MCP 設定。

## 在 Ubuntu 上安裝

**快速安裝** · 在專案根目錄以一般使用者身分執行。需要 Firefox、Python 3.11 以上版本（含 venv）與 systemd 使用者服務。指令碼會將相依套件安裝至 `.runtime-web/venv`，在 Codex 註冊 `firefox_web`，並啟動服務及設定登入時自動啟動。若已有其他同名設定則會停止。

```bash
git clone https://github.com/ggc123812/firefox-mcp-bridge.git
cd firefox-mcp-bridge
./install.sh
```

在 Firefox 開啟 `about:debugging#/runtime/this-firefox`，選擇「載入暫用附加元件」，指定 `.runtime-web/extension/manifest.json`。執行 `./doctor.sh` 檢查連線。重啟 Firefox 後請再次載入擴充功能。其他用戶端可加上 `--no-codex`；無 systemd 時加上 `--no-service`，自行執行 `.runtime-web/venv/bin/python bridge.py serve`。診斷與移除請沿用相同選項。快速安裝與下方手動安裝擇一即可。

**使用指令碼移除** · 執行 `./uninstall.sh` 並移除暫用擴充功能。本機執行資料與專案綁定會保留。快速安裝後請以 `.runtime-web/venv/bin/python test_firefox.py` 執行測試。

### 升級以指令碼安裝的版本

在沒有本機變更的 main 分支執行下列指令，沿用原安裝參數。到 `about:debugging#/runtime/this-firefox` 重新載入 Firefox MCP Bridge · Web，再開啟新的用戶端工作階段。

```bash
git pull --ff-only
./install.sh
```

<details>
<summary>Manual setup · 手动安装 · 手動セットアップ · 手動安裝</summary>

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python bridge.py serve
```

1. 保持服務執行。在 Firefox 開啟 `about:debugging#/runtime/this-firefox`，選擇「載入暫用附加元件」，指定終端機顯示的 `.runtime-web/extension/manifest.json`。這份檔案包含啟動時產生的連線設定，請勿直接載入 `web/` 目錄。
2. 若使用 Codex，請在同一目錄另開終端機，註冊 MCP 服務。

```bash
codex mcp add firefox_web -- "$PWD/.venv/bin/python" "$PWD/firefox_mcp.py"
```

其他支援 stdio 的 MCP 用戶端可將虛擬環境中 Python 執行檔的絕對路徑設為指令，並將 `firefox_mcp.py` 的絕對路徑設為引數。服務最多等待 300 秒，建議將工具逾時設為 330 秒，預留手動操作時間。

</details>

## 跨用戶端沿用專案對話

在兩個用戶端指定相同的專案名稱或絕對目錄。Git 子目錄會對應到最近的儲存庫根目錄。首次確認回傳且取得穩定路徑後，同專案同主題的提問會沿用原對話。以下為 MCP 呼叫範例，無法作為獨立 Python 程式執行。

```python
firefox_ask("How many cycles in 0.2 s at 200 Hz?", project="rover", topic="imu")
firefox_ask("What if we triple the duration?", project="rover", topic="imu")
firefox_project(project="rover")
```

預設主題為 `default`。使用 `temporary=True` 可另開對話且不儲存本機綁定，不影響網頁歷史設定。指定路徑只會在當次取代既有綁定。使用 `firefox_project(project="rover", topic="imu", action="bind", conversation_path="/c/ID")` 重新綁定，或用 `action="forget"` 解除本機綁定。專案識別碼、主題與對話路徑保存在 `.runtime-web/projects.sqlite3`。切換帳號後請確認綁定。

## 系統架構

```mermaid
flowchart TD
    A["MCP client A"] -->|stdio| M["firefox_web"]
    B["MCP client B"] -->|stdio| M
    M <-->|project + topic| D[("Local SQLite")]
    M <-->|single task| P["Python bridge"]
    P <-->|localhost| F["Firefox extension"]
    F -->|draft| U["User review"]
    U -->|send| W["ChatGPT Web"]
    W -->|user copies reply| U
    U -->|select + F8| F
```

## 送出第一個問題

1. 在新的用戶端工作階段呼叫 `firefox_status()`，確認 `v3: true` 且 `busy: false`。`v3` 只表示服務最近收到擴充功能的連線請求，登入狀態請在 Firefox 中確認。
2. 預設由你核對草稿並送出。如需自動傳送，提問前在擴充功能勾選「自动发送后续问题」。所有已連線的 MCP 用戶端都能透過目前帳號傳送後續問題，請只在信任這些用戶端時啟用。取消勾選或重新載入即可關閉。
3. 請用戶端執行 `firefox_ask("什麼是慣性導航？")`。Firefox 會開啟 ChatGPT，擴充功能圖示會顯示 **1**。
4. 在任務分頁選取回答，按一次 **F8**，立即回傳文字和對話路徑。若快捷鍵無效，可使用右鍵選單，或在面板確認預覽後點「确认回传」，也可手動貼上。
5. 檢查 `answer`、`path` 和 `source`。選取回傳為 `user-selection`，貼上通常為 `user-paste`。若草稿阻擋頁面載入，請先儲存文字及附件，再清空草稿。重試前先確認網頁。

## 接續對話

| 工具 | 用途 |
|---|---|
| `firefox_status()` | 查詢連線與任務狀態 |
| `firefox_ask(question)` | 開啟新對話 |
| `firefox_ask(question, conversation_path)` | 在指定的對話中追問 |
| `firefox_read(question, conversation_path)` | 請使用者貼回已有的回答，不傳送新訊息 |

未指定專案時，切換用戶端請沿用同一個 `path`。若欄位為空，請複製網址列中以 `/c/…` 開頭的路徑。一次只能處理一項任務，問題限單行、最多 5,000 個字元。若操作逾時，請先檢查網頁，避免重複傳送。取消回傳無法撤回已送出的訊息。

## 隱私與維護

- [擴充功能資訊清單](./web/manifest.json) 只要求存取 `chatgpt.com` 和 `127.0.0.1` 的主機權限。你確認的文字與對話路徑都會回傳給用戶端，請只使用可信任的用戶端。
- 服務使用動態連接埠與本機金鑰。異常結束時，問題和回答可能留在 `.runtime-web/`。請勿公開這個目錄或散布執行中的擴充功能副本。
- 重新啟動服務後，請重新載入擴充功能。關閉 Firefox 後，需再次載入暫用附加元件。使用前請查閱適用的[服務條款](https://openai.com/policies/terms-of-use/)。工具不會代為登入或略過驗證。
- **測試**時將相容的 `geckodriver` 加入 `PATH`，再執行 `.venv/bin/python test_firefox.py`。測試使用暫時的 Firefox 設定檔及本機 `demo.html`，正式擴充功能則連線至 ChatGPT。
- 僅限手動安裝，移除時以 Ctrl+C 停止服務，在 Firefox 移除暫用附加元件。若已在 Codex 註冊，請執行 `codex mcp remove firefox_web`。

本專案由社群獨立開發，與 OpenAI 或 Mozilla 無隸屬關係。[MIT 授權條款](./LICENSE)
