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
TEAL = colors.HexColor('#116E65')
INK = colors.HexColor('#203740')
MUTED = colors.HexColor('#52656A')
PALE = colors.HexColor('#EBF4F1')
LINE = colors.HexColor('#CBE0DA')
CREAM = colors.HexColor('#F5F0E4')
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
    safe = re.sub(r'\*\*([^*]+)\*\*', r'<font name="KadoBold">\1</font>', safe)
    safe = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',
                  r'<link href="\2" color="#116E65"><u>\1</u></link>', safe)
    safe = re.sub(r'(\d) (\d{3})\b', r'\1&nbsp;\2', safe)
    safe = re.sub(r'(\d) (%|₽|м²)', r'\1&nbsp;\2', safe)
    safe = re.sub(r'№ (\d)', r'№&nbsp;\1', safe)
    return safe


class Offer:
    def __init__(self, output, sections):
        self.c = canvas.Canvas(str(output), pagesize=A4, pageCompression=1, invariant=1)
        self.s = sections
        self.c.setTitle('СОУД × KADO: персональные продажи в масштабе выставки')
        self.c.setAuthor('KADO')
        self.c.setSubject(f"Предложение к обсуждению, {sections['Статус'][0]}")
        self.c.setCreator('KADO / ReportLab')

    def text(self, value, x, top, width, size=10.5, leading=None, bold=False,
             color=INK, limit=None, align=TA_LEFT):
        style = ParagraphStyle(
            'text', fontName='KadoBold' if bold else 'Kado', fontSize=size,
            leading=leading or size * 1.36, textColor=color,
            alignment=align, spaceAfter=0, splitLongWords=False,
        )
        eff_w = width - 12 if (align == TA_LEFT and width > 240) else width
        for _ in range(6):
            para = Paragraph(markup(value), style)
            _, height = para.wrap(eff_w, HEIGHT)
            lines = getattr(para.blPara, 'lines', [])
            overflow_x = any(
                (ln[0] if isinstance(ln, tuple) else getattr(ln, 'extraSpace', 0)) < 2.0
                for ln in lines
            )
            if not overflow_x or eff_w <= width - 22:
                break
            eff_w -= 3.5
        if limit is not None and top + height > limit:
            raise ValueError(f'Overflow: {value[:60]} ends at {top + height:.1f}, limit {limit}')
        draw_x = x + (width - eff_w) - 3.5 if align == TA_RIGHT else x
        para.drawOn(self.c, draw_x, HEIGHT - top - height)
        return top + height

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

    def rule(self, x, top, width, color=LINE):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(0.75)
        self.c.line(x, HEIGHT - top, x + width, HEIGHT - top)

    def draw_kado_logo(self, x, top, size=39):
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

        tx = x + size + 11.5
        t = self.c.beginText(tx, oy + size - 22.5)
        t.setFont('KadoBold', 20.0)
        t.setCharSpace(2.2)
        t.setFillColor(BRAND_NAVY)
        t.textOut('KADO')
        self.c.drawText(t)

        t2 = self.c.beginText(tx + 0.5, oy + 4.0)
        t2.setFont('Kado', 8.0)
        t2.setCharSpace(0.15)
        t2.setFillColor(BRAND_SUB)
        t2.textOut('прикладная ИИ-автоматизация процессов')
        self.c.drawText(t2)

    def header(self, page):
        self.rect(0, 0, WIDTH, 8, TEAL)
        self.draw_kado_logo(MARGIN, 25, size=39)
        self.text('ДЛЯ СОУД', WIDTH - MARGIN - 160, 31, 160, size=10,
                  bold=True, color=TEAL, align=TA_RIGHT)
        self.text('Предложение к обсуждению', WIDTH - MARGIN - 160, 47, 160,
                  size=8.2, color=MUTED, align=TA_RIGHT)
        self.rule(MARGIN, 79, AREA)

        self.rule(MARGIN, 784, AREA)
        self.text(self.s['Статус'][0], MARGIN, 795, 84, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][0], 134, 795, 143, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][1], 284, 795, 132, size=7.7, color=MUTED)
        self.text(self.s['Контакты'][2], 421, 795, 84, size=7.7, color=MUTED)
        self.text(f'{page:02d} / 03', WIDTH - MARGIN - 42, 795, 42, size=7.7,
                  bold=True, color=MUTED, align=TA_RIGHT)

    def page_one(self):
        self.header(1)
        end = self.text(self.s['Предложение'][0], MARGIN, 98, AREA, size=29,
                        leading=34, bold=True, color=NAVY, limit=172)
        end = self.text(self.s['Предложение'][1], MARGIN, end + 13, AREA,
                        size=11.6, leading=16.2, color=INK, limit=232)
        end = self.text(self.s['Предложение'][2], MARGIN, end + 8, AREA,
                        size=11.6, leading=16.2, bold=True, color=TEAL, limit=272)

        # Short SOUD economics block (100 companies example ONCE)
        econ_top = 286
        econ_h = 104
        self.rect(MARGIN, econ_top, AREA, econ_h, PALE, stroke=LINE, stroke_width=0.9, radius=8)
        self.rect(MARGIN, econ_top, 5, econ_h, TEAL)
        self.text('ЧТО ЭТО ДАЁТ ЭКОНОМИКЕ СОУД', MARGIN + 18, econ_top + 13, AREA - 34,
                  size=8.4, bold=True, color=TEAL)
        self.text(self.s['Экономика для СОУД'][0], MARGIN + 18, econ_top + 30, AREA - 34,
                  size=10.3, leading=14.5, color=INK, limit=econ_top + econ_h - 10)

        # Two industry examples (Informa & AAPEX) with clear storytelling & clean attribution
        self.text('ОПЫТ ОРГАНИЗАТОРОВ ВЫСТАВОК', MARGIN, 412, AREA,
                  size=8.6, bold=True, color=TEAL)
        gap = 16
        width = (AREA - gap) / 2
        card_top = 432
        card_h = 336
        cases = [
            'Informa — один из крупнейших мировых организаторов выставок',
            'AAPEX — международная выставка автозапчастей и автосервиса в США',
        ]
        for i, title in enumerate(cases):
            x = MARGIN + i * (width + gap)
            self.rect(x, card_top, width, card_h, WHITE, stroke=LINE, stroke_width=0.9, radius=8)
            self.rect(x + 15, card_top + 14, 28, 3, TEAL if i == 0 else BRAND_ACCENT, radius=1)
            end = self.text(title, x + 15, card_top + 25, width - 30, size=10.8, leading=14.4,
                            bold=True, color=NAVY, limit=card_top + 80)
            end = self.text(self.s[title][0], x + 15, end + 10, width - 30,
                            size=9.7, leading=13.8, color=INK, limit=card_top + 216)
            # Highlighted verifiable result block
            self.rule(x + 15, end + 12, width - 30, color=LINE)
            end = self.text(self.s[title][1], x + 15, end + 20, width - 30,
                            size=9.8, leading=13.8, color=NAVY, limit=card_top + card_h - 38)
            self.text(self.s[title][2], x + 15, card_top + card_h - 30, width - 30,
                      size=7.9, leading=10.8, color=TEAL, limit=card_top + card_h - 8)
        self.c.showPage()

    def page_two(self):
        self.header(2)
        sec = self.s['Как это работает на практике']
        end = self.text(sec[0], MARGIN, 98, AREA, size=25.5, leading=30.5,
                        bold=True, color=NAVY, limit=166)
        end = self.text(sec[1], MARGIN, end + 9, AREA, size=11.2, leading=15.4,
                        color=TEAL, bold=True, limit=220)

        # Main end-to-end story card on packaging manufacturer ("ПЭТ-Эксперт" -> "ПИВО-2027")
        box_top = 228
        box_h = 420
        self.rect(MARGIN, box_top, AREA, box_h, PALE, stroke=LINE, stroke_width=0.9, radius=9)
        x = MARGIN + 18
        w = AREA - 36
        self.text('ПРИМЕР РАБОТЫ · ПРОИЗВОДИТЕЛИ УПАКОВКИ НА «ПИВО-2027»', x, box_top + 15, w,
                  size=8.2, bold=True, color=TEAL)

        curr = box_top + 36
        bar_colors = [TEAL, TEAL, BRAND_ACCENT, MUTED]
        for idx, para_txt in enumerate(sec[2:6]):
            self.rect(x, curr + 4, 4, 15, bar_colors[idx], radius=1)
            sz = 10.3 if idx < 3 else 9.8
            ld = 14.8 if idx < 3 else 14.0
            curr = self.text(para_txt, x + 13, curr, w - 13, size=sz, leading=ld,
                             color=INK if idx < 3 else MUTED, limit=box_top + box_h - 10) + 16

        # Bottom cream box: link to the 3 concrete samples already in hand
        c_top = 662
        c_h = 108
        self.rect(MARGIN, c_top, AREA, c_h, CREAM, stroke=LINE, stroke_width=0.8, radius=8)
        self.rect(MARGIN, c_top, 5, c_h, BRAND_ACCENT)
        self.text('ТРИ ПРИМЕРА УЖЕ У ВАС В РУКАХ', MARGIN + 18, c_top + 14, AREA - 34,
                  size=8.4, bold=True, color=TEAL)
        end = self.text(self.s['Три примера уже у вас в руках'][0], MARGIN + 18, c_top + 31, AREA - 34,
                        size=10.1, leading=14.1, color=INK, limit=c_top + 78)
        self.text(self.s['Три примера уже у вас в руках'][1], MARGIN + 18, end + 7, AREA - 34,
                  size=10.3, leading=14.1, bold=True, color=NAVY, limit=c_top + c_h - 8)
        self.c.showPage()

    def page_three(self):
        self.header(3)
        end = self.text(self.s['Почему KADO'][0], MARGIN, 98, AREA, size=29,
                        leading=34, bold=True, color=NAVY, limit=172)
        end = self.text(self.s['Почему KADO'][1], MARGIN, end + 12, AREA,
                        size=11.8, leading=16.5, color=INK, limit=238)

        titles = [
            'Работа на ваших данных без лишних барьеров',
            'Общая память отдела продаж остаётся у СОУД',
            'Настройка и сопровождение команды под ключ',
        ]
        top = 264
        for i, title in enumerate(titles):
            self.text(f'0{i + 1}', MARGIN, top, 36, size=17.5, bold=True, color=TEAL)
            end = self.text(title, MARGIN + 48, top + 1, AREA - 48,
                            size=12.0, leading=15.8, bold=True, color=NAVY)
            end = self.text(self.s[title][0], MARGIN + 48, end + 7, AREA - 48,
                            size=10.4, leading=14.6, color=INK, limit=584)
            top = end + 26

        # Single combined next-step invitation box
        n_top = 608
        n_h = 158
        self.rect(MARGIN, n_top, AREA, n_h, NAVY, radius=9)
        self.rect(MARGIN, n_top, 6, n_h, BRAND_ACCENT)
        self.text('С ЧЕГО НАЧАТЬ', MARGIN + 20, n_top + 18, AREA - 38,
                  size=8.4, bold=True, color=BRAND_CREAM)
        end = self.text(self.s['Следующий шаг'][0], MARGIN + 20, n_top + 36, AREA - 38,
                        size=15.0, leading=19.2, bold=True, color=WHITE, limit=n_top + 64)
        self.text(self.s['Следующий шаг'][1], MARGIN + 20, end + 10, AREA - 38,
                  size=10.6, leading=15.0, color=BRAND_CREAM, limit=n_top + n_h - 14)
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
