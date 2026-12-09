import argparse
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


ROOT = Path(__file__).resolve().parents[1]
NAVY = colors.HexColor('#142D37')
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
        self.c.setTitle('KADO для СОУД: помощь в привлечении участников выставок')
        self.c.setAuthor('KADO')
        self.c.setSubject('Предложение для обсуждения, 9 декабря 2026 года')
        self.c.setCreator('KADO / ReportLab')

    def text(self, value, x, top, width, size=11, leading=None, bold=False,
             color=INK, limit=None):
        style = ParagraphStyle(
            'text', fontName='KadoBold' if bold else 'Kado', fontSize=size,
            leading=leading or size * 1.36, textColor=color,
            alignment=TA_LEFT, spaceAfter=0, splitLongWords=False,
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

    def header(self, page):
        self.rect(0, 0, WIDTH, 8, TEAL)
        self.text('KADO', MARGIN, 32, 130, size=28, leading=30, bold=True, color=NAVY)
        self.text('ДЛЯ СОУД', WIDTH - MARGIN - 140, 36, 140, size=10, bold=True, color=TEAL)
        self.text('Предложение к обсуждению', WIDTH - MARGIN - 140, 52, 140, size=8.2, color=MUTED)
        self.rule(MARGIN, 81, AREA)
        self.rule(MARGIN, 795, AREA)
        self.text(self.s['Статус'][0], MARGIN, 808, 285, size=8, color=MUTED)
        self.text(self.s['Контакты'][0], 245, 808, 95, size=8, color=MUTED)
        self.text(self.s['Контакты'][1], 345, 808, 150, size=8, color=MUTED)
        self.text(f'{page:02d} / 02', WIDTH - MARGIN - 43, 808, 50, size=8, color=MUTED)

    def page_one(self):
        self.header(1)
        self.text(self.s['Предложение'][0], MARGIN, 105, AREA, size=31,
                  leading=35, bold=True, color=NAVY, limit=179)
        self.text(self.s['Предложение'][1], MARGIN, 191, AREA - 4,
                  size=13, leading=18, limit=248)
        self.text(self.s['Кто мы'][0], MARGIN, 254, AREA, size=10.2,
                  leading=14, color=MUTED, limit=298)

        gap = 19
        width = (AREA - 2 * gap) / 3
        benefit_titles = ['Найти подходящие компании', 'Подготовиться к разговору',
                          'Продолжить работу с участником']
        for i, title in enumerate(benefit_titles):
            x = MARGIN + i * (width + gap)
            self.rect(x, 316, 27, 3, TEAL)
            bottom = self.text(title, x, 332, width, size=11.2, leading=14.5,
                               bold=True, color=NAVY, limit=378)
            self.text(self.s[title][0], x, bottom + 9, width,
                      size=9.8, leading=13.3, limit=456)

        top = 466
        self.rect(MARGIN, top, AREA, 218, PALE, radius=12)
        x = MARGIN + 18
        self.text('ПРИМЕР ЗАДАЧИ', x, top + 18, 147, size=8.3, bold=True, color=TEAL)
        self.text(self.s['Пример задачи'][0], x, top + 40, 153,
                  size=14, leading=18, bold=True, color=NAVY, limit=top + 97)
        self.text(self.s['Пример задачи'][1], x, top + 111, 153,
                  size=9.8, leading=13.4, limit=top + 203)
        rx = MARGIN + 202
        rw = AREA - 220
        row = top + 19
        for title in ['Кого рассмотреть', 'На чём основан выбор', 'С чем идти к компании']:
            end = self.text(title, rx, row, rw, size=10.5, leading=14, bold=True, color=NAVY)
            end = self.text(self.s[title][0], rx, end + 4, rw,
                            size=9.6, leading=13, limit=top + 203)
            row = end + 12

        self.text('ОПЫТ ОТРАСЛИ', MARGIN, 706, AREA, size=8.3, bold=True, color=TEAL)
        end = self.text(self.s['Отраслевой опыт'][0], MARGIN, 725, AREA,
                        size=9.7, leading=13.1, color=MUTED, limit=766)
        self.text(self.s['Отраслевой опыт'][1], MARGIN, end + 6, AREA,
                  size=8.5, leading=11.5, limit=786)
        self.c.showPage()

    def page_two(self):
        self.header(2)
        self.text(self.s['Первый шаг'][0], MARGIN, 105, 455, size=32,
                  leading=37, bold=True, color=NAVY, limit=182)
        self.text(self.s['Первый шаг'][1], MARGIN, 194, AREA,
                  size=12.5, leading=17.5, limit=235)

        gap = 20
        width = (AREA - 2 * gap) / 3
        titles = ['Разберём текущую работу', 'Покажем на небольшой выборке',
                  'Определим следующий этап']
        for i, title in enumerate(titles):
            x = MARGIN + i * (width + gap)
            self.text(f'0{i + 1}', x, 255, width, size=22, bold=True, color=TEAL)
            end = self.text(title, x, 294, width, size=11.3, leading=14.5,
                            bold=True, color=NAVY, limit=337)
            self.text(self.s[title][0], x, end + 9, width,
                      size=9.8, leading=13.2, limit=429)

        self.text('ЧТО ПРОВЕРИМ СНАЧАЛА', MARGIN, 445, AREA, size=8.5, bold=True, color=TEAL)
        badge_gap = 10
        badge_w = (AREA - 2 * badge_gap) / 3
        for i, value in enumerate(self.s['Что проверим сначала']):
            x = MARGIN + i * (badge_w + badge_gap)
            self.rect(x, 465, badge_w, 48, PALE, radius=6)
            self.text(value, x + 12, 475, badge_w - 24,
                      size=10, leading=13, bold=True, color=NAVY, limit=507)

        end = self.text('Работа с вашими инструментами', MARGIN, 533, AREA,
                        size=12, leading=16, bold=True, color=NAVY)
        end = self.text(self.s['Работа с вашими инструментами'][0], MARGIN, end + 8,
                        AREA, size=10.2, leading=14, limit=606)
        self.text(self.s['Работа с вашими инструментами'][1], MARGIN, end + 6,
                  AREA, size=9.5, leading=13, color=MUTED, limit=638)

        self.text('ЕЩЁ ДВА НАПРАВЛЕНИЯ ДЛЯ ОБСУЖДЕНИЯ', MARGIN, 649, AREA,
                  size=8.3, bold=True, color=TEAL)
        other_width = (AREA - 24) / 2
        for i, title in enumerate(['Возвращение прежних участников', 'Оценка расходов на привлечение']):
            x = MARGIN + i * (other_width + 24)
            end = self.text(title, x, 670, other_width, size=10.3, leading=13,
                            bold=True, color=NAVY)
            self.text(self.s[title][0], x, end + 5, other_width,
                      size=9.2, leading=12.2, limit=731)

        self.rect(MARGIN, 736, AREA, 49, CREAM, radius=6)
        self.text(self.s['Приглашение к разговору'][0], MARGIN + 12, 744,
                  AREA - 24, size=12.5, leading=16, bold=True, color=NAVY, limit=764)
        self.text(self.s['Приглашение к разговору'][1], MARGIN + 12, 766,
                  AREA - 24, size=9, leading=12, color=INK, limit=781)
        self.c.showPage()

    def save(self):
        self.c.save()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--font-dir', type=Path,
                        default=Path('/usr/share/fonts/truetype/dejavu'))
    parser.add_argument('--output', type=Path, default=ROOT / 'output/pdf/KADO-SOUD.pdf')
    args = parser.parse_args()
    pdfmetrics.registerFont(TTFont('Kado', str(args.font_dir / 'DejaVuSans.ttf')))
    pdfmetrics.registerFont(TTFont('KadoBold', str(args.font_dir / 'DejaVuSans-Bold.ttf')))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    offer = Offer(args.output, read_sections(ROOT / 'docs/commercial/offer-draft.md'))
    offer.page_one()
    offer.page_two()
    offer.save()
    print(args.output)


if __name__ == '__main__':
    main()
