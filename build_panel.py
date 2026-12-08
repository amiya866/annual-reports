from __future__ import annotations

import hashlib
import io
import json
import re
import sys
from pathlib import Path, PurePosixPath

import fitz
import rarfile
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PANEL = Path(__file__).resolve().parent
REPORTS = PANEL / "reports"
COVERS = PANEL / "covers"

ARCHIVES = [
    ("【国君期货】2027年报合集.rar", "国泰君安期货", "2027年报"),
    ("2026年创元期货金融&商品年报.rar", "创元期货", "2026年报"),
    ("2027年金瑞期货品种年报合集.zip", "金瑞期货", "2027年报"),
    ("方正年报2026-11-30(1).zip", "方正中期期货", "2027年报"),
    ("中信期货2027年度策略报告合集.zip", "中信期货", "2027年报"),
    ("卓创2026年年报(1)(1)(1).zip", "卓创资讯", "2026—2027年报"),
    ("2027 Commodities Outlook.zip", "海外投行", "2027年报"),
    ("华泰期货年报20261206.zip", "华泰期货", "2027年报"),
]

WINRAR_CANDIDATES = [
    Path(r"D:/Program Files/WinRAR/UnRAR.exe"),
    Path(r"C:/Program Files/WinRAR/UnRAR.exe"),
    Path(r"C:/Program Files (x86)/WinRAR/UnRAR.exe"),
]

RULES = [
    (r"Base & Precious Metals", ["铜", "铝", "锌", "铅", "镍", "锡", "贵金属", "黄金", "白银"]),
    (r"Cross-Commodity|Commodities Derivatives", ["大宗商品", "商品配置策略"]),
    (r"Not Goldilocks for Gold", ["黄金", "贵金属"]),
    (r"PRECIOUS|Precious Metals", ["贵金属", "黄金", "白银", "铂金", "钯金"]),
    (r"NATURAL GAS", ["天然气"]),
    (r"OIL ANALYST|Oil Outlook|Oil Manual", ["原油"]),
    (r"华泰期货饲料板块", ["豆粕", "菜粕", "饲料"]),
    (r"华泰期货油料", ["大豆", "花生"]),
    (r"华泰期货养殖板块", ["生猪", "养殖"]),
    (r"华泰期货氯碱", ["烧碱", "PVC"]),
    (r"华泰期货聚酯产业链", ["PX", "PTA", "MEG", "短纤", "瓶片"]),
    (r"华泰期货铁合金", ["硅铁", "锰硅"]),
    (r"华泰期货量化", ["量化策略"]),
    (r"华泰期货商品策略", ["商品配置策略"]),
    (r"华泰期货外汇", ["汇率"]),
    (r"华泰期货股指", ["股指"]),
    (r"华泰期货国债", ["国债"]),
    (r"周度研究精汇", ["综合研究"]),
    (r"镍\s*[&、和与]?\s*不锈钢", ["镍", "不锈钢"]),
    (r"工业硅\s*[、和与]?\s*多晶硅", ["工业硅", "多晶硅"]),
    (r"铝\s*[、&]\s*氧化铝\s*[、&]\s*(?:铸造)?铝合金|氧化铝&铝&铝合金|铝产业链", ["铝", "氧化铝", "铝合金"]),
    (r"碳酸锂\s*[、和与]?\s*氢氧化锂", ["碳酸锂", "氢氧化锂"]),
    (r"黄金\s*[&、和与]\s*白银", ["黄金", "白银", "贵金属"]),
    (r"铂\s*[、和与]\s*钯|铂金钯金", ["铂金", "钯金"]),
    (r"焦煤\s*[、和与]?\s*焦炭|双焦", ["焦煤", "焦炭"]),
    (r"螺纹钢\s*[、和与]\s*热轧卷板", ["螺纹钢", "热轧卷板"]),
    (r"硅铁\s*[、和与]\s*锰硅", ["硅铁", "锰硅"]),
    (r"玻璃\s*[、和与]?\s*纯碱", ["玻璃", "纯碱"]),
    (r"对二甲苯\s*[、和与]\s*PTA\s*[、和与]\s*MEG\s*[、和与]\s*短纤\s*[、和与]\s*瓶片", ["PX", "PTA", "MEG", "短纤", "瓶片"]),
    (r"PX\s*(?:及|[-—])\s*PTA|PX-PTA", ["PX", "PTA"]),
    (r"PX-TA-EG-PF-PR", ["PX", "PTA", "MEG", "短纤", "瓶片"]),
    (r"纯苯\s*[、和与]?\s*苯乙烯|纯苯和苯乙烯", ["纯苯", "苯乙烯"]),
    (r"燃料油\s*[、和与]\s*低硫燃料油|燃油\s*[、和与]\s*低硫燃油", ["燃料油", "低硫燃料油"]),
    (r"LLDPE\s*[、和与]\s*PP", ["LLDPE", "PP"]),
    (r"塑料\s*[、和与]\s*PP\s*[、和与]\s*丙烯", ["LLDPE", "PP", "丙烯"]),
    (r"LPG\s*[、和与]\s*丙烯", ["LPG", "丙烯"]),
    (r"豆粕\s*[、和与]\s*菜粕", ["豆粕", "菜粕"]),
    (r"纸浆\s*[、和与]?\s*(?:胶版印刷纸|双胶纸)", ["纸浆", "双胶纸"]),
    (r"集运指数|欧线集运|金融欧线|航运（集运）|华泰期货航运", ["集运指数（欧线）"]),
    (r"固定收益（国债）|金融国债", ["国债"]),
    (r"固定收益（汇率）", ["汇率"]),
    (r"权益及期权策略（股指）|金融股指|_\[期指\]", ["股指"]),
    (r"权益及期权策略（金融期权）|_\[期权\]", ["金融期权"]),
    (r"金融工程（FOF）", ["FOF"]),
    (r"金融期货", ["金融期货"]),
    (r"能源转型与碳中和（AI算力）|_\[算力\]", ["AI算力"]),
    (r"能源转型与碳中和（传统能源）", ["传统能源"]),
    (r"电力\s*&\s*双碳|_\[电力\]", ["电力", "碳中和"]),
    (r"能源转型与碳中和（新能源）", ["新能源"]),
    (r"金融贵金属", ["贵金属"]),
    (r"黑色建材（黑色金属）", ["黑色金属"]),
    (r"航运（大宗贸易）", ["大宗贸易"]),
    (r"农业（橡胶类）", ["橡胶"]),
    (r"农业（油脂）", ["油脂"]),
    (r"豆类", ["大豆", "豆粕", "豆油"]),
    (r"菜系", ["菜粕", "菜油"]),
    (r"豆一|_\[大豆\]", ["大豆"]),
    (r"宏观总量|中国宏观经济|中信期货宏观", ["宏观"]),
    (r"海外宏观|全球宏观", ["海外宏观"]),
    (r"商品配置策略", ["商品配置策略"]),
    (r"配置策略", ["资产配置"]),
    (r"贸易流向", ["贸易流向"]),
    (r"风险管理", ["风险管理"]),
    (r"港美股", ["港美股"]),
    (r"金工", ["金融工程"]),
    (r"电解铝", ["铝"]),
    (r"氧化铝", ["氧化铝"]),
    (r"铝合金", ["铝合金"]),
    (r"碳酸锂|有色锂|（锂）", ["碳酸锂"]),
    (r"氢氧化锂", ["氢氧化锂"]),
    (r"多晶硅", ["多晶硅"]),
    (r"工业硅|金瑞期货硅年报", ["工业硅"]),
    (r"贵金属", ["贵金属"]),
    (r"黄金", ["黄金"]),
    (r"白银", ["白银"]),
    (r"铂金|（铂）", ["铂金"]),
    (r"钯金|（钯）", ["钯金"]),
    (r"不锈钢", ["不锈钢"]),
    (r"镍", ["镍"]),
    (r"铜", ["铜"]),
    (r"锌", ["锌"]),
    (r"铅", ["铅"]),
    (r"锡", ["锡"]),
    (r"钴", ["钴"]),
    (r"铝", ["铝"]),
    (r"铁矿石", ["铁矿石"]),
    (r"钢材", ["钢材"]),
    (r"螺纹钢", ["螺纹钢"]),
    (r"热轧卷板", ["热轧卷板"]),
    (r"焦煤", ["焦煤"]),
    (r"焦炭", ["焦炭"]),
    (r"动力煤", ["动力煤"]),
    (r"煤炭", ["煤炭"]),
    (r"玻璃", ["玻璃"]),
    (r"纯碱", ["纯碱"]),
    (r"硅铁", ["硅铁"]),
    (r"锰硅", ["锰硅"]),
    (r"原油", ["原油"]),
    (r"低硫燃料油", ["低硫燃料油"]),
    (r"燃料油", ["燃料油"]),
    (r"沥青", ["沥青"]),
    (r"液化石油气|LPG", ["LPG"]),
    (r"天然气", ["天然气"]),
    (r"乙烷", ["乙烷"]),
    (r"石脑油", ["石脑油"]),
    (r"溶剂油", ["溶剂油"]),
    (r"(?<![A-Za-z])MTBE(?![A-Za-z])", ["MTBE"]),
    (r"(?<![A-Za-z])SBS(?![A-Za-z])", ["SBS"]),
    (r"丙烯", ["丙烯"]),
    (r"聚烯烃", ["LLDPE", "PP"]),
    (r"(?<![A-Za-z])LLDPE(?![A-Za-z])", ["LLDPE"]),
    (r"(?<![A-Za-z])PP(?![A-Za-z])", ["PP"]),
    (r"(?<![A-Za-z])PVC(?![A-Za-z])", ["PVC"]),
    (r"(?<![A-Za-z])PTA(?![A-Za-z])", ["PTA"]),
    (r"(?<![A-Za-z])PX(?![A-Za-z])", ["PX"]),
    (r"(?<![A-Za-z])MEG(?![A-Za-z])", ["MEG"]),
    (r"短纤", ["短纤"]),
    (r"瓶片", ["瓶片"]),
    (r"纯苯", ["纯苯"]),
    (r"苯乙烯", ["苯乙烯"]),
    (r"甲醇", ["甲醇"]),
    (r"尿素", ["尿素"]),
    (r"烧碱", ["烧碱"]),
    (r"合成橡胶", ["合成橡胶"]),
    (r"天然橡胶", ["天然橡胶"]),
    (r"橡胶", ["橡胶"]),
    (r"聚醚多元醇", ["聚醚多元醇"]),
    (r"脂肪醇", ["脂肪醇"]),
    (r"非离子表面活性剂", ["表面活性剂"]),
    (r"高α烯烃", ["高α烯烃"]),
    (r"增塑剂", ["增塑剂"]),
    (r"润滑油基础油", ["润滑油基础油"]),
    (r"烷基化油", ["烷基化油"]),
    (r"烯烃碳四", ["烯烃碳四深加工"]),
    (r"棕榈油", ["棕榈油"]),
    (r"葵油", ["葵油"]),
    (r"油脂", ["油脂"]),
    (r"菜粕", ["菜粕"]),
    (r"菜油", ["菜油"]),
    (r"豆粕", ["豆粕"]),
    (r"大豆", ["大豆"]),
    (r"玉米", ["玉米"]),
    (r"棉花", ["棉花"]),
    (r"白糖", ["白糖"]),
    (r"生猪", ["生猪"]),
    (r"鸡蛋", ["鸡蛋"]),
    (r"苹果", ["苹果"]),
    (r"红枣", ["红枣"]),
    (r"花生", ["花生"]),
    (r"纸浆", ["纸浆"]),
    (r"双胶纸", ["双胶纸"]),
    (r"瓦楞纸", ["瓦楞纸"]),
    (r"原木", ["原木"]),
    (r"储能", ["储能"]),
    (r"光伏", ["光伏"]),
    (r"新能源车", ["新能源车"]),
    (r"碳中和", ["碳中和"]),
    (r"电力", ["电力"]),
    (r"宏观", ["宏观"]),
]

CATEGORY_TAGS = {
    "有色与贵金属": {"镍", "不锈钢", "铜", "铝", "氧化铝", "铝合金", "锌", "铅", "锡", "碳酸锂", "氢氧化锂", "钴", "工业硅", "多晶硅", "贵金属", "黄金", "白银", "铂金", "钯金"},
    "黑色与建材": {"黑色金属", "钢材", "螺纹钢", "热轧卷板", "铁矿石", "焦煤", "焦炭", "动力煤", "玻璃", "纯碱", "硅铁", "锰硅"},
    "能源与化工": {"传统能源", "原油", "燃料油", "低硫燃料油", "沥青", "LPG", "天然气", "煤炭", "乙烷", "石脑油", "溶剂油", "MTBE", "SBS", "丙烯", "LLDPE", "PP", "PVC", "PX", "PTA", "MEG", "短纤", "瓶片", "纯苯", "苯乙烯", "甲醇", "尿素", "烧碱", "橡胶", "天然橡胶", "合成橡胶", "聚醚多元醇", "脂肪醇", "表面活性剂", "高α烯烃", "增塑剂", "润滑油基础油", "烷基化油", "烯烃碳四深加工"},
    "农产品与纸浆": {"油脂", "棕榈油", "葵油", "大豆", "豆粕", "豆油", "菜粕", "菜油", "玉米", "棉花", "白糖", "生猪", "鸡蛋", "苹果", "红枣", "花生", "饲料", "养殖", "纸浆", "双胶纸", "瓦楞纸", "原木"},
    "新能源与电力": {"新能源", "储能", "光伏", "新能源车", "电力", "碳中和", "AI算力"},
    "航运": {"集运指数（欧线）", "大宗贸易"},
    "宏观与金融": {"宏观", "海外宏观", "股指", "国债", "汇率", "金融期货", "金融期权", "金融工程", "FOF", "港美股"},
    "策略与其他": {"大宗商品", "商品配置策略", "资产配置", "贸易流向", "风险管理", "量化策略", "综合研究", "其他"},
}


def is_junk(member_name: str) -> bool:
    normalized = member_name.replace("\\", "/")
    name = PurePosixPath(normalized).name
    return normalized.startswith("__MACOSX/") or "/__MACOSX/" in normalized or name.startswith("._") or name == ".DS_Store"


def zip_member_name(member) -> str:
    if member.flag_bits & 0x800:
        return member.filename
    try:
        raw = member.filename.encode("cp437")
    except UnicodeEncodeError:
        return member.filename
    candidates = []
    for encoding in ("utf-8", "gbk"):
        try:
            decoded = raw.decode(encoding)
            candidates.append(decoded)
            try:
                candidates.append(decoded.encode("gbk").decode("utf-8"))
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass
        except UnicodeDecodeError:
            pass
    for candidate in candidates:
        if "华泰期货" in candidate or "周度研究精汇" in candidate:
            return candidate
    try:
        return raw.decode("gbk")
    except UnicodeDecodeError:
        return member.filename


def extract_archives() -> None:
    for candidate in WINRAR_CANDIDATES:
        if candidate.exists():
            rarfile.UNRAR_TOOL = str(candidate)
            break
    for archive_name, institution, _ in ARCHIVES:
        archive = ROOT / archive_name
        destination = REPORTS / institution
        if destination.exists() and any(destination.rglob("*.pdf")):
            print(f"已解压，跳过：{institution}")
            continue
        destination.mkdir(parents=True, exist_ok=True)
        print(f"解压：{archive_name}")
        if archive.suffix.lower() == ".rar":
            with rarfile.RarFile(archive) as rf:
                for member in rf.infolist():
                    if member.isdir() or is_junk(member.filename):
                        continue
                    target = safe_target(destination, member.filename)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with rf.open(member) as src, target.open("wb") as dst:
                        while chunk := src.read(1024 * 1024):
                            dst.write(chunk)
        else:
            import zipfile
            with zipfile.ZipFile(archive) as zf:
                for member in zf.infolist():
                    if member.is_dir() or is_junk(member.filename):
                        continue
                    member_name = zip_member_name(member)
                    target = safe_target(destination, member_name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member) as src, target.open("wb") as dst:
                        while chunk := src.read(1024 * 1024):
                            dst.write(chunk)


def safe_target(destination: Path, member_name: str) -> Path:
    normalized = member_name.replace("\\", "/")
    parts = [p for p in PurePosixPath(normalized).parts if p not in ("", ".", "..")]
    target = destination.joinpath(*parts).resolve()
    if destination.resolve() not in target.parents:
        raise ValueError(f"压缩包路径不安全：{member_name}")
    return target


def clean_title(path: Path, institution: str) -> tuple[str, str]:
    stem = path.stem
    authors = ""
    if institution == "国泰君安期货":
        match = re.search(r"\[([^]]+)\]", stem)
        subject = match.group(1) if match else re.sub(r"^.*期货_?", "", stem).split("_R")[0]
        return f"{subject}｜2027年年度报告", authors
    if institution == "创元期货":
        match = re.match(r"创元期货-期货研报-(.*?)-(20\d{6})-(.*)$", stem)
        if match:
            return match.group(3), match.group(1)
    if institution == "金瑞期货":
        match = re.search(r"年报[-：](.*)$", stem)
        if match:
            return match.group(1), authors
    if institution == "中信期货":
        match = re.search(r"】(.*?)(?:——|$)", stem)
        if match:
            return match.group(1), authors
    if institution == "华泰期货":
        match = re.search(r"(?:年报|年度报告)20\d{6}[：_](.*)$", stem)
        if match:
            return match.group(1), authors
    if re.match(r"(?:GS|JPM|MS|UBS|Citi)_\d{6}_", stem):
        return re.sub(r"^(?:GS|JPM|MS|UBS|Citi)_\d{6}_", "", stem), authors
    return stem, authors


def overseas_institution(stem: str) -> str:
    prefix = stem.split("_", 1)[0]
    return {"GS": "高盛", "JPM": "摩根大通", "MS": "摩根士丹利", "UBS": "瑞银", "Citi": "花旗"}.get(prefix, "海外投行")


def overseas_year(stem: str) -> str:
    if "2026 Outlook" in stem:
        return "2026年报"
    if "202728" in stem or "2027 2028" in stem:
        return "2027—2028展望"
    return "2027年报"


def classify(text: str) -> list[str]:
    tags: list[str] = []
    for pattern, values in RULES:
        if re.search(pattern, text, flags=re.I):
            for value in values:
                if value not in tags:
                    tags.append(value)
    return tags or ["其他"]


def category_for(tags: list[str]) -> str:
    for category, members in CATEGORY_TAGS.items():
        if members.intersection(tags):
            return category
    return "策略与其他"


def publication_date(stem: str) -> str:
    matches = re.findall(r"20\d{6}", stem)
    if matches:
        value = matches[-1]
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    short = re.match(r"(?:GS|JPM|MS|UBS|Citi)_(\d{2})(\d{2})(\d{2})_", stem)
    if short:
        return f"20{short.group(1)}-{short.group(2)}-{short.group(3)}"
    return ""


def make_cover(pdf: Path, target: Path) -> tuple[int, bool]:
    if target.exists():
        with fitz.open(pdf) as doc:
            return doc.page_count, True
    with fitz.open(pdf) as doc:
        pages = doc.page_count
        if not pages:
            return 0, False
        page = doc.load_page(0)
        pix = page.get_pixmap(matrix=fitz.Matrix(0.5, 0.5), alpha=False)
        image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
        image.thumbnail((320, 440), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (320, 440), "#e9e7e2")
        canvas.paste(image, ((320 - image.width) // 2, (440 - image.height) // 2))
        canvas.save(target, "JPEG", quality=80, optimize=True)
        return pages, True


def build_catalog() -> list[dict]:
    records: list[dict] = []
    sources: list[tuple[Path, str, str, str]] = []
    for archive_name, institution, year in ARCHIVES:
        for pdf in sorted((REPORTS / institution).rglob("*.pdf")):
            display_institution = overseas_institution(pdf.stem) if institution == "海外投行" else institution
            report_year = overseas_year(pdf.stem) if institution == "海外投行" else year
            sources.append((pdf, display_institution, report_year, archive_name))
    for pdf in sorted(ROOT.glob("*.pdf")):
        sources.append((pdf, "本目录报告", "2026—2027年报", "目录原有 PDF"))

    for pdf, institution, year, source in sources:
        relative = pdf.relative_to(PANEL).as_posix() if pdf.is_relative_to(PANEL) else "../" + pdf.name
        digest = hashlib.sha1(relative.encode("utf-8")).hexdigest()[:10]
        report_id = f"r{digest}"
        cover = f"covers/{report_id}.jpg"
        title, authors = clean_title(pdf, institution)
        tags = classify(pdf.stem)
        try:
            pages, cover_ok = make_cover(pdf, PANEL / cover)
        except Exception as exc:
            print(f"PDF 读取失败：{pdf}：{exc}", file=sys.stderr)
            pages, cover_ok = 0, False
        records.append({
            "id": report_id,
            "title": title,
            "fileName": pdf.name,
            "path": relative,
            "institution": institution,
            "year": year,
            "source": source,
            "category": category_for(tags),
            "tags": tags,
            "authors": authors,
            "date": publication_date(pdf.stem),
            "pages": pages,
            "size": pdf.stat().st_size,
            "cover": cover if cover_ok else "",
        })
    return records


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    COVERS.mkdir(parents=True, exist_ok=True)
    extract_archives()
    records = build_catalog()
    payload = {
        "generatedAt": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "archiveCount": len(ARCHIVES),
        "archiveReportCount": sum(r["institution"] != "本目录报告" for r in records),
        "reports": records,
    }
    data = "window.REPORT_LIBRARY = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (PANEL / "catalog.js").write_text(data, encoding="utf-8")
    used_covers = {Path(r["cover"]).name for r in records if r["cover"]}
    for cover_file in COVERS.glob("r*.jpg"):
        if cover_file.name not in used_covers:
            cover_file.unlink()
    print(f"目录完成：{len(records)} 份报告，其中合集 {payload['archiveReportCount']} 份")
    actual_institutions = sorted({r["institution"] for r in records})
    print(f"机构：{json.dumps({name: sum(r['institution'] == name for r in records) for name in actual_institutions}, ensure_ascii=False)}")
    print(f"本目录报告：{sum(r['institution'] == '本目录报告' for r in records)}")
    print(f"无法读取页数：{sum(not r['pages'] for r in records)}")
    others = [r["fileName"] for r in records if r["tags"] == ["其他"]]
    print(f"未识别品种：{len(others)}")
    for name in others:
        print(" -", name)


if __name__ == "__main__":
    main()
