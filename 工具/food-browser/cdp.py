#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖 Edge CDP 客户端与进程管理（供 food_pick.py / doctor.py 共用）。

- 默认端口：18061（避开 xiaohongshu-mcp 的 18060）
- 浏览器配置目录：工具/food-browser/.profile（已加入 .gitignore，绝不入库）
- 仅使用 Python 3.9+ 标准库
"""
import base64
import json
import os
import socket
import struct
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE_DIR = HERE / ".profile"
DEFAULT_PORT = int(os.environ.get("FOOD_BROWSER_PORT", "18061"))

EDGE_CANDIDATES = [
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser():
    for path in EDGE_CANDIDATES:
        if os.path.isfile(path):
            return path
    raise RuntimeError("未找到 Microsoft Edge 或 Google Chrome，请先安装 Edge")


class CDPClient:
    """轻量 RFC 6455 WebSocket + Chrome DevTools Protocol 客户端（纯标准库）。"""

    def __init__(self, ws_url, timeout=20):
        u = urllib.parse.urlparse(ws_url)
        host, port = u.hostname, u.port or 80
        path = u.path + ("?" + u.query if u.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("CDP WebSocket 握手被关闭")
            buf += chunk
        self._buf = buf.split(b"\r\n\r\n", 1)[1]
        self._id = 0
        self.events = []

    def _recv_exact(self, n):
        while len(self._buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("CDP WebSocket EOF")
            self._buf += chunk
        out, self._buf = self._buf[:n], self._buf[n:]
        return out

    def _send_frame(self, opcode, data):
        mask = os.urandom(4)
        header = bytearray([0x80 | opcode])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytes(b ^ mask[i & 3] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _recv_frame(self):
        b1, b2 = self._recv_exact(2)
        fin = bool(b1 & 0x80)
        opcode = b1 & 0x0F
        masked = bool(b2 & 0x80)
        length = b2 & 0x7F
        if length == 126:
            length = struct.unpack("!H", self._recv_exact(2))[0]
        elif length == 127:
            length = struct.unpack("!Q", self._recv_exact(8))[0]
        mask = self._recv_exact(4) if masked else None
        payload = self._recv_exact(length)
        if mask:
            payload = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
        return fin, opcode, payload

    def recv_json(self):
        chunks = []
        while True:
            fin, op, payload = self._recv_frame()
            if op == 8:
                raise RuntimeError("CDP WebSocket 已关闭")
            if op == 9:
                self._send_frame(10, payload)
                continue
            if op == 10:
                continue
            chunks.append(payload)
            if fin:
                return json.loads(b"".join(chunks).decode("utf-8", "replace"))

    def call(self, method, params=None, timeout=20):
        self._id += 1
        cid = self._id
        self._send_frame(1, json.dumps({"id": cid, "method": method, "params": params or {}}).encode())
        self.sock.settimeout(timeout)
        while True:
            msg = self.recv_json()
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"]))
                return msg.get("result", {})
            self.events.append(msg)

    def eval(self, expr, await_promise=False, timeout=15):
        r = self.call("Runtime.evaluate", {
            "expression": expr,
            "returnByValue": True,
            "awaitPromise": await_promise,
        }, timeout=timeout)
        if "exceptionDetails" in r:
            raise RuntimeError(str(r["exceptionDetails"]))
        return r.get("result", {}).get("value")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def cdp_version(port=DEFAULT_PORT, timeout=2):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=timeout) as r:
        return json.loads(r.read())


def list_targets(port=DEFAULT_PORT, timeout=3):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=timeout) as r:
        return json.loads(r.read())


def new_tab(url="about:blank", port=DEFAULT_PORT, timeout=5):
    q = urllib.parse.quote(url, safe=":/?&=%#")
    req = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?{q}", method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/new?{q}", timeout=timeout) as r:
            return json.loads(r.read())


def close_tab(target_id, port=DEFAULT_PORT, timeout=5):
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/json/close/{target_id}", timeout=timeout).read()
    except Exception:
        pass


def ensure_browser(port=DEFAULT_PORT, headless=False, urls=None):
    """确保本地 Edge CDP 可用；未启动时自动拉起。"""
    try:
        return cdp_version(port=port, timeout=2)
    except Exception:
        pass
    browser = find_browser()
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [
        browser,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={PROFILE_DIR}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-blink-features=AutomationControlled",
        "--window-size=1280,900",
    ]
    if headless:
        cmd.append("--headless=new")
    cmd.extend(urls or ["about:blank"])
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(40):
        time.sleep(0.5)
        try:
            return cdp_version(port=port, timeout=2)
        except Exception:
            pass
    raise RuntimeError(f"Edge CDP（端口 {port}）启动超时")


def get_cookies_summary(port=DEFAULT_PORT):
    """读取当前浏览器 profile 中大众点评/美团与抖音的关键登录 Cookie 状态（不输出敏感值）。"""
    pages = [t for t in list_targets(port) if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
    if not pages:
        tab = new_tab("about:blank", port=port)
        ws = tab["webSocketDebuggerUrl"]
        created = tab["id"]
    else:
        ws = pages[0]["webSocketDebuggerUrl"]
        created = None
    cdp = CDPClient(ws)
    try:
        res = cdp.call("Network.getAllCookies")
        cookies = res.get("cookies", [])
    finally:
        cdp.close()
        if created:
            close_tab(created, port=port)

    dp_names = {c["name"] for c in cookies if "dianping.com" in c.get("domain", "") or "meituan.com" in c.get("domain", "")}
    dy_names = {c["name"] for c in cookies if "douyin.com" in c.get("domain", "")}

    # 大众点评登录态典型 cookie：dper / ll / ua；抖音登录态典型 cookie：sessionid / sessionid_ss / passport_csrf_token
    dp_logged_in = bool(dp_names & {"dper", "token", "mtcdn"})
    dy_logged_in = bool(dy_names & {"sessionid", "sessionid_ss", "uid_tt", "sid_tt"})
    return {
        "dianping_meituan": dp_logged_in,
        "douyin": dy_logged_in,
        "dp_cookie_count": len(dp_names),
        "dy_cookie_count": len(dy_names),
    }
