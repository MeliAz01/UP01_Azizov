from io import BytesIO
from pathlib import Path
import os
from datetime import date
from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
from ..repositories import BookRepository, IssueRepository

ROOT = Path(__file__).resolve().parents[2]


def fullname(r):
    return ' '.join(filter(None, [r.last_name, r.first_name, r.middle_name]))


def status(l):
    return 'Просрочена' if l.return_date is None and l.due_date < date.today() else l.status


class ReportGenerator:
    @staticmethod
    def catalog(db):
        doc = Document(ROOT / 'reports' / 'catalog_template.docx')
        table = doc.tables[0]
        for b in BookRepository.list(db):
            row_values = [
                b.title,
                b.author,
                b.genre,
                b.publication_year,
                b.publisher,
                b.isbn,
                b.total_copies,
                b.available_copies,
            ]
            for cell, val in zip(table.add_row().cells, row_values):
                cell.text = str(val) if val is not None else '—'
        out = BytesIO()
        doc.save(out)
        return out.getvalue()

    @staticmethod
    def loans(db, start, end):
        wb = Workbook()
        ws = wb.active
        ws.title = 'Выдачи'
        ws.append(['Читатель', 'Книга', 'Дата выдачи', 'Срок возврата', 'Фактический возврат', 'Статус'])
        for l in IssueRepository.period(db, start, end):
            ws.append([fullname(l.reader), l.book.title, l.loan_date, l.due_date, l.return_date, status(l)])
        for cell in ws[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='235A79')
        for col, w in zip('ABCDEF', [32, 35, 18, 18, 22, 18]):
            ws.column_dimensions[col].width = w
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions
        out = BytesIO()
        wb.save(out)
        return out.getvalue()

    @staticmethod
    def card(r):
        candidates = [
            os.getenv('PDF_FONT'),
            str(Path(os.getenv('WINDIR', 'C:/Windows')) / 'Fonts' / 'arial.ttf'),
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        ]
        font = next((x for x in candidates if x and Path(x).is_file()), None)
        if not font:
            raise ValueError('Укажите путь к кириллическому шрифту в PDF_FONT')
        pdfmetrics.registerFont(TTFont('LibraryFont', font))
        out = BytesIO()
        c = canvas.Canvas(out, pagesize=(420, 240))
        c.setFillColorRGB(.12, .32, .45)
        c.rect(0, 170, 420, 70, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont('LibraryFont', 17)
        c.drawString(22, 202, 'Читательский билет')
        c.setFillColorRGB(.1, .1, .1)
        c.setFont('LibraryFont', 12)
        t = c.beginText(22, 147)
        t.setLeading(23)
        lines = [
            'Электронный каталог библиотеки',
            fullname(r),
            f'Номер: {r.card_number}',
            f'Дата регистрации: {r.registration_date:%d.%m.%Y}',
        ]
        for line in lines:
            for part in simpleSplit(line, 'LibraryFont', 12, 376):
                t.textLine(part)
        c.drawText(t)
        c.showPage()
        c.save()
        return out.getvalue()
