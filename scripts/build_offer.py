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
        self.c.setTitle('СОУД × KADO: новые участники и повторные продажи')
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
        self.text(self.s['Статус'][0], MARGIN, 808, 84, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][0], 134, 808, 143, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][1], 284, 808, 132, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][2], 421, 808, 84, size=7.7, color=MUTED)
        self.text(f'{page:02d} / 03', 510, 808, 43, size=7.7, color=MUTED)

    def page_one(self):
        self.header(1)
        self.text(self.s['Предложение'][0], MARGIN, 106, AREA, size=32,
                  leading=37, bold=True, color=NAVY, limit=184)
        self.text(self.s['Предложение'][1], MARGIN, 204, AREA,
                  size=13, leading=18, limit=264)

        self.text('ЧТО УЗНАЛИ О СОУД', MARGIN, 289, AREA,
                  size=9, bold=True, color=TEAL)
        end = self.text(self.s['Что узнали о СОУД'][0], MARGIN, 314, AREA,
                        size=11, leading=15, limit=362)
        end = self.text(self.s['Что узнали о СОУД'][1], MARGIN, end + 12, AREA,
                        size=11, leading=15, limit=445)
        self.text(self.s['Что узнали о СОУД'][2], MARGIN, end + 9, AREA,
                  size=8.5, leading=12, limit=466)

        self.text('ТРИ ЗАДАЧИ БИЗНЕСА', MARGIN, 488, AREA,
                  size=9, bold=True, color=TEAL)
        gap = 19
        width = (AREA - 2 * gap) / 3
        titles = ['Привлекать новых экспонентов', 'Возвращать прежних участников',
                  'Оценивать рекламу по продажам']
        for i, title in enumerate(titles):
            x = MARGIN + i * (width + gap)
            self.rect(x, 516, 27, 3, TEAL)
            end = self.text(title, x, 534, width, size=11.4, leading=15,
                            bold=True, color=NAVY, limit=583)
            self.text(self.s[title][0], x, end + 11, width,
                      size=10.4, leading=14.2, limit=707)

        self.rect(MARGIN, 718, AREA, 66, CREAM, radius=8)
        self.text(self.s['Ценность выставки'][0], MARGIN + 16, 732, AREA - 32,
                  size=11, leading=15, color=NAVY, limit=779)
        self.c.showPage()

    def page_two(self):
        self.header(2)
        self.text(self.s['Что нашли в исследовании'][0], MARGIN, 106, AREA,
                  size=31, leading=36, bold=True, color=NAVY, limit=181)
        self.text(self.s['Что нашли в исследовании'][1], MARGIN, 200, AREA,
                  size=12.5, leading=17.5, limit=238)

        gap = 24
        width = (AREA - gap) / 2
        for i, title in enumerate(['Informa: повод для каждого письма',
                                    'AAPEX: приглашать тех, кого ищут посетители']):
            x = MARGIN + i * (width + gap)
            self.rect(x, 259, 27, 3, TEAL)
            end = self.text(title, x, 279, width, size=13, leading=17,
                            bold=True, color=NAVY, limit=333)
            end = self.text(self.s[title][0], x, end + 13, width,
                            size=10.5, leading=14.3, limit=459)
            end = self.text(self.s[title][1], x, end + 12, width,
                            size=10.5, leading=14.3, color=TEAL, limit=533)
            self.text(self.s[title][2], x, end + 10, width,
                      size=8.5, leading=11.5, limit=561)

        self.rect(MARGIN, 585, AREA, 199, PALE, radius=9)
        x = MARGIN + 17
        width = AREA - 34
        self.text('ПРИМЕР РАБОТЫ', x, 602, width, size=8.5,
                  bold=True, color=TEAL)
        end = self.text(self.s['Пример работы'][0], x, 625, width,
                        size=14, leading=18, bold=True, color=NAVY, limit=665)
        end = self.text(self.s['Пример работы'][1], x, end + 10, width,
                        size=10.5, leading=14.2, limit=720)
        self.text(self.s['Пример работы'][2], x, end + 10, width,
                  size=10.5, leading=14.2, limit=778)
        self.c.showPage()

    def page_three(self):
        self.header(3)
        self.text(self.s['Наша работа'][0], MARGIN, 106, AREA, size=32,
                  leading=37, bold=True, color=NAVY, limit=183)
        self.text(self.s['Наша работа'][1], MARGIN, 204, AREA,
                  size=12.5, leading=17.5, limit=260)

        titles = ['Уже посмотрели ваши выставки',
                  'Настроим и будем поддерживать',
                  'Материалы остаются у вашей команды']
        top = 285
        for i, title in enumerate(titles):
            self.text(f'0{i + 1}', MARGIN, top, 37, size=17, bold=True, color=TEAL)
            end = self.text(title, MARGIN + 49, top + 1, AREA - 49,
                            size=12, leading=16, bold=True, color=NAVY)
            end = self.text(self.s[title][0], MARGIN + 49, end + 7, AREA - 49,
                            size=10.7, leading=14.5, limit=562)
            top = end + 21

        self.rect(MARGIN, 567, AREA, 85, PALE, radius=8)
        self.text('КАК ПРОВЕРИМ ПОЛЬЗУ', MARGIN + 15, 580, AREA - 30,
                  size=8.5, bold=True, color=TEAL)
        self.text(self.s['Как проверим пользу'][0], MARGIN + 15,
                  601, AREA - 30, size=10.3, leading=13.5, limit=645)

        self.text(self.s['С чего начнём'][0], MARGIN, 665, AREA,
                  size=10.4, leading=14.2, limit=710)
        self.text(self.s['С чего начнём'][1], MARGIN, 718, AREA,
                  size=9.2, leading=12.2, color=MUTED, limit=744)
        self.text(self.s['Приглашение к разговору'][0], MARGIN, 752, AREA,
                  size=11.5, leading=16, bold=True, color=TEAL, limit=768)
        self.text(self.s['Приглашение к разговору'][1], MARGIN, 774, AREA,
                  size=9, leading=12, color=MUTED, limit=787)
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
    offer.page_three()
    offer.save()
    print(args.output)


if __name__ == '__main__':
    main()
