from io import BytesIO
from pathlib import Path
import os
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from itertools import groupby
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from ..repositories import BookRepository, IssueRepository
from datetime import date
ROOT = Path(__file__).resolve().parents[2]
def fullname(r):
    return ' '.join(filter(None, [r.last_name, r.first_name, r.middle_name]))

def status(l):
    return 'Просрочена' if l.return_date is None and l.due_date < date.today() else l.status

class ReportGenerator:
    @staticmethod
    def catalog(db):
        # Используем исходный шаблон, но вместо общей таблицы создаём разделы по авторам.
        doc = Document(ROOT / "reports" / "catalog_template.docx")
        for table in doc.tables:
            table._element.getparent().remove(table._element)
        section = doc.sections[0]
        section.top_margin = Cm(1.8)
        section.bottom_margin = Cm(1.8)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)
        normal = doc.styles["Normal"]
        normal.font.name = "Arial"
        normal.font.size = Pt(11)
        normal.paragraph_format.space_after = Pt(5)

        title = doc.paragraphs[0]
        title.text = "КАТАЛОГ КНИГ"
        title.alignment = WD_ALIGN_PARAGRAPH.LEFT
        title.runs[0].font.name = "Arial"
        title.runs[0].font.size = Pt(28)
        title.runs[0].font.bold = True
        title.runs[0].font.color.rgb = RGBColor.from_string("205675")

        books = sorted(
            BookRepository.list(db),
            key=lambda book: (book.author.casefold(), book.author, book.title.casefold()),
        )
        authors = len({book.author for book in books})
        summary = doc.add_paragraph(
            f"Электронный каталог библиотеки  |  {date.today():%d.%m.%Y}\n"
            f"Авторов: {authors}  •  Изданий: {len(books)}  •  "
            f"Экземпляров: {sum(book.total_copies for book in books)}"
        )
        summary.runs[0].font.color.rgb = RGBColor.from_string("516675")
        summary.paragraph_format.space_after = Pt(16)
        if not books:
            doc.add_paragraph("Каталог пока пуст.")

        for author, items in groupby(books, key=lambda book: book.author):
            group = list(items)
            heading = doc.add_heading(author, level=1)
            heading.paragraph_format.space_before = Pt(14)
            heading.paragraph_format.space_after = Pt(6)
            heading.paragraph_format.keep_with_next = True
            for run in heading.runs:
                run.font.name = "Arial"
                run.font.size = Pt(17)
                run.font.color.rgb = RGBColor.from_string("205675")
            for book in group:
                name = doc.add_paragraph()
                name.paragraph_format.keep_with_next = True
                name.paragraph_format.space_before = Pt(7)
                name.paragraph_format.space_after = Pt(2)
                run = name.add_run(book.title)
                run.bold = True
                run.font.size = Pt(13)
                details = doc.add_paragraph(
                    f"Жанр: {book.genre}  |  Год: {book.publication_year or '—'}\n"
                    f"Издательство: {book.publisher or '—'}  |  ISBN: {book.isbn or '—'}"
                )
                details.paragraph_format.keep_with_next = True
                details.paragraph_format.space_after = Pt(2)
                count = doc.add_paragraph()
                count.paragraph_format.space_after = Pt(9)
                run = count.add_run(
                    f"Доступно: {book.available_copies} из {book.total_copies} экз."
                )
                run.bold = True
                run.font.color.rgb = RGBColor.from_string(
                    "28734C" if book.available_copies else "A32121"
                )

        footer = section.footer.paragraphs[0]
        footer.text = "Электронный каталог библиотеки  •  Каталог по авторам"
        footer.runs[0].font.size = Pt(9)
        footer.runs[0].font.color.rgb = RGBColor.from_string("516675")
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
        candidates = [os.getenv('PDF_FONT'), str(Path(os.getenv('WINDIR', 'C:/Windows')) / 'Fonts' / 'arial.ttf'), '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
        font = next((x for x in candidates if x and Path(x).is_file()), None)
        if not font:
            raise ValueError('Укажите путь к кириллическому шрифту в PDF_FONT')
        pdfmetrics.registerFont(TTFont('LibraryFont', font))
        out = BytesIO()
        c = canvas.Canvas(out, pagesize=(420, 240))
        c.setFillColorRGB(0.12, 0.32, 0.45)
        c.rect(0, 170, 420, 70, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont('LibraryFont', 17)
        c.drawString(22, 202, 'Читательский билет')
        c.setFillColorRGB(0.1, 0.1, 0.1)
        c.setFont('LibraryFont', 12)
        t = c.beginText(22, 147)
        t.setLeading(23)
        from reportlab.lib.utils import simpleSplit
        for line in ['Электронный каталог библиотеки', fullname(r), f'Номер: {r.card_number}', f'Дата регистрации: {r.registration_date:%d.%m.%Y}']:
            for part in simpleSplit(line, 'LibraryFont', 12, 376):
                t.textLine(part)
        c.drawText(t)
        c.showPage()
        c.save()
        return out.getvalue()
