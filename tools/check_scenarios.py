import math
import random

from vocab import model, settings
from vocab.report import build_report
from vocab.session import Session, answer, can_show_result, is_finished, new_session
from vocab.words import load_word_lists

WORDS, PSEUDOWORDS = load_word_lists()


def realistic(rank: int) -> bool:
    return random.random() < 1 / (1 + math.exp(1.5 * (math.log(rank) - math.log(4000))))


def play(quick: bool, real_answer: str, pseudo_answer: bool) -> Session:
    session = new_session(WORDS, PSEUDOWORDS, quick)
    while not is_finished(session):
        if session.rank == 0:
            reply = pseudo_answer
        elif real_answer == "realistic":
            reply = realistic(session.rank)
        else:
            reply = real_answer == "yes"
        assert answer(session, session.position, reply), "ответ на текущий вопрос не принят"
    return session


def check_full_test() -> None:
    session = play(quick=False, real_answer="realistic", pseudo_answer=False)
    assert len(session.ranks) == settings.FULL_REAL and len(session.pseudo_known) == settings.FULL_PSEUDO
    assert len(set(session.ranks)) == len(session.ranks), "слово повторилось"
    for place in range(settings.FIRST_PSEUDO_QUESTION - 1):
        assert session.plan[place] == "", "псевдослово раньше 4-го вопроса"
    text, picture = build_report(session)
    assert "Ты знаешь примерно" in text and picture is not None and picture.startswith(b"\x89PNG")
    print("ок  полный тест: 40 + 8 вопросов, без повторов, результат с картинкой")


def check_double_answer() -> None:
    session = new_session(WORDS, PSEUDOWORDS, quick=True)
    assert answer(session, 0, True)
    assert not answer(session, 0, True), "двойное нажатие засчитано"
    assert not answer(session, 5, True), "нажатие на чужой вопрос засчитано"
    assert session.position == 1 and len(session.ranks) == 1
    print("ок  двойное нажатие и чужая кнопка не засчитываются")


def check_early_stop() -> None:
    session = new_session(WORDS, PSEUDOWORDS, quick=False)
    for _ in range(10):
        answer(session, session.position, True)
    assert not can_show_result(session), "результат после 10 ответов"
    while len(session.ranks) < settings.MIN_REAL_FOR_RESULT:
        answer(session, session.position, realistic(session.rank) if session.rank else False)
    assert can_show_result(session)
    text, picture = build_report(session)
    assert picture is not None
    print("ок  /stop: до 15 ответов — сброс, с 15 — результат")


def check_extremes() -> None:
    text, picture = build_report(play(quick=False, real_answer="yes", pseudo_answer=True))
    assert picture is None and "оценку дать нельзя" in text
    print("ок  все ответы «Знаю» (и на псевдословах): только предупреждение")
    session = play(quick=False, real_answer="yes", pseudo_answer=False)
    result = model.estimate(session.ranks, session.known, session.pseudo_known)
    assert result is not None and result.volume > 15000
    print(f"ок  все настоящие «Знаю», псевдослова «Не знаю»: оценка {result.volume:.0f}")
    session = play(quick=False, real_answer="no", pseudo_answer=False)
    result = model.estimate(session.ranks, session.known, session.pseudo_known)
    text, picture = build_report(session)
    assert result is not None and result.volume < 500 and "A1" in text
    print(f"ок  все «Не знаю»: оценка {result.volume:.0f}, уровень A1")


def check_pseudo_warnings() -> None:
    text, picture = build_report(play(quick=False, real_answer="realistic", pseudo_answer=True))
    assert picture is None and "оценку дать нельзя" in text
    print("ок  все псевдослова «Знаю»: только предупреждение, без оценки")
    session = play(quick=False, real_answer="realistic", pseudo_answer=False)
    session.pseudo_known = [True, True, True, True, False, False, False, False]
    text, picture = build_report(session)
    assert "ненадёжна" in text and picture is not None
    print("ок  половина псевдослов «Знаю»: оценка с предупреждением")


def check_bad_model() -> None:
    assert model.fit_curve([0], [True]) is None, "ln 0 = −∞: обучение должно не получиться"
    assert model.half_rank(model.Curve(intercept=1.0, slope=0.5)) is None, "у растущей кривой нет точки 0,5"
    ranks = model.nearest_unused(5.0, {4, 5, 6})
    assert len(ranks) == settings.WINDOW and 5 not in ranks and min(ranks) >= 1
    print("ок  модель не обучилась / кривая не убывает — None; окно не повторяет слова")


if __name__ == "__main__":
    random.seed(2)
    check_full_test()
    check_double_answer()
    check_early_stop()
    check_extremes()
    check_pseudo_warnings()
    check_bad_model()
    print("Все сценарии прошли.")
