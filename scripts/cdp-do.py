"""用 CDP 操作一个已经开着的 Chrome 标签页：导航、等页面、点按钮、取文本、截图。

前提：Chrome 带 --remote-debugging-port 启动，端口放在 CDP_URL 环境变量里。

用法示例：
  CDP_URL=http://127.0.0.1:9333 python scripts/cdp-do.py \
      --url https://vercel.com/oauth/device?user_code=MDWS-CHXG --wait 4 \
      --shot .tmp-cdp/a.png --text

  CDP_URL=http://127.0.0.1:9333 python scripts/cdp-do.py \
      --click-text "Authorize" --wait 3 --shot .tmp-cdp/b.png

  CDP_URL=http://127.0.0.1:9333 python scripts/cdp-do.py --js "document.title"

参数可叠加，按命令行给的顺序执行。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.request

CDP = os.environ.get("CDP_URL", "http://127.0.0.1:9333")


def http_json(url: str, timeout: int = 15):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class Page:
    """一个最小的 CDP 客户端，够用就行。"""

    def __init__(self, ws_url: str):
        import websocket

        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.msg_id = 0

    def call(self, method: str, **params):
        self.msg_id += 1
        mid = self.msg_id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            raw = self.ws.recv()
            data = json.loads(raw)
            if data.get("id") == mid:
                if "error" in data:
                    raise RuntimeError(f"{method} 失败: {data['error']}")
                return data.get("result", {})

    def js(self, expression: str):
        res = self.call(
            "Runtime.evaluate",
            expression=expression,
            returnByValue=True,
            awaitPromise=True,
        )
        if res.get("exceptionDetails"):
            raise RuntimeError(res["exceptionDetails"].get("text", "JS 执行异常"))
        return res.get("result", {}).get("value")

    def goto(self, url: str, wait: float = 3.0):
        self.call("Page.enable")
        self.call("Page.navigate", url=url)
        deadline = time.time() + wait
        while time.time() < deadline:
            state = self.js("document.readyState")
            if state == "complete":
                break
            time.sleep(0.2)
        time.sleep(max(0.8, wait * 0.3))

    def shot(self, path: str):
        data = self.call("Page.captureScreenshot", format="png")["data"]
        raw = base64.b64decode(data)
        os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(raw)
        return len(raw)


def find_tab():
    """挑当前选中的那个标签页，没有就用最后一个。"""
    targets = http_json(f"{CDP}/json/list")
    pages = [t for t in targets if t.get("type") == "page"]
    if not pages:
        raise SystemExit("没有可用的标签页")
    return pages[0]["webSocketDebuggerUrl"], pages[0].get("url", "")


def click_text(page: Page, text: str) -> bool:
    """按可见文字点按钮/链接，返回是否点到。"""
    expr = """
    (() => {
      const t = %s;
      const nodes = [...document.querySelectorAll('button, a, [role=button], input[type=submit]')];
      const hit = nodes.find(el => (el.innerText || el.value || '').trim().includes(t));
      if (!hit) return false;
      hit.scrollIntoView({block: 'center'});
      hit.click();
      return true;
    })()
    """ % json.dumps(text)
    return bool(page.js(expr))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--wait", type=float, default=3.0)
    ap.add_argument("--click")
    ap.add_argument("--click-text")
    ap.add_argument("--js")
    ap.add_argument("--text", action="store_true", help="打印页面可见文字")
    ap.add_argument("--shot")
    ap.add_argument("--height", type=int, default=0, help="把视口高度设成这么大再截图")
    args = ap.parse_args()

    ws_url, cur_url = find_tab()
    page = Page(ws_url)
    print(f"tab: {cur_url}")

    if args.height:
        page.call(
            "Emulation.setDeviceMetricsOverride",
            width=1200,
            height=args.height,
            deviceScaleFactor=1,
            mobile=False,
        )

    if args.url:
        page.goto(args.url, wait=args.wait)

    if args.click:
        ok = page.js(
            "(() => { const el = document.querySelector(%s);"
            " if (!el) return false; el.scrollIntoView({block:'center'}); el.click(); return true; })()"
            % json.dumps(args.click)
        )
        print(f"click {args.click}: {ok}")
        time.sleep(args.wait)

    if args.click_text:
        ok = click_text(page, args.click_text)
        print(f"click-text {args.click_text}: {ok}")
        time.sleep(args.wait)

    if args.js:
        print(json.dumps(page.js(args.js), ensure_ascii=False, indent=2))

    if args.text:
        body = page.js("document.body.innerText").strip()
        print("---- 页面文字 ----")
        print(body[:3000])

    if args.shot:
        size = page.shot(args.shot)
        print(f"saved {args.shot} {size} bytes")

    return 0


if __name__ == "__main__":
    sys.exit(main())
