"""Small invariant ReportLab primitives; page coordinates measured from the top."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

W, H = A4
MARGIN = 40
CONTENT = W - 2 * MARGIN
INK = '#172430'
MUTED = '#465565'
RULE = '#c2cdd4'
PALE = '#edf2f5'


@dataclass(frozen=True)
class Style:
    accent: str
    font: str
    bold: str
    masthead: str
    bill_columns: tuple[str, ...] = ('id', 'date', 'particulars', 'qty', 'rate', 'amount')


STYLES = {
    'H01': Style('#164d62', 'Helvetica', 'Helvetica-Bold', 'band'),
    'H02': Style('#414c27', 'Times-Roman', 'Times-Bold', 'rules', ('id', 'particulars', 'date', 'qty', 'rate', 'amount')),
    'H03': Style('#433867', 'Helvetica', 'Helvetica-Bold', 'right', ('date', 'id', 'particulars', 'qty', 'rate', 'amount')),
    'H04': Style('#7c302c', 'Helvetica', 'Helvetica-Bold', 'tab', ('id', 'date', 'particulars', 'rate', 'qty', 'amount')),
    'H05': Style('#184f42', 'Times-Roman', 'Times-Bold', 'band', ('id', 'particulars', 'qty', 'date', 'rate', 'amount')),
    'H06': Style('#34434e', 'Courier', 'Courier-Bold', 'rules'),
    'H07': Style('#6f4b2d', 'Helvetica', 'Helvetica-Bold', 'right', ('id', 'particulars', 'date', 'qty', 'rate', 'amount')),
    'H08': Style('#294e7b', 'Times-Roman', 'Times-Bold', 'tab'),
}


def indian_amount(amount: Decimal | int) -> str:
    whole, fractional = f'{amount:.2f}'.split('.')
    tail, head = whole[-3:], whole[:-3]
    groups = []
    while head:
        groups.append(head[-2:])
        head = head[:-2]
    return ','.join([*reversed(groups), tail]) + '.' + fractional


def day(value: date) -> str:
    return value.strftime('%d-%b-%Y')


def local_time(value: datetime) -> str:
    return f'{day(value.date())} {value:%H:%M} IST'


def wrap(text: str, font: str, size: float, width: float) -> list[str]:
    lines = []
    current = ''
    for word in text.split():
        candidate = f'{current} {word}' if current else word
        if current and stringWidth(candidate, font, size) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


class Page:
    def __init__(self, path: Path, style: Style, title: str, author: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.canvas = Canvas(str(path), pagesize=A4, invariant=1, pageCompression=1)
        self.canvas.setTitle(title)
        self.canvas.setAuthor(author)
        self.canvas.setSubject('Synthetic specimen for PreAuth Copilot; not for submission')
        self.style = style
        self.number = 1

    def text(self, x, y, value, size=10, *, font=None, bold=False, color=INK, align='left', max_width=None):
        font = font or (self.style.bold if bold else self.style.font)
        width = stringWidth(value, font, size)
        if max_width and width > max_width:
            size *= max_width / width
            width = max_width
            if size < 7:
                raise ValueError(f'Text too dense: {value!r} at {x:.0f}, {y:.0f}')
        left = x - {'left': 0, 'right': width, 'center': width / 2}[align]
        if left < 14 or left + width > W - 14 or not 15 <= y <= H - 14:
            raise ValueError(f'Text outside safe page: {value!r} at {x:.0f}, {y:.0f}')
        c = self.canvas
        c.setFont(font, size)
        c.setFillColor(HexColor(color))
        method = {'left': c.drawString, 'right': c.drawRightString, 'center': c.drawCentredString}[align]
        method(x, H - y, value)

    def para(self, x, y, value, width=CONTENT, size=10, *, leading=None, **kwargs) -> float:
        font = kwargs.get('font') or (self.style.bold if kwargs.get('bold') else self.style.font)
        for line in wrap(value, font, size, width):
            self.text(x, y, line, size, max_width=width, **kwargs)
            y += leading or size * 1.42
        return y

    def rect(self, x, y, w, h, color):
        self.canvas.setFillColor(HexColor(color))
        self.canvas.rect(x, H - y - h, w, h, stroke=0, fill=1)

    def line(self, x, y, x2, *, color=RULE, width=0.5):
        self.canvas.setStrokeColor(HexColor(color))
        self.canvas.setLineWidth(width)
        self.canvas.line(x, H - y, x2, H - y)

    def masthead(self, name: str, subtitle: str, short: str) -> None:
        x, right, accent = MARGIN, W - MARGIN, self.style.accent
        mode = self.style.masthead
        if mode == 'band':
            self.rect(x, 30, CONTENT, 51, accent)
            self.text(x + 13, 53, name, 18, bold=True, color='#ffffff', max_width=CONTENT - 80)
            self.text(x + 13, 69, subtitle, 9, color='#ffffff')
            self.text(right - 12, 60, short, 10, color='#ffffff', align='right')
        elif mode == 'right':
            self.text(right, 49, name, 19, color=accent, bold=True, align='right', max_width=CONTENT - 60)
            self.text(right, 67, subtitle, 9, color=MUTED, align='right')
            self.text(x, 54, short, 12, color=accent, bold=True)
            self.line(x, 79, right, color=accent, width=1.5)
        elif mode == 'tab':
            self.rect(x, 33, 42, 42, accent)
            self.text(x + 21, 58, short, 11, bold=True, color='#ffffff', align='center')
            self.text(x + 53, 50, name, 19, bold=True, color=accent, max_width=CONTENT - 53)
            self.text(x + 53, 67, subtitle, 9, color=MUTED)
            self.line(x, 81, right)
        else:
            self.line(x, 34, right, color=accent, width=1.4)
            self.text(x, 55, name, 17, bold=True, color=accent, max_width=CONTENT - 65)
            self.text(x, 70, subtitle, 9, color=MUTED)
            self.text(right, 55, short, 10, color=accent, align='right')
            self.line(x, 80, right, color=accent, width=1.4)

    def section(self, y, label):
        self.rect(MARGIN, y - 12, CONTENT, 17, PALE)
        self.text(MARGIN + 6, y, label.upper(), 8.5, bold=True, color=self.style.accent)

    def title(self, label, subtitle):
        self.text(MARGIN, 112, label, 21, bold=True, max_width=CONTENT)
        self.text(MARGIN, 129, subtitle, 9.2, color=MUTED, max_width=CONTENT)

    def footer(self, identifier, right=None):
        self.line(MARGIN, H - 43, W - MARGIN)
        self.text(MARGIN, H - 29, f'{identifier}  /  SYNTHETIC SPECIMEN - NOT FOR SUBMISSION', 7.3, color=MUTED)
        self.text(W - MARGIN, H - 29, right or f'Page {self.number}', 7.3, color=MUTED, align='right')

    def next_page(self):
        self.canvas.showPage()
        self.number += 1

    def save(self):
        self.canvas.save()


class Document:
    """Page-level evidence follows exactly the value passed to each drawing call."""

    def __init__(self, case_dir: Path, path: str, kind: str, stage: str, title: str,
                 organization: str, style: Style, role: str = 'hospital_submission'):
        self.path = path
        self.page = Page(case_dir / path, style, title, organization)
        self.meta = {'type': kind, 'stage': stage, 'role': role, 'fields': {}}

    def record(self, key, value, printed=None, *, raster=False):
        field = {'page': self.page.number, 'value': value}
        if printed is not None:
            field['printed'] = printed
        if raster:
            field['raster'] = True
        if key in self.meta['fields']:
            raise ValueError(f'Duplicate evidence key: {key}')
        self.meta['fields'][key] = field

    def label(self, x, y, width, key, label, value, printed=None):
        printed = str(value) if printed is None else printed
        self.page.text(x, y, label.upper(), 7.6, bold=True, color=MUTED, max_width=width)
        self.page.text(x, y + 15, printed, 9.6, max_width=width)
        self.record(key, value, printed)

    def block(self, x, y, key, label, value, *, width=CONTENT, font=None, size=10, leading=None):
        self.page.text(x, y, label.upper(), 8.2, bold=True, color=self.page.style.accent, max_width=width)
        self.record(key, value, value)
        return self.page.para(x, y + 18, value, width, size, font=font, leading=leading) + 18

    def finish(self, identifier):
        self.page.footer(identifier)
        self.meta['page_count'] = self.page.number
        self.page.save()
        return self.meta
