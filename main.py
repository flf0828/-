# -*- coding: utf-8 -*-
# ============================================================
# 江西省 11 个设区市 · 未来 7 天天气可视化（单文件静态站点）
#
# 数据源：
#   - 天气：Open-Meteo 免费接口 https://open-meteo.com/
#   - 城市特色：中文维基百科 MediaWiki API（抽取式摘要）
#     * 取不到时依次降级：本地缓存 -> 内置兜底文案，绝不中断构建
#
# 产物：weather_report.html
#   11 个城市的数据全部内嵌在 HTML 里，纯前端切换，无需后端，
#   可直接托管到 GitHub Pages 或用浏览器打开。
#
# 运行：python main.py
# ============================================================

from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

# ------------------------------------------------------------
# 0. 路径与常量
# ------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = BASE_DIR / "weather_report.html"
CACHE_DIR = BASE_DIR / ".cache"
CACHE_FILE = CACHE_DIR / "city_intro.json"

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
WIKI_API = "https://zh.wikipedia.org/w/api.php"
USER_AGENT = "weather-jiangxi/2.0 (personal project; contact: local)"

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
WIND_DIRS = ["北风", "东北风", "东风", "东南风", "南风", "西南风", "西风", "西北风"]

# WMO 天气代码 -> 中文
WMO_CODES = {
    0: "晴", 1: "晴间多云", 2: "多云", 3: "阴",
    45: "雾", 48: "雾凇",
    51: "毛毛雨", 53: "毛毛雨", 55: "毛毛雨",
    56: "冻雨", 57: "冻雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "米雪",
    80: "阵雨", 81: "阵雨", 82: "强阵雨",
    85: "阵雪", 86: "强阵雪",
    95: "雷阵雨", 96: "雷阵雨伴冰雹", 99: "雷阵雨伴冰雹",
}

# 天气代码 -> 表情
WMO_EMOJI = {
    0: "☀️", 1: "🌤️", 2: "⛅", 3: "☁️",
    45: "🌫️", 48: "🌫️",
    51: "🌦️", 53: "🌦️", 55: "🌧️",
    56: "🌧️", 57: "🌧️",
    61: "🌦️", 63: "🌧️", 65: "🌧️",
    66: "🌧️", 67: "🌧️",
    71: "🌨️", 73: "🌨️", 75: "❄️", 77: "🌨️",
    80: "🌦️", 81: "🌧️", 82: "⛈️",
    85: "🌨️", 86: "🌨️",
    95: "⛈️", 96: "⛈️", 99: "⛈️",
}

# 背景要用的天气氛围：sunny / cloudy / rain
RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99,
              71, 73, 75, 77, 85, 86}

# ------------------------------------------------------------
# 1. 城市配置表
#    新增城市只需要在这里追加一条（字段说明见 README）
#    c1/c2/c3：该城市的主题配色（深色 / 浅色底 / 强调色）
# ------------------------------------------------------------
CITIES = [
    {
        "key": "nanchang", "name": "南昌", "wiki": "南昌市",
        "tagline": "英雄城 · 赣水长天", "motif": "pagoda",
        "lat": 28.682, "lon": 115.858,
        "c1": "#b02a3a", "c2": "#fdeadf", "c3": "#e0533d",
        "outdoor": ["滕王阁", "赣江市民公园", "梅岭"],
        "indoor": ["江西省博物馆", "八一起义纪念馆"],
        "foods": ["瓦罐汤", "南昌拌粉", "白糖糕"],
        "season": "3—5 月、9—11 月",
        "fallback": "南昌是江西省会，位于赣江下游、鄱阳湖西南岸，因「昌大南疆、南方昌盛」得名，是八一南昌起义的发生地。城中有滕王阁、八一起义纪念馆等名胜，赣江穿城而过。",
    },
    {
        "key": "jiujiang", "name": "九江", "wiki": "九江市",
        "tagline": "匡庐奇秀 · 江湖锁钥", "motif": "mountains",
        "lat": 29.705, "lon": 116.002,
        "c1": "#1f5f5b", "c2": "#ddefe9", "c3": "#2f9e8f",
        "outdoor": ["庐山", "浔阳楼", "石钟山"],
        "indoor": ["九江市博物馆", "白鹿洞书院"],
        "foods": ["庐山石鸡", "鄱阳湖胖鱼头", "萝卜饼"],
        "season": "4—10 月（庐山夏季避暑）",
        "fallback": "九江古称浔阳、江州，位于长江与鄱阳湖交汇处，是江西的北大门。境内庐山为世界文化景观，山上云雾、瀑布与别墅群闻名，白居易《琵琶行》里的「浔阳江头」即在此。",
    },
    {
        "key": "shangrao", "name": "上饶", "wiki": "上饶市",
        "tagline": "三清入云 · 婺源花海", "motif": "flowers",
        "lat": 28.454, "lon": 117.943,
        "c1": "#9a7411", "c2": "#fdf3d1", "c3": "#d9a520",
        "outdoor": ["三清山", "婺源篁岭", "龟峰"],
        "indoor": ["上饶集中营革命烈士纪念馆", "婺源博物馆"],
        "foods": ["弋阳年糕", "铅山烫粉", "婺源荷包红鲤鱼"],
        "season": "3—4 月（婺源油菜花）、9—11 月",
        "fallback": "上饶地处赣东北，东临浙江、北接安徽，是江西的东大门。境内三清山为世界自然遗产，婺源以徽派古村与油菜花海著称，弋阳龟峰的丹霞地貌也别具一格。",
    },
    {
        "key": "fuzhou", "name": "抚州", "wiki": "抚州市",
        "tagline": "才子之乡 · 临川文脉", "motif": "scroll",
        "lat": 27.949, "lon": 116.358,
        "c1": "#2f4858", "c2": "#e4eef1", "c3": "#4f7c8c",
        "outdoor": ["大觉山", "麻姑山", "流坑古村"],
        "indoor": ["汤显祖纪念馆", "王安石纪念馆"],
        "foods": ["抚州泡粉", "临川牛杂", "南丰蜜桔"],
        "season": "3—5 月、9—11 月",
        "fallback": "抚州古称临川，素有「才子之乡」的美誉，王安石、曾巩、汤显祖、晏殊皆出于此。境内大觉山、麻姑山与流坑古村各具风貌，临川文化底蕴深厚。",
    },
    {
        "key": "yichun", "name": "宜春", "wiki": "宜春市",
        "tagline": "明月山月 · 温汤暖泉", "motif": "moon",
        "lat": 27.814, "lon": 114.417,
        "c1": "#2e7d5b", "c2": "#e2f3ea", "c3": "#3fae7c",
        "outdoor": ["明月山", "三爪仑", "温汤镇"],
        "indoor": ["宜春市博物馆", "禅都文化博览园"],
        "foods": ["宜春扎粉", "慈化鸡", "丰城冻米糖"],
        "season": "4—10 月（秋冬泡温泉）",
        "fallback": "宜春位于赣西，古称袁州，因「城侧有泉，莹媚如春，饮之宜人」得名。境内明月山为国家级风景名胜区，温汤镇的富硒温泉远近闻名，禅宗文化亦有渊源。",
    },
    {
        "key": "jian", "name": "吉安", "wiki": "吉安市",
        "tagline": "井冈星火 · 庐陵文宗", "motif": "peak",
        "lat": 27.113, "lon": 114.992,
        "c1": "#7b2d26", "c2": "#f6e3df", "c3": "#b8483c",
        "outdoor": ["井冈山", "武功山（安福）", "渼陂古村"],
        "indoor": ["井冈山革命博物馆", "吉州窑遗址博物馆"],
        "foods": ["泰和乌鸡", "吉安炒粉", "遂川板鸭"],
        "season": "4—10 月",
        "fallback": "吉安古称庐陵，位于赣江中游，是庐陵文化的发源地，欧阳修、文天祥、杨万里皆出于此。境内井冈山是中国革命的摇篮，吉州窑的木叶天目盏享誉瓷史。",
    },
    {
        "key": "ganzhou", "name": "赣州", "wiki": "赣州市",
        "tagline": "宋城客家 · 章贡合流", "motif": "wall",
        "lat": 25.831, "lon": 114.935,
        "c1": "#8d5a2b", "c2": "#f4e7d5", "c3": "#c08a4a",
        "outdoor": ["通天岩", "郁孤台", "古城墙"],
        "indoor": ["赣州市博物馆", "瑞金共和国摇篮景区展馆"],
        "foods": ["宁都三杯鸡", "赣南脐橙", "兴国米粉鱼"],
        "season": "3—5 月、9—11 月",
        "fallback": "赣州位于江西南部、赣江上游，是客家摇篮与宋代古城，保存着完整的宋代城墙、福寿沟与郁孤台。辛弃疾「郁孤台下清江水」即咏此地，瑞金则是红色故都。",
    },
    {
        "key": "jingdezhen", "name": "景德镇", "wiki": "景德镇市",
        "tagline": "千年窑火 · 一城瓷韵", "motif": "vase",
        "lat": 29.269, "lon": 117.185,
        "c1": "#1c4b8b", "c2": "#e6eefb", "c3": "#2d6cc4",
        "outdoor": ["陶溪川文创街区", "古窑民俗博览区", "瑶里古镇"],
        "indoor": ["中国陶瓷博物馆", "御窑博物馆"],
        "foods": ["冷粉", "碱水粑", "瓷泥煨鸡"],
        "season": "全年（春秋最舒适）",
        "fallback": "景德镇古称昌南，因北宋景德年间烧制的御瓷而得名，是「瓷都」，千年窑火不绝。御窑厂、古窑与陶溪川串起完整的陶瓷脉络，瑶里古镇则保留了徽派山村的原貌。",
    },
    {
        "key": "pingxiang", "name": "萍乡", "wiki": "萍乡市",
        "tagline": "武功草甸 · 安源星火", "motif": "hills",
        "lat": 27.623, "lon": 113.854,
        "c1": "#4c7a34", "c2": "#e8f3dd", "c3": "#6ea343",
        "outdoor": ["武功山", "孽龙洞", "杨岐山"],
        "indoor": ["安源路矿工人运动纪念馆", "萍乡博物馆"],
        "foods": ["萍乡炒粉", "莲花血鸭", "花蝴蝶麻辣"],
        "season": "4—6 月、9—10 月（武功山草甸）",
        "fallback": "萍乡位于赣西，是江西的西大门，安源是中国工人运动的策源地之一。境内武功山以十万亩高山草甸和云海日出闻名，孽龙洞则是典型的喀斯特溶洞。",
    },
    {
        "key": "xinyu", "name": "新余", "wiki": "新余市",
        "tagline": "仙女湖光 · 钢城新韵", "motif": "waves",
        "lat": 27.817, "lon": 114.917,
        "c1": "#4b4f8a", "c2": "#e8e8f8", "c3": "#6f74c4",
        "outdoor": ["仙女湖", "仰天岗", "昌坊村"],
        "indoor": ["傅抱石纪念馆", "新余市博物馆"],
        "foods": ["新余炒粉", "水北豆腐", "仙女湖鱼"],
        "season": "4—10 月",
        "fallback": "新余位于赣西，是江西面积最小的设区市，因钢设市、因湖闻名。境内仙女湖相传为「七仙女下凡」之地，湖中岛屿星罗棋布，国画大师傅抱石亦出生于此。",
    },
    {
        "key": "yingtan", "name": "鹰潭", "wiki": "鹰潭市",
        "tagline": "龙虎丹霞 · 道都仙山", "motif": "danxia",
        "lat": 28.260, "lon": 117.069,
        "c1": "#a34a2a", "c2": "#f8e4d8", "c3": "#cc6b40",
        "outdoor": ["龙虎山", "上清古镇", "泸溪河竹筏"],
        "indoor": ["龙虎山地质博物馆", "天师府"],
        "foods": ["上清豆腐", "鹰潭米粉", "灯芯糕"],
        "season": "3—11 月",
        "fallback": "鹰潭位于赣东北、信江中游，是「道都」，龙虎山为道教正一派祖庭，天师府承袭六十余代。丹霞地貌与泸溪河竹筏相映，崖墓群则是罕见的古越文化遗存。",
    },
]

# ------------------------------------------------------------
# 2. 工具函数
# ------------------------------------------------------------
def log(msg: str) -> None:
    print(msg, flush=True)


def setup_console() -> None:
    """Windows 控制台默认 GBK，这里保证中文与 emoji 输出不会抛 UnicodeEncodeError。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            if not stream.isatty():          # 被重定向（如 CI 日志、管道）时统一走 UTF-8
                stream.reconfigure(encoding="utf-8", errors="replace")
            else:                            # 交互终端保留原编码，只把不可编码字符替换掉
                stream.reconfigure(errors="replace")
        except Exception:  # noqa: BLE001 - 老版本解释器没有 reconfigure
            pass


def new_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def fetch_weather(city: dict, session: requests.Session, retries: int = 2) -> dict:
    """抓取单个城市未来 7 天天气，失败重试 retries 次。"""
    params = {
        "latitude": city["lat"],
        "longitude": city["lon"],
        "daily": [
            "weather_code",
            "temperature_2m_max",
            "temperature_2m_min",
            "relative_humidity_2m_max",
            "precipitation_sum",
            "wind_speed_10m_max",
            "wind_direction_10m_dominant",
        ],
        "timezone": "Asia/Shanghai",
        "forecast_days": 7,
    }
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            resp = session.get(WEATHER_URL, params=params, timeout=(6, 20))
            resp.raise_for_status()
            return resp.json()["daily"]
        except Exception as err:  # noqa: BLE001 - 网络异常一律重试
            last_err = err
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"{city['name']} 天气数据获取失败：{last_err}")


def wind_power(speed: float) -> str:
    """最大风速（km/h）折算风力等级。"""
    if speed < 1:
        return "0级"
    if speed < 6:
        return "1级"
    if speed < 12:
        return "2级"
    if speed < 20:
        return "3级"
    if speed < 29:
        return "4级"
    if speed < 39:
        return "5级"
    return "6级+"


def power_num(power: str) -> int:
    """「4级」-> 4，用于画图。"""
    try:
        return int(power.replace("级", "").replace("+", ""))
    except ValueError:
        return 0


# ------------------------------------------------------------
# 3. 城市特色：维基百科抽取式摘要（含缓存与兜底）
# ------------------------------------------------------------
def fetch_wiki_extract(title: str, session: requests.Session) -> str:
    """调用 MediaWiki API 取词条导言纯文本；取不到返回空串。"""
    params = {
        "action": "query",
        "prop": "extracts",
        "explaintext": 1,
        "exintro": 1,
        "format": "json",
        "formatversion": 2,
        "redirects": 1,
        "titles": title,
    }
    resp = session.get(WIKI_API, params=params, timeout=(6, 15))
    resp.raise_for_status()
    pages = (resp.json().get("query") or {}).get("pages") or []
    if not pages:
        return ""
    return (pages[0].get("extract") or "").strip()


# 摘要时要剔除的句子特征（维基导言里常见的导航/维护性内容）
_NOISE_MARKS = ("本条目", "參考資料", "参考资料", "外部链接", "编辑", "坐标", "本页面")


def summarize(text: str, limit: int = 240) -> str:
    """抽取式摘要：按句切分，去掉噪声句，拼到约 140 字上限。"""
    if not text:
        return ""
    text = re.sub(r"\[\d+\]", "", text)          # 去掉 [1] 这类脚注
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[。！？])", text)

    picked: list[str] = []
    total = 0
    for sent in sentences:
        sent = sent.strip()
        if len(sent) < 8:
            continue
        if any(mark in sent for mark in _NOISE_MARKS):
            continue
        picked.append(sent)
        total += len(sent)
        if total >= 140 or len(picked) >= 4:
            break

    out = "".join(picked).strip()
    if len(out) > limit:
        out = out[:limit].rstrip("，、；：") + "…"
    return out


def load_cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_cache(cache: dict) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as err:  # 缓存写不成不影响主流程
        log(f"⚠️  缓存写入失败（忽略）：{err}")


def probe_wiki(session: requests.Session) -> bool:
    """开工前先探一次维基百科是否可达，避免 11 个城市各等一次超时。"""
    try:
        fetch_wiki_extract("景德镇市", session)
        return True
    except Exception as err:  # noqa: BLE001
        log(f"⚠️  维基百科不可达（{type(err).__name__}），本次跳过抓取，改用缓存或内置文案")
        return False


def build_city_intro(city: dict, session: requests.Session, cache: dict,
                     wiki_ok: bool = True) -> tuple[str, str]:
    """返回 (简介文案, 数据来源标记)。依次尝试：维基 -> 缓存 -> 内置兜底。"""
    title = city["wiki"]
    try:
        if not wiki_ok:
            raise RuntimeError("维基百科不可达，跳过")
        raw = fetch_wiki_extract(title, session)
        if raw:
            intro = summarize(raw)
            if intro:
                cache[title] = {"intro": intro, "updated": datetime.now().strftime("%Y-%m-%d %H:%M")}
                return intro, "维基百科"
    except Exception as err:  # noqa: BLE001 - 抓取失败必须降级
        if wiki_ok:
            log(f"   维基百科不可用（{type(err).__name__}），尝试缓存：{city['name']}")

    cached = (cache.get(title) or {}).get("intro")
    if cached:
        return cached, "维基百科（缓存）"

    return city["fallback"], "内置简介"


# ------------------------------------------------------------
# 4. 由数据生成文案
# ------------------------------------------------------------
def build_forecast(daily: dict) -> list[dict]:
    rows = []
    for i in range(len(daily["time"])):
        dt = datetime.strptime(daily["time"][i], "%Y-%m-%d")
        deg = daily["wind_direction_10m_dominant"][i] or 0.0
        speed = daily["wind_speed_10m_max"][i] or 0.0
        code = daily["weather_code"][i]
        rows.append({
            "date": daily["time"][i],
            "date_label": f"{dt.month}月{dt.day}日（{WEEKDAYS[dt.weekday()]}）",
            "weekday": WEEKDAYS[dt.weekday()],
            "short": f"{dt.month}/{dt.day}",
            "code": code,
            "weather": WMO_CODES.get(code, "未知"),
            "emoji": WMO_EMOJI.get(code, "🌡️"),
            "high": round(daily["temperature_2m_max"][i]),
            "low": round(daily["temperature_2m_min"][i]),
            "humidity": round(daily["relative_humidity_2m_max"][i] or 0),
            "precip": round(daily["precipitation_sum"][i] or 0.0, 1),
            "wind_dir": WIND_DIRS[round(deg / 45) % 8],
            "power": wind_power(speed),
            "wind": power_num(wind_power(speed)),
        })
    return rows


def build_notes(forecast: list[dict]) -> dict:
    highs = [d["high"] for d in forecast]
    lows = [d["low"] for d in forecast]
    gap_day = max(forecast, key=lambda d: d["high"] - d["low"])
    gap = gap_day["high"] - gap_day["low"]
    max_rain = max(forecast, key=lambda d: d["precip"])
    max_hum = max(forecast, key=lambda d: d["humidity"])
    return {
        "temp": (
            f"最高温在 {min(highs)}–{max(highs)}℃ 之间，最低温在 {min(lows)}–{max(lows)}℃ 之间。"
            f"昼夜温差最大的是 {gap_day['date_label']}（温差 {gap}℃），注意增减衣物。"
        ),
        "climate": (
            f"未来 7 天最大相对湿度 {max_hum['humidity']}%（{max_hum['date_label']}），"
            f"降水最多的一天是 {max_rain['date_label']}（{max_rain['precip']} mm）。"
        ),
    }


def weather_kind(forecast: list[dict]) -> str:
    """按当天天气决定背景氛围。"""
    code = forecast[0]["code"]
    if code in RAIN_CODES:
        return "rain"
    if code in (0, 1):
        return "sunny"
    return "cloudy"


def build_advice(city: dict, forecast: list[dict]) -> list[dict]:
    """天气规则驱动的旅游建议（可解释、可预期）。"""
    today = forecast[0]
    max_high = max(d["high"] for d in forecast)
    min_low = min(d["low"] for d in forecast)
    max_rain = max(forecast, key=lambda d: d["precip"])
    rain_days = sum(1 for d in forecast if d["precip"] >= 0.1)
    windy = max(forecast, key=lambda d: d["wind"])
    gap_day = max(forecast, key=lambda d: d["high"] - d["low"])
    gap = gap_day["high"] - gap_day["low"]

    outdoor = "、".join(city["outdoor"][:2])
    indoor = "、".join(city["indoor"][:2])
    tips: list[dict] = []

    if max_rain["precip"] >= 10:
        tips.append({"icon": "🌧️", "text":
            f"未来 7 天有 {rain_days} 天可能降水，{max_rain['date_label']}雨量最大（{max_rain['precip']} mm）。"
            f"带好雨具，户外行程优先换成 {indoor} 这类室内场馆。"})
    elif rain_days:
        tips.append({"icon": "🌂", "text":
            f"有 {rain_days} 天零星降水，随身备把折叠伞；{outdoor} 这类户外点尽量安排在无雨的白天。"})
    else:
        tips.append({"icon": "☀️", "text":
            f"未来 7 天基本无降水，适合安排 {outdoor} 等户外行程，注意补水。"})

    if max_high >= 33:
        tips.append({"icon": "🥵", "text":
            f"最高温可达 {max_high}℃，11:00–15:00 尽量待在阴凉处，登山类行程建议清晨出发。"})
    if min_low <= 5:
        tips.append({"icon": "🧣", "text":
            f"最低温只有 {min_low}℃，早晚偏冷；山区景区体感更低，记得带外套。"})
    if gap >= 10:
        tips.append({"icon": "🧥", "text":
            f"{gap_day['date_label']}昼夜温差达 {gap}℃，早晚加件薄外套，别只穿单件。"})
    if windy["wind"] >= 4:
        tips.append({"icon": "💨", "text":
            f"{windy['date_label']}风力可达 {windy['power']}，索道、竹筏、露营等项目可能受影响，出发前先确认是否运营。"})
    if today["precip"] >= 0.1:
        tips.append({"icon": "🚗", "text": "今天有降水，路面湿滑，自驾与步行都要放慢速度，山区注意落石。"})

    tips.append({"icon": "🍜", "text": f"当地风味别错过：{'、'.join(city['foods'])}。"})
    tips.append({"icon": "📅", "text": f"最佳游玩季节：{city['season']}。"})
    return tips


# ------------------------------------------------------------
# 5. 组装每个城市的完整数据
# ------------------------------------------------------------
def build_city_payload(city: dict, forecast: list[dict], intro: str, intro_source: str) -> dict:
    return {
        "key": city["key"],
        "name": city["name"],
        "tagline": city["tagline"],
        "motif": city["motif"],
        "c1": city["c1"], "c2": city["c2"], "c3": city["c3"],
        "intro": intro,
        "introSource": intro_source,
        "outdoor": city["outdoor"],
        "indoor": city["indoor"],
        "foods": city["foods"],
        "season": city["season"],
        "dates": [d["short"] for d in forecast],
        "dateLabels": [d["date_label"] for d in forecast],
        "weekdays": [d["weekday"] for d in forecast],
        "highs": [d["high"] for d in forecast],
        "lows": [d["low"] for d in forecast],
        "humidity": [d["humidity"] for d in forecast],
        "precip": [d["precip"] for d in forecast],
        "wind": [d["wind"] for d in forecast],
        "windDirs": [d["wind_dir"] for d in forecast],
        "weather": [d["weather"] for d in forecast],
        "emoji": [d["emoji"] for d in forecast],
        "powers": [d["power"] for d in forecast],
        "notes": build_notes(forecast),
        "advice": build_advice(city, forecast),
        "today": forecast[0],
        "weatherKind": weather_kind(forecast),
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


# ------------------------------------------------------------
# 6. 页面模板（模板独立放在 template.html，便于单独调样式）
# ------------------------------------------------------------
TEMPLATE_FILE = BASE_DIR / "template.html"


def load_template() -> str:
    """读取页面模板。模板独立成文件，方便单独调整样式而不动 Python 逻辑。"""
    if not TEMPLATE_FILE.exists():
        raise SystemExit(f"❌ 缺少页面模板：{TEMPLATE_FILE}")
    return TEMPLATE_FILE.read_text(encoding="utf-8")



# ------------------------------------------------------------
# 7. 主流程
# ------------------------------------------------------------
def main() -> int:
    setup_console()
    log("🌤  江西省 11 市天气可视化 · 构建开始")
    session = new_session()
    cache = load_cache()
    wiki_ok = probe_wiki(session)

    payload: dict[str, dict] = {}
    fail_cities: list[str] = []
    source_stat: dict[str, int] = {}

    for city in CITIES:
        log(f"→ {city['name']} …")
        try:
            daily = fetch_weather(city, session)
        except RuntimeError as err:
            log(f"  ✗ {err}")
            fail_cities.append(city["name"])
            continue

        forecast = build_forecast(daily)
        if len(forecast) < 7:
            log(f"  ⚠️  只拿到 {len(forecast)} 天数据，已跳过")
            fail_cities.append(city["name"])
            continue

        intro, source = build_city_intro(city, session, cache, wiki_ok)
        source_stat[source] = source_stat.get(source, 0) + 1
        payload[city["key"]] = build_city_payload(city, forecast, intro, source)
        log(f"  ✓ {forecast[0]['weather']} {forecast[0]['low']}~{forecast[0]['high']}℃ · 特色来源：{source}")

    if not payload:
        log("❌ 所有城市天气数据都获取失败，构建中止")
        return 1

    save_cache(cache)

    order = [c["key"] for c in CITIES if c["key"] in payload]
    html = (
        load_template()
        .replace("__CITY_JSON__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__CITY_ORDER__", json.dumps(order, ensure_ascii=False))
        .replace("__BUILD_TIME__", datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    OUTPUT_FILE.write_text(html, encoding="utf-8")

    # ---- 自检 ----
    problems = []
    for key in order:
        name = payload[key]["name"]
        if name not in html:
            problems.append(f"{name}: 未出现在 HTML 中")
        if not payload[key]["intro"].strip():
            problems.append(f"{name}: 城市简介为空")
        if not payload[key]["advice"]:
            problems.append(f"{name}: 旅行建议为空")
    for city in CITIES:
        if city["key"] not in payload:
            problems.append(f"{city['name']}: 数据缺失（已跳过）")

    log("")
    log(f"✅ 生成完成：{OUTPUT_FILE.name}（{len(order)}/{len(CITIES)} 城 · {OUTPUT_FILE.stat().st_size / 1024:.1f} KB）")
    log(f"   特色来源分布：{source_stat}")
    if fail_cities:
        log(f"⚠️  天气抓取失败：{'、'.join(fail_cities)}")
    if problems:
        log("⚠️  自检发现问题：")
        for p in problems:
            log(f"   - {p}")
        return 2

    log("   自检通过：城市齐全、简介与建议均非空")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        log("已中断")
        sys.exit(130)
