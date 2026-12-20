"""User-only bootstrap. Own a separate virtualenv and a delimited Codex entry."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tomllib
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime-web"
ENV = RUNTIME / "venv"
PY = ENV / "bin/python"
CONFIG = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "config.toml"
UNIT = (
    Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    / "systemd/user/firefox-mcp-web.service"
)
MARKER = ENV / ".bridge-owner"
BLOCK = f"""
# BEGIN firefox_web (Firefox MCP Bridge)
[mcp_servers.firefox_web]
command = {json.dumps(str(PY),ensure_ascii=False)}
args = [{json.dumps(str(ROOT/'firefox_mcp.py'),ensure_ascii=False)}]
tool_timeout_sec = 330
# END firefox_web
"""


def quote(path):
    return json.dumps(
        str(path).replace("%", "%%").replace("$", "$$"), ensure_ascii=False
    )


SERVICE = f"""[Unit]
Description=Firefox MCP Bridge (manual handoff)
[Service]
ExecStart={quote(PY)} {quote(ROOT/'bridge.py')} serve
UMask=0077
NoNewPrivileges=yes
Restart=on-failure
RestartSec=5
[Install]
WantedBy=default.target
"""


def run(*args):
    subprocess.run(args, check=True, cwd=ROOT)


def load(file):
    if file.is_symlink():
        raise SystemExit(f"Refusing to change symlink: {file}")
    return file.read_bytes().decode() if file.exists() else ""


def replace(file, old, new):
    if old == new:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as tmp:
        tmp.write(new.encode())
    tmp = Path(tmp.name)
    try:
        if load(file) != old:
            raise SystemExit(f"Concurrent change: {file}")
        tmp.replace(file)
    finally:
        tmp.unlink(missing_ok=True)


def doctor(args):
    checks = {
        "Python 3.11+": sys.version_info >= (3, 11),
        "Firefox": bool(shutil.which("firefox")),
        "MCP SDK": PY.exists()
        and subprocess.run(
            [PY, "-c", "from mcp.server.fastmcp import FastMCP"]
        ).returncode
        == 0,
        "Managed Codex entry": BLOCK in load(CONFIG),
        "Generated extension": (RUNTIME / "extension/manifest.json").exists(),
        "Firefox heartbeat": (RUNTIME / "v3").exists()
        and time.time() - (RUNTIME / "v3").stat().st_mtime < 12,
    }
    if args.no_codex:
        checks.pop("Managed Codex entry")
    if not args.no_service:
        checks["User service"] = (
            subprocess.run(
                ["systemctl", "--user", "is-active", "--quiet", UNIT.name]
            ).returncode
            == 0
        )
    for name, ok in checks.items():
        print("OK  " if ok else "CHECK", name)
    print("Manifest:", RUNTIME / "extension/manifest.json")
    print("Sign-in must be checked in Firefox.")
    return all(checks.values())


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "uninstall", "doctor"])
    parser.add_argument(
        "--no-service",
        action="store_true",
        help="Run the bridge manually instead of systemd",
    )
    parser.add_argument(
        "--no-codex", action="store_true", help="Leave Codex configuration unchanged"
    )
    args = parser.parse_args()
    if args.action == "doctor":
        return 0 if doctor(args) else 1
    if RUNTIME.is_symlink() or ENV.is_symlink():
        sys.exit("Unsafe runtime directory")
    if ENV.exists() and load(MARKER) != str(ROOT):
        sys.exit("Refusing to modify an unrelated environment")
    install = args.action == "install"
    if not args.no_codex:
        old = load(CONFIG)
        existing = tomllib.loads(old).get("mcp_servers", {})
        if "firefox_web" in existing and BLOCK not in old:
            sys.exit(
                "Existing firefox_web entry is not managed by this installer. Use --no-codex."
            )
        new = old if BLOCK in old else old + BLOCK
        if not install:
            new = old.replace(BLOCK, "")
        tomllib.loads(new)
    if not args.no_service:
        unit = load(UNIT)
        if UNIT.exists() and unit != SERVICE:
            sys.exit("Refusing to overwrite another service")
        if not shutil.which("systemctl"):
            sys.exit("No systemctl. Try --no-service.")
    if install:
        ENV.mkdir(parents=True, exist_ok=True)
        MARKER.write_text(str(ROOT))
        run(sys.executable, "-m", "venv", ENV)
        run(PY, "-m", "pip", "install", "-r", ROOT / "requirements.txt")
        run(PY, "-c", "from mcp.server.fastmcp import FastMCP")
        if not args.no_service:
            replace(UNIT, unit, SERVICE)
            run("systemctl", "--user", "daemon-reload")
            run("systemctl", "--user", "enable", "--now", UNIT.name)
            if unit:
                run("systemctl", "--user", "restart", UNIT.name)
            run("systemctl", "--user", "is-active", "--quiet", UNIT.name)
        if not args.no_codex:
            replace(CONFIG, old, new)
        if args.no_service:
            print("Start manually:", PY, ROOT / "bridge.py", "serve")
        if not shutil.which("firefox"):
            print("Install Firefox before loading the extension.")
        print(
            "Load or reload in about:debugging#/runtime/this-firefox:",
            RUNTIME / "extension/manifest.json",
        )
    else:
        if not args.no_service and unit:
            run("systemctl", "--user", "disable", "--now", UNIT.name)
            UNIT.unlink()
            run("systemctl", "--user", "daemon-reload")
        if not args.no_codex:
            replace(CONFIG, old, new)
        if (
            ENV.exists()
            and not UNIT.exists()
            and (not args.no_codex or BLOCK not in load(CONFIG))
        ):
            shutil.rmtree(ENV)
        print(
            "Remove the temporary extension in Firefox. Local bindings and runtime data retained in",
            RUNTIME,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
