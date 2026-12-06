"""在真实（有界面）浏览器里打开一个网页版游戏，模拟真人点击后再判断是否跑起来。

无头环境没有音频设备/用户手势，`pygame.mixer.music.load()` 这类调用可能一直阻塞，
导致误判「游戏跑不起来」。这个脚本走真实路径：导航 → 点一下画布 → 等画面。

用法：
  CDP_URL=http://127.0.0.1:9337 python scripts/play-real.py <url> [--wait 60] [--shot x.png]
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import time
import urllib.request

import websocket

CDP = os.environ.get("CDP_URL", "http://127.0.0.1:9337")


def http_json(url: str, timeout: int = 15):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class Page:
    def __init__(self, ws_url: str):
        self.ws = websocket.create_connection(ws_url, timeout=180)
        self.ws.settimeout(180)
        self.mid = 0

    def call(self, method: str, **params):
        self.mid += 1
        mid = self.mid
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expr: str):
        res = self.call("Runtime.evaluate", expression=expr, returnByValue=True)
        return res.get("result", {}).get("value")

    def click(self, x: int, y: int):
        for t in ("mousePressed", "mouseReleased"):
            self.call(
                "Input.dispatchMouseEvent",
                type=t,
                x=x,
                y=y,
                button="left",
                clickCount=1,
            )


STATE = """(() => {
  const cv = document.querySelector('canvas');
  const ib = document.getElementById('infobox');
  return {
    canvas: cv ? cv.width + 'x' + cv.height : null,
    info: ib ? ib.style.display + '|' + (ib.innerText||'').slice(0, 40) : null,
    title: document.title,
  };
})()"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--wait", type=float, default=60.0)
    ap.add_argument("--shot")
    args = ap.parse_args()

    targets = [t for t in http_json(f"{CDP}/json/list") if t.get("type") == "page"]
    if not targets:
        raise SystemExit("没有标签页")
    page = Page(targets[0]["webSocketDebuggerUrl"])
    page.call("Page.enable")
    page.call("Page.navigate", url=args.url)

    # 等引导页出来（或直接超时），再点一下画布，给浏览器一个真实的用户手势
    deadline = time.time() + 25
    while time.time() < deadline:
        try:
            st = page.js("document.readyState")
            if st == "complete":
                break
        except Exception:
            pass
        time.sleep(0.5)

    time.sleep(3)
    try:
        w = page.js("window.innerWidth") or 1200
        h = page.js("window.innerHeight") or 900
        page.click(int(w / 2), int(h / 2))
        print(f"点击画布中心 ({int(w/2)},{int(h/2)})")
    except Exception as exc:
        print("点击失败（页面可能忙）:", exc)

    # 有些作品在 main 一开始就 mixer.music.load 十几 MB 的音频，
    # 没有真实手势会一直阻塞；这里在等待期间反复补几次点击，模拟真人在页面上乱点。
    deadline = time.time() + args.wait
    last = None
    next_click = time.time() + 5
    while time.time() < deadline:
        if time.time() >= next_click:
            next_click = time.time() + 8
            try:
                w = page.js("window.innerWidth") or 1200
                h = page.js("window.innerHeight") or 900
                page.click(int(w / 2), int(h / 2))
            except Exception:
                pass
        try:
            last = page.js(STATE)
        except Exception:
            time.sleep(2)
            continue
        cv = (last or {}).get("canvas") or ""
        info = (last or {}).get("info") or ""
        try:
            cw = int(cv.split("x")[0])
        except Exception:
            cw = 0
        if cw > 8 and info.startswith("none"):
            print("✅ 已进入游戏", json.dumps(last, ensure_ascii=False))
            break
        time.sleep(2)
    else:
        print("❌ 仍未进入游戏", json.dumps(last, ensure_ascii=False))

    if args.shot:
        data = page.call("Page.captureScreenshot", format="png")["data"]
        raw = base64.b64decode(data)
        os.makedirs(os.path.dirname(os.path.abspath(args.shot)) or ".", exist_ok=True)
        with open(args.shot, "wb") as fh:
            fh.write(raw)
        print(f"saved {args.shot} {len(raw)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
