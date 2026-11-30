from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from .database import Base, engine
from .routers import books, readers, loans, files

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title='Электронный каталог библиотеки', version='2.0', lifespan=lifespan)

for router in (books.router, readers.router, loans.router, files.router):
    app.include_router(router)


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={'detail': 'Нарушение уникальности или ограничений базы данных'},
    )


app.mount('/static', StaticFiles(directory=ROOT / 'client'), name='static')


@app.get('/', include_in_schema=False)
def root():
    return FileResponse(ROOT / 'client' / 'index.html')
