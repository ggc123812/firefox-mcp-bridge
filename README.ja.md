# Firefox MCP Bridge — ChatGPT Web

[English](./README.md) · [简体中文](./README.zh-CN.md) · **日本語** · [繁體中文](./README.zh-TW.md)

デスクトップ版 Codex や VS Code の Codex 拡張機能など、stdio に対応する MCP クライアントから [Firefox 上の ChatGPT](https://chatgpt.com/) に質問を渡せます。会話のパスを共有すると、別のクライアントから同じ会話を続けられます。

**質問の送信も回答の共有も、ユーザーが確認して行います。** v0.3.0 では拡張機能が質問の下書きを入力します。内容を確認して Web 上で送信し、共有したい回答を拡張機能に貼り付けてください。回答の自動取得や Cookie の読み取りは行いません。

<p align="center"><img src="./docs/demo/animation.gif" width="460" alt="2 つのクライアントでトピックを共有し、ユーザーが送信と返送を確認する流れ"></p>

## ログインと利用条件

自分のアカウントを使う場合や過去の会話を続ける場合は、拡張機能を読み込む Firefox プロファイルで ChatGPT にログインしてください。Codex と ChatGPT には別々のアカウントを使えます。Firefox 側のアカウントに対象の会話へのアクセス権が必要です。再ログインや本人確認を求められたら、Firefox で手続きを完了してください。

ブリッジの利用に ChatGPT Plus や OpenAI API キーは不要です。利用できるモデルや利用上限は Web 側のアカウントによって異なります。パスワード、確認コード、Cookie を MCP の設定に記入しないでください。

## Ubuntu でのセットアップ

**クイックインストール** · Firefox、Python 3.11 以上（venv を含む）、systemd のユーザーサービスが必要です。リポジトリのルートで一般ユーザーとして実行してください。スクリプトは依存パッケージを `.runtime-web/venv` にインストールし、Codex に `firefox_web` を登録してサービスを起動します。次回のログイン時にも自動起動します。既存の同名設定が管理対象外の場合は停止します。

```bash
./install.sh
```

Firefox の `about:debugging#/runtime/this-firefox` で「一時的なアドオンを読み込む」を選び、`.runtime-web/extension/manifest.json` を指定します。`./doctor.sh` で接続を確認します。Firefox の再起動後は再度読み込んでください。他のクライアントには `--no-codex` を使います。systemd がない場合は `--no-service` を指定し、`.runtime-web/venv/bin/python bridge.py serve` を実行します。診断と削除にも同じオプションを使います。下記の手動インストールとの併用は不要です。

**スクリプトで削除する場合** · `./uninstall.sh` を実行し、一時的なアドオンを削除します。実行データと関連付けは残ります。クイックインストール後のテストには `.runtime-web/venv/bin/python test_firefox.py` を使います。

<details>
<summary>Manual setup · 手动安装 · 手動セットアップ · 手動安裝</summary>

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python bridge.py serve
```

1. サーバーを起動したまま、Firefox で `about:debugging#/runtime/this-firefox` を開き、「一時的なアドオンを読み込む」を選びます。端末に表示された `.runtime-web/extension/manifest.json` を指定してください。`web/` には起動時に生成される接続設定が含まれていません。
2. Codex を使う場合は、同じディレクトリで別の端末を開き、サーバーを登録します。

```bash
codex mcp add firefox_web -- "$PWD/.venv/bin/python" "$PWD/firefox_mcp.py"
```

ほかの stdio 対応クライアントでは、仮想環境の Python 実行ファイルの絶対パスをコマンドに、`firefox_mcp.py` の絶対パスを引数に指定します。ブリッジは回答の返送を最大 300 秒待つため、ツールのタイムアウトは 330 秒を推奨します。

</details>

## プロジェクトごとに会話を引き継ぐ

両方のクライアントで同じプロジェクト名または絶対ディレクトリを指定します。Git のサブディレクトリは最も近いリポジトリのルートにまとめられます。初回の回答を返送して有効なパスを取得すると、次回から同じプロジェクトとトピックの会話を再利用します。以下は MCP の呼び出し例です。

```python
firefox_ask("How many cycles in 0.2 s at 200 Hz?", project="rover", topic="imu")
firefox_ask("What if we triple the duration?", project="rover", topic="imu")
firefox_project(project="rover")
```

既定のトピックは `default` です。`temporary=True` は新しい会話を開き、ローカルに関連付けません。Web の履歴設定は変わりません。明示したパスは既存の関連付けよりその回だけ優先されます。`firefox_project(project="rover", topic="imu", action="bind", conversation_path="/c/ID")` で変更し、`action="forget"` でローカルの関連付けを解除します。プロジェクト名、トピック、パスは `.runtime-web/projects.sqlite3` に保存されます。アカウント変更時には関連付けを確認してください。

## システム構成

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

## 最初の質問を送る

1. クライアントの新しいセッションで `firefox_status()` を呼び出し、`v3: true` と `busy: false` を確認します。`v3` は拡張機能との最近の通信を示します。ログイン状態は Firefox で確認してください。
2. クライアントに `firefox_ask("慣性航法とは何ですか？")` の実行を依頼します。Firefox に ChatGPT が開き、拡張機能のアイコンに **1** が表示されます。
3. 拡張機能の画面は簡体字中国語です。「填入网页草稿」（下書きを入力）をクリックします。アカウント、本文、添付ファイルを確認し、Web 上で送信します。入力できない場合はパネルから質問をコピーしてください。
4. 回答をコピーし、パネルを再度開いて下の欄に貼り付けます。「确认回传」（回答を返す）をクリックし、受信確認が表示されるまでパネルを開いたままにします。
5. クライアントには `answer`、`path`、`source` が返ります。`source` が `user-paste` の場合、本文はユーザーが貼り付けたもので、原文との一致は検証されていません。

## 会話を続ける

| ツール | 動作 |
|---|---|
| `firefox_status()` | 接続と処理状況を確認します。 |
| `firefox_ask(question)` | 新しい会話を開きます。 |
| `firefox_ask(question, conversation_path)` | 指定した会話で追加の質問をします。 |
| `firefox_read(question, conversation_path)` | 新しいメッセージを送らず、既存の回答の貼り付けを依頼します。 |

プロジェクトを指定しない場合は、別のクライアントでも同じ `path` を指定してください。空の場合はアドレスバーの `/c/…` 部分を使います。同時に処理できるのは 1 件です。質問は 1 行、5,000 文字以内に収めてください。タイムアウト時は再送前に画面を確認してください。返送をキャンセルしても送信済みの質問は取り消せません。

## プライバシーと保守

- [拡張機能のマニフェスト](./web/manifest.json) が要求するホスト権限は `chatgpt.com` と `127.0.0.1` に限られます。確認した本文と会話のパスがクライアントに渡るため、信頼できるクライアントだけを使用してください。
- ブリッジは動的ポートとローカルキーを使います。異常終了すると質問や回答が `.runtime-web/` に残ることがあります。このディレクトリや実行中の拡張機能のコピーは公開しないでください。
- サーバーの再起動後は拡張機能を再読み込みします。Firefox を終了した場合は、一時的なアドオンをもう一度読み込んでください。[利用規約](https://openai.com/policies/terms-of-use/) をご確認ください。ログインの代行や認証の回避は行いません。
- **テスト**には対応する `geckodriver` を `PATH` に追加し、`.venv/bin/python test_firefox.py` を実行します。テストは一時プロファイルとローカルの `demo.html` を使用します。通常の拡張機能は ChatGPT に接続します。
- 手動インストールの場合のみ、削除するには Ctrl+C でサービスを停止し、Firefox で一時的なアドオンを削除します。Codex に登録した場合は `codex mcp remove firefox_web` を実行します。

本プロジェクトは独立したコミュニティによるもので、OpenAI および Mozilla とは提携していません。[MIT ライセンス](./LICENSE)
