
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.engine.url import URL

from secret import DATABASE_PASSWORD

url = URL.create(
    drivername = "postgresql+psycopg",
    username = "BohdanOliinyk",
    password = DATABASE_PASSWORD,
    host = "localhost",
    port = 5432,
    database = "database",
)

engine = create_engine(url)

def get_session():
    with Session(engine) as session:
        yield session

