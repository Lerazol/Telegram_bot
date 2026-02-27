import os
from datetime import datetime

from dotenv import load_dotenv
from telebot import types

from sqlalchemy import select, func
from sqlalchemy.orm import sessionmaker

from models_for_BDwords import Base_word, User, Studied_word, Added_word

load_dotenv()
TOKEN = os.getenv('BOT_TOKEN')


class MenuKeyboard:
    """Класс для создания клавиатур меню"""

    def __init__(self, row_width=1):
        """
        :param row_width: количество кнопок в ряду
        """
        self.row_width = row_width

    def get_main_menu(self):
        """Главное меню с тремя кнопками"""
        markup = types.InlineKeyboardMarkup(row_width=self.row_width)

        btn1 = types.InlineKeyboardButton(
            "📚 Учить слова",
            callback_data="learn_word"
        )
        btn2 = types.InlineKeyboardButton(
            "➕ Добавить слово",
            callback_data="add_word"
        )
        btn3 = types.InlineKeyboardButton(
            "➖ Удалить слово",
            callback_data="delete_word"
        )

        markup.add(btn1, btn2, btn3)
        return markup


class AnswerKeyboard:
    """Класс для создания клавиатуры с вариантами ответа"""

    def __init__(self, row_width=2):
        self.row_width = row_width

    def get_keyboard(self, options, studied_id, correct_answer):
        """
        Создаёт клавиатуру из списка вариантов ответа
        :param options: список строк с вариантами
        (например, ["Red", "Blue", "Green", "Yellow"])
        """

        markup = types.InlineKeyboardMarkup(row_width=self.row_width)

        buttons = []
        for option in options:
            btn = types.InlineKeyboardButton(
                option,
                callback_data=f"answer_{studied_id}_{correct_answer}_{option}"
            )
            buttons.append(btn)

        markup.add(*buttons)

        menu_btn = types.InlineKeyboardButton(
            "🏠 Меню",
            callback_data="back_to_menu"
        )
        markup.add(menu_btn)

        return markup


class DBService:
    def __init__(self, session_factory):
        self.session_factory = session_factory

    def get_user(self, tg_id, name):
        """Находит или создаёт пользователя по tg_id"""

        with self.session_factory() as session:

            stmt = select(User).where(User.tg_id == tg_id)
            result = session.execute(stmt)
            user = result.scalar_one_or_none()

            if not user:
                user = User(
                    tg_id=tg_id,
                    name=name
                )
                session.add(user)
                session.commit()

            return user

    def get_random_word(self, tg_id):
        """ Получает слово-вопрос для изучения и в табл Studie
        добавляет слово из Base со статусом new
        Возвращает словарь
        {
                     'studied_id': id записи в studied_words,
                    'word_obj': объект слова (Base_word или Added_word),
                    'word_id': id слова,
                    'type': 'base' или 'added',
                    'russian_word': русское слово,
                    'english_word': английский перевод,
                    'status': статус изучения
                }
        """

        with self.session_factory() as session:

            user_id = session.execute(
                select(User.id).where(User.tg_id == tg_id)
            ).scalar_one()

            today_start = datetime.now().replace(
                hour=0,
                minute=0,
                second=0,
                microsecond=0
            )

            stmt = select(Studied_word).where(
                Studied_word.user_id == user_id,
                Studied_word.status != 'learned',
                (Studied_word.last_studied.is_(None)) |
                (Studied_word.last_studied < today_start)
            ).order_by(
                Studied_word.status == 'new',
                Studied_word.last_studied.asc().nullsfirst(),
            ).limit(1)

            result = session.execute(stmt).scalar_one_or_none()

            if result is not None:
                if result.base_word_id is not None:
                    word_obj = session.get(Base_word, result.base_word_id)
                    word_type = 'base'
                else:
                    word_obj = session.get(Added_word, result.added_word_id)
                    word_type = 'added'
                return {
                    'studied_id': result.id,
                    'word_obj': word_obj,
                    'word_id': word_obj.id,
                    'type': word_type,
                    'russian_word': word_obj.russian_word,
                    'english_word': word_obj.english_word,
                    'status': result.status
                }

            word_obj = session.query(Base_word).order_by(func.random()).first()
            word_type = 'base'

            if word_obj is not None:
                existing = session.query(Studied_word).where(
                    Studied_word.user_id == user_id,
                    Studied_word.base_word_id == word_obj.id
                ).first()

                if existing:
                    return {
                        'studied_id': existing.id,
                        'word_obj': word_obj,
                        'word_id': word_obj.id,
                        'type': word_type,
                        'russian_word': word_obj.russian_word,
                        'english_word': word_obj.english_word,
                        'status': existing.status
                    }

                try:
                    new_studied = Studied_word(
                        user_id=user_id,
                        base_word_id=word_obj.id,
                        status='new'
                    )
                    session.add(new_studied)
                    session.flush()
                    session.commit()

                    return {
                        'studied_id': new_studied.id,
                        'word_obj': word_obj,
                        'word_id': word_obj.id,
                        'type': word_type,
                        'russian_word': word_obj.russian_word,
                        'english_word': word_obj.english_word,
                        'status': new_studied.status
                    }
                except Exception as e:
                    print(f"❌ Ошибка при создании: {e}")
                    return None

            return None

    def get_answers(self, tg_id, correct_word_id):
        """
        Получает 3 случайных неправильных варианта ответа
        :param user_id: ID пользователя
        :param correct_word_id: ID правильного слова (чтобы исключить его)
        :param correct_word_text: текст правильного ответа (на всякий случай)
        :return: список из 3 строк с вариантами ответов
        """

        with self.session_factory() as session:

            user_id = session.execute(
                select(User.id).where(User.tg_id == tg_id)
            ).scalar_one()

            count_stmt = select(func.count()).select_from(Studied_word).where(
                Studied_word.user_id == user_id
            )

            words_count = session.execute(count_stmt).scalar() or 0

            if words_count >= 8:
                studied_ids = select(Studied_word.base_word_id).where(
                    Studied_word.user_id == user_id,
                    Studied_word.base_word_id.is_not(None),
                    Studied_word.base_word_id != correct_word_id
                )

                stmt = select(Base_word.english_word).where(
                    Base_word.id.in_(studied_ids)
                ).order_by(func.random()).limit(3)

            else:
                stmt = select(Base_word.english_word).where(
                    Base_word.id != correct_word_id
                ).order_by(func.random()).limit(3)

            result = session.execute(stmt)
            options = result.scalars().all()

            return options

    def update_word_status(self, studied_id, is_correct):
        """Обновляем статус слова в табл Studed после ответа пользователя
        :param studied_id: ID записи в studied_words
        :param is_correct: правильно ли ответил пользователь (True/False)
        :return: обновлённый статус или None если запись не найдена
        """

        with self.session_factory() as session:

            studied_record = session.get(Studied_word, studied_id)

            if not studied_record:
                return None

            studied_record.last_studied = datetime.now()

            if is_correct:
                studied_record.correct_answers_count += 1

                if studied_record.correct_answers_count >= 3:
                    studied_record.status = 'learned'
                elif studied_record.status == 'new':
                    studied_record.status = 'learning'
            else:
                studied_record.correct_answers_count = 0

                if studied_record.status == 'new':
                    studied_record.status = 'learning'

            session.commit()

            return studied_record.status

    def find_base(self, russian_word):
        """
        Ищет слово в базовых словах
        Возвращает: объект word_obj или None
        """

        with self.session_factory() as session:

            stmt = select(Base_word).where(
                Base_word.russian_word.ilike(russian_word))
            word_obj = session.execute(stmt).scalar_one_or_none()

            return word_obj

    def find_added(self, tg_id: int, russian_word: str):
        """
        Ищет слово в словаре пользователя
        Возвращает: объект word_obj или None
        """

        with self.session_factory() as session:

            user_id = session.execute(
                select(User.id).where(User.tg_id == tg_id)
            ).scalar_one()

            stmt = select(Added_word).where(
                Added_word.user_id == user_id,
                Added_word.russian_word.ilike(russian_word)
            )
            word_obj = session.execute(stmt).scalar_one_or_none()

            return word_obj

    def add_word(self, tg_id, russian_word, english_word):
        """Добавляет новое слово в added_words
        и создаёт запись в studied_words"""
        with self.session_factory() as session:

            user_id = session.execute(
                select(User.id).where(User.tg_id == tg_id)
            ).scalar_one()

            try:
                new_word = Added_word(
                    user_id=user_id,
                    russian_word=russian_word,
                    english_word=english_word
                )
                session.add(new_word)
                session.flush()

                new_studied = Studied_word(
                    user_id=user_id,
                    added_word_id=new_word.id,
                    status='new'
                )
                session.add(new_studied)

                session.commit()
                return True

            except Exception:
                session.rollback()
                # Для отладки можно раскомментировать:
                # print(f"Ошибка: {e}"
                return False

    def del_word(self, check_added):
        """
        Удаляет слово из added_words и связанную запись из studied_words
        Возвращает True если успешно, False если ошибка
        """

        with self.session_factory() as session:
            try:
                word_to_delete = session.merge(check_added)
                stmt = select(Studied_word).where(
                   Studied_word.user_id == word_to_delete.user_id,
                   Studied_word.added_word_id == word_to_delete.id
                       )
                studied_word = session.execute(stmt).scalar_one_or_none()

                if studied_word:
                    session.delete(studied_word)

                session.delete(word_to_delete)
                session.commit()

                return True

            except Exception as e:
                session.rollback()
                print(f"❌ Ошибка при удалении: {e}")
                return False
