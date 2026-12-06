"""抓取一个页面的控制台输出与 JS 异常（用于排查 pygbag 卡在 loading 的原因）。

用法：
  CDP_URL=http://127.0.0.1:9333 python scripts/cdp-console.py <url> [--seconds 25]
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request

import websocket

CDP = os.environ.get("CDP_URL", "http://127.0.0.1:9333")


def tab_ws() -> str:
    with urllib.request.urlopen(f"{CDP}/json/list", timeout=10) as resp:
        pages = [t for t in json.loads(resp.read().decode()) if t.get("type") == "page"]
    if not pages:
        raise SystemExit("没有标签页")
    return pages[0]["webSocketDebuggerUrl"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--seconds", type=float, default=25.0)
    ap.add_argument("--height", type=int, default=800)
    ap.add_argument("--all", action="store_true", help="打印全部请求（含成功）")
    args = ap.parse_args()

    ws = websocket.create_connection(tab_ws(), timeout=60)
    ws.settimeout(1.0)
    mid = 0

    def send(method: str, **params):
        nonlocal mid
        mid += 1
        ws.send(json.dumps({"id": mid, "method": method, "params": params}))

    send("Runtime.enable")
    send("Log.enable")
    send("Network.enable")
    send(
        "Emulation.setDeviceMetricsOverride",
        width=1100,
        height=args.height,
        deviceScaleFactor=1,
        mobile=False,
    )
    send("Page.enable")
    send("Network.setCacheDisabled", cacheDisabled=True)
    send("Page.navigate", url=args.url)

    deadline = time.time() + args.seconds
    failed = []
    while time.time() < deadline:
        try:
            msg = json.loads(ws.recv())
        except Exception:
            continue
        method = msg.get("method", "")
        p = msg.get("params", {})
        if method == "Runtime.consoleAPICalled":
            text = " ".join(str(a.get("value", a.get("description", ""))) for a in p.get("args", []))
            print(f"[console.{p.get('type')}] {text[:300]}")
        elif method == "Runtime.exceptionThrown":
            d = p.get("exceptionDetails", {})
            print(f"[exception] {d.get('text')} {str(d.get('exception', {}).get('description'))[:300]}")
        elif method == "Log.entryAdded":
            e = p.get("entry", {})
            print(f"[log.{e.get('level')}] {str(e.get('text'))[:300]}")
        elif method == "Network.loadingFailed":
            failed.append(p.get("errorText", "") + " " + str(p.get("requestId")))
            print(f"[net-fail] {p.get('errorText')}")
        elif method == "Network.responseReceived":
            r = p.get("response", {})
            status = r.get("status", 200)
            if status >= 400:
                print(f"[http {status}] {r.get('url', '')[-70:]}")
            elif args.all:
                mime = r.get("mimeType", "")
                enc = r.get("headers", {}).get("content-encoding", "")
                print(f"  [{status}] {mime:28} enc={enc:6} {r.get('url', '')[-60:]}")

    print(f"\n失败请求 {len(failed)} 个")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
