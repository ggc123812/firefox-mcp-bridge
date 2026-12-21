# Firefox MCP Bridge — ChatGPT Web

**English** · [简体中文](./README.zh-CN.md) · [日本語](./README.ja.md) · [繁體中文](./README.zh-TW.md)

Connect a stdio MCP client such as Codex on desktop or in VS Code to [ChatGPT in Firefox](https://chatgpt.com/). Start a conversation in one client and continue it in another using the same conversation path.

**Select the answer and press F8** to return the selection and conversation path. Firefox fills the draft. Automatic sending is optional. The bridge does not collect replies automatically.

<p align="center"><img src="./docs/demo/animation.gif" width="460" alt="Illustration of two clients sharing a topic with manual sending and reply confirmation"></p>

## Before you start

Sign in to ChatGPT in the Firefox profile where you load the extension to use your account or continue a saved chat. Your Codex and ChatGPT accounts can differ. The Firefox account must have access to the conversation. Complete any sign-in or verification prompts in Firefox.

The bridge requires neither ChatGPT Plus nor an OpenAI API key. Available models and usage limits depend on your web account. Keep passwords, verification codes and cookies out of your MCP configuration.

## Set up on Ubuntu

**Quick install** · Run as a regular user from this directory with Python 3.11+ (including venv), Firefox and systemd user services. The script installs dependencies in `.runtime-web/venv`, registers `firefox_web` in your Codex configuration and starts a user service at login. It refuses to overwrite an existing unmanaged entry.

```bash
git clone https://github.com/ggc123812/firefox-mcp-bridge.git
cd firefox-mcp-bridge
./install.sh
```

In Firefox open `about:debugging#/runtime/this-firefox` → **Load Temporary Add-on** and select `.runtime-web/extension/manifest.json`. Run `./doctor.sh` to check the connection. After restarting Firefox load the extension again. Use `--no-codex` for another client or `--no-service` to start the bridge manually with `.runtime-web/venv/bin/python bridge.py serve`. Use the same flags for diagnostics and uninstall. Choose either the script or the manual method below.

**Script uninstall** · Run `./uninstall.sh` and remove the temporary add-on. Local runtime data and bindings are retained. For the quick install, run tests with `.runtime-web/venv/bin/python test_firefox.py`.

### Upgrade an existing quick install

From a clean checkout on main, run the commands below. Keep the original installer flags. Reload Firefox MCP Bridge · Web in `about:debugging#/runtime/this-firefox` and start a new MCP client session.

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

1. Keep the server running. Open `about:debugging#/runtime/this-firefox` in Firefox and choose **Load Temporary Add-on**. Select the generated `.runtime-web/extension/manifest.json` shown in the terminal. The source directory `web/` lacks the generated connection settings.
2. For Codex, open another terminal in the same directory and register the server.

```bash
codex mcp add firefox_web -- "$PWD/.venv/bin/python" "$PWD/firefox_mcp.py"
```

For other stdio MCP clients, use the absolute path to the virtual environment’s Python executable as the command and the absolute path to `firefox_mcp.py` as its argument. Allow 330 seconds for tool calls. The bridge waits up to 300 seconds for you to return a reply.

</details>

## Remember a project across clients

Give both clients the same project label or absolute project directory. Nested Git directories resolve to the nearest repository root. After the first confirmed reply with a stable path, the next call with the same project and topic opens that chat. These examples show MCP calls, not a Python script.

```python
firefox_ask("How many cycles in 0.2 s at 200 Hz?", project="rover", topic="imu")
firefox_ask("What if we triple the duration?", project="rover", topic="imu")
firefox_project(project="rover")
```

The default topic is `default`. Use `temporary=True` to skip local binding for a new chat. This does not change web history settings. An explicit path overrides an existing binding for one call. Use `firefox_project(project="rover", topic="imu", action="bind", conversation_path="/c/ID")` to replace it or `action="forget"` to detach it locally. Project identifiers, topics and paths stay in `.runtime-web/projects.sqlite3`. Check bindings when switching accounts.

## Architecture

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

## Send your first question

1. In a new client session, call `firefox_status()`. Look for `v3: true` and `busy: false`. The first value signals recent extension activity. Check your sign-in separately in Firefox.
2. Before asking, optionally check **自动发送后续问题** in the extension. This permits all connected MCP clients to send subsequent questions through your signed-in account until you uncheck it or reload the extension. Enable only for trusted clients. By default, review the filled draft and send it yourself.
3. Ask your client to run `firefox_ask("What is inertial navigation?")`. Firefox opens ChatGPT and the extension badge shows **1**.
4. Select the answer in the task tab and press **F8** once. This immediately shares the selected text and conversation path. If the shortcut fails, use the selection context menu or open the extension and click **确认回传**. You can also paste text.
5. Check `answer`, `path` and `source` in the client. Selection returns `user-selection`. Pasted text normally returns `user-paste`. If a draft blocks navigation, save it and any attachments before clearing it. Check the page before retrying.

## Continue a conversation

| Tool | Action |
|---|---|
| `firefox_status()` | Check the connection and pending task. |
| `firefox_ask(question)` | Start a new conversation. |
| `firefox_ask(question, conversation_path)` | Follow up in the specified conversation. |
| `firefox_read(question, conversation_path)` | Ask the user to share an existing reply without sending another message. |

Without a project, pass the same `path` to the second client. If it is empty, copy the `/c/…` portion of the URL from Firefox. The bridge handles one task at a time. Each question must fit on one line and contain at most 5,000 characters. Check the page before retrying a timeout. Cancelling the return step cannot undo a sent message.

## Privacy and maintenance

- The [extension manifest](./web/manifest.json) requests host access to `chatgpt.com` and `127.0.0.1`. Only use trusted clients. The text you confirm and the conversation path go back to the client.
- The bridge uses a dynamic port and local key. Questions and replies may remain in `.runtime-web/` after an interruption. Never publish this directory or a running copy of the extension.
- Reload the extension after restarting the bridge. Load it again after quitting Firefox. Review the applicable [Terms of Use](https://openai.com/policies/terms-of-use/). The bridge does not sign in for you or bypass verification.
- **Test** with a compatible `geckodriver` on your `PATH` by running `.venv/bin/python test_firefox.py`. The test uses a temporary Firefox profile and a local `demo.html` fixture. The production extension connects to ChatGPT.
- **Manual installation only:** uninstall by stopping the bridge with Ctrl+C, removing the temporary add-on in Firefox and running `codex mcp remove firefox_web` if registered.

This independent community project is unaffiliated with OpenAI and Mozilla. [MIT License](./LICENSE).
