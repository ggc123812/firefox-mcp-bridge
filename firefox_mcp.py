import os, sys, subprocess, json, time, re
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from bridge import base, queue
import projects, sqlite3

mcp = FastMCP("firefox_web")


@mcp.tool()
def firefox_status() -> dict:
    """Check local Firefox bridge and extension heartbeat without opening or reading a chat."""
    status = {}
    for ver in ("v2", "v3"):
        marker = base / ver
        status[ver] = marker.exists() and time.time() - marker.stat().st_mtime < 12
    status["busy"] = queue.exists() and time.time() - queue.stat().st_mtime < 300
    return status


def execute(action, text, path):
    if path and not re.fullmatch("/c/[a-zA-Z0-9_-]+", path):
        return {"error": "请使用 /c/ 开头的会话路径"}
    if not firefox_status()["v3"]:
        return {"error": "未检测到 Firefox 扩展，请检查是否载入或暂停"}
    cmd = [
        sys.executable,
        str(Path(__file__).with_name("bridge.py")),
        action,
        "-",
        path or "--new",
    ]
    res = subprocess.run(
        cmd,
        input=text,
        capture_output=True,
        text=True,
        env=dict(os.environ, FF_V3_ONLY="1"),
        timeout=310,
    )
    if res.returncode:
        return {"error": res.stderr.strip()}
    data = json.loads(res.stdout)
    return data


def checked(fn, *args):
    try:
        return fn(*args)
    except BlockingIOError:
        return {"error": "Another client is using the bridge"}
    except (ValueError, sqlite3.Error, OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}


@mcp.tool()
def firefox_project(
    project: str,
    topic: str = "default",
    action: str = "list",
    conversation_path: str = "",
) -> dict:
    """List the project's saved topics. Only on explicit request bind a /c/... path or forget a binding locally. Use a stable project label or absolute directory."""
    return checked(projects.manage, project, topic, action, conversation_path)


@mcp.tool()
def firefox_ask(
    question: str,
    conversation_path: str = "",
    project: str = "",
    topic: str = "default",
    temporary: bool = False,
) -> dict:
    """Prepare a question and wait for a user-selected or pasted reply. Firefox may send the question immediately if the user enabled automatic sending. Set project to a stable label or project directory to remember chats by topic. Reuse existing topics. An explicit path overrides the saved destination for one call. Temporary skips binding. Never resend on timeout."""
    return checked(
        projects.route, execute, question, conversation_path, project, topic, temporary
    )


@mcp.tool()
def firefox_read(
    question: str,
    conversation_path: str = "",
    project: str = "",
    topic: str = "default",
) -> dict:
    """Request an existing answer by explicit selection or paste using an explicit path or stored project and topic. Never sends a new question."""
    return checked(
        projects.route,
        execute,
        question,
        conversation_path,
        project,
        topic,
        False,
        True,
    )


if __name__ == "__main__":
    mcp.run()
