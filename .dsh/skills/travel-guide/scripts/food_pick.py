#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""餐饮评分与团购取材：大众点评（美团同源评分与团购）+ 抖音团购探店 → JSON / Markdown。

零第三方依赖（仅 Python 3.9+ 标准库），走本地 Edge CDP（默认 127.0.0.1:18061）。
首次使用请运行 工具/food-browser/login.sh 扫码登录大众点评（美团）与抖音。

用法:
    python3 food_pick.py --city 上海 --keyword "外婆家" --limit 3 -o 素材/food.json --md 素材/food.md
    python3 food_pick.py --city 杭州 --keyword "新白鹿" --keyword "知味观" --limit 2 --source all
    python3 food_pick.py --city 上海 --keyword "弄堂蟹里香" --source dianping --no-detail
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

def _find_food_browser_dir():
    """向上查找 工具/food-browser 目录（避免强绑定技能安装层级）。"""
    here = Path(__file__).resolve()
    for base in (*here.parents, Path.cwd(), *Path.cwd().parents):
        cand = base / "工具" / "food-browser"
        if (cand / "cdp.py").is_file():
            return cand
    return here.parents[4] / "工具" / "food-browser"


sys.path.insert(0, str(_find_food_browser_dir()))
import cdp as cdp_mod  # noqa: E402

MIN_SAFE_GAP = 3.0

# 已核验的常用城市 → 大众点评 cityId（未收录城市请通过 --city-id 显式指定，绝不静默回落到上海）
CITY_IDS = {
    "上海": 1, "北京": 2, "杭州": 3, "广州": 4, "南京": 5, "苏州": 6,
    "深圳": 7, "成都": 8, "重庆": 9, "天津": 10, "宁波": 11, "无锡": 13,
    "福州": 14, "厦门": 15, "武汉": 16, "西安": 17, "沈阳": 18, "大连": 19,
    "青岛": 21, "济南": 22, "石家庄": 24, "太原": 35, "哈尔滨": 79,
    "合肥": 110, "南昌": 134, "泉州": 135, "郑州": 160, "珠海": 201,
    "东莞": 205, "佛山": 208, "桂林": 219, "三亚": 231, "贵阳": 258,
    "昆明": 267, "丽江": 269, "拉萨": 316, "乌鲁木齐": 326, "长沙": 344,
}


def resolve_city_id(city, explicit_id=None):
    """解析城市对应的点评 cityId；未收录时返回 None（不静默猜城市）。"""
    if explicit_id is not None:
        return int(explicit_id)
    key = (city or "").strip()
    if key.endswith("市") and len(key) > 1:
        key = key[:-1]
    return CITY_IDS.get(key)


def _check_blocked(url, title, body):
    """检测登录墙或人机验证页（绝不绕过验证码，直接提示人类处理）。"""
    low_u = (url or "").lower()
    t = title or ""
    b = (body or "")[:500]
    if "verify.meituan.com" in low_u or "验证中心" in t or "请依次点击" in b or "验证码中间页" in t:
        return "NEED_VERIFY"
    if "mlogin.dianping.com" in low_u or "account.dianping.com" in low_u or "登录/注册" in t:
        return "NEED_LOGIN"
    return None


def parse_dianping_detail_lines(lines, url):
    """解析大众点评商户详情页可见文本行（含美团/大众点评同源评分与团购套餐）。"""
    info = {
        "url": url,
        "rating": None,
        "review_count": "",
        "avg_price": "",
        "sub_scores": "",
        "rank_badge": "",
        "hours": "",
        "address": "",
        "metro": "",
        "sold_count": "",
        "deals": [],
        "recommended_dishes": [],
        "review_tags": [],
        "recent_reviews": [],
    }
    if not lines:
        return info

    # 1. 基础信息扫描（前 25 行）
    head = lines[:30]
    for i, ln in enumerate(head):
        if info["rating"] is None and re.fullmatch(r"\d\.\d", ln):
            info["rating"] = float(ln)
            continue
        if not info["review_count"] and "条" in ln and ("/人" in ln or "评价" in ln):
            m_cnt = re.search(r"([\d.万+]+条)", ln)
            m_prc = re.search(r"([¥￥]\s*\d+/人)", ln)
            if m_cnt:
                info["review_count"] = m_cnt.group(1)
            if m_prc:
                info["avg_price"] = m_prc.group(1).replace(" ", "")
            continue
        if not info["sub_scores"] and ("口味:" in ln or "口味：" in ln):
            info["sub_scores"] = ln
            continue
        if not info["rank_badge"] and "榜" in ln and ("第" in ln or "必吃" in ln or "黑珍珠" in ln):
            info["rank_badge"] = ln
            continue
        if not info["hours"] and ("营业" in ln or "休息中" in ln):
            info["hours"] = ln
            continue
        if not info["metro"] and ln.startswith("距地铁"):
            info["metro"] = ln
            if i > 0 and not info["address"] and len(head[i - 1]) >= 4:
                info["address"] = head[i - 1]
            continue

    # 2. 团购套餐 / 代金券区块
    deal_start = -1
    deal_end = len(lines)
    for i, ln in enumerate(lines):
        if deal_start < 0 and ln in ("团购套餐", "代金券", "团购", "到店"):
            if ln == "到店" and i + 1 < len(lines) and ("+" in lines[i + 1] or "售" in lines[i + 1] or "万" in lines[i + 1]):
                info["sold_count"] = f"到店 {lines[i + 1]}"
            if ln in ("团购套餐", "代金券", "团购"):
                deal_start = i + 1
        elif deal_start >= 0 and ln in ("推荐菜", "网友推荐", "菜单", "评价", "优惠买单"):
            deal_end = i
            break
        elif deal_start >= 0 and (ln.startswith("网友推荐(") or ln.startswith("评价(") or ln.startswith("菜单(")):
            deal_end = i
            break

    if deal_start >= 0:
        seg = lines[deal_start:deal_end]
        buf = []
        for ln in seg:
            if ln in ("抢购", "购买", "立即抢购", "买券"):
                if buf:
                    deal = _parse_deal_block(buf)
                    if deal:
                        info["deals"].append(deal)
                    buf = []
            elif ln in ("团购套餐", "代金券", "查看更多", "展开更多") or re.fullmatch(r"更多\d+[张个].*", ln):
                continue
            else:
                buf.append(ln)
        if buf:
            deal = _parse_deal_block(buf)
            if deal and deal.get("price"):
                info["deals"].append(deal)

    # 3. 推荐菜区块
    rec_idx = next((i for i, ln in enumerate(lines) if ln.startswith("网友推荐")), -1)
    if rec_idx >= 0:
        counts, dishes = [], []
        for ln in lines[rec_idx + 1: rec_idx + 35]:
            if ln.startswith("去大众点评") or ln.startswith("菜单") or ln.startswith("评价"):
                break
            if re.fullmatch(r"\d+人推荐", ln):
                counts.append(ln)
            elif len(ln) <= 18 and not ln.startswith("查看"):
                dishes.append(ln)
        for idx, d in enumerate(dishes[:8]):
            cnt = counts[idx] if idx < len(counts) else ""
            info["recommended_dishes"].append(f"{d}（{cnt}）" if cnt else d)

    # 4. 评价高频标签 + 近期评价摘要
    rev_idx = next((i for i, ln in enumerate(lines) if re.match(r"^评价\(\d+", ln)), -1)
    if rev_idx >= 0:
        tail = lines[rev_idx + 1: rev_idx + 45]
        for ln in tail:
            if ln in ("小伙伴们还喜欢", "广告"):
                break
            if re.fullmatch(r"[\u4e00-\u9fa5A-Za-z0-9·]{2,14}\s+\d+", ln) and len(info["review_tags"]) < 8:
                info["review_tags"].append(ln)
            elif len(ln) >= 25 and not ln.startswith("去大众点评") and len(info["recent_reviews"]) < 3:
                info["recent_reviews"].append(ln[:120] + ("…" if len(ln) > 120 else ""))

    return info


def _parse_deal_block(buf):
    """把单个团购卡片的文本行整理为结构化字典。"""
    if not buf:
        return None
    title = buf[0]
    price = ""
    original_price = ""
    discount = ""
    tags = []
    i = 1
    while i < len(buf):
        ln = buf[i]
        if ln in ("¥", "￥") and i + 1 < len(buf) and re.fullmatch(r"\d+(?:\.\d+)?", buf[i + 1]):
            if not price:
                price = f"¥{buf[i + 1]}"
            else:
                original_price = f"¥{buf[i + 1]}"
            i += 2
            continue
        m_p = re.fullmatch(r"[¥￥]\s*(\d+(?:\.\d+)?)", ln)
        if m_p:
            if not price:
                price = f"¥{m_p.group(1)}"
            else:
                original_price = f"¥{m_p.group(1)}"
            i += 1
            continue
        if re.fullmatch(r"\d+(?:\.\d+)?折", ln):
            discount = ln
            i += 1
            continue
        if len(ln) <= 14:
            tags.append(ln)
        i += 1
    if not title or (not price and not tags):
        return None
    return {
        "title": title,
        "price": price,
        "original_price": original_price,
        "discount": discount,
        "tags": tags[:4],
    }


def fetch_dianping(city, keyword, limit=3, fetch_detail=True, gap=3.0,
                   port=cdp_mod.DEFAULT_PORT, city_id=None):
    """查询大众点评（美团同源）商户列表与详情团购。"""
    cid = resolve_city_id(city, city_id)
    if cid is None:
        return {
            "platform": "美团/大众点评",
            "city": city,
            "keyword": keyword,
            "search_url": "",
            "status": "UNSUPPORTED_CITY",
            "message": f"内置城市表未收录「{city}」，请传 --city-id <点评城市ID>（可在 dianping.com 切换城市后从搜索页 URL /search/keyword/<id>/ 查看）",
            "shops": [],
        }
    search_url = f"https://www.dianping.com/search/keyword/{cid}/0_{urllib.parse.quote(keyword)}"
    tab = cdp_mod.new_tab("about:blank", port=port)
    cli = cdp_mod.CDPClient(tab["webSocketDebuggerUrl"])
    result = {"platform": "美团/大众点评", "city": city, "city_id": cid, "keyword": keyword,
              "search_url": search_url, "status": "OK", "shops": []}
    try:
        cli.call("Page.enable")
        cli.call("Runtime.enable")
        cli.call("Page.navigate", {"url": search_url})
        time.sleep(5)

        page = cli.eval("""(() => {
            const items = [];
            document.querySelectorAll('#shop-all-list li, .shop-list li').forEach((li) => {
                const a = li.querySelector('.tit a[data-hippo-type="shop"], .tit a');
                if (!a || !a.href) return;
                const commentEl = li.querySelector('.review-num, .comment a');
                const priceEl = li.querySelector('.mean-price');
                const tagEl = li.querySelector('.tag-addr');
                const raw = (li.innerText || '').trim().replace(/\\s+/g, ' ');
                items.push({
                    name: a.innerText.trim(),
                    url: a.href,
                    review_count: commentEl ? commentEl.innerText.trim() : '',
                    avg_price: priceEl ? priceEl.innerText.trim() : '',
                    tag_addr: tagEl ? tagEl.innerText.trim().replace(/\\s+/g, ' ') : '',
                    has_deal_hint: raw.includes('优惠') || raw.includes('团'),
                });
            });
            return {
                url: location.href,
                title: document.title,
                body: (document.body && document.body.innerText || '').slice(0, 600),
                items,
            };
        })()""")

        blocked = _check_blocked(page.get("url"), page.get("title"), page.get("body"))
        if blocked:
            result["status"] = blocked
            result["message"] = "大众点评触发登录或验证，请运行 工具/food-browser/login.sh 在浏览器中完成登录后重试"
            return result

        shops = (page.get("items") or [])[:limit]
        for idx, shop in enumerate(shops):
            if fetch_detail and shop.get("url"):
                time.sleep(gap)
                cli.call("Page.navigate", {"url": shop["url"]})
                time.sleep(5)
                det_page = cli.eval("""(() => ({
                    url: location.href,
                    title: document.title,
                    lines: (document.body && document.body.innerText || '')
                        .split('\\n').map(s => s.trim()).filter(Boolean).slice(0, 140),
                }))()""")
                blk = _check_blocked(det_page.get("url"), det_page.get("title"), " ".join(det_page.get("lines", [])[:15]))
                if blk:
                    shop["detail_status"] = blk
                    result["status"] = blk
                    result["message"] = "大众点评详情页触发登录或人机验证，已立即停止后续抓取；请在可见 Edge 窗口处理后重试"
                    result["shops"].append(shop)
                    break
                else:
                    det = parse_dianping_detail_lines(det_page.get("lines") or [], det_page.get("url") or shop["url"])
                    shop["rating"] = det["rating"]
                    shop["review_count"] = det["review_count"] or shop["review_count"]
                    shop["avg_price"] = det["avg_price"] or shop["avg_price"]
                    shop["sub_scores"] = det["sub_scores"]
                    shop["rank_badge"] = det["rank_badge"]
                    shop["hours"] = det["hours"]
                    shop["address"] = det["address"]
                    shop["metro"] = det["metro"]
                    shop["sold_count"] = det["sold_count"]
                    shop["deals"] = det["deals"]
                    shop["recommended_dishes"] = det["recommended_dishes"]
                    shop["review_tags"] = det["review_tags"]
                    shop["recent_reviews"] = det["recent_reviews"]
                    shop["detail_status"] = "OK"
            result["shops"].append(shop)
        return result
    finally:
        cli.close()
        cdp_mod.close_tab(tab["id"], port=port)


def parse_douyin_search_lines(lines, limit=6):
    """从抖音搜索结果页文本行解析团购探店视频卡片（标题、点赞、作者、发布时间、价格线索）。"""
    items = []
    # 找到正文列表起点（跳过顶部导航栏）
    start = 0
    for i, ln in enumerate(lines):
        if ln in ("筛选", "单列", "多列", "综合"):
            start = i + 1
    dur_re = re.compile(r"^(\d{2}:\d{2}|图文)$")
    num_re = re.compile(r"^[\d.]+万?$")
    price_re = re.compile(r"(?:\d+(?:\.\d+)?(?:元|块|多)|¥\s*\d+(?:\.\d+)?|\d+人餐|代金券|团购)")

    i = start
    while i < len(lines) and len(items) < limit:
        ln = lines[i]
        if dur_re.match(ln) and i + 2 < len(lines):
            dur = ln
            likes = lines[i + 1] if num_re.match(lines[i + 1]) else ""
            title_idx = i + 2 if likes else i + 1
            title = lines[title_idx] if title_idx < len(lines) else ""
            author = ""
            pub_date = ""
            j = title_idx + 1
            while j < min(len(lines), title_idx + 4):
                if lines[j].startswith("@"):
                    author = lines[j]
                elif lines[j].startswith("·"):
                    pub_date = lines[j].lstrip("·").strip()
                elif dur_re.match(lines[j]):
                    break
                j += 1
            if title and len(title) >= 4:
                hints = list(dict.fromkeys(price_re.findall(title)))
                items.append({
                    "type": "图文" if dur == "图文" else "视频",
                    "duration": "" if dur == "图文" else dur,
                    "likes": likes,
                    "title": title,
                    "author": author,
                    "publish_date": pub_date,
                    "deal_hints": hints[:5],
                })
            i = j
            continue
        i += 1
    return items


def fetch_douyin_deals(city, keyword, limit=5, port=cdp_mod.DEFAULT_PORT):
    """走已登录的抖音精选页搜索框检索团购探店线索（避免直跳 /search/ 触发验证码）。"""
    query = f"{city} {keyword} 团购".strip()
    result = {"platform": "抖音团购探店", "city": city, "keyword": keyword, "query": query, "status": "OK", "items": []}

    # 优先复用已有 douyin.com 标签页，否则新建并打开 jingxuan
    targets = cdp_mod.list_targets(port=port)
    dy_tab = next((t for t in targets if t.get("type") == "page" and "douyin.com" in t.get("url", "")), None)
    created_id = None
    if not dy_tab:
        dy_tab = cdp_mod.new_tab("https://www.douyin.com/jingxuan", port=port)
        created_id = dy_tab["id"]
        time.sleep(5)

    cli = cdp_mod.CDPClient(dy_tab["webSocketDebuggerUrl"])
    try:
        cli.call("Page.enable")
        cli.call("Runtime.enable")
        # 若不在 jingxuan 页面，先回到 jingxuan 以使用自然搜索框
        cur_url = cli.eval("location.href") or ""
        if "douyin.com/jingxuan" not in cur_url:
            cli.call("Page.navigate", {"url": "https://www.douyin.com/jingxuan"})
            time.sleep(5)

        q_json = json.dumps(query, ensure_ascii=False)
        trig = cli.eval(f"""(() => {{
            const inp = document.querySelector('input[data-e2e="searchbar-input"], input[type="text"], input');
            if (!inp) return 'NO_INPUT';
            inp.focus();
            const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
            setter.call(inp, {q_json});
            inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
            const btn = document.querySelector('button[data-e2e="searchbar-button"], [data-e2e="searchbar-button"]');
            if (btn) {{ btn.click(); return 'CLICKED'; }}
            inp.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }}));
            return 'ENTER';
        }})()""")
        if trig == "NO_INPUT":
            result["status"] = "NEED_LOGIN"
            result["message"] = "未找到抖音搜索框，请运行 工具/food-browser/login.sh 确认已登录抖音"
            return result

        # 轮询等待搜索结果渲染（最多 15 秒）
        lines = []
        final_url = ""
        title = ""
        for _ in range(15):
            time.sleep(1)
            snap = cli.eval("""(() => ({
                url: location.href,
                title: document.title,
                lines: (document.body && document.body.innerText || '')
                    .split('\\n').map(s => s.trim()).filter(Boolean).slice(0, 160),
            }))()""")
            final_url = snap.get("url", "")
            title = snap.get("title", "")
            lines = snap.get("lines") or []
            if "验证码中间页" in title:
                result["status"] = "NEED_VERIFY"
                result["message"] = "抖音触发验证码，请在可见 Edge 窗口中完成验证后重试"
                return result
            if "search" in final_url and len(lines) > 25:
                break

        result["search_url"] = final_url
        result["items"] = parse_douyin_search_lines(lines, limit=limit)
        if not result["items"]:
            result["status"] = "EMPTY"
            result["message"] = "未解析到抖音团购结果（可能仍在加载或需重新登录）"
        return result
    finally:
        cli.close()
        if created_id:
            cdp_mod.close_tab(created_id, port=port)


def render_markdown(payload):
    buf = [
        f"# 餐饮评分与团购取材 · {payload['fetched_at']}",
        "",
        f"> 城市：{payload['city']} ｜ 证据说明：美团与大众点评桌面端同源展示（评分与团购价为页面实取快照，核销规则以领券页为准）；抖音网页端展示团购探店视频与价格线索。",
        "",
    ]
    for entry in payload["results"]:
        kw = entry["keyword"]
        buf.append(f"## {kw}")
        buf.append("")

        dp = entry.get("dianping")
        if dp:
            buf.append("### 1. 美团 / 大众点评（评分 + 到店团购）")
            buf.append("")
            if dp.get("status") != "OK":
                buf.append(f"- ⚠️ 状态：`{dp.get('status')}` — {dp.get('message', '')}")
                buf.append("")
            elif not dp.get("shops"):
                buf.append("- 未查到匹配商户")
                buf.append("")
            else:
                for s in dp["shops"]:
                    rating = f"⭐ {s['rating']}" if s.get("rating") is not None else "⭐ 未取到"
                    buf.append(f"#### [{s['name']}]({s['url']})")
                    meta = [rating]
                    if s.get("review_count"):
                        meta.append(s["review_count"])
                    if s.get("avg_price"):
                        meta.append(s["avg_price"])
                    if s.get("sub_scores"):
                        meta.append(s["sub_scores"])
                    buf.append(f"- **口碑**：{' ｜ '.join(meta)}")
                    if s.get("rank_badge"):
                        buf.append(f"- **榜单**：{s['rank_badge']}")
                    if s.get("hours"):
                        buf.append(f"- **营业**：{s['hours']}")
                    if s.get("address") or s.get("metro"):
                        loc = " ｜ ".join(x for x in [s.get("address"), s.get("metro")] if x)
                        buf.append(f"- **位置**：{loc}")
                    elif s.get("tag_addr"):
                        buf.append(f"- **商圈**：{s['tag_addr']}")
                    if s.get("deals"):
                        sold = f"（{s['sold_count']}）" if s.get("sold_count") else ""
                        buf.append(f"- **美团/点评团购**{sold}：")
                        for d in s["deals"]:
                            orig = f" ~~{d['original_price']}~~" if d.get("original_price") else ""
                            disc = f" {d['discount']}" if d.get("discount") else ""
                            tags = f"（{' / '.join(d['tags'])}）" if d.get("tags") else ""
                            buf.append(f"  - **{d['title']}**：**{d['price']}**{orig}{disc}{tags}")
                    if s.get("recommended_dishes"):
                        buf.append(f"- **推荐菜**：{'、'.join(s['recommended_dishes'][:6])}")
                    if s.get("review_tags"):
                        buf.append(f"- **高频标签**：{' ｜ '.join(s['review_tags'][:6])}")
                    buf.append("")

        dy = entry.get("douyin")
        if dy:
            buf.append("### 2. 抖音团购探店（视频与价格线索）")
            buf.append("")
            if dy.get("status") != "OK":
                buf.append(f"- ⚠️ 状态：`{dy.get('status')}` — {dy.get('message', '')}")
                buf.append("")
            else:
                if dy.get("search_url"):
                    buf.append(f"- 搜索页：[抖音搜索「{dy['query']}」]({dy['search_url']})")
                for it in dy.get("items", []):
                    hints = f" ｜ 线索：`{' / '.join(it['deal_hints'])}`" if it.get("deal_hints") else ""
                    meta = " ".join(x for x in [it.get("author"), it.get("publish_date"), f"♥{it['likes']}" if it.get("likes") else ""] if x)
                    buf.append(f"- **[{it['type']}]** {it['title']}（{meta}{hints}）")
                buf.append("")
    return "\n".join(buf)


def main():
    ap = argparse.ArgumentParser(description="餐饮评分与团购取材（美团/大众点评 + 抖音，走本地 Edge CDP）")
    ap.add_argument("--city", default="上海", help="城市中文名（默认：上海）")
    ap.add_argument("--city-id", type=int, default=None, help="显式指定大众点评 cityId（用于内置表未收录城市）")
    ap.add_argument("--keyword", action="append", required=True, help="店名或品类关键词，可重复")
    ap.add_argument("--limit", type=int, default=3, help="每个平台每个关键词取几条（默认 3）")
    ap.add_argument("--source", choices=["all", "dianping", "douyin"], default="all",
                    help="数据源：all（全部）| dianping（美团/大众点评）| douyin（抖音团购探店）")
    ap.add_argument("--no-detail", action="store_true", help="大众点评只抓列表，不进入商户详情页抓团购")
    ap.add_argument("--gap", type=float, default=MIN_SAFE_GAP,
                    help=f"页面切换间隔秒数（默认/下限 {MIN_SAFE_GAP:g}，低频防风控）")
    ap.add_argument("--port", type=int, default=cdp_mod.DEFAULT_PORT, help="Edge CDP 端口（默认 18061）")
    ap.add_argument("-o", "--out", help="JSON 输出路径")
    ap.add_argument("--md", help="Markdown 摘要输出路径")
    args = ap.parse_args()

    gap = max(args.gap, MIN_SAFE_GAP)
    if args.gap < MIN_SAFE_GAP:
        print(f"[info] 页面间隔已按低频边界调整为 {MIN_SAFE_GAP:g} 秒", file=sys.stderr)

    try:
        cdp_mod.cdp_version(port=args.port, timeout=2)
    except Exception:
        sys.exit(
            f"本地餐饮浏览器未启动（127.0.0.1:{args.port}）。\n"
            "首次使用请运行 工具/food-browser/login.sh 扫码登录；已登录请运行 工具/food-browser/start.sh。"
        )

    results = []
    dp_halted = False
    dy_halted = False
    for idx, kw in enumerate(args.keyword):
        if idx > 0:
            time.sleep(gap)
        rec = {"keyword": kw}
        if args.source in ("all", "dianping"):
            if dp_halted:
                rec["dianping"] = {"platform": "美团/大众点评", "city": args.city, "keyword": kw,
                                   "status": "SKIPPED", "message": "前一条已触发验证/登录墙，停止继续请求", "shops": []}
            else:
                dp = fetch_dianping(args.city, kw, limit=args.limit,
                                    fetch_detail=not args.no_detail, gap=gap,
                                    port=args.port, city_id=args.city_id)
                rec["dianping"] = dp
                n_deals = sum(len(s.get("deals") or []) for s in dp.get("shops", []))
                print(f"[美团/大众点评] {args.city} · {kw}: status={dp['status']}, {len(dp.get('shops', []))} 家店, {n_deals} 个团购")
                if dp["status"] in ("NEED_VERIFY", "NEED_LOGIN"):
                    dp_halted = True
        if args.source in ("all", "douyin"):
            if dy_halted:
                rec["douyin"] = {"platform": "抖音团购探店", "city": args.city, "keyword": kw,
                                 "status": "SKIPPED", "message": "前一条已触发验证/登录墙，停止继续请求", "items": []}
            else:
                dy = fetch_douyin_deals(args.city, kw, limit=max(args.limit, 4), port=args.port)
                rec["douyin"] = dy
                print(f"[抖音团购探店] {args.city} · {kw}: status={dy['status']}, {len(dy.get('items', []))} 条线索")
                if dy["status"] in ("NEED_VERIFY", "NEED_LOGIN"):
                    dy_halted = True
        results.append(rec)

    payload = {
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "city": args.city,
        "keywords": args.keyword,
        "results": results,
    }
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[saved] {args.out}")
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(render_markdown(payload), encoding="utf-8")
        print(f"[saved] {args.md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
