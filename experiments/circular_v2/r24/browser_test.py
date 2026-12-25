"""Real headless-Edge interaction test for the R24 visual tool (CDP)."""
import json
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from http.server import HTTPServer

import websocket

from . import paths
from . import visual_r24 as V

EDGE_CANDIDATES = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)


def _edge():
    for p in EDGE_CANDIDATES:
        try:
            open(p, "rb").close()
            return p
        except OSError:
            continue
    raise RuntimeError("msedge not found")


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.i = 0
        self.events = []

    def send(self, method, **params):
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "method": method,
                                 "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.i:
                if "error" in msg:
                    raise RuntimeError("%s: %s" % (method, msg["error"]))
                return msg.get("result") or {}
            self.events.append(msg)

    def js(self, expr, await_promise=True):
        r = self.send("Runtime.evaluate", expression=expr, returnByValue=True,
                      awaitPromise=await_promise)
        if r.get("exceptionDetails"):
            raise RuntimeError(str(r["exceptionDetails"]))
        return (r.get("result") or {}).get("value")

    def wait_js(self, expr, timeout=40.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.js(expr):
                return True
            time.sleep(0.15)
        raise TimeoutError(expr)

    def close(self):
        self.ws.close()


def _get(url, method="GET"):
    req = urllib.request.Request(url, method=method)
    return json.loads(urllib.request.urlopen(req, timeout=10).read())


def _wait_stable(cdp, timeout=60.0):
    t0, last, same = time.time(), None, 0
    while time.time() - t0 < timeout:
        v = cdp.js("document.getElementById('zh').textContent")
        if v and not v.startswith("分析中") and not v.startswith("替换分析中") \
                and not v.startswith("禁用效果对比中"):
            if v == last:
                same += 1
                if same >= 2:
                    return v
            else:
                last, same = v, 0
        time.sleep(0.2)
    raise TimeoutError("zh not stable")


def run(port=8767, dbg_port=9333):
    srv = HTTPServer(("127.0.0.1", port), V.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="r24_edge_")
    proc = subprocess.Popen([
        _edge(), "--headless=new", "--disable-gpu", "--no-first-run",
        "--remote-debugging-port=%d" % dbg_port,
        "--user-data-dir=%s" % profile, "--window-size=1440,1000",
        "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = {"steps": [], "console_errors": []}
    cdp = None
    try:
        t0 = time.time()
        while time.time() - t0 < 20:
            try:
                _get("http://127.0.0.1:%d/json/version" % dbg_port)
                break
            except Exception:
                time.sleep(0.3)
        tabs = _get("http://127.0.0.1:%d/json/list" % dbg_port)
        page = next(t for t in tabs if t.get("type") == "page")
        cdp = CDP(page["webSocketDebuggerUrl"])
        cdp.send("Page.enable")
        cdp.send("Runtime.enable")
        cdp.send("Log.enable")
        cdp.send("Page.navigate", url="http://127.0.0.1:%d/" % port)
        cdp.wait_js("document.getElementById('deckSel') && "
                    "document.getElementById('deckSel').options.length>0")
        cdp.wait_js("document.getElementById('mainList').children.length>0")
        out["steps"].append({"step": "load", "deck_options": cdp.js(
            "document.getElementById('deckSel').options.length"),
            "main_rows": cdp.js(
                "document.getElementById('mainList').children.length"),
            "deck_info": cdp.js(
                "document.getElementById('deckInfo').textContent")})
        cdp.js("document.getElementById('seed').value=7;"
               "document.querySelector('button[onclick=\"drawRandom()\"]')"
               ".click(); true")
        cdp.wait_js("document.getElementById('hand').children.length===5")
        out["steps"].append({"step": "random5", "hand": cdp.js(
            "Array.from(document.querySelectorAll('#hand .slot b'))"
            ".map(e=>e.textContent)")})
        cdp.js("document.querySelector('button[onclick=\"doAnalyze()\"]')"
               ".click(); true")
        zh1 = _wait_stable(cdp)
        out["steps"].append({"step": "analyze", "zh_head": zh1[:120],
                             "steps_rows": cdp.js(
                                 "document.getElementById('steps')"
                                 ".children.length"),
                             "conf_rows": cdp.js(
                                 "document.getElementById('conf')"
                                 ".children.length")})
        cdp.js("document.querySelectorAll('#hand .slot')[0].click(); true")
        out["steps"].append({"step": "select_slot", "sel_ok": cdp.js(
            "document.querySelectorAll('#hand .slot')[0]"
            ".classList.contains('sel')")})
        cdp.js("const s=document.getElementById('replSel');"
               "s.selectedIndex=3;"
               "document.querySelector('button[onclick=\"doReplace()\"]')"
               ".click(); true")
        zh2 = _wait_stable(cdp)
        out["steps"].append({"step": "replace", "zh_head": zh2[:160],
                             "hand": cdp.js(
                                 "Array.from(document.querySelectorAll("
                                 "'#hand .slot b')).map(e=>e.textContent)")})
        cdp.js("document.getElementById('eidSel').value='1';"
               "document.querySelector('button[onclick=\"doDisable()\"]')"
               ".click(); true")
        zh3 = _wait_stable(cdp)
        out["steps"].append({"step": "disable", "zh_head": zh3[:200]})
        shot = cdp.send("Page.captureScreenshot", format="png")
        import base64
        paths.ensure(paths.OUT)
        (paths.OUT / "visual_r24_screenshot.png").write_bytes(
            base64.b64decode(shot["data"]))
        out["screenshot"] = "experiments/circular_v2/r24_results/" \
            "visual_r24_screenshot.png"
        errs = [e for e in cdp.events if e.get("method") in (
            "Runtime.exceptionThrown", "Log.entryAdded")]
        out["console_errors"] = errs[:10]
        out["passed"] = (len(out["steps"]) == 6 and not errs)
    finally:
        if cdp:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)
    paths.write_json(paths.OUT / "visual_browser_test.json", out)
    return out


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k != "console_errors"},
                     ensure_ascii=False, indent=1, default=str))
    print("console_errors", len(r.get("console_errors") or []))
