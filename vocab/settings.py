from pathlib import Path

DATA_DIR: Path = Path(__file__).resolve().parent.parent / "data"
WORDS_FILE: Path = DATA_DIR / "words_en.txt"
PSEUDO_FILE: Path = DATA_DIR / "pseudowords.txt"
VOCAB_SIZE: int = 20000
CEFR_SIZE: int = 5000

FULL_REAL: int = 40
FULL_PSEUDO: int = 8
QUICK_REAL: int = 15
QUICK_PSEUDO: int = 3
FIRST_PSEUDO_QUESTION: int = 4
MIN_REAL_FOR_RESULT: int = 15

LADDER: list[int] = [100, 1000, 3000, 8000, 15000]
WINDOW: int = 30

ANCHOR_KNOWN_RANK: int = 1
ANCHOR_UNKNOWN_RANK: int = 200000
REG_C: float = 1.0

BOOTSTRAP_REPEATS: int = 200
CI_LOW: float = 2.5
CI_HIGH: float = 97.5
UNRELIABLE_FALSE_RATE: float = 0.5
BORDER_LOW: float = 0.3
BORDER_HIGH: float = 0.7
BORDER_COUNT: int = 15
PLOT_POINTS: int = 200

CEFR_TABLE: list[tuple[int, str]] = [
    (1500, "A1"),
    (2500, "A2"),
    (2750, "A2–B1"),
    (3250, "B1"),
    (3750, "B2"),
    (4500, "C1"),
]
