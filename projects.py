"""Local opt-in conversation routing. No question or answer is persisted here."""
import fcntl
import re
from contextlib import contextmanager, closing
from pathlib import Path
import sqlite3
from bridge import base


def normalize(project, topic):
    project = project.strip()
    topic = " ".join(topic.split()).casefold() or "default"
    if len(project) > 512 or len(topic) > 64 or "\n" in project:
        raise ValueError("Invalid project or topic")
    if project.startswith("/"):
        root = Path(project).resolve()
        if not root.is_dir():
            raise ValueError("Project directory does not exist")
        for p in (root, *root.parents):
            git = p / ".git"
            if git.is_file() or (git / "HEAD").is_file():
                root = p
                break
        project = str(root)
    if not project and topic != "default":
        raise ValueError("A topic requires a project")
    return project, topic


def valid(path):
    return (
        isinstance(path, str)
        and bool(re.fullmatch(r"/c/[a-zA-Z0-9_-]+", path))
        and path not in {"/c/temporary", "/c/pending", "/c/new"}
        and not path.startswith(("/c/local-", "/c/local_"))
    )


@contextmanager
def registry():
    with (base / "routing.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(sqlite3.connect(base / "projects.sqlite3")) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS chats(project TEXT, topic TEXT, path TEXT NOT NULL, PRIMARY KEY(project,topic))"
            )
            yield db


def save(db, project, topic, path):
    if not valid(path):
        raise ValueError("Expected a stable /c/... path")
    db.execute("INSERT OR REPLACE INTO chats VALUES (?,?,?)", (project, topic, path))


def manage(project, topic, action, path):
    project, topic = normalize(project, topic)
    if not project:
        raise ValueError("Provide a project name or absolute directory")
    with registry() as db:
        if action == "bind":
            save(db, project, topic, path)
        elif action == "forget":
            db.execute(
                "DELETE FROM chats WHERE project=? AND topic=?", (project, topic)
            )
        elif action != "list":
            raise ValueError("Expected list, bind or forget")
        topics = dict(
            db.execute(
                "SELECT topic,path FROM chats WHERE project=? ORDER BY topic",
                (project,),
            )
        )
        return {"project": project, "topics": topics}


def route(send, question, path, project, topic, temporary=False, read_only=False):
    project, topic = normalize(project, topic)
    if temporary and (path or read_only):
        raise ValueError("Temporary mode starts a separate conversation")
    with registry() as db:
        saved = db.execute(
            "SELECT path FROM chats WHERE project=? AND topic=?", (project, topic)
        ).fetchone()
        target = "" if temporary else path or (saved[0] if saved else "")
        if target and not valid(target):
            raise ValueError("Invalid conversation path")
        if read_only and not target:
            raise ValueError("Specify a path or an existing project binding")
        action = "read" if read_only else "follow" if target else "ask"
        result = send(action, question, target)
        if result.get("error") or not result.get("answer"):
            return result
        if target and result.get("path") != target:
            return {"error": "Conversation changed. Verify the tab before retrying."}
        if project and not (temporary or read_only or saved):
            if valid(result.get("path")) and result.get("source") in ("user-paste", "user-selection"):
                save(db, project, topic, result["path"])
            else:
                result[
                    "warning"
                ] = "No stable, confirmed conversation path. Binding skipped."
        return result
