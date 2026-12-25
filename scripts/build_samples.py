import argparse
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'docs/commercial/assets'
SAMPLES_DIR = ROOT / 'docs/commercial/samples'
OUT_DIR = ROOT / 'output/pdf/samples'

# PIVO-2027 x SOUD palette (refined for both color print and crisp B&W grayscale contrast)
STOUT = colors.HexColor('#5B3419')
STOUT_DARK = colors.HexColor('#24170E')
GOLD_BADGE = colors.HexColor('#AE7E26')
GOLD_TEXT = colors.HexColor('#845B14')   # Darker gold for high contrast in color & grayscale
GOLD_SOFT = colors.HexColor('#E2C07A')
IVORY = colors.HexColor('#F7EFE2')
IVORY_LINE = colors.HexColor('#D9C5A3')
GRAPHITE = colors.HexColor('#424242')
BODY_WARM = colors.HexColor('#2B221C')
MUTED_WARM = colors.HexColor('#63554B')
SOUD_RED = colors.HexColor('#C8371A')
SOUD_DARK = colors.HexColor('#2F2F2F')

# KADO palette (matching KADO-SOUD.pdf)
KADO_NAVY = colors.HexColor('#142D37')
BRAND_NAVY = colors.HexColor('#132E35')
BRAND_CREAM = colors.HexColor('#F7F5F0')
BRAND_ACCENT = colors.HexColor('#D46238')
BRAND_SUB = colors.HexColor('#4A565C')
KADO_TEAL = colors.HexColor('#116E65')
KADO_INK = colors.HexColor('#203740')
KADO_MUTED = colors.HexColor('#52656A')
KADO_PALE = colors.HexColor('#EBF4F1')
KADO_LINE = colors.HexColor('#CBE0DA')
KADO_CREAM = colors.HexColor('#F5F0E4')
WHITE = colors.white

WIDTH, HEIGHT = A4
MARGIN = 40
AREA = WIDTH - MARGIN * 2


def parse_sample(path: Path):
    sections = {}
    current_h2 = None
    current_h3 = None
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('## '):
            current_h2 = line[3:].strip()
            current_h3 = None
            sections[current_h2] = {'_items': [], '_sub': []}
        elif line.startswith('### ') and current_h2:
            current_h3 = line[4:].strip()
            sections[current_h2]['_sub'].append({'title': current_h3, 'lines': []})
        elif current_h2:
            if current_h3:
                sections[current_h2]['_sub'][-1]['lines'].append(line)
            else:
                sections[current_h2]['_items'].append(line)

    def split_paras(lines):
        return [p.strip() for p in '\n'.join(lines).split('\n\n') if p.strip()]

    parsed = {}
    for k, v in sections.items():
        parsed[k] = {
            'paras': split_paras(v['_items']),
            'sub': [{'title': s['title'], 'paras': split_paras(s['lines'])} for s in v['_sub']],
        }
    meta = {}
    for p in parsed['Метаданные']['paras']:
        if ':' in p:
            mk, mv = p.split(':', 1)
            meta[mk.strip()] = mv.strip()
    parsed['_meta'] = meta
    return parsed


def markup(value: str):
    safe = escape(value).replace('\n', '<br/>')
    safe = re.sub(r'\*\*([^*]+)\*\*', r'<font name="KadoBold">\1</font>', safe)
    safe = re.sub(r'(\d) (\d{3})\b', r'\1&nbsp;\2', safe)
    safe = re.sub(r'(\d) (м²|₽|л\b|%|тыс\.)', r'\1&nbsp;\2', safe)
    safe = re.sub(r'№ (\d)', r'№&nbsp;\1', safe)
    return safe


class SamplePDF:
    def __init__(self, output: Path, data: dict):
        self.c = canvas.Canvas(str(output), pagesize=A4, pageCompression=1, invariant=1)
        self.d = data
        self.meta = data['_meta']
        self.c.setTitle(f"ПИВО-2027 — {self.meta['Компания']}")
        self.c.setAuthor('СОУД / KADO Demo')
        self.c.setSubject(f"Адресное приглашение на Форум ПИВО-2027 ({self.meta['Сценарий']})")
        self.c.setCreator('KADO / ReportLab')

    def _wrap_para(self, value, width, size=10.5, leading=None, bold=False,
                   color=BODY_WARM, align=TA_LEFT):
        style = ParagraphStyle(
            't', fontName='KadoBold' if bold else 'Kado', fontSize=size,
            leading=leading or size * 1.35, textColor=color,
            alignment=align, spaceAfter=0, splitLongWords=False,
        )
        eff_w = width - 14 if (align == TA_LEFT and width > 240) else width
        for _ in range(7):
            para = Paragraph(markup(value), style)
            _, h = para.wrap(eff_w, HEIGHT)
            lines = getattr(para.blPara, 'lines', [])
            overflow_x = any(
                (ln[0] if isinstance(ln, tuple) else getattr(ln, 'extraSpace', 0)) < 2.0
                for ln in lines
            )
            if not overflow_x or eff_w <= width - 24:
                break
            eff_w -= 3.5
        return para, eff_w, h

    def measure_text(self, value, width, size=10.5, leading=None, bold=False,
                     color=BODY_WARM, align=TA_LEFT):
        _, _, h = self._wrap_para(value, width, size, leading, bold, color, align)
        return h

    def text(self, value, x, top, width, size=10.5, leading=None, bold=False,
             color=BODY_WARM, limit=None, align=TA_LEFT):
        para, eff_w, h = self._wrap_para(value, width, size, leading, bold, color, align)
        if limit is not None and top + h > limit:
            raise ValueError(
                f"Overflow in {self.meta['Компания']}: {value[:55]!r} ends at {top + h:.1f}, limit {limit}"
            )
        if align == TA_RIGHT:
            draw_x = x + (width - eff_w) - 5.0
        elif align == TA_CENTER:
            draw_x = x + (width - eff_w) / 2.0
        else:
            draw_x = x
        para.drawOn(self.c, draw_x, HEIGHT - top - h)
        return top + h

    def rect(self, x, top, width, height, fill, stroke=None, stroke_width=0.8, radius=0):
        self.c.setFillColor(fill)
        if stroke is not None:
            self.c.setStrokeColor(stroke)
            self.c.setLineWidth(stroke_width)
            has_stroke = 1
        else:
            self.c.setStrokeColor(fill)
            has_stroke = 0
        if radius:
            self.c.roundRect(x, HEIGHT - top - height, width, height, radius, fill=1, stroke=has_stroke)
        else:
            self.c.rect(x, HEIGHT - top - height, width, height, fill=1, stroke=has_stroke)

    def rule(self, x, top, width, color=IVORY_LINE, lw=0.75):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(lw)
        self.c.line(x, HEIGHT - top, x + width, HEIGHT - top)

    def draw_soud_wordmark(self, right_x, top):
        # Clean vector reproduction of official SOUD organizer mark (readable >=5.3pt for office printers)
        w = 92
        x = right_x - w
        self.text('ВЫСТАВОЧНАЯ КОМПАНИЯ', x, top, w, size=5.3, leading=6.4,
                  bold=True, color=SOUD_RED, align=TA_CENTER)
        self.text('СОУД', x, top + 7.6, w, size=16.5, leading=17.5,
                  bold=True, color=SOUD_DARK, align=TA_CENTER)
        self.text('СОЧИНСКИЕ ВЫСТАВКИ', x, top + 26.2, w, size=5.4, leading=6.4,
                  bold=True, color=SOUD_DARK, align=TA_CENTER)

    def pivo_header(self, page_num: int):
        self.rect(0, 0, WIDTH, 6, STOUT)
        self.rect(0, 6, WIDTH, 2.5, GOLD_BADGE)

        emblem = ASSETS / 'pivo-emblem.png'
        if emblem.exists():
            eh = 41
            ew = eh * (407.0 / 348.0)
            self.c.drawImage(str(emblem), MARGIN, HEIGHT - 21 - eh, width=ew, height=eh,
                             preserveAspectRatio=True, mask='auto')
            tx = MARGIN + ew + 10
        else:
            tx = MARGIN

        self.text('XXXVI МЕЖДУНАРОДНЫЙ ФОРУМ', tx, 23, 215, size=7.6, leading=9.5,
                  bold=True, color=GOLD_TEXT)
        self.text('«ПИВО-2027»', tx, 33, 215, size=17.2, leading=19.2,
                  bold=True, color=STOUT)
        self.text('Гранд Отель «Жемчужина» · Сочи', tx, 54, 215, size=8.0, leading=10,
                  color=MUTED_WARM)

        # Official two-tone date badge (18-20 МАЯ | 2027)
        badge_y = 25
        badge_h = 18
        badge_left = WIDTH - MARGIN - 212
        self.rect(badge_left, badge_y, 70, badge_h, GOLD_BADGE, radius=2)
        self.text('18–20 МАЯ', badge_left, badge_y + 4.3, 70, size=8.0,
                  leading=9.5, bold=True, color=WHITE, align=TA_CENTER)
        self.rect(badge_left + 72, badge_y, 38, badge_h, GRAPHITE, radius=2)
        self.text('2027', badge_left + 72, badge_y + 4.3, 38, size=8.0,
                  leading=9.5, bold=True, color=WHITE, align=TA_CENTER)
        self.text('Сочи · с 1991 года', badge_left, badge_y + 22, 110, size=7.5,
                  leading=9.5, color=MUTED_WARM, align=TA_RIGHT)

        # Divider + official SOUD organizer mark
        self.c.setStrokeColor(IVORY_LINE)
        self.c.setLineWidth(0.75)
        self.c.line(WIDTH - MARGIN - 96, HEIGHT - 23, WIDTH - MARGIN - 96, HEIGHT - 62)
        self.draw_soud_wordmark(WIDTH - MARGIN, 24)

        self.rule(MARGIN, 75, AREA, color=GOLD_SOFT, lw=0.9)

        # Safe bottom margin >= 13mm (footer at y=795, 1 line -> bottom ~804 -> 13.3mm)
        self.rule(MARGIN, 784, AREA, color=IVORY_LINE, lw=0.75)
        self.text('ООО «СОУД» — Сочинские выставки · При поддержке Союза российских пивоваров',
                  MARGIN, 795, 332, size=7.1, color=MUTED_WARM)
        self.text('+7 (862) 262-26-93 · beersochi.ru',
                  MARGIN + 322, 795, 148, size=7.3, color=STOUT, align=TA_RIGHT)
        self.text(f'0{page_num} / 02', WIDTH - MARGIN - 40, 795, 40, size=7.4,
                  bold=True, color=GOLD_TEXT, align=TA_RIGHT)

    def draw_kado_logo(self, x, top, size=38):
        s = size / 60.0
        ox = x
        oy = HEIGHT - top - size

        def pt(ux, uy):
            return ox + ux * s, oy + (60.0 - uy) * s

        self.c.setFillColor(BRAND_NAVY)
        self.c.setStrokeColor(BRAND_NAVY)
        self.c.roundRect(ox, oy, size, size, 11.0 * s, fill=1, stroke=0)

        self.c.setFillColor(BRAND_CREAM)
        self.c.roundRect(ox + 15.0 * s, oy + (60.0 - 13.0 - 34.0) * s,
                         7.0 * s, 34.0 * s, 1.5 * s, fill=1, stroke=0)

        p = self.c.beginPath()
        p.moveTo(*pt(24.5, 30.0))
        p.lineTo(*pt(39.0, 13.5))
        p.lineTo(*pt(47.5, 13.5))
        p.lineTo(*pt(32.2, 30.0))
        p.close()
        self.c.setFillColor(BRAND_CREAM)
        self.c.drawPath(p, fill=1, stroke=0)

        p2 = self.c.beginPath()
        p2.moveTo(*pt(24.5, 30.0))
        p2.lineTo(*pt(33.5, 30.0))
        p2.lineTo(*pt(47.5, 46.5))
        p2.lineTo(*pt(38.5, 46.5))
        p2.close()
        self.c.setFillColor(BRAND_ACCENT)
        self.c.drawPath(p2, fill=1, stroke=0)

        tx = x + size + 11
        t = self.c.beginText(tx, oy + size - 21.5)
        t.setFont('KadoBold', 19.5)
        t.setCharSpace(2.1)
        t.setFillColor(BRAND_NAVY)
        t.textOut('KADO')
        self.c.drawText(t)

        t2 = self.c.beginText(tx + 0.5, oy + 4.0)
        t2.setFont('Kado', 7.8)
        t2.setCharSpace(0.15)
        t2.setFillColor(BRAND_SUB)
        t2.textOut('прикладная ИИ-автоматизация процессов')
        self.c.drawText(t2)

    def kado_header(self):
        self.rect(0, 0, WIDTH, 8, KADO_TEAL)
        self.draw_kado_logo(MARGIN, 23, size=38)
        self.text('ПОДГОТОВКА МЕНЕДЖЕРА К ПЕРЕГОВОРАМ', WIDTH - MARGIN - 256, 28, 256, size=8.3,
                  bold=True, color=KADO_TEAL, align=TA_RIGHT)
        self.text('Внутренняя справка для менеджера СОУД', WIDTH - MARGIN - 256, 44, 256,
                  size=8.0, color=KADO_MUTED, align=TA_RIGHT)
        self.rule(MARGIN, 75, AREA, color=KADO_LINE, lw=0.8)

        self.rule(MARGIN, 784, AREA, color=KADO_LINE, lw=0.75)
        self.text(f"Демо-справка KADO для СОУД · {self.meta['Дата']}", MARGIN, 795, 205,
                  size=7.4, color=KADO_MUTED)
        self.text('Роман Разумный · kwentin3@gmail.com · t.me/kado_agi',
                  MARGIN + 210, 795, 245, size=7.4, color=KADO_MUTED)
        self.text('Справка', WIDTH - MARGIN - 55, 795, 55, size=7.5, bold=True,
                  color=KADO_TEAL, align=TA_RIGHT)

    def page_one(self):
        self.pivo_header(1)

        self.text(f"ПЕРСОНАЛЬНОЕ ПРИГЛАШЕНИЕ · {self.meta['Компания'].upper()}",
                  MARGIN, 92, AREA, size=8.4, bold=True, color=GOLD_TEXT, limit=110)

        h = self.d['Страница 1 · Заголовок']['paras']
        end = self.text(h[0], MARGIN, 111, AREA, size=20.8, leading=25.6,
                        bold=True, color=STOUT_DARK, limit=180)
        end = self.text(h[1], MARGIN, end + 11, AREA, size=10.8, leading=15.0,
                        color=MUTED_WARM, limit=230)

        why_key = [k for k in self.d if k.startswith('Страница 1 · Почему')][0]
        why_title = why_key.split('·', 1)[1].strip().upper()
        self.text(why_title, MARGIN, 246, AREA, size=8.5, bold=True, color=GOLD_TEXT)
        why_paras = self.d[why_key]['paras']
        end = self.text(why_paras[0], MARGIN, 265, AREA, size=10.5, leading=14.6,
                        color=BODY_WARM, limit=340)
        end = self.text(why_paras[1], MARGIN, end + 9, AREA, size=10.5, leading=14.6,
                        color=BODY_WARM, limit=425)

        aud = self.d['Страница 1 · Кто приходит в зал']['paras']
        card_top = 438
        card_h = 224
        self.rect(MARGIN, card_top, AREA, card_h, IVORY, stroke=IVORY_LINE, stroke_width=0.9, radius=8)
        cx = MARGIN + 18
        cw = AREA - 36
        self.text('КТО ПРИХОДИТ В ЗАЛ ФОРУМА', cx, card_top + 14, cw, size=8.3,
                  bold=True, color=GOLD_TEXT)
        end = self.text(aud[0], cx, card_top + 30, cw, size=12.0, leading=16.0,
                        bold=True, color=STOUT, limit=card_top + 68)
        curr = end + 11
        for item in aud[1:4]:
            self.rect(cx, curr + 4.5, 6, 6, GOLD_BADGE, radius=1.5)
            curr = self.text(item, cx + 15, curr, cw - 15, size=10.0, leading=13.9,
                             color=BODY_WARM, limit=card_top + card_h - 10) + 9

        hook = self.d['Страница 1 · Ключевой повод']['paras'][0]
        box_top = 678
        box_h = 92
        self.rect(MARGIN, box_top, AREA, box_h, STOUT, radius=8)
        self.rect(MARGIN, box_top, 6, box_h, GOLD_BADGE)
        self.text('КЛЮЧЕВОЙ ПОВОД НА 2027 ГОД', MARGIN + 20, box_top + 14, AREA - 36,
                  size=8.2, bold=True, color=GOLD_SOFT)
        self.text(hook, MARGIN + 20, box_top + 31, AREA - 36, size=10.5, leading=14.5,
                  color=WHITE, limit=box_top + box_h - 10)

        self.c.showPage()

    def page_two(self):
        self.pivo_header(2)

        h = self.d['Страница 2 · Заголовок']['paras']
        self.text('УСЛОВИЯ И СОСТАВ ПАКЕТОВ', MARGIN, 92, AREA, size=8.4,
                  bold=True, color=GOLD_TEXT)
        end = self.text(h[0], MARGIN, 110, AREA, size=18.8, leading=23.5,
                        bold=True, color=STOUT_DARK, limit=146)
        self.text(h[1], MARGIN, end + 7, AREA, size=10.3, leading=14.2,
                  color=MUTED_WARM, limit=186)

        cards = self.d['Страница 2 · Варианты участия']['sub']
        gap = 14
        cw = (AREA - 2 * gap) / 3
        ctop = 196
        ch = 218
        for i, card in enumerate(cards[:3]):
            x = MARGIN + i * (cw + gap)
            is_primary = (i == 0)
            fill = IVORY if is_primary else WHITE
            border = STOUT if is_primary else IVORY_LINE
            sw = 1.4 if is_primary else 0.85
            self.rect(x, ctop, cw, ch, fill, stroke=border, stroke_width=sw, radius=7)
            if is_primary:
                # Full-width inset top bar preserves rounded card corners and stands out clearly in B&W
                self.rect(x + 12, ctop + 10, cw - 24, 4, STOUT, radius=2)
            else:
                self.rect(x + 12, ctop + 11, 24, 3, GOLD_BADGE, radius=1)
            title_y = ctop + 22
            end = self.text(card['title'], x + 12, title_y, cw - 24, size=10.8, leading=14.0,
                            bold=True, color=STOUT_DARK, limit=ctop + 60)
            self.text(card['paras'][0], x + 12, end + 7, cw - 24, size=9.2, leading=13.0,
                      color=BODY_WARM, limit=ctop + ch - 42)
            self.rule(x + 12, ctop + ch - 37, cw - 24, color=IVORY_LINE, lw=0.7)
            self.text(card['paras'][1], x + 12, ctop + ch - 29, cw - 24, size=13.5, leading=16,
                      bold=True, color=STOUT if is_primary else STOUT_DARK, limit=ctop + ch - 8)

        # Concrete booth value card (replaces generic payback claims)
        val_key = [k for k in self.d if k.startswith('Страница 2 · Зачем')][0]
        val_title = val_key.split('·', 1)[1].strip().upper()
        val = self.d[val_key]['paras']
        rtop = 430
        rh = 182
        self.rect(MARGIN, rtop, AREA, rh, IVORY, stroke=IVORY_LINE, stroke_width=0.9, radius=8)
        rx = MARGIN + 18
        rw = AREA - 36
        self.text(val_title, rx, rtop + 15, rw, size=8.4, bold=True, color=GOLD_TEXT)
        end = self.text(val[0], rx, rtop + 33, rw, size=10.5, leading=14.6,
                        bold=True, color=STOUT_DARK, limit=rtop + 92)
        self.text(val[1], rx, end + 10, rw, size=10.1, leading=14.3,
                  color=BODY_WARM, limit=rtop + rh - 10)

        # Next step block
        ns = self.d['Страница 2 · Следующий шаг']['paras']
        ntop = 628
        nh = 142
        self.rect(MARGIN, ntop, AREA, nh, WHITE, stroke=GOLD_TEXT, stroke_width=0.95, radius=8)
        nx = MARGIN + 18
        nw = AREA - 36
        self.text('СЛЕДУЮЩИЙ ШАГ', nx, ntop + 14, nw, size=8.4, bold=True, color=GOLD_TEXT)
        end = self.text(ns[0], nx, ntop + 30, nw, size=11.6, leading=14.8,
                        bold=True, color=STOUT, limit=ntop + 64)
        end = self.text(ns[1], nx, end + 7, nw, size=9.8, leading=13.5,
                        color=BODY_WARM, limit=ntop + 110)
        self.text(ns[2], nx, end + 9, nw, size=7.9, leading=10.8,
                  bold=True, color=STOUT_DARK, limit=ntop + nh - 7)

        self.c.showPage()

    def page_three_kado(self):
        self.kado_header()

        # Context badge strip with generous padding (zero tight edges on 2-line segments)
        strip_top = 87
        strip_h = 46
        self.rect(MARGIN, strip_top, AREA, strip_h, KADO_PALE, stroke=KADO_LINE, stroke_width=0.8, radius=6)
        self.text(f"КОМПАНИЯ: {self.meta['Компания']}", MARGIN + 12, strip_top + 8, 326,
                  size=8.6, leading=11.0, bold=True, color=KADO_NAVY, limit=strip_top + 22)
        self.text(f"СЕГМЕНТ: {self.meta['Сегмент']}", MARGIN + 12, strip_top + 21, 326,
                  size=7.9, leading=10.4, color=KADO_MUTED, limit=strip_top + strip_h - 4)
        self.rect(WIDTH - MARGIN - 168, strip_top + 12, 158, 22, KADO_TEAL, radius=4)
        self.text(self.meta['Сценарий'].upper(), WIDTH - MARGIN - 168, strip_top + 18.5, 158,
                  size=7.0, leading=9.0, bold=True, color=WHITE, align=TA_CENTER)

        s3_key = [k for k in self.d if k.startswith('Страница 3 ·')][0]
        subs = self.d[s3_key]['sub']

        def extract_bullets(sub_item):
            return [l.lstrip('-• ').strip() for p in sub_item['paras'] for l in p.splitlines() if l.strip()]

        def measure_bullets(bullets, w, size=9.4, leading=13.2, gap=6.0):
            total = 0.0
            for idx, b in enumerate(bullets):
                total += self.measure_text(b, w - 11, size=size, leading=leading, color=KADO_INK)
                if idx < len(bullets) - 1:
                    total += gap
            return total

        def draw_bullets(bullets, x, start_y, w, size=9.4, leading=13.2, gap=6.0, limit=None):
            curr = start_y
            for b in bullets:
                self.rect(x, curr + 4.4, 4.5, 4.5, KADO_TEAL, radius=1)
                curr = self.text(b, x + 11, curr, w - 11, size=size, leading=leading,
                                 color=KADO_INK, limit=limit) + gap
            return curr - gap

        # Block 01: Why selected + what to verify in SOUD (comfortable reading size)
        b1 = extract_bullets(subs[0])
        top1 = 146
        self.text('01', MARGIN, top1, 28, size=14.5, bold=True, color=KADO_TEAL)
        self.text(subs[0]['title'], MARGIN + 30, top1 + 2, AREA - 32, size=11.4, bold=True, color=KADO_NAVY)
        end1 = draw_bullets(b1, MARGIN + 30, top1 + 21, AREA - 32, size=9.3, leading=13.1, gap=5.8, limit=380)

        # Block 02: Dynamic-height pale card ("Кому звонить и почему" — spacious & easy to scan)
        b2 = extract_bullets(subs[1])
        top2 = end1 + 14
        content_h2 = measure_bullets(b2, AREA - 32, size=9.3, leading=13.1, gap=6.2)
        h2 = 35 + content_h2 + 14
        self.rect(MARGIN, top2, AREA, h2, KADO_PALE, stroke=KADO_LINE, stroke_width=0.8, radius=8)
        self.text('02', MARGIN + 14, top2 + 11, 26, size=13.5, bold=True, color=KADO_TEAL)
        self.text(subs[1]['title'], MARGIN + 42, top2 + 13, AREA - 56, size=11.0, bold=True, color=KADO_NAVY)
        draw_bullets(b2, MARGIN + 16, top2 + 34, AREA - 32, size=9.3, leading=13.1, gap=6.2,
                     limit=top2 + h2 - 6)

        # Block 03: Dynamic-height cream card (manager call script — crisp balanced padding)
        b3 = extract_bullets(subs[2])
        top3 = top2 + h2 + 14
        content_h3 = measure_bullets(b3, AREA - 32, size=9.3, leading=13.1, gap=6.2)
        h3 = 35 + content_h3 + 14
        if top3 + h3 > 774:
            raise ValueError(f"Page 3 overflow in {self.meta['Компания']}: ends at {top3 + h3:.1f}, limit 774")
        self.rect(MARGIN, top3, AREA, h3, KADO_CREAM, stroke=KADO_LINE, stroke_width=0.7, radius=8)
        self.text('03', MARGIN + 14, top3 + 11, 26, size=13.5, bold=True, color=BRAND_ACCENT)
        self.text(subs[2]['title'], MARGIN + 42, top3 + 13, AREA - 56, size=11.0, bold=True, color=KADO_NAVY)
        draw_bullets(b3, MARGIN + 16, top3 + 34, AREA - 32, size=9.3, leading=13.1, gap=6.2,
                     limit=top3 + h3 - 6)

        self.c.showPage()

    def build(self):
        self.page_one()
        self.page_two()
        self.page_three_kado()
        self.c.save()


def resolve_font_dir(font_dir: Path):
    if (font_dir / 'DejaVuSans.ttf').exists():
        return font_dir
    try:
        import matplotlib
        candidate = Path(matplotlib.get_data_path()) / 'fonts' / 'ttf'
        if (candidate / 'DejaVuSans.ttf').exists():
            return candidate
    except ImportError:
        pass
    raise FileNotFoundError(f'DejaVuSans.ttf not found in {font_dir}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--font-dir', type=Path, default=Path('/usr/share/fonts/truetype/dejavu'))
    args = parser.parse_args()
    font_dir = resolve_font_dir(args.font_dir)
    pdfmetrics.registerFont(TTFont('Kado', str(font_dir / 'DejaVuSans.ttf')))
    pdfmetrics.registerFont(TTFont('KadoBold', str(font_dir / 'DejaVuSans-Bold.ttf')))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mapping = [
        ('01-meridian-marking.md', 'PIVO-2027-Meridian.pdf'),
        ('02-pet-expert-return.md', 'PIVO-2027-PET-Expert.pdf'),
        ('03-yablochny-spas-cider.md', 'PIVO-2027-Yablochny-Spas.pdf'),
    ]
    for src_name, dst_name in mapping:
        data = parse_sample(SAMPLES_DIR / src_name)
        out_path = OUT_DIR / dst_name
        SamplePDF(out_path, data).build()
        print(f'OK -> {out_path}')


if __name__ == '__main__':
    main()
