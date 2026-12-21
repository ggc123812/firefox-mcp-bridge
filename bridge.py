import fcntl, shutil
import http.server, os, json, secrets, pathlib, sys, time, re, hmac

os.umask(0o077)
root = pathlib.Path(__file__).resolve().parent
base = root / ".runtime-web"
base.mkdir(exist_ok=True)
extension = base / "extension"
config = extension / "connection.js"


def write(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False))
    temp.replace(path)


def read(path):
    return json.loads(path.read_text())


queue = base / "queue.json"


def main():
    if sys.argv[1] in ("ask", "read", "follow"):
        lock = (base / "submit.lock").open("a")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("已有另一个客户端正在操作，请稍后重试")
        q = (sys.stdin.read() if sys.argv[2] == "-" else sys.argv[2]).strip()
        if not q or len(q) > 5000 or "\n" in q:
            sys.exit("请输入单行问题，最多 5000 字")
        if queue.exists() and read(queue)["expires"] > time.time():
            sys.exit("已有待处理问题")
        job = dict(
            id=secrets.token_hex(12),
            question=q,
            new="--new" in sys.argv,
            expires=time.time() + 300,
        )
        if sys.argv[1] == "follow":
            if not re.fullmatch(r"/c/[a-zA-Z0-9_-]+", sys.argv[3]):
                sys.exit("无效地址")
            job["askPath"] = sys.argv[3]
            job["new"] = False
        if sys.argv[1] == "read":
            if not re.fullmatch(r"/c/[a-zA-Z0-9_-]+", sys.argv[3]):
                sys.exit("无效对话地址")
            job["readPath"] = sys.argv[3]
            job["expected"] = job.pop("question")
            job["new"] = False
        job["v3only"] = os.getenv("FF_V3_ONLY") == "1"
        out = base / job["id"]
        write(queue, job)
        while time.time() < job["expires"]:
            if out.exists():
                print(out.read_text())
                out.unlink()
                return
            if not queue.exists() and not out.exists():
                sys.exit("已停止")
            time.sleep(0.5)
        sys.exit("超时，未自动重发")
    if sys.argv[1] == "stop":
        queue.unlink(missing_ok=True)
        return
    if sys.argv[1] != "serve":
        sys.exit("serve | ask 问题 [--new] | stop")

    guard = (base / "service.lock").open("a")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("Already running")
    queue.unlink(missing_ok=True)
    (base / "v3").unlink(missing_ok=True)
    port, key = 0, secrets.token_hex(32)
    extension.mkdir(exist_ok=True)
    for name in ("manifest.json", "background.js", "popup.js", "popup.html"):
        shutil.copyfile(root / "web" / name, extension / name)

    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *args):
            pass

        def handle_job(self):
            if self.headers.get("Host") != host or not hmac.compare_digest(
                self.headers.get("X-Demo", "").encode(), key.encode()
            ):
                return self.send_error(403)
            j = read(queue) if queue.exists() else {}
            now = time.time()
            if j.get("expires", 0) < now:
                j = {}
            data = {}
            if self.command == "GET" and self.path in ("/next", "/next?v=3"):
                marker = base / ("v3" if "?" in self.path else "v2")
                if not marker.exists() or now - marker.stat().st_mtime >= 3:
                    marker.touch()
                if self.path == "/next" and j.get("v3only"):
                    j = {}
                if j and not j.get("claimed"):
                    j["claimed"] = True
                    write(queue, j)
                    data = j
            elif self.command == "GET" and self.path == "/alive":
                if j.get("v3only") and j.get("claimed"):
                    marker = base / "v3"
                    if not marker.exists() or now - marker.stat().st_mtime >= 3:
                        marker.touch()
                data = {"id": j.get("id")}
            elif self.command == "POST" and self.path == "/result":
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 500000:
                    return self.send_error(400)
                result = json.loads(self.rfile.read(n))
                if not j or j["id"] != result.get("id"):
                    return self.send_error(409)
                write(base / j["id"], result)
                queue.unlink(missing_ok=True)
                data = {"ok": True}
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())

        do_GET = do_POST = handle_job

    http.server.HTTPServer.allow_reuse_address = True
    with http.server.HTTPServer(("127.0.0.1", int(port)), Handler) as srv:
        host = "127.0.0.1:" + str(srv.server_port)
        config.write_text(
            f'const port={srv.server_port},key="{key}";'
        )
        print("Load", extension / "manifest.json", flush=True)
        srv.serve_forever()


if __name__ == "__main__":
    main()
