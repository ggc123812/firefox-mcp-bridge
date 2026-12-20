# Firefox MCP Bridge — ChatGPT Web

[English](./README.md) · **简体中文** · [日本語](./README.ja.md) · [繁體中文](./README.zh-TW.md)

在支持 stdio MCP 的客户端与 Firefox 中的 [ChatGPT](https://chatgpt.com/) 之间传递问题和回答。适用于 Codex 桌面端和 VS Code 中的 Codex 插件等客户端。独立社区项目，未获 OpenAI 或 Mozilla 官方背书。

**0.3.0 是用户参与的网页版连接工具。** MCP 请求会打开 ChatGPT 页面。你在扩展中检查问题并填入草稿，自己点击网页发送。复制想分享的回答，粘贴到扩展中并确认回传。工具不自动提取网页回答，不读取 Cookie，也不需要 API Key。

<p align="center"><img src="./docs/demo/animation.gif" width="460" alt="示意动画：两个客户端共享专题，用户审核发送并粘贴回传"></p>

## 使用前需要登录吗？

**要使用个人账号或继续历史对话，请先在加载扩展的 Firefox 中登录 [ChatGPT 网页版](https://chatgpt.com/)。** 只要网页登录仍然有效，就不用每轮重新登录。若网页提示登录或验证，请在 Firefox 中自行完成。

- **账号独立。** 登录 Codex 不会自动登录 Firefox 中的 ChatGPT。两端可以使用不同账号。继续已有对话时，网页端账号必须有权访问该对话。
- **无需额外凭据。** 桥接工具本身不要求 ChatGPT Plus 或 OpenAI API Key。网页可用的模型和额度取决于网页端账号。不要把密码、验证码或 Cookie 填进 MCP 配置。
- **在线状态与登录状态分开检查。** `firefox_status` 返回 `v3: true` 只表示本机服务近期收到了扩展的连接请求。请在网页上确认当前账号和目标对话。
- **每轮仍需手动发送和回传。** 公开版 0.3.0 可帮你填入问题。请在网页上确认发送，再将回答粘贴到扩展面板并点击「确认回传」。

## 安装（Ubuntu、Firefox、Python 3.11）

**快速安装** · 在项目根目录以普通用户运行，需要 Firefox、Python 3.11 及以上版本（含 venv）和 systemd 用户服务。脚本将依赖装到 `.runtime-web/venv`，在 Codex 中注册 `firefox_web`，启动用户服务并设置登录自启。遇到非本脚本创建的同名配置会停止。

```bash
./install.sh
```

打开 Firefox 的 `about:debugging#/runtime/this-firefox`，点击「临时载入附加组件」，选择 `.runtime-web/extension/manifest.json`。运行 `./doctor.sh` 检查连接。Firefox 重启后需重新加载扩展。其他客户端可加 `--no-codex` 跳过注册；无 systemd 时加 `--no-service`，自行执行 `.runtime-web/venv/bin/python bridge.py serve`。诊断与卸载使用相同选项。快速安装与下方手动安装二选一。

**脚本卸载** · 执行 `./uninstall.sh` 并移除临时扩展。本地运行数据和项目绑定会保留。快速安装后用 `.runtime-web/venv/bin/python test_firefox.py` 运行测试。

<details>
<summary>Manual setup · 手动安装 · 手動セットアップ · 手動安裝</summary>

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python bridge.py serve
```

1. 在 Firefox 登录你想使用的 ChatGPT 账号。打开 `about:debugging#/runtime/this-firefox`，选择「临时载入附加组件」，载入终端显示的 `.runtime-web/extension/manifest.json`。这里包含现场生成的本机连接配置。不要直接加载 web 目录。
2. 保持服务运行，在同一目录另开终端注册工具。以下命令只供使用 Codex 的用户执行。

```bash
codex mcp add firefox_web -- "$PWD/.venv/bin/python" "$PWD/firefox_mcp.py"
```

其他 MCP 客户端可用虚拟环境 Python 的绝对路径作为命令，以 firefox_mcp.py 的绝对路径为参数。建议设置 330 秒工具超时，给手动操作留出时间。服务端任务最多等待 300 秒。

</details>

## 跨客户端复用项目对话

在两个客户端传入相同的项目名或项目绝对目录。Git 子目录按最近的仓库根目录归类。第一次确认回传且获得稳定路径后，同项目同专题的后续提问会复用原对话。以下是 MCP 调用示例，不是独立的 Python 脚本。

```python
firefox_ask("How many cycles in 0.2 s at 200 Hz?", project="rover", topic="imu")
firefox_ask("What if we triple the duration?", project="rover", topic="imu")
firefox_project(project="rover")
```

默认专题名为 `default`。用 `temporary=True` 另开对话且不记录本地绑定，网页历史设置不变。显式路径只在本轮覆盖已有绑定。使用 `firefox_project(project="rover", topic="imu", action="bind", conversation_path="/c/ID")` 改绑，或用 `action="forget"` 解除本地绑定。项目标识、专题名和对话路径保存在 `.runtime-web/projects.sqlite3`，切换账号后请核对。

## 系统架构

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
    U -->|paste and confirm| F
```

## 完成第一轮对话

1. 新开客户端会话，要求调用 firefox_status，确认 v3 为 true、busy 为 false。v3 表示通信协议版本。
2. 例如「用 firefox_web 的 firefox_ask 问网页版 ChatGPT，什么是惯性导航？」浏览器将打开真实网页，扩展图标显示 1。
3. 打开扩展，点击「填入网页草稿」。核对账号、内容和附件后在网页上发送。如果网页布局变化，请从面板复制问题手动填写。
4. 从网页复制回答，重新打开扩展，粘贴到下方文本框，点「确认回传」。保持面板打开直到看到本机回执。
5. 客户端获得 answer、path 和 source。source 为 user-paste，表明文字由用户提供。不要把粘贴文本当作经过独立验证的网页记录。

| MCP 工具 | 用法 |
|---|---|
| firefox_status() | 查询连接和任务状态 |
| firefox_ask(question) | 打开新对话，等待用户交回答案 |
| firefox_ask(question, conversation_path) | 在指定对话追问，例如路径 /c/实际编号 |
| firefox_read(question, conversation_path) | 请用户提供已有回答，不发新消息 |

不使用项目绑定时，跨客户端接续需传递同一个 path。若 path 为空，在地址栏确认会话路径。一次只处理一条任务，每条问题限单行 5000 字符。超时后先核对网页，避免重复发送。取消回传不会撤回已发消息。

## 隐私与维护

- [扩展清单](./web/manifest.json) 仅请求 chatgpt.com 和 IPv4 本机回环地址的主机权限。回传内容包括确认的文本和会话路径。仅使用可信的 MCP 客户端，不发送未获授权的私有数据。
- bridge.py 使用动态端口和本地密钥。问题和回答可能短暂写入 .runtime-web，异常退出后可能残留。切勿发布此目录或打包运行中的扩展。服务每次重启后需重新载入扩展，Firefox 退出后临时扩展会移除。
- 使用前查阅适用的[服务条款](https://openai.com/policies/terms-of-use/)。本项目不提供自动抓取回答、绕过验证或代替用户登录的功能。
- 安装匹配的 geckodriver 并加入 PATH 后运行 `.venv/bin/python test_firefox.py`。测试专用副本会把站点替换成本机 demo.html，在临时 Firefox 中模拟用户操作。正式扩展不含测试脚本。
- 仅手动安装时，卸载请按 Ctrl+C 停止服务，在 Firefox 调试页移除临时扩展，若已注册则执行 `codex mcp remove firefox_web`。

## License

[MIT 许可证](./LICENSE)。
