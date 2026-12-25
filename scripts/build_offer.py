import argparse
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


ROOT = Path(__file__).resolve().parents[1]
NAVY = colors.HexColor('#142D37')
BRAND_NAVY = colors.HexColor('#132E35')
BRAND_CREAM = colors.HexColor('#F7F5F0')
BRAND_ACCENT = colors.HexColor('#D46238')
BRAND_SUB = colors.HexColor('#4A565C')
TEAL = colors.HexColor('#147C72')
INK = colors.HexColor('#243D46')
MUTED = colors.HexColor('#5D7075')
PALE = colors.HexColor('#EDF5F2')
LINE = colors.HexColor('#D6E3DE')
CREAM = colors.HexColor('#F5F1E8')
WHITE = colors.white
WIDTH, HEIGHT = A4
MARGIN = 42
AREA = WIDTH - MARGIN * 2


def read_sections(path):
    sections = {}
    current = None
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith(('## ', '### ')):
            current = line.lstrip('# ').strip()
            if current in sections:
                raise ValueError(f'Duplicate section: {current}')
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return {
        key: [part.strip() for part in '\n'.join(lines).split('\n\n') if part.strip()]
        for key, lines in sections.items()
    }


def markup(value):
    safe = escape(value).replace('\n', '<br/>')
    return re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',
                  r'<link href="\2" color="#147C72"><u>\1</u></link>', safe)


class Offer:
    def __init__(self, output, sections):
        self.c = canvas.Canvas(str(output), pagesize=A4, pageCompression=1, invariant=1)
        self.s = sections
        self.c.setTitle('СОУД × KADO: новые участники и повторные продажи')
        self.c.setAuthor('KADO')
        self.c.setSubject(f"Предложение к обсуждению, {sections['Статус'][0]}")
        self.c.setCreator('KADO / ReportLab')

    def text(self, value, x, top, width, size=11, leading=None, bold=False,
             color=INK, limit=None, align=TA_LEFT):
        style = ParagraphStyle(
            'text', fontName='KadoBold' if bold else 'Kado', fontSize=size,
            leading=leading or size * 1.36, textColor=color,
            alignment=align, spaceAfter=0, splitLongWords=False,
        )
        para = Paragraph(markup(value), style)
        _, height = para.wrap(width, HEIGHT)
        if limit is not None and top + height > limit:
            raise ValueError(f'Overflow: {value[:60]} ends at {top + height:.1f}, limit {limit}')
        para.drawOn(self.c, x, HEIGHT - top - height)
        return top + height

    def rect(self, x, top, width, height, fill, radius=0):
        self.c.setFillColor(fill)
        self.c.setStrokeColor(fill)
        if radius:
            self.c.roundRect(x, HEIGHT - top - height, width, height, radius, fill=1, stroke=0)
        else:
            self.c.rect(x, HEIGHT - top - height, width, height, fill=1, stroke=0)

    def rule(self, x, top, width, color=LINE):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(0.7)
        self.c.line(x, HEIGHT - top, x + width, HEIGHT - top)

    def draw_kado_logo(self, x, top, size=40):
        # Exact vector geometry from docs/commercial/assets/kado-logo.svg (60x60 mark)
        s = size / 60.0
        ox = x
        oy = HEIGHT - top - size  # bottom-left of mark in PDF coords

        def pt(ux, uy):
            return ox + ux * s, oy + (60.0 - uy) * s

        # Rounded dark square container
        self.c.setFillColor(BRAND_NAVY)
        self.c.setStrokeColor(BRAND_NAVY)
        self.c.roundRect(ox, oy, size, size, 11.0 * s, fill=1, stroke=0)

        # Anchor vertical stem: x=15, y=13, w=7, h=34, rx=1.5
        self.c.setFillColor(BRAND_CREAM)
        self.c.roundRect(ox + 15.0 * s, oy + (60.0 - 13.0 - 34.0) * s,
                         7.0 * s, 34.0 * s, 1.5 * s, fill=1, stroke=0)

        # Upper return bar: M24.5 30 L39 13.5 H47.5 L32.2 30 Z
        p = self.c.beginPath()
        p.moveTo(*pt(24.5, 30.0))
        p.lineTo(*pt(39.0, 13.5))
        p.lineTo(*pt(47.5, 13.5))
        p.lineTo(*pt(32.2, 30.0))
        p.close()
        self.c.setFillColor(BRAND_CREAM)
        self.c.drawPath(p, fill=1, stroke=0)

        # Lower active working stroke: M24.5 30 H33.5 L47.5 46.5 H38.5 Z
        p2 = self.c.beginPath()
        p2.moveTo(*pt(24.5, 30.0))
        p2.lineTo(*pt(33.5, 30.0))
        p2.lineTo(*pt(47.5, 46.5))
        p2.lineTo(*pt(38.5, 46.5))
        p2.close()
        self.c.setFillColor(BRAND_ACCENT)
        self.c.drawPath(p2, fill=1, stroke=0)

        # Wordmark + tagline matching kado-logo.svg proportions
        tx = x + size + 11.5
        t = self.c.beginText(tx, oy + size - 23.0)
        t.setFont('KadoBold', 20.5)
        t.setCharSpace(2.2)
        t.setFillColor(BRAND_NAVY)
        t.textOut('KADO')
        self.c.drawText(t)

        t2 = self.c.beginText(tx + 0.5, oy + 4.2)
        t2.setFont('Kado', 8.1)
        t2.setCharSpace(0.15)
        t2.setFillColor(BRAND_SUB)
        t2.textOut('прикладная ИИ-автоматизация процессов')
        self.c.drawText(t2)

    def header(self, page):
        self.rect(0, 0, WIDTH, 8, TEAL)
        self.draw_kado_logo(MARGIN, 25, size=40)
        self.text('ДЛЯ СОУД', WIDTH - MARGIN - 150, 31, 150, size=10,
                  bold=True, color=TEAL, align=TA_RIGHT)
        self.text('Предложение к обсуждению', WIDTH - MARGIN - 150, 47, 150,
                  size=8.2, color=MUTED, align=TA_RIGHT)
        self.rule(MARGIN, 81, AREA)
        self.rule(MARGIN, 795, AREA)
        self.text(self.s['Статус'][0], MARGIN, 808, 84, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][0], 134, 808, 143, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][1], 284, 808, 132, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][2], 421, 808, 84, size=7.7, color=MUTED)
        self.text(f'{page:02d} / 03', 510, 808, 43, size=7.7, color=MUTED, align=TA_RIGHT)

    def page_one(self):
        self.header(1)
        self.text(self.s['Предложение'][0], MARGIN, 106, AREA, size=32,
                  leading=37, bold=True, color=NAVY, limit=184)
        self.text(self.s['Предложение'][1], MARGIN, 204, AREA,
                  size=13, leading=18, limit=264)

        self.text('ЧТО УЗНАЛИ О СОУД', MARGIN, 282, AREA,
                  size=9, bold=True, color=TEAL)
        end = self.text(self.s['Что узнали о СОУД'][0], MARGIN, 304, AREA,
                        size=10.6, leading=14.6, limit=368)
        end = self.text(self.s['Что узнали о СОУД'][1], MARGIN, end + 10, AREA,
                        size=10.6, leading=14.6, limit=438)
        self.text(self.s['Что узнали о СОУД'][2], MARGIN, end + 8, AREA,
                  size=8.5, leading=12, limit=458)

        self.text('ТРИ ЗАДАЧИ БИЗНЕСА', MARGIN, 474, AREA,
                  size=9, bold=True, color=TEAL)
        gap = 19
        width = (AREA - 2 * gap) / 3
        titles = ['Точечный поиск экспонентов', 'Возврат прежних участников',
                  'Прозрачная экономика продаж']
        for i, title in enumerate(titles):
            x = MARGIN + i * (width + gap)
            self.rect(x, 498, 27, 3, TEAL)
            end = self.text(title, x, 514, width, size=11.2, leading=14.6,
                            bold=True, color=NAVY, limit=560)
            self.text(self.s[title][0], x, end + 9, width,
                      size=10.0, leading=13.8, limit=690)

        self.rect(MARGIN, 700, AREA, 84, CREAM, radius=8)
        self.text('ПРИМЕР УЖЕ У ВАС В РУКАХ', MARGIN + 16, 712, AREA - 32,
                  size=8.3, bold=True, color=TEAL, limit=726)
        self.text(self.s['Пример уже у вас в руках'][0], MARGIN + 16, 728, AREA - 32,
                  size=10.3, leading=14.2, color=NAVY, limit=780)
        self.c.showPage()

    def page_two(self):
        self.header(2)
        self.text(self.s['Что нашли в исследовании'][0], MARGIN, 106, AREA,
                  size=31, leading=36, bold=True, color=NAVY, limit=181)
        self.text(self.s['Что нашли в исследовании'][1], MARGIN, 200, AREA,
                  size=12.5, leading=17.5, limit=238)

        gap = 24
        width = (AREA - gap) / 2
        for i, title in enumerate(['Informa: повод для каждого обращения',
                                    'AAPEX: приглашать тех, кого ищут посетители']):
            x = MARGIN + i * (width + gap)
            self.rect(x, 259, 27, 3, TEAL)
            end = self.text(title, x, 279, width, size=12.8, leading=16.8,
                            bold=True, color=NAVY, limit=333)
            end = self.text(self.s[title][0], x, end + 12, width,
                            size=10.4, leading=14.2, limit=459)
            end = self.text(self.s[title][1], x, end + 11, width,
                            size=10.4, leading=14.2, color=TEAL, limit=533)
            self.text(self.s[title][2], x, end + 9, width,
                      size=8.5, leading=11.5, limit=561)

        self.rect(MARGIN, 588, AREA, 196, PALE, radius=9)
        x = MARGIN + 17
        width = AREA - 34
        self.text('КАК РАБОТАЕТ СИСТЕМА · ПРИМЕР ДЛЯ «ПИВО-2027»', x, 606, width, size=8.3,
                  bold=True, color=TEAL)
        end = self.text(self.s['Пример работы'][0], x, 626, width,
                        size=13.5, leading=17.5, bold=True, color=NAVY, limit=654)
        end = self.text(self.s['Пример работы'][1], x, end + 11, width,
                        size=10.3, leading=14.2, limit=712)
        self.text(self.s['Пример работы'][2], x, end + 10, width,
                  size=10.3, leading=14.2, limit=778)
        self.c.showPage()

    def page_three(self):
        self.header(3)
        self.text(self.s['Наша работа'][0], MARGIN, 106, AREA, size=32,
                  leading=37, bold=True, color=NAVY, limit=183)
        self.text(self.s['Наша работа'][1], MARGIN, 204, AREA,
                  size=12.5, leading=17.5, limit=260)

        titles = ['Живые примеры под вашу выставку',
                  'Безопасный старт без доступа к базам',
                  'Знания и база остаются внутри СОУД']
        top = 282
        for i, title in enumerate(titles):
            self.text(f'0{i + 1}', MARGIN, top, 37, size=17, bold=True, color=TEAL)
            end = self.text(title, MARGIN + 49, top + 1, AREA - 49,
                            size=11.8, leading=15.5, bold=True, color=NAVY)
            end = self.text(self.s[title][0], MARGIN + 49, end + 6, AREA - 49,
                            size=10.4, leading=14.2, limit=546)
            top = end + 21

        self.rect(MARGIN, 554, AREA, 94, PALE, radius=8)
        self.text('КАК ПРОВЕРИМ ПОЛЬЗУ', MARGIN + 15, 568, AREA - 30,
                  size=8.4, bold=True, color=TEAL)
        self.text(self.s['Как проверим пользу'][0], MARGIN + 15,
                  588, AREA - 30, size=10.1, leading=13.8, limit=644)

        self.text(self.s['С чего начнём'][0], MARGIN, 662, AREA,
                  size=10.2, leading=14.0, limit=714)
        self.text(self.s['С чего начнём'][1], MARGIN, 720, AREA,
                  size=9.1, leading=12.2, color=MUTED, limit=736)
        self.text(self.s['Приглашение к разговору'][0], MARGIN, 748, AREA,
                  size=11.4, leading=15.5, bold=True, color=TEAL, limit=768)
        self.text(self.s['Приглашение к разговору'][1], MARGIN, 770, AREA,
                  size=8.9, leading=11.8, color=MUTED, limit=788)
        self.c.showPage()

    def save(self):
        self.c.save()


def resolve_font_dir(font_dir):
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
    parser.add_argument('--font-dir', type=Path,
                        default=Path('/usr/share/fonts/truetype/dejavu'))
    parser.add_argument('--output', type=Path, default=ROOT / 'output/pdf/KADO-SOUD.pdf')
    args = parser.parse_args()
    font_dir = resolve_font_dir(args.font_dir)
    pdfmetrics.registerFont(TTFont('Kado', str(font_dir / 'DejaVuSans.ttf')))
    pdfmetrics.registerFont(TTFont('KadoBold', str(font_dir / 'DejaVuSans-Bold.ttf')))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    offer = Offer(args.output, read_sections(ROOT / 'docs/commercial/offer-draft.md'))
    offer.page_one()
    offer.page_two()
    offer.page_three()
    offer.save()
    print(args.output)


if __name__ == '__main__':
    main()
