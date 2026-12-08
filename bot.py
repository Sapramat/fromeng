import logging
import os
import sys
import traceback

import requests
import telebot
from telebot import types

START_TEXT: str = (
    "Привет! Это «О вы из Англии?» — тест словарного запаса английского.\n\n"
    "Я покажу слова по одному. Нажимай «Знаю», только если можешь перевести или объяснить слово. "
    "Среди слов есть несуществующие: они ловят слишком смелые ответы.\n\n"
    "Список команд: /help"
)
HELP_TEXT: str = (
    "/start — что это за бот\n"
    "/help — эта справка"
)


def read_token() -> str:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if token == "":
        sys.exit("Нет токена. Задай переменную окружения BOT_TOKEN (см. README).")
    return token


TOKEN: str = read_token()
bot: telebot.TeleBot = telebot.TeleBot(TOKEN, threaded=False, validate_token=False)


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
    try:
        bot.send_message(chat_id, "Что-то пошло не так. Попробуй ещё раз")
    except Exception:
        logging.error("Не удалось сообщить об ошибке:\n%s", traceback.format_exc())


def handle_text(chat_id: int, text: str) -> None:
    if text == "/start":
        bot.send_message(chat_id, START_TEXT)
    elif text == "/help":
        bot.send_message(chat_id, HELP_TEXT)
    else:
        bot.send_message(chat_id, "Я понимаю только команды. Список: /help")


@bot.message_handler(content_types=["text"])
def on_text(message: types.Message) -> None:
    try:
        handle_text(message.chat.id, message.text.strip())
    except Exception:
        report_error(message.chat.id)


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
