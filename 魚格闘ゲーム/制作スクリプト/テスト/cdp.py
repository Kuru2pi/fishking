"""Headless Chrome: open a page, wait, run JS (a file or an expression; a Promise is awaited), print the result, screenshot.

usage: python3 cdp.py <url> <out.png|-> <wait_s> [js_file_or_expr] [--size 1280x720] [--scale 2] [--timeout 600]
The Chrome profile lives in $CDP_PROFILE (default: ./chrome_prof next to this file; it is gitignored).
"""
import json, os, subprocess, sys, time, base64, urllib.request, socket, shutil
import websocket  # websocket-client

args = [a for a in sys.argv[1:]]
opts = {}
for k in ("--size", "--scale", "--timeout"):
    if k in args:
        i = args.index(k)
        opts[k] = args[i + 1]
        del args[i:i + 2]
url, out, wait = args[0], args[1], float(args[2])
js = args[3] if len(args) > 3 else None
if js and os.path.isfile(js):
    js = open(js, encoding="utf-8").read()
W, H = map(int, opts.get("--size", "1280x720").split("x"))
SC = float(opts.get("--scale", "2"))
TMO = float(opts.get("--timeout", "600"))

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
prof = os.environ.get("CDP_PROFILE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "chrome_prof")
os.makedirs(prof, exist_ok=True)
for f in os.listdir(prof):
    if f.startswith("Singleton"):
        os.remove(os.path.join(prof, f))
s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
proc = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-port=%d" % port, "--user-data-dir=" + prof,
                         "--no-first-run", "--no-default-browser-check", "--autoplay-policy=no-user-gesture-required",
                         "--allow-file-access-from-files", "--enable-unsafe-swiftshader", "--use-angle=metal",
                         "--window-size=%d,%d" % (W, H), "about:blank"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            tabs = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % port))
            page = next(t for t in tabs if t["type"] == "page")
            break
        except Exception:
            time.sleep(0.1)
    ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=TMO, suppress_origin=True)
    n = [0]

    def call(method, **params):
        n[0] += 1
        ws.send(json.dumps({"id": n[0], "method": method, "params": params}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == n[0]:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m.get("result", {})
            if m.get("method") == "Runtime.consoleAPICalled" and os.environ.get("CDP_LOG"):
                print("console:", " ".join(str(a.get("value", a.get("description", ""))) for a in m["params"]["args"]))
            if m.get("method") == "Runtime.exceptionThrown":
                print("page error:", m["params"]["exceptionDetails"].get("exception", {}).get("description", m["params"]["exceptionDetails"].get("text")))

    call("Runtime.enable")
    call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=SC, mobile=False)
    call("Page.enable")
    call("Page.navigate", url=url)
    time.sleep(wait)
    if js:
        r = call("Runtime.evaluate", expression=js, awaitPromise=True, returnByValue=True, timeout=TMO * 1000)
        if "exceptionDetails" in r:
            print("JS error:", r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]))
        else:
            v = r.get("result", {}).get("value")
            print(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    if out != "-":
        shot = call("Page.captureScreenshot", format="png")
        with open(out, "wb") as f:
            f.write(base64.b64decode(shot["data"]))
    ws.close()
finally:
    proc.terminate()
    try:
        proc.wait(5)
    except Exception:
        proc.kill()
