import logging
import math
import random
from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression

from vocab import settings

ALL_RANKS: np.ndarray = np.arange(1, settings.VOCAB_SIZE + 1)


@dataclass
class Curve:
    intercept: float
    slope: float


@dataclass
class Estimate:
    curve: Curve
    false_rate: float
    volume: float
    low: float
    high: float
    boot_curves: list[Curve]
    boot_rates: list[float]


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


def correct(p: np.ndarray, false_rate: float) -> np.ndarray:
    if false_rate >= 1:
        return np.zeros_like(p)
    return np.maximum(0, (p - false_rate) / (1 - false_rate))


def false_rate(pseudo_known: list[bool]) -> float:
    if len(pseudo_known) == 0:
        return 0.0
    return pseudo_known.count(True) / len(pseudo_known)


def volume(curve: Curve, rate: float, size: int) -> float:
    return float(correct(probabilities(curve, ALL_RANKS[:size]), rate).sum())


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


def bootstrap(ranks: list[int], known: list[bool], pseudo_known: list[bool]) -> tuple[list[Curve], list[float]]:
    curves: list[Curve] = []
    rates: list[float] = []
    for _ in range(settings.BOOTSTRAP_REPEATS):
        picks = random.choices(range(len(ranks)), k=len(ranks))
        boot_ranks = [ranks[i] for i in picks]
        boot_known = [known[i] for i in picks]
        boot_pseudo = random.choices(pseudo_known, k=len(pseudo_known))
        curve = fit_curve(boot_ranks, boot_known)
        if curve is not None:
            curves.append(curve)
            rates.append(false_rate(boot_pseudo))
    return curves, rates


def estimate(ranks: list[int], known: list[bool], pseudo_known: list[bool]) -> Estimate | None:
    curve = fit_curve(ranks, known)
    if curve is None:
        return None
    boot_curves, boot_rates = bootstrap(ranks, known, pseudo_known)
    if len(boot_curves) == 0:
        return None
    volumes: list[float] = []
    for boot_curve, boot_rate in zip(boot_curves, boot_rates):
        volumes.append(volume(boot_curve, boot_rate, settings.VOCAB_SIZE))
    low, high = np.percentile(volumes, [settings.CI_LOW, settings.CI_HIGH])
    rate = false_rate(pseudo_known)
    main_volume = volume(curve, rate, settings.VOCAB_SIZE)
    return Estimate(curve, rate, main_volume, float(low), float(high), boot_curves, boot_rates)
