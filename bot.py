import logging
import os
import sys
import traceback

import requests
import telebot
from telebot import types

from vocab import settings
from vocab.report import build_report
from vocab.session import Session, answer, is_finished, new_session
from vocab.words import load_or_exit

START_TEXT: str = (
    "Привет! Это «О вы из Англии?» — тест словарного запаса английского.\n\n"
    "Я покажу слова по одному. Нажимай «Знаю», только если можешь перевести или объяснить слово. "
    "Среди слов есть несуществующие: они ловят слишком смелые ответы.\n\n"
    "/quick — короткий тест, /test — полный, /help — все команды"
)
HELP_TEXT: str = (
    f"/test — полный тест: {settings.FULL_REAL} настоящих слов и {settings.FULL_PSEUDO} несуществующих\n"
    f"/quick — короткий тест: {settings.QUICK_REAL} и {settings.QUICK_PSEUDO}\n"
    "/stop — закончить раньше и получить результат\n/help — эта справка"
)


def read_token() -> str:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if token == "":
        sys.exit("Нет токена. Задай переменную окружения BOT_TOKEN (см. README).")
    return token


TOKEN: str = read_token()
WORDS, PSEUDOWORDS = load_or_exit()
bot: telebot.TeleBot = telebot.TeleBot(TOKEN, threaded=False, validate_token=False)
sessions: dict[int, Session] = {}
test_messages: dict[int, int] = {}


def hide_token(record: logging.LogRecord) -> bool:
    record.msg = record.getMessage().replace(TOKEN, "***")
    record.args = ()
    return True


def setup_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    telebot.logger.handlers.clear()
    for handler in logging.getLogger().handlers:
        handler.addFilter(hide_token)


def report_error(chat_id: int) -> None:
    logging.error("Ошибка в обработчике (чат %s):\n%s", chat_id, traceback.format_exc())
    text = "Что-то пошло не так. Попробуй ещё раз или начни тест: /test"
    keyboard = None
    if chat_id in sessions:
        text = "Что-то пошло не так, но ответы сохранены."
        keyboard = types.InlineKeyboardMarkup()
        keyboard.row(types.InlineKeyboardButton("Продолжить", callback_data="continue"))
    try:
        bot.send_message(chat_id, text, reply_markup=keyboard)
    except Exception:
        logging.error("Не удалось сообщить об ошибке:\n%s", traceback.format_exc())


def two_buttons(left: str, left_data: str, right: str, right_data: str) -> types.InlineKeyboardMarkup:
    keyboard = types.InlineKeyboardMarkup()
    keyboard.row(types.InlineKeyboardButton(left, callback_data=left_data),
                 types.InlineKeyboardButton(right, callback_data=right_data))
    return keyboard


def question(chat_id: int) -> tuple[str, types.InlineKeyboardMarkup]:
    session = sessions[chat_id]
    text = f"{session.position + 1}/{len(session.plan)}\n\n<b>{session.word}</b>"
    return text, two_buttons("Знаю", f"yes:{session.position}", "Не знаю", f"no:{session.position}")


def send_question(chat_id: int) -> None:
    text, keyboard = question(chat_id)
    message = bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=keyboard)
    test_messages[chat_id] = message.message_id


def show_question(chat_id: int) -> None:
    text, keyboard = question(chat_id)
    bot.edit_message_text(text, chat_id, test_messages[chat_id], parse_mode="HTML", reply_markup=keyboard)


def start_test(chat_id: int, quick: bool) -> None:
    sessions[chat_id] = new_session(WORDS, PSEUDOWORDS, quick)
    test_messages.pop(chat_id, None)
    send_question(chat_id)


def ask_or_start(chat_id: int, quick: bool) -> None:
    if chat_id not in sessions:
        start_test(chat_id, quick)
        return
    restart = "restart:quick" if quick else "restart:test"
    keyboard = two_buttons("Продолжить", "continue", "Начать заново", restart)
    bot.send_message(chat_id, "Тест уже идёт. Продолжить его или начать заново?", reply_markup=keyboard)


def finish_test(chat_id: int) -> None:
    message_id = test_messages.pop(chat_id, None)
    if message_id is not None:
        bot.edit_message_text("Тест закончен. Считаю результат…", chat_id, message_id)
    bot.send_chat_action(chat_id, "upload_photo")
    text, picture = build_report(sessions[chat_id])
    if picture is None:
        bot.send_message(chat_id, text)
    else:
        bot.send_photo(chat_id, picture, caption=text)
    sessions.pop(chat_id)


def stop_test(chat_id: int) -> None:
    session = sessions.get(chat_id)
    if session is None:
        bot.send_message(chat_id, "Сейчас теста нет. Начать: /test или /quick")
    else:
        finish_test(chat_id)


def handle_text(chat_id: int, text: str) -> None:
    if text == "/start":
        bot.send_message(chat_id, START_TEXT)
    elif text == "/help":
        bot.send_message(chat_id, HELP_TEXT)
    elif text in ["/test", "/quick"]:
        ask_or_start(chat_id, quick=text == "/quick")
    elif text == "/stop":
        stop_test(chat_id)
    elif chat_id in sessions:
        bot.send_message(chat_id, "Сейчас идёт тест: нажми «Знаю» или «Не знаю» под словом. Закончить: /stop")
    else:
        bot.send_message(chat_id, "Я понимаю только команды. Список: /help")


def handle_answer(call: types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    session = sessions.get(chat_id)
    if session is None:
        bot.answer_callback_query(call.id, "Тест не найден. Начни заново: /test")
        return
    if call.message.message_id != test_messages.get(chat_id):
        bot.answer_callback_query(call.id, "Эта кнопка уже не действует: отвечай в последнем сообщении")
        return
    choice = call.data.split(":")[0]
    answer(session, session.position, choice == "yes")
    bot.answer_callback_query(call.id)
    if is_finished(session):
        finish_test(chat_id)
    else:
        show_question(chat_id)


def handle_button(call: types.CallbackQuery) -> None:
    chat_id = call.message.chat.id
    if call.data != "continue" and not call.data.startswith("restart:"):
        handle_answer(call)
        return
    bot.edit_message_reply_markup(chat_id, call.message.message_id, reply_markup=None)
    if call.data.startswith("restart:"):
        bot.answer_callback_query(call.id)
        start_test(chat_id, call.data == "restart:quick")
    elif chat_id in sessions:
        bot.answer_callback_query(call.id)
        if is_finished(sessions[chat_id]):
            finish_test(chat_id)
        else:
            send_question(chat_id)
    else:
        bot.answer_callback_query(call.id, "Тест не найден. Начни заново: /test")


@bot.message_handler(content_types=["text"])
def on_text(message: types.Message) -> None:
    try:
        handle_text(message.chat.id, message.text.strip())
    except Exception:
        report_error(message.chat.id)


@bot.callback_query_handler(func=None)
def on_button(call: types.CallbackQuery) -> None:
    try:
        handle_button(call)
    except Exception:
        report_error(call.message.chat.id)


def check_token() -> None:
    try:
        me = bot.get_me()
    except telebot.apihelper.ApiTelegramException as error:
        sys.exit(f"Telegram не принял BOT_TOKEN (код {error.error_code}). Проверь токен у @BotFather.")
    except requests.RequestException as error:
        sys.exit(f"Нет связи с Telegram ({type(error).__name__}). Проверь интернет.")
    logging.info("Бот @%s запущен. Остановить: Ctrl+C", me.username)


def main() -> None:
    setup_logging()
    check_token()
    bot.infinity_polling(skip_pending=True)


if __name__ == "__main__":
    main()
