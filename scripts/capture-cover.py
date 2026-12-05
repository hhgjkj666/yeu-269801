"""截一张游戏运行中的画面当封面。

和 verify-web-game.py 的区别：这里会在画布出现后按几个键（让游戏真正开始），
再等一小会儿截屏，避免截到 "按空格开始"／"游戏结束" 这类静止画面。

用法：
  python scripts/capture-cover.py <url> <输出.png> [--keys 32,82] [--after 3]
  keys 用 Windows 虚拟键码：32=空格, 82=R, 39=→, 40=↓
"""

from __future__ import annotations

import base64
import json
import sys
import time
import urllib.request

import websocket

CDP = "http://127.0.0.1:9340"


def http_json(url: str):
    return json.load(urllib.request.urlopen(url, timeout=10))


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print("用法: capture-cover.py <url> <out.png> [--keys 32,82] [--after 3]")
        return 1
    url, out = args[0], args[1]
    keys = [32]
    after = 3.0
    for i, a in enumerate(sys.argv):
        if a == "--keys":
            keys = [int(x) for x in sys.argv[i + 1].split(",") if x.strip()]
        if a == "--after":
            after = float(sys.argv[i + 1])

    ver = http_json(CDP + "/json/version")
    ws = websocket.create_connection(ver["webSocketDebuggerUrl"], timeout=30)
    ws.settimeout(2)
    cid = {"n": 0}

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
            if data.get("id") == cid["n"]:
                return data
        return {}

    target = send("Target.createTarget", {"url": "about:blank"})["result"]["targetId"]
    session = send("Target.attachToTarget", {"targetId": target, "flatten": True})["result"]["sessionId"]
    send("Runtime.enable", session=session)
    send("Page.enable", session=session)
    send("Emulation.setDeviceMetricsOverride",
         {"width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False}, session=session)
    send("Page.navigate", {"url": url + "?v=%d" % time.time()}, session=session)

    probe = """(()=>{const c=document.getElementById('canvas');
        return JSON.stringify({w:c?c.width:0,h:c?c.height:0});})()"""
    ok = False
    deadline = time.time() + 45
    while time.time() < deadline:
        time.sleep(3)
        r = send("Runtime.evaluate", {"expression": probe, "returnByValue": True}, session=session)
        try:
            d = json.loads(r["result"]["result"]["value"])
        except Exception:
            continue
        if d.get("w", 0) > 100 and d.get("h", 0) > 100:
            ok = True
            break
    if not ok:
        print("画布没出来，放弃")
        return 2

    time.sleep(0.8)
    # 先点一下画布拿到焦点：pygbag 的游戏是 canvas 在吃键盘事件，
    # 不点的话 dispatchKeyEvent 到不了 pygame
    box = send("Runtime.evaluate", {
        "expression": """(()=>{const c=document.getElementById('canvas');const r=c.getBoundingClientRect();
            return JSON.stringify({x:r.x+r.width/2,y:r.y+r.height/2});})()""",
        "returnByValue": True}, session=session)
    try:
        pt = json.loads(box["result"]["result"]["value"])
        for etype in ("mousePressed", "mouseReleased"):
            send("Input.dispatchMouseEvent",
                 {"type": etype, "x": pt["x"], "y": pt["y"], "button": "left", "clickCount": 1},
                 session=session)
    except Exception:
        pass
    time.sleep(0.4)
    for code in keys:
        for etype in ("keyDown", "keyUp"):
            send("Input.dispatchKeyEvent",
                 {"type": etype, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code,
                  "key": chr(code) if 32 <= code < 127 else ""}, session=session)
        time.sleep(0.5)
    time.sleep(after)

    shot = send("Page.captureScreenshot", {"format": "png"}, session=session)
    data = shot.get("result", {}).get("data")
    if not data:
        print("截图失败")
        return 3
    open(out, "wb").write(base64.b64decode(data))
    print("已截图:", out)
    ws.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
