# Firefox MCP Bridge — ChatGPT Web

[English](./README.md) · [简体中文](./README.zh-CN.md) · [日本語](./README.ja.md) · **繁體中文**

透過 Firefox，讓支援 stdio MCP 的用戶端（例如 Codex 桌面版和 VS Code 的 Codex 擴充功能）與 [ChatGPT 網頁版](https://chatgpt.com/) 交換問題和回答。只要沿用相同的對話路徑，就能在另一個用戶端接續討論。

**每一輪都由你決定傳送和分享的內容。** v0.2.0 可將問題填入網頁草稿。請核對後親自送出，再把想分享的回答貼回擴充功能並確認回傳。工具不會自動擷取回答或讀取 Cookie。

## 使用前需要登入嗎？

如要使用個人帳號或繼續先前的對話，請先在載入擴充功能的 Firefox 設定檔中登入 ChatGPT。Codex 和網頁版可使用不同帳號，網頁端帳號須有權存取該對話。登入狀態有效時無須每次重新登入。若網頁要求驗證，請在 Firefox 中完成。

橋接工具本身不需要 ChatGPT Plus 或 OpenAI API 金鑰。可用模型和使用額度取決於網頁端帳號。請勿將密碼、驗證碼或 Cookie 寫入 MCP 設定。

## 在 Ubuntu 上安裝

準備好 Firefox 和 Python 3.11，進入包含 `bridge.py` 的目錄，以一般使用者身分執行下列指令。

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

## 送出第一個問題

1. 在新的用戶端工作階段呼叫 `firefox_status()`，確認 `v3: true` 且 `busy: false`。`v3` 只表示服務最近收到擴充功能的連線請求，登入狀態請在 Firefox 中確認。
2. 請用戶端執行 `firefox_ask("什麼是慣性導航？")`。Firefox 會開啟 ChatGPT，擴充功能圖示會顯示 **1**。
3. 擴充功能目前使用簡體中文。點選「填入网页草稿」，核對帳號、文字和附件，再於網頁送出。若網頁版面變動，可從面板複製問題並自行貼上。
4. 複製回答，重新開啟面板，貼入下方文字方塊，點選「确认回传」。保持面板開啟，直到本機服務確認收到。
5. 用戶端會收到 `answer`、`path` 和 `source`。`source` 為 `user-paste` 代表文字由使用者貼上，尚未獨立核對是否與網頁原文一致。

## 接續對話

| 工具 | 用途 |
|---|---|
| `firefox_status()` | 查詢連線與任務狀態 |
| `firefox_ask(question)` | 開啟新對話 |
| `firefox_ask(question, conversation_path)` | 在指定的對話中追問 |
| `firefox_read(question, conversation_path)` | 請使用者貼回已有的回答，不傳送新訊息 |

切換用戶端時沿用同一個 `path`。若欄位為空，請複製網址列中以 `/c/…` 開頭的路徑。一次只能處理一項任務，問題限單行、最多 5,000 個字元。若操作逾時，請先檢查網頁，避免重複傳送。取消回傳無法撤回已送出的訊息。

## 隱私與維護

- [擴充功能資訊清單](./web/manifest.json) 只要求存取 `chatgpt.com` 和 `127.0.0.1` 的主機權限。你確認的文字與對話路徑都會回傳給用戶端，請只使用可信任的用戶端。
- 服務使用動態連接埠與本機金鑰。異常結束時，問題和回答可能留在 `.runtime-web/`。請勿公開這個目錄或散布執行中的擴充功能副本。
- 重新啟動服務後，請重新載入擴充功能。關閉 Firefox 後，需再次載入暫用附加元件。使用前請查閱適用的[服務條款](https://openai.com/policies/terms-of-use/)。工具不會代為登入或略過驗證。
- **測試**時將相容的 `geckodriver` 加入 `PATH`，再執行 `.venv/bin/python test_firefox.py`。測試使用暫時的 Firefox 設定檔及本機 `demo.html`，正式擴充功能則連線至 ChatGPT。
- **移除**時以 Ctrl+C 停止服務，在 Firefox 移除暫用附加元件。若已在 Codex 註冊，請執行 `codex mcp remove firefox_web`。

本專案由社群獨立開發，與 OpenAI 或 Mozilla 無隸屬關係。[MIT 授權條款](./LICENSE)
