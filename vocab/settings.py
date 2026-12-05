from pathlib import Path

DATA_DIR: Path = Path(__file__).resolve().parent.parent / "data"
WORDS_FILE: Path = DATA_DIR / "words_en.txt"
VOCAB_SIZE: int = 20000
