import numpy as np

from vocab import model, settings
from vocab.session import Session


def number(value: float) -> str:
    return f"{round(value, -1):,.0f}".replace(",", " ")


def cefr_level(result: model.Estimate) -> str:
    score = model.volume(result.curve, result.false_rate, settings.CEFR_SIZE)
    for upper, level in settings.CEFR_TABLE:
        if score < upper:
            return level
    return "C2"


def border_words(result: model.Estimate, session: Session) -> list[str]:
    probs = model.correct(model.probabilities(result.curve, model.ALL_RANKS), result.false_rate)
    allowed = (probs >= settings.BORDER_LOW) & (probs <= settings.BORDER_HIGH)
    for rank in session.ranks:
        allowed[rank - 1] = False
    chosen: list[str] = []
    for target in np.linspace(settings.BORDER_HIGH, settings.BORDER_LOW, settings.BORDER_COUNT):
        if not allowed.any():
            break
        distance = np.where(allowed, np.abs(probs - target), np.inf)
        index = int(np.argmin(distance))
        allowed[index] = False
        chosen.append(session.words[index])
    return chosen


def result_text(result: model.Estimate, session: Session) -> str:
    pseudo_yes = session.pseudo_known.count(True)
    lines = [
        "Результат",
        "",
        f"Ты знаешь примерно {number(result.volume)} слов из {number(settings.VOCAB_SIZE)} самых частотных.",
        f"95% интервал: от {number(result.low)} до {number(result.high)}.",
        "",
        f"Уровень CEFR (ориентир): {cefr_level(result)}. Это грубо: таблица Milton & Alexiou "
        "составлена для лемм (слово со всеми формами), а у нас словоформы.",
        "",
        f"«Знаю» на несуществующих словах: {pseudo_yes} из {len(session.pseudo_known)}.",
    ]
    if result.false_rate >= settings.UNRELIABLE_FALSE_RATE:
        lines.append("Внимание: «Знаю» нажато на половине псевдослов или больше — оценка ненадёжна.")
    words = border_words(result, session)
    if words:
        lines = lines + ["", "С этих слов стоит начать учить:", ", ".join(words)]
    return "\n".join(lines)


def build_report(session: Session) -> str:
    if model.false_rate(session.pseudo_known) >= 1:
        return ("«Знаю» нажато на всех несуществующих словах, поэтому оценку дать нельзя. "
                "Пройди тест ещё раз и нажимай «Знаю», только если можешь объяснить слово.")
    result = model.estimate(session.ranks, session.known, session.pseudo_known)
    if result is None:
        return "Не получилось посчитать оценку. Попробуй пройти тест ещё раз."
    return result_text(result, session)
