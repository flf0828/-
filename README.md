# 🌤 赣鄱七日天气 · 江西 11 市天气可视化与旅行指南

基于 Python 的天气抓取 + 可视化项目：一次构建，生成**单个** `weather_report.html`，页面内可选择江西省 11 个设区市，切换后温度 / 湿度降水 / 风力三张图与解读文字、城市特色、旅行建议同步更新，背景会随城市主题色和当天天气变化。

- 天气数据：[Open-Meteo](https://open-meteo.com/)（免费、无需 API Key）
- 城市特色：中文维基百科 MediaWiki API + 抽取式摘要（不接大模型）
- 部署：GitHub Actions 每天定时重建页面 → GitHub Pages 托管（纯静态，无后端）

## 📌 功能

- **11 城切换**：南昌、九江、上饶、抚州、宜春、吉安、赣州、景德镇、萍乡、新余、鹰潭；顶部按钮与下拉框任选其一，地址栏会同步 `#城市`，可直接分享某个城市的链接。
- **未来 7 天数据**：最高 / 最低温、天气状况、相对湿度、降水量、风向与风力等级。
- **三张图表**（ECharts）：温度趋势、湿度与降水双 Y 轴、风力等级。
- **自动解读**：温差最大的一天、湿度与降水峰值、风力最强的一天。
- **城市特色**：从维基百科导言抽取 3–4 句（剔除脚注与导航性噪声句），并列出户外景点、雨天备选室内场馆、当地风味、最佳季节。
- **旅行建议**：按天气规则生成（雨量大→室内备选、高温防晒、低温保暖、昼夜温差、大风影响索道/竹筏等），再加上美食与季节提示。
- **背景美化**：纯 CSS，无外部图片 —— 每城一套主题色（景德镇青花蓝、南昌英雄红、上饶油菜花金…），叠加晴天暖光 / 阴天灰调 / 雨天蓝青三种氛围。
- **视觉细节**：渐变标题、玻璃拟态卡片、悬停浮起、七日温度进度条、构建时入场动画；字体与版式按中文阅读优化，窄屏自动单列。
- **城市图形贯穿整页**：每城一组线描图形，出现在背景大图、首屏水印、城市特色卡片与页脚纹样带；风力柱、卡片投影也跟随城市主色，切换城市时整页观感一起变。

## 🛠 技术栈

- Python 3.12+（本地用 3.14 跑过）
- 依赖只有 `requests`；图表用 CDN 上的 ECharts 5（`echarts@5.5.0`）
- 不需要 matplotlib / pyecharts / BeautifulSoup，也不再生成 PNG

## 🚀 本地运行

```bash
pip install -r requirements.txt
python main.py           # 生成 weather_report.html
```

直接双击 `weather_report.html` 用浏览器打开即可（页面需要联网加载 ECharts CDN，离线时文字仍在、图表不显示）。

## 🗂 项目结构

```text
weather_jiangxi/
├── main.py                    # 抓取 + 摘要 + 生成单文件页面
├── template.html              # 页面模板（结构 / CSS / 前端 JS，占位符由 main.py 替换）
├── requirements.txt           # 依赖清单（仅 requests）
├── weather_report.html        # 构建产物（Actions 自动更新）
├── .cache/city_intro.json     # 城市简介抓取缓存（自动生成，已 gitignore）
├── .github/workflows/
│   └── update_weather.yml     # 每天定时重建并提交
└── README.md
```

## ➕ 如何新增一座城市

只需要改 `main.py` 里的 `CITIES` 表，追加一条即可，页面会自动多出一个按钮：

```python
{
    "key": "nanchang",        # 唯一英文键，用于 URL #hash，不能重复
    "name": "南昌",            # 页面显示名
    "wiki": "南昌市",          # 维基百科词条名（抓不到会自动降级）
    "lat": 28.682, "lon": 115.858,   # 经纬度，Open-Meteo 按坐标取数
    "c1": "#b02a3a",          # 主题深色（标题、选中按钮、城市名）
    "c2": "#fdeadf",          # 主题浅色（页面底色）
    "c3": "#e0533d",          # 强调色（卡片标题左边条、提示条）
    "outdoor": ["滕王阁", "赣江市民公园", "梅岭"],
    "indoor": ["江西省博物馆", "八一起义纪念馆"],
    "foods": ["瓦罐汤", "南昌拌粉", "白糖糕"],
    "season": "3—5 月、9—11 月",
    "fallback": "维基百科取不到时使用的一句话简介。",
    "tagline": "英雄城 · 赣水长天",   # 城市标语，显示在「城市特色」卡片标题下
    "motif": "pagoda",                # 线描图形 id，见下表的可选值
}
```

不需要改 HTML 模板、不需要改 JS、不需要动 GitHub Actions。

`motif` 只能取 `template.html` 里已定义的图形 id：
`vase`（瓷瓶）、`pagoda`（楼阁）、`flowers`（花田）、`mountains`（山峦云雾）、`scroll`（书卷）、
`moon`（月亮温泉）、`peak`（尖峰）、`wall`（城墙）、`hills`（草甸）、`waves`（水波）、`danxia`（丹霞）。

想加新图形：在 `template.html` 的 `<defs>` 里加一个 `<symbol id="motif-你的名字" viewBox="0 0 64 64">`，图形用线描（`fill="none" stroke="currentColor"`），然后在城市配置里引用即可。

## 🧯 降级策略

| 环节 | 失败时 |
| --- | --- |
| 天气接口 | 单城重试 2 次，仍失败则跳过该城并继续构建（全部失败才中止，退出码 1） |
| 维基百科 | 开工前探测一次；不可达则整轮跳过，改用 `.cache/city_intro.json` 缓存，再退到 `fallback` 内置文案，页面标注资料来源 |
| 缓存写入 | 只提示，不中断构建 |

页面底部会标注每座城市的资料出处（维基百科 / 维基百科（缓存）/ 内置简介），不会出现空白卡片。

## 🌐 部署

仓库已配置 `.github/workflows/update_weather.yml`：每天北京时间 8:00 自动运行 `python main.py`，把新的 `weather_report.html` 提交回仓库；在 GitHub Pages 里把发布源设为 `main` 分支根目录即可访问。

## 📄 说明

天气建议仅供参考，景区开放状态与气象预警请以官方发布为准。
