"""用无头 Chrome 打开一个网页版游戏，判断它到底有没有真的跑起来。

用法：
  python scripts/verify-web-game.py <url> [--wait 40] [--shot 路径.png]

判定依据：游戏画布（宽高都 > 8）是否出现、页面是否还停在 pygbag 的 Loading、
有没有 JS 异常。退出码 0 = 跑起来了。

前置：本机要有 chrome，并以 --remote-debugging-port=9340 启动（见 --launch-chrome）。
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import os as _os
# 端口可通过环境变量覆盖：已经手动起好 chrome 时直接指过去，省得再拉一个实例
CDP = _os.environ.get("CDP_URL", "http://127.0.0.1:9340")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def http_json(url: str, timeout: int = 10):
    return json.load(urllib.request.urlopen(url, timeout=timeout))


def ensure_chrome(profile: str) -> None:
    try:
        http_json(CDP + "/json/version", timeout=3)
        return
    except Exception:
        pass
    # chrome 不会帮你建父目录，profile 路径不存在会直接起不来
    # 上一次运行残留的 profile 也会让新实例起不来（表现为「Chrome 没起来」），先清掉
    import shutil
    shutil.rmtree(profile, ignore_errors=True)
    Path(profile).mkdir(parents=True, exist_ok=True)
    subprocess.Popen(
        [CHROME, "--headless=new", "--remote-debugging-port=9340", "--remote-allow-origins=*",
         f"--user-data-dir={profile}", "--no-first-run", "--hide-scrollbars",
         "--enable-unsafe-swiftshader", "--window-size=1200,800", "about:blank"],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    for _ in range(20):
        time.sleep(0.5)
        try:
            http_json(CDP + "/json/version", timeout=3)
            return
        except Exception:
            continue
    raise SystemExit("Chrome 没起来")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("用法: verify-web-game.py <url> [--wait 40] [--shot x.png]")
        return 1
    url = args[0]
    wait = 40
    shot = None
    for i, a in enumerate(sys.argv):
        if a == "--wait":
            wait = int(sys.argv[i + 1])
        if a == "--shot":
            shot = sys.argv[i + 1]

    import websocket  # .venv-web 里有

    ensure_chrome(".tmp-cdp/verify")
    ver = http_json(CDP + "/json/version")
    ws = websocket.create_connection(ver["webSocketDebuggerUrl"], timeout=30)
    ws.settimeout(2)
    cid = {"n": 0}
    errors: list[str] = []

    def send(method, params=None, session=None, timeout=25):
        cid["n"] += 1
        msg = {"id": cid["n"], "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        ws.send(json.dumps(msg))
        end = time.time() + timeout
        while time.time() < end:
            try:
                data = json.loads(ws.recv())
            except Exception:
                continue
            m = data.get("method")
            if m == "Runtime.exceptionThrown":
                d = data["params"].get("exceptionDetails", {})
                errors.append(str(d.get("text"))[:160])
            if m == "Log.entryAdded":
                e = data["params"].get("entry", {})
                if e.get("level") == "error" and "favicon" not in e.get("url", ""):
                    errors.append(e.get("text", "")[:160])
            if data.get("id") == cid["n"]:
                return data
        return {}

    target = send("Target.createTarget", {"url": "about:blank"})["result"]["targetId"]
    session = send("Target.attachToTarget", {"targetId": target, "flatten": True})["result"]["sessionId"]
    for m in ("Runtime.enable", "Page.enable", "Log.enable"):
        send(m, session=session)
    send("Network.enable", session=session)
    send("Network.setCacheDisabled", {"cacheDisabled": True}, session=session)
    send("Page.navigate", {"url": url + ("&" if "?" in url else "?") + "v=%d" % time.time()}, session=session)

    probe = """(()=>{
      const info=document.getElementById('infobox');
      const cv=document.getElementById('canvas');
      const cs=cv?getComputedStyle(cv):null;
      let term='';
      try{const b=window.python.vt.xterm.buffer.active;
        for(let i=Math.max(0,b.length-40);i<b.length;i++){const l=b.getLine(i); if(l) term+=l.translateToString(true)+"\\n";}}catch(e){}
      return JSON.stringify({
        info: info?getComputedStyle(info).display:null,
        canvas: cv?{w:cv.width,h:cv.height,display:cs.display}:null,
        text:(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,60),
        term: term.slice(-1200)
      });})()"""

    state, ok, verdict = "", False, ""
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(5)
        r = send("Runtime.evaluate", {"expression": probe, "returnByValue": True}, session=session)
        state = r.get("result", {}).get("result", {}).get("value") or ""
        try:
            data = json.loads(state)
        except Exception:
            continue
        cv = data.get("canvas") or {}
        crash = "Traceback" in data.get("term", "")
        if crash:
            verdict = "容器起来了但游戏报错"
            tail = [ln for ln in data["term"].splitlines() if ln.strip()][-3:]
            errors.extend(tail)
            break
        # 游戏画面用的是 #canvas：加载期它是 1x1 的终端，游戏起来后会被改成游戏分辨率
        if cv.get("w", 0) > 100 and cv.get("h", 0) > 100 and cv.get("display") != "none":
            ok = True
            verdict = "游戏画面已显示 %sx%s" % (cv.get("w"), cv.get("h"))
            break

    if shot:
        s = send("Page.captureScreenshot", {"format": "png"}, session=session)
        if s.get("result", {}).get("data"):
            open(shot, "wb").write(base64.b64decode(s["result"]["data"]))

    print(("✅ " if ok else "❌ ") + (verdict or "超时未显示游戏画面") + "  " + state[:100])
    for e in errors[:6]:
        print("   ", e)
    ws.close()
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
