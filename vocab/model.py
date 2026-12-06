import logging
import math
import random
from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression

from vocab import settings


@dataclass
class Curve:
    intercept: float
    slope: float


def fit_curve(ranks: list[int], known: list[bool]) -> Curve | None:
    all_ranks = ranks + [settings.ANCHOR_KNOWN_RANK, settings.ANCHOR_UNKNOWN_RANK]
    all_known = known + [True, False]
    x = np.log(np.array(all_ranks, dtype=float)).reshape(-1, 1)
    regression = LogisticRegression(C=settings.REG_C, solver="newton-cholesky")
    try:
        regression.fit(x, all_known)
    except ValueError as error:
        logging.warning("Модель не обучилась: %s", error)
        return None
    return Curve(float(regression.intercept_[0]), float(regression.coef_[0][0]))


def probabilities(curve: Curve, ranks: np.ndarray) -> np.ndarray:
    z = curve.intercept + curve.slope * np.log(ranks)
    z = np.clip(z, -30, 30)
    return 1 / (1 + np.exp(-z))


def half_rank(curve: Curve) -> float | None:
    if curve.slope >= 0:
        return None
    log_rank = -curve.intercept / curve.slope
    log_rank = min(max(log_rank, 0.0), math.log(settings.VOCAB_SIZE))
    return math.exp(log_rank)


def nearest_unused(center: float, used: set[int]) -> list[int]:
    start = round(center)
    result: list[int] = []
    step = 0
    while len(result) < settings.WINDOW and step <= settings.VOCAB_SIZE:
        for rank in [start - step, start + step]:
            if 1 <= rank <= settings.VOCAB_SIZE and rank not in used and rank not in result:
                result.append(rank)
        step += 1
    return result[: settings.WINDOW]


def choose_rank(ranks: list[int], known: list[bool]) -> int:
    curve = fit_curve(ranks, known)
    center: float | None = None
    if curve is not None:
        center = half_rank(curve)
    if center is None:
        center = random.randint(1, settings.VOCAB_SIZE)
    return random.choice(nearest_unused(center, set(ranks)))
