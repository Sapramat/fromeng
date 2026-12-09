import math
import random
import sys
import time
from dataclasses import dataclass
from multiprocessing import Pool
from statistics import mean

from vocab import model, settings
from vocab.session import answer, is_finished, new_session
from vocab.words import load_word_lists

HALF_RANKS: list[int] = [500, 2000, 6000, 15000]
FALSE_RATES: list[float] = [0.0, 0.15]
TRUE_SLOPE: float = 1.5
DEFAULT_RUNS: int = 40


@dataclass
class Cell:
    quick: bool
    half_rank: int
    false_rate: float
    runs: int
    reg_c: float
    seed: int


@dataclass
class Row:
    cell: Cell
    true_volume: float
    mean_estimate: float
    mean_error: float
    coverage: float
    valid_runs: int


def true_probability(rank: int, half_rank: int) -> float:
    return 1 / (1 + math.exp(TRUE_SLOPE * (math.log(rank) - math.log(half_rank))))


def true_volume(half_rank: int) -> float:
    total = 0.0
    for rank in range(1, settings.VOCAB_SIZE + 1):
        total += true_probability(rank, half_rank)
    return total


def respond(rank: int, cell: Cell) -> bool:
    p = 0.0 if rank == 0 else true_probability(rank, cell.half_rank)
    return random.random() < p + (1 - p) * cell.false_rate


def one_run(words: list[str], pseudowords: list[str], cell: Cell) -> model.Estimate | None:
    session = new_session(words, pseudowords, cell.quick)
    while not is_finished(session):
        answer(session, session.position, respond(session.rank, cell))
    if model.false_rate(session.pseudo_known) >= 1:
        return None
    return model.estimate(session.ranks, session.known, session.pseudo_known)


def run_cell(cell: Cell) -> Row:
    random.seed(cell.seed)
    settings.REG_C = cell.reg_c
    words, pseudowords = load_word_lists()
    truth = true_volume(cell.half_rank)
    estimates: list[float] = []
    errors: list[float] = []
    covered: list[bool] = []
    for _ in range(cell.runs):
        result = one_run(words, pseudowords, cell)
        if result is not None:
            estimates.append(result.volume)
            errors.append(abs(result.volume - truth))
            covered.append(result.low <= truth <= result.high)
    return Row(cell, truth, mean(estimates), mean(errors), covered.count(True) / len(covered), len(estimates))


def make_cells(reg_c: float, runs: int) -> list[Cell]:
    cells: list[Cell] = []
    for quick in [False, True]:
        for half_rank in HALF_RANKS:
            for false_rate in FALSE_RATES:
                cells.append(Cell(quick, half_rank, false_rate, runs, reg_c, len(cells) + 1))
    return cells


def print_table(rows: list[Row]) -> None:
    print("| режим | ранг 50 % | f | истинный объём | средняя оценка | смещение | ср. ошибка | накрытие 95% | N |")
    print("|---|---|---|---|---|---|---|---|---|")
    for row in rows:
        mode = "/quick" if row.cell.quick else "/test"
        bias = row.mean_estimate - row.true_volume
        print(f"| {mode} | {row.cell.half_rank} | {row.cell.false_rate} | {row.true_volume:.0f} "
              f"| {row.mean_estimate:.0f} | {bias:+.0f} | {row.mean_error:.0f} | {row.coverage:.0%} | {row.valid_runs} |")


def main() -> None:
    reg_c = float(sys.argv[1]) if len(sys.argv) > 1 else settings.REG_C
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_RUNS
    print(f"C = {reg_c}, прохождений на строку: {runs}")
    started = time.time()
    with Pool() as pool:
        rows = pool.map(run_cell, make_cells(reg_c, runs))
    print_table(rows)
    print(f"Считалось {(time.time() - started) / 60:.1f} мин")


if __name__ == "__main__":
    main()
