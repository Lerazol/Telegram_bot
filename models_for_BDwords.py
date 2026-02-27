from sqlalchemy import Column, Integer, String
from sqlalchemy import DateTime, ForeignKey, BigInteger
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    tg_id = Column(BigInteger, unique=True, nullable=False)
    name = Column(String(length=100), unique=True)

    studied_words = relationship("Studied_word", back_populates="user")

    added_words = relationship("Added_word", back_populates="user")


class Base_word(Base):
    __tablename__ = "base_words"

    id = Column(Integer, primary_key=True)
    russian_word = Column(String(length=100), unique=True)
    english_word = Column(String(length=100), unique=True)

    studied_words = relationship("Studied_word", back_populates="base_word")


class Studied_word(Base):
    __tablename__ = "studied_words"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    base_word_id = Column(Integer, ForeignKey("base_words.id"), nullable=True)
    added_word_id = Column(Integer, ForeignKey("added_words.id"),
                           nullable=True)
    status = Column(String(20), default='new')
    last_studied = Column(DateTime, nullable=True)
    correct_answers_count = Column(Integer, default=0)

    user = relationship("User", back_populates="studied_words")

    base_word = relationship("Base_word", back_populates="studied_words")

    added_word = relationship("Added_word", back_populates="studied_words")


class Added_word(Base):
    __tablename__ = "added_words"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    russian_word = Column(String(length=100))
    english_word = Column(String(length=100))

    user = relationship("User", back_populates="added_words")

    studied_words = relationship("Studied_word", back_populates="added_word")


def create_tables(engine):
    Base.metadata.create_all(engine)
    print('Таблицы созданы')
