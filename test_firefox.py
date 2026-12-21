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
if "--editor" in sys.argv:
    page = root / "demo.html"
    page.write_text(page.read_text().replace('<textarea id="prompt-textarea" aria-label="Message"></textarea>', '<div contenteditable="true" id="prompt-textarea"><br></div>').replace('querySelector("textarea")', 'querySelector("#prompt-textarea")').replace("box.value", "box.innerText"))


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
                m["permissions"] = ["menus", "http://127.0.0.1/*"]
                m["background"]["scripts"].append("simulate.js")
                t = json.dumps(m)
            z.writestr(f.name, t)
        z.writestr(
            "simulate.js",
            """
const delay=n=>new Promise(r=>setTimeout(r,n));
let last,reads=0;
setInterval(async()=>{
 if(!active?.tabId||active.id===last)return;
 last=active.id;
 const tab=active.tabId;
 if(active.readPath && ++reads===2){
   const commands=await browser.commands.getAll();
   const cmd=commands.find(c=>c.name==="return-selection");
   if(!cmd?.shortcut || !browser.commands.onCommand.hasListener(handleShortcut))
     throw Error("Shortcut is not registered");
   await browser.tabs.executeScript(tab,{code:"getSelection().removeAllRanges()"});
   await handleShortcut(cmd.name);
   if(!active?.failed)throw Error("Empty selection not rejected");
   await browser.tabs.executeScript(tab,{code:"getSelection().selectAllChildren(document.querySelector('article:last-child'))"});
   await browser.tabs.executeScript(tab,{code:"document.title='F8-ready'"});
   return;
 }
 await delay(800);
 const frame=document.createElement('iframe');
 frame.src='popup.html';document.body.append(frame);
 await delay(600);
 const d=frame.contentDocument;
 if(!active.readPath){
   // Draft must be filled without a popup click.
   await delay(500);
   if(active.new){
     const toggle=d.querySelector('#auto');
     if(toggle.checked || toggle.disabled)throw Error("Unexpected initial auto setting");
     toggle.click();
     await browser.tabs.executeScript(tab,{code:"if(!document.querySelector('article'))document.querySelector('button').click()"});
   } // Follow-up must be submitted by the extension.
   await delay(300);
 }
 const [a]=await browser.tabs.executeScript(tab,{code:"document.querySelectorAll('article')[document.querySelectorAll('article').length-1]?.innerText"});
 if(active.readPath){
   const t=await browser.tabs.get(tab);
   await returnSelection({menuItemId:active.id,selectionText:a,pageUrl:t.url},t);
   frame.remove();return;
 }
 if(active.new){
   frame.remove();
   await browser.tabs.executeScript(tab,{code:"window.getSelection().selectAllChildren(document.querySelector('article:last-child'))"});
   const preview=document.createElement('iframe');
   preview.src='popup.html';document.body.append(preview);
   await delay(900);
   preview.contentDocument.querySelector('#return').click();
   await delay(500);preview.remove();return;
 }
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
            for index, (tool, q) in enumerate([
                ("firefox_ask", "One"),
                ("firefox_ask", "Two"),
                ("firefox_read", "Two"),
                ("firefox_read", "Two"),
            ]):
                request=asyncio.create_task(asyncio.wait_for(
                    client.call_tool(
                        tool, {"question": q, "project": "example", "topic": "IMU"}
                    ),
                    40,
                ))
                if index==3:
                    handles=call(sid+"/window/handles")
                    call(sid+"/window", {"handle":handles[-1]})
                    for _ in range(60):
                        await asyncio.sleep(0.2)
                        if call(sid+"/title")=="F8-ready":
                            break
                    else:
                        raise AssertionError("Shortcut test page not ready")
                    call(sid+"/actions",{"actions":[{"type":"key","id":"keyboard","actions":[
                        {"type":kind,"value":"\ue038"} for kind in ["keyDown","keyUp"]
                    ]}]})
                result=await request
                data = json.loads(result.content[0].text)
                assert data.get("answer") == "Echo: " + q, data
                assert data["source"] == ("user-selection" if tool=="firefox_read" or q=="One" else "user-paste")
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
