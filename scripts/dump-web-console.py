"""把网页版游戏在浏览器终端里的完整输出打出来（排查用）。

用法：
    scripts\\pyweb.cmd scripts\\dump-web-console.py <key> [--wait 40]

比 verify-web-game.py 多的是：不光判「跑没跑起来」，还把 pygbag 那个终端缓冲区
最后 4000 个字符原样打印，能直接看到完整 traceback。
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

BUCKET = []
CDP = os.environ.get("CDP_URL", "http://127.0.0.1:9340")
BASE = os.environ.get("SITE_URL", "http://127.0.0.1:8010")


def http_json(url, timeout=8):
    return json.load(urllib.request.urlopen(url, timeout=timeout))


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("用法: dump-web-console.py <key> [--wait 40]")
        return 1
    key = args[0]
    wait = int(sys.argv[sys.argv.index("--wait") + 1]) if "--wait" in sys.argv else 40

    import websocket

    ver = http_json(CDP + "/json/version")
    ws = websocket.create_connection(ver["webSocketDebuggerUrl"], timeout=30)
    ws.settimeout(2)
    n = {"i": 0}

    def send(method, params=None, session=None, timeout=25):
        n["i"] += 1
        msg = {"id": n["i"], "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        ws.send(json.dumps(msg))
        end = time.time() + timeout
        while time.time() < end:
            try:
                data = json.loads(ws.recv())
            except Exception:
                continue
            if data.get("method") == "Log.entryAdded":
                e = data["params"].get("entry", {})
                BUCKET.append(f'[{e.get("level")}/{e.get("source")}] {(e.get("text") or e.get("url") or "")[:300]}')
            if data.get("method") == "Runtime.consoleAPICalled":
                args = data["params"].get("args", [])
                BUCKET.append("[console] " + " ".join(str(a.get("value") or a.get("description"))[:200] for a in args))
            if data.get("id") == n["i"]:
                return data
        return {}

    target = send("Target.createTarget", {"url": "about:blank"})["result"]["targetId"]
    session = send("Target.attachToTarget", {"targetId": target, "flatten": True})["result"]["sessionId"]
    for m in ("Runtime.enable", "Page.enable", "Log.enable"):
        send(m, session=session)
    send("Network.enable", session=session)
    send("Network.setCacheDisabled", {"cacheDisabled": True}, session=session)
    sentinel = time.strftime("%H:%M:%S")
    url = f"{BASE}/media/web/{key}/index.html?nocache={time.time()}"
    send("Page.navigate", {"url": url}, session=session)
    time.sleep(wait)

    probe = """(()=>{
      let term='';
      try{const b=window.python.vt.xterm.buffer.active;
        for(let i=0;i<b.length;i++){const l=b.getLine(i); if(l) term+=l.translateToString(true)+"\\n";}}catch(e){term='(no terminal: '+e+')';}
      const cv=document.getElementById('canvas');
      return JSON.stringify({canvas: cv?{w:cv.width,h:cv.height}:null, term: term.slice(-4000)});
    })()"""
    # 顺便把浏览器控制台（含 warning）全抓出来：canvas 都没出来时，答案往往在这里
    logs = send("Runtime.evaluate", {"expression": "JSON.stringify(window.__logs||[])", "returnByValue": True}, session=session)
    r = send("Runtime.evaluate", {"expression": probe, "returnByValue": True}, session=session)
    payload = r.get("result", {}).get("result", {}).get("value") or "{}"
    data = json.loads(payload)
    print(f"== {key}  {sentinel} ==")
    print("canvas:", data.get("canvas"))
    print(data.get("term", ""))
    print("---- 控制台 ----")
    for line in BUCKET[-25:]:
        print(line)
    ws.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
