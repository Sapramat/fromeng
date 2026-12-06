from pathlib import Path

DATA_DIR: Path = Path(__file__).resolve().parent.parent / "data"
WORDS_FILE: Path = DATA_DIR / "words_en.txt"
PSEUDO_FILE: Path = DATA_DIR / "pseudowords.txt"
VOCAB_SIZE: int = 20000

FULL_REAL: int = 40
FULL_PSEUDO: int = 8
QUICK_REAL: int = 15
QUICK_PSEUDO: int = 3
FIRST_PSEUDO_QUESTION: int = 4

LADDER: list[int] = [100, 1000, 3000, 8000, 15000]
WINDOW: int = 30

ANCHOR_KNOWN_RANK: int = 1
ANCHOR_UNKNOWN_RANK: int = 200000
REG_C: float = 1.0

BOOTSTRAP_REPEATS: int = 200
CI_LOW: float = 2.5
CI_HIGH: float = 97.5
