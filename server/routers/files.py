from datetime import date
from io import BytesIO
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response
from ..database import get_db
from ..repositories import ReaderRepository
from ..services.reports import ReportGenerator
from ..services.import_books import import_books_xlsx

router = APIRouter(prefix='/api', tags=['Документы и импорт'])


def download(data, name, mime):
    return Response(
        data,
        media_type=mime,
        headers={'Content-Disposition': f'attachment; filename="{name}"'},
    )


@router.get('/reports/catalog')
def catalog(db=Depends(get_db)):
    return download(
        ReportGenerator.catalog(db),
        'catalog.docx',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    )


@router.get('/reports/loans')
def loans(start: date, end: date, db=Depends(get_db)):
    if start > end:
        raise HTTPException(422, 'Начало периода позже окончания')
    return download(
        ReportGenerator.loans(db, start, end),
        'loans.xlsx',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


@router.get('/reports/card/{reader_id}')
def card(reader_id: int, db=Depends(get_db)):
    r = ReaderRepository.get(db, reader_id)
    if not r:
        raise HTTPException(404, 'Читатель не найден')
    return download(ReportGenerator.card(r), 'reader_card.pdf', 'application/pdf')


@router.post('/import/books')
def upload(file: UploadFile = File(...), db=Depends(get_db)):
    if not (file.filename or '').lower().endswith('.xlsx'):
        raise HTTPException(422, 'Требуется XLSX')
    data = file.file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, 'Файл больше 5 МБ')
    try:
        return import_books_xlsx(BytesIO(data), db)
    except Exception:
        db.rollback()
        raise HTTPException(422, 'Не удалось прочитать XLSX: проверьте формат и заголовки')
