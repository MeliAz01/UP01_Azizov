import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from dotenv import load_dotenv
<<<<<<< HEAD
load_dotenv()
# PostgreSQL используется при заданном DATABASE_URL; SQLite — локальный демонстрационный режим.
DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./library_demo.db')
=======

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("Переменная DATABASE_URL не задана в файле .env")


>>>>>>> 0c3abde41c9b09823f3feca8162357c6e56e1888
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
if engine.dialect.name == 'sqlite':
    @event.listens_for(engine, 'connect')
    def foreign_keys(connection, _):
        connection.execute('PRAGMA foreign_keys=ON')
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
class Base(DeclarativeBase):
    pass
def get_db():
    with SessionLocal() as db:
        yield db
