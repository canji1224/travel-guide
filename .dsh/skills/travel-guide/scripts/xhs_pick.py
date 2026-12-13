#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""小红书攻略取材：关键词搜索 → 取前 N 篇 → 抓正文与评论 → JSON/Markdown。

依赖本地已启动的 xiaohongshu-mcp（http://127.0.0.1:18060）和一次扫码登录。
零第三方依赖，只用标准库。

用法:
    python3 xhs_pick.py --keyword "成都三日游" --limit 3 -o 素材/xhs.json --md 素材/xhs.md
    python3 xhs_pick.py --keyword "成都三日游" --keyword "成都避坑" --limit 5 --comments
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ENDPOINT = os.environ.get("XHS_MCP_URL", "http://127.0.0.1:18060/mcp")
MAX_SAFE_TOTAL = 10
MIN_SAFE_GAP = 3.0


class MCP:
    def __init__(self, url=ENDPOINT):
        self.url, self.session_id, self._id = url, None, 0

    def _post(self, payload):
        data = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        req = urllib.request.Request(self.url, data=data, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=120) as resp:
            sid = resp.headers.get("Mcp-Session-Id")
            if sid:
                self.session_id = sid
            raw = resp.read().decode("utf-8", "replace")
        raw = raw.strip()
        if not raw:
            return None
        if raw.startswith("{"):
            return json.loads(raw)
        for line in raw.splitlines():
            if line.strip().startswith("data:"):
                chunk = line.strip()[5:].strip()
                if chunk.startswith("{"):
                    return json.loads(chunk)
        raise RuntimeError(f"无法解析 MCP 响应: {raw[:200]}")

    def rpc(self, method, params=None, notify=False):
        self._id += 1
        payload = {"jsonrpc": "2.0", "method": method}
        if not notify:
            payload["id"] = self._id
        if params is not None:
            payload["params"] = params
        return self._post(payload)

    def init(self):
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "travel-guide", "version": "1.0"}})
        self.rpc("notifications/initialized", None, notify=True)

    def call(self, name, args=None):
        r = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        if "error" in r:
            raise RuntimeError(r["error"])
        content = r.get("result", {}).get("content", [])
        text = "".join(part.get("text", "") for part in content if part.get("type") == "text")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"_raw": text}


def _num(v):
    """解析小红书互动数（兼容 1.2万 / 3.5万+ / 2千 / 1,234 等格式）。"""
    if v is None:
        return 0
    s = str(v).strip().replace(",", "").replace("+", "")
    if not s:
        return 0
    mult = 1
    if s.endswith("万"):
        mult = 10000
        s = s[:-1]
    elif s.endswith(("千", "k", "K")):
        mult = 1000
        s = s[:-1]
    try:
        return int(round(float(s) * mult))
    except ValueError:
        return 0


def search(cli, keyword, limit, filters=None):
    data = cli.call("search_feeds", {"keyword": keyword, "filters": filters or {}})
    feeds = (data or {}).get("feeds", []) or []
    out = []
    for f in feeds:
        card = f.get("noteCard") or {}
        info = card.get("interactInfo") or {}
        title = card.get("displayTitle") or ""
        if not title:
            continue
        out.append({
            "id": f.get("id"),
            "xsec_token": f.get("xsecToken"),
            "title": title,
            "author": (card.get("user") or {}).get("nickname", ""),
            "likes": _num(info.get("likedCount")),
            "likes_raw": info.get("likedCount", ""),
            "collects_raw": info.get("collectedCount", ""),
            "comments_raw": info.get("commentCount", ""),
            "url": f"https://www.xiaohongshu.com/explore/{f.get('id')}?xsec_token={f.get('xsecToken')}&xsec_source=pc_search",
            "keyword": keyword,
        })
    out.sort(key=lambda x: x["likes"], reverse=True)
    return out[:limit]


def detail(cli, item, with_comments=False):
    args = {"feed_id": item["id"], "xsec_token": item["xsec_token"]}
    if with_comments:
        args.update({"load_all_comments": True, "limit": 20, "click_more_replies": True})
    data = cli.call("get_feed_detail", args)
    note = ((data or {}).get("data") or {}).get("note") or {}
    item["desc"] = (note.get("desc") or "").strip()
    item["publish_time"] = (datetime.fromtimestamp(note["time"] / 1000).strftime("%Y-%m-%d")
                            if note.get("time") else "")
    comments = ((data or {}).get("data") or {}).get("comments") or []
    if isinstance(comments, dict):
        comments = comments.get("list") or []
    item["comments"] = [{"user": (c.get("userInfo") or c.get("user") or {}).get("nickname", ""),
                         "text": (c.get("content") or "").strip()}
                        for c in comments[:12] if (c.get("content") or "").strip()]
    return item


def main():
    ap = argparse.ArgumentParser(description="小红书攻略取材（走本地 xiaohongshu-mcp，低频只读）")
    ap.add_argument("--keyword", action="append", required=True, help="搜索关键词，可重复")
    ap.add_argument("--limit", type=int, default=3, help="每个关键词取几篇（默认 3）")
    ap.add_argument("--max-total", type=int, default=MAX_SAFE_TOTAL,
                    help=f"单次最多抓取总篇数（上限 {MAX_SAFE_TOTAL}，防止高频风控）")
    ap.add_argument("--comments", action="store_true", help="额外抓评论（避坑点常在评论）")
    ap.add_argument("--gap", type=float, default=MIN_SAFE_GAP,
                    help=f"篇间间隔秒数（默认/下限 {MIN_SAFE_GAP:g}）")
    ap.add_argument("--endpoint", default=ENDPOINT, help=f"MCP 服务地址（默认 {ENDPOINT}）")
    ap.add_argument("-o", "--out", help="JSON 输出路径")
    ap.add_argument("--md", help="Markdown 输出路径")
    args = ap.parse_args()

    max_total = max(1, min(args.max_total, MAX_SAFE_TOTAL))
    if args.max_total > MAX_SAFE_TOTAL:
        print(f"[info] 单次抓取上限已按安全边界限制为 {MAX_SAFE_TOTAL} 篇", file=sys.stderr)
    gap = max(args.gap, MIN_SAFE_GAP)
    if args.gap < MIN_SAFE_GAP:
        print(f"[info] 篇间间隔已按安全边界调整为 {MIN_SAFE_GAP:g} 秒", file=sys.stderr)

    cli = MCP(url=args.endpoint)
    try:
        cli.init()
        status = "".join(part.get("text", "") for part in
                         cli.rpc("tools/call", {"name": "check_login_status", "arguments": {}})
                         .get("result", {}).get("content", []))
    except (urllib.error.URLError, OSError, RuntimeError) as exc:
        sys.exit(
            f"无法连接本地小红书 MCP 服务（{args.endpoint}）：{exc}\n"
            "请先运行 工具/xhs-mcp/start.sh 启动服务；首次使用请先运行 工具/xhs-mcp/login.sh 扫码。"
        )
    if "未登录" in status:
        sys.exit("小红书未登录：先运行 工具/xhs-mcp/login.sh 扫码，再运行 start.sh")

    items = []
    seen_ids = set()
    for kw in args.keyword:
        if len(items) >= max_total:
            print(f"[info] 已达单次上限 {max_total} 篇，跳过剩余关键词：{kw}", file=sys.stderr)
            break
        remaining = max_total - len(items)
        found = search(cli, kw, max(args.limit, remaining))
        picked = []
        for it in found:
            fid = it.get("id")
            if fid and fid in seen_ids:
                continue
            if fid:
                seen_ids.add(fid)
            picked.append(it)
            if len(picked) >= min(args.limit, remaining):
                break
        print(f"[search] {kw}: 候选 {len(found)} 篇，去重后取 {len(picked)} 篇")
        for it in picked:
            try:
                detail(cli, it, args.comments)
                desc_len = len(it.get("desc", ""))
                tag = "[ok]" if desc_len >= 10 else "[warn:正文偏短]"
                print(f"  {tag} {it['title'][:34]}  {desc_len} 字  ♥{it['likes_raw']}")
            except Exception as exc:  # noqa: BLE001
                it.setdefault("desc", "")
                it["error"] = str(exc)
                print(f"  [warn] {it['title'][:34]}: {exc}", file=sys.stderr)
            items.append(it)
            if len(items) < max_total:
                time.sleep(gap)

    payload = {"fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
               "keywords": args.keyword, "items": items}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[saved] {args.out}")
    if args.md:
        buf = [
            f"# 小红书取材 · {payload['fetched_at']}",
            "",
            "> 本文件含第三方平台原始摘录，仅保留在本地供整理参考，切勿直接提交到公开仓库。",
            "",
        ]
        for it in items:
            buf += [f"## {it['title']}", "",
                    f"- 作者：{it['author']} ｜ 赞 {it['likes_raw']} 收藏 {it['collects_raw']} 评论 {it['comments_raw']}",
                    f"- 发布：{it.get('publish_time') or '未知'} ｜ [原帖]({it['url']})", "",
                    it.get("desc", ""), ""]
            if it.get("comments"):
                buf.append("**评论摘录**")
                buf += [f"- {c['user']}：{c['text']}" for c in it["comments"]]
                buf.append("")
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text("\n".join(buf), encoding="utf-8")
        print(f"[saved] {args.md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
