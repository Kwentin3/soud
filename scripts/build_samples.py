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

# PIVO-2027 x SOUD palette (sampled from official 2026 post-release & 2027 press-release)
STOUT = colors.HexColor('#5B3419')
STOUT_DARK = colors.HexColor('#2D1E14')
GOLD = colors.HexColor('#B3842B')
GOLD_SOFT = colors.HexColor('#D8B56C')
IVORY = colors.HexColor('#FBF6EE')
IVORY_LINE = colors.HexColor('#E6D6BC')
GRAPHITE = colors.HexColor('#4A4A4A')
BODY_WARM = colors.HexColor('#352B24')
MUTED_WARM = colors.HexColor('#75665B')
SOUD_RED = colors.HexColor('#D94321')
SOUD_DARK = colors.HexColor('#383838')

# KADO palette (matching KADO-SOUD.pdf)
KADO_NAVY = colors.HexColor('#142D37')
BRAND_NAVY = colors.HexColor('#132E35')
BRAND_CREAM = colors.HexColor('#F7F5F0')
BRAND_ACCENT = colors.HexColor('#D46238')
BRAND_SUB = colors.HexColor('#4A565C')
KADO_TEAL = colors.HexColor('#147C72')
KADO_INK = colors.HexColor('#243D46')
KADO_MUTED = colors.HexColor('#5D7075')
KADO_PALE = colors.HexColor('#EDF5F2')
KADO_LINE = colors.HexColor('#D6E3DE')
KADO_CREAM = colors.HexColor('#F5F1E8')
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
    # Keep numbers and units together on the same line (non-breaking space)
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

    def text(self, value, x, top, width, size=10.5, leading=None, bold=False,
             color=BODY_WARM, limit=None, align=TA_LEFT):
        style = ParagraphStyle(
            't', fontName='KadoBold' if bold else 'Kado', fontSize=size,
            leading=leading or size * 1.35, textColor=color,
            alignment=align, spaceAfter=0, splitLongWords=False,
        )
        para = Paragraph(markup(value), style)
        _, h = para.wrap(width, HEIGHT)
        if limit is not None and top + h > limit:
            raise ValueError(
                f"Overflow in {self.meta['Компания']}: {value[:55]!r} ends at {top + h:.1f}, limit {limit}"
            )
        para.drawOn(self.c, x, HEIGHT - top - h)
        return top + h

    def rect(self, x, top, width, height, fill, stroke=None, stroke_width=0.7, radius=0):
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

    def rule(self, x, top, width, color=IVORY_LINE, lw=0.7):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(lw)
        self.c.line(x, HEIGHT - top, x + width, HEIGHT - top)

    def draw_soud_wordmark(self, right_x, top):
        # Clean vector reproduction of official SOUD organizer mark
        w = 82
        x = right_x - w
        self.text('ВЫСТАВОЧНАЯ КОМПАНИЯ', x, top, w, size=4.6, leading=5.6,
                  bold=True, color=SOUD_RED, align=TA_CENTER)
        self.text('СОУД', x, top + 7.2, w, size=16.5, leading=17.5,
                  bold=True, color=SOUD_DARK, align=TA_CENTER)
        self.text('СОЧИНСКИЕ ВЫСТАВКИ', x, top + 25.5, w, size=4.8, leading=5.8,
                  bold=True, color=SOUD_DARK, align=TA_CENTER)

    def pivo_header(self, page_num: int):
        # Double stout + gold top bar matching official PIVO style
        self.rect(0, 0, WIDTH, 6, STOUT)
        self.rect(0, 6, WIDTH, 2.5, GOLD)

        # Official PIVO emblem PNG (407x348 -> aspect 1.17)
        emblem = ASSETS / 'pivo-emblem.png'
        if emblem.exists():
            eh = 42
            ew = eh * (407.0 / 348.0)
            self.c.drawImage(str(emblem), MARGIN, HEIGHT - 22 - eh, width=ew, height=eh,
                             preserveAspectRatio=True, mask='auto')
            tx = MARGIN + ew + 10
        else:
            tx = MARGIN

        self.text('XXXVI МЕЖДУНАРОДНЫЙ ФОРУМ', tx, 24, 230, size=7.6, leading=9.5,
                  bold=True, color=GOLD)
        self.text('«ПИВО-2027»', tx, 34, 230, size=17.5, leading=19.5,
                  bold=True, color=STOUT)
        self.text('Гранд Отель «Жемчужина» · Сочи', tx, 55, 230, size=8.0, leading=10,
                  color=MUTED_WARM)

        # Official two-tone date badge (18-20 МАЯ | 2027) matching press_reliz_2027.pdf
        badge_y = 26
        badge_h = 18
        self.rect(WIDTH - MARGIN - 202, badge_y, 70, badge_h, GOLD, radius=2)
        self.text('18–20 МАЯ', WIDTH - MARGIN - 202, badge_y + 4.3, 70, size=8.0,
                  leading=9.5, bold=True, color=WHITE, align=TA_CENTER)
        self.rect(WIDTH - MARGIN - 130, badge_y, 38, badge_h, GRAPHITE, radius=2)
        self.text('2027', WIDTH - MARGIN - 130, badge_y + 4.3, 38, size=8.0,
                  leading=9.5, bold=True, color=WHITE, align=TA_CENTER)
        self.text('Сочи · с 1991 года', WIDTH - MARGIN - 202, badge_y + 22, 110, size=7.5,
                  leading=9.5, color=MUTED_WARM, align=TA_RIGHT)

        # Official SOUD organizer mark on the far right
        self.c.setStrokeColor(IVORY_LINE)
        self.c.setLineWidth(0.7)
        self.c.line(WIDTH - MARGIN - 86, HEIGHT - 24, WIDTH - MARGIN - 86, HEIGHT - 62)
        self.draw_soud_wordmark(WIDTH - MARGIN, 26)

        self.rule(MARGIN, 76, AREA, color=GOLD_SOFT, lw=0.9)

        # Clean client-facing footer (no KADO mention on pages 1-2!)
        self.rule(MARGIN, 796, AREA, color=IVORY_LINE, lw=0.7)
        self.text('ООО «СОУД» — Сочинские выставки · При поддержке Союза российских пивоваров',
                  MARGIN, 807, 326, size=7.3, color=MUTED_WARM)
        self.text('+7 (862) 262-26-93 · beersochi.ru',
                  MARGIN + 330, 807, 150, size=7.4, color=STOUT, align=TA_RIGHT)
        self.text(f'0{page_num} / 02', WIDTH - MARGIN - 30, 807, 30, size=7.5,
                  bold=True, color=GOLD, align=TA_RIGHT)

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
        self.draw_kado_logo(MARGIN, 24, size=38)
        self.text('ПОД КАПОТОМ СИСТЕМЫ', WIDTH - MARGIN - 180, 29, 180, size=9.2,
                  bold=True, color=KADO_TEAL, align=TA_RIGHT)
        self.text('Внутреннее досье для менеджера СОУД', WIDTH - MARGIN - 180, 44, 180,
                  size=8.0, color=KADO_MUTED, align=TA_RIGHT)
        self.rule(MARGIN, 76, AREA, color=KADO_LINE, lw=0.8)

        self.rule(MARGIN, 796, AREA, color=KADO_LINE, lw=0.7)
        self.text(f"Демо-досье KADO для СОУД · {self.meta['Дата']}", MARGIN, 807, 195,
                  size=7.5, color=KADO_MUTED)
        self.text('Роман Разумный · kwentin3@gmail.com · t.me/kado_agi',
                  MARGIN + 200, 807, 250, size=7.5, color=KADO_MUTED)
        self.text('Досье', WIDTH - MARGIN - 55, 807, 55, size=7.5, bold=True,
                  color=KADO_TEAL, align=TA_RIGHT)

    def page_one(self):
        self.pivo_header(1)

        # Eyebrow personalized to target company
        self.text(f"ПЕРСОНАЛЬНОЕ ПРИГЛАШЕНИЕ · {self.meta['Компания'].upper()}",
                  MARGIN, 94, AREA, size=8.4, bold=True, color=GOLD, limit=112)

        # Main headline + lead
        h = self.d['Страница 1 · Заголовок']['paras']
        end = self.text(h[0], MARGIN, 114, AREA, size=23.5, leading=28.5,
                        bold=True, color=STOUT_DARK, limit=185)
        end = self.text(h[1], MARGIN, end + 12, AREA, size=11.0, leading=15.5,
                        color=MUTED_WARM, limit=238)

        # Personalized business rationale section
        why_key = [k for k in self.d if k.startswith('Страница 1 · Почему')][0]
        why_title = why_key.split('·', 1)[1].strip().upper()
        self.text(why_title, MARGIN, 254, AREA, size=8.5, bold=True, color=GOLD)
        why_paras = self.d[why_key]['paras']
        end = self.text(why_paras[0], MARGIN, 273, AREA, size=10.6, leading=14.8,
                        color=BODY_WARM, limit=345)
        end = self.text(why_paras[1], MARGIN, end + 10, AREA, size=10.6, leading=14.8,
                        color=BODY_WARM, limit=432)

        # Audience card (warm ivory)
        aud = self.d['Страница 1 · Кто приходит в зал']['paras']
        card_top = 446
        card_h = 224
        self.rect(MARGIN, card_top, AREA, card_h, IVORY, stroke=IVORY_LINE, stroke_width=0.8, radius=8)
        cx = MARGIN + 18
        cw = AREA - 36
        self.text('КТО ПРИХОДИТ В ЗАЛ ФОРУМА', cx, card_top + 15, cw, size=8.3,
                  bold=True, color=GOLD)
        end = self.text(aud[0], cx, card_top + 31, cw, size=12.4, leading=16.5,
                        bold=True, color=STOUT, limit=card_top + 68)
        curr = end + 12
        for item in aud[1:4]:
            self.rect(cx, curr + 5, 6, 6, GOLD, radius=1.5)
            curr = self.text(item, cx + 15, curr, cw - 15, size=10.1, leading=14.0,
                             color=BODY_WARM, limit=card_top + card_h - 10) + 10

        # Bottom stout-brown highlight strip (Key Hook)
        hook = self.d['Страница 1 · Ключевой повод']['paras'][0]
        box_top = 688
        box_h = 92
        self.rect(MARGIN, box_top, AREA, box_h, STOUT, radius=8)
        self.rect(MARGIN, box_top, 6, box_h, GOLD)
        self.text('КЛЮЧЕВОЙ ПОВОД НА 2027 ГОД', MARGIN + 20, box_top + 14, AREA - 36,
                  size=8.2, bold=True, color=GOLD_SOFT)
        self.text(hook, MARGIN + 20, box_top + 31, AREA - 36, size=10.6, leading=14.6,
                  color=WHITE, limit=box_top + box_h - 10)

        self.c.showPage()

    def page_two(self):
        self.pivo_header(2)

        h = self.d['Страница 2 · Заголовок']['paras']
        self.text('ЭКОНОМИКА И УСЛОВИЯ УЧАСТИЯ', MARGIN, 94, AREA, size=8.4,
                  bold=True, color=GOLD)
        end = self.text(h[0], MARGIN, 113, AREA, size=18.5, leading=23.0,
                        bold=True, color=STOUT_DARK, limit=162)
        self.text(h[1], MARGIN, end + 8, AREA, size=10.4, leading=14.4,
                  color=MUTED_WARM, limit=198)

        # 3 Tariff cards
        cards = self.d['Страница 2 · Варианты участия']['sub']
        gap = 14
        cw = (AREA - 2 * gap) / 3
        ctop = 206
        ch = 214
        for i, card in enumerate(cards[:3]):
            x = MARGIN + i * (cw + gap)
            is_primary = (i == 0)
            fill = IVORY if is_primary else WHITE
            border = GOLD if is_primary else IVORY_LINE
            self.rect(x, ctop, cw, ch, fill, stroke=border, stroke_width=1.0 if is_primary else 0.8, radius=7)
            self.rect(x + 12, ctop + 12, 26, 3, GOLD if is_primary else STOUT)
            end = self.text(card['title'], x + 12, ctop + 24, cw - 24, size=11.0, leading=14.5,
                            bold=True, color=STOUT_DARK, limit=ctop + 66)
            self.text(card['paras'][0], x + 12, end + 8, cw - 24, size=9.4, leading=13.2,
                      color=BODY_WARM, limit=ctop + ch - 44)
            # Price footer inside card
            self.rule(x + 12, ctop + ch - 38, cw - 24, color=IVORY_LINE, lw=0.6)
            self.text(card['paras'][1], x + 12, ctop + ch - 30, cw - 24, size=13.5, leading=16,
                      bold=True, color=STOUT if is_primary else STOUT_DARK, limit=ctop + ch - 8)

        # ROI / Payback logic card
        roi = self.d['Страница 2 · Логика окупаемости']['paras']
        rtop = 438
        rh = 186
        self.rect(MARGIN, rtop, AREA, rh, IVORY, stroke=IVORY_LINE, stroke_width=0.8, radius=8)
        rx = MARGIN + 18
        rw = AREA - 36
        self.text('КАК СКЛАДЫВАЕТСЯ ОКУПАЕМОСТЬ', rx, rtop + 16, rw, size=8.4,
                  bold=True, color=GOLD)
        end = self.text(roi[0], rx, rtop + 35, rw, size=10.5, leading=14.6,
                        bold=True, color=STOUT_DARK, limit=rtop + 102)
        self.text(roi[1], rx, end + 10, rw, size=10.1, leading=14.4,
                  color=BODY_WARM, limit=rtop + rh - 10)

        # Next step block
        ns = self.d['Страница 2 · Следующий шаг']['paras']
        ntop = 638
        nh = 144
        self.rect(MARGIN, ntop, AREA, nh, WHITE, stroke=GOLD_SOFT, stroke_width=0.9, radius=8)
        nx = MARGIN + 18
        nw = AREA - 36
        self.text('СЛЕДУЮЩИЙ ШАГ', nx, ntop + 14, nw, size=8.4, bold=True, color=GOLD)
        end = self.text(ns[0], nx, ntop + 30, nw, size=11.8, leading=15.0,
                        bold=True, color=STOUT, limit=ntop + 66)
        end = self.text(ns[1], nx, end + 6, nw, size=9.8, leading=13.4,
                        color=BODY_WARM, limit=ntop + 114)
        self.text(ns[2], nx, end + 9, nw, size=7.8, leading=10.6,
                  bold=True, color=STOUT_DARK, limit=ntop + nh - 6)

        self.c.showPage()

    def page_three_kado(self):
        self.kado_header()

        # Context badge strip
        self.rect(MARGIN, 88, AREA, 42, KADO_PALE, stroke=KADO_LINE, stroke_width=0.7, radius=6)
        self.text(f"КОМПАНИЯ: {self.meta['Компания']}", MARGIN + 12, 94, 330,
                  size=8.5, leading=11.0, bold=True, color=KADO_NAVY, limit=110)
        self.text(f"СЕГМЕНТ: {self.meta['Сегмент']}", MARGIN + 12, 108, 330,
                  size=7.8, leading=10.2, color=KADO_MUTED, limit=129)
        self.rect(WIDTH - MARGIN - 166, 98, 156, 22, KADO_TEAL, radius=4)
        self.text(self.meta['Сценарий'].upper(), WIDTH - MARGIN - 166, 105, 156,
                  size=7.0, leading=9.0, bold=True, color=WHITE, align=TA_CENTER)

        subs = self.d['Страница 3 · KADO Под капотом']['sub']

        def draw_bullets(bullets, x, start_y, w, size=9.2, leading=12.8, gap=5, limit=None):
            curr = start_y
            for raw in bullets:
                clean = raw.lstrip('-• ').strip()
                self.rect(x, curr + 4.5, 4.5, 4.5, KADO_TEAL, radius=1)
                curr = self.text(clean, x + 11, curr, w - 11, size=size, leading=leading,
                                 color=KADO_INK, limit=limit) + gap
            return curr

        # Block 01: Why system selected this company
        b1_lines = [l for p in subs[0]['paras'] for l in p.splitlines() if l.strip()]
        self.text('01', MARGIN, 142, 28, size=14, bold=True, color=KADO_TEAL)
        self.text(subs[0]['title'], MARGIN + 30, 144, AREA - 30, size=11.2, bold=True, color=KADO_NAVY)
        end = draw_bullets(b1_lines, MARGIN + 30, 163, AREA - 30, size=9.1, leading=12.6, gap=5, limit=308)

        # Block 02: Verified OSINT facts & touchpoints (pale card)
        b2_lines = [l for p in subs[1]['paras'] for l in p.splitlines() if l.strip()]
        top2 = max(end + 10, 306)
        h2 = 224
        self.rect(MARGIN, top2, AREA, h2, KADO_PALE, stroke=KADO_LINE, stroke_width=0.7, radius=8)
        self.text('02', MARGIN + 14, top2 + 12, 26, size=13.5, bold=True, color=KADO_TEAL)
        self.text(subs[1]['title'], MARGIN + 42, top2 + 14, AREA - 56, size=10.8, bold=True, color=KADO_NAVY)
        draw_bullets(b2_lines, MARGIN + 16, top2 + 35, AREA - 32, size=8.9, leading=12.4, gap=5.5,
                     limit=top2 + h2 - 8)

        # Block 03: Manager call script & objection handler (cream card)
        b3_lines = [l for p in subs[2]['paras'] for l in p.splitlines() if l.strip()]
        top3 = top2 + h2 + 12
        h3 = 784 - top3
        self.rect(MARGIN, top3, AREA, h3, KADO_CREAM, radius=8)
        self.text('03', MARGIN + 14, top3 + 12, 26, size=13.5, bold=True, color=BRAND_ACCENT)
        self.text(subs[2]['title'], MARGIN + 42, top3 + 14, AREA - 56, size=10.8, bold=True, color=KADO_NAVY)
        draw_bullets(b3_lines, MARGIN + 16, top3 + 35, AREA - 32, size=8.9, leading=12.4, gap=5.5,
                     limit=top3 + h3 - 8)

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
