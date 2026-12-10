import logging
import os
from types import SimpleNamespace

import requests

os.environ["BOT_TOKEN"] = "1:FAKE"

import bot

CHAT: int = 1
sent: list[str] = []
broken: set[str] = set()


def fail_if_broken(method: str) -> None:
    if method in broken:
        raise requests.exceptions.ReadTimeout("проверка: нет ответа")


def fake_send_message(chat_id: int, text: str, parse_mode: str = "", reply_markup: object = None) -> SimpleNamespace:
    fail_if_broken("send_message")
    sent.append(text)
    return SimpleNamespace(message_id=len(sent))


def fake_edit_message_text(text: str, chat_id: int, message_id: int, parse_mode: str = "",
                           reply_markup: object = None) -> None:
    fail_if_broken("edit_message_text")


def fake_edit_message_reply_markup(chat_id: int, message_id: int, reply_markup: object = None) -> None:
    fail_if_broken("edit_message_reply_markup")


def fake_answer_callback_query(call_id: str, text: str = "") -> None:
    fail_if_broken("answer_callback_query")


def fake_send_chat_action(chat_id: int, action: str) -> None:
    fail_if_broken("send_chat_action")


def fake_send_photo(chat_id: int, photo: bytes, caption: str) -> None:
    fail_if_broken("send_photo")
    sent.append(caption)


def replace_telegram() -> None:
    bot.bot.send_message = fake_send_message
    bot.bot.edit_message_text = fake_edit_message_text
    bot.bot.edit_message_reply_markup = fake_edit_message_reply_markup
    bot.bot.answer_callback_query = fake_answer_callback_query
    bot.bot.send_chat_action = fake_send_chat_action
    bot.bot.send_photo = fake_send_photo


def press(data: str, message_id: int) -> None:
    message = SimpleNamespace(chat=SimpleNamespace(id=CHAT), message_id=message_id)
    bot.on_button(SimpleNamespace(id="call", data=data, message=message))


def write(text: str) -> None:
    bot.on_text(SimpleNamespace(chat=SimpleNamespace(id=CHAT), text=text))


def press_answers(count: int) -> None:
    for _ in range(count):
        session = bot.sessions[CHAT]
        choice = "yes" if 0 < session.rank < 5000 else "no"
        press(f"{choice}:{session.position}", bot.test_messages[CHAT])


def start_quick_test() -> None:
    bot.sessions.clear()
    bot.test_messages.clear()
    write("/quick")


def check_normal_test() -> None:
    start_quick_test()
    press_answers(18)
    assert "Ты знаешь примерно" in sent[-1] and CHAT not in bot.sessions
    print("ок  тест без сбоев: результат отправлен, сессия закрыта")


def check_failure_in_test() -> None:
    for method in ["answer_callback_query", "edit_message_text"]:
        start_quick_test()
        press_answers(5)
        broken.add(method)
        press_answers(1)
        broken.clear()
        assert bot.sessions[CHAT].position == 6, "ответы потеряны"
        assert "ответы сохранены" in sent[-1]
        press("continue", len(sent))
        assert "7/18" in sent[-1], "вопрос не показан заново"
        press_answers(12)
        assert "Ты знаешь примерно" in sent[-1]
    print("ок  сбой посреди теста: ответы на месте, тест продолжается")


def check_no_connection() -> None:
    start_quick_test()
    press_answers(5)
    broken.update(["answer_callback_query", "edit_message_text", "send_message"])
    press_answers(1)
    broken.clear()
    write("/test")
    assert "Тест уже идёт" in sent[-1]
    press("continue", len(sent))
    assert "7/18" in sent[-1]
    print("ок  связи не было совсем: тест продолжается через /test")


def check_failure_at_the_end() -> None:
    for method in ["edit_message_text", "send_chat_action", "send_photo"]:
        start_quick_test()
        press_answers(17)
        broken.add(method)
        press_answers(1)
        broken.clear()
        assert "ответы сохранены" in sent[-1]
        press("continue", len(sent))
        assert "Ты знаешь примерно" in sent[-1], "результат потерян"
        assert CHAT not in bot.sessions
    print("ок  сбой при отправке результата: он приходит после «Продолжить»")


def check_failure_after_stop() -> None:
    bot.sessions.clear()
    bot.test_messages.clear()
    write("/test")
    press_answers(25)
    broken.add("send_photo")
    write("/stop")
    broken.clear()
    write("/stop")
    assert "Ты знаешь примерно" in sent[-1]
    print("ок  сбой после /stop: повторный /stop отправляет результат")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    replace_telegram()
    check_normal_test()
    check_failure_in_test()
    check_no_connection()
    check_failure_at_the_end()
    check_failure_after_stop()
    print("Все проверки бота прошли.")
