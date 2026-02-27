import os

from dotenv import load_dotenv

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models_for_BDwords import Base_word


load_dotenv()

user = os.getenv('DB_USER')
password = os.getenv('DB_PASSWORD')
host = os.getenv('DB_HOST')
port = os.getenv('DB_PORT')
name = os.getenv('DB_NAME')

DSN = f"postgresql://{user}:{password}@{host}:{port}/{name}"

engine = create_engine(DSN)

Session = sessionmaker(bind=engine)  # делаем фабрику

base_words = [
    {"russian_word": "Красный", "english_word": "Red"},
    {"russian_word": "Синий", "english_word": "Blue"},
    {"russian_word": "Зеленый", "english_word": "Green"},
    {"russian_word": "Желтый", "english_word": "Yellow"},
    {"russian_word": "Черный", "english_word": "Black"},
    {"russian_word": "Белый", "english_word": "White"},
    {"russian_word": "Я", "english_word": "I"},
    {"russian_word": "Ты", "english_word": "You"},
    {"russian_word": "Он", "english_word": "He"},
    {"russian_word": "Она", "english_word": "She"},
]

with Session() as session:

    if session.query(Base_word).count() > 0:
        print("Базовые слова уже есть, пропускаем")
    else:
        for word_data in base_words:
            word = Base_word(**word_data)
            session.add(word)

        session.commit()
        print(f"Добавлено {len(base_words)} базовых слов")
