# 本地餐饮取材浏览器（food-browser）

给 `.dsh/skills/travel-guide/scripts/food_pick.py` 提供已登录的本地 Microsoft Edge CDP 接口（默认 `127.0.0.1:18061`，避开 `xiaohongshu-mcp` 的 `18060`）。

## 为什么需要它

- **美团 / 大众点评**：`www.meituan.com` 与 `i.meituan.com` 已下线独立消费搜索页，桌面端餐饮评分与美团/点评团购统一在 `www.dianping.com` 展示；匿名访问会触发 `verify.meituan.com` 验证墙。
- **抖音团购探店**：`www.douyin.com/search/` 匿名直跳会触发验证码，登录后从抖音精选页搜索可稳定拿到团购探店视频与价格线索。

## 使用方法

```bash
# 首次使用或登录失效时：弹可见 Edge 窗口，扫码登录大众点评（美团）与抖音
工具/food-browser/login.sh

# 已登录过时：启动浏览器 CDP（如窗口已开会自动复用）
工具/food-browser/start.sh

# 实测取材
python3 .dsh/skills/travel-guide/scripts/food_pick.py \
  --city 上海 --keyword "外婆家" --limit 2 \
  -o tmp/food.json --md tmp/food.md
```

## 隐私与边界

- 登录态只保存在本机 `工具/food-browser/.profile/`（已加入 `.gitignore`，**绝不入库**）。删掉 `.profile/` 即退出登录。
- 严格低频只读：默认单次 ≤3 家店、页间间隔 ≥3 秒；不自动绕过任何验证码——遇到风控立即停下并提示人类在可见窗口处理。
