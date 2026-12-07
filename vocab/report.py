import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from vocab import model, settings
from vocab.session import Session

BLUE: str = "#257de0"
ORANGE: str = "#f47230"
GRAY: str = "#666666"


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


def band(result: model.Estimate, grid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    rows: list[np.ndarray] = []
    for curve, rate in zip(result.boot_curves, result.boot_rates):
        rows.append(model.correct(model.probabilities(curve, grid), rate))
    low, high = np.percentile(np.array(rows), [settings.CI_LOW, settings.CI_HIGH], axis=0)
    return low, high


def draw_points(axes: plt.Axes, session: Session) -> None:
    yes: list[int] = []
    no: list[int] = []
    for rank, known in zip(session.ranks, session.known):
        if known:
            yes.append(rank)
        else:
            no.append(rank)
    axes.scatter(yes, [1.0] * len(yes), s=40, color=BLUE, edgecolors="white", label="ответ «Знаю»", zorder=3)
    axes.scatter(no, [0.0] * len(no), s=40, color=ORANGE, edgecolors="white", label="ответ «Не знаю»", zorder=3)


def draw_plot(result: model.Estimate, session: Session) -> bytes:
    grid = np.geomspace(1, settings.VOCAB_SIZE, settings.PLOT_POINTS)
    curve = model.correct(model.probabilities(result.curve, grid), result.false_rate)
    low, high = band(result, grid)
    figure, axes = plt.subplots(figsize=(8, 4.5), dpi=120)
    axes.fill_between(grid, low, high, color=BLUE, alpha=0.18, linewidth=0, label="95% интервал")
    axes.plot(grid, curve, color=BLUE, linewidth=2, label="оценка")
    draw_points(axes, session)
    axes.set_xscale("log")
    axes.set_xticks([1, 10, 100, 1000, 10000], ["1", "10", "100", "1 000", "10 000"])
    axes.set_xlim(1, settings.VOCAB_SIZE)
    axes.set_ylim(-0.08, 1.08)
    axes.set_xlabel("ранг слова по частоте (логарифмическая шкала)", color=GRAY)
    axes.set_ylabel("вероятность знать слово", color=GRAY)
    axes.set_title(f"Оценка: {number(result.volume)} слов из {number(settings.VOCAB_SIZE)}", loc="left")
    axes.grid(color="#e6e6e6", linewidth=0.8)
    axes.legend(loc="lower left", frameon=False)
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", bbox_inches="tight")
    plt.close(figure)
    return buffer.getvalue()


def build_report(session: Session) -> tuple[str, bytes | None]:
    if model.false_rate(session.pseudo_known) >= 1:
        return ("«Знаю» нажато на всех несуществующих словах, поэтому оценку дать нельзя. "
                "Пройди тест ещё раз и нажимай «Знаю», только если можешь объяснить слово."), None
    result = model.estimate(session.ranks, session.known, session.pseudo_known)
    if result is None:
        return "Не получилось посчитать оценку. Попробуй пройти тест ещё раз.", None
    return result_text(result, session), draw_plot(result, session)
