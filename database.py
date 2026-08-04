
from sqlalchemy import Integer, JSON, create_engine, select, update, insert, String
from sqlalchemy.orm import sessionmaker, DeclarativeBase, mapped_column, Mapped
from typing import Any, Dict
from dotenv import load_dotenv
from sqlalchemy import func
import os


load_dotenv()


engine = create_engine(os.getenv('DATABASE_URL'))


class Base(DeclarativeBase):
    pass

class Jobs(Base):
    __tablename__ = 'jobs'

    url: Mapped[str] = mapped_column(String(500), primary_key = True)
    description: Mapped[str] = mapped_column(String(500))

    def __repr__(self):
       return f"Professor(id = {self.url}\ndata = {self.description})"

Base.metadata.create_all(engine)

class Job:
    url: str 
    description: str 

    def __init__(self, url, description):
        self.url = url 
        self.description = description