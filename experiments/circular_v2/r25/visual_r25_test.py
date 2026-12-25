"""Real headless-Edge test for the R25 visual terminal tool."""
import shutil
import subprocess
import tempfile
import threading
import time
from http.server import HTTPServer

from experiments.circular_v2.r24 import browser_test as BT
from . import paths
from . import visual_r25 as V


def _wait(cdp, expr, timeout=45):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cdp.js(expr):
            return True
        time.sleep(0.2)
    raise TimeoutError(expr)


def run(port=8769, dbg_port=9334):
    srv = HTTPServer(("127.0.0.1", port), V.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    profile = tempfile.mkdtemp(prefix="r25_edge_")
    proc = subprocess.Popen([
        BT._edge(), "--headless=new", "--disable-gpu", "--no-first-run",
        "--remote-debugging-port=%d" % dbg_port,
        "--user-data-dir=%s" % profile, "--window-size=1440,1100",
        "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = {"steps": [], "console_errors": []}
    cdp = None
    try:
        t0 = time.time()
        while time.time() - t0 < 20:
            try:
                BT._get("http://127.0.0.1:%d/json/version" % dbg_port)
                break
            except Exception:
                time.sleep(0.3)
        tabs = BT._get("http://127.0.0.1:%d/json/list" % dbg_port)
        page = next(t for t in tabs if t.get("type") == "page")
        cdp = BT.CDP(page["webSocketDebuggerUrl"])
        cdp.send("Page.enable")
        cdp.send("Runtime.enable")
        cdp.send("Log.enable")
        cdp.send("Page.navigate", url="http://127.0.0.1:%d/" % port)
        _wait(cdp, "document.getElementById('deckSel') && "
                   "document.getElementById('deckSel').options.length>0")
        out["steps"].append({"step": "load", "decks": cdp.js(
            "document.getElementById('deckSel').options.length")})
        cdp.js("document.getElementById('handInput').value="
               "'36521307 27182739 17946349 87804365 74652966';"
               "document.getElementById('budgetInput').value='150';"
               "document.getElementById('deckSel').value="
               "'zhanji_r25_40_15';"
               "document.getElementById('analyzeBtn').click(); true")
        _wait(cdp, "document.getElementById('status').textContent"
                   ".startsWith('完成')")
        out["steps"].append({"step": "analyze", "status": cdp.js(
            "document.getElementById('status').textContent"),
            "answers": cdp.js(
                "document.getElementById('answers').children.length"),
            "steps_rows": cdp.js(
                "document.getElementById('steps').children.length"),
            "cap_rows": cdp.js(
                "document.getElementById('caps').children.length"),
            "board": cdp.js(
                "document.getElementById('badge')? '' : "
                "document.getElementById('counts').textContent"),
            "modes_rows": cdp.js(
                "document.getElementById('modes').textContent.length")})
        out["steps"].append({"step": "answers_text", "answers": cdp.js(
            "Array.from(document.querySelectorAll('#answers li'))"
            ".map(e=>e.textContent.slice(0,80))")})
        cdp.js("document.getElementById('compareBtn').click(); true")
        out["steps"].append({"step": "compare", "modes_visible": cdp.js(
            "document.getElementById('modes').getBoundingClientRect()"
            ".height > 0")})
        cdp.js("document.getElementById('disableBtn').click(); true")
        _wait(cdp, "document.getElementById('status').textContent"
                   ".startsWith('完成') && "
                   "document.getElementById('status').textContent"
                   ".includes('禁用')")
        out["steps"].append({"step": "disable_recompute", "status": cdp.js(
            "document.getElementById('status').textContent"),
            "answers": cdp.js(
                "document.getElementById('answers').children.length")})
        shot = cdp.send("Page.captureScreenshot", format="png")
        import base64
        (paths.OUT / "visual_r25_screenshot.png").write_bytes(
            base64.b64decode(shot["data"]))
        out["screenshot"] = "experiments/circular_v2/r25_results/" \
            "visual_r25_screenshot.png"
        errs = [e for e in cdp.events if e.get("method") in (
            "Runtime.exceptionThrown", "Log.entryAdded")]
        out["console_errors"] = errs[:10]
        out["passed"] = (len(out["steps"]) == 5 and not errs
                         and out["steps"][1]["answers"] == 8
                         and out["steps"][1]["steps_rows"] > 0
                         and out["steps"][4]["answers"] == 8)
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
    paths.write_json(paths.OUT / "visual_r25_browser_test.json", out)
    return out


if __name__ == "__main__":
    r = run()
    print(r["passed"])
    print(r["steps"])
    print("errors", len(r.get("console_errors") or []))
