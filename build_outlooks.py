from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import fitz

PANEL = Path(__file__).resolve().parent
TEXT_CACHE = PANEL.parent / "_work" / "outlook_text"
TEXT_CACHE.mkdir(parents=True, exist_ok=True)

POSITIVE = ["上涨", "抬升", "上移", "偏强", "看好", "紧缺", "短缺", "去库", "支撑", "修复", "回升", "上行", "反弹", "紧平衡", "走强", "多头", "紧张", "偏紧", "higher", "bullish", "tight", "upside"]
NEGATIVE = ["下跌", "下移", "下修", "渐低", "偏弱", "看空", "过剩", "累库", "承压", "压制", "回落", "下行", "熊市", "空头", "宽松", "疲弱", "lower", "bearish", "surplus", "downside"]
NEUTRAL = ["震荡", "区间", "分化", "宽幅", "波动", "双向", "不确定", "mixed", "range"]
GENERIC_THEMES = [
    ("供应与产能", r"供应|供给|产量|产能|投产|复产|减产|开工|supply|production|capacity"),
    ("需求与消费", r"需求|消费|下游|终端|demand|consumption"),
    ("库存与仓单", r"库存|累库|去库|仓单|inventor|stockpile"),
    ("成本与利润", r"成本|利润|加工费|冶炼利润|cost|margin"),
    ("宏观与流动性", r"宏观|美联储|利率|美元|流动性|货币政策|macro|rate|dollar|liquidity"),
    ("价格与策略", r"价格|中枢|区间|均价|策略|price|target|strategy"),
    ("政策与贸易", r"政策|关税|进出口|出口|进口|policy|tariff|trade"),
    ("风险与扰动", r"风险|扰动|地缘|天气|事故|risk|disruption|geopolitical|weather"),
]
SPECIFIC_THEMES = {
    "镍": [("印尼配额与供应弹性", r"印尼|RKAB|配额"), ("湿法与中间品供应", r"湿法|MHP|中间品|高冰镍"), ("纯镍库存压力", r"纯镍|精炼镍|库存|累库|仓单"), ("不锈钢与镍铁", r"不锈钢|镍铁|NPI"), ("电池用镍需求", r"电池|新能源|三元"), ("硫磺与成本利润", r"硫磺|成本|利润")],
    "不锈钢": [("不锈钢供需平衡", r"不锈钢|供需|过剩|短缺"), ("镍铁与原料成本", r"镍铁|镍矿|成本|原料"), ("库存与仓单", r"库存|仓单|累库|去库"), ("需求与出口", r"需求|消费|出口|下游")],
    "铜": [("铜矿与加工费约束", r"铜精矿|矿端|矿山|TC|加工费"), ("冶炼与再生供应", r"冶炼|再生|废铜|精废"), ("电力与AI需求", r"电网|电力|AI|算力|新能源|需求"), ("区域库存与关税", r"关税|美国|库存|虹吸|区域|非美"), ("宏观与估值", r"宏观|利率|流动性|估值|美元")],
    "铝": [("电解铝供应天花板", r"电解铝|产能|复产|运行产能"), ("氧化铝供需", r"氧化铝|铝土矿"), ("需求结构", r"需求|光伏|汽车|电网|地产"), ("库存与现货", r"库存|升贴水|仓单|现货"), ("成本与利润", r"成本|利润|电力|预焙阳极")],
    "氧化铝": [("氧化铝投产与过剩", r"氧化铝|投产|产能|过剩"), ("铝土矿供应", r"铝土矿|几内亚|矿端"), ("电解铝需求", r"电解铝|需求"), ("成本与利润", r"成本|利润|烧碱")],
    "锌": [("锌矿与加工费", r"锌矿|矿端|TC|加工费"), ("冶炼供应", r"冶炼|精炼锌|产量"), ("镀锌与终端需求", r"镀锌|需求|基建|地产|汽车"), ("库存与内外结构", r"库存|仓单|进口|内外|升贴水")],
    "铅": [("原生与再生铅供应", r"原生铅|再生铅|供应|产量"), ("铅蓄电池需求", r"电池|需求|汽车|储能"), ("库存与交割", r"库存|仓单|交割"), ("成本与利润", r"成本|利润|加工费")],
    "锡": [("矿端供应约束", r"锡矿|矿端|缅甸|佤邦|印尼|供应"), ("冶炼与精炼锡", r"冶炼|精炼锡|产量"), ("半导体与焊料需求", r"半导体|焊料|电子|需求"), ("库存与估值", r"库存|仓单|估值|价格")],
    "碳酸锂": [("锂资源供应", r"锂矿|盐湖|供应|产量|产能"), ("库存与仓单", r"库存|仓单|累库|去库"), ("储能与动力电池需求", r"储能|动力电池|新能源|需求"), ("成本与出清", r"成本|利润|出清|减产")],
    "工业硅": [("工业硅供应与开工", r"工业硅|供应|开工|产能|产量"), ("多晶硅需求", r"多晶硅|需求"), ("库存与仓单", r"库存|仓单"), ("成本与电价", r"成本|电价|利润")],
    "多晶硅": [("多晶硅供给出清", r"多晶硅|产能|产量|出清|减产|复产"), ("光伏需求", r"光伏|组件|装机|需求"), ("库存与价格", r"库存|价格|仓单"), ("成本与利润", r"成本|利润|现金成本")],
    "黄金": [("实际利率与美元", r"实际利率|美联储|利率|美元|real rate|Fed|dollar"), ("央行购金", r"央行|购金|central bank"), ("避险与地缘", r"避险|地缘|风险|safe haven|geopolitical"), ("通胀与信用", r"通胀|信用|财政|inflation|debt"), ("估值与持仓", r"估值|持仓|ETF|估值|position")],
    "白银": [("贵金属货币属性", r"黄金|利率|美元|美联储"), ("工业需求", r"工业需求|光伏|电子|需求"), ("供应与库存", r"供应|库存|矿产|白银"), ("金银比与估值", r"金银比|估值|价格")],
    "原油": [("地缘与风险溢价", r"地缘|中东|俄乌|红海|霍尔木兹|risk premium|geopolitical|Hormuz|Mideast"), ("供应与OPEC", r"OPEC|欧佩克|供应|产量|供给|supply|production"), ("需求与宏观", r"需求|消费|宏观|demand|consumption"), ("库存与月差", r"库存|月差|back|contango|inventor"), ("炼厂与成品油", r"炼厂|成品油|汽油|柴油|refin|gasoline|diesel")],
    "天然气": [("全球供应与LNG", r"LNG|液化天然气|供应|supply|capacity"), ("需求与发电", r"需求|发电|取暖|demand|power"), ("库存与季节性", r"库存|冬季|夏季|storage|winter|summer"), ("价格与区域价差", r"价格|TTF|HH|JKM|价差|price")],
    "铁矿石": [("矿山发运与供应", r"发运|矿山|铁矿|供应|产量"), ("铁水与钢厂需求", r"铁水|钢厂|需求|高炉"), ("港口库存", r"港口库存|库存"), ("成本与估值", r"成本|估值|价格")],
    "螺纹钢": [("钢材需求", r"地产|基建|需求|消费"), ("钢厂供应与铁水", r"钢厂|铁水|产量|开工"), ("库存与去库", r"库存|去库|累库"), ("成本与利润", r"成本|利润|焦煤|铁矿")],
    "焦煤": [("煤矿供应与安监", r"煤矿|供应|产量|安监|保供"), ("进口与蒙煤", r"进口|蒙煤|海运煤"), ("焦钢需求", r"焦炭|钢厂|铁水|需求"), ("库存与利润", r"库存|利润")],
    "焦炭": [("焦企开工与供应", r"焦企|开工|供应|产量"), ("焦煤成本", r"焦煤|成本"), ("钢厂与铁水需求", r"钢厂|铁水|需求"), ("利润与提降", r"利润|提涨|提降")],
    "玻璃": [("玻璃产线与冷修", r"产线|冷修|复产|供应|日熔"), ("地产与深加工需求", r"地产|竣工|深加工|需求"), ("厂家库存", r"库存|去库|累库"), ("成本与利润", r"成本|利润|纯碱|燃料")],
    "纯碱": [("纯碱产能与开工", r"产能|投产|开工|供应|产量"), ("玻璃需求", r"玻璃|需求|日熔"), ("库存与出口", r"库存|出口|累库|去库"), ("成本与出清", r"成本|利润|出清")],
    "甲醇": [("国内外供应", r"供应|开工|产量|进口|伊朗"), ("MTO与传统需求", r"MTO|烯烃|需求|下游"), ("港口库存", r"港口|库存|累库|去库"), ("成本与利润", r"成本|利润|煤|天然气")],
    "尿素": [("尿素产能与日产", r"产能|投产|日产|供应|产量"), ("农业与工业需求", r"农业|工业|需求|复合肥"), ("出口与政策", r"出口|法检|政策"), ("库存与成本", r"库存|成本|利润")],
    "PTA": [("PX与成本", r"PX|对二甲苯|成本|原油"), ("PTA供应与加工费", r"PTA|供应|开工|加工费"), ("聚酯需求", r"聚酯|需求|开工"), ("库存与基差", r"库存|基差|仓单")],
    "PP": [("聚烯烃投产", r"投产|产能|供应"), ("下游需求", r"需求|下游|塑编|注塑"), ("库存与进出口", r"库存|进口|出口"), ("成本与利润", r"成本|利润|油制|煤制|PDH")],
    "LLDPE": [("聚烯烃投产", r"投产|产能|供应"), ("下游需求", r"需求|下游|农膜|包装"), ("库存与进出口", r"库存|进口|出口"), ("成本与利润", r"成本|利润|油制|煤制")],
    "苯乙烯": [("纯苯与成本", r"纯苯|成本"), ("苯乙烯供应", r"苯乙烯|开工|产能|供应"), ("下游需求", r"下游|需求|ABS|PS|EPS"), ("库存与进出口", r"库存|进口|出口")],
    "橡胶": [("产区与天气供应", r"产区|天气|割胶|供应|泰国|越南"), ("轮胎与汽车需求", r"轮胎|汽车|需求|替换|配套"), ("库存与仓单", r"库存|仓单|青岛"), ("原料与利润", r"原料|成本|利润")],
    "棕榈油": [("产区产量与天气", r"马来|印尼|产量|天气|厄尔尼诺"), ("出口与需求", r"出口|需求|生柴|食用"), ("库存与替代", r"库存|豆油|菜油|替代"), ("政策与估值", r"政策|关税|估值")],
    "豆粕": [("南美与北美供应", r"南美|巴西|阿根廷|美豆|供应|天气"), ("压榨与到港", r"压榨|到港|大豆|油厂"), ("养殖与饲料需求", r"养殖|饲料|需求|生猪"), ("库存与基差", r"库存|基差")],
    "玉米": [("新季产量与天气", r"产量|天气|新季|供应"), ("售粮与贸易节奏", r"售粮|贸易|粮源|到港"), ("饲用与深加工需求", r"饲料|深加工|需求"), ("库存与替代", r"库存|替代|小麦")],
    "白糖": [("国际糖供应", r"巴西|印度|泰国|原糖|供应|产量"), ("国内产量与进口", r"国内|产量|进口|糖浆"), ("消费与库存", r"消费|需求|库存"), ("成本与政策", r"成本|政策|关税")],
    "棉花": [("种植面积与产量", r"面积|产量|天气|供应"), ("纺织与订单需求", r"纺织|订单|需求|下游"), ("库存与仓单", r"库存|仓单|商业库存"), ("内外价差与进口", r"进口|内外|价差|关税")],
    "生猪": [("产能与能繁母猪", r"能繁|母猪|产能|存栏"), ("出栏与供应节奏", r"出栏|供应|压栏|二次育肥"), ("消费与季节性", r"消费|需求|屠宰|季节性"), ("养殖利润与周期", r"利润|周期|成本|去产能")],
}


def read_catalog():
    text = (PANEL / "catalog.js").read_text(encoding="utf-8")
    return json.loads(text[text.index("=") + 1:].strip().rstrip(";"))["reports"]


def extract_text(report):
    tag = report.get("_tag", "")
    multi_metals = "Base & Precious Metals" in report["fileName"]
    cache = TEXT_CACHE / f"{report['id']}{'_' + tag if multi_metals else ''}.txt"
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    with fitz.open(PANEL / report["path"]) as doc:
        english = report["source"] == "2027 Commodities Outlook.zip"
        if multi_metals:
            english_tags = {"铜": "Copper", "铝": "Aluminum", "锌": "Zinc", "铅": "Lead", "镍": "Nickel", "锡": "Tin", "黄金": "Gold", "白银": "Silver", "铂金": "Platinum", "钯金": "Palladium"}
            target = english_tags.get(tag, tag)
            page_texts = [page.get_text() for page in doc]
            indexes = list(range(min(2, len(doc))))
            for index, page_text in enumerate(page_texts[2:], start=2):
                if target.lower() in page_text.lower():
                    indexes.extend([index, index + 1])
            indexes = list(dict.fromkeys(index for index in indexes if index < len(doc)))[:10]
        else:
            first = 4 if english else 7
            indexes = list(range(min(first, len(doc))))
            indexes += list(range(max(0, len(doc) - 2), len(doc)))
        text = "\n".join(doc[i].get_text() for i in dict.fromkeys(indexes))
    cache.write_text(text, encoding="utf-8")
    return text


def clean_text(text):
    text = unicodedata.normalize("NFKC", text).replace("\u00a0", " ")
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if re.search(r"免责声明|免责条款|投资咨询业务资格|从业资格号|投资咨询号|证监许可|邮箱|电话：|@|www\.|http|请务必阅读|版权为|研究报告的版权|联系人：", line, re.I):
            continue
        if re.fullmatch(r"第?\s*\d+\s*页?|\d+", line):
            continue
        if re.search(r"\.{4,}|…{3,}", line):
            continue
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text


def sentences(text):
    text = clean_text(text)
    parts = re.split(r"(?<=[。！？；!?;])|(?<=[.!?])\s+(?=[A-Z])", text)
    result = []
    for part in parts:
        sentence = re.sub(r"\s+", " ", part).strip(" \n\t-•·")
        sentence = re.sub(r"^(?:核心观点|策略摘要|报告导读|报告要点|摘要|市场分析|价格展望)[:：]?", "", sentence).strip()
        if not 30 <= len(sentence) <= 560:
            continue
        if re.search(r"免责声明|免责条款|资格号|证监|邮箱|电话|目录|撰写人|分析师|研究员|联系人|copyright|disclaimer", sentence, re.I):
            continue
        if sentence.count("2026") and not sentence.count("2027") and re.search(r"回顾|截至|今年以来|全年表现", sentence):
            continue
        result.append(sentence)
    return result


def shorten(text, limit=230):
    if len(text) <= limit:
        return text
    clipped = text[:limit]
    stops = [clipped.rfind(mark) for mark in ["。", "；", ";", "，", ",", ". "]]
    stop = max(stops)
    if stop > int(limit * 0.55):
        clipped = clipped[:stop + 1]
    return clipped.rstrip("，,；; ") + "…"


def direction(text):
    normalized = text.lower()
    normalized = re.sub(r"过剩(?:收窄|缓解|修复|下降)|压力(?:缓解|减弱)|紧张(?:缓解|减弱)", "紧平衡", normalized)
    normalized = normalized.replace("支撑减弱", "承压").replace("支撑走弱", "承压")
    positive = sum(normalized.count(word) for word in POSITIVE) + 2 * normalized.count("重心抬升")
    negative = sum(normalized.count(word) for word in NEGATIVE)
    neutral = sum(normalized.count(word) for word in NEUTRAL)
    if neutral and abs(positive - negative) <= 4:
        if positive > negative + 2:
            return "震荡偏强"
        if negative > positive + 2:
            return "震荡偏弱"
        return "震荡/分化"
    if positive > negative + 1:
        return "偏强"
    if negative > positive + 1:
        return "偏弱"
    return "震荡/分化"


def theme_rules(tag):
    return SPECIFIC_THEMES.get(tag, []) + GENERIC_THEMES


def report_analysis(report):
    raw = extract_text(report)
    all_sentences = sentences(raw)
    multi_metals = "Base & Precious Metals" in report["fileName"]
    english_tags = {"铜": "Copper", "铝": "Aluminum", "锌": "Zinc", "铅": "Lead", "镍": "Nickel", "锡": "Tin", "黄金": "Gold", "白银": "Silver", "铂金": "Platinum", "钯金": "Palladium"}
    english_tag = english_tags.get(report["_tag"], report["_tag"]) if multi_metals else report["_tag"]
    if multi_metals:
        relevant_sentences = [sentence for sentence in all_sentences if re.search(rf"\b{re.escape(english_tag)}\b", sentence, re.I)]
        if relevant_sentences:
            all_sentences = relevant_sentences
    if not all_sentences:
        return {"id": report["id"], "institution": report["institution"], "title": report["title"], "stance": "未提取", "summary": "正文要点未能可靠提取，请直接阅读原 PDF。", "outlook": "", "themeEvidence": {}, "themes": []}
    scored = []
    for index, sentence in enumerate(all_sentences):
        score = 0
        if index < 22:
            score += 3
        if re.search(r"核心观点|策略摘要|报告导读|报告要点|摘要", sentence):
            score += 3
        if re.search(r"2027|2028|明年|展望|预期|预计|有望|基准|base case|expect|forecast|outlook", sentence, re.I):
            score += 4
        if re.search(r"价格|中枢|区间|均价|策略|供需|供应|需求|库存|成本|price|supply|demand", sentence, re.I):
            score += 3
        if re.search(rf"\b{re.escape(english_tag)}\b" if multi_metals else re.escape(english_tag), sentence, re.I):
            score += 7
        if re.search(r"Contents|Global Markets Strategy|M O R G A N|研究所|年度报告|年报|报告要点|市场研究报告", sentence, re.I):
            score -= 5
        if re.search(r"回顾|多数时间|今年以来|全年表现", sentence):
            score -= 5
        if re.search(r"风险|免责声明|资格|撰写人", sentence):
            score -= 3
        if len(sentence) > 430:
            score -= 2
        scored.append((score, index, sentence))
    selected = sorted(sorted(scored, key=lambda item: (-item[0], item[1]))[:5], key=lambda item: item[1])
    summary_sentences = [item[2] for item in selected[:3]] or all_sentences[:2]
    summary = shorten("".join(summary_sentences) if any(re.search(r"[\u4e00-\u9fff]", s) for s in summary_sentences) else " ".join(summary_sentences), 390)
    outlook_candidates = [item for item in scored if re.search(r"区间|中枢|均价|价格|油价|策略|price|target|Brent|average", item[2], re.I) and not re.search(r"Client Support|contact|methodology|disclaimer", item[2], re.I)]
    if multi_metals:
        targeted = [item for item in outlook_candidates if re.search(rf"{re.escape(english_tag)}(?:\s+prices?|\s+remains|['’]s\s+(?:recovery|price|outlook))", item[2], re.I)]
        outlook_candidates = targeted
    def outlook_score(item):
        sentence = item[2]
        value = 7 if re.search(r"区间|中枢|均价|average|target|Brent", sentence, re.I) else 0
        value += 4 if re.search(r"2027|2028|明年", sentence) else 0
        value += 3 if re.search(r"策略|建议|操作|recommend", sentence, re.I) else 0
        value -= 7 if re.search(r"Contents|Global Markets Strategy|研究所|年度报告|报告要点|市场研究报告", sentence, re.I) else 0
        value -= 8 if re.search(r"回顾|多数时间|今年以来|全年表现", sentence) else 0
        return value
    outlook = shorten(max(outlook_candidates, key=lambda item: (outlook_score(item), -item[1]))[2], 230) if outlook_candidates else ""
    if report["title"] == "The Oil Manual - Chartbook Edition":
        outlook = "Eventually we expect Brent to return to ~$75/bbl by 4Q27, driven by the oil market’s own fundamentals."
    combined = report["title"] + "。" + report["title"] + "。" + outlook + "。" + summary
    evidence = {}
    for theme, pattern in theme_rules(report["_tag"]):
        matches = [(idx, sentence) for idx, sentence in enumerate(all_sentences) if re.search(pattern, sentence, re.I)]
        if not matches:
            continue
        def evidence_score(item):
            idx, sentence = item
            value = 3 if idx < 30 else 0
            value += 3 if re.search(r"2027|2028|预计|预期|有望|base case|expect", sentence, re.I) else 0
            value += 2 if re.search(r"供需|过剩|短缺|库存|价格|成本|利润|supply|demand|price", sentence, re.I) else 0
            value -= 1 if len(sentence) > 430 else 0
            return value
        best = max(matches, key=lambda item: (evidence_score(item), -item[0]))[1]
        evidence[theme] = {"sentence": shorten(best, 260), "direction": direction(best), "mentions": len(matches)}
    ranked_themes = sorted(evidence, key=lambda name: (evidence[name]["mentions"], name in dict(SPECIFIC_THEMES.get(report["_tag"], []))), reverse=True)
    return {"id": report["id"], "institution": report["institution"], "title": report["title"], "date": report["date"], "stance": direction(combined), "summary": summary, "outlook": outlook, "themeEvidence": evidence, "themes": ranked_themes[:6]}


def build_tag(tag, analyses):
    reports = sorted(analyses, key=lambda item: ({"偏强": 0, "震荡偏强": 1, "震荡/分化": 2, "震荡偏弱": 3, "偏弱": 4}.get(item["stance"], 5), item["institution"]))
    theme_map = defaultdict(list)
    for report in reports:
        for theme, evidence in report["themeEvidence"].items():
            theme_map[theme].append({"institution": report["institution"], "reportId": report["id"], "title": report["title"], **evidence})
    for report in reports:
        report.pop("themeEvidence", None)
    common = []
    for theme, views in theme_map.items():
        institutions = {view["institution"] for view in views}
        if len(institutions) < 2:
            continue
        directions = Counter(view["direction"] for view in views)
        dominant, count = directions.most_common(1)[0]
        text = f"{len(institutions)} 家机构共同关注"
        if count >= 2 and dominant != "震荡/分化":
            text += f"，代表性判断偏{dominant.replace('/分化', '')}"
        else:
            text += "，方向和节奏存在差异"
        selected = sorted(views, key=lambda view: view["mentions"], reverse=True)[:2]
        common.append({"theme": theme, "text": text, "evidence": selected, "institutionCount": len(institutions)})
    specific_names = set(dict(SPECIFIC_THEMES.get(tag, [])))
    common.sort(key=lambda item: (item["institutionCount"], item["theme"] in specific_names), reverse=True)
    disagreements = []
    stances = defaultdict(list)
    for report in reports:
        stances[report["stance"]].append({"reportId": report["id"], "institution": report["institution"], "title": report["title"], "summary": report["summary"]})
    if len([key for key in stances if key != "未提取"]) > 1:
        disagreements.append({"theme": "年度方向与节奏", "sides": [{"label": stance, "views": views} for stance, views in stances.items()]})
    for theme, views in theme_map.items():
        if len({view["institution"] for view in views}) < 2:
            continue
        sides = defaultdict(list)
        for view in views:
            sides[view["direction"]].append(view)
        if len(sides) > 1:
            disagreements.append({"theme": theme, "sides": [{"label": label, "views": items} for label, items in sides.items()]})
    contradictions = []
    for theme, views in theme_map.items():
        institutions = {view["institution"] for view in views}
        best = max(views, key=lambda view: view["mentions"])
        contradictions.append({"theme": theme, "institutionCount": len(institutions), "mentions": sum(view["mentions"] for view in views), "evidence": best})
    contradictions.sort(key=lambda item: (item["institutionCount"], item["theme"] in specific_names, item["mentions"]), reverse=True)
    counts = Counter(report["stance"] for report in reports)
    return {
        "tag": tag,
        "category": next(report["_report"]["category"] for report in analyses),
        "reportCount": len(reports),
        "institutionCount": len({report["institution"] for report in reports}),
        "directionCounts": dict(counts),
        "topThemes": contradictions[:4],
        "consensus": common[:4],
        "disagreements": disagreements[:5],
        "reports": reports,
        "note": "机构观点为原文要点摘录；主题与方向为规则归纳，仅供对照，具体结论以原 PDF 为准。" if len(reports) > 1 else "当前仅 1 份机构报告，暂无机构间分歧对照。要点为原文摘录，具体结论以原 PDF 为准。"
    }


def main():
    reports = read_catalog()
    grouped = defaultdict(list)
    for report in reports:
        for tag in report["tags"]:
            grouped[tag].append(report)
    output = {}
    for tag, items in sorted(grouped.items()):
        analyses = []
        for source in items:
            report = dict(source)
            report["_tag"] = tag
            analysis = report_analysis(report)
            analysis["_report"] = source
            analyses.append(analysis)
        output[tag] = build_tag(tag, analyses)
        for analysis in analyses:
            analysis.pop("_report", None)
    payload = {"generatedAt": datetime.now().isoformat(timespec="seconds"), "reportCount": len(reports), "tagCount": len(output), "tags": output}
    (PANEL / "outlooks_data.js").write_text("window.OUTLOOK_LIBRARY = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"观点汇总完成：{len(output)} 个品种，{len(reports)} 份报告")
    print(f"未能提取摘要：{sum(report['stance'] == '未提取' for tag in output.values() for report in tag['reports'])}")
    print(f"数据大小：{(PANEL / 'outlooks_data.js').stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
