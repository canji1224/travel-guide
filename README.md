# 旅行攻略助手 · travel-guide

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2f6f4f.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-3776AB.svg" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/amap%20key-not%20required-2f6f4f.svg" alt="不需要高德 Key">
  <img src="https://img.shields.io/badge/Agent%20Skills-DSH%20%7C%20Antigravity-5B4BFF.svg" alt="Agent Skills: DeepSeek Harness & Antigravity">
</p>

> 说一句「周三晚上两小时，想看点灯」——拿到一份**小时级、可核验、能直接发群**的本地攻略。

**它是什么**：一套装了「事实刹车」的旅行攻略 Agent Skill 工作区，原生支持 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 与 Antigravity（通过 `.agents/skills.json` 零冗余挂载）。仓库包含两个协同技能（`travel-guide` 入口编排 + `trip-planner-cn` 境内多日内核）、五个纯标准库取材与出图脚本、一份已脱敏的真实示例和一套自检工具链。

输入一句人话，输出一组**留在你本地**的文件：`行程.md`、`路线图.html`（逐段高德深链）、750px `攻略长图.png`、`分享文案.md`。不发帖，也不自动发消息。

它不是「让 AI 写游记」的提示词，而是专门堵旅游攻略最常见翻车点的工程工作流——**票价编造、开放时间记错、餐饮踩雷、路线走回头路、发到群里链接打不开**——用多源取材、四级证据门禁、场景轻重分流和机械自查把它们逐个拦住。

<p align="center">
  <img src="行程/2026-11-11-长风公园-苏州河/攻略长图.png" width="300" alt="750×1623 分享长图：长风公园·苏州河夜游">
  <img src="行程/2026-11-11-长风公园-苏州河/路线图.png" width="520" alt="1600×1200 路线图：高德底图 + 编号点位">
</p>
<p align="center"><sub>左：750×1623 分享长图，微信 / QQ 直发 · 右：1600×1200 路线图，高德底图 + 编号点位</sub></p>

这两张图都出自 [行程/2026-11-11-长风公园-苏州河/](行程/2026-11-11-长风公园-苏州河/)：一条真实排过的 2 小时夜游路线，已做脱敏处理，仅保留公共路线、地铁站与公开来源。

---

## 核心特性

- **轻重场景自动分流，不杀鸡用牛刀**：
  - **短途轻模式**（2–4 小时夜游 / Citywalk / 半日或单日游）：快速取材、核验并直接出 `行程.md` + 路线图 + 750px 长图 + 分享文案；
  - **境内多日完整模式**（≥2 天）：自动联动 `trip-planner-cn` 跑路线骨架、12306/机票/自驾比选、小时级时间线、街区住宿、`plan_lint.py --strict` 门禁、七套离线主题页、KML 与日历；
  - **临时重排（Live Replan）& 仅出图**：下雨/晚点只重排受影响时段；已有文案可直接跳出图与分享。
- **四路取材，各司其职**：抖音匿名抓 AI 文稿、小红书本地 MCP 低频只读（默认上限 10 篇、篇间 ≥3 秒、跨词去重）、美团/大众点评评分与到店团购 + 抖音团购探店、官方页/地图事实核验。
- **证据分级，票价与开放时间只认 A 级**：内部素材表逐条标 A/B/C/D 来源与核验日期；面向用户的正文用自然中文写清出处，不留生硬缩写。
- **默认零高德 Key**：纯标准库自绘 SVG + 高德 URI 深链 + OSRM `--live` 实际路网里程，支持 GCJ-02 / `--from-wgs84` / `--from-bd09` 自动转换与超过 10 点自动分批。
- **发群友好**：750px 攻略长图支持三套配色（`forest` / `warm` / `night`）、顶部摘要卡（`highlights`）与触底自动扩高，自动探测 Edge / Chrome / Chromium。

---

## 你会拿到什么

一次完整输出（点击查看端到端示例）：

- **[行程.md](行程/2026-11-11-长风公园-苏州河/行程.md)**：集合点、逐段时间轴、吃喝、避坑、预算，每天带 Plan B。
- **[路线图](行程/2026-11-11-长风公园-苏州河/路线图.html)**：PNG/SVG 直接发群，HTML 每段可点高德导航与网页路线；默认零 Key。
- **[攻略长图](行程/2026-11-11-长风公园-苏州河/攻略长图.png)**：750px 手机阅读宽度，微信 / QQ 直发，不用对方点外链。
- **[分享文案](行程/2026-11-11-长风公园-苏州河/分享文案.md)**：发群 / 朋友圈 / 约人三版现成文案，复制即用。
- **[取材表](行程/2026-11-11-长风公园-苏州河/素材/取材-平台.md)**：平台与官方信息逐条标来源、时间与「采纳了什么」，未核实写明「未查到」。

多日行程还会多出 `plan.geo.json`（单点可编辑源）、七套纯图文离线设计页（插画 / 黏土 / 夜航 / 玻璃 / 手账 / Zine / 闪屏）、`trip.kml`（可导入高德/Google Earth）和 `gates.ics`（预约与抢票日历提醒）。

- **适合**：周末 / 小长假想认真排一次、带家人朋友出行、最后要把攻略发到群里的人。
- **不适合**：想一键生成、不核对就出发的人——这套流程会强制要求核实票价、开放时间与营业状态。

---

## 快速开始

### 1. 当成 Agent 工作区用（推荐）

```bash
git clone https://github.com/canji1224/travel-guide.git
```

用 **DeepSeek Harness** 或 **Antigravity** 打开目录作为工作区——两个技能会自动加载（DeepSeek Harness 读 `.dsh/skills/`，Antigravity 通过 `.agents/skills.json` 零冗余挂载），然后直接提需求：

- 「周三晚上 8 点到 10 点，长风公园附近，两个人想看灯，帮我排一条路线」
- 「11 月中旬去成都 4 天，两个人，人均 3000，帮我做攻略」
- 「帮我查一下上海外婆家和弄堂蟹里香的大众点评评分和团购」
- 「把这份攻略做成夜游主题长图发我微信」

第一次用建议先填 [偏好/我的偏好.md](偏好/我的偏好.md)（出发城市、同行人、预算、忌口、不想去的点）；空着也能跑，缺关键项时最多一次性问你 4 个问题。

### 2. 单独运行脚本（纯 Python 3.9+ 标准库）

取材与路线脚本零第三方依赖，不用 `pip install`：

```bash
# 1) 通道探活：抖音 / 小红书 MCP / 餐饮 CDP / 高德 Key / OSRM 五项
#    高德 Key 未配置会显示 NOKEY，属可选项，不影响零 Key 出图
python3 工具/doctor.py

# 2) 仓库自检：语法 / JSON / 链接 / 技能规范 / 回归测试 / 密钥与本机路径扫描
python3 工具/check.py -v

# 3) 路线图：零 Key、离线可用；不带 --from-json 时用内置北京样例演示
python3 .dsh/skills/travel-guide/scripts/amap_route.py \
  --out 路线图.svg --html 路线图.html --links 链接.json --title "路线图示例"

# 4) 抖音匿名取材（支持 /shipin/<id>、/video/<id>、modal_id=<id> 或纯数字）
python3 .dsh/skills/travel-guide/scripts/douyin_pick.py \
  https://www.douyin.com/shipin/<id> -o 素材/dy.json --md 素材/dy.md
```

真实行程用 `--from-json 点位.json`（字段兼容 `lon` 与 `lng`，`note` 会自动展示在 HTML 路段表里）：

```json
{"title": "成都 4 日", "stops": [
  {"name": "宽窄巷子", "lon": 104.059, "lat": 30.669, "note": "Day1 09:00"},
  {"name": "人民公园", "lon": 104.056, "lat": 30.657, "note": "Day1 11:00"}
]}
```

> 坐标默认 GCJ-02（高德 / 腾讯 / 微信）。GPS / OSM 原始坐标加 `--from-wgs84`，百度坐标加 `--from-bd09`；联网加 `--live` 可用 OSRM 算真实路网里程。

生成 750px 分享长图（自动探测 Edge / Chrome / Chromium；装了 Pillow 会自动裁掉底部空白，未装也不报错；`--copy` / `--open` 限 macOS）：

```bash
python3 .dsh/skills/travel-guide/scripts/share_card.py 分享卡片.json \
  -o 攻略长图.png --theme forest --copy --open wechat
```

小红书（`xhs_pick.py`）与餐饮团购（`food_pick.py`）需要本地登录服务，配置见 [工具/README.md](工具/README.md) 与 [工具/food-browser/README.md](工具/food-browser/README.md)。

---

## 它跟「问 AI 要一份行程」的区别

证据分四级：**A** 官方页 / 地图 API / 12306 实取；**B** 多源一致或点评商户页实取快照；**C** 单条 UGC，只能进「备选」；**D** 没核到，写明「未核实」。**票价、开放时间、灯光与末班车时刻只准用 A。**

| 常见做法 | 这里怎么做 |
|---|---|
| 模型凭记忆写票价和开放时间 | **只认 A 级证据**，模型记忆只负责「哪里值得去」 |
| 一份万能模板塞进所有行程 | 先读 `偏好/我的偏好.md`，并按 2 小时轻游 vs 多日长线自动分流 |
| 路线图要申请高德 Key | 默认**零 Key**：URI 深链 + 本地自绘 SVG + OSRM `--live` |
| 给一堆平台链接让你自己翻 | 抖音匿名抓文稿、小红书 MCP 低频抓正文+评论、大众点评抓评分与团购，落成结构化取材表 |
| 「点这个链接直接跳高德 App」 | 明确不承诺：微信 / QQ 内置浏览器唤不起 App，改用地址 + 750px 长图 |
| 交付前靠模型自觉检查 | 多日行程过 `plan_lint.py --strict`，仓库提交前过 `工具/check.py` |

## 一个示例是怎么被逼出来的

| 约束 | 怎么核到的 | 对行程的影响 |
|---|---|---|
| 景观灯 **21:30 关**（11 月—次年 4 月 18:00—21:30） | 普陀区政府 + 新普陀报，两处独立刊发、同一口径 | 20:00 进园，所有「看灯」前压到 21:30 前；之后只剩基础路灯 |
| 公园**南区封闭改造** | 新闻晨报对区绿容局的采访 | 动线只排北区 + 苏州河北岸，往南遇围挡就折回 |
| 20:00—22:00 逐小时天气 | Open-Meteo，ECMWF / GFS 双模式交叉 | 晴、13℃、体感 12.6℃、无降水 → 写「带外套、不用伞」 |
| 22:00 前还开着的店 | Trip.com 商户页实取：OR·SO 到 22:00、尋香烤串到 23:00 | 才敢排「21:30 散场后去哪」；人均查不到就写「未查到」，不估 |
| 本地人才知道的细节 | 8 篇小红书 + 1 条抖音，逐条标注发布时间与采纳了什么 | 老仓马帮米线（公园旁 70 米）、高登公园 6F、3 号口出站 |
| 走崩了怎么办 | 每条线都留 Plan B | 下雨 / 不想走 3.2 km / 想多坐一会儿，各有一条替代线 |

> 事实与出处：[素材/取材-平台.md](行程/2026-11-11-长风公园-苏州河/素材/取材-平台.md) ·
> 链接与采纳说明：[小红书攻略链接.md](行程/2026-11-11-长风公园-苏州河/小红书攻略链接.md)

---

## 工作流与仓库结构

```text
偏好档案 → 场景分流（轻模式 / 多日完整模式 / 临时重排）
        → 四路取材（抖音 / 小红书 / 餐饮团购 / 官方与地图）→ A/B/C/D 证据分级
        → 逐日排程（地理聚类 + 强度守恒 + Plan B）
        → 路线图 SVG/HTML + 750px 长图 + 分享文案 → 机械自查 + 脱敏落盘
```

| 路径 | 作用 |
|---|---|
| [索引.md](索引.md) | 总入口：已完成的攻略与调研索引，每做完一份追加一行 |
| [偏好/我的偏好.md](偏好/我的偏好.md) | 旅行口味档案，决定攻略默认风格 |
| [模板/行程模板.md](模板/行程模板.md) | 统一采用 A/B/C/D 证据口径的行程模板 |
| [行程/2026-11-11-长风公园-苏州河/](行程/2026-11-11-长风公园-苏州河/) | **端到端示例**：一条 2 小时夜游的全部产物（已脱敏） |
| [research/](research/) | 工具链实测记录（取材 / 高德 / 分享 / 现成技能） |
| [工具/](工具/) | 本地取材服务脚本与自检工具（`doctor.py` / `check.py`） |
| `.agents/skills.json` | Antigravity 等兼容 `.agents/` 规范客户端的技能索引（指向 `.dsh/skills`） |
| `.dsh/skills/travel-guide/` | 入口技能：偏好 + 场景分流 + 四路取材 + 路线图 + 分享 |
| `.dsh/skills/trip-planner-cn/` | 境内多日规划内核（MIT，vendored 自 npm `dsh-trip-planner-cn@0.1.2`） |

### 脚本一览

路径相对 `.dsh/skills/`（末尾两项位于仓库根 `工具/`）：

| 脚本 | 作用 | 依赖 |
|---|---|---|
| `travel-guide/scripts/douyin_pick.py` | 抓抖音 `/shipin/<id>`，出标题 + AI 文稿（单条失败不中断整批） | 无（匿名） |
| `travel-guide/scripts/xhs_pick.py` | 走本地 `xiaohongshu-mcp` 搜笔记+正文+评论（上限 10 篇、间隔 ≥3s、去重） | 需本地服务，见 [工具/README.md](工具/README.md) |
| `travel-guide/scripts/food_pick.py` | 走本地 Edge CDP 取大众点评评分与团购 + 抖音团购探店（遇验证即停） | 需登录大众点评/抖音，见 [工具/food-browser/README.md](工具/food-browser/README.md) |
| `travel-guide/scripts/amap_route.py` | 零 Key SVG/HTML 路线图 + 高德深链（支持 `lon`/`lng`、`--from-wgs84`/`--from-bd09`、`--live`） | 无（`--live` 需联网） |
| `travel-guide/scripts/share_card.py` | JSON → 750px 攻略长图（支持 `--theme`、`highlights`、自动扩高防截断） | Edge/Chrome（Pillow 可选裁白；`--copy`/`--open` 限 macOS） |
| `trip-planner-cn/scripts/plan_lint.py` | 多日计划 JSON 机械自查（`--strict`） | 无 |
| `trip-planner-cn/scripts/*` | HTML 路书、POI、逐跳导航、离线 KML、日出日落、日历 `.ics`、机票深链 | 无 |
| `trip-planner-cn/themes/render_*.py` | 七套纯图文主题设计页 + 静态 QC | 无（生成离线 HTML） |
| `工具/doctor.py` | 五条取材与路由链路实时探活 | 无 |
| `工具/check.py` | 仓库自检（语法 / JSON / 链接 / 技能清单 / 核心脚本回归 / 密钥与本机路径扫描） | 无 |

### 一次产出目录示例

```text
行程/2026-11-11-长风公园-苏州河/
├── 行程.md              # 主文档：集合、时间轴、吃喝、避坑、预算、Plan B
├── 路线图.png           # 1600×1200，底图 + 编号点位，可直接发群
├── 路线图.html          # 可点的交互版：逐段高德深链
├── 攻略长图.png         # 750px 手机长图，微信/QQ 直发
├── 攻略长图.html        # 长图源页面
├── 小红书攻略链接.md    # 8 篇实测笔记，仅保留链接、时间与采纳点
├── 分享文案.md          # 发群 / 朋友圈 / 约人三版现成文案
├── 分享卡片.json        # 长图源数据，改它即可重出图
├── 链接.json            # 逐段高德深链（点位 / 步行 / 打车）
└── 素材/                # 官方来源清单、路线点位、底图脚本
```

---

## 边界

- **只对中国大陆境内做官方核验**：境外 / 港澳台仍能走本技能取材与出图，但规划内核手写，并明确标注未做境内官方核验。
- **小红书与大众点评需要你自己的登录态**：本地起服务、低频只读（单次 ≤10 篇 / ≤3 家店，页间 ≥3 秒，遇验证码立即停下）；平台用户协议限制自动化采集，风险自担。第三方二进制（`xiaohongshu-mcp`）不随仓库分发。
- **抖音抓的是匿名 `/shipin` 页**：平台页面改版即可能失效，且 ASR 文稿存在同音错别字，引用前需人工过目。
- **微信 / QQ 内置浏览器唤不起高德 App**：文案只给地址与长图，不承诺「点开直接跳高德导航」。
- **不自动发消息**：分享停在「剪贴板 + 唤起 App」，最后一步由人选人、点发送。
- **剪贴板与唤起 App 仅 macOS**：`share_card.py` 的 `--copy` / `--open` 依赖 `osascript` 与 `open -a`；长图生成本身支持 Edge / Chrome / Chromium，其余脚本跨平台。
- **攻略会过期**：天气、花期、演出与灯光时刻表，出发前 3 天必须复查。

## 隐私与合规

这个仓库的隐私门禁靠规则也靠脚本兜底：

- **登录态永不入库**：`.gitignore` 默认忽略 `工具/xhs-mcp/.home/`、`工具/food-browser/.profile/`、各类 `cookies.json`、`*.log` 与第三方二进制。
- **API Key 放在工作区外**：高德 Key 优先读环境变量 `AMAP_MAPS_API_KEY` / `AMAP_KEY`，或存 `~/.dsh/amap/key`（目录 `700`、文件 `600`）。
- **自动化隐私扫描**：`python3 工具/check.py` 每次都会扫描疑似密钥、带凭据 URL 以及公开文档/技能中的本机绝对路径（`/Users/<name>/` 等），不通过直接报红。
- **第三方正文与真实行程不入库**：小红书原文与抖音 AI 文稿只留本地，仓库仅存链接、标题与「采纳了什么」；示例之外的真实个人行程留在本地不上传。

## 反馈与许可

- 想要某地攻略或发现问题：欢迎开 [issue](https://github.com/canji1224/travel-guide/issues) 说明城市、天数与人数。
- 本项目采用 MIT 许可，见 [LICENSE](LICENSE)。
- `.dsh/skills/trip-planner-cn/` 为 MIT 许可的第三方技能（vendored 自 npm `dsh-trip-planner-cn@0.1.2`），原始版权见 [.dsh/skills/trip-planner-cn/LICENSE](.dsh/skills/trip-planner-cn/LICENSE) 与 [THIRD-PARTY-NOTICES.md](.dsh/skills/trip-planner-cn/THIRD-PARTY-NOTICES.md)。
