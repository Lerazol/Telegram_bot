import os
import random


import requests
import telebot
from dotenv import load_dotenv


from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from model_serv import MenuKeyboard, AnswerKeyboard, DBService

load_dotenv()

user = os.getenv('DB_USER')
password = os.getenv('DB_PASSWORD')
host = os.getenv('DB_HOST')
port = os.getenv('DB_PORT')
name = os.getenv('DB_NAME')

DSN = f"postgresql://{user}:{password}@{host}:{port}/{name}"
TOKEN = os.getenv('BOT_TOKEN')

engine = create_engine(DSN)
Session = sessionmaker(bind=engine)


bot = telebot.TeleBot(TOKEN)


db = DBService(Session)
kb_menu = MenuKeyboard()
answ_kb = AnswerKeyboard(row_width=2)


def show_word(chat_id, tg_id):
    """Показывает одно слово пользователю"""
    word_data = db.get_random_word(tg_id)

    if word_data is None:
        bot.send_message(
            chat_id,
            "😕 Не найдено слов для изучения. Попробуй добавить новые.")
        return

    word_obj = word_data['word_obj']
    correct_id = word_obj.id
    correct_answer = word_data['english_word']

    wrong = db.get_answers(tg_id, correct_id)

    all_options = [correct_answer] + wrong
    random.shuffle(all_options)

    answ_kb = AnswerKeyboard(row_width=2)
    markup = answ_kb.get_keyboard(
        all_options,
        studied_id=word_data['studied_id'],
        correct_answer=correct_answer
    )

    # Отправляем вопрос
    bot.send_message(
        chat_id,
        f"Как переводится слово '{word_data['russian_word']}'?",
        reply_markup=markup
    )


@bot.message_handler(commands=['start'])
def start(message):
    tg_id = message.from_user.id
    name = message.from_user.first_name

    # Добавляем пользователя в базу
    db.get_user(tg_id, name)

    markup = kb_menu.get_main_menu()

    bot.send_message(
        message.chat.id,
        f"Привет, {name}! 👋\n\n"
        " Бот будет присылать тебе слово на английском, "
        "твоя задача выбрать его правильный перевод на русском. "
        "Ты можешь добавить новое слово для изучения по кнопке Добавить, "
        "или удалить выученные слова кнопкой Удалить. Выбери действие👇",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data == "learn_word")
def handle_learn(call):
    bot.answer_callback_query(call.id)
    tg_id = call.from_user.id
    chat_id = call.message.chat.id

    show_word(chat_id, tg_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("answer_"))
def handle_answer(call):
    bot.answer_callback_query(call.id)

    tg_id = call.from_user.id
    chat_id = call.message.chat.id

    parts = call.data.split('_')
    studied_id = int(parts[1])
    correct = parts[2]
    user_answer = parts[3]

    if user_answer == correct:
        bot.send_message(call.message.chat.id, "✅ Верно!")
        db.update_word_status(studied_id, True)
        show_word(chat_id, tg_id)

    else:
        bot.send_message(call.message.chat.id,
                         f"❌ Неверно! Правильно: {correct}")
        db.update_word_status(studied_id, False)
        show_word(chat_id, tg_id)


@bot.callback_query_handler(func=lambda call: call.data == "back_to_menu")
def back_to_menu(call):
    bot.answer_callback_query(call.id)

    markup = kb_menu.get_main_menu()

    bot.edit_message_text(
        "Главное меню:",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data == "add_word")
def handle_add(call):
    bot.answer_callback_query(call.id)

    tg_id = call.from_user.id

    msg = bot.send_message(
        call.message.chat.id,
        "📝 Введите новое слово для изучения (на русском):"
    )

    bot.register_next_step_handler(msg, process_add_word, tg_id)


def process_add_word(message, tg_id):
    """Обрабатывает введённое русское слово"""
    russian_word = message.text.strip()

    check_base = db.find_base(russian_word)

    if check_base:
        markup = kb_menu.get_main_menu()
        bot.send_message(
            message.chat.id,
            f"Слово '{russian_word}' уже есть в базовом словаре",
            reply_markup=markup
        )
        return

    check_added = db.find_added(tg_id, russian_word)

    if check_added:
        markup = kb_menu.get_main_menu()
        bot.send_message(
            message.chat.id,
            f"Слово '{russian_word}' уже есть в Вашем личном словаре",
            reply_markup=markup
        )
        return

    url = 'https://dictionary.yandex.net/api/v1/dicservice.json/lookup'
    params = {
        "key": os.getenv('api_key'),
        "lang": "ru-en",
        "text": russian_word
        }
    response = requests.get(url, params=params)
    english_word = response.json()['def'][0]['tr'][0]['text']

    db.add_word(tg_id, russian_word, english_word)

    markup = kb_menu.get_main_menu()
    bot.send_message(
        message.chat.id,
        f"✅ Добавлено новое слово '{russian_word} - {english_word}'",
        reply_markup=markup
    )


@bot.callback_query_handler(func=lambda call: call.data == "delete_word")
def handle_dell(call):
    bot.answer_callback_query(call.id)

    tg_id = call.from_user.id

    msg = bot.send_message(
        call.message.chat.id,
        "📝 Введите новое слово для удаления (на русском):"
    )

    bot.register_next_step_handler(msg, process_del_word, tg_id)


def process_del_word(message, tg_id):
    """Обрабатывает введённое русское слово"""
    russian_word = message.text.strip()

    check_added = db.find_added(tg_id, russian_word)

    if check_added:
        db.del_word(check_added)

        markup = kb_menu.get_main_menu()
        bot.send_message(
            message.chat.id,
            f"Слово '{russian_word}' удалено из Вашего словаря",
            reply_markup=markup
        )

    else:
        markup = kb_menu.get_main_menu()
        bot.send_message(
            message.chat.id,
            f"Слово '{russian_word}' не найдено в Вашем словаре",
            reply_markup=markup
        )


if __name__ == '__main__':
    print("Bot is running")
    bot.polling()
