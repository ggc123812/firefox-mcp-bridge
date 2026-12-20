import os, subprocess, urllib.request as u, time, json, base64, zipfile, io, pathlib, socket, threading, http.server


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


p = port()
import sys, shutil, tempfile

tmp = tempfile.TemporaryDirectory()
root = pathlib.Path(tmp.name)
for name in ["bridge.py", "demo.html", "firefox_mcp.py", "projects.py"]:
    shutil.copy(name, root)
shutil.copytree("web", root / "web")


class Page(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        self.path = "/demo.html"
        super().do_GET()


demo = http.server.HTTPServer(("127.0.0.1", 0), Page)
threading.Thread(target=demo.serve_forever, daemon=True).start()
site = "http://127.0.0.1:" + str(demo.server_port)

os.chdir(root)
proc = subprocess.Popen(["geckodriver", "--port", str(p)], stdout=subprocess.DEVNULL)
op = u.build_opener(u.ProxyHandler({}))


def call(path, data=None, method=None):
    req = u.Request(
        "http://127.0.0.1:" + str(p) + path,
        None if data is None else json.dumps(data).encode(),
        {"Content-Type": "application/json"},
        method=method,
    )
    try:
        return json.load(op.open(req, timeout=35))["value"]
    except u.HTTPError as ex:
        raise Exception(ex.read()[:400])


server = subprocess.Popen(
    [sys.executable, "bridge.py", "serve"], stdout=subprocess.PIPE
)
assert server.stdout.readline().startswith(b"Load ")
sid = None
try:
    for i in range(50):
        try:
            call("/status")
            break
        except OSError:
            time.sleep(0.2)
    sid = "/session/" + call(
        "/session",
        {
            "capabilities": {
                "alwaysMatch": {"moz:firefoxOptions": {"args": ["-headless"]}}
            }
        },
    )["sessionId"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in pathlib.Path(".runtime-web/extension").iterdir():
            t = f.read_text().replace("https://chatgpt.com", site)
            if f.name == "manifest.json":
                m = json.loads(t)
                m["permissions"] = ["http://127.0.0.1/*"]
                m["background"]["scripts"].append("simulate.js")
                t = json.dumps(m)
            z.writestr(f.name, t)
        z.writestr(
            "simulate.js",
            """
const delay=n=>new Promise(r=>setTimeout(r,n));
let last;
setInterval(async()=>{
 if(!active?.tabId||active.id===last)return;
 last=active.id;
 const tab=active.tabId;
 await delay(800);
 const frame=document.createElement('iframe');
 frame.src='popup.html';document.body.append(frame);
 await delay(600);
 const d=frame.contentDocument;
 if(!active.readPath){
   d.querySelector('#draft').click();
   await delay(500);
   await browser.tabs.executeScript(tab,{code:"document.querySelector('button').click()"});
   await delay(300);
 }
 const [a]=await browser.tabs.executeScript(tab,{code:"document.querySelectorAll('article')[document.querySelectorAll('article').length-1]?.innerText"});
 d.querySelector('#answer').value=a;
 d.querySelector('#return').click();
 await delay(500);frame.remove();
},300);
""",
        )
    print(
        call(
            sid + "/moz/addon/install",
            {"addon": base64.b64encode(buf.getvalue()).decode(), "temporary": True},
        )
    )
    time.sleep(3)
    import asyncio
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def test():
        params = StdioServerParameters(command=sys.executable, args=["firefox_mcp.py"])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as client:
            await client.initialize()
            path = ""
            for tool, q in [
                ("firefox_ask", "One"),
                ("firefox_ask", "Two"),
                ("firefox_read", "Two"),
            ]:
                result = await asyncio.wait_for(
                    client.call_tool(
                        tool, {"question": q, "project": "example", "topic": "IMU"}
                    ),
                    40,
                )
                data = json.loads(result.content[0].text)
                assert data.get("answer") == "Echo: " + q, data
                assert not path or data["path"] == path
                path = data["path"]
                print(tool, "OK", flush=True)

    asyncio.run(test())
finally:
    if sid:
        call(sid, method="DELETE")
    proc.terminate()
    server.terminate()
    server.wait()
    tmp.cleanup()
