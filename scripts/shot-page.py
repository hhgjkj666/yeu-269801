"""给普通页面（不是游戏画布）截一张，支持滚动到指定位置 + 指定可视高度。

用法：
  python scripts/shot-page.py <url> [--shot a.png] [--scroll 800] [--height 900] [--wait 3]
CDP 端口默认读 CDP_URL，没设就用 9341。
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import urllib.request

CDP = os.environ.get("CDP_URL", "http://127.0.0.1:9341")


def http_json(url, timeout=10):
    return json.load(urllib.request.urlopen(url, timeout=timeout))


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print("需要 url")
        return 2
    url = args[0]
    shot = "shot.png"
    scroll = 0
    height = 900
    wait = 3
    i = 1
    while i < len(args):
        key = args[i]
        if key == "--shot":
            shot = args[i + 1]; i += 2
        elif key == "--scroll":
            scroll = int(args[i + 1]); i += 2
        elif key == "--height":
            height = int(args[i + 1]); i += 2
        elif key == "--wait":
            wait = float(args[i + 1]); i += 2
        else:
            i += 1

    # 新版本 Chrome 要求 PUT 才能开新标签，GET 会回 405
    req = urllib.request.Request(CDP + "/json/new?about:blank", method="PUT")
    tab = json.load(urllib.request.urlopen(req, timeout=5))
    tab_id = tab["id"]
    ws_url = tab["webSocketDebuggerUrl"]
    import websocket  # type: ignore

    ws = websocket.create_connection(ws_url, timeout=20)
    seq = [0]

    def send(method, params=None):
        seq[0] += 1
        ws.send(json.dumps({"id": seq[0], "method": method, "params": params or {}}))
        while True:
            msg = json.loads(ws.recv())
            if msg.get("id") == seq[0]:
                return msg.get("result", {})

    send("Emulation.setDeviceMetricsOverride",
         {"width": 1200, "height": height, "deviceScaleFactor": 1, "mobile": False})
    send("Page.navigate", {"url": url})
    time.sleep(wait)
    if scroll:
        send("Runtime.evaluate", {"expression": f"window.scrollTo(0, {scroll})", "awaitPromise": False})
        time.sleep(0.8)
    res = send("Page.captureScreenshot", {"format": "png"})
    data = base64.b64decode(res["data"])
    with open(shot, "wb") as fh:
        fh.write(data)
    ws.close()
    try:
        urllib.request.urlopen(CDP + f"/json/close/{tab_id}", timeout=3).read()
    except Exception:
        pass
    print("saved", shot, len(data), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
