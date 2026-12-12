"""PDF test raporu. Yalnızca veritabanındaki GERÇEK test kayıtlarından üretilir."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from zoneinfo import ZoneInfo

from ..config import get_settings
from ..models import Bug, Customer, Project, TestRun

NAVY = colors.HexColor("#0a1633")
BLUE = colors.HexColor("#1e90ff")
STATUS_TR = {"passed": "BAŞARILI", "failed": "BAŞARISIZ", "error": "HATA", "running": "ÇALIŞIYOR", "queued": "SIRADA"}
SEV_TR = {"kritik": "Kritik", "yuksek": "Yüksek", "orta": "Orta", "dusuk": "Düşük"}

_FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF"]


class ReportError(ValueError):
    pass


def _fonts() -> tuple[str, str]:
    if "BYHKN" in pdfmetrics.getRegisteredFontNames():
        return "BYHKN", "BYHKN-B"
    for d in _FONT_DIRS:
        reg, bold = Path(d) / "DejaVuSans.ttf", Path(d) / "DejaVuSans-Bold.ttf"
        if reg.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("BYHKN", str(reg)))
            pdfmetrics.registerFont(TTFont("BYHKN-B", str(bold)))
            return "BYHKN", "BYHKN-B"
    return "Helvetica", "Helvetica-Bold"  # Türkçe karakterler eksik görünebilir


def _local(d: dt.datetime | None) -> str:
    if not d:
        return "-"
    try:
        tz = ZoneInfo(get_settings().timezone)
    except Exception:  # noqa: BLE001
        tz = dt.timezone.utc
    return d.replace(tzinfo=dt.timezone.utc).astimezone(tz).strftime("%d.%m.%Y %H:%M")


def build_project_report(project: Project, customer: Customer, runs: list[TestRun], bugs: list[Bug], out: Path) -> Path:
    finished = [r for r in runs if r.status in ("passed", "failed", "error")]
    if not finished:
        raise ReportError("Bu proje için tamamlanmış test kaydı yok. Rapor yalnızca gerçek test kayıtlarından üretilir.")
    font, bold = _fonts()
    ss = getSampleStyleSheet()
    st = {
        "h1": ParagraphStyle("h1", parent=ss["Title"], fontName=bold, textColor=NAVY, fontSize=20),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontName=bold, textColor=NAVY, fontSize=13, spaceBefore=10),
        "p": ParagraphStyle("p", parent=ss["BodyText"], fontName=font, fontSize=9.5, leading=13),
        "cell": ParagraphStyle("c", parent=ss["BodyText"], fontName=font, fontSize=8, leading=10),
        "small": ParagraphStyle("s", parent=ss["BodyText"], fontName=font, fontSize=8, leading=10, textColor=colors.grey),
        "warn": ParagraphStyle("w", parent=ss["BodyText"], fontName=bold, fontSize=10, textColor=colors.HexColor("#b00020")),
    }

    def P(t: str, k: str = "p") -> Paragraph:  # noqa: N802
        return Paragraph(escape(str(t)).replace("\n", "<br/>"), st[k])

    hdr = ParagraphStyle("hdr", fontName=bold, fontSize=8, leading=10, textColor=colors.white)

    def tbl(data: list, widths: list) -> Table:
        data = [[Paragraph(escape(str(c)), hdr) for c in data[0]], *data[1:]]
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, -1), font, 8.5), ("FONT", (0, 0), (-1, 0), bold, 8.5),
            ("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c8d0e0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5fb")]),
        ]))
        return t

    sim = [r for r in finished if r.simulated]
    real = [r for r in finished if not r.simulated]
    passed = sum(r.status == "passed" for r in real)
    story: list = [
        P("BY-HKN Virtual Device Lab", "small"),
        Paragraph("Test Sonuç Raporu", st["h1"]),
        P(f"Müşteri: {customer.name}   |   Proje: {project.name}"),
        P(f"Rapor tarihi: {_local(dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))}   |   Kayıt sayısı: {len(finished)}", "small"),
        Spacer(1, 6),
    ]
    if sim:
        story.append(P(f"UYARI: {len(sim)} kayıt SİMÜLASYON modunda üretilmiştir ve gerçek cihaz testi DEĞİLDİR. "
                       "Bu kayıtlar başarı oranına dahil edilmemiştir.", "warn"))
    story += [
        Paragraph("Özet", st["h2"]),
        tbl([["Gerçek cihaz testi", "Başarılı", "Başarısız/Hata", "Çökme tespit edilen", "Açık hata kaydı"],
             [len(real), passed, len(real) - passed, sum(r.crash_detected for r in real),
              sum(b.status == "acik" for b in bugs)]], [36 * mm] * 5),
        Paragraph("Test Çalıştırmaları", st["h2"]),
    ]
    rows = [["#", "Cihaz", "Sürüm", "Ekran", "Sonuç", "Bitiş", "Özet"]]
    for r in finished:
        d = r.device_snapshot or {}
        c = "cell"
        rows.append([str(r.id), P(d.get("name", "-"), c), P("Android " + str(d.get("android_version", "-")).split(".")[0], c),
                     P(f"{d.get('width', '?')}×{d.get('height', '?')}", c),
                     P(STATUS_TR.get(r.status, r.status) + ("\nSİMÜLASYON" if r.simulated else ""), c),
                     P(_local(r.finished_at), c), P(r.summary, c)])
    story.append(tbl(rows, [8 * mm, 28 * mm, 20 * mm, 20 * mm, 24 * mm, 26 * mm, 54 * mm]))

    story.append(Paragraph("Bulunan Hatalar", st["h2"]))
    if bugs:
        brow = [["#", "Önem", "Başlık", "Durum", "Kaynak"]]
        order = {"kritik": 0, "yuksek": 1, "orta": 2, "dusuk": 3}
        for b in sorted(bugs, key=lambda x: order.get(x.severity, 9)):
            brow.append([str(b.id), SEV_TR.get(b.severity, b.severity), P(b.title), b.status, b.source])
        story.append(tbl(brow, [10 * mm, 18 * mm, 105 * mm, 20 * mm, 18 * mm]))
    else:
        story.append(P("Bu projede kayıtlı hata yok."))

    for r in finished:
        story += [PageBreak(), Paragraph(f"Çalıştırma #{r.id} — Adım Ayrıntıları", st["h2"])]
        if r.simulated:
            story.append(P("SİMÜLASYON KAYDI — gerçek cihaz testi değildir.", "warn"))
        srows = [["Adım", "İşlem", "Sonuç", "Süre", "Ayrıntı"]]
        for s in r.step_results or []:
            srows.append([str(s["index"]), s["label"], "✓" if s["ok"] else "✗", f"{s['seconds']} sn", P(s.get("detail", "")[:400])])
        story.append(tbl(srows, [12 * mm, 40 * mm, 14 * mm, 16 * mm, 88 * mm]))
        shots = [a for a in (r.artifacts or []) if a.get("kind") == "screenshot" and Path(a["path"]).exists()][:4]
        if shots:
            story.append(Spacer(1, 6))
            imgs = []
            for a in shots:
                img = Image(a["path"])
                ratio = img.imageHeight / max(img.imageWidth, 1)
                img.drawWidth, img.drawHeight = 38 * mm, 38 * mm * ratio
                imgs.append(img)
            story.append(Table([imgs]))

    def footer(canvas, doc):  # noqa: ANN001
        canvas.saveState()
        canvas.setFillColor(NAVY)
        canvas.rect(0, 0, A4[0], 12 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont(bold, 8)
        canvas.drawString(15 * mm, 4.5 * mm, "BY-HKN Virtual Device Lab")
        canvas.setFont(font, 8)
        canvas.drawRightString(A4[0] - 15 * mm, 4.5 * mm, f"Sayfa {doc.page}")
        canvas.setFillColor(BLUE)
        canvas.rect(0, 12 * mm, A4[0], 0.8 * mm, fill=1, stroke=0)
        canvas.restoreState()

    out.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm,
                            bottomMargin=20 * mm, title=f"BY-HKN Test Raporu - {project.name}", author="BY-HKN")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return out
