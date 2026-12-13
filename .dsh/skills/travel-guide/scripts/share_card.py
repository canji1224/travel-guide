#!/usr/bin/env python3
"""攻略长图：JSON → HTML → 无头浏览器截图 → 自动裁掉底部空白。

用法:
    python3 share_card.py spec.json -o 攻略长图.png [--html 长图.html] [--theme forest|warm|night] [--copy] [--open wechat|qq]

spec.json 结构（兼容最小字段；highlights 为可选摘要卡）:
{
  "title": "成都 3 日 · 吃住行全攻略",
  "subtitle": "2026-11-15 ~ 11-17 · 2 人 · 人均 1800",
  "kicker": "示例成品",
  "highlights": [{"label": "预算", "value": "人均 1800"}, {"label": "步行", "value": "约 1.2 万步/天"}],
  "days": [
    {"label": "Day 1", "date": "11/15 周六", "theme": "老城与火锅",
     "stops": [{"time": "09:00", "name": "宽窄巷子", "note": "逛 1.5h，早点去人少"}]}
  ],
  "tips": ["大熊猫基地 7 点开门，11 点后熊猫睡觉"],
  "footer": "素材来源见 素材/取材.md"
}
"""
import argparse, json, os, shutil, struct, subprocess, sys, tempfile
from html import escape
from pathlib import Path

BROWSER_CANDIDATES = [
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]

THEMES = {
    "forest": {
        "bg": "#faf7f0", "text": "#243024", "card": "#ffffff", "muted": "#6b7a6e",
        "date": "#7c8a7e", "hero_a": "#1f3a2b", "hero_b": "#3c6b4a",
        "badge": "#24402a", "time": "#3c6b4a", "dash": "#e3e8e0", "sep": "#f2f4f0",
        "tips_bg": "#fff8e6", "tips_bd": "#f0e2bd", "tips_h": "#7a5c14", "tips_t": "#5f5334",
        "foot": "#9aa79c", "foot_bd": "#e6ebe4", "hl_bg": "#f2f6f0", "hl_bd": "#dce6d9",
    },
    "warm": {
        "bg": "#fcf8f3", "text": "#2e241d", "card": "#ffffff", "muted": "#746458",
        "date": "#8f7d70", "hero_a": "#7a3b24", "hero_b": "#b85d38",
        "badge": "#8c4327", "time": "#a44e2b", "dash": "#ecdcd0", "sep": "#f5ece5",
        "tips_bg": "#fff5eb", "tips_bd": "#f2d6bc", "tips_h": "#8c4327", "tips_t": "#644432",
        "foot": "#9d8d81", "foot_bd": "#eadfd6", "hl_bg": "#f9f1e8", "hl_bd": "#ebd7c5",
    },
    "night": {
        "bg": "#0f1722", "text": "#e7eef8", "card": "#182334", "muted": "#9fb0c7",
        "date": "#8da0ba", "hero_a": "#132238", "hero_b": "#25456b",
        "badge": "#2d5b8e", "time": "#6fb3ff", "dash": "#2b3b52", "sep": "#223045",
        "tips_bg": "#1e2736", "tips_bd": "#3b4c66", "tips_h": "#f6c967", "tips_t": "#d6dfeb",
        "foot": "#7f92ad", "foot_bd": "#243247", "hl_bg": "#1d2c40", "hl_bd": "#2c3f59",
    },
}

MAX_PNG_HEIGHT = 20000

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:750px;background:%(bg)s;font-family:-apple-system,"Hiragino Sans GB","PingFang SC","Microsoft YaHei",sans-serif;color:%(text)s}
.wrap{padding:0 0 40px}
.hero{background:linear-gradient(135deg,%(hero_a)s 0%%,%(hero_b)s 100%%);color:#fff;padding:46px 44px 40px}
.kicker{display:inline-block;font-size:13px;letter-spacing:2px;background:rgba(255,255,255,.16);padding:5px 12px;border-radius:999px;margin-bottom:18px}
h1{font-size:38px;line-height:1.28;font-weight:700;letter-spacing:.5px}
.sub{margin-top:14px;font-size:16px;opacity:.84;line-height:1.6}
.body{padding:28px 28px 0}
.hl{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:18px}
.hl-item{flex:1 1 150px;background:%(hl_bg)s;border:1px solid %(hl_bd)s;border-radius:14px;padding:12px 16px}
.hl-k{font-size:12px;color:%(muted)s;margin-bottom:4px}
.hl-v{font-size:16px;font-weight:700;color:%(text)s;line-height:1.4}
.day{background:%(card)s;border-radius:18px;padding:24px 24px 10px;margin-bottom:18px;box-shadow:0 2px 10px rgba(15,25,20,.08)}
.dayhead{display:flex;align-items:baseline;gap:12px;border-bottom:1px dashed %(dash)s;padding-bottom:14px;margin-bottom:6px}
.badge{background:%(badge)s;color:#fff;font-size:13px;font-weight:600;padding:5px 11px;border-radius:8px;letter-spacing:.5px}
.theme{font-size:20px;font-weight:700}
.date{margin-left:auto;font-size:13px;color:%(date)s}
.stop{display:flex;gap:14px;padding:13px 0;border-bottom:1px solid %(sep)s}
.stop:last-child{border-bottom:none}
.time{width:56px;flex:0 0 56px;font-size:14px;color:%(time)s;font-weight:700;font-variant-numeric:tabular-nums;padding-top:2px}
.name{font-size:17px;font-weight:600;margin-bottom:4px}
.note{font-size:14px;color:%(muted)s;line-height:1.55}
.tips{background:%(tips_bg)s;border:1px solid %(tips_bd)s;border-radius:18px;padding:22px 24px}
.tips h3{font-size:17px;margin-bottom:12px;color:%(tips_h)s}
.tips li{font-size:14px;line-height:1.75;color:%(tips_t)s;margin-left:18px}
.foot{margin:26px 28px 0;font-size:12px;color:%(foot)s;line-height:1.7;border-top:1px solid %(foot_bd)s;padding-top:14px}
"""


def find_browser():
    env_b = os.environ.get("SHARE_CARD_BROWSER", "").strip()
    if env_b and os.path.isfile(env_b):
        return env_b
    for path in BROWSER_CANDIDATES:
        if os.path.isfile(path):
            return path
    for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def png_size(png_path):
    """纯标准库读取 PNG 宽高（无需 Pillow）。"""
    with open(png_path, "rb") as f:
        header = f.read(24)
    if len(header) >= 24 and header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR":
        return struct.unpack(">II", header[16:24])
    return 0, 0


def render_html(spec, theme="forest"):
    pal = THEMES.get(theme, THEMES["forest"])
    hl_html = ""
    raw_hl = spec.get("highlights") or []
    if raw_hl:
        cards = []
        for item in raw_hl:
            if isinstance(item, dict):
                k = escape(str(item.get("label", "")))
                v = escape(str(item.get("value", "")))
                cards.append(f'<div class="hl-item"><div class="hl-k">{k}</div><div class="hl-v">{v}</div></div>')
            else:
                cards.append(f'<div class="hl-item"><div class="hl-v">{escape(str(item))}</div></div>')
        hl_html = f'<div class="hl">{"".join(cards)}</div>'

    days = []
    for i, d in enumerate(spec.get("days", [])):
        stops = "".join(
            f'<div class="stop"><div class="time">{escape(str(s.get("time","")))}</div>'
            f'<div><div class="name">{escape(str(s.get("name","")))}</div>'
            f'<div class="note">{escape(str(s.get("note","")))}</div></div></div>'
            for s in d.get("stops", [])
        )
        days.append(
            f'<div class="day"><div class="dayhead"><div class="badge">{escape(str(d.get("label", f"Day {i+1}")))}</div>'
            f'<div class="theme">{escape(str(d.get("theme","")))}</div>'
            f'<div class="date">{escape(str(d.get("date","")))}</div></div>{stops}</div>'
        )
    tips = "".join(f"<li>{escape(str(t))}</li>" for t in spec.get("tips", []))
    tips_block = f'<div class="tips"><h3>避坑与提醒</h3><ul>{tips}</ul></div>' if tips else ""
    kicker = f'<div class="kicker">{escape(spec["kicker"])}</div>' if spec.get("kicker") else ""
    sub = f'<div class="sub">{escape(spec["subtitle"])}</div>' if spec.get("subtitle") else ""
    foot = f'<div class="foot">{escape(spec["footer"])}</div>' if spec.get("footer") else ""
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        f"<title>{escape(spec.get('title','攻略'))}</title><style>{CSS % pal}</style></head><body><div class=\"wrap\">"
        f'<div class="hero">{kicker}<h1>{escape(spec.get("title",""))}</h1>{sub}</div>'
        f'<div class="body">{hl_html}{"".join(days)}{tips_block}</div>{foot}'
        "</div></body></html>"
    )


def shot(html_path, out_png, height):
    browser = find_browser()
    if not browser:
        raise SystemExit("找不到 Microsoft Edge / Chrome / Chromium（可设 SHARE_CARD_BROWSER 指定路径，或直接打开 HTML 手动截图）")
    profile = tempfile.mkdtemp(prefix="travel-card-")
    cmd = [browser, "--headless=new", "--no-sandbox", "--disable-gpu",
           "--disable-dev-shm-usage", "--no-first-run", "--no-default-browser-check",
           "--hide-scrollbars", f"--user-data-dir={profile}",
           f"--window-size=750,{height}", "--virtual-time-budget=3000",
           f"--screenshot={os.path.abspath(out_png)}", "file://" + os.path.abspath(html_path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    shutil.rmtree(profile, ignore_errors=True)
    if not os.path.exists(out_png):
        raise SystemExit(f"无头浏览器截图失败: {r.stderr[-400:]}")


def crop_bottom(png, bg_hex="#faf7f0"):
    """裁掉底部背景空白。返回 (new_height, hit_bottom)；未装 Pillow 返回 (None, False)。"""
    try:
        from PIL import Image
    except ImportError:
        return None, False
    im = Image.open(png).convert("RGB")
    w, h = im.size
    bg = tuple(int(bg_hex[i:i + 2], 16) for i in (1, 3, 5))
    px = im.load()
    last = h - 1
    while last > 0:
        row = [px[x, last] for x in range(0, w, 7)]
        if any(abs(c[0] - bg[0]) + abs(c[1] - bg[1]) + abs(c[2] - bg[2]) > 18 for c in row):
            break
        last -= 1
    hit_bottom = last >= h - 4
    new_h = min(h, last + 41)
    if new_h < h:
        im.crop((0, 0, w, new_h)).save(png)
        return new_h, hit_bottom
    return h, hit_bottom


def to_clipboard(png):
    if sys.platform != "darwin":
        raise SystemExit("--copy 目前仅支持 macOS 剪贴板")
    jxa = (
        "ObjC.import('AppKit');\n"
        "var pb = $.NSPasteboard.generalPasteboard;\n"
        "pb.clearContents;\n"
        f"var img = $.NSImage.alloc.initWithContentsOfFile({json.dumps(png)});\n"
        "pb.setDataForType(img.TIFFRepresentation, $.NSPasteboardTypeTIFF);\n"
    )
    subprocess.run(["osascript", "-l", "JavaScript", "-e", jxa], check=True)


def main():
    ap = argparse.ArgumentParser(description="攻略长图生成（无头 Edge/Chrome 截图）")
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", default="攻略长图.png")
    ap.add_argument("--html", default=None)
    ap.add_argument("--theme", choices=sorted(THEMES), default=None, help="配色主题（forest / warm / night）")
    ap.add_argument("--height", type=int, default=6000, help="截图初始高度，触底自动增高并裁切")
    ap.add_argument("--copy", action="store_true", help="生成后把图片放进剪贴板（macOS）")
    ap.add_argument("--open", dest="open_app", choices=["wechat", "qq"], help="生成后唤起 App（macOS）")
    args = ap.parse_args()

    with open(args.spec, encoding="utf-8") as f:
        spec = json.load(f)
    theme = args.theme or spec.get("theme") or "forest"
    if theme not in THEMES:
        theme = "forest"
    bg_hex = THEMES[theme]["bg"]

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_path = Path(args.html) if args.html else out_path.with_suffix(".html")
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(render_html(spec, theme=theme), encoding="utf-8")

    cur_h = min(max(args.height, 800), MAX_PNG_HEIGHT)
    shot(str(html_path), str(out_path), cur_h)
    cropped_h, hit_bottom = crop_bottom(str(out_path), bg_hex=bg_hex)
    if hit_bottom and cur_h < MAX_PNG_HEIGHT:
        cur_h = min(cur_h * 2, MAX_PNG_HEIGHT)
        print(f"[info] 内容接近初始高度，自动扩展至 {cur_h}px 重截", file=sys.stderr)
        shot(str(html_path), str(out_path), cur_h)
        cropped_h, hit_bottom = crop_bottom(str(out_path), bg_hex=bg_hex)
    if cropped_h is None:
        print("[warn] 未安装 Pillow，已跳过底部空白裁切（pip install pillow 可启用）", file=sys.stderr)
    elif hit_bottom:
        print(f"[warn] 长图已达 {MAX_PNG_HEIGHT}px 上限，底部可能被截断，建议拆成多张图", file=sys.stderr)

    w, hh = png_size(str(out_path))
    print(f"[ok] {args.out}  {w}x{hh}  (theme={theme})")
    if args.copy:
        to_clipboard(str(out_path.resolve()))
        print("[clipboard] 图片已复制，去聊天窗口 Cmd+V")
    if args.open_app:
        if sys.platform != "darwin":
            print("[warn] --open 仅支持 macOS", file=sys.stderr)
        else:
            subprocess.run(["open", "-a", "WeChat" if args.open_app == "wechat" else "QQ"])
            print(f"[open] 已唤起 {args.open_app}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
